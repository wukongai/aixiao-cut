"""Read local slides in natural filename order. Every source receives a visible page."""
from __future__ import annotations
import re


def ordered(folder):
    if not folder or not folder.is_dir():
        raise ValueError("缺少配图文件夹，请提供至少两张图片")
    files = [p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and
             p.suffix.lower() in {".jpg",".jpeg",".png",".webp"} and not p.name.startswith(".")]
    if len(files)<2:
        raise ValueError("图片翻页课件需要至少两张有效图片")
    return sorted(files,key=lambda p:([int(s) if s.isdigit() else s for s in re.split(r"(\d+)",p.name.lower())],p.name))


def plan(images,cues,duration):
    count=len(images)
    # Prefer sentence boundaries. When a single sentence spans several photos,
    # distribute photos over its actual duration instead of dropping extras.
    if len(cues)>=count:
        indexes=[i*len(cues)//count for i in range(count)]
        marks=[0]+[cues[j]["start"] for j in indexes[1:]]+[duration]
    else:
        marks=[duration*i/count for i in range(count+1)]
        indexes=[max(0,sum(c["start"]<=s for c in cues)-1) for s in marks[:-1]]
    parts=[]
    for i,img in enumerate(images):
        if marks[i+1]-marks[i] < .65:
            raise ValueError("图片多于可读时长，请增加讲解或减少图片")
        label=re.split(r"[，。！？、：；\n]", cues[indexes[i]]["text"].strip())[0]
        cue_text=cues[indexes[i]]["text"].strip()
        pieces=re.split(r"[，。！？、：；\n]",cue_text,maxsplit=1)
        hint=pieces[1].rstrip("。！？，") if len(pieces)>1 else ""
        if not hint and indexes[i]+1<len(cues) and cues[indexes[i]+1]["start"]<marks[i+1]:
            hint=cues[indexes[i]+1]["text"].rstrip("。！？，")
        parts.append(dict(**img,label=label or f"第 {i+1} 页",hint=hint,start=marks[i],end=marks[i+1]))
    return dict(parts=parts, image_fit="contain", timing="sentences" if len(cues)>=count else "even")


def prepare(args,out,words,aspect):
    from PIL import Image, ImageOps
    if getattr(args,"previous",None):
        from engine.course_revision import stored_images
        images=stored_images(args,args.previous,out)
        return lambda cues,duration: plan(images,cues,duration)
    images=[]
    files=ordered(args.assets_dir)
    (out/"media").mkdir()
    for i,path in enumerate(files,1):
        target=out/"media"/f"{i:03}.png"
        with Image.open(path) as f:
            image=ImageOps.exif_transpose(f).convert("RGBA")
            image.thumbnail((2400,2400),Image.Resampling.LANCZOS)
            image.info.clear()
            image.save(target)
            images.append(dict(src=target.relative_to(out).as_posix(),source=path.name,
                               width=image.width,height=image.height))
    return lambda cues,duration: plan(images,cues,duration)


def self_check():
    import json
    info=plan([{},{}],[dict(text="第一张。",start=0,end=2),dict(text="第二张。",start=2,end=4)],4)
    assert len(info["parts"])==2 and info["parts"][1]["start"]==2
    print(json.dumps({"passed":True,"parts":len(info["parts"])}))


if __name__=="__main__":
    self_check()
