"""公共视频确定性分析底座（FFprobe + FFmpeg 抽帧/音轨 + Pillow 视觉量化）。

供 video-case-auditor（审片 + 爆款风格蒸馏）及后续实拍/口播/切片关卡共享复用。
完全本地离线执行、零外部网络请求、零私有路径。
"""

from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"缺少系统依赖 `{name}`，请先安装 FFmpeg（如 macOS 执行 `brew install ffmpeg`）。")
    return path


def probe_video_metadata(video_path: Path) -> dict[str, Any]:
    """用 ffprobe 提取视频分辨率、画幅比例、帧率、时长与音视频轨元数据。"""
    if not video_path.is_file():
        raise FileNotFoundError(f"视频文件不存在: {video_path}")
    ffprobe = _require_bin("ffprobe")
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe 解析失败: {proc.stderr.strip()}")
    raw = json.loads(proc.stdout)
    streams = raw.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if v_stream is None:
        raise RuntimeError("输入文件不包含有效视频轨。")

    width = int(v_stream.get("width", 0))
    height = int(v_stream.get("height", 0))
    # 兼容手机竖拍带 rotate 元数据的情况
    rotation = 0
    for side in v_stream.get("side_data_list", []):
        if "rotation" in side:
            rotation = abs(int(side["rotation"]))
    if rotation in (90, 270):
        width, height = height, width

    fps = 0.0
    rate_str = str(v_stream.get("r_frame_rate", "0/1"))
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 2)

    duration = round(float(raw.get("format", {}).get("duration", 0.0)), 3)
    ratio = round(width / float(height), 3) if height > 0 else 0.0
    if abs(ratio - (9 / 16)) <= 0.08:
        aspect_label = "9:16"
    elif abs(ratio - (16 / 9)) <= 0.12:
        aspect_label = "16:9"
    elif abs(ratio - 1.0) <= 0.08:
        aspect_label = "1:1"
    elif height > width:
        aspect_label = "vertical_other"
    else:
        aspect_label = "horizontal_other"

    return {
        "file_name": video_path.name,
        "size_bytes": video_path.stat().st_size,
        "width": width,
        "height": height,
        "aspect_ratio": ratio,
        "aspect_label": aspect_label,
        "fps": fps,
        "duration_sec": duration,
        "video_codec": v_stream.get("codec_name", ""),
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name", "") if a_stream else None,
        "audio_sample_rate": int(a_stream.get("sample_rate", 0)) if a_stream else 0,
    }


