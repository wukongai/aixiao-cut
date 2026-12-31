"""Course storyboard, asset binding and non-destructive project revisions."""
from __future__ import annotations

import copy
import json
import re
import shutil
from pathlib import Path

from engine.course_edits import apply_edits
from engine.course_presets import track, page_values
from course_render import digest, render_course, write_player
from course_timing import read_srt, split_copy, srt_content, timeline


def short(text, limit=14):
    phrase = re.split("[。？！，、；：\n]", text.strip())[0] or text.strip()
    return phrase if len(phrase) <= limit else phrase[:limit-1]+"…"


def default_pages(words, title, has_images):
    pages = []
    for n, text in enumerate(words, 1):
        parts = re.split("[，、：]", text.rstrip("。！？"), maxsplit=1)
        label = short(parts[-1] if re.fullmatch("第[一二三四五六七八九十]+", parts[0]) else parts[0])
        lead = (text if len(text) < 30 else short(text, 22)) if n == 1 and title else ""
        if n == 1 and title:
            label = title
        elif len(parts) == 2 and parts[0] == label:
            lead = short(parts[1], 22)
        pages.append(dict(kind="cover" if n == 1 else "focus", cue=n, title=label,
                          lead=lead, accent=label[-min(4, max(len(label)//2, 1)):]))
    # Enumerated steps can share a page when no individual slide images are requested.
    steps = [i for i, w in enumerate(words) if re.match(r"第[一二三四五六七八九十]+[，、：]", w)]
    if not has_images and len(steps) in (2, 3) and steps[0] >= 1:
        items = []
        for j, i in enumerate(steps):
            rest = re.split("[，、：]", words[i], maxsplit=1)[-1].strip("。！？")
            pair = re.split("[，：]", rest, maxsplit=1)
            detail = pair[-1] if len(pair) == 2 else ""
            items.append(dict(cue=i+1, title=short(pair[0], 9), detail=short(detail, 13),
                              icon=["lamp", "route", "pen"][j]))
        pages = pages[:steps[0]] + [dict(kind="cards", cue=steps[0]+1,
                                         title=title or f"记住这 {len(items)} 步", items=items)]
    return pages


def bind_timing(base):
    pages, cues, fps = base["pages"], base["cues"], base["fps"]
    if not isinstance(pages, list) or not all(isinstance(p, dict) for p in pages):
        raise ValueError("pages 必须为页面对象列表")
    if not pages or pages[0].get("cue") != 1:
        raise ValueError("第一页必须从第 1 条字幕开始")
    if any(p["kind"] == "illustration" for p in pages):
        if (len(cues) != 9 or [p.get("art") for p in pages] != list(range(6)) or
                [p["cue"] for p in pages] != [1, 2, 3, 4, 6, 8]):
            raise ValueError("六镜插画只适用于原竖版分镜，其他内容请选用通用页")
    for j, p in enumerate(pages):
        if p["kind"] not in ("cover", "focus", "cards", "illustration") or not p.get("title"):
            raise ValueError("每页须指定有效 kind 和标题")
        if not isinstance(p["cue"], int) or not 1 <= p["cue"] <= len(cues):
            raise ValueError("页码没有对应的字幕")
        p["frame"] = round(cues[p["cue"]-1]["start"]*fps) if j else 0
    bounds = [p["frame"] for p in pages]+[round(base["duration"]*fps)]
    for n, p in enumerate(pages):
        if p["frame"] >= bounds[n+1]:
            raise ValueError("各页起点必须严格递增，请核对配音时长与帧率")
        if p["kind"] == "cards":
            if not 1 <= len(p["items"]) <= 3:
                raise ValueError("同一页可显示 1 至 3 张卡片")
            last = -1
            for item in p["items"]:
                i = item["cue"]
                if not isinstance(i, int) or not p["cue"] <= i <= len(cues) or not item.get("title"):
                    raise ValueError("卡片需要本页的字幕序号和标题")
                at = cues[i-1]["start"]+float(item.get("delay", 0))
                if not (last < at < bounds[n+1]/fps and at+.001 >= p["frame"]/fps-.5/fps):
                    raise ValueError("卡片出现时间须在本页内依次递增")
                item["at"] = last = at
    if not base.get("track"):
        names = {"cover": "导入", "focus": "重点", "cards": "要点", "illustration": "图解"}
        base["track"] = [dict(at=p["frame"]/fps, label=p.get("label") or
                              (names[p["kind"]] if len(pages)<=3 else str(i+1).zfill(2)))
                         for i, p in enumerate(pages)] if len(pages) <= 12 else [dict(at=0, label=base["chapter"])]
    base.setdefault("track_duration", base["duration"])
    times = [q["at"] for q in base["track"]]+[base["track_duration"]]
    if times[0] != 0 or times[-1]+.05 < base["duration"] or any(a>=b for a,b in zip(times,times[1:])):
        raise ValueError("章节导览时间不匹配")


def put_image(path, out):
    from PIL import Image, ImageOps
    dest = out/"media"/(digest(path)+".png")
    dest.parent.mkdir(exist_ok=True)
    if not dest.exists():
        with Image.open(path) as image:
            bitmap = ImageOps.exif_transpose(image).convert("RGBA")
            bitmap.info.clear()
            bitmap.save(dest)
    return dest.relative_to(out).as_posix()


def read_project(source, out, render, replace_voice=False):
    project = json.loads((source/"project.json").read_text(encoding="utf8"))
    if project.get("schema") != "ppt-motion-course/v2":
        raise ValueError("请传入本版 Skill 生成的项目目录")
    base = project["base"]
    if render and not replace_voice and not project.get("narration_hash"):
        raise ValueError("分镜草案不含音轨，请用原参数加 --render 首次出片")
    if not replace_voice and project.get("narration_hash"):
        file = source/"narration.m4a"
        if file.is_symlink() or digest(file) != project["narration_hash"]:
            raise ValueError("保存的讲解音轨被改动，请核对原工程")
        shutil.copyfile(file, out/file.name)
    refs = [base.get("avatar")]+[p.get("image") for p in base["pages"]+list(project["edits"].values())]
    for name in filter(None, refs):
        if not re.fullmatch(r"media/[0-9a-f]{64}\.png", name) or (source/name).resolve().parent != source/"media":
            raise ValueError("工程图片路径无效")
        (out/"media").mkdir(exist_ok=True)
        shutil.copyfile(source/name, out/name)
    return project


def new_base(*, raw_text, storyboard, srt, assets_dir, voice_file, title, avatar,
             template, out, render, aspect, fps, scale, tts, concat, overrides):
    from engine.assets import scan_user_assets
    spec = json.loads(storyboard.read_text(encoding="utf-8-sig")) if storyboard else {}
    subs = read_srt(srt) if srt else []
    words = spec.get("cues") or split_copy(raw_text)
    normalize = lambda s: re.sub(r"[\s|]", "", s)
    if subs:
        given = [q["text"] for q in subs]
        if words and (normalize("".join(words)) != normalize("".join(given)) or
                      spec and [normalize(w) for w in words] != [normalize(w) for w in given]):
            raise ValueError("分镜文案和字幕不一致，请逐句核对")
        words = given
    if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() for w in words):
        raise ValueError("请提供课程文字、分镜或 SRT")
    files = scan_user_assets(assets_dir) if assets_dir else {"audios": [], "images": []}
    if len(files["audios"]) > 1 and not voice_file:
        raise ValueError("素材中有多条录音，请用 --voice 指定一条")
    voice = voice_file or next(iter(files["audios"]), None)
    cues, duration, audio = timeline(words, subs, voice, render, out, tts, concat)
    name = title or spec.get("title", "")
    pages = spec.get("pages") or default_pages(words, name, files["images"] or overrides)
    lecture = template["lecture"]
    base = dict(title=name or "课程讲解", chapter=spec.get("chapter") or "本节要点",
                style=template["style_code"], aspect=aspect or spec.get("aspect") or lecture["default_aspect"],
                fps=fps if fps is not None else lecture["fps"], scale=1 if scale is None else scale,
                pages=pages, cues=cues, duration=duration, audio_alignment=audio)
    for key in ("track", "track_duration"):
        if key in spec:
            base[key] = spec[key]
    if avatar:
        base["avatar"] = put_image(avatar, out)
    for n, p in enumerate(pages, 1):
        p.pop("image", None)
        path = overrides.get(n) or (files["images"][n-1] if n <= len(files["images"]) else None)
        if path:
            p["image"] = put_image(path, out)
            p["source"] = "user_asset:"+path.name
        else:
            p["source"] = "auto_card"
    return base


def notes(out, base, edits):
    lines = [f"# {base['title']}", "", f"画幅 {base['aspect']} · {base['audio_alignment']['timing']}", ""]
    missing = ["# 可选补图", ""]
    for i, page in enumerate(base["pages"], 1):
        edit = edits.get(str(i), {})
        label = edit.get("title", page["title"])
        source = edit.get("source", page["source"])
        when = page["frame"]/base["fps"]
        lines.append(f"- 第 {i} 页 · {when:.2f}s · {label} · {source} · 风格 {edit.get('style',base['style'])}")
        for item in page.get("items", []):
            lines.append(f"  - {item['at']:.3f}s · {item['title']}")
        if source == "auto_card":
            missing.append(f"- 第 {i} 页《{label}》已有动效。可选一张表现“{label}”的简洁示意图，留白充足，无文字和水印。")
    (out/"OUTLINE.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    (out/"MISSING_IMAGE_PROMPTS.md").write_text("\n".join(missing)+"\n", encoding="utf8")
    (out/"subtitles.srt").write_text(srt_content(base["cues"]), encoding="utf8")


def run(*, out_dir, render, from_project, edits, reset, overrides, get_template, style, preset=None, **args):
    out = out_dir.expanduser().resolve()
    src = from_project.expanduser().resolve() if from_project else None
    if (src and out.is_relative_to(src)) or (out.exists() and any(out.iterdir())):
        raise ValueError("为保留原样板，请指定新的空输出目录")
    out.mkdir(parents=True, exist_ok=True)
    prev = {}
    if src:
        if any(args.get(k) is not None and args.get(k) != "" for k in
               ("raw_text", "storyboard", "assets_dir", "avatar", "title", "scale", "fps")) or style:
            raise ValueError("修改已有项目时请用 --edit 指定变化，保留原配音和时间轴")
        prev = read_project(src, out, render, bool(args.get("voice_file")))
        base = copy.deepcopy(prev["base"])
        if args.get("srt") and not args.get("voice_file"):
            raise ValueError("请同时提供新录音")
        if args.get("voice_file"):
            words=[c["text"] for c in base["cues"]]
            subs=read_srt(args["srt"]) if args.get("srt") else []
            if subs and [c["text"] for c in subs]!=words:
                raise ValueError("新录音的字幕请与原稿逐句对齐")
            base["cues"],base["duration"],base["audio_alignment"]=timeline(
                words,subs,args["voice_file"],render,out,args["tts"],args["concat"])
            base.pop("track",None)
            base.pop("track_duration",None)
        if args.get("aspect"):
            base["aspect"] = args["aspect"]
        template = get_template(base["style"])
    else:
        template = get_template(style or "A")
        base = new_base(out=out, template=template, render=render, overrides=overrides, **args)
    if base["aspect"] not in ("16:9", "9:16") or not 1<=base["fps"]<=60 or not .1<=base["scale"]<=2:
        raise ValueError("请检查画幅、帧率和缩放比例")
    bind_timing(base)
    before=prev.get("edits",{})
    look=prev.get("look") or (preset or {}).get("look")
    if preset:
        before=page_values(look,len(base["pages"]))
    if not look and before:
        look=track(None,[(int(page),k,v) for page,row in before.items() for k,v in row.items()],"A")
    history=[]
    changes=apply_edits(base,before,edits,reset,history=history)
    look=track(look,history,"A",reset)
    for n, path in overrides.items():
        if not 1<=n<=len(base["pages"]):
            raise ValueError(f"第 {n} 页不存在")
        if src:
            changes.setdefault(str(n), {}).update(image=put_image(path, out), source="user_asset:"+path.name)
    narration = out/"narration.m4a"
    notes(out, base, changes)
    write_player(out, base, changes, narration.exists())
    result = dict(mode="rendered" if render else "dry-run", template_id=template["id"], style=base["style"],
                  aspect=base["aspect"], duration_sec=base["duration"], passed=True, errors=[],
                  audio_alignment=base["audio_alignment"], outline_md=str(out/"OUTLINE.md"),
                  missing_image_prompts_md=str(out/"MISSING_IMAGE_PROMPTS.md"),
                  index_html=str(out/"index.html"), subtitles_srt=str(out/"subtitles.srt"),
                  project=str(out/"project.json"))
    if render:
        result.update(render_course(out, base, changes, template["id"], src, prev))
    project = dict(schema="ppt-motion-course/v2", base=base, edits=changes, look=look, clips=result.get("clips", []),
                   narration_hash=digest(narration) if narration.exists() else None)
    (out/"project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf8")
    qa = out/"qa"/"qa-manifest.json"
    qa.parent.mkdir(exist_ok=True)
    result["qa_manifest"] = str(qa)
    qa.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    return result
