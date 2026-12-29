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
    """语义友好中文换行：若整句超宽且含逗号/顿号/冒号，优先按子句自然断行，避免 2 字孤悬行尾。"""
    cleaned = text.strip()
    if not cleaned:
        return [""]
    full_box = draw.textbbox((0, 0), cleaned, font=font)
    if (full_box[2] - full_box[0]) <= max_width and "\n" not in cleaned:
        return [cleaned]

    # 先按显式换行与逗号/分号切分短语，尽量让每个自然短语独立成行
    chunks: list[str] = []
    for para in cleaned.splitlines():
        parts = [p for p in __import__("re").split(r"(?<=[，,；;：:])", para) if p]
        chunks.extend(parts or [para])

    lines: list[str] = []
    for chunk in chunks:
        cb = draw.textbbox((0, 0), chunk, font=font)
        if (cb[2] - cb[0]) <= max_width:
            lines.append(chunk)
            continue
        current = ""
        for ch in chunk:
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


def _load_truetype_font(font_path: str, size: int, *, bold: bool = False) -> Any:
    from PIL import ImageFont

    if bold and font_path.lower().endswith(".ttc"):
        try:
            # macOS Hiragino Sans GB.ttc 的 index=1 为 W6 粗黑体，视觉张力明显强于细体
            return ImageFont.truetype(font_path, size, index=1)
        except OSError:
            pass
    return ImageFont.truetype(font_path, size)


def _blend_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    a = max(0.0, min(1.0, alpha))
    return (
        int(round(c1[0] * (1.0 - a) + c2[0] * a)),
        int(round(c1[1] * (1.0 - a) + c2[1] * a)),
        int(round(c1[2] * (1.0 - a) + c2[2] * a)),
    )


