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
    file = "style-a-academy-course.yaml" if skill == PPT else "style.yaml"
    tpl = yaml.safe_load((SKILLS_ROOT/skill/"templates"/file).read_text(encoding="utf8"))
    prev = (r.get("preset") or {}).get("look")
    changes = [parse_edit(x) for x in command_steps(edit)]
    require(all(p is None or 1 <= p <= count for p, _, _ in changes), "本稿没有这一页")
    keys = looks.COMMON | {"reset"} | ({"edge","style"} if skill==PPT else set())
    require(all(k in keys for _, k, _ in changes), "请单独编排画面修改")
    look = looks.track(prev, changes, code)
    palette = dict(bg="#ffffff" if skill == BOARD else "#faf6ee", font="PingFang SC",
                   stroke=1, **tpl["palette"])
    aspect = tpl["canvas"]["ratio"]
    if skill == PPT:
        aspect = tpl["lecture"]["default_aspect"]
        palette.update(bg=palette["background"], ink=palette["text"], style="A",
                       edge=palette["muted"], line=palette["accent"])
    pages = looks.page_values(look, count)
    return dict(aspect=r.get("aspect") or aspect, audio_mode=r["audio_mode"],
                look=look, palettes=[dict(palette, **pages.get(str(i+1), {})) for i in range(count)])


def art_style(owner, intent, changes, count):
    if owner == MG:
        # Same style library and scene routing as the original MG command.
        sys.path.insert(0, str(SKILLS_ROOT/MG/"scripts"))
        try:
            import style
            r = style.route(intent)
            require(r and r["status"] == "matched" and r["scene_type"] in ("chart","explain"),
                    "请先确认是数据图表还是原理解说")
            s = style.recall(r["personal"]) if r["personal"] else style.default(r["style_code"])
            s = style.adjust(s, "，".join([r["command"], *changes]), count)
            pages = [dict(dict(s["palette"], font=s["font"], speed=s["speed"]), **s["local"].get(str(i+1), {}))
                     for i in range(count)]
            return r, dict(skill=MG, scene_type=r["scene_type"], style=s, aspect=s["ratio"], audio_mode="narration", palettes=pages)
        finally:
            sys.path.pop(0)
    require(owner in (BOARD,FLIP,PPT), "未知入口")
    r = select_course(intent, default=owner)
    require(r and r.get("status") == "matched" and r["matched_skill"] in (BOARD, FLIP, PPT)
            and (owner == PPT or r["matched_skill"] == owner), "请明确动态课件、白板手绘或图片翻页")
    require(r["style_code"] in ("F","W","A"), "旧快讯工程沿用原版入口")
    return r, dict(skill=r["matched_skill"], **course_style(r, changes, count))


def verify_table(data):
    """Rows can denote categories, dates or observations. Never infer comparisons or fill gaps."""
    require(isinstance(data,dict) and set(data)=={"source","unit","series","rows"}, "图表需原始数据、来源和单位")
    def label(s):
        return isinstance(s,str) and s.strip()==s and bool(s)
    require(label(data["source"]) and label(data["unit"]), "请核实数据来源和单位")
    names, rows = data["series"], data["rows"]
    require(isinstance(names,list) and names and all(map(label,names)) and len(set(names))==len(names),
            "需要不同的序列名称")
    require(isinstance(rows,list) and rows, "缺原表行")
    used=set()
    for row in rows:
        require(isinstance(row,list) and len(row)==1+len(names) and label(row[0]) and row[0] not in used,
                "每行要有唯一的行名及完整数值")
        used.add(row[0])
        require(all(type(v) in (int,float) and abs(v)<=9007199254740991 and math.isfinite(v) for v in row[1:]),
                "缺失值不能补零，超精度请换算单位")


def brief(owner, intent, plan, audio, photos=(), changes=()):
    """Bind observable decisions to real content, media and measured cue times. No scene grammar."""
    require(isinstance(plan, dict) and set(plan)-{"data"} == {"lines", "cuts", "scenes"}, "请检查分句、时间、分镜及数据表")
    lines, cuts, scenes = (plan[k] for k in ("lines", "cuts", "scenes"))
    require(isinstance(lines,list) and lines and all(isinstance(x,str) and x.strip() for x in lines)
            and isinstance(scenes,list) and scenes and isinstance(cuts,list),
            "须提供本轮文案与分镜")
    r, design = art_style(owner, intent, changes, len(scenes))
    require("".join(r["manuscript"].split()) == "".join("".join(lines).split()), "分镜与当前稿件不符，请重新编排")
    if design.get("scene_type")=="chart":
        verify_table(plan.get("data"))
    else:
        require("data" not in plan, "请用数据图表入口处理数据表")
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
        if design["skill"] == PPT:
            require(isinstance(s.get("focus"),str) and s["focus"].strip(), "请标明本页要讲明的关系或证据")
            if design["palettes"][len(starts)-1]["style"]=="B":
                require(isinstance(s.get("write"),str) and s["write"].strip(), "白板页需要书写词，请按本页内容编排")
        if design["skill"] == FLIP:
            require(ids and isinstance(s.get("focus"),str) and s["focus"].strip(), "请看图并标出本幕要看的细节")
        require(isinstance(s.get("write",""),str), "写字内容应为文字")
    if design["skill"] in (FLIP,PPT):
        require(set(j for s in scenes for j in s.get("images",[])) == set(range(len(images))),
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
