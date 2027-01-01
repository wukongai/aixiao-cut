#!/usr/bin/env python3
"""第 01 关 text-motion-card 确定性执行脚本。

默认 dry-run：生成分页大纲 OUTLINE.md、brief.json、HyperFrames HTML 工程与安全区预检报告。
显式传入 --render：在通过 3 眼门禁后从原配乐库选曲，用 HyperFrames 渲染 9:16 MP4。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import subprocess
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
GOLDEN = TEMPLATES_DIR / "golden"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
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
        fields = dict(re.findall(r"^\s*(artwork|bgm_mood|sha256):\s*(\S+)", txt, re.MULTILINE))
        if set(fields) != {"artwork", "bgm_mood", "sha256"}:
            errors.append(f"{name} 缺少画面或配乐信息")
            continue
        for file in (fields["artwork"], "paper.js", "timeline.js", "index.html", "preview.html", "phrasing.yaml"):
            if not (GOLDEN / file).is_file():
                errors.append(f"缺少模板组件 {file}")
        music = TEMPLATES_DIR / "music" / (fields["bgm_mood"] + ".wav")
        if not music.is_file() or hashlib.sha256(music.read_bytes()).hexdigest() != fields["sha256"]:
            errors.append(f"{name} 缺失原配乐或指纹不符")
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
    if not query:
        raise ValueError("请指定风格 A、B 或 C")
    specs = [load_template_file(p) for p in sorted(TEMPLATES_DIR.glob("*.yaml"))]
    for spec in specs:
        if query in (spec.id.lower(), spec.style_code.lower(), spec.path.name):
            return spec.data
        aliases = [str(a).lower() for a in spec.data.get("aliases", [])]
        if query in aliases or query in spec.display_name.lower():
            return spec.data
    choices = ", ".join(f"{s.style_code}({s.display_name})" for s in specs)
    raise ValueError(f"未匹配到风格 '{selector}'，可选：{choices}")


def build_text_motion_brief(raw_text: str, template: dict[str, Any], *, title: str = "") -> Any:
    """Bind the user's copy to the selected template. Never rewrite the source."""
    _require_engine()
    import yaml
    from engine.brief import SlideBeat, VideoBrief, extract_emphasis, split_raw_copy

    rules = yaml.safe_load((GOLDEN / "phrasing.yaml").read_text(encoding="utf-8"))
    number = r"(?:[0-9]+|[一二三四五六七八九十]+)[、.．](?!\d)"
    lines = re.sub(r"(?<=[：:。！？!?；;])\s*(?=" + number + ")", "\n", raw_text.strip())
    segments = split_raw_copy(lines)
    motion = template["motion"]
    beats, counter = [], 0
    for idx, segment in enumerate(segments):
        clean, numbered = re.subn("^" + number + r"\s*", "", segment, count=1)
        clauses = [x.strip() for x in re.split(r"[，,。；;！？!?：:\n]+", clean) if x.strip()]
        if not clauses:
            raise ValueError(f"第 {idx+1} 页缺少有效文字")
        role = "hook" if idx == 0 and not numbered else "point"
        counter += int(role == "point")
        highlight, strike = extract_emphasis(clean)
        if not strike and highlight and len(highlight)==6 and len(clauses[-1])>8 and clauses[-1].startswith(highlight):
            highlight = ""
        for pattern in rules["emphasis"]:
            match = re.search(pattern, clauses[-1])
            if match:
                highlight = match.group(1)
                break
        if not strike and len(clauses)>1 and re.match(r"^(?:是|指|就是|意味着|叫)",clauses[1]):
            subject = re.sub(r"^(?:有一种|有一类|这种|所谓)", "", clauses[0])
            if 2 <= len(subject) <= 7:highlight = subject
        slot = 0 if role == "hook" else counter
        times = motion["beats_sec"]
        seconds = times[slot] if slot < len(times) else motion["default_beat_sec"]
        seconds = max(seconds, round(len(clean) / 6.8, 1))
        beats.append(SlideBeat(index=idx + 1, role=role, headline=clean,
                               badge=f"{counter:02d}" if counter else "",
                               highlight=highlight, strike_text=strike,
                               duration_sec=seconds, image_source="none"))
    brief = VideoBrief(title=title or segments[0][:24], skill="text-motion-card",
                       template_id=template["id"], source_text=raw_text.strip(),
                       audio_mode="bgm_only", beats=beats,
                       metadata={k: template[k] for k in ("style_code", "display_name")})
    brief.recompute_timeline()
    return brief


