"""Translate the host's attachments and an instruction into scoped operations."""
from __future__ import annotations
import re
from engine.course_routes import FLIP,VOICE,MUSIC,split_course,audio_request
from engine.course_presets import save_name,read_project,save
from engine.course_edits import PAGE, number


def save_request(args):
    name=save_name(args.intent)
    if not name:
        return None
    if not args.from_project:
        raise ValueError("保存前请先选择满意的工程")
    if any(getattr(args,k,None) for k in ('edits','reset','text','voice','srt','slide_image','text_file','assets_dir','render','accent','aspect','title','style','storyboard','avatar')):
        raise ValueError("请先完成改稿，再保存已核对的风格")
    return save(read_project(args.from_project),name,global_only=args.global_only)


def adjustments(args, owner, *, old=False):
    commands=list(args.edits or [])
    header,body=split_course(args.intent or "")
    if old and body:
        raise ValueError("已有工程请只写修改要求，换稿请按名调用模板")
    if old:
        header=re.sub(r"^(?:请|帮我)?(?:用|调用|使用)?\s*(?:ppt-motion-course|whiteboard-explainer|image-flip-course)"
                      r"\s*(?:的\s*[【「“]?(?:浅米白学院微课风|动态\s*PPT\s*课件|图片翻页课件|图片翻页图文|白板手绘科普风)[】」”]?)?"
                      r"(?:模板)?[，,；;、 ]*", "",header,flags=re.I)
    if not header:
        return commands,None
    sound=audio_request(header)
    if sound=="bgm_only" and owner!=FLIP:
        raise ValueError("纯配乐快讯适用于图片翻页课件")
    if re.search(r"(?:只|第).{0,5}页.{0,6}(?:配音|录音|声音|配乐)",header):
        raise ValueError("录音与配乐按全片时间轴替换，不能只换一页的声音")
    voice=r"(?:用|换|替换|导入|使用)(?:成|为|上)?(?:我的|我自己的|我上传的|自己的|这段|自带的|我录的)?(?:录音|音频|讲解录音)"
    if re.search(voice,header) and not args.voice:
        raise ValueError("请附上要使用的录音")
    # A standalone edit can contain commas and page guards. Keep its context intact.
    if old and not re.search(r"截图|照片|配图|换图|图片|"+voice+"|"+VOICE+"|"+MUSIC,header,re.I):
        return commands+[header],sound
    clauses=[]
    scope=""
    for part in re.split(r"[，,；;。]",header):
        if not part.strip():
            continue
        if re.fullmatch(r"\s*(?:其他|其余|其它|别的)(?:页|页面|的|都|部分)*(?:保持原样|不变|不动|别动|不要动|保持不变)\s*",part):
            continue
        if re.search(r"整片|全部|所有|全局|每页|每一页",part):
            scope=""
        target=PAGE.search(part)
        if target:
            scope=target[0]
        if re.search("截图|照片|配图|换图|图片",part) and (old or PAGE.search(part)) and re.search("换|替|用我|改成|改为",part):
            pages=PAGE.findall(part)
            if len(pages)!=1 or not args.slide_image or not any(str(x).split("=")[0]==str(number(pages[0])) for x in args.slide_image):
                raise ValueError("请提供截图并明确要替换的页码")
            continue
        if re.search(voice,part) or audio_request(part):
            continue
        if old or re.search(r"底色|背景色|重点色|强调色|笔触|字体|划线|主色|点缀色|改为|改成|换成",part):
            clauses.append((scope if not target else '')+part)
    if clauses:
        commands.append("，".join(clauses))
    return commands,sound
