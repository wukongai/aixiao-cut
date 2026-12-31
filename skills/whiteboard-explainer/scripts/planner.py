"""Compile the current script into timed vector board elements, with no image OCR."""
from __future__ import annotations
import json
import re
from pathlib import Path
from board_windows import build_windows

ASSETS=Path(__file__).resolve().parents[1]/"assets"
ICONS=[
    ("时[间钟]|秒|分钟|迟到|休息|睡|停一|等一","clock"),
    ("勾|完成|核对|检查|清单|复盘|打卡","check"),
    ("重点|划线|关键词|笔记|笔尖|书写|写下|标记","pencil"),
    ("目标|结论|专注|焦点|集中|目的|核心","target"),
    ("想法|灯|创意|思路|灵感|发现|点子","bulb"),
    ("增长|数据|上升|提高|积累|变化|比例","chart"),
    ("植物|发芽|树|叶子|生长|种子","sprout"),
    ("云|雨|蒸发|水滴|下雪|降水","rain"),
    ("太阳|阳光|光照|温度|晴|日出","sun"),
    ("阅读|书|学习|课|文档|知识","book"),
    ("问题|为什么|怎么|[？?]","question"),
]


def key(text):
    part = re.sub(r"^(?:第[一二三四五六七八九十\d]+[，、.．：:]|\d+[.、])\s*","",text)
    bits=[a.strip() for a in re.split(r"[，,。！、：:？；;!?\n]",part) if a.strip()]
    focus=next((a for a in bits if len(a)>1), bits[0] if bits else part.strip())
    return focus if len(focus)<=10 else focus[:9]+"…"


def plan(cues, aspect, glyphs):
    vertical = aspect=="9:16"
    parts,scenes=[],[]
    groups=[]
    for c in cues:
        if (not groups or len(groups[-1])==3 or
            re.match(r"^(?:第一[，、：]|1[.、])",c["text"]) and len(groups[-1])):
            groups.append([])
        groups[-1].append(c)
    missing=set()
    for j,group in enumerate(groups):
        regions=[]
        for i,c in enumerate(group):
            label=key(c["text"])
            icon=next((name for rx,name in ICONS if re.search(rx,label)),None)
            if not icon:
                icon=next((name for rx,name in ICONS if re.search(rx,c["text"])),"note")
            # The same normalized boxes drive both timing and placement.
            size=900/len(group)
            a,b=round(50+i*size),round(50+(i+1)*size)
            box=[a,50,b,950] if vertical else [45,a,950,b]
            regions.append(dict(label=label,box=box,annotation=c["text"],
                                start=c["start"],end=c["end"],icon=icon))
            missing.update(x for x in label if "\u3400"<=x<="\u9fff" and x not in glyphs)
        offset=group[0]["start"]
        local=[dict(r,start=r["start"]-offset,end=r["end"]-offset) for r in regions]
        windows=build_windows(local,group[-1]["end"]-offset)
        for r,w in zip(regions,windows):
            parts.append(dict(label=r["label"],icon=r["icon"],box=w["boxes"][0],board=j,
                              start=round(offset+w["start"],6),end=round(offset+w["end"],6)))
        scenes.append(dict(id=f"s{j+1:02}",offset=offset,regions=local))
    chars={c for part in parts for c in part["label"]}
    if missing:
        raise ValueError("笔顺库缺字 "+ "".join(sorted(missing))+"，请换用同义板书标题，保留原旁白")
    return dict(parts=parts,scenes=scenes,glyphs={c:glyphs[c] for c in sorted(chars) if c in glyphs},
                stroke_count=sum(len(glyphs.get(c,[])) for item in parts for c in item["label"]))


def load_data():
    archive=json.loads((ASSETS/"medians.json").read_text(encoding="utf8"))
    glyphs={}
    for i in range(10):
        batch=json.loads((ASSETS/f"ink-{i}.json").read_text(encoding="utf8"))
        glyphs.update(batch["glyphs"])
    if len(glyphs)!=archive["count"]:
        raise ValueError("笔顺数据不完整")
    return dict(archive,glyphs=glyphs)


def prepare(args,out,words,aspect):
    if args.assets_dir:
        raise ValueError("白板按讲稿重新绘制，已有图片请用图片翻页课件")
    archive=load_data()
    def build(cues,duration):
        result=plan(cues,aspect,archive["glyphs"])
        result["glyph_notice"]=archive["notice"]
        (out/"ARPHICPL.TXT").write_bytes((ASSETS/"ARPHICPL.TXT").read_bytes())
        return result
    return build


def self_check():
    import json
    info=plan([dict(text="确定目标",start=0,end=3)],"16:9",load_data()["glyphs"])
    assert info["stroke_count"]>0 and info["parts"][0]["icon"]=="target"
    print(json.dumps({"passed":True,"parts":len(info["parts"])}))


if __name__=="__main__":
    self_check()
