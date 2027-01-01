"""Model-directed course or science film. State is data only. See directed_motion.md."""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys

from engine.course_routes import select_course, BOARD, FLIP, PPT
from engine import course_presets as looks
from engine.course_edits import parse_edit, command_steps
from engine import SKILLS_ROOT

MG = "mg-data-explainer"
VERSION = "aixiao-cut/direction-1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write(p, data):
    with p.open("x", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False, allow_nan=False)


def fingerprint(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()).hexdigest()


def medium(path, photo=False):
    path = Path(path).expanduser().resolve(strict=True)
    require(path.is_file(), "素材须为本地文件")
    if photo:
        from PIL import Image
        with Image.open(path) as src:
            require(src.format in ("JPEG","PNG","WEBP") and src.width * src.height <= 48000000,
                    "请提供清晰的 JPEG、PNG 或 WebP 照片")
            src.verify()
    with path.open("rb") as fp:
        digest = sha256()
        for chunk in iter(lambda: fp.read(65536), b""):
            digest.update(chunk)
    return dict(path=str(path), sha=digest.hexdigest())


def sound_duration(path):
    probe = subprocess.check_output(["ffprobe","-v","error","-select_streams","a:0","-show_entries",
                                     "stream=duration","-of","json",str(path)])
    streams = json.loads(probe)["streams"]
    require(streams, "缺少音轨")
    return float(streams[0]["duration"])


def course_style(r, edit, count):
    import yaml
    code, skill = r["style_code"], r["matched_skill"]
    tpl = yaml.safe_load((SKILLS_ROOT/skill/"templates/style.yaml").read_text(encoding="utf8"))
    prev = (r.get("preset") or {}).get("look")
    changes = [parse_edit(x) for x in command_steps(edit)]
    require(all(p is None or 1 <= p <= count for p, _, _ in changes), "本稿没有这一页")
    require(all(k in looks.COMMON | {"reset"} for _, k, _ in changes), "请单独编排画面修改")
    look = looks.track(prev, changes, code)
    palette = dict(bg="#ffffff" if skill == BOARD else "#faf6ee", font="PingFang SC",
                   stroke=1, **tpl["palette"])
    pages = looks.page_values(look, count)
    return dict(aspect=r.get("aspect") or tpl["canvas"]["ratio"], audio_mode=r["audio_mode"],
                look=look, palettes=[dict(palette, **pages.get(str(i+1), {})) for i in range(count)])


def art_style(owner, intent, changes, count):
    if owner == MG:
        # Same style library and scene routing as the original MG command.
        sys.path.insert(0, str(SKILLS_ROOT/MG/"scripts"))
        try:
            import style
            r = style.route(intent)
            require(r and r["status"] == "matched" and r["scene_type"] == "explain",
                    "数据图表走数据流程，请确认是原理解说")
            s = style.recall(r["personal"]) if r["personal"] else style.default(r["style_code"])
            s = style.adjust(s, "，".join([r["command"], *changes]), count)
            pages = [dict(dict(s["palette"], font=s["font"], speed=s["speed"]), **s["local"].get(str(i+1), {}))
                     for i in range(count)]
            return r, dict(skill=MG, style=s, aspect=s["ratio"], audio_mode="narration", palettes=pages)
        finally:
            sys.path.pop(0)
    require(owner in (BOARD,FLIP,PPT), "未知入口")
    r = select_course(intent, default=owner)
    require(r and r.get("status") == "matched" and r["matched_skill"] in (BOARD, FLIP)
            and (owner == PPT or r["matched_skill"] == owner), "请明确白板手绘或图片翻页，普通 PPT 沿用原入口")
    require(r["style_code"] in ("F","W"), "快讯或动态 PPT 请用原版入口")
    return r, dict(skill=r["matched_skill"], **course_style(r, changes, count))


def brief(owner, intent, plan, audio, photos=(), changes=()):
    """Bind observable decisions to real content, media and measured cue times. No scene grammar."""
    require(isinstance(plan, dict) and set(plan) == {"lines", "cuts", "scenes"}, "只接收分句、实测时间和分镜")
    lines, cuts, scenes = (plan[k] for k in ("lines", "cuts", "scenes"))
    require(lines and all(isinstance(x,str) and x.strip() for x in lines) and scenes,
            "须提供本轮文案与分镜")
    r, design = art_style(owner, intent, changes, len(scenes))
    require("".join(r["manuscript"].split()) == "".join("".join(lines).split()), "分镜与当前稿件不符，请重新编排")
    a = medium(audio)
    require(len(cuts) == len(lines)+1 and cuts[0] == 0 and all(type(t) in (int,float)
            and math.isfinite(t) for t in cuts) and all(b-a >= .12 for a,b in zip(cuts,cuts[1:]))
            and abs(sound_duration(a["path"])-cuts[-1]) < .05, "请按音轨实测对齐每句")
    images = [medium(p,True) for p in photos]
    if design["skill"]==FLIP:
        require(len(images)>=2 and len(set(x["sha"] for x in images))>=2, "需要至少两张不同的实图")
    starts = []
    for s in scenes:
        require(isinstance(s,dict) and {"start","why","action"} <= set(s)
                and set(s) <= {"start","why","action","images","write","focus"}, "分镜只接受可读数据")
        require(all(isinstance(s[k],str) and s[k].strip() for k in ("why","action")), "说明看什么、为什么这样动")
        start = s["start"]
        require(type(start) is int and (start == 0 if not starts else starts[-1] < start < len(lines)),
                "按句号序号从 0 排列分镜")
        starts.append(start)
        ids = s.get("images", [])
        require(isinstance(ids,list) and all(type(j) is int and 0 <= j < len(images) for j in ids),
                "请核对图片索引")
        if design["skill"] == FLIP:
            require(ids and s.get("focus","").strip(), "请看图并标出本幕要看的细节")
        require(isinstance(s.get("write",""),str), "写字内容应为文字")
    if design["skill"] == FLIP:
        require(set(j for s in scenes for j in s["images"]) == set(range(len(images))),
                "本次选用的照片须与分镜一致")
    if design["skill"] == BOARD:
        require(any(s.get("write","").strip() for s in scenes), "请标注随讲解逐笔书写的关键词")
    geometry = [1080,1920] if design["aspect"] == "9:16" else [1920,1080]
    bound = dict(schema=VERSION, style_code=r["style_code"], **design, framesize=geometry,
                 fps=30, plan=plan, audio=a, images=images)
    # Styling may be edited with the exact same performance. A changed brief must not be replayed.
    key = {k:bound[k] for k in ("schema","skill","framesize","fps","audio_mode","plan")}
    return dict(bound, cut_id=fingerprint(dict(key,audio=a["sha"],photos=[p["sha"] for p in images])))


def cli(owner, argv):
    p = argparse.ArgumentParser(description="本机宿主按当前稿件编排，工程及个人样式不执行代码")
    p.add_argument("--direct", required=True, type=Path)
    p.add_argument("--intent",required=True)
    p.add_argument("--audio",type=Path,required=True)
    p.add_argument("--image",type=Path,action="append",default=[])
    p.add_argument("--change",action="append",default=[])
    p.add_argument("--out",type=Path,required=True)
    a = p.parse_args(argv)
    looks.protect_output(a.out)
    d = brief(owner,a.intent,read(a.direct),a.audio,a.image,a.change)
    a.out.mkdir(parents=True,exist_ok=False)
    write(a.out/"brief.json",d)
    print(json.dumps(dict(status="needs_direction", skill=d["skill"], cut_id=d["cut_id"],
                          brief=str(a.out/"brief.json")),ensure_ascii=False))
    return 0