def extract_key_frames(
    video_path: Path,
    frames_dir: Path,
    duration_sec: float,
    *,
    sample_count: int = 8,
) -> list[dict[str, Any]]:
    """按前 3 秒钩子加密 + 全片均匀采样提取 PNG 关键帧。"""
    ffmpeg = _require_bin("ffmpeg")
    frames_dir.mkdir(parents=True, exist_ok=True)
    dur = max(duration_sec, 0.5)

    # 前 3 秒强制采 3 帧（钩子区）+ 其余时段均匀采样
    timestamps: list[float] = []
    for t in (0.4, 1.5, 2.7):
        if t < dur - 0.1:
            timestamps.append(round(t, 2))
    remaining = max(2, sample_count - len(timestamps))
    start_after = min(3.2, dur * 0.25)
    span = max(0.2, dur - start_after - 0.2)
    for idx in range(remaining):
        ts = round(start_after + span * (idx / float(max(remaining - 1, 1))), 2)
        if ts < dur - 0.05 and (not timestamps or abs(ts - timestamps[-1]) >= 0.35):
            timestamps.append(ts)
    if not timestamps:
        timestamps = [round(dur * 0.5, 2)]

    results: list[dict[str, Any]] = []
    for idx, ts in enumerate(timestamps, start=1):
        out_png = frames_dir / f"frame-{idx:02d}-{ts:.2f}s.png"
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                str(ts),
                "-i",
                str(video_path),
                "-vframes",
                "1",
                "-vf",
                "scale='min(540,iw)':-2",
                "-update",
                "1",
                str(out_png),
            ],
            capture_output=True,
            check=False,
        )
        if out_png.is_file():
            results.append({"index": idx, "timestamp_sec": ts, "path": str(out_png)})
    return results


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def analyze_frames_visual(frames: list[dict[str, Any]], duration_sec: float) -> dict[str, Any]:
    """用 Pillow 量化抽帧的底色、视觉复杂度、画面载体信号、切镜节奏与手机安全区边缘占用。"""
    try:
        from PIL import Image, ImageChops, ImageStat
    except ImportError as exc:
        raise RuntimeError("缺少 Pillow，请运行 `pip install Pillow` 后再执行视觉分析。") from exc

    if not frames:
        return {
            "frame_count": 0,
            "dominant_bg_hex": "#000000",
            "background_tone": "unknown",
            "avg_visual_complexity": 0.0,
            "estimated_visual_carrier": "unknown",
            "estimated_cut_count": 0,
            "avg_shot_duration_sec": round(duration_sec, 2),
            "safe_area_edge_risks": [],
        }

    bg_samples: list[tuple[int, int, int]] = []
    complexities: list[float] = []
    border_densities = {"top": [], "bottom": [], "right": []}
    prev_small = None
    major_changes = 0
    hook_changes = 0

    for item in frames:
        im = Image.open(item["path"]).convert("RGB")
        w, h = im.size
        small = im.resize((90, 160))

        # 采样四边留白区域推算主导底色
        pixels = list(small.getdata())
        # 量化到 16 级桶找众数底色
        buckets: dict[tuple[int, int, int], int] = {}
        for r, g, b in pixels:
            key = ((r // 16) * 16, (g // 16) * 16, (b // 16) * 16)
            buckets[key] = buckets.get(key, 0) + 1
        dom_rgb = max(buckets.items(), key=lambda kv: kv[1])[0]
        bg_samples.append(dom_rgb)

        # 用像素标准差 + 唯一颜色桶比例量化视觉复杂度（纯文字/极简卡片很低，实拍/复杂画面很高）
        stat = ImageStat.Stat(small)
        stddev_avg = sum(stat.stddev) / 3.0
        unique_ratio = len(buckets) / 120.0
        complexity = round(min(1.0, (stddev_avg / 75.0) * 0.65 + min(unique_ratio, 1.0) * 0.35), 3)
        complexities.append(complexity)

        # 检测顶部 15%、底部 22%、右侧 15% 与主导底色明显不同的高反差像素占比（评估压字/水印/贴边风险）
        def _zone_contrast_ratio(box: tuple[int, int, int, int]) -> float:
            crop = small.crop(box)
            pts = list(crop.getdata())
            if not pts:
                return 0.0
            diff_cnt = sum(
                1
                for r, g, b in pts
                if abs(r - dom_rgb[0]) + abs(g - dom_rgb[1]) + abs(b - dom_rgb[2]) > 95
            )
            return diff_cnt / float(len(pts))

        sw, sh = small.size
        border_densities["top"].append(_zone_contrast_ratio((0, 0, sw, max(1, int(sh * 0.15)))))
        border_densities["bottom"].append(_zone_contrast_ratio((0, int(sh * 0.78), sw, sh)))
        border_densities["right"].append(_zone_contrast_ratio((int(sw * 0.85), int(sh * 0.15), sw, int(sh * 0.78))))

        if prev_small is not None:
            diff = ImageChops.difference(small, prev_small)
            diff_mean = sum(ImageStat.Stat(diff).mean) / 3.0
            if diff_mean >= 14.0:
                major_changes += 1
                if float(item["timestamp_sec"]) <= 3.5:
                    hook_changes += 1
        prev_small = small

    avg_bg = (
        int(sum(c[0] for c in bg_samples) / len(bg_samples)),
        int(sum(c[1] for c in bg_samples) / len(bg_samples)),
        int(sum(c[2] for c in bg_samples) / len(bg_samples)),
    )
    luma = 0.299 * avg_bg[0] + 0.587 * avg_bg[1] + 0.114 * avg_bg[2]
    if luma < 65:
        bg_tone = "dark"
    elif luma > 210:
        bg_tone = "light_warm" if avg_bg[0] >= avg_bg[2] + 6 else "light_clean"
    else:
        bg_tone = "mid_saturated"

    avg_comp = round(sum(complexities) / len(complexities), 3)
    # 依据颜色桶与方差区分画面载体粗分类
    if avg_comp <= 0.36:
        carrier = "pure_text_or_minimal_card"
    elif avg_comp <= 0.62:
        carrier = "slide_card_or_graphic"
    else:
        carrier = "live_action_or_rich_visual"

    est_shots = max(1, major_changes + 1)
    avg_shot_sec = round(duration_sec / float(est_shots), 2)

    edge_risks: list[str] = []
    avg_top = round(sum(border_densities["top"]) / len(border_densities["top"]), 3)
    avg_bottom = round(sum(border_densities["bottom"]) / len(border_densities["bottom"]), 3)
    avg_right = round(sum(border_densities["right"]) / len(border_densities["right"]), 3)

    # 仅在极简/卡片背景上做显著边缘侵入预警（满屏实拍天然铺满四周）
    if carrier != "live_action_or_rich_visual":
        if avg_top > 0.28:
            edge_risks.append(f"顶部 15% 区域存在较高前景占比 ({avg_top:.0%})，可能有压状态栏或顶部水印风险")
        if avg_bottom > 0.30:
            edge_risks.append(f"底部 22% 区域存在较高前景占比 ({avg_bottom:.0%})，可能压底部简介/字幕越界")
        if avg_right > 0.28:
            edge_risks.append(f"右侧 15% 区域存在较高前景占比 ({avg_right:.0%})，可能被点赞评论按钮遮挡")

    return {
        "frame_count": len(frames),
        "dominant_bg_hex": _rgb_to_hex(avg_bg),
        "background_tone": bg_tone,
        "avg_visual_complexity": avg_comp,
        "estimated_visual_carrier": carrier,
        "estimated_cut_count": major_changes,
        "hook_3s_cut_count": hook_changes,
        "avg_shot_duration_sec": avg_shot_sec,
        "edge_contrast_ratios": {
            "top_15pct": avg_top,
            "bottom_22pct": avg_bottom,
            "right_15pct": avg_right,
        },
        "safe_area_edge_risks": edge_risks,
    }


def analyze_audio_track(video_path: Path, work_dir: Path, has_audio: bool) -> dict[str, Any]:
    """抽取 16kHz 单声道 WAV，用确定性信号特征分析音量、静音比、瞬态节拍与人声调制指标。"""
    if not has_audio:
        return {
            "has_audio": False,
            "is_silent": True,
            "rms_dbfs": -96.0,
            "active_frame_ratio": 0.0,
            "pause_transition_rate": 0.0,
            "estimated_bpm": 0,
            "estimated_audio_carrier": "silent",
            "confidence": "high",
            "note": "文件不包含音轨。",
        }

    ffmpeg = _require_bin("ffmpeg")
    work_dir.mkdir(parents=True, exist_ok=True)
    wav_path = work_dir / "audio-probe-16k.wav"
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-t",
            "60",
            str(wav_path),
        ],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 or not wav_path.is_file():
        return {
            "has_audio": True,
            "is_silent": True,
            "rms_dbfs": -96.0,
            "active_frame_ratio": 0.0,
            "pause_transition_rate": 0.0,
            "estimated_bpm": 0,
            "estimated_audio_carrier": "unreadable",
            "confidence": "low",
            "note": "音频解码失败。",
        }

    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        raw_bytes = wf.readframes(wf.getnframes())

    sample_count = len(raw_bytes) // 2
    if sample_count < sr // 4:
        return {
            "has_audio": True,
            "is_silent": True,
            "rms_dbfs": -96.0,
            "active_frame_ratio": 0.0,
            "pause_transition_rate": 0.0,
            "estimated_bpm": 0,
            "estimated_audio_carrier": "silent",
            "confidence": "high",
            "note": "音轨过短或为空。",
        }

    samples = struct.unpack(f"<{sample_count}h", raw_bytes)
    # 50ms 窗能量与过零率分析
    win = max(1, int(sr * 0.05))
    energies: list[float] = []
    zcrs: list[float] = []
    sq_sum = 0.0
    for i in range(0, sample_count - win, win):
        seg = samples[i : i + win]
        e = math.sqrt(sum(float(x) * float(x) for x in seg) / len(seg)) / 32768.0
        energies.append(e)
        sq_sum += e * e
        zc = sum(1 for a, b in zip(seg, seg[1:]) if (a >= 0) != (b >= 0)) / float(len(seg))
        zcrs.append(zc)

    overall_rms = math.sqrt(sq_sum / max(len(energies), 1))
    rms_dbfs = round(20.0 * math.log10(max(overall_rms, 1e-6)), 2)
    if rms_dbfs < -48.0:
        return {
            "has_audio": True,
            "is_silent": True,
            "rms_dbfs": rms_dbfs,
            "active_frame_ratio": 0.0,
            "pause_transition_rate": 0.0,
            "estimated_bpm": 0,
            "estimated_audio_carrier": "silent",
            "confidence": "high",
            "note": "存在音轨但近乎全静音（低于 -48 dBFS）。",
        }

    # 计算活跃比例、句间呼吸停顿切换频次（人声口播的显著特征）及节拍瞬态
    peak_e = max(energies) or 1e-6
    active_thresh = max(0.015, peak_e * 0.14)
    active_flags = [e >= active_thresh for e in energies]
    active_ratio = round(sum(1 for f in active_flags if f) / float(len(active_flags)), 3)

    transitions = sum(1 for a, b in zip(active_flags, active_flags[1:]) if a != b)
    dur_sec = max(len(energies) * 0.05, 0.5)
    pause_rate = round(transitions / dur_sec, 3)

    # 能量峰估计节拍（BPM）
    onsets = 0
    for prev_e, cur_e in zip(energies, energies[1:]):
        if cur_e > prev_e * 1.45 and cur_e > active_thresh:
            onsets += 1
    est_bpm = int(min(180, max(60, round((onsets / dur_sec) * 60.0)))) if onsets > 2 else 0

    avg_zcr = round(sum(zcrs) / max(len(zcrs), 1), 4)
    # 音轨能量动态范围：连续 BGM 活跃度高且极少全静音断点；纯干声/明显口播存在高频停顿切换与较高过零方差
    if active_ratio >= 0.86 and pause_rate <= 0.75:
        carrier = "bgm_dominant"
        confidence = "medium"
        note = "连续稳态音轨（高活跃度、低停顿切换），高度符合纯 BGM 或强音乐底轨特征；是否夹杂人声建议结合听审或 ASR 复核。"
    elif pause_rate >= 1.4 or (active_ratio < 0.78 and avg_zcr > 0.055):
        carrier = "speech_or_voiceover_likely"
        confidence = "medium"
        note = "检测到明显句间停顿与语音调制特征，高度疑似包含人声配音或口播。"
    else:
        carrier = "mixed_audio"
        confidence = "low"
        note = "音轨兼具背景音乐与动态起伏特征（可能是人声+BGM 混音或强顿挫鼓点），建议复核声音载体。"

    return {
        "has_audio": True,
        "is_silent": False,
        "rms_dbfs": rms_dbfs,
        "active_frame_ratio": active_ratio,
        "pause_transition_rate": pause_rate,
        "avg_zero_crossing_rate": avg_zcr,
        "estimated_bpm": est_bpm,
        "estimated_audio_carrier": carrier,
        "confidence": confidence,
        "note": note,
    }


def analyze_video_full(video_path: Path, out_dir: Path, *, sample_count: int = 8) -> dict[str, Any]:
    """一键运行完整 4 层基础物理与信号分析（通常 2–6 秒完成）。"""
    meta = probe_video_metadata(video_path)
    frames = extract_key_frames(video_path, out_dir / "frames", meta["duration_sec"], sample_count=sample_count)
    visual = analyze_frames_visual(frames, meta["duration_sec"])
    audio = analyze_audio_track(video_path, out_dir / "probe_tmp", meta["has_audio"])
    return {
        "schema_version": "aixiao-cut-video-probe/v1",
        "media": meta,
        "frames": frames,
        "visual": visual,
        "audio": audio,
    }
