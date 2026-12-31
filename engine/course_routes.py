"""Three independent stage 02 authors. Inspect the instruction only."""
from __future__ import annotations
import re

PPT = "ppt-motion-course"
FLIP = "image-flip-course"
BOARD = "whiteboard-explainer"
TYPES = {PPT: "PPT 动效课件", FLIP: "图片翻页课件", BOARD: "白板手绘科普"}
KINDS = {
    "A": (PPT, "浅米白学院微课风"),
    "F": (FLIP, "图片翻页课件"),
    "C": (FLIP, "热点新闻图文快讯风"),
    "W": (BOARD, "白板手绘科普风"),
}
PAGE = r"(?:第\s*[一二两三四五六七八九十\d]+\s*页|最后一页|末页|封面|首页)"
EDIT = rf"恢复原样|还原原样|(?:修改|改动|恢复|还原|重置)\s*{PAGE}|{PAGE}.{{0,16}}(?:改|换|蓝|恢复|还原|重置)"
BOARD_HINT = r"白板|手绘白板|逐笔(?:写|描|绘|手绘)|讲到哪画到哪|边讲边(?:写|画)"
FLIP_HINT = r"上图下文|图片翻页图文|图片翻页|配图翻动|图文翻页|素材翻页|图片翻动|翻页课件|多图翻动|多图翻页|(?:图片|配图|素材图).{0,9}(?:翻动|翻页|轮播)"
PPT_HINT = r"动态\s*ppt|浅米白学院|学院微课|代码微课|代码课件|ppt\s*(?:动效|课件|课程)|动效课件|开营(?:介绍|三问|导言)|课程讲解|课程介绍|微课"
NEWS_HINT = r"热点新闻|新闻快讯|图文快讯|热点快讯"


def split_course(request):
    text = request.strip()
    for m in re.finditer(r"[:：\r\n]",text):
        a,b=text[:m.start()],text[m.end():]
        if (a.endswith("16") and b.startswith("9")) or (a.endswith("9") and b.startswith("16")):
            continue
        return a.strip(),b.strip()
    return text,""


MUSIC = r"纯\s*(?:配乐|音乐|bgm)|只(?:要|用|保留|放)?(?:配乐|音乐|bgm)|(?:不要|去掉|取消|不用|无)(?:配音|旁白|人声|讲解)"
VOICE = r"配音(?:讲解|解说)|人声(?:讲解|解说|旁白)|(?:改成|切回|加上|换成|恢复)(?:有声|讲解|配音|旁白)|用(?:我|自己)的录音"
SAVE = r"(?:另存|保存|存|固化|更新)(?:成|为|到|一下)?(?:我的|这个|当前|个人|专属|模板|风格|[「“【])"


def audio_request(header):
    music = re.search(MUSIC, header, re.I)
    voice = re.search(VOICE, re.sub(MUSIC, "", header, flags=re.I))
    if music and voice:
        raise ValueError("同一句有配音和纯配乐两种要求，请先选一种声音。")
    return "bgm_only" if music else "narration" if voice else None


def select_course(request, *, default=None):
    header, text = split_course(request)
    head = re.sub(r"[【】「」“”\x60]", "", header.lower())
    explicit = [key for key in TYPES if key in head]
    def ask(why):
        return dict(status="needs_input", matched_skill=None, stage="第 02 关",
                    reason=why, available_skills=list(TYPES), manuscript=text)
    if len(explicit) > 1:
        return ask("请先选一个课件入口。")
    given = explicit[0] if explicit else default
    revision = re.search(EDIT, head) or re.search(SAVE,header)
    if not text and (revision or given and re.search(r"(?:改|调|换).{0,6}(?:底色|字体|笔触|重点色|录音)", head)):
        if given is None and not re.search(EDIT, head):
            return None
        owner = given or PPT
        return dict(status="matched", matched_skill=owner, stage="第 02 关",
                    scene_name=TYPES[owner], edit=header, manuscript="",
                    next_step="沿用当前工程。缺少工程时索取工程，保存风格时不带素材。")
    personal = None
    if given or re.search(r"用|按|专属风格", header) or (text and not re.search(r"[，,。 ]",header)):
        try:
            from engine.course_presets import requested
        except ImportError:
            requested = None  # standalone routing self-test without the shared kit
        if requested:
            try:
                personal = requested(header)
            except (OSError, ValueError, TypeError) as exc:
                return ask(str(exc))
    if personal:
        code = personal["type"]
        head = head.replace(personal["name"].lower(), "")
    board = bool(re.search(BOARD_HINT, head)) or head.strip()=="白板"
    flip = bool(re.search(FLIP_HINT, head))
    news = bool(re.search(NEWS_HINT, head))
    academy = bool(re.search(r"浅米白学院|学院微课|代码微课|代码课件",head))
    try:
        audio = audio_request(head)
    except ValueError as exc:
        return ask(str(exc))
    multiple=bool(re.search(r"[+＋]|再(?:用|做|加)|然后|或|混合|组合|同时|切到",head))
    if multiple and re.search(PPT_HINT,head) and (board or flip or news):
        return ask("请先选一个独立入口，暂不自动编排多个制作步骤。")
    if sum([board, flip or news, academy]) > 1:
        return ask("请先选代码微课、图片翻页或白板讲解中的一种。")
    if personal:
        if (board and code!="W") or (flip and code!="F") or (academy and code!="A") or news:
            return ask("个人模板与指定类型冲突，请选一种。")
    elif not (board or flip or news or academy) and given and re.search(
            r"(?:ppt-motion-course|image-flip-course|whiteboard-explainer)\s*的\s*[^，,。 ]+", head) and not re.search(PPT_HINT,head):
        return ask("找不到这个模板，请核对风格名。")
    else:
        code = ("W" if board else "F" if flip else "C" if news else "A"
            if academy else {PPT:"A", FLIP:"F", BOARD:"W"}.get(given))
    if not code and re.search(PPT_HINT, head):
        code = "A"
    if not code:
        if re.search(r"第\s*(?:0?2|二)\s*关",head):
            return ask("想做代码微课、图片翻页，还是白板讲解？")
        return None
    if (audio=="bgm_only" and code not in ("F","C")) or (audio=="narration" and code=="C"):
        return ask("两种声音可在图片翻页课件上切换。请确认制作类型。")
    name, style = KINDS[code]
    if given in (FLIP,BOARD) and name != given:
        return ask("点名的子 Skill 和制作要求冲突，请确定一种。")
    aspect=("9:16" if re.search("竖屏|竖版|9[:：]16",head) else
            "16:9" if re.search("横屏|横版|16[:：]9",head) else None)
    if personal:
        aspect = aspect or personal["aspect"]
        style = personal["name"]
    if code=="F" and re.search("上图下文",head) and aspect=="16:9":
        return ask("上图下文使用竖屏，横屏为左图右文。请确认一种。")
    if code=="F" and not aspect:
        aspect="9:16"
    return dict(status="matched", stage="第 02 关", matched_skill=name, aspect=aspect,
                audio_mode=audio or (personal["audio"] if personal else "bgm_only" if code=="C" else "narration"),
                preset=personal,
                scene_name=TYPES[name], style_code=code, style_name=style, manuscript=text,
                next_step="按正文和已有附件生成预览。缺文案或必要配图时只补缺项。")


if __name__=="__main__":
    import json
    import sys
    print(json.dumps(select_course(sys.stdin.read()),ensure_ascii=False))
