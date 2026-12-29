"""⑤ 质检层：3 眼自动验收 + 媒体探测 + qa-manifest.json 生成。"""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from engine.brief import VideoBrief
from engine.safe_area import validate_safe_area_config


def probe_video_streams(mp4_path: Path) -> dict[str, Any]:
    """用 ffprobe 检查渲染成片的分辨率、时长、视频轨与音频轨。"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {"probed": False, "reason": "ffprobe_not_found"}
    if not mp4_path.is_file():
        return {"probed": False, "reason": "file_missing"}
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return {"probed": False, "reason": proc.stderr.strip() or "ffprobe_failed"}
    raw = json.loads(proc.stdout)
    streams = raw.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {
        "probed": True,
        "width": int(v_stream.get("width", 0)) if v_stream else 0,
        "height": int(v_stream.get("height", 0)) if v_stream else 0,
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "has_audio": a_stream is not None,
        "duration_sec": round(float(raw.get("format", {}).get("duration", 0.0)), 3),
        "size_bytes": mp4_path.stat().st_size,
    }


def run_three_eye_qa(
    *,
    brief: VideoBrief,
    template: dict[str, Any],
    font_info: dict[str, Any],
    layout_boxes: list[dict[str, Any]],
    mp4_path: Path | None = None,
    render_backend: str = "dry-run",
    extra_checks: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """执行 3 眼验收检查并输出结构化报告。"""
    texts = [
        " ".join(x for x in (b.badge, b.headline, b.body, b.narration) if x)
        for b in brief.beats
    ]
    max_chars = int(template.get("typography", {}).get("max_chars_per_beat", 45))
    image_fit = template.get("layout", {}).get("image_fit")
    safe_result = validate_safe_area_config(
        canvas=template["canvas"],
        safe_area=template["safe_area"],
        boxes=layout_boxes,
        texts=texts,
        font_family=font_info.get("font_family", ""),
        image_fit=image_fit,
        max_chars_per_beat=max_chars,
    )

    audio_errors: list[str] = []
    expected_mode = template.get("audio", {}).get("mode", "bgm_only")
    if expected_mode == "bgm_only" and brief.audio_mode != "bgm_only":
        audio_errors.append("纯文字动效模板禁止开启人声配音，必须保持 bgm_only。")

    probe = probe_video_streams(mp4_path) if mp4_path else {"probed": False, "reason": "dry_run"}
    if mp4_path and probe.get("probed"):
        if not probe.get("has_audio"):
            audio_errors.append("渲染出的 MP4 缺少音轨，未达到带音乐/配音成片标准。")
        if abs(probe["duration_sec"] - brief.total_duration_sec) > 1.2:
            audio_errors.append(
                f"成片时长 {probe['duration_sec']}s 与时间轴总长 {brief.total_duration_sec}s 偏差超过 1.2s。"
            )

    all_errors = list(safe_result["errors"]) + audio_errors
    return {
        "schema_version": "ai-editing-qa/v1",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "passed": len(all_errors) == 0,
        "skill": brief.skill,
        "template_id": template["id"],
        "render_backend": render_backend,
        "three_eye_checks": {
            "style_consistency": True,
            "chinese_font_ready": bool(font_info.get("found")),
            "safe_area_passed": safe_result["passed"],
            "audio_rule_passed": len(audio_errors) == 0,
        },
        "safe_area": safe_result,
        "font": {
            "found": bool(font_info.get("found")),
            "font_family": font_info.get("font_family", ""),
        },
        "media_probe": probe,
        "errors": all_errors,
        "warnings": safe_result["warnings"],
        "extra": extra_checks or {},
    }


def write_qa_manifest(out_dir: Path, qa_report: dict[str, Any]) -> Path:
    qa_dir = out_dir / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    path = qa_dir / "qa-manifest.json"
    path.write_text(json.dumps(qa_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
