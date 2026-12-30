"""Render one independently encoded clip per page, keep the supplied audio stream intact."""
from __future__ import annotations
import base64
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

GOLDEN = Path(__file__).resolve().parents[1]/"templates"/"golden"
FILES = ["lesson.css", "lesson.html", "icons.js", "portrait.js", "lesson.js"]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()


def audio_hash(path):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                                    "-c", "copy", "-f", "hash", "-hash", "sha256", "-"], text=True).strip()


def write_player(out, base, edits, audio):
    for name in FILES:
        shutil.copyfile(GOLDEN/name, out/("index.html" if name == "lesson.html" else name))
    data = dict(base, edits=edits, audio="narration.m4a" if audio else "")
    (out/"data.js").write_text("window.lessonData = "+json.dumps(data, ensure_ascii=True)+";\n", encoding="utf8")


def encode_page(page, cdp, dest, start, stop, fps):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "image2pipe", "-framerate", str(fps),
               "-vcodec", "mjpeg", "-i", "-", "-an", "-c:v", "libx264", "-crf", "13",
               "-preset", "veryfast", "-threads", "3", "-pix_fmt", "yuv420p", "-bf", "0",
               "-video_track_timescale", "90000", str(dest)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for frame in range(start, stop):
            page.evaluate("t => draw(t)", frame/fps)
            shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 98, "optimizeForSpeed": True})
            encoder.stdin.write(base64.b64decode(shot["data"]))
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("视频编码失败")


def render_course(out, base, edits, template_id, source=None, previous=None):
    from engine.assets import detect_chinese_font
    from engine.qa import probe_video_streams
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("请先安装 playwright 及自带的 Chromium，详见 SKILL.md") from exc
    font = detect_chinese_font()
    if not font["found"]:
        raise RuntimeError("请安装中文字体，例如思源黑体")
    fps = base["fps"]
    w, h = (1920, 1080) if base["aspect"] == "16:9" else (1080, 1920)
    scale = base["scale"]
    expected = (round(w*scale), round(h*scale))
    if any(i%2 for i in expected):
        raise ValueError("缩放后宽高需为偶数，例如 --scale 0.5")
    boundaries = [p["frame"] for p in base["pages"]]+[round(base["duration"]*fps)]
    clips = out/"clips"
    clips.mkdir()
    outputs = out/"renders"
    outputs.mkdir()
    manifest, playlist, errors = [], [], []
    # An illustration painter cannot affect a normal lecture page.
    shared_files = [f for f in FILES if f != "portrait.js" or any(p["kind"] == "illustration" for p in base["pages"])]
    shared = hashlib.sha256((json.dumps(base, sort_keys=True)+font["font_family"]+
                             "".join(digest(GOLDEN/f) for f in shared_files)).encode()).hexdigest()
    def page_key(n, edit):
        return hashlib.sha256(json.dumps([shared, n, edit], sort_keys=True).encode()).hexdigest()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": expected[0], "height": expected[1]}, device_scale_factor=1)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto((out/"index.html").as_uri(), wait_until="load")
            cdp = page.context.new_cdp_session(page)
            # Fit and measure each page, subtitle and newly revealed card before encoding.
            samples = {q["start"]+.02 for q in base["cues"]}
            for start, end in zip(boundaries, boundaries[1:]):
                samples.update([start/fps, (end-1)/fps])
            for t in sorted(samples):
                bad = page.evaluate("async t=>{draw(t);await ready();return checkLayout()}", t)
                if bad:
                    errors.append(f"{t:.2f}s 文本超出可读区 {bad}")
            if errors:
                raise ValueError("\n".join(errors[:5]))
            for n, (first, end) in enumerate(zip(boundaries, boundaries[1:]), 1):
                dest = clips/f"{n:03}.mp4"
                key = page_key(n, edits.get(str(n), {}))
                clean_key = page_key(n, {})
                prev = (previous or {}).get("clips") or []
                old = prev[n-1] if len(prev) >= n else {}
                reuse = False
                original_hash = None
                if source and old:
                    # Keep only the pristine page for each changed slot. Unchanged
                    # slots already carry their pristine bytes in clips/.
                    candidate = source/"clips"/dest.name
                    original = source/"original"/dest.name
                    if old.get("key") == clean_key:
                        original = candidate
                        original_hash = old.get("sha256")
                    elif old.get("original_key") == clean_key:
                        original_hash = old.get("original_sha256")
                    if original_hash:
                        if original.is_symlink() or not original.is_file() or digest(original) != original_hash:
                            raise ValueError(f"原始第 {n} 页缓存已更改，请核对源工程")
                        if key != clean_key:
                            (out/"original").mkdir(exist_ok=True)
                            shutil.copyfile(original, out/"original"/dest.name)
                        else:
                            shutil.copyfile(original, dest)
                            reuse = True
                    if not reuse and old.get("key") == key and not candidate.is_symlink():
                        if candidate.is_file() and digest(candidate) == old.get("sha256"):
                            shutil.copyfile(candidate, dest)
                            reuse = True
                if not reuse:
                    page.evaluate("async t=>{draw(t);await ready()}", first/fps)
                    encode_page(page, cdp, dest, first, end, fps)
                playlist.append(f"file 'clips/{dest.name}'\nduration {(end-first)/fps:.9f}\n")
                item = dict(page=n, key=key, reused=reuse, sha256=digest(dest), frames=end-first)
                if key != clean_key and original_hash:
                    item.update(original_key=clean_key, original_sha256=original_hash)
                manifest.append(item)
        finally:
            browser.close()
    (out/"clips.txt").write_text("".join(playlist), encoding="utf8")
    mp4 = outputs/(template_id+".mp4")
    narration = out/"narration.m4a"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "concat", "-safe", "1",
                    "-i", str(out/"clips.txt"), "-i", str(narration), "-map", "0:v", "-map", "1:a",
                    "-map_metadata", "-1", "-c", "copy", "-movflags", "+faststart",
                    "-video_track_timescale", "90000", str(mp4)], check=True)
    probe = probe_video_streams(mp4)
    actual = int(json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_frames", "-of", "json", str(mp4)]))["streams"][0]["nb_frames"])
    if expected != (probe.get("width"), probe.get("height")) or actual != boundaries[-1]:
        errors.append("成片尺寸或帧数不匹配")
    if not probe.get("has_audio") or abs(probe["duration_sec"]-base["duration"]) > .08+1/fps:
        errors.append("音画时长不一致")
    audio = audio_hash(mp4)
    if audio != audio_hash(narration):
        errors.append("封装前后音轨发生了变化")
    return dict(mp4=str(mp4), media_probe=probe, clips=manifest, audio_sha256=audio, frames=actual,
                layout_samples=len(samples), font=font["font_family"], errors=errors, passed=not errors)