def _draw_styled_line(
    draw: Any,
    *,
    x: int,
    y: int,
    line: str,
    font: Any,
    base_color: tuple[int, int, int],
    accent_color: tuple[int, int, int],
    highlight: str = "",
    strike_text: str = "",
    highlight_progress: float = 1.0,
    strike_progress: float = 0.0,
    highlight_bg: tuple[int, int, int] | None = None,
    scale: float = 1.0,
) -> tuple[int, int]:
    """行内精确逐段渲染：仅对 highlight 词变色/加底色，仅对 strike_text 词画动态划掉线。"""
    total_box = draw.textbbox((0, 0), line, font=font)
    total_w = total_box[2] - total_box[0]
    total_h = total_box[3] - total_box[1]

    # 切分出需要特殊样式的精确片段（不破坏汉字连贯间距）
    spans: list[tuple[int, int, str]] = []
    if highlight and highlight in line:
        start = line.find(highlight)
        spans.append((start, start + len(highlight), "highlight"))
    if strike_text and strike_text in line:
        start = line.find(strike_text)
        spans.append((start, start + len(strike_text), "strike"))
    spans.sort(key=lambda item: item[0])

    # 按字符流计算精确偏移
    cursor_x = x
    idx = 0
    n = len(line)
    hl_color = _blend_rgb(base_color, accent_color, highlight_progress)

    while idx < n:
        matched = next((sp for sp in spans if sp[0] == idx), None)
        if matched:
            seg_text = line[matched[0] : matched[1]]
            kind = matched[2]
            seg_box = draw.textbbox((0, 0), seg_text, font=font)
            seg_w = seg_box[2] - seg_box[0]
            seg_h = seg_box[3] - seg_box[1]
            if kind == "highlight":
                if highlight_bg is not None and highlight_progress > 0.15:
                    pad_x = max(4, int(6 * scale))
                    pad_y = max(2, int(4 * scale))
                    draw.rounded_rectangle(
                        [cursor_x - pad_x, y - pad_y, cursor_x + seg_w + pad_x, y + seg_h + pad_y],
                        radius=max(4, int(8 * scale)),
                        fill=highlight_bg,
                    )
                draw.text((cursor_x, y), seg_text, fill=hl_color, font=font)
            else:
                draw.text((cursor_x, y), seg_text, fill=base_color, font=font)
                if strike_progress > 0.02:
                    mid_y = y + int(seg_h * 0.56)
                    line_end_x = cursor_x + int(seg_w * min(1.0, strike_progress))
                    draw.line(
                        [(cursor_x - int(4 * scale), mid_y), (line_end_x + int(4 * scale), mid_y)],
                        fill=(239, 68, 68),
                        width=max(4, int(7 * scale)),
                    )
            cursor_x += seg_w
            idx = matched[1]
        else:
            next_start = min((sp[0] for sp in spans if sp[0] > idx), default=n)
            plain = line[idx:next_start]
            draw.text((cursor_x, y), plain, fill=base_color, font=font)
            p_box = draw.textbbox((0, 0), plain, font=font)
            cursor_x += p_box[2] - p_box[0]
            idx = next_start

    return total_w, total_h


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

    font_head = _load_truetype_font(font_path, headline_size, bold=True)
    font_body = _load_truetype_font(font_path, body_size, bold=False)
    font_badge = _load_truetype_font(font_path, badge_size, bold=True)
    font_sub = _load_truetype_font(font_path, sub_size, bold=False)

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
        total_beats = len(brief.beats)
        for beat in brief.beats:
            n_frames = max(1, int(round(beat.duration_sec * render_fps)))
            for f_idx in range(n_frames):
                progress = f_idx / float(max(n_frames - 1, 1))
                ease = 1.0 - (1.0 - min(progress * 3.0, 1.0)) ** 3
                fade_alpha = min(1.0, progress * 3.6)

                img = Image.new("RGB", (width, height), bg_rgb)
                draw = ImageDraw.Draw(img)

                # 背景氛围装饰（3 套风格呈现明显高定视觉反差）
                if variant == "warm_book":
                    # 暖白宣纸精致细框 + 顶部书摘页码
                    draw.rounded_rectangle(
                        [safe.left, safe.top, safe.right, safe.bottom],
                        radius=max(10, int(18 * scale)),
                        fill=(255, 253, 248),
                        outline=(225, 214, 196),
                        width=max(2, int(3 * scale)),
                    )
                    # 顶部小书签红短横线
                    deco_w = int(68 * scale)
                    deco_x = (
                        content_x
                        if align == "left"
                        else safe.left + (safe.safe_width - deco_w) // 2
                    )
                    draw.rectangle(
                        [deco_x, safe.top + pad, deco_x + deco_w, safe.top + pad + max(4, int(6 * scale))],
                        fill=accent_rgb,
                    )
                    page_tag = f"{beat.index:02d} / {total_beats:02d}"
                    pb = draw.textbbox((0, 0), page_tag, font=font_sub)
                    draw.text(
                        (safe.right - pad - (pb[2] - pb[0]), safe.top + pad - int(4 * scale)),
                        page_tag,
                        fill=(160, 148, 134),
                        font=font_sub,
                    )
                    if align == "left":
                        draw.rectangle(
                            [safe.left + pad // 2, safe.top + int(110 * scale), safe.left + pad // 2 + max(4, int(6 * scale)), safe.bottom - int(110 * scale)],
                            fill=(228, 210, 190),
                        )
                elif variant == "dark_impact":
                    # 深黑高级卡片 + 动态金色冲击能量条
                    bar_w = int(content_w * ease)
                    draw.rectangle(
                        [content_x, safe.top + pad, content_x + bar_w, safe.top + pad + max(5, int(9 * scale))],
                        fill=accent_rgb,
                    )
                    # 底部节拍进度细线（严格在安全区内）
                    prog_w = int(content_w * progress)
                    draw.rectangle(
                        [content_x, safe.bottom - pad, content_x + content_w, safe.bottom - pad + max(3, int(4 * scale))],
                        fill=(38, 43, 54),
                    )
                    draw.rectangle(
                        [content_x, safe.bottom - pad, content_x + prog_w, safe.bottom - pad + max(3, int(4 * scale))],
                        fill=accent_rgb,
                    )
                elif variant == "minimal_list":
                    # 浅灰深蓝撞色 + 左侧导引条 + 阶梯卡片质感
                    draw.rectangle(
                        [safe.left, safe.top + pad, safe.left + max(6, int(10 * scale)), safe.bottom - pad],
                        fill=accent_rgb,
                    )
                    step_level = max(0, beat.index - 2) if beat.role == "point" else 0
                    card_left = content_x + int(step_level * 42 * scale)
                    draw.rounded_rectangle(
                        [card_left - int(14 * scale), safe.top + int(90 * scale), safe.right - int(8 * scale), safe.bottom - int(90 * scale)],
                        radius=max(12, int(20 * scale)),
                        fill=card_rgb,
                        outline=(212, 222, 238),
                        width=max(2, int(3 * scale)),
                    )
                elif variant == "news_flash":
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

                step_level = max(0, beat.index - 2) if (variant == "minimal_list" and beat.role == "point") else 0
                indent = int(step_level * 42 * scale) if variant == "minimal_list" else 0
                cur_x = content_x + indent + (int(12 * scale) if variant == "minimal_list" else 0)
                cur_w = max(160, content_w - indent - (int(24 * scale) if variant == "minimal_list" else 0))

                # 垂直居中计算（让纯文字动效稳稳落在视觉黄金中心，而非挤在顶部）
                is_pure_text = variant in ("warm_book", "dark_impact", "minimal_list") and beat.index not in loaded_images
                lines = _wrap_chinese(beat.headline, draw, font_head, cur_w)
                body_lines = _wrap_chinese(beat.body, draw, font_body, cur_w) if beat.body else []
                line_gap = int(headline_size * 0.42)
                body_gap = int(body_size * 0.40)

                if is_pure_text:
                    block_h = 0
                    if beat.badge:
                        bb = draw.textbbox((0, 0), beat.badge, font=font_badge)
                        block_h += (bb[3] - bb[1]) + int(34 * scale)
                    if variant == "dark_impact" and body_lines:
                        block_h += len(body_lines) * (body_size + body_gap) + int(28 * scale)
                    block_h += len(lines) * (headline_size + line_gap)
                    if variant != "dark_impact" and body_lines:
                        block_h += int(20 * scale) + len(body_lines) * (body_size + body_gap)
                    center_top = safe.top + max(pad + int(48 * scale), (safe.safe_height - block_h) // 2)
                    cur_y = center_top + int((1.0 - ease) * 28 * scale)
                else:
                    cur_y = safe.top + pad + (int(80 * scale) if variant == "news_flash" else int(36 * scale))
                    cur_y += int((1.0 - ease) * 24 * scale)

                # 徽标 / 超大蓝色序号
                if beat.badge and variant != "news_flash":
                    bbox = draw.textbbox((0, 0), beat.badge, font=font_badge)
                    bx = cur_x if align == "left" else cur_x + (cur_w - (bbox[2] - bbox[0])) // 2
                    badge_color = _blend_rgb(bg_rgb, accent_rgb, fade_alpha)
                    draw.text((bx, cur_y), beat.badge, fill=badge_color, font=font_badge)
                    cur_y += (bbox[3] - bbox[1]) + int(34 * scale)

                # 课件/图文区域（第 02 关图片 / 白板手绘 / 结构卡片）
                if beat.index in loaded_images:
                    box_h = int(round(safe.safe_height * 0.36))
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

                max_text_bottom = safe.bottom - sub_h - pad * 2
                hl_prog = max(0.0, min(1.0, (progress - 0.28) / 0.24))
                st_prog = max(0.0, min(1.0, (progress - 0.16) / 0.24))
                text_fg = _blend_rgb(bg_rgb, fg_rgb, fade_alpha)
                text_muted = _blend_rgb(bg_rgb, muted_rgb, fade_alpha)

                # 风格 B（暗黑冲击）：先渲染上方误区小字（带动态红线划掉），鼓点落下后下方金色大字答案弹入
                if variant == "dark_impact" and body_lines:
                    for bl in body_lines[:3]:
                        bb = draw.textbbox((0, 0), bl, font=font_body)
                        lw = bb[2] - bb[0]
                        lh = bb[3] - bb[1]
                        if cur_y + lh > max_text_bottom:
                            break
                        tx = cur_x if align == "left" else cur_x + (cur_w - lw) // 2
                        _draw_styled_line(
                            draw,
                            x=tx,
                            y=cur_y,
                            line=bl,
                            font=font_body,
                            base_color=text_muted,
                            accent_color=accent_rgb,
                            strike_text=beat.strike_text,
                            strike_progress=st_prog,
                            scale=scale,
                        )
                        cur_y += lh + body_gap
                    cur_y += int(24 * scale)

                # 主标题（行内精确关键词变色 / 暗黑风鼓点后金色大字弹入）
                answer_alpha = (
                    max(0.0, min(1.0, (progress - 0.36) / 0.18))
                    if (variant == "dark_impact" and body_lines)
                    else fade_alpha
                )
                head_base = (
                    _blend_rgb(bg_rgb, accent_rgb, answer_alpha)
                    if (variant == "dark_impact" and body_lines)
                    else text_fg
                )
                hl_bg_color = (219, 234, 254) if variant == "minimal_list" else None

                allow_strike = bool(template.get("layout", {}).get("supports_strike_through", False))
                for line in lines:
                    bbox = draw.textbbox((0, 0), line, font=font_head)
                    lw = bbox[2] - bbox[0]
                    lh = bbox[3] - bbox[1]
                    if cur_y + lh > max_text_bottom:
                        break
                    tx = cur_x if align == "left" else cur_x + (cur_w - lw) // 2
                    if answer_alpha > 0.02:
                        _draw_styled_line(
                            draw,
                            x=tx,
                            y=cur_y,
                            line=line,
                            font=font_head,
                            base_color=head_base,
                            accent_color=accent_rgb,
                            highlight=beat.highlight,
                            strike_text=beat.strike_text if (allow_strike and variant != "dark_impact") else "",
                            highlight_progress=hl_prog,
                            strike_progress=st_prog if (allow_strike and variant != "dark_impact") else 0.0,
                            highlight_bg=hl_bg_color,
                            scale=scale,
                        )
                    cur_y += lh + line_gap

                # 副文要点（非暗黑风放在主标题下方）
                if body_lines and variant != "dark_impact":
                    cur_y += int(16 * scale)
                    for bl in body_lines[:3]:
                        bbox = draw.textbbox((0, 0), bl, font=font_body)
                        lw = bbox[2] - bbox[0]
                        lh = bbox[3] - bbox[1]
                        if cur_y + lh > max_text_bottom:
                            break
                        tx = cur_x if align == "left" else cur_x + (cur_w - lw) // 2
                        _draw_styled_line(
                            draw,
                            x=tx,
                            y=cur_y,
                            line=bl,
                            font=font_body,
                            base_color=text_muted,
                            accent_color=accent_rgb,
                            highlight=beat.highlight,
                            highlight_progress=hl_prog,
                            scale=scale,
                        )
                        cur_y += lh + body_gap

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