def write_project(out: Path, brief: Any, template: dict[str, Any], align: str | None) -> Path:
    """Static shell and selected artwork. No markup or executable copy interpolated into HTML."""
    from string import Template
    import shutil

    _, outline = brief.save(out)
    for src, name in [(template["artwork"], "artwork.js"), ("paper.js", "paper.js"),
                      ("timeline.js", "timeline.js"), ("preview.html", "preview.html")]:
        shutil.copyfile(GOLDEN / src, out / name)
    themes = {code: load_local_template(code) for code in "ABC"}
    alternate = "\n;\n".join((GOLDEN / spec["artwork"]).read_text(encoding="utf-8")
                              for spec in themes.values() if spec["id"] != template["id"])
    (out / "alternates.js").write_text(alternate, encoding="utf-8")
    payload = {"brief": brief.to_dict(), "theme": template, "themes": themes,
               "align": align or template["layout"]["text_align"], "alignOverride": align}
    content = json.dumps(payload, ensure_ascii=True).replace("<", r"\u003c")
    (out / "content.js").write_text("window.card = " + content + ";\n", encoding="utf-8")
    shell = Template((GOLDEN / "index.html").read_text(encoding="utf-8"))
    (out / "index.html").write_text(shell.substitute(duration=brief.total_duration_sec), encoding="utf-8")
    return outline


def prepare_output(folder: Path, brief: Any, align: str | None) -> Path:
    """Allow a second pass only on the same preview. Never replace an unrelated project."""
    if folder.resolve().is_relative_to(TEMPLATES_DIR):
        raise ValueError("原样板目录只读，请更换输出位置")
    if folder.is_symlink():
        raise ValueError("输出目录不能是符号链接")
    folder.mkdir(parents=True, exist_ok=True)
    folder = folder.resolve()
    if any((folder / "renders").glob("*.mp4")):
        raise FileExistsError("已有成片，请用 --out 指定新的输出目录")
    names = ("index.html", "preview.html", "alternates.js", "content.js", "artwork.js", "timeline.js", "paper.js", "OUTLINE.md",
             "brief.json", "qa", "qa/qa-manifest.json", "qa/hyperframes.log", "renders")
    mark = folder / ".text-motion-card"
    if any((folder / name).is_symlink() for name in (*names, mark.name)):
        raise ValueError("输出路径中存在符号链接")
    data = json.dumps([brief.to_dict(), align], sort_keys=True).encode("utf-8")
    fingerprint = hashlib.sha256(data).hexdigest()
    if mark.exists():
        if mark.read_text(encoding="utf-8") != fingerprint:
            raise FileExistsError("此处有其他文案或风格的工程，请换一个 --out 目录")
    else:
        if any((folder / name).exists() for name in names):
            raise FileExistsError("已有同名文件，请用 --out 指定新的输出目录")
        with mark.open("x", encoding="utf-8") as stream:
            stream.write(fingerprint)
    return folder


