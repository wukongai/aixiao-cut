"""③ 素材层：assets 优先读取、中文字体探测、免版权 BGM 本地合成、免费 TTS 与时长对齐。

全链路零私有依赖、零付费 API 强绑定。
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".aiff"}

# 常见跨平台中文字体候选路径（macOS / Linux / Windows）
CHINESE_FONT_CANDIDATES = (
    # macOS 常见内置中文字体
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/System/Library/Fonts/Supplemental/Kaiti.ttc",
    # Linux 常见开源中文字体
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    # Windows 常见中文字体
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
)


def detect_chinese_font(explicit_font: str | None = None) -> dict[str, Any]:
    """探测本机可用中文字体文件与 CSS 字体栈，避免口口口方块乱码。"""
    if explicit_font:
        p = Path(explicit_font)
        if p.is_file():
            return {
                "found": True,
                "font_path": str(p),
                "font_family": p.stem,
                "css_stack": f"'{p.stem}', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'Noto Sans CJK SC', sans-serif",
            }
    for candidate in CHINESE_FONT_CANDIDATES:
        p = Path(candidate)
        if p.is_file():
            return {
                "found": True,
                "font_path": str(p),
                "font_family": p.stem,
                "css_stack": "'PingFang SC', 'Hiragino Sans GB', 'STHeiti', 'Microsoft YaHei', 'Noto Sans CJK SC', sans-serif",
            }
    # 尝试 fc-list
    fc = shutil.which("fc-list")
    if fc:
        proc = subprocess.run([fc, ":lang=zh", "file"], capture_output=True, text=True, check=False)
        for line in proc.stdout.splitlines():
            font_file = line.split(":", 1)[0].strip()
            if font_file and Path(font_file).is_file():
                return {
                    "found": True,
                    "font_path": font_file,
                    "font_family": Path(font_file).stem,
                    "css_stack": "'PingFang SC', 'Hiragino Sans GB', 'Noto Sans CJK SC', 'Microsoft YaHei', sans-serif",
                }
    return {
        "found": False,
        "font_path": "",
        "font_family": "",
        "css_stack": "",
    }


def scan_user_assets(work_dir: Path) -> dict[str, list[Path]]:
    """优先扫描当前目录的 assets/ 子目录与根目录中的用户图片和录音文件。"""
    images: list[Path] = []
    audios: list[Path] = []
    search_dirs = [work_dir / "assets", work_dir]
    seen: set[Path] = set()
    for folder in search_dirs:
        if not folder.is_dir():
            continue
        for p in sorted(folder.iterdir()):
            if not p.is_file() or p.name.startswith("."):
                continue
            resolved = p.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            ext = p.suffix.lower()
            if ext in IMAGE_EXTS:
                images.append(resolved)
            elif ext in AUDIO_EXTS:
                audios.append(resolved)
    return {"images": images, "audios": audios}


def probe_media_duration(media_path: Path) -> float:
    """使用 ffprobe 精确读取音视频真实时长（秒）。"""
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw_val = proc.stdout.strip()
            try:
                dur = round(float(raw_val), 3)
                if dur > 0:
                    return dur
            except ValueError:
                pass
    if media_path.suffix.lower() == ".wav":
        with wave.open(str(media_path), "rb") as wf:
            frames = wf.getnframes()
            rate = float(wf.getframerate())
            if frames > 0 and rate > 0:
                return round(frames / rate, 3)
            raise RuntimeError(f"生成的 WAV 音频为空（0 帧），请检查 TTS 引擎权限或改用 edge-tts / 自有录音: {media_path}")
    raise RuntimeError(f"无法读取有效媒体时长（ffprobe 返回异常）: {media_path}")


def synthesize_bgm_wav(output_wav: Path, duration_sec: float, mood: str = "warm_piano") -> Path:
    """本地免版权合成 3 种高反差情绪 BGM（无需联网、无版权风险）。

    支持 mood:
    - warm_piano: 温暖治愈钢琴琶音（风格 A 暖白书单治愈风）
    - dark_tension: 深沉冲击脉冲 + 卡点鼓点（风格 B 暗黑冲击痛点风）
    - news_pulse: 明快节奏快讯鼓点（风格 C 极简快讯 / 热点新闻风）
    """
    sample_rate = 44100
    total_samples = max(int(sample_rate * max(duration_sec, 1.0)), sample_rate)
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    # 音符频率表 (Hz)
    chord_sets = {
        "warm_piano": [
            [261.63, 329.63, 392.00, 493.88],  # Cmaj7
            [220.00, 261.63, 329.63, 392.00],  # Am7
            [174.61, 220.00, 261.63, 329.63],  # Fmaj7
            [196.00, 246.94, 293.66, 392.00],  # G6
        ],
        "dark_tension": [
            [110.00, 164.81, 220.00, 261.63],  # Am low
            [98.00, 146.83, 196.00, 233.08],   # Gm low
            [87.31, 130.81, 174.61, 220.00],   # F low
            [82.41, 123.47, 164.81, 207.65],   # E7 tension
        ],
        "news_pulse": [
            [293.66, 369.99, 440.00, 587.33],  # D major bright
            [246.94, 293.66, 369.99, 493.88],  # Bm
            [196.00, 246.94, 293.66, 392.00],  # G
            [220.00, 277.18, 329.63, 440.00],  # A
        ],
    }
    chords = chord_sets.get(mood, chord_sets["warm_piano"])
    bpm = 78.0 if mood == "warm_piano" else (118.0 if mood == "dark_tension" else 128.0)
    beat_sec = 60.0 / bpm

    frames = bytearray()
    fade_samples = int(sample_rate * 0.6)

    for i in range(total_samples):
        t = i / sample_rate
        beat_idx = int(t / beat_sec)
        beat_pos = (t % beat_sec) / beat_sec
        bar_idx = (beat_idx // 4) % len(chords)
        chord = chords[bar_idx]

        sample = 0.0
        if mood == "warm_piano":
            # 温暖电钢琶音 + 柔和和弦铺底
            arp_freq = chord[beat_idx % len(chord)] * 2.0
            arp_env = math.exp(-beat_pos * 4.2) * (1.0 - math.exp(-beat_pos * 60.0))
            pad = sum(math.sin(2.0 * math.pi * f * t) for f in chord) / len(chord)
            arp = math.sin(2.0 * math.pi * arp_freq * t) + 0.25 * math.sin(4.0 * math.pi * arp_freq * t)
            sample = 0.22 * pad + 0.28 * arp * arp_env
        elif mood == "dark_tension":
            # 低频脉冲 + 清晰鼓点冲击
            kick_env = math.exp(-beat_pos * 18.0)
            kick_freq = 48.0 + 75.0 * math.exp(-beat_pos * 28.0)
            kick = math.sin(2.0 * math.pi * kick_freq * beat_pos * beat_sec) * kick_env
            bass_freq = chord[0]
            bass = (math.sin(2.0 * math.pi * bass_freq * t) + 0.35 * math.sin(4.0 * math.pi * bass_freq * t))
            stab_env = math.exp(-((beat_pos * 2.0) % 1.0) * 7.0)
            stab = math.sin(2.0 * math.pi * chord[3] * t) * stab_env
            sample = 0.34 * kick + 0.22 * bass + 0.14 * stab
        else:
            # 明快新闻快讯鼓点 + 清晰脉冲音
            sub_pos = (t % (beat_sec * 0.5)) / (beat_sec * 0.5)
            tick_env = math.exp(-sub_pos * 22.0)
            tick = math.sin(2.0 * math.pi * 880.0 * t) * tick_env * (1.0 if beat_idx % 2 == 0 else 0.5)
            kick_env = math.exp(-beat_pos * 16.0)
            kick = math.sin(2.0 * math.pi * 62.0 * t) * kick_env
            arp_freq = chord[beat_idx % len(chord)]
            arp = math.sin(2.0 * math.pi * arp_freq * t) * math.exp(-beat_pos * 5.5)
            sample = 0.26 * kick + 0.24 * arp + 0.12 * tick

        # 头尾淡入淡出
        gain = 1.0
        if i < fade_samples:
            gain = i / float(fade_samples)
        elif i > total_samples - fade_samples:
            gain = max(0.0, (total_samples - i) / float(fade_samples))

        pcm = int(max(-0.95, min(0.95, sample * gain * 0.72)) * 32767)
        frames.extend(struct.pack("<h", pcm))

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return output_wav


def detect_tts_backend() -> dict[str, Any]:
    """探测本机可用的免费中文配音引擎（不调用付费云 API）。"""
    edge = shutil.which("edge-tts")
    if edge:
        return {"available": True, "backend": "edge-tts", "command": edge, "voice": "zh-CN-YunxiNeural"}
    say = shutil.which("say")
    if say:
        proc = subprocess.run([say, "-v", "?"], capture_output=True, text=True, check=False)
        chosen = ""
        for preferred in ("Tingting", "Sinji", "Meijia"):
            for line in proc.stdout.splitlines():
                if preferred in line and "zh_" in line:
                    chosen = line.split()[0]
                    break
            if chosen:
                break
        if not chosen:
            for line in proc.stdout.splitlines():
                if "zh_CN" in line or "zh_TW" in line:
                    chosen = line.split()[0]
                    break
        if chosen:
            return {"available": True, "backend": "macos-say", "command": say, "voice": chosen}
    return {
        "available": False,
        "backend": "none",
        "command": "",
        "voice": "",
        "install_hint": "请安装免费中文配音工具 `pip install edge-tts`，或在 assets/ 放入自有录音文件。",
    }


def synthesize_tts_segment(text: str, output_wav: Path, backend_info: dict[str, Any] | None = None) -> tuple[Path, float]:
    """合成单句中文配音 WAV 并返回精确时长（秒）。"""
    info = backend_info or detect_tts_backend()
    if not info.get("available"):
        raise RuntimeError(info.get("install_hint", "未找到可用的本地中文配音引擎。"))

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    backend = info["backend"]
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("缺少 ffmpeg，无法转换或合成配音音频。")

    if backend == "edge-tts":
        tmp_mp3 = output_wav.with_suffix(".mp3")
        subprocess.run(
            [info["command"], "--voice", info["voice"], "--text", text, "--write-media", str(tmp_mp3)],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [ffmpeg, "-y", "-i", str(tmp_mp3), "-ar", "44100", "-ac", "1", str(output_wav)],
            check=True,
            capture_output=True,
        )
        if tmp_mp3.exists():
            tmp_mp3.unlink()
    elif backend == "macos-say":
        tmp_aiff = output_wav.with_suffix(".aiff")
        subprocess.run(
            [info["command"], "-v", info["voice"], "-r", "195", "-o", str(tmp_aiff), text],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            [ffmpeg, "-y", "-i", str(tmp_aiff), "-ar", "44100", "-ac", "1", str(output_wav)],
            check=True,
            capture_output=True,
        )
        if tmp_aiff.exists():
            tmp_aiff.unlink()
    else:
        raise RuntimeError(f"不支持的配音后端: {backend}")

    duration = probe_media_duration(output_wav)
    if duration <= 0.05:
        raise RuntimeError(f"TTS 后端 {backend} 未生成有效人声（时长 {duration}s），请检查语音权限或改用 edge-tts / --voice。")
    return output_wav, duration
