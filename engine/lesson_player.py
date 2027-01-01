"""Shared local speech, preview and frame export. Authors supply their own plan and painter."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

from engine.course_audio import read_srt, split_copy, srt_content
from engine.course_frames import encode_page
from engine.course_routes import select_course
from engine.course_presets import read_project, author, AUTHORS, protect_output
from engine.course_request import save_request, adjustments
from engine.course_edits import FONTS
from engine.course_revision import score, revise, digest
from engine.assets import detect_chinese_font
from engine.qa import probe_video_streams
from engine.registry import load_template_file


def render(out, data, sample_times):
    from playwright.sync_api import sync_playwright
    w, h = data["width"], data["height"]
    fps = data["fps"]
    frames = round(fps * data["duration"])
    movie = out/"renders"/(data["skill"]+".mp4")
    movie.parent.mkdir()
    clip = out/"visual.mp4"
    failures = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            tab = browser.new_page(viewport={"width":w, "height":h})
            tab.on("pageerror", lambda err: failures.append(str(err)))
            tab.goto((out/"index.html").as_uri())
            tab.evaluate("async()=>{await ready();draw(0)}")
            for t in sorted(sample_times):
                bad = tab.evaluate("t=>{draw(t);return checkLayout()}", t)
                if bad:
                    failures.append(f"{t:.3f} 秒超出画面或排版区域 {bad}")
            if failures:
                raise ValueError(str(failures[:4]))
            encode_page(tab, tab.context.new_cdp_session(tab), clip, 0, frames, fps)
            if failures:
                raise ValueError(str(failures[:4]))
        finally:
            browser.close()
    subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-i",str(clip),"-i",str(out/"narration.m4a"),
                    "-map","0:v","-map","1:a","-map_metadata","-1","-c","copy","-movflags","+faststart",str(movie)],check=True)
    probe = probe_video_streams(movie)
    if (not probe.get("has_audio") or abs(probe["duration_sec"]-data["duration"]) > .08+1/fps or
            (probe.get("width"),probe.get("height"))!=(w,h)):
        raise ValueError("画幅、声音或时长校验失败，请保留工程排查")
    return dict(mp4=str(movie),media_probe=probe,frames=frames,layout_samples=len(sample_times))


def produce(folder, prepare, args):
    saved=save_request(args)
    if saved:
        return saved
    previous=read_project(args.from_project) if args.from_project else None
    protect_output(args.out)
    if previous and previous.get("schema")=="aixiao-cut/direction-1":
        raise ValueError("本片有独立动效，请由宿主沿用已审绘制函数走 --direct，保留原版")
    if previous:
        if author(previous)!=folder.name:
            raise ValueError("当前工程属于另一种课件")
        if args.text_file or args.text or args.assets_dir or args.title or (args.srt and not args.voice):
            raise ValueError("修改工程时只提供改动和替换附件")
        choice=dict(style_code=AUTHORS[folder.name],manuscript="",aspect=previous["aspect"])
        args.title=previous.get("title","")
        args.scale=args.scale or previous["width"]/(1920 if previous["aspect"]=="16:9" else 1080)
        args.fps=args.fps or previous["fps"]
    else:
        choice=select_course(args.intent or folder.name,default=folder.name)
        if choice.get("matched_skill")!=folder.name or choice.get("edit"):
            raise ValueError(choice.get("reason") or "请核对制作类型或指定已有工程")
    args.fps=args.fps or 30
    args.scale=args.scale or 1.
    commands,sound=adjustments(args,folder.name,old=bool(previous))
    mode=sound or ("narration" if args.voice else (previous or choice).get("audio_mode","narration"))
    args.aspect=args.aspect or choice.get("aspect")
    sources=[s for s in [choice["manuscript"],args.text,
                          args.text_file.read_text(encoding="utf-8-sig") if args.text_file else ""] if s.strip()]
    if len(sources)>1:
        raise ValueError("有多份讲稿，请选一份")
    text=sources[0] if sources else ""
    if not previous and not text and not args.srt:
        raise ValueError("缺少讲稿，请给文案或录音配套字幕")
    out=args.out.expanduser().resolve()
    if (out.exists() and any(out.iterdir())) or (previous and out.is_relative_to(args.from_project.resolve())):
        raise ValueError("请使用独立的新空目录，保留原工程")
    if not 6<=args.fps<=60 or not .25<=args.scale<=1:
        raise ValueError("请核对帧率或比例")
    specs = map(load_template_file, sorted((folder/"templates").glob("*.yaml")))
    spec = next((item for item in specs if item.style_code==choice["style_code"]),None)
    if not spec or spec.skill != folder.name:
        raise ValueError("缺少对应模板")
    out.mkdir(parents=True, exist_ok=True)
    if choice["style_code"]=="C":
        from engine.classic_slides import _classic_pipeline
        if args.aspect=="16:9" or args.srt or args.voice or not text or commands or args.slide_image or args.notes:
            raise ValueError("原版配乐快讯使用竖屏文案，录音讲解请选择图片翻页课件")
        return _classic_pipeline(raw_text=text,template=spec.data,out_dir=out,assets_dir=args.assets_dir,
                                title=args.title,render=args.render,scale=args.scale,fps=args.fps)
    font=detect_chinese_font()
    if not font["found"]:
        raise ValueError("缺少中文字体")
    subs = read_srt(args.srt) if args.srt else []
    if subs and text and re.sub(r"\s","",text)!=re.sub(r"\s","","".join(c["text"] for c in subs)):
        raise ValueError("字幕与原稿不符")
    words=[s["text"] for s in subs] if subs else split_copy(text)
    if previous:
        words=[c["text"] for c in previous["cues"]]
        if subs and [c["text"] for c in subs]!=words:
            raise ValueError("请核对逐句字幕与工程讲稿")
    if not words:
        raise ValueError("缺少有效讲稿")
    if args.accent and not re.fullmatch(r"#[0-9a-fA-F]{6}",args.accent):
        raise ValueError("请指定一种有效的强调色")
    aspect=args.aspect or spec.data["canvas"]["ratio"]
    width,height=(1920,1080) if aspect=="16:9" else (1080,1920)
    w,h=[round(x*args.scale/2)*2 for x in (width,height)]
    args.aspect=aspect
    args.previous=previous
    resources=prepare(args,out,words,aspect)
    cues,duration,source=score(args,words,subs,out,previous,mode)
    if any(c["end"]-c["start"]<2/args.fps for c in cues):
        raise ValueError("单句不足两帧，请核对分段")
    plan=resources(cues,duration)
    revise(args,out,plan,choice["style_code"],previous,choice.get("preset"),commands)
    audio=out/"narration.m4a"
    data=dict(skill=folder.name,audio_mode=mode,audio_hash=digest(audio) if audio.is_file() else None,template_id=spec.id,title=args.title,aspect=aspect,width=w,height=h,
              fps=args.fps,cues=cues,duration=duration,audio_alignment=source,
              accent=spec.data["palette"]["accent"],**plan)
    (out/"subtitles.srt").write_text(srt_content(cues),encoding="utf8")
    (out/"project.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    lines=[f"# {args.title or spec.display_name}",f"{aspect} · {source['timing']}",""]
    for part in plan["parts"]:
        lines.append(f"- {part['start']:.2f}–{part['end']:.2f} 秒　{part['label']}")
    (out/"OUTLINE.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    data["fonts"]=FONTS
    data["audio"]="narration.m4a" if (out/"narration.m4a").is_file() else ""
    (out/"data.js").write_text("window.lesson="+json.dumps(data,ensure_ascii=True)+";\n",encoding="utf8")
    shutil.copyfile(folder/"templates"/"draw.js",out/"draw.js")
    shutil.copyfile(Path(__file__).with_name("lesson.html"),out/"index.html")
    report=dict(passed=True,mode="rendered" if args.render else "dry-run",skill=folder.name,
                project=str(out/"project.json"),index_html=str(out/"index.html"),
                duration_sec=duration,aspect=aspect,template_id=spec.id,audio_alignment=source,audio_mode=mode,pages=data["page_count"],
                warnings=data.get("warnings",[]),parts=len(plan["parts"]),errors=[])
    if args.render:
        samples={0,duration-1/args.fps}
        for part in cues+plan["parts"]:
            samples.update((part["start"],(part["start"]+part["end"])*.5,max(0,part["end"]-.04)))
        report.update(render(out,data,samples))
    (out/"qa").mkdir()
    (out/"qa"/"qa-manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return report


def main(folder,prepare):
    p=argparse.ArgumentParser(description=folder.name)
    p.add_argument("--intent",default="")
    p.add_argument("--text",default="")
    p.add_argument("--text-file",type=Path)
    p.add_argument("--title",default="")
    p.add_argument("--assets-dir",type=Path)
    p.add_argument("--out",type=Path)
    p.add_argument("--from-project",type=Path)
    p.add_argument("--notes",type=Path)
    p.add_argument("--edit",dest="edits",action="append")
    p.add_argument("--reset",action="store_true")
    p.add_argument("--global-only",action="store_true")
    p.add_argument("--slide-image",action="append")
    p.add_argument("--voice",type=Path)
    p.add_argument("--srt",type=Path)
    p.add_argument("--tts",choices=["local","edge"],default="local")
    p.add_argument("--aspect",choices=["16:9","9:16"])
    p.add_argument("--scale",type=float)
    p.add_argument("--fps",type=int)
    p.add_argument("--accent")
    p.add_argument("--render",action="store_true")
    p.add_argument("--json",action="store_true")
    args=p.parse_args()
    try:
        result=produce(folder,prepare,args)
    except (OSError,ImportError,RuntimeError,TypeError,ValueError,KeyError,subprocess.CalledProcessError) as exc:
        result={"passed":False,"errors":[str(exc)]}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["passed"] else 2
