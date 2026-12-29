"""④ 渲染与编排层：HyperFrames HTML 工程生成 + Pillow/FFmpeg 高清渲染桥接。

默认 dry-run 只生成可审阅工程与大纲，显式传入 render=True 才执行真实 MP4 渲染。
"""

from __future__ import annotations

import html
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

from engine.assets import detect_chinese_font, probe_media_duration
from engine.brief import SlideBeat, VideoBrief
from engine.safe_area import SafeBox, compute_safe_box

HYPERFRAMES_VERSION = "0.6.97"


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    if len(cleaned) != 6:
        return (24, 24, 28)
    return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    minutes = (ms_total % 3_600_000) // 60_000
    secs = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_srt(brief: VideoBrief) -> str:
    """为有声课件/带字幕视频生成同步 SRT 字幕文件。"""
    brief.recompute_timeline()
    blocks: list[str] = []
    for beat in brief.beats:
        caption = (beat.narration or beat.headline).strip()
        if not caption:
            continue
        blocks.append(
            f"{beat.index}\n"
            f"{_format_srt_ts(beat.start_sec)} --> {_format_srt_ts(beat.end_sec)}\n"
            f"{caption}\n"
        )
    return "\n".join(blocks)


def compute_layout_boxes(template: dict[str, Any], has_subtitle: bool = False) -> list[dict[str, Any]]:
    """根据模板安全区推导所有主视觉/文字/字幕元素的严格边界框（像素）。"""
    width = int(template["canvas"]["width"])
    height = int(template["canvas"]["height"])
    safe: SafeBox = compute_safe_box(width, height, template["safe_area"])
    pad = int(round(safe.safe_width * 0.04))
    inner_x = safe.left + pad
    inner_w = safe.safe_width - pad * 2

    if has_subtitle:
        sub_h = int(round(safe.safe_height * 0.14))
        main_h = safe.safe_height - sub_h - pad * 2
        return [
            {
                "label": "main_stage",
                "x": inner_x,
                "y": safe.top + pad,
                "w": inner_w,
                "h": main_h,
            },
            {
                "label": "subtitle_bar",
                "x": inner_x,
                "y": safe.bottom - sub_h - pad // 2,
                "w": inner_w,
                "h": sub_h,
            },
        ]

    return [
        {
            "label": "main_typography",
            "x": inner_x,
            "y": safe.top + pad,
            "w": inner_w,
            "h": safe.safe_height - pad * 2,
        }
    ]


def _render_headline_html(beat: SlideBeat, palette: dict[str, str]) -> str:
    escaped = html.escape(beat.headline)
    if beat.strike_text and beat.strike_text in beat.headline:
        st = html.escape(beat.strike_text)
        escaped = escaped.replace(
            st,
            f"<span class='strike-word' style='text-decoration:line-through;opacity:0.65;'>{st}</span>",
            1,
        )
    if beat.highlight and beat.highlight in beat.headline:
        hl = html.escape(beat.highlight)
        accent = html.escape(palette.get("accent", "#C00000"))
        escaped = escaped.replace(
            hl,
            f"<span class='accent-word' style='color:{accent};'>{hl}</span>",
            1,
        )
    return escaped


