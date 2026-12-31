"""Original portrait card and news rendering shared by old course and photo entry points."""
from __future__ import annotations
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any
from engine.course_audio import _concat_wav_with_silence

BREATH_PAD_SEC = 0.35


def _parse_slide_overrides(raw_items: list[str] | None) -> dict[int, Path]:
    mapping: dict[int, Path] = {}
    for item in raw_items or []:
        if "=" not in item:
            raise ValueError(f"--slide-image 格式错误（应为 页码=路径）: {item}")
        idx_str, path_str = item.split("=", 1)
        idx = int(idx_str.strip())
        p = Path(path_str.strip()).expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"指定的第 {idx} 页图片不存在: {p}")
        mapping[idx] = p
    return mapping


def build_course_brief(
    *,
    raw_text: str,
    template: dict[str, Any],
    assets_dir: Path | None = None,
    slide_overrides: dict[int, Path] | None = None,
    title: str = "",
) -> tuple[Any, list[Path]]:
    """构建课件动效分镜，优先匹配 assets 图片，缺图自动标注渲染补齐与生图提示词。"""
    from engine.assets import scan_user_assets
    from engine.brief import SlideBeat, VideoBrief, extract_emphasis, split_raw_copy
    segments = split_raw_copy(raw_text)
    scanned = scan_user_assets(assets_dir) if assets_dir and assets_dir.is_dir() else {"images": [], "audios": []}
    user_images = scanned["images"]
    overrides = slide_overrides or {}
    variant = template.get("renderer_variant", "academy_slide")
    default_dur = float(template.get("motion", {}).get("default_beat_sec", 3.8))

    beats: list[SlideBeat] = []
    img_cursor = 0
    for idx, seg in enumerate(segments, start=1):
        clean_seg = re.sub(r"^(?:第[一二三四五六七八九十0-9]+[、,，:：]?\s*|[0-9]+[、.．]\s*)", "", seg).strip()
        highlight, strike = extract_emphasis(clean_seg)
        role = "hook" if idx == 1 else ("news_card" if variant == "news_flash" else "point")
        badge = f"热点 {idx:02d}" if variant == "news_flash" else f"STEP {idx:02d}" if idx > 1 else "开篇提问"

        # 拆出标题与要点副文，避免单行过挤
        headline = clean_seg
        body = ""
        if "，" in clean_seg and len(clean_seg) > 16:
            head, tail = clean_seg.split("，", 1)
            headline = head.strip("。！？")
            body = tail.strip()

        chosen_img: Path | None = None
        if idx in overrides:
            chosen_img = overrides[idx]
        elif img_cursor < len(user_images):
            chosen_img = user_images[img_cursor]
            img_cursor += 1

        if chosen_img is not None:
            image_source = f"user_asset:{chosen_img.name}"
            image_prompt = ""
        elif variant == "whiteboard_sketch":
            image_source = "whiteboard_svg"
            image_prompt = f"纯白手绘白板简笔画插图，黑线流程框与红笔圈重点，主题：{headline}，无乱码文字，竖屏构图"
        else:
            image_source = "auto_card"
            image_prompt = f"极简现代干货主题配图，聚焦「{highlight or headline[:10]}」，留白充足，适合 9:16 图文卡片"

        est_dur = round(max(2.6, min(6.5, max(default_dur, len(seg) / 4.8 + BREATH_PAD_SEC))), 2)
        beats.append(
            SlideBeat(
                index=idx,
                role=role,
                headline=headline,
                body=body,
                highlight=highlight,
                strike_text=strike,
                badge=badge,
                narration=seg,
                duration_sec=est_dur,
                image_path=str(chosen_img) if chosen_img else None,
                image_source=image_source,
                image_prompt=image_prompt,
            )
        )

    audio_mode = template.get("audio", {}).get("mode", "voiceover_with_bgm")
    brief = VideoBrief(
        title=title or (segments[0][:18] if segments else "PPT图文动效微课"),
        skill=template.get("skill","ppt-motion-course"),
        template_id=template["id"],
        source_text=raw_text.strip(),
        audio_mode=audio_mode,
        beats=beats,
        metadata={
            "style_code": template["style_code"],
            "display_name": template["display_name"],
            "user_images_used": sum(1 for b in beats if b.image_path),
            "auto_cards_generated": sum(1 for b in beats if not b.image_path),
        },
    )
    brief.recompute_timeline()
    return brief, scanned["audios"]


