"""Subtitle parsing, local audio passthrough and ordinary Chinese narration."""
from __future__ import annotations
import json
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path


def split_copy(text):
    cues = []
    for part in re.split(r"(?<=[。！？!?；])|[\r\n]+", text.strip()):
        part = part.strip()
        while len(part) > 32:
            breaks = [m.end() for m in re.finditer("[，,、：: ]", part[:32]) if m.end() >= 9]
            i = breaks[-1] if breaks else 28
            cues.append(part[:i].strip())
            part = part[i:].strip()
        if part:
            cues.append(part)
    return cues


def read_srt(path):
    def seconds(s):
        if not re.fullmatch(r"\d+:[0-5]\d:[0-5]\d[,.]\d{3}", s):
            raise ValueError("请使用标准 SRT 时间码")
        h, m, sec = s.replace(",", ".").split(":")
        return round(3600*int(h)+60*int(m)+float(sec), 3)

    rows = []
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").strip()):
        lines = block.strip().splitlines()
        if len(lines) < 3 or "-->" not in lines[1]:
            raise ValueError("SRT 缺少序号、时间码或正文")
        start, end = [seconds(x.strip()) for x in lines[1].split("-->")]
        words = "\n".join(lines[2:]).strip()
        if not words or start >= end or (rows and start < rows[-1]["end"]):
            raise ValueError("字幕时间重叠、倒序或存在空行")
        rows.append(dict(start=start, end=end, text=words))
    return rows


def srt_content(rows):
    def stamp(t):
        hours, r = divmod(round(t*1000), 3600000)
        minutes, r = divmod(r, 60000)
        sec, ms = divmod(r, 1000)
        return f"{hours:02}:{minutes:02}:{sec:02},{ms:03}"

    return "\n".join(f"{n}\n{stamp(q['start'])} --> {stamp(q['end'])}\n{q['text']}\n"
                     for n, q in enumerate(rows, 1))


def read_voice(file):
    stream = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=codec_name,duration:format=duration", "-of", "json", str(file.resolve())
    ]))
    if not stream["streams"]:
        raise ValueError("输入文件没有音轨")
    a = stream["streams"][0]
    dur = float(a.get("duration") or stream["format"].get("duration") or 0)
    if dur <= 0:
        raise ValueError("音频时长无效")
    return a["codec_name"], dur


def pack_voice(file, dest):
    codec, duration = read_voice(file)
    args = ["-c:a", "copy"] if codec == "aac" else ["-c:a", "aac", "-b:a", "192k"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-n", "-i", str(file.resolve()),
                    "-map", "0:a:0", "-vn", "-map_metadata", "-1", "-map_chapters", "-1",
                    *args, str(dest)], check=True)
    return duration


def stock_voice(allow_edge):
    if allow_edge:
        if engine := shutil.which("edge-tts"):
            return dict(available=True, backend="edge-tts", command=engine, voice="zh-CN-YunxiNeural")
        raise RuntimeError("使用在线普通配音需要先安装 edge-tts")
    if engine := shutil.which("say"):
        voices = subprocess.check_output([engine, "-v", "?"], text=True)
        for line in voices.splitlines():
            if "zh_CN" in line and line.split()[0] == "Tingting":
                return dict(available=True, backend="macos-say", command=engine, voice="Tingting")
    raise RuntimeError("缺少本地普通话音色，请用 --voice 导入现成讲解，或同意联网后指定 --tts edge")


def estimate(words, duration):
    weights = [max(3, len(re.sub(r"\s", "", w))) for w in words]
    total = sum(weights)
    duration = duration or max(2, total/4.8)
    start, cues, offset = 0, [], 0
    for w, weight in zip(words, weights):
        offset += weight
        end = round(duration*offset/total, 3)
        cues.append(dict(text=w, start=start, end=end))
        start = end
    return cues, duration


def timeline(words, subtitles, file, render, out, tts, concat, voice_picker=stock_voice):
    dest = out/"narration.m4a"
    if file:
        duration = pack_voice(file, dest) if render else read_voice(file)[1]
        if subtitles:
            if subtitles[-1]["end"] > duration + .09 or duration-subtitles[-1]["end"] > max(2, duration*.1):
                raise ValueError("字幕与音轨时长不相符，请核对是否为同一段讲解")
            return subtitles, duration, {"voice_source": "user_audio", "timing": "srt"}
        cues, duration = estimate(words, duration)
        return cues, duration, {"voice_source": "user_audio", "timing": "estimated_weights"}
    if not render:
        if subtitles:
            return subtitles, subtitles[-1]["end"], {"voice_source": "pending", "timing": "srt"}
        cues, duration = estimate(words, None)
        return cues, duration, {"voice_source": "stock_pending", "timing": "estimate"}
    if subtitles:
        raise ValueError("请通过 --voice 提供与 SRT 配套的音轨，生成普通配音可只传文案或分镜")
    from engine.assets import synthesize_tts_segment
    backend = voice_picker(tts == "edge")
    with tempfile.TemporaryDirectory() as work:
        segments, cues, pos = [], [], 0
        for i, line in enumerate(words):
            seg = synthesize_tts_segment(line.replace("\n", ""), Path(work)/f"{i}.wav", backend)
            segments.append(seg)
            end = round(pos+seg[1]+.24, 3)
            cues.append(dict(text=line, start=pos, end=end))
            pos = end
        duration = pack_voice(concat(segments, Path(work)/"all.wav", pad_sec=.24), dest)
        cues[-1]["end"] = duration
    return cues, duration, {"voice_source": backend["backend"], "timing": "measured_segments"}


def _concat_wav_with_silence(segments: list[tuple[Path, float]], out_wav: Path, pad_sec: float = 0.35) -> Path:
    """将逐页配音 WAV 与呼吸停顿精确拼接为一整条 44.1kHz 单声道配音轨。"""
    sample_rate = 44100
    pad_bytes = b"\x00\x00" * int(round(sample_rate * pad_sec))
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sample_rate)
        for wav_path, _dur in segments:
            with wave.open(str(wav_path), "rb") as in_wf:
                out_wf.writeframes(in_wf.readframes(in_wf.getnframes()))
            out_wf.writeframes(pad_bytes)
    return out_wav