def build_hyperframes_html(
    *,
    brief: VideoBrief,
    template: dict[str, Any],
    font_css: str,
    align_override: str | None = None,
) -> str:
    """生成完整自包含、可在浏览器预览或交给 HyperFrames CLI 渲染的 HTML5 工程。"""
    brief.recompute_timeline()
    width = int(template["canvas"]["width"])
    height = int(template["canvas"]["height"])
    safe = compute_safe_box(width, height, template["safe_area"])
    palette = template["palette"]
    layout = template.get("layout", {})
    align = align_override or layout.get("text_align", "center")
    variant = template.get("renderer_variant", "warm_book")
    show_subtitle = bool(template.get("subtitle", {}).get("enabled", False))

    bg = html.escape(palette.get("background", "#FAF6F0"))
    fg = html.escape(palette.get("text", "#1A1A1A"))
    accent = html.escape(palette.get("accent", "#B8292F"))
    muted = html.escape(palette.get("muted", "#6B6B6B"))
    card_bg = html.escape(palette.get("card_bg", "#FFFFFF"))

    beats_html: list[str] = []
    for beat in brief.beats:
        badge_html = (
            f"<div class='badge'>{html.escape(beat.badge)}</div>"
            if beat.badge
            else ""
        )
        indent_px = (beat.index - 1) * 34 if variant == "minimal_list" else 0
        media_html = ""
        if beat.image_path and Path(beat.image_path).is_file():
            media_html = (
                f"<div class='media-frame'><img src='{html.escape(Path(beat.image_path).as_uri())}' "
                f"alt='slide-{beat.index}' /></div>"
            )
        elif variant == "whiteboard_sketch":
            media_html = (
                "<div class='media-frame whiteboard-svg'>"
                "<svg viewBox='0 0 640 280' width='100%' height='100%'>"
                "<rect x='36' y='44' width='220' height='120' rx='18' fill='none' stroke='#1E293B' stroke-width='6' class='draw-path'/>"
                "<path d='M256 104 L364 104' stroke='#C81E1E' stroke-width='6' class='draw-path'/>"
                "<polygon points='364,90 392,104 364,118' fill='#C81E1E'/>"
                "<rect x='392' y='44' width='212' height='120' rx='18' fill='#FEF2F2' stroke='#C81E1E' stroke-width='6' class='draw-path'/>"
                f"<text x='146' y='112' text-anchor='middle' font-size='28' fill='#1E293B'>Step {beat.index:02d}</text>"
                f"<text x='498' y='112' text-anchor='middle' font-size='26' fill='#C81E1E'>{html.escape(beat.highlight or '核心重点')}</text>"
                "</svg></div>"
            )
        elif variant in ("academy_slide", "news_flash"):
            media_html = (
                "<div class='auto-card'>"
                f"<div class='auto-card-tag'>{html.escape(beat.badge or f'KEY {beat.index:02d}')}</div>"
                f"<div class='auto-card-focus'>{html.escape(beat.highlight or beat.headline[:12])}</div>"
                "</div>"
            )

        body_html = f"<p class='body-text'>{html.escape(beat.body)}</p>" if beat.body else ""
        sub_html = (
            f"<div class='subtitle-box'>{html.escape(beat.narration or beat.headline)}</div>"
            if show_subtitle
            else ""
        )
        beats_html.append(
            f"<section class='beat variant-{html.escape(variant)}' id='{beat.beat_id}' "
            f"data-start='{beat.start_sec}' data-duration='{beat.duration_sec}'>"
            f"<div class='content-wrap' style='padding-left:{indent_px}px;text-align:{html.escape(align)};'>"
            f"{badge_html}"
            f"{media_html}"
            f"<h1 class='headline'>{_render_headline_html(beat, palette)}</h1>"
            f"{body_html}"
            f"</div>{sub_html}</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={width}, height={height}, initial-scale=1.0" />
<title>{html.escape(brief.title or template['display_name'])}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px; height: {height}px; overflow: hidden;
    background: {bg}; color: {fg};
    font-family: {font_css};
  }}
  #composition {{
    position: relative; width: {width}px; height: {height}px;
    background: {bg};
  }}
  .beat {{
    position: absolute;
    left: {safe.left}px; top: {safe.top}px;
    width: {safe.safe_width}px; height: {safe.safe_height}px;
    display: flex; flex-direction: column; justify-content: center;
    padding: 28px;
    opacity: 0;
    transition: opacity 0.35s ease, transform 0.4s ease;
  }}
  .beat.active {{ opacity: 1; transform: translateY(0); }}
  .badge {{
    display: inline-block; font-size: 46px; font-weight: 800;
    color: {accent}; letter-spacing: 2px; margin-bottom: 24px;
  }}
  .headline {{
    font-size: {int(template['typography'].get('headline_px', 64))}px;
    line-height: 1.32; font-weight: 800; word-break: break-word;
  }}
  .body-text {{
    margin-top: 28px;
    font-size: {int(template['typography'].get('body_px', 38))}px;
    line-height: 1.5; color: {muted};
  }}
  .media-frame {{
    width: 100%; height: 420px; margin-bottom: 28px;
    background: {card_bg}; border-radius: 24px; padding: 16px;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 12px 32px rgba(0,0,0,0.08);
  }}
  .media-frame img {{
    max-width: 100%; max-height: 100%; object-fit: contain;
  }}
  .auto-card {{
    width: 100%; padding: 36px; margin-bottom: 28px;
    background: {card_bg}; border-radius: 24px;
    border-left: 10px solid {accent};
    box-shadow: 0 12px 32px rgba(0,0,0,0.08);
  }}
  .auto-card-tag {{ font-size: 28px; font-weight: 700; color: {accent}; margin-bottom: 12px; }}
  .auto-card-focus {{ font-size: 48px; font-weight: 800; color: {fg}; }}
  .subtitle-box {{
    margin-top: auto; padding: 18px 24px;
    background: rgba(17, 24, 39, 0.84); color: #FFFFFF;
    border-radius: 16px; font-size: 34px; line-height: 1.4; text-align: center;
  }}
  .draw-path {{
    stroke-dasharray: 1200; stroke-dashoffset: 1200;
    animation: drawStroke 1.4s ease forwards;
  }}
  @keyframes drawStroke {{ to {{ stroke-dashoffset: 0; }} }}