def _write_missing_image_prompts(out_dir: Path, brief: Any) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# 缺图页面自动补卡与可选生图提示词｜{brief.title}",
        "",
        "> 下方页面已自动使用统一风格的动态课件卡片 / 白板手绘 SVG 兜底；如果你还想换成氛围插画或新闻实图，直接复制对应提示词生成图片放入 `assets/` 后重跑即可。",
        "",
    ]
    missing = [b for b in brief.beats if not b.image_path]
    if not missing:
        lines.append("所有页面均已命中 `assets/` 中的现成图片，无需补图。")
    else:
        for b in missing:
            lines.append(f"- **第 {b.index:02d} 页（当前兜底：`{b.image_source}`）**：`{b.image_prompt}`")
    lines.append("")
    path = out_dir / "MISSING_IMAGE_PROMPTS.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _align_voiceover_and_timeline(
    *,
    brief: Any,
    out_dir: Path,
    voice_file: Path | None,
    scanned_audios: list[Path],
    tts: str = "local",
) -> tuple[Path, dict[str, Any]]:
    """生成或读取真实配音，并严格按 ffprobe 实测时长重算每页切页时间轴。"""
    from engine.assets import probe_media_duration, synthesize_tts_segment
    from engine.course_audio import stock_voice
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    # 1) 优先使用显式传入或 assets/ 里的用户自有整轨录音
    chosen_voice = voice_file or (scanned_audios[0] if scanned_audios else None)
    if chosen_voice is not None:
        if not chosen_voice.is_file():
            raise FileNotFoundError(f"指定的录音文件不存在: {chosen_voice}")
        total_sec = probe_media_duration(chosen_voice)
        weights = [max(len(b.narration or b.headline), 4) for b in brief.beats]
        weight_sum = float(sum(weights))
        for b, w in zip(brief.beats, weights):
            b.duration_sec = round(max(1.2, total_sec * (w / weight_sum)), 3)
        brief.recompute_timeline()
        # 微调末页，确保总时长与实测录音完全一致
        drift = round(total_sec - brief.total_duration_sec, 3)
        if brief.beats and abs(drift) > 0.01:
            brief.beats[-1].duration_sec = round(max(0.8, brief.beats[-1].duration_sec + drift), 3)
            brief.recompute_timeline()
        return chosen_voice.resolve(), {
            "voice_source": f"user_audio:{chosen_voice.name}",
            "aligned_by": "ffprobe_proportional_weights",
            "measured_audio_sec": total_sec,
        }

    # No implicit network fallback, even if an online voice is already installed.
    backend = stock_voice(tts == "edge")

    seg_records: list[tuple[Path, float]] = []
    for beat in brief.beats:
        spoken = (beat.narration or beat.headline).strip()
        seg_wav = audio_dir / f"voice-{beat.index:02d}.wav"
        _, seg_dur = synthesize_tts_segment(spoken, seg_wav, backend_info=backend)
        beat.duration_sec = round(seg_dur + BREATH_PAD_SEC, 3)
        seg_records.append((seg_wav, seg_dur))

    brief.recompute_timeline()
    merged_wav = _concat_wav_with_silence(seg_records, audio_dir / "voice-full.wav", pad_sec=BREATH_PAD_SEC)
    measured = probe_media_duration(merged_wav)
    return merged_wav, {
        "voice_source": f"{backend['backend']}:{backend['voice']}",
        "aligned_by": "per_beat_ffprobe_exact",
        "measured_audio_sec": measured,
        "beat_durations_sec": [b.duration_sec for b in brief.beats],
    }


