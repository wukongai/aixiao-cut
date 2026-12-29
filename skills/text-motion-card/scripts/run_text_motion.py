#!/usr/bin/env python3
"""第 01 关 text-motion-card 确定性执行脚本。

默认 dry-run：生成分页大纲 OUTLINE.md、brief.json、HyperFrames HTML 工程与安全区预检报告。
显式传入 --render：在通过 3 眼门禁后合成/读取纯 BGM 并渲染 9:16 MP4。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def _locate_workbench_root() -> Path | None:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "engine" / "brief.py").is_file():
            return parent
    return None


SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = SKILL_DIR / "templates"
WORKBENCH_ROOT = _locate_workbench_root()
if WORKBENCH_ROOT is not None and str(WORKBENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKBENCH_ROOT))


def _standalone_template_self_check() -> dict[str, Any]:
    """零外部依赖自检：验证本 Skill 3 套模板、纯 BGM 禁令与手机安全区底线。"""
    expected = (
        "style-a-warm-book.yaml",
        "style-b-dark-impact.yaml",
        "style-c-minimal-list.yaml",
    )
    checked: list[str] = []
    errors: list[str] = []
    for name in expected:
        p = TEMPLATES_DIR / name
        if not p.is_file():
            errors.append(f"缺少模板:{name}")
            continue
        txt = p.read_text(encoding="utf-8")
        if "mode: bgm_only" not in txt or "forbid_voiceover: true" not in txt:
            errors.append(f"模板未锁定纯 BGM:{name}")
        for key, floor in (("top_ratio", 0.15), ("bottom_ratio", 0.22), ("right_ratio", 0.15), ("left_ratio", 0.06)):
            m = re.search(rf"^\s*{key}:\s*([0-9.]+)\s*$", txt, re.MULTILINE)
            if not m or float(m.group(1)) < floor:
                errors.append(f"{name} 安全区 {key} 不达标")
        checked.append(name)
    return {
        "mode": "self-check",
        "passed": len(errors) == 0,
        "skill": "text-motion-card",
        "templates_checked": checked,
        "errors": errors,
    }


def _require_engine() -> None:
    if WORKBENCH_ROOT is None:
        raise RuntimeError("未找到工作台公共引擎 engine/，请通过 aixiao-cut 完整套件运行。")


def load_local_template(selector: str) -> dict[str, Any]:
    """从本子 Skill 自包含 templates/ 加载匹配模板。"""
    _require_engine()
    from engine.registry import load_template_file

    query = selector.strip().lower()
    specs = [load_template_file(p) for p in sorted(TEMPLATES_DIR.glob("*.yaml"))]
    for spec in specs:
        if spec.id.lower() == query or spec.style_code.lower() == query:
            return spec.data
        aliases = [str(a).lower() for a in spec.data.get("aliases", [])]
        if query in aliases or query in spec.display_name.lower():
            return spec.data
    choices = ", ".join(f"{s.style_code}({s.display_name})" for s in specs)
    raise ValueError(f"未匹配到风格 '{selector}'，可选：{choices}")


def build_text_motion_brief(
    raw_text: str,
    template: dict[str, Any],
    *,
    title: str = "",
) -> Any:
    """将短文案编译为纯文字动效 VideoBrief（固定纯 BGM）。"""
    _require_engine()
    from engine.brief import SlideBeat, VideoBrief, extract_emphasis, split_raw_copy
    segments = split_raw_copy(raw_text)
    default_dur = float(template.get("motion", {}).get("default_beat_sec", 3.4))
    variant = template.get("renderer_variant", "warm_book")

    beats: list[SlideBeat] = []
    point_counter = 0
    for idx, seg in enumerate(segments, start=1):
        is_numbered = bool(re.match(r"^[0-9]+[、.．]\s*", seg))
        clean_seg = re.sub(r"^[0-9]+[、.．]\s*", "", seg).strip()
        highlight, strike = extract_emphasis(clean_seg)

        role = "hook" if idx == 1 and not is_numbered else "point"
        badge = ""
        if role == "point":
            point_counter += 1
            if variant == "minimal_list":
                badge = f"{point_counter:02d}"
            elif variant == "dark_impact":
                badge = f"0{point_counter}"
            else:
                badge = f"· {point_counter:02d} ·"
        elif variant == "minimal_list":
            badge = "速览"

        # 痛点风强化「上行小字划掉误区 + 下行超大金色答案」强反差
        headline = clean_seg
        body = ""
        if variant == "dark_impact" and "，" in clean_seg and len(clean_seg) > 10:
            left, right = clean_seg.split("，", 1)
            body = left.strip("。")
            headline = right.strip("。")
        elif variant == "minimal_list" and "，" in clean_seg and len(clean_seg) > 14:
            left, right = clean_seg.split("，", 1)
            headline = left.strip("。")
            body = right.strip()

        dur = round(max(2.4, min(5.2, default_dur + (len(clean_seg) - 16) * 0.05)), 2)
        beats.append(
            SlideBeat(
                index=idx,
                role=role,
                headline=headline,
                body=body,
                highlight=highlight,
                strike_text=strike,
                badge=badge,
                duration_sec=dur,
                image_source="none",
            )
        )

    brief = VideoBrief(
        title=title or (segments[0][:18] if segments else "纯文字动效视频"),
        skill="text-motion-card",
        template_id=template["id"],
        source_text=raw_text.strip(),
        audio_mode="bgm_only",
        beats=beats,
        metadata={
            "style_code": template["style_code"],
            "display_name": template["display_name"],
        },
    )
    brief.recompute_timeline()
    return brief


def run_pipeline(
    *,
    raw_text: str,
    style: str,
    out_dir: Path,
    title: str = "",
    align: str | None = None,
    bgm_file: Path | None = None,
    render: bool = False,
    scale: float = 1.0,
    fps: int | None = None,
) -> dict[str, Any]:
    _require_engine()
    from engine.assets import detect_chinese_font, synthesize_bgm_wav
    from engine.qa import run_three_eye_qa, write_qa_manifest
    from engine.render import (
        compute_layout_boxes,
        render_mp4_with_pillow_ffmpeg,
        write_hyperframes_project,
    )

    template = load_local_template(style)
    if align and align not in ("center", "left"):
        raise ValueError("align 仅支持 center 或 left。")
    if bgm_file is not None and not bgm_file.is_file():
        raise FileNotFoundError(f"指定的自定义 BGM 文件不存在: {bgm_file}")

    brief = build_text_motion_brief(raw_text, template, title=title)
    project_files = write_hyperframes_project(
        out_dir=out_dir,
        brief=brief,
        template=template,
        align_override=align,
    )
    font_info = detect_chinese_font()
    layout_boxes = compute_layout_boxes(template, has_subtitle=False)

    # 先执行写前/渲染前安全区与 3 眼门禁校验
    pre_qa = run_three_eye_qa(
        brief=brief,
        template=template,
        font_info=font_info,
        layout_boxes=layout_boxes,
        mp4_path=None,
        render_backend="dry-run",
        extra_checks={"align_override": align or template["layout"]["text_align"]},
    )

    if not render:
        qa_path = write_qa_manifest(out_dir, pre_qa)
        return {
            "mode": "dry-run",
            "passed": pre_qa["passed"],
            "template_id": template["id"],
            "style": f"风格 {template['style_code']}｜{template['display_name']}",
            "duration_sec": brief.total_duration_sec,
            "outline_md": str(project_files["outline_md"]),
            "index_html": str(project_files["index_html"]),
            "qa_manifest": str(qa_path),
            "mp4": None,
            "errors": pre_qa["errors"],
        }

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

    audio_dir = out_dir / "audio"
    if bgm_file is not None:
        audio_path = bgm_file.resolve()
        bgm_source = "user_bgm"
    else:
        mood = template["audio"].get("bgm_mood", "warm_piano")
        audio_path = synthesize_bgm_wav(audio_dir / f"bgm-{mood}.wav", brief.total_duration_sec + 0.5, mood=mood)
        bgm_source = f"synthesized:{mood}"

    mp4_path = render_mp4_with_pillow_ffmpeg(
        out_dir=out_dir,
        brief=brief,
        template=template,
        audio_path=audio_path,
        fps=fps,
        scale=scale,
        align_override=align,
    )

    final_qa = run_three_eye_qa(
        brief=brief,
        template=template,
        font_info=font_info,
        layout_boxes=layout_boxes,
        mp4_path=mp4_path,
        render_backend="pillow-ffmpeg",
        extra_checks={
            "bgm_source": bgm_source,
            "align_override": align or template["layout"]["text_align"],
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
        "index_html": str(project_files["index_html"]),
        "qa_manifest": str(qa_path),
        "mp4": str(mp4_path),
        "media_probe": final_qa["media_probe"],
        "errors": final_qa["errors"],
    }


def main(argv: list[str] | None = None) -> int:
    # 支持在隔离自测环境通过 stdin JSON 触发零依赖模板与安全区自检
    if not (argv if argv is not None else sys.argv[1:]) and not sys.stdin.isatty():
        raw_in = sys.stdin.read().strip()
        if raw_in:
            try:
                req = json.loads(raw_in)
            except json.JSONDecodeError:
                req = {}
            if isinstance(req, dict) and req.get("action") == "self_check":
                res = _standalone_template_self_check()
                print(json.dumps(res, ensure_ascii=False, indent=2))
                return 0 if res["passed"] else 1

    parser = argparse.ArgumentParser(description="第 01 关 text-motion-card：纯文字动效 + 纯 BGM 渲染脚本")
    parser.add_argument("--style", default="A", help="风格代码或名称：A(暖白书单) / B(暗黑冲击) / C(极简快讯)")
    parser.add_argument("--text", default="", help="直接传入短文案")
    parser.add_argument("--text-file", type=Path, help="从文本文件读取短文案")
    parser.add_argument("--title", default="", help="可选视频标题")
    parser.add_argument("--align", choices=["center", "left"], help="可选覆盖对齐方式")
    parser.add_argument("--bgm", type=Path, help="可选自定义纯音乐路径")
    parser.add_argument("--out", type=Path, required=True, help="输出目录（例如 ./demo-b）")
    parser.add_argument("--render", action="store_true", help="显式确认后执行真实 MP4 渲染（默认仅 dry-run 预览）")
    parser.add_argument("--scale", type=float, default=1.0, help="画布缩放比例（1.0=1080x1920，0.5=540x960 快渲）")
    parser.add_argument("--fps", type=int, help="覆盖帧率（默认按模板 30fps）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    args = parser.parse_args(argv)

    raw_text = args.text
    if args.text_file:
        raw_text = args.text_file.read_text(encoding="utf-8")
    if not raw_text.strip():
        print("错误: 文案为空，请通过 --text 或 --text-file 提供 40–120 字短文案。", file=sys.stderr)
        return 2

    result = run_pipeline(
        raw_text=raw_text,
        style=args.style,
        out_dir=args.out,
        title=args.title,
        align=args.align,
        bgm_file=args.bgm,
        render=args.render,
        scale=args.scale,
        fps=args.fps,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['mode']}] {result.get('style', result['template_id'])} | passed={result['passed']}")
        print(f"大纲: {result.get('outline_md')} | QA: {result.get('qa_manifest')}")
        if result.get("mp4"):
            print(f"成片: {result['mp4']}")
        if result.get("errors"):
            print("阻断项:", "; ".join(result["errors"]))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