</style>
</head>
<body>
<div id="composition" data-composition-id="{html.escape(template['id'])}" data-width="{width}" data-height="{height}" data-duration="{brief.total_duration_sec}">
  {"".join(beats_html)}
</div>
<script>
  const beats = Array.from(document.querySelectorAll('.beat'));
  function seek(sec) {{
    beats.forEach(el => {{
      const s = parseFloat(el.dataset.start);
      const d = parseFloat(el.dataset.duration);
      const active = sec >= s && sec < (s + d);
      el.classList.toggle('active', active);
    }});
  }}
  window.__SEEK__ = seek;
  seek(0);
  if (typeof window.__HYPERFRAMES__ === 'undefined') {{
    const t0 = performance.now();
    const total = {brief.total_duration_sec} || 10;
    function tick(now) {{
      const sec = ((now - t0) / 1000) % total;
      seek(sec);
      requestAnimationFrame(tick);
    }}
    requestAnimationFrame(tick);
  }}
</script>
</body>
</html>
"""


def write_hyperframes_project(
    *,
    out_dir: Path,
    brief: VideoBrief,
    template: dict[str, Any],
    align_override: str | None = None,
) -> dict[str, Path]:
    """写出标准 HyperFrames 工程、大纲与字幕文件（dry-run 与正式渲染共用）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    font_info = detect_chinese_font()
    html_text = build_hyperframes_html(
        brief=brief,
        template=template,
        font_css=font_info["css_stack"] or "sans-serif",
        align_override=align_override,
    )
    index_path = out_dir / "index.html"
    index_path.write_text(html_text, encoding="utf-8")

    meta_path = out_dir / "meta.json"
    meta_path.write_text(
        json.dumps(
            {
                "id": template["id"],
                "name": brief.title or template["display_name"],
                "skill": brief.skill,
                "durationSec": brief.total_duration_sec,
                "width": int(template["canvas"]["width"]),
                "height": int(template["canvas"]["height"]),
                "fps": int(template["canvas"].get("fps", 30)),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    pkg_path = out_dir / "package.json"
    pkg_path.write_text(
        json.dumps(
            {
                "name": f"aew-{template['id']}",
                "private": True,
                "version": "0.1.0",
                "dependencies": {"hyperframes": HYPERFRAMES_VERSION},
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    brief_json, outline_md = brief.save(out_dir)
    srt_path = out_dir / "subtitles.srt"
    srt_path.write_text(build_srt(brief), encoding="utf-8")
    return {
        "index_html": index_path,
        "meta_json": meta_path,
        "package_json": pkg_path,
        "brief_json": brief_json,
        "outline_md": outline_md,
        "subtitles_srt": srt_path,
    }


def _wrap_chinese(text: str, draw: Any, font: Any, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for ch in text:
        if ch == "\n":
            if current:
                lines.append(current)
                current = ""
            continue
        candidate = current + ch
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = ch
    if current:
        lines.append(current)
    return lines or [""]


def render_mp4_with_pillow_ffmpeg(
    *,
    out_dir: Path,
    brief: VideoBrief,
    template: dict[str, Any],
    audio_path: Path,
    bgm_path: Path | None = None,
    output_mp4: Path | None = None,
    fps: int | None = None,
    scale: float = 1.0,
    align_override: str | None = None,
) -> Path:
    """零浏览器依赖的确定性高清 MP4 渲染引擎（Pillow 逐帧动效 + FFmpeg H.264/AAC）。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError("缺少 Pillow，请运行 `pip install Pillow` 后再执行本地渲染。") from exc

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("缺少 ffmpeg，无法合成 MP4。")

    font_info = detect_chinese_font()
    if not font_info["found"]:
        raise RuntimeError("未检测到可用中文字体，已中止渲染以防出现口口口方块乱码。")

    brief.recompute_timeline()
    base_w = int(template["canvas"]["width"])
    base_h = int(template["canvas"]["height"])
    width = int(round(base_w * scale))
    height = int(round(base_h * scale))
    # 确保偶像素供 yuv420p 编码
    width -= width % 2
    height -= height % 2
    render_fps = int(fps or template["canvas"].get("fps", 24))

    safe = compute_safe_box(width, height, template["safe_area"])
    palette = template["palette"]
    bg_rgb = _hex_to_rgb(palette.get("background", "#FAF6F0"))
    fg_rgb = _hex_to_rgb(palette.get("text", "#1A1A1A"))
    accent_rgb = _hex_to_rgb(palette.get("accent", "#B8292F"))
    muted_rgb = _hex_to_rgb(palette.get("muted", "#6B6B6B"))
    card_rgb = _hex_to_rgb(palette.get("card_bg", "#FFFFFF"))

    variant = template.get("renderer_variant", "warm_book")
    align = align_override or template.get("layout", {}).get("text_align", "center")
    show_subtitle = bool(template.get("subtitle", {}).get("enabled", False))

    font_path = font_info["font_path"]
    headline_size = max(24, int(round(int(template["typography"].get("headline_px", 64)) * scale)))
    body_size = max(18, int(round(int(template["typography"].get("body_px", 36)) * scale)))
    badge_size = max(22, int(round(int(template["typography"].get("badge_px", 52)) * scale)))
    sub_size = max(18, int(round(32 * scale)))

    font_head = ImageFont.truetype(font_path, headline_size)
    font_body = ImageFont.truetype(font_path, body_size)
    font_badge = ImageFont.truetype(font_path, badge_size)
    font_sub = ImageFont.truetype(font_path, sub_size)

    renders_dir = out_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    final_mp4 = output_mp4 or (renders_dir / f"{template['id']}.mp4")

    # 预加载用户图片
    loaded_images: dict[int, Any] = {}
    for beat in brief.beats:
        if beat.image_path and Path(beat.image_path).is_file():
            loaded_images[beat.index] = Image.open(beat.image_path).convert("RGB")

    # 通过 stdin rawvideo 管道流式送帧给 FFmpeg，速度快、无海量临时 PNG 占盘
    cmd: list[str] = [
        ffmpeg,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(render_fps),
        "-i",
        "-",
        "-i",
        str(audio_path),
    ]
    if bgm_path and bgm_path.is_file() and bgm_path.resolve() != audio_path.resolve():
        cmd.extend(
            [
                "-i",
                str(bgm_path),
                "-filter_complex",
                "[1:a]volume=1.0[vo];[2:a]volume=0.14[bg];[vo][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
            ]
        )
    else:
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])

    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-shortest",
            str(final_mp4),
        ]
    )

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    pad = max(14, int(round(safe.safe_width * 0.04)))
    content_x = safe.left + pad
    content_w = safe.safe_width - pad * 2
    sub_h = int(round(safe.safe_height * 0.14)) if show_subtitle else 0

    try:
        for beat in brief.beats:
            n_frames = max(1, int(round(beat.duration_sec * render_fps)))
            for f_idx in range(n_frames):
                progress = f_idx / float(max(n_frames - 1, 1))
                ease = 1.0 - (1.0 - min(progress * 3.2, 1.0)) ** 3

                img = Image.new("RGB", (width, height), bg_rgb)
                draw = ImageDraw.Draw(img)

                # 背景氛围装饰（保证 3 套风格强视觉反差）
                if variant == "warm_book":
                    # 暖白宣纸边框微纹
                    draw.rectangle(
                        [safe.left, safe.top, safe.right, safe.bottom],
                        outline=(226, 214, 198),
                        width=max(2, int(3 * scale)),
                    )
                elif variant == "dark_impact":
                    # 顶部金色冲击细线
                    bar_w = int(content_w * ease)
                    draw.rectangle(
                        [content_x, safe.top + pad, content_x + bar_w, safe.top + pad + max(4, int(8 * scale))],
                        fill=accent_rgb,
                    )
                elif variant == "minimal_list":
                    # 左侧蓝灰阶梯导引条
                    draw.rectangle(
                        [safe.left, safe.top + pad, safe.left + max(6, int(10 * scale)), safe.bottom - pad],
                        fill=accent_rgb,
                    )
                elif variant == "news_flash":
                    # 顶栏新闻快讯红/蓝高亮头带（严格在安全区内）
                    band_h = max(36, int(58 * scale))
                    draw.rectangle(
                        [content_x, safe.top + pad, content_x + content_w, safe.top + pad + band_h],
                        fill=accent_rgb,
                    )
                    draw.text(
                        (content_x + int(18 * scale), safe.top + pad + int(10 * scale)),
                        beat.badge or f"快讯 {beat.index:02d}",
                        fill=(255, 255, 255),
                        font=font_body,
                    )

                indent = int((beat.index - 1) * 28 * scale) if variant == "minimal_list" else 0
                cur_x = content_x + indent
                cur_w = max(120, content_w - indent)
                cur_y = safe.top + pad + (int(80 * scale) if variant == "news_flash" else int(36 * scale))
                cur_y += int((1.0 - ease) * 26 * scale)

                # 徽标/超大序号
                if beat.badge and variant != "news_flash":
                    bbox = draw.textbbox((0, 0), beat.badge, font=font_badge)
                    bx = cur_x if align == "left" else cur_x + (cur_w - (bbox[2] - bbox[0])) // 2
                    draw.text((bx, cur_y), beat.badge, fill=accent_rgb, font=font_badge)
                    cur_y += (bbox[3] - bbox[1]) + int(24 * scale)

                # 课件/图文区域（用户图片 contain 不裁切 / 白板手绘描边 / 自动结构卡片）
                if beat.index in loaded_images:
                    box_h = int(round(safe.safe_height * 0.36))
                    # 轻微平滑推近（1.0 -> 1.04，仍保持 contain 留白不裁切文字）
                    zoom = 1.0 + 0.04 * progress
                    src_im = loaded_images[beat.index]
                    inner_pad = int(14 * scale)
                    avail_w = cur_w - inner_pad * 2
                    avail_h = box_h - inner_pad * 2
                    ratio = min(avail_w / src_im.width, avail_h / src_im.height) * min(zoom, 1.04)
                    tw = min(avail_w, max(1, int(src_im.width * ratio)))
                    th = min(avail_h, max(1, int(src_im.height * ratio)))
                    resized = src_im.resize((tw, th))
                    draw.rounded_rectangle(
                        [cur_x, cur_y, cur_x + cur_w, cur_y + box_h],
                        radius=int(18 * scale),
                        fill=card_rgb,
                        outline=(210, 214, 220),
                        width=max(1, int(2 * scale)),
                    )
                    img.paste(resized, (cur_x + (cur_w - tw) // 2, cur_y + (box_h - th) // 2))
                    cur_y += box_h + int(26 * scale)
                elif variant == "whiteboard_sketch":
                    box_h = int(round(safe.safe_height * 0.30))
                    draw.rounded_rectangle(
                        [cur_x, cur_y, cur_x + cur_w, cur_y + box_h],
                        radius=int(18 * scale),
                        fill=(255, 255, 255),
                        outline=(30, 41, 59),
                        width=max(2, int(4 * scale)),
                    )
                    # 手绘递进连线与红笔圈重点
                    line_end = cur_x + int(cur_w * (0.18 + 0.64 * min(progress * 2.2, 1.0)))
                    mid_y = cur_y + box_h // 2
                    draw.line(
                        [(cur_x + int(cur_w * 0.18), mid_y), (line_end, mid_y)],
                        fill=accent_rgb,
                        width=max(3, int(6 * scale)),
                    )
                    if progress > 0.35:
                        draw.ellipse(
                            [
                                cur_x + int(cur_w * 0.52),
                                cur_y + int(box_h * 0.2),
                                cur_x + int(cur_w * 0.90),
                                cur_y + int(box_h * 0.8),
                            ],
                            outline=accent_rgb,
                            width=max(2, int(5 * scale)),
                        )
                    tag = beat.highlight or f"要点 {beat.index:02d}"
                    draw.text((cur_x + int(28 * scale), cur_y + int(24 * scale)), f"画板笔记 · {tag}", fill=(30, 41, 59), font=font_body)
                    cur_y += box_h + int(26 * scale)
                elif variant in ("academy_slide", "news_flash"):
                    box_h = int(round(safe.safe_height * 0.24))
                    draw.rounded_rectangle(
                        [cur_x, cur_y, cur_x + cur_w, cur_y + box_h],
                        radius=int(18 * scale),
                        fill=card_rgb,
                        outline=(220, 220, 224),
                        width=max(1, int(2 * scale)),
                    )
                    draw.rectangle(
                        [cur_x, cur_y, cur_x + max(6, int(10 * scale)), cur_y + box_h],
                        fill=accent_rgb,
                    )
                    focus_text = beat.highlight or beat.headline[:10]
                    draw.text(
                        (cur_x + int(26 * scale), cur_y + int(box_h * 0.32)),
                        focus_text,
                        fill=accent_rgb,
                        font=font_head,
                    )
                    cur_y += box_h + int(26 * scale)

                # 主标题（支持关键词高亮与划掉动效）
                lines = _wrap_chinese(beat.headline, draw, font_head, cur_w)
                line_gap = int(headline_size * 0.35)
                max_text_bottom = safe.bottom - sub_h - pad * 2
                for line in lines:
                    bbox = draw.textbbox((0, 0), line, font=font_head)
                    lw = bbox[2] - bbox[0]
                    lh = bbox[3] - bbox[1]
                    if cur_y + lh > max_text_bottom:
                        break
                    tx = cur_x if align == "left" else cur_x + (cur_w - lw) // 2
                    line_color = accent_rgb if (beat.highlight and beat.highlight in line and len(line) <= len(beat.highlight) + 4) else fg_rgb
                    draw.text((tx, cur_y), line, fill=line_color, font=font_head)
                    # 关键词红/金高亮下划线
                    if beat.highlight and beat.highlight in line and progress > 0.25:
                        hl_w = int(lw * min((progress - 0.25) / 0.35, 1.0))
                        draw.rectangle(
                            [tx, cur_y + lh + int(4 * scale), tx + hl_w, cur_y + lh + max(3, int(7 * scale))],
                            fill=accent_rgb,
                        )
                    # 误区词划掉线
                    if beat.strike_text and beat.strike_text in line and progress > 0.2:
                        st_w = int(lw * min((progress - 0.2) / 0.3, 1.0))
                        mid = cur_y + lh // 2
                        draw.line([(tx, mid), (tx + st_w, mid)], fill=accent_rgb, width=max(3, int(6 * scale)))
                    cur_y += lh + line_gap

                # 副文要点
                if beat.body:
                    body_lines = _wrap_chinese(beat.body, draw, font_body, cur_w)
                    cur_y += int(12 * scale)
                    for bl in body_lines[:3]:
                        bbox = draw.textbbox((0, 0), bl, font=font_body)
                        lw = bbox[2] - bbox[0]
                        lh = bbox[3] - bbox[1]
                        if cur_y + lh > max_text_bottom:
                            break
                        tx = cur_x if align == "left" else cur_x + (cur_w - lw) // 2
                        draw.text((tx, cur_y), bl, fill=muted_rgb, font=font_body)
                        cur_y += lh + int(body_size * 0.35)

                # 安全区内同步中文字幕（仅启用字幕的模板）
                if show_subtitle:
                    sub_text = (beat.narration or beat.headline).strip()
                    sub_y = safe.bottom - sub_h - pad // 2
                    draw.rounded_rectangle(
                        [content_x, sub_y, content_x + content_w, sub_y + sub_h],
                        radius=int(14 * scale),
                        fill=(17, 24, 39),
                    )
                    sub_lines = _wrap_chinese(sub_text, draw, font_sub, content_w - int(28 * scale))[:2]
                    sy = sub_y + int(14 * scale)
                    for sl in sub_lines:
                        sb = draw.textbbox((0, 0), sl, font=font_sub)
                        sw = sb[2] - sb[0]
                        sh = sb[3] - sb[1]
                        draw.text(
                            (content_x + (content_w - sw) // 2, sy),
                            sl,
                            fill=(255, 255, 255),
                            font=font_sub,
                        )
                        sy += sh + int(8 * scale)

                proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()

    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    if ret != 0 or not final_mp4.is_file():
        raise RuntimeError(f"FFmpeg 渲染失败（code={ret}）: {stderr[-600:]}")
    # 校验成片可读
    _ = probe_media_duration(final_mp4)
    return final_mp4
