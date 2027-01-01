"""Isolated local painter runner. Only a reviewing host may construct a Director."""
from __future__ import annotations
import base64
from dataclasses import dataclass
from hashlib import sha256
import math
from pathlib import Path
import subprocess as sp
import json
from engine.course_edits import FONTS
from engine.direction import (BOARD, FLIP, PPT, MG, VERSION, SKILLS_ROOT, looks, fingerprint, read, write,
                              medium, require, sound_duration)


@dataclass(frozen=True)
class Director:
    """Trusted local code, like a local Python script. Never instantiate from attached data."""
    cut_id: str
    javascript: str


def verify(doc, director):
    require(isinstance(director, Director) and director.javascript.strip(), "需要宿主为本稿设计并审核绘制函数")
    require(doc["schema"] == VERSION, "未知工程")
    if doc["skill"]==MG:
        mode="chart" if "data" in doc["plan"] else "explain"
        require(doc.get("scene_type","explain")==mode and doc["style"]["scene_type"]==mode,
                "图表、原理解说、画风不匹配，请核对原始分镜")
    key = {k:doc[k] for k in ("schema","skill","framesize","fps","audio_mode","plan")}
    a = medium(doc["audio"]["path"])
    photos = [medium(x["path"],True) for x in doc["images"]]
    require(a==doc['audio'] and photos==doc['images'], "音频或图片变化，请重看素材")
    require(director.cut_id == doc["cut_id"] == fingerprint(dict(key,audio=a["sha"],photos=[p["sha"] for p in photos])),
            "稿件、音频、图像、分镜或画幅已经变化，须重新设计")
    return sha256(director.javascript.encode()).hexdigest()


def glyphs(doc):
    if doc["skill"] not in (BOARD,PPT):
        return {}
    wanted=set(''.join(s.get("write","") for s in doc["plan"]["scenes"]))
    result={}
    for f in (SKILLS_ROOT/BOARD/"assets").glob("ink-*.json"):
        result.update({k:v for k,v in read(f)["glyphs"].items() if k in wanted})
    require(wanted==set(result), "缺少笔顺，请另绘矢量笔迹或更换书写词 "+''.join(wanted-set(result)))
    return result


def stamp(t):
    m,ms=divmod(round(t*1000),60000)
    return f"{m//60:02}:{m%60:02}:{ms//1000:02},{ms%1000:03}"


def check_stats(d, stats, *, preview=False):
    require(len(d['plan']['scenes'])==len(stats), '分镜数变化')
    for s, got in zip(d["plan"]["scenes"],stats):
        require(got["frames"],"整幕漏绘")
        require(got.get("artFrames",0)>0,"本幕只有底色或公共字幕，请检查实际绘制内容")
        if d["skill"]=="text-motion-card":
            if not preview:
                require(got.get('hold',0)>=8,'本页原文字数或完整停留时间不足，请检查文字动效')
        else:
            require(got["labels"] == got["frames"], "字幕丢帧")
        if d["skill"] in (BOARD,PPT) and s.get("write"):
            require(got["strokes"]>0, "本幕未执行书写")
        if d["skill"] in (FLIP,PPT):
            require(set(s.get("images",())) <= set(got["images"]), "分镜所需照片未绘制")
    if d.get("scene_type")=="chart":
        data=d["plan"]["data"]
        for i in range(len(data["rows"])):
            for j in range(len(data["series"])):
                require(any(s.get("facts",{}).get(f"{i}/{j}",0)>=(1 if preview else 8) for s in stats),
                        f"第 {i+1} 行第 {j+1} 个数值缺少可读停留，请核对图表或分段")