def run_pipeline(
    *, raw_text: str = "", style: str | None = None, out_dir: Path, title: str = "", align: str | None = None,
    bgm_file: Path | None = None, render: bool = False, scale: float | None = None, fps: int | None = None,
    edits=(), colors=(), from_project: Path | None = None, reset: bool = False,
    linked: bool | None = None, preset: str | None = None,
) -> dict[str, Any]:
    _require_engine()
    from engine.qa import write_qa_manifest
    from engine.safe_area import validate_safe_area_config
    from golden_render import choose_music, render_and_verify

    from edits import read_previous, resolve

    prior = previous = previous_qa = None
    if preset:
        if from_project or style:
            raise ValueError("请在内置模板、个人风格和续改中选一个")
        from authored import recall
        prior = recall(preset)
        style = prior["base"]
    if from_project:
        if out_dir.resolve().is_relative_to(from_project.resolve()):
            raise ValueError("请用 --out 指定新目录，保留上一版")
        if raw_text or title or style:
            raise ValueError("续改时沿用原文和标题，换风格请用 --edit '换成风格 B'")
        previous, previous_qa = read_previous(from_project)
        raw_text, title = previous["source_text"], previous["title"]
        meta, extra = previous["metadata"], previous_qa["extra"]
        style, prior = meta.get("style_code"), meta.get("look")
        if style not in ("A", "B", "C"):
            raise ValueError("上一版缺少风格信息")
        if align is None:
            align = extra.get("align_override")
            if prior is None and align == load_local_template(style)["layout"]["text_align"]:
                align = None
        fps = extra.get("fps") if fps is None else fps
        scale = extra.get("scale") if scale is None else scale
        if previous_qa["audio"].get("source") == "user_bgm" and not bgm_file:
            raise ValueError("上一版采用自选配乐，请用 --bgm 提供同一音频")
    if not raw_text.strip():
        raise ValueError("文案为空，请提供原文或指定上一版")
    code = load_local_template(style if style is not None else "A")["style_code"]
    source = build_text_motion_brief(raw_text, load_local_template(code), title=title)
    if preset:
        from authored import trim
        prior = trim(prior, source)
    try:
        look = resolve(code, source, prior, requests=edits, colors=colors, reset=reset, linked=linked)
    except (TypeError, AttributeError) as exc:
        raise ValueError("上一版样式数据不合法") from exc
    template = load_local_template(look["style"])
    base = load_local_template(look["base"])
    if align not in (None, "center", "left"):
        raise ValueError("对齐方式仅支持 center 或 left")
    fps = base["canvas"]["fps"] if fps is None else fps
    scale = 1.0 if scale is None else scale
    if (type(fps) is not int or type(scale) not in (int, float)
            or not 1 <= fps <= 120 or not 0.25 <= scale <= 2):
        raise ValueError("帧率应在 1–120 之间，缩放比例在 0.25–2 之间")
    brief = build_text_motion_brief(raw_text, {**template, "motion": base["motion"]}, title=title)
    if previous:
        # A newer fallback emphasis heuristic must not restyle an old project on a colour edit.
        for beat,old in zip(brief.beats,previous.get("beats",[])):
            focus=old.get('highlight','')
            if isinstance(focus,str) and focus in beat.headline:
                beat.highlight=focus
    if previous and brief.to_dict()["beats"] != previous.get("beats"):
        raise ValueError("原工程的分页或时长有变化，已停止以免改到其他内容")
    brief.metadata["look"] = look
    out = prepare_output(out_dir, brief, align)
    target = out / "renders" / (template["id"] + ".mp4")
    outline = write_project(out, brief, template, align)
    safe = validate_safe_area_config(canvas=template["canvas"], safe_area=template["safe_area"],
                                     texts=[b.headline for b in brief.beats],
                                     max_chars_per_beat=template["typography"]["max_chars_per_beat"])
    report = {"schema_version": "ai-editing-qa/v2", "skill": brief.skill,
              "template_id": template["id"], "safe_area": safe, "errors": list(safe["errors"]),
              "warnings": safe["warnings"], "render_backend": "dry-run",
              "extra": {"align_override": align, "scale": scale, "fps": fps, "look": look},
              "media_probe": {"probed": False}, "checks": {"configuration": safe["passed"]}}
    try:
        music = choose_music(TEMPLATES_DIR, base["audio"], bgm_file, report)
        if previous_qa and report["audio"]["sha256"] != previous_qa["audio"].get("sha256"):
            raise ValueError("续改画面时须保留原配乐，音频指纹不同")
        if render and not report["errors"]:
            render_and_verify(out, brief, music, target, fps, scale, report)
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        report["errors"].append(str(exc))
    report["passed"] = not report["errors"]
    manifest = write_qa_manifest(out, report)
    rendered = render and report["passed"] and target.is_file()
    return {"mode": "rendered" if rendered else "blocked" if render else "dry-run",
            "passed": report["passed"], "template_id": template["id"],
            "style": f"风格 {template['style_code']}｜{template['display_name']}",
            "duration_sec": brief.total_duration_sec, "outline_md": str(outline),
            "preview_html": str(out / "preview.html"), "look": look,
            "index_html": str(out / "index.html"), "qa_manifest": str(manifest),
            "mp4": str(target) if rendered else None, "media_probe": report["media_probe"],
            "errors": report["errors"]}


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
    parser.add_argument("--style", help="风格代码或名称：A(暖白书单) / B(暗黑冲击) / C(极简快讯)")
    parser.add_argument("--text", default="", help="直接传入短文案")
    parser.add_argument("--text-file", type=Path, help="从文本文件读取短文案")
    parser.add_argument("--from-project", type=Path, help="只读取上一版工程数据，另存新版本")
    parser.add_argument("--edit", action="append", default=[], help="可重复，如 只把第二页的下划线改成墨绿")
    parser.add_argument("--color", action="append", default=[], help="可重复，如 2.word:睡后=#116653")
    parser.add_argument("--accent", help="指定整片强调色")
    parser.add_argument("--reset", action="store_true", help="从原样板重新开始，保留文案和节奏")
    parser.add_argument("--gradient", action=argparse.BooleanOptionalAction, default=None,
                        help="B 款强调色联动渐变和光晕，默认开启")
    parser.add_argument("--title", default="", help="可选视频标题")
    parser.add_argument("--align", choices=["center", "left"], help="可选覆盖对齐方式")
    parser.add_argument("--bgm", type=Path, help="可选自定义纯音乐路径")
    parser.add_argument("--direct", type=Path, help="宿主审核的本次原句与动效分镜，仅接收数据")
    parser.add_argument("--save-style", help="将工程画风另存为本地个人风格")
    parser.add_argument("--preset", help="个人风格名")
    parser.add_argument("--out", type=Path, help="输出目录（例如 ./demo-b）")
    parser.add_argument("--render", action="store_true", help="显式确认后执行真实 MP4 渲染（默认仅 dry-run 预览）")
    parser.add_argument("--scale", type=float, help="画布缩放比例（1.0=1080x1920，0.5=540x960 快渲）")
    parser.add_argument("--fps", type=int, help="覆盖帧率（默认按模板 30fps）")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    args = parser.parse_args(argv)

    try:
        if args.save_style:
            from authored import save
            if not args.from_project or any((args.text, args.text_file, args.style, args.direct, args.edit, args.accent, args.color, args.reset, args.preset)):
                raise ValueError("先确定本次效果，再指定 --from-project 保存")
            print(json.dumps(dict(mode='saved',path=str(save(args.from_project,args.save_style))),ensure_ascii=False))
            return 0
        if not args.out:raise ValueError("请指定新目录 --out")
        raw_text = args.text_file.read_text(encoding="utf-8") if args.text_file else args.text
        if not raw_text.strip() and not args.from_project:
            raise ValueError("文案为空，请通过 --text 或 --text-file 提供 40–120 字短文案。")
        if args.direct or (args.from_project and (args.from_project/'project.json').is_file() and not (args.from_project/'brief.json').is_file()):
            from authored import prepare
            print(json.dumps(prepare(args,raw_text),ensure_ascii=False))
            return 0
        result = run_pipeline(
            raw_text=raw_text, preset=args.preset,
            style=args.style,
            out_dir=args.out,
            title=args.title,
            align=args.align,
            bgm_file=args.bgm,
            render=args.render,
            scale=args.scale,
            fps=args.fps,
            edits=args.edit, from_project=args.from_project, reset=args.reset, linked=args.gradient,
            colors=args.color + (["accent=" + args.accent] if args.accent else []),
        )
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        result = {"mode": "blocked", "template_id": args.style, "passed": False,
                  "errors": [str(exc)], "mp4": None}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['mode']}] {result.get('style', result['template_id'])} | passed={result['passed']}")
        print(f"大纲: {result.get('outline_md')} | QA: {result.get('qa_manifest')}")
        if result.get("preview_html"):
            print(f"对照预览: {result['preview_html']}")
        if result.get("mp4"):
            print(f"成片: {result['mp4']}")
        if result.get("errors"):
            print("阻断项:", "; ".join(result["errors"]))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
