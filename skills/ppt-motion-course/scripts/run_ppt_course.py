#!/usr/bin/env python3
"""第 02 关 · 横版讲解、竖版微课与原版快讯。默认只生成大纲和预览。"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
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
BREATH_PAD_SEC = 0.35
WORKBENCH_ROOT = _locate_workbench_root()
if WORKBENCH_ROOT is not None and str(WORKBENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKBENCH_ROOT))


def _standalone_template_self_check() -> dict[str, Any]:
    """零外部依赖自检：验证第 02 关 3 套课件模板、contain 防裁切与手机安全区底线。"""
    expected = (
        "style-a-academy-course.yaml",
        "style-b-whiteboard-sketch.yaml",
        "style-c-news-flash.yaml",
    )
    checked: list[str] = []
    errors: list[str] = []
    for name in expected:
        p = TEMPLATES_DIR / name
        if not p.is_file():
            errors.append(f"缺少模板:{name}")
            continue
        txt = p.read_text(encoding="utf-8")
        if "image_fit: contain" not in txt:
            errors.append(f"模板未锁定 image_fit: contain:{name}")
        for key, floor in (("top_ratio", 0.15), ("bottom_ratio", 0.22), ("right_ratio", 0.15), ("left_ratio", 0.06)):
            m = re.search(rf"^\s*{key}:\s*([0-9.]+)\s*$", txt, re.MULTILINE)
            if not m or float(m.group(1)) < floor:
                errors.append(f"{name} 安全区 {key} 不达标")
        checked.append(name)
    for name in ("lesson.html", "lesson.js", "lesson.css", "icons.js", "portrait.js"):
        if not (TEMPLATES_DIR / "golden" / name).is_file():
            errors.append(f"缺少讲解模板文件 {name}")
    return {
        "mode": "self-check",
        "passed": len(errors) == 0,
        "skill": "ppt-motion-course",
        "templates_checked": checked,
        "errors": errors,
    }


def _require_engine() -> None:
    if WORKBENCH_ROOT is None:
        raise RuntimeError("未找到工作台公共引擎 engine/，请通过 aixiao-cut 完整套件运行。")


def load_local_template(selector: str) -> dict[str, Any]:
    _require_engine()
    from engine.registry import load_template_file

    query = selector.strip().lower()
    if re.sub(r"\s", "", query) in {"ppt动效课件", "代码微课", "代码课件"}:
        query = "a"
    specs = [load_template_file(p) for p in sorted(TEMPLATES_DIR.glob("*.yaml"))]
    for spec in specs:
        if spec.id.lower() == query or spec.style_code.lower() == query:
            return spec.data
        aliases = [str(a).lower() for a in spec.data.get("aliases", [])]
        if query in aliases or query in spec.display_name.lower():
            return spec.data
    choices = ", ".join(f"{s.style_code}({s.display_name})" for s in specs)
    raise ValueError(f"未匹配到风格 '{selector}'，可选：{choices}")


if WORKBENCH_ROOT is not None:
    from engine.classic_slides import (_parse_slide_overrides, build_course_brief,
                                       _classic_pipeline, _align_voiceover_and_timeline)
    from engine.course_audio import _concat_wav_with_silence


def run_pipeline(*, raw_text="", style=None, out_dir, assets_dir=None, voice_file=None,
                 slide_images=None, title="", render=False, scale=None, fps=None,
                 aspect=None, storyboard=None, srt=None, avatar=None, from_project=None,
                 edits=None, reset=False, classic=False, tts="local", preset=None):
    _require_engine()
    from engine.course_presets import protect_output
    protect_output(out_dir)
    template = load_local_template(style or "A")
    if classic or template["style_code"] == "C":
        if aspect not in (None, "9:16") or any((storyboard, srt, avatar, from_project, edits, reset)):
            raise ValueError("原版和快讯模式只接受竖屏文案、素材及原有参数")
        if not raw_text.strip():
            raise ValueError("该模式需要文案")
        return _classic_pipeline(raw_text=raw_text, template=template, out_dir=out_dir,
                                 assets_dir=assets_dir, voice_file=voice_file, slide_images=slide_images,
                                 title=title, render=render, scale=scale or 1., fps=fps, tts=tts)
    scripts = str(SKILL_DIR / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from course_project import run
    return run(raw_text=raw_text, style=style, out_dir=out_dir, assets_dir=assets_dir,
               voice_file=voice_file, overrides=_parse_slide_overrides(slide_images), title=title,
               render=render, scale=scale, fps=fps, aspect=aspect, storyboard=storyboard,
               srt=srt, avatar=avatar, from_project=from_project, edits=edits, reset=reset, tts=tts, preset=preset,
               concat=_concat_wav_with_silence, get_template=load_local_template)


def main(argv: list[str] | None = None) -> int:
    if "--direct" in (argv if argv is not None else sys.argv[1:]):
        from engine.direction import cli
        return cli("ppt-motion-course", argv if argv is not None else sys.argv[1:])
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

    parser = argparse.ArgumentParser(description="第 02 关 ppt-motion-course：PPT 与图文动效渲染脚本")
    parser.add_argument("--intent", help="原话，文案从冒号或换行开始")
    parser.add_argument("--style", help="风格代码或名称：A(浅米白微课) / B(白板手绘) / C(热点新闻)")
    parser.add_argument("--text", default="", help="直接传入干货文案")
    parser.add_argument("--text-file", type=Path, help="从文件读取干货文案")
    parser.add_argument("--assets-dir", type=Path, help="用户素材目录（优先读取图片与录音）")
    parser.add_argument("--voice", type=Path, help="可选用户自有录音文件路径")
    parser.add_argument("--slide-image", action="append", help="指定某页图片，格式：页码=路径（可重复）")
    parser.add_argument("--title", default="", help="可选视频标题")
    parser.add_argument("--out", type=Path, help="输出目录（例如 ./demo-b）")
    parser.add_argument("--render", action="store_true", help="确认分镜后执行真实声画对齐渲染（默认仅 dry-run）")
    parser.add_argument("--scale", type=float, help="画布缩放比例（默认 1.0，0.5 用于快速预览）")
    parser.add_argument("--fps", type=int, help="覆盖帧率")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], help="课程默认横屏，手机短视频选 9:16")
    parser.add_argument("--storyboard", type=Path, help="逐页分镜 JSON")
    parser.add_argument("--avatar", type=Path, help="可选的本地进度条头像")
    parser.add_argument("--srt", type=Path, help="与录音配套的 SRT 时间轴")
    parser.add_argument("--tts", choices=["local", "edge"], default="local", help="普通配音，edge 需同意联网")
    parser.add_argument("--from-project", type=Path, help="沿用已生成的工程目录")
    parser.add_argument("--edit", dest="edits", action="append", help="例如 只把第二页下划线改成蓝色，可重复")
    parser.add_argument("--reset", action="store_true", help="清除修改，保留原工程")
    parser.add_argument("--classic", action="store_true", help="使用保留的 9:16 旧版渲染器")
    parser.add_argument("--global-only", action="store_true", help="保存时仅保留全局样式")
    parser.add_argument("--accent", help="重点色 #RRGGBB")
    parser.add_argument("--notes",type=Path,help="可选的图片逐页讲解要点")
    args = parser.parse_args(argv)

    opts = vars(args).copy()
    opts.pop("json")
    for old, new in (("text", "raw_text"), ("voice", "voice_file"), ("out", "out_dir"), ("slide_image", "slide_images")):
        opts[new] = opts.pop(old)
    path = opts.pop("text_file")
    intent = opts.pop("intent")
    try:
        _require_engine()
        from engine.course_routes import select_course, PPT
        from engine.course_presets import read_project, author
        from engine.course_request import adjustments, save_request
        saved=save_request(args)
        if saved:
            print(json.dumps(saved,ensure_ascii=False))
            return 0
        if not args.out:
            raise ValueError("请由宿主选择一个新的输出目录")
        decision=None
        target=PPT
        if args.from_project:
            source=read_project(args.from_project)
            target=author(source)
            if target==PPT and source.get("schema")=="aixiao-cut/direction-1":
                raise ValueError("独立创作工程沿用原分镜、音轨和已审绘制函数，用 --direct 续改")
        elif intent:
            decision=select_course(intent,default=PPT)
            if not decision or decision["status"]!="matched":
                raise ValueError((decision or {}).get("reason","请核对课件类型"))
            if decision.get("edit"):
                raise ValueError("请先选择已有课件工程")
            target=decision["matched_skill"]
        if target!=PPT:
            entry=WORKBENCH_ROOT/"skills"/target/"scripts"/("run_"+target.replace("-","_")+".py")
            if not entry.is_file():
                raise ValueError("当前套件缺少 "+target)
            return subprocess.run([sys.executable,"-B",str(entry),*(sys.argv[1:] if argv is None else argv)]).returncode
        for key in ("global_only","notes","accent"):
            opts.pop(key)
        if args.notes:
            raise ValueError("图片要点只用于翻页课件")
        opts["edits"],_=adjustments(args,PPT,old=bool(args.from_project))
        if args.accent:
            opts["edits"].append("all.accent="+args.accent)
        if decision:
            opts["aspect"]=opts["aspect"] or decision.get("aspect")
            opts["preset"]=decision.get("preset")
            if opts["style"] and load_local_template(opts["style"])["style_code"]!="A":
                raise ValueError("请只选一种课件类型")
            opts["style"]="A"
            if decision["manuscript"]:
                if path or opts["raw_text"]:
                    raise ValueError("文案来源重复")
                opts["raw_text"]=decision["manuscript"]
        if path:
            opts["raw_text"] = path.read_text(encoding="utf-8-sig")
        result = run_pipeline(**opts)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        if args.json:
            print(json.dumps({"passed": False, "errors": [str(exc)]}, ensure_ascii=False))
        else:
            print(f"错误 · {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['mode']}] {result.get('style', result['template_id'])} | passed={result['passed']}")
        print(f"大纲: {result.get('outline_md')} | 补图建议: {result.get('missing_image_prompts_md')}")
        if result.get("mp4"):
            print(f"成片: {result['mp4']}")
        if result.get("errors"):
            print("阻断项:", "; ".join(result["errors"]))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