def render(doc, director, target, *, preview=False):
    from playwright.sync_api import sync_playwright
    from engine.assets import detect_chinese_font
    require(detect_chinese_font()["found"], "请先配置中文字体")
    revision = verify(doc,director)
    plan=doc["plan"]
    cuts=plan["cuts"]
    photos=["data:image/"+("jpeg" if f["path"].lower().endswith((".jpg",".jpeg")) else
            "webp" if f["path"].lower().endswith(".webp") else "png")+";base64,"+
            base64.b64encode(Path(f["path"]).read_bytes()).decode() for f in doc["images"]]
    data=dict(doc=doc,photos=photos,glyphs=glyphs(doc),fonts=FONTS)
    out=Path(target).resolve()
    looks.protect_output(out)
    out.mkdir(parents=True,exist_ok=False)
    fps=doc["fps"]
    count=math.ceil(cuts[-1]*fps-1e-8)
    samples={min(count-1,round((a*.43+b*.57)*fps)):i for i,(a,b) in enumerate(zip(cuts,cuts[1:]))}
    checks=set(samples)|{0,count-1}
    if preview:
        checks.update(min(count-1,math.ceil(t*fps)) for t in cuts[:-1])
        if doc.get("scene_type")=="chart":
            # A value readable for eight frames may sit between sentence samples.
            checks.update(range(0,count,8))
    movie=out/"rendering.mp4"
    fail=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            ctx=browser.new_context(offline=True,service_workers="block",accept_downloads=False)
            ctx.route("**/*",lambda route:route.abort())
            tab=ctx.new_page()
            tab.on("pageerror",lambda e:fail.append(str(e)))
            tab.set_content("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; base-uri 'none'; form-action 'none'"><canvas></canvas>""")
            tab.evaluate("()=>{window.draw=("+director.javascript+"\n)}")
            tab.evaluate("("+Path(__file__).with_name("directed_canvas.js").read_text(encoding="utf8")+"\n)",data)
            proc=None
            if not preview:
                proc=sp.Popen(["ffmpeg","-nostdin","-v","error","-f","image2pipe","-vcodec","mjpeg","-framerate",
                    str(fps),"-i","pipe:0","-i",doc["audio"]["path"],"-map","0:v","-map","1:a:0","-c:v",
                    "libx264","-threads","3","-preset","veryfast","-crf","16","-pix_fmt","yuv420p",
                    "-g",str(fps),"-c:a","aac","-ar","48000","-b:a","160k","-movflags","+faststart",str(movie)],stdin=sp.PIPE)
            try:
                for i in (sorted(checks) if preview else range(count)):
                    raw=base64.b64decode(tab.evaluate("i=>snap(i)",i))
                    if i in samples:
                        (out/f'cue-{samples[i]}.jpg').write_bytes(raw)
                    if proc:proc.stdin.write(raw)
            finally:
                if proc:
                    try:proc.stdin.close()
                    finally:status=proc.wait()
            report=tab.evaluate("audit()")
            require(not fail,str(fail))
        finally:
            browser.close()
    check_stats(doc,report["stats"],preview=preview)
    if not preview:
        require(report["artChanged"],"全片画面静止，请检查绘制时钟和动态内容")
    if not preview:
        require(status==0,"视频编码失败")
        if doc["skill"] in (BOARD,PPT):
            for scene,record in zip(plan["scenes"],report["stats"]):
                require(set(scene.get("write","")) <= set(record["written"]),"书写词缺失")
        streams=json.loads(sp.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(movie)]))["streams"]
        v=next(x for x in streams if x["codec_type"]=="video")
        require([v["width"],v["height"]]==doc["framesize"] and int(v["nb_frames"])==count
                and v["codec_name"]=="h264" and abs(float(v["duration"])-sound_duration(movie))<.06,
                "画幅、帧数或声画同步未通过")
        report.update(frames=count,duration=float(v["duration"]))
    verify(doc,director)
    (out/"captions.srt").write_text("\n".join(f"{i+1}\n{stamp(cuts[i])} --> {stamp(cuts[i+1])}\n{s}\n"
                                      for i,s in enumerate(plan["lines"])),encoding="utf8")
    project=dict(doc,author_sha=revision)
    if doc["skill"]=="text-motion-card":
        project["scene_type"]="typography"
    elif doc["skill"] not in (BOARD,FLIP,PPT):
        project["scene_type"]=doc.get("scene_type","explain")
    write(out/"project.json",project)
    (out/"drawing.txt").write_text(director.javascript,encoding="utf8")
    report.update(preview=preview,cut_id=doc["cut_id"],author_sha=revision)
    write(out/"quality.json",report)
    if not preview:
        movie.rename(out/"film.mp4")
    return report