def _classic_pipeline(
    *,
    raw_text: str,
    template: dict[str, Any],
    out_dir: Path,
    assets_dir: Path | None = None,
    voice_file: Path | None = None,
    slide_images: list[str] | None = None,
    title: str = "",
    render: bool = False,
    scale: float = 1.0,
    fps: int | None = None,
    tts: str = "local",
) -> dict[str, Any]:
    from engine.assets import detect_chinese_font, detect_tts_backend, synthesize_bgm_wav
    from engine.qa import run_three_eye_qa, write_qa_manifest
    from engine.render import (
        compute_layout_boxes,
        render_mp4_with_pillow_ffmpeg,
        write_hyperframes_project,
    )

    if out_dir.exists() and any(out_dir.iterdir()):
        raise ValueError("请使用新的空目录，保留原工程")
    overrides = _parse_slide_overrides(slide_images)
    brief, scanned_audios = build_course_brief(
        raw_text=raw_text,
        template=template,
        assets_dir=assets_dir,
        slide_overrides=overrides,
        title=title,
    )

    prompts_md = _write_missing_image_prompts(out_dir, brief)
    font_info = detect_chinese_font()
    has_sub = bool(template.get("subtitle", {}).get("enabled", False))
    layout_boxes = compute_layout_boxes(template, has_subtitle=has_sub)

    if not render:
        project_files = write_hyperframes_project(out_dir=out_dir, brief=brief, template=template)
        pre_qa = run_three_eye_qa(
            brief=brief,
            template=template,
            font_info=font_info,
            layout_boxes=layout_boxes,
            mp4_path=None,
            render_backend="dry-run",
            extra_checks={
                "tts_probe": detect_tts_backend(),
                "user_images_used": brief.metadata["user_images_used"],
                "auto_cards_generated": brief.metadata["auto_cards_generated"],
            },
        )
        qa_path = write_qa_manifest(out_dir, pre_qa)
        return {
            "mode": "dry-run",
            "passed": pre_qa["passed"],
            "template_id": template["id"],
            "style": f"风格 {template['style_code']}｜{template['display_name']}",
            "duration_sec": brief.total_duration_sec,
            "outline_md": str(project_files["outline_md"]),
            "missing_image_prompts_md": str(prompts_md),
            "subtitles_srt": str(project_files["subtitles_srt"]),
            "index_html": str(project_files["index_html"]),
            "qa_manifest": str(qa_path),
            "mp4": None,
            "errors": pre_qa["errors"],
        }

    # 渲染前先做静态安全区与字体门禁
    pre_qa = run_three_eye_qa(
        brief=brief,
        template=template,
        font_info=font_info,
        layout_boxes=layout_boxes,
        mp4_path=None,
        render_backend="pre-render-gate",
    )
    if not pre_qa["passed"]:
        qa_path = write_qa_manifest(out_dir, pre_qa)
        return {
            "mode": "blocked",
            "passed": False,
            "template_id": template["id"],
            "qa_manifest": str(qa_path),
            "mp4": None,
            "errors": pre_qa["errors"],
        }

    require_vo = bool(template.get("audio", {}).get("require_voiceover", False))
    audio_dir = out_dir / "audio"
    audio_meta: dict[str, Any] = {}
    bgm_wav: Path | None = None

    if require_vo or voice_file is not None:
        primary_audio, audio_meta = _align_voiceover_and_timeline(
            brief=brief,
            out_dir=out_dir,
            voice_file=voice_file,
            scanned_audios=scanned_audios,
            tts=tts,
        )
        bgm_mood = template["audio"].get("bgm_mood", "warm_piano")
        bgm_wav = synthesize_bgm_wav(audio_dir / f"bgm-{bgm_mood}.wav", brief.total_duration_sec + 0.5, mood=bgm_mood)
    else:
        # 风格 C：热点新闻图文快讯默认节奏感纯 BGM
        bgm_mood = template["audio"].get("bgm_mood", "news_pulse")
        primary_audio = synthesize_bgm_wav(audio_dir / f"bgm-{bgm_mood}.wav", brief.total_duration_sec + 0.5, mood=bgm_mood)
        audio_meta = {"voice_source": "none_bgm_only", "bgm_mood": bgm_mood}

    # 用真实对齐后的时间轴写出最终 HTML 工程、大纲与精确 SRT 字幕
    project_files = write_hyperframes_project(out_dir=out_dir, brief=brief, template=template)

    mp4_path = render_mp4_with_pillow_ffmpeg(
        out_dir=out_dir,
        brief=brief,
        template=template,
        audio_path=primary_audio,
        bgm_path=bgm_wav,
        fps=fps,
        scale=scale,
    )

    final_qa = run_three_eye_qa(
        brief=brief,
        template=template,
        font_info=font_info,
        layout_boxes=layout_boxes,
        mp4_path=mp4_path,
        render_backend="pillow-ffmpeg",
        extra_checks={
            "audio_alignment": audio_meta,
            "user_images_used": brief.metadata["user_images_used"],
            "auto_cards_generated": brief.metadata["auto_cards_generated"],
            "scale": scale,
        },
    )
    qa_path = write_qa_manifest(out_dir, final_qa)
    return {
        "mode": "rendered",
        "passed": final_qa["passed"],
        "template_id": template["id"],
        "style": f"风格 {template['style_code']}｜{template['display_name']}",
        "duration_sec": brief.total_duration_sec,
        "outline_md": str(project_files["outline_md"]),
        "missing_image_prompts_md": str(prompts_md),
        "subtitles_srt": str(project_files["subtitles_srt"]),
        "index_html": str(project_files["index_html"]),
        "qa_manifest": str(qa_path),
        "mp4": str(mp4_path),
        "audio_alignment": audio_meta,
        "media_probe": final_qa["media_probe"],
        "errors": final_qa["errors"],
    }
