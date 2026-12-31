"""Editable flip and whiteboard projects. Rebuild from typed data, never execute an old player."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from engine.course_audio import estimate, pack_voice, timeline, _concat_wav_with_silence
from engine.course_edits import apply_edits
from engine.course_presets import page_values, track


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(262144),b""):
            h.update(chunk)
    return h.hexdigest()


def score(args, words, subs, out, previous, mode):
    if args.voice and mode=="bgm_only":
        raise ValueError("纯配乐不能同时使用讲解录音，请选一种声音")
    same=previous and not args.voice and mode==previous.get("audio_mode","narration")
    if same:
        audio=args.from_project/"narration.m4a"
        if audio.exists():
            if audio.is_symlink() or previous.get("audio_hash") not in (None,digest(audio)):
                raise ValueError("原音轨被更改，请重新导入录音")
            shutil.copyfile(audio,out/audio.name)
            return previous["cues"],previous["duration"],previous["audio_alignment"]
        if previous.get("audio_hash") or args.render and previous["audio_alignment"]["voice_source"] in ("user_audio","pending"):
            raise ValueError("缺少原音轨，请再附上讲解录音及对应字幕")
        if not args.render:
            return previous["cues"],previous["duration"],previous["audio_alignment"]
    if mode=="bgm_only":
        if previous:
            cues,duration=previous["cues"],previous["duration"]
        elif subs:
            cues,duration=subs,subs[-1]["end"]
        else:
            cues,duration=estimate(words,None)
        if args.render:
            from engine.assets import synthesize_bgm_wav
            with tempfile.TemporaryDirectory() as t:
                path=Path(t)/"beat.wav"
                synthesize_bgm_wav(path,duration,mood="news_pulse")
                pack_voice(path,out/"narration.m4a")
        return cues,duration,dict(voice_source="none",music="news_pulse",timing="preserved" if previous else "srt" if subs else "estimate")
    return timeline(words,subs,args.voice,args.render,out,args.tts,_concat_wav_with_silence)


def media_path(folder, ref):
    if not re.fullmatch(r"media/(?:replace-)?\d{3,5}\.png",ref):
        raise ValueError("工程图片路径异常")
    path=folder/ref
    if path.is_symlink() or path.resolve().parent!=folder.resolve()/"media" or not path.is_file():
        raise ValueError("请检查本地工程的原始图片")
    return path


def stored_images(args, previous, out):
    from PIL import Image
    images=[]
    (out/"media").mkdir(exist_ok=True)
    for i,row in enumerate(previous.get("original_images",previous["parts"]),1):
        file=media_path(args.from_project,row["src"])
        if file.name!=f"{i:03}.png":
            raise ValueError("原图与页码不匹配")
        with Image.open(file) as pic:
            w,h=pic.size
            pic.verify()
        shutil.copyfile(file,out/row["src"])
        images.append(dict(src=row["src"],width=w,height=h,source=row["source"]))
    return images


def revise(args, out, plan, code, previous, preset, commands):
    from engine.classic_slides import _parse_slide_overrides
    from PIL import Image,ImageOps
    old=previous or {}
    parts=plan["parts"]
    count=len(parts) if code=="F" else len(plan["scenes"])
    if args.accent:
        commands.append("all.accent="+args.accent)
    base=dict(pages=[dict(kind="focus",accent=True)]*count,aspect=args.aspect)
    look=old.get("look") or (preset or {}).get("look")
    if not look and old:
        look=track(None,[(None,"accent",old["accent"])],code)
    history=[]
    before=old.get("edits") or (page_values(look,count) if look else {})
    edits=apply_edits(base,before,commands,args.reset,history=history,author=code)
    look=track(look,history,code,args.reset)
    images=_parse_slide_overrides(args.slide_image)
    if any(not 1<=n<=count for n in images):
        raise ValueError("指定的截图页码不存在")
    if code=="F":
        plan["original_images"]=[{k:item[k] for k in ("src","width","height","source")} for item in parts]
        notes=json.loads(args.notes.read_text(encoding="utf-8-sig")) if args.notes else old.get("notes",[])
        if notes:
            if not isinstance(notes,list) or len(notes)!=count:
                raise ValueError("要点须与图片一一对应")
            for item,note in zip(parts,notes):
                if (not isinstance(note,dict) or set(note)-{"label","hint","credit","nameEn","diagram"}
                        or any(not isinstance(v,str) or len(v)>60 for k,v in note.items() if k!="diagram")):
                    raise ValueError("请提供每图的短标题、提示和可选的来源")
                paths=note.get("diagram",[])
                if not isinstance(paths,list) or len(paths)>80:
                    raise ValueError("示意线条数量超限")
                for path in paths:
                    if (not isinstance(path,dict) or set(path)-{"d","stroke","fill"}
                            or not re.fullmatch(r"[MmZzLlHhVvCcSsQqTtAa0-9e., +\-]{1,1024}",path.get("d",""))
                            or not all(re.fullmatch(r"#[0-9A-Fa-f]{6}|none",v) for k,v in path.items() if k!="d")):
                        raise ValueError("仅支持示意图路径坐标与十六进制颜色")
                item.update(note)
        plan["notes"]=notes
    elif args.notes:
        raise ValueError("仅图片翻页支持逐页要点")
    for n in range(1,count+1):
        key=str(n)
        if n in images:
            name=f"media/replace-{n:03}.png"
            (out/"media").mkdir(exist_ok=True)
            with Image.open(images[n]) as im:
                pic=ImageOps.exif_transpose(im).convert("RGBA")
                pic.info.clear()
                pic.save(out/name)
            edits.setdefault(key,{}).update(image=name,source=images[n].name)
        edit=edits.get(key,{})
        ref=edit.get("image")
        if not ref:
            continue
        if ref!=f"media/replace-{n:03}.png":
            raise ValueError("替换图与目标页不一致")
        if n not in images:
            (out/"media").mkdir(exist_ok=True)
            shutil.copyfile(media_path(args.from_project,ref),out/ref)
        if code=="F":
            with Image.open(out/ref) as im:
                parts[n-1].update(src=ref,source=edit["source"],width=im.width,height=im.height)
    plan.update(edits=edits,look=look,page_count=count)
