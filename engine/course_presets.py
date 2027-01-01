"""Course looks are versioned data outside the kit. No manuscript, media, code or CSS."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile

from engine.course_edits import checked
from engine.course_routes import PPT, FLIP, BOARD, KINDS, BOARD_HINT, PPT_HINT, FLIP_HINT, NEWS_HINT

DEFAULT = "我的专属风格"
NAME = r"[\u3400-\u9fffA-Za-z0-9_-]{1,32}"
COMMON = {"bg", "ink", "accent", "line", "sub", "stroke", "font"}
SCHEMA = "aixiao-cut/course-look-1"
AUTHORS = {PPT:"A", FLIP:"F", BOARD:"W"}


def library():
    path = Path(os.environ.get("AIXIAO_CUT_STYLE_HOME") or
                Path.home()/".local"/"share"/"aixiao-cut"/"course-styles").expanduser()
    kit = Path(__file__).resolve().parents[1]
    if not path.is_absolute() or path.is_symlink() or path.resolve().is_relative_to(kit):
        raise ValueError("请把个人风格库放在套件之外的独立本地目录")
    return path.resolve()


def safe_name(name):
    if (not re.fullmatch(NAME, name) or name.lower() in {"a","b","c","w","f",*AUTHORS}
            or re.fullmatch("|".join((BOARD_HINT, PPT_HINT, FLIP_HINT, NEWS_HINT)), name, re.I)
            or name in {v[1] for v in KINDS.values()} | {"动态PPT课件","PPT动效课件","学院风","白板手绘风","图片翻页图文","纯配乐快讯"}
            or name in {"水墨代码动画","治愈水彩绘本","黑白心理漫画代码动画","国风新中式水墨","黑白极简心理漫画"}):
        raise ValueError("请用 1 至 32 个文字、数字、横线或下划线命名，避开内置类型名")
    return name


def validate_look(look, code):
    def values(d):
        permitted = COMMON | ({"edge","style"} if code == "A" else set())
        if not isinstance(d,dict) or not set(d) <= permitted:
            raise ValueError("模板含有不支持的字段")
        return {k:checked(k,v) for k,v in d.items()}
    if not isinstance(look,dict) or set(look)!={"defaults","pages"} or not isinstance(look["pages"],dict):
        raise ValueError("个人模板结构无效")
    pages={}
    for i, changes in look["pages"].items():
        if not re.fullmatch(r"[1-9]\d{0,4}",i):
            raise ValueError("模板页码无效")
        pages[i]=values(changes)
    return dict(defaults=values(look["defaults"]),pages=pages)


def track(previous, history, code, reset=False):
    # Preserve intent: changing just one page of a one-page project is still a local edit.
    look = ({"defaults":{}, "pages":{}} if reset or not previous
            else validate_look(previous,code))
    pages, defaults = look["pages"],look["defaults"]
    for page,key,value in history:
        if key=="reset":
            if page is None:
                pages.clear()
                defaults.clear()
            else:
                pages[str(page)]={}
            continue
        if key not in COMMON | {"style","edge"}:
            continue
        if page is None:
            defaults[key]=value
            for fields in pages.values():
                fields[key]=value
        else:
            pages.setdefault(str(page),dict(defaults))[key]=value
    return validate_look(look,code)


def page_values(look, count):
    return {str(n):dict(look["pages"].get(str(n),look["defaults"]))
            for n in range(1,count+1) if look["pages"].get(str(n),look["defaults"])}


def versions(name):
    path=library()
    safe_name(name)
    return sorted(path.glob(name+".v[0-9][0-9][0-9][0-9].json")) if path.is_dir() else []


def load(name, version=None):
    files=versions(name)
    if version is not None:
        files=[p for p in files if p.name==f"{name}.v{version:04d}.json"]
    if not files:
        raise ValueError("没有找到这个个人风格或版本，请核对名称")
    f=files[-1]
    if f.is_symlink() or not f.is_file() or f.stat().st_size>262144:
        raise ValueError("个人模板文件异常")
    d=json.loads(f.read_text(encoding="utf8"))
    if (not isinstance(d,dict) or set(d)!={"schema","name","version","type","aspect","audio","look"}
            or d["schema"]!=SCHEMA or d["name"]!=name or d["type"] not in AUTHORS.values()
            or d["aspect"] not in ("9:16","16:9") or type(d["version"]) is not int
            or f.name!=f"{name}.v{d['version']:04d}.json"
            or (d["audio"]!="narration" and (d["audio"]!="bgm_only" or d["type"]!="F"))):
        raise ValueError("个人模板格式不匹配，请尝试上个版本")
    d["look"]=validate_look(d["look"],d["type"])
    return d


def requested(header):
    # Resolve only the slot immediately after the invocation. Never scan the manuscript.
    m=re.search(r"(?:用|按|套用|调用|^)\s*(?:(?:ppt-motion-course|image-flip-course|whiteboard-explainer)\s*的?\s*)?(?:个人模板|个人风格|专属模板)?[「“【]?"
                r"("+NAME+r"?)[」”】]?(?:第(\d+)版)?(?:模板)?(?=$|[，,。；\s]|把|做成|制作|来做)",header,re.I)
    if not m:
        return None
    name=m[1]
    if name.lower() in AUTHORS:
        return None
    if re.search(r"^(?:用|按|套用|调用)",name):
        name=re.sub(r"^(?:用|按|套用|调用)","",name)
    if not re.fullmatch(NAME,name):
        return None
    if any(library().glob(name+".v*.json")):
        return load(name,int(m[2]) if m[2] else None)
    if (name==DEFAULT or re.search(r"(?:个人模板|个人风格|专属模板)[「“【]",header)
            or (re.search(r"第\d+版|[」”】]模板|^用[^，,。： ]+模板(?:，|$)",header)
                and not re.search("|".join((BOARD_HINT, PPT_HINT, FLIP_HINT, NEWS_HINT)),name,re.I))):
        raise ValueError("没有找到这个个人风格，请核对名称")
    return None


def save_name(intent):
    s=(intent or "").strip().rstrip("。！!")
    m=re.fullmatch(r"(?:请|帮我|把这个|把它|将它|把当前效果|把这个风格|把这个样式)*"
                   r"(?:另存|保存|存|固化|更新)(?:成|为|到|一下)?(.+?)(?:[，,]\s*(?:以后|下次).*)?",s)
    if not m:
        return None
    value=m[1].strip()
    value=re.sub(r"^(?:我的专属风格|我的专属模板|专属风格)[，, ]+(?:名字|就)?(?:叫做|叫|命名为|名为)", "",value)
    if value in ("我的专属风格","我的风格","专属风格","个人模板","我的专属模板","我的模板"):
        return DEFAULT
    value=re.sub(r"^(?:我的专属风格|专属风格|我的专属模板|个人模板|专属模板|我的模板|个人风格|模板|风格)[，, ]*(?:叫做|命名为|叫|名为)?","",value)
    return safe_name(value.strip(' 「」“”【】《》"'))


def protect_output(dest):
    if dest is None:
        raise ValueError("请由宿主选择一个新的输出目录")
    out=dest.expanduser().resolve()
    kit=Path(__file__).resolve().parents[1]
    if any(out.is_relative_to(kit/x) for x in ("engine","skills","governance","tests",".git")):
        raise ValueError("输出目录不能放进 Skill、模板或源码目录")


def author(project):
    if project.get("schema")=="ppt-motion-course/v2" or (
            project.get("schema")=="aixiao-cut/direction-1" and project.get("skill")==PPT):
        return PPT
    if project.get("skill") in (FLIP,BOARD):
        return project["skill"]
    raise ValueError("需要可编辑的第 02 关工程")


def read_project(folder):
    f=folder.expanduser().resolve()/"project.json"
    if f.is_symlink() or not f.is_file():
        raise ValueError("请先选择含 project.json 的课件工程")
    d=json.loads(f.read_text(encoding="utf8"))
    author(d)
    return d


def save(project, name, *, global_only=False):
    code=AUTHORS[author(project)]
    base=project.get("base",project)
    if base.get("style","A")!="A" or any(p.get("kind")=="illustration" for p in base.get("pages",[])):
        raise ValueError("专用插画样板不能跨稿保存，请用通用课件")
    look=project.get("look")
    if look is None:
        pages={n:{k:v for k,v in e.items() if k in COMMON|{"edge","style"}} for n,e in project.get("edits",{}).items()}
        look=dict(defaults={"accent":base["accent"]} if "accent" in base else {},pages=pages)
    look=validate_look(look,code)
    if global_only:
        look["pages"]={}
    files=versions(name)
    last=load(name) if files else None
    if last and last["type"]!=code:
        raise ValueError("同名个人模板属于另一类课件，请换个名字")
    number=last["version"]+1 if last else 1
    if number>9999:
        raise ValueError("请另存新名字")
    mode=base.get("audio_mode","narration")
    if base["aspect"] not in ("9:16","16:9") or mode not in (("bgm_only","narration") if code=="F" else ("narration",)):
        raise ValueError("工程画幅或声音模式不合法")
    doc=dict(schema=SCHEMA,type=code,name=name,version=number,aspect=base["aspect"],audio=mode,look=look)
    raw=json.dumps(doc,ensure_ascii=False,indent=2).encode()
    if len(raw)>262144:
        raise ValueError("模板过大，请精简逐页特例")
    home=library()
    home.mkdir(mode=0o700,parents=True,exist_ok=True)
    target=home/f"{name}.v{number:04d}.json"
    # Link a fully written file. No replacement, even if two processes save at once.
    with tempfile.NamedTemporaryFile(dir=home) as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name,target)
    if load(name,number)!=doc:
        raise ValueError("个人模板读回不一致")
    return dict(passed=True,mode="preset",saved_style=name,version=number,
                template_id=KINDS[code][1],path=str(target),errors=[])
