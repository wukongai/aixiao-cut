"""HyperFrames is the only picture renderer. ffmpeg maps only the chosen instrumental track."""
from __future__ import annotations

import hashlib
import json
from os import link
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from golden_checks import inspect_mp4, inspect_project


def choose_music(templates, audio, custom, report):
    if audio["mode"] != "bgm_only" or audio["forbid_voiceover"] is not True:
        raise ValueError("本模板只允许纯音乐")
    path = custom.resolve() if custom else templates / "music" / (audio["bgm_mood"] + ".wav")
    if not path.is_file():
        raise FileNotFoundError(f"缺少配乐 {path.name}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if not custom and digest != audio["sha256"]:
        raise ValueError("内置配乐指纹与模板不符")
    report["audio"] = {"source": "user_bgm" if custom else audio["bgm_mood"],
                       "sha256": digest, "instrumental": "user_declared" if custom else "verified_asset"}
    if custom:
        report["warnings"].append("自选音频仅检查音轨，需自行确认没有人声")
    return path


def _command():
    from engine.render import HYPERFRAMES_VERSION
    # A local install takes precedence over PATH. Reuse a pinned npx installation offline.
    skill = Path(__file__).resolve().parents[1]
    locations = [skill / "node_modules", skill.parents[1] / "node_modules"]
    locations.extend(sorted((Path.home() / ".npm" / "_npx").glob("*/node_modules")))
    for modules in locations:
        manifest = modules / "hyperframes" / "package.json"
        if not manifest.is_file():
            continue
        package = json.loads(manifest.read_text(encoding="utf-8"))
        if package.get("name") == "hyperframes" and package.get("version") == HYPERFRAMES_VERSION:
            return ["node", str(manifest.parent / package["bin"]["hyperframes"])]
    binary = shutil.which("hyperframes")
    if binary:
        return [binary]
    raise RuntimeError("请在本技能目录安装 hyperframes@" + HYPERFRAMES_VERSION)


def _mix(silent, music, dest, duration, size, report):
    video = ["-c:v", "copy"]
    if size != (1080, 1920):
        video = ["-vf", f"scale={size[0]}:{size[1]}:flags=lanczos",
                 "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p"]
    filters = (f"atrim=duration={duration},asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.6:LRA=9,"
               f"afade=t=in:st=0:d=0.08,afade=t=out:st={max(0, duration-.9)}:d=0.9")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(silent),
                    "-stream_loop", "-1", "-i", str(music), "-map", "0:v:0", "-map", "1:a:0",
                    "-map_metadata", "-1", "-af", filters, *video, "-c:a", "aac", "-ar", "48000",
                    "-b:a", "224k", "-movflags", "+faststart", "-t", str(duration), str(dest)],
                   check=True, timeout=300)
    measured = subprocess.run(["ffmpeg", "-nostdin", "-v", "info", "-i", str(dest), "-vn",
                               "-af", "volumedetect", "-f", "null", "-"],
                              check=True, capture_output=True, text=True, timeout=120)
    match = re.search(r"mean_volume: ([-.\d]+) dB", measured.stderr)
    if not match or float(match[1]) < -55:
        raise ValueError("成片配乐为空或电平过低")
    report["audio"]["mean_db"] = float(match[1])
    report["checks"]["single_music_input"] = True


def render_and_verify(out, brief, music, target, fps, scale, report):
    from engine.render import HYPERFRAMES_VERSION
    for exe in ("ffmpeg", "ffprobe", "node"):
        if not shutil.which(exe):
            raise RuntimeError(f"缺少 {exe}")
    duration = brief.total_duration_sec
    unit = round(60 * scale)
    size = 18 * unit, 32 * unit
    target.parent.mkdir(parents=True, exist_ok=True)
    log = out / "qa" / "hyperframes.log"
    log.parent.mkdir(exist_ok=True)
    report["render_backend"] = "hyperframes"
    try:
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            scratch = Path(temp)
            refs, silent, final = scratch/"frames.gray", scratch/"silent.mp4", scratch/"mix.mp4"
            inspect_project(out, fps, duration, refs, report)
            command = _command()
            version = subprocess.run([*command, "--version"], capture_output=True, check=True,
                                     text=True, timeout=30).stdout.strip()
            if version.lstrip("v") != HYPERFRAMES_VERSION:
                raise RuntimeError(f"请使用与套件一致的 hyperframes@{HYPERFRAMES_VERSION}，当前为 {version}")
            report["hyperframes_version"] = version
            with log.open("w") as stream:
                subprocess.run([*command, "render", str(out), "--output", str(silent),
                                "--fps", str(fps), "--workers", "3", "--quality", "standard",
                                "--crf", "15", "--quiet", "--no-browser-gpu"],
                               stdout=stream, stderr=subprocess.STDOUT, check=True,
                               timeout=max(420, duration*fps*2))
            _mix(silent, music, final, duration, size, report)
            inspect_mp4(final, refs, fps, duration, size, report)
            if target.exists():
                raise FileExistsError("成片已存在，请更换输出目录")
            # Publish only a successfully verified file. An existing name cannot be replaced.
            link(final, target)
    except subprocess.SubprocessError as exc:
        raise RuntimeError(f"渲染或校验失败，请检查依赖和 qa/hyperframes.log。{exc}") from exc
