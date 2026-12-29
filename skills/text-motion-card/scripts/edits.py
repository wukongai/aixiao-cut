"""One-shot visual requests. Persist data only. Never edit an installed preset."""
from __future__ import annotations

import copy
import json
import re

NAMES = {
    "墨绿": "#116653", "薄荷绿": "#50debb", "翡翠绿": "#149268", "森林绿": "#146040",
    "绿": "#178249", "天蓝": "#7dbaff", "蓝": "#2046b5", "宝蓝": "#154bd7",
    "深蓝": "#0a2352", "藏蓝": "#0a2352", "雾霾蓝": "#59778c", "湖蓝": "#087b98",
    "朱红": "#a12a20", "酒红": "#9b1e35", "红": "#dd302b", "珊瑚橙": "#ff9469",
    "橙": "#e27624", "玫红": "#ab2138", "粉": "#f492bb", "金": "#ffd344",
    "黄": "#ffdc40", "浅紫": "#e9a5ff", "紫": "#6841ad", "梅紫": "#873a65",
    "白": "#ffffff", "黑": "#000000", "灰": "#808080", "米白": "#f8f1e4",
    "暖白": "#f8f1e4", "奶白": "#fff9e8", "棕": "#844514",
}
ROLES = {
    "accent": "重点色 强调色 主色 主题色 主色调 点缀色",
    "focus": "关键词 关键字 重点字 重点词 高亮字 强调字 金字 重点",
    "body": "正文 普通文字 正文字 文字 正文字体",
    "title": "标题 封面标题 主标题",
    "background": "背景 背景色 纸张 底色",
    "number": "数字 序号 编号 页码",
    "rule": "分隔线 横线 细线",
    "progress": "进度条 进度点 进度",
    "seal": "印章 朱印 印章底色",
    "underline": "下划线 下画线 手绘线",
    "strike": "删除线 划掉线 划线 红线",
    "mark": "斜杠 双斜杠",
    "glow": "光晕 光圈",
    "block": "色块 反白条 反白块 高亮块",
    "book": "书名标签 页眉书名",
    "wipe": "转场 转场色",
}
STYLE = {"A": "暖白 暖白书单 书单 治愈 暖白书单治愈",
         "B": "暗黑 黑金 暗黑冲击 冲击 痛点 暗黑冲击痛点",
         "C": "清单 极简 极简快讯 快讯 极简清单 极简快讯清单"}
SPECIAL = {"seal": "A", "underline": "A", "strike": "B", "mark": "B", "glow": "B",
           "block": "C", "book": "C", "wipe": "BC"}
CJK = "零一二三四五六七八九十"


def color_value(value):
    if not isinstance(value, str):
        raise ValueError("颜色应为中文色名或十六进制色号")
    value = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}", value):
        return "#" + "".join(ch * 2 for ch in value[1:])
    if re.fullmatch(r"#[0-9a-f]{6}", value):
        return value
    name = value.removesuffix("色")
    if name in NAMES:
        return NAMES[name]
    raise ValueError(f"未识别颜色 {value}，请指定 #RRGGBB 色号")


def role_name(name):
    if re.fullmatch(r"word:.{1,120}", name) and re.search(r"[^，,。；;！？!?：:\s]", name[5:]):
        return name
    for key, aliases in ROLES.items():
        if name == key or name in aliases.split():
            return key
    raise ValueError(f"未识别修改部位 {name}，请指定部位或用引号标出原文")


def page_number(s):
    if s.isdecimal() and 0 < int(s) <= 999:
        return str(int(s))
    if len(s) == 1 and s in CJK[1:]:
        return str(CJK.index(s))
    raise ValueError("页码应从 1 开始，较大页码请用阿拉伯数字")


def parse(request):
    """Restrict direct CLI prose to explicit scopes. Conversation can also use --color."""
    s = re.sub(r"[。！!]+$", "", request.strip())
    s = re.sub(r"[，,、 ]*(?:其余|其他|其它|别的|剩下的)(?:地方|部分|内容)?(?:都|保持|全部|一律)*不(?:变|动|改)$", "", s)
    s = s.strip()
    if s in ("恢复原样", "恢复样板", "恢复原样板", "还原", "重置", "恢复默认", "恢复原版"):
        return "reset", "0", ""
    s = re.sub(r"^(?:请|帮我|仅|只|就|单独|把|将|调整|改一下|改|给|\s)+", "", s)
    scope = "0"
    match = re.match(r"(?:第)?\s*(\d+|[一二三四五六七八九十]+)\s*(?:页|屏|张|镜)(?:的|里|上|中|只|把|将|\s)*", s)
    if match:
        scope = page_number(match[1])
        s = s[match.end():].strip()
    elif s.startswith(("封面", "首页")) and not s.startswith("封面标题"):
        scope, s = "1", s[2:].removeprefix("的")
    style = re.fullmatch(r"(?:整片|全片|整体)?(?:风格|样式|模板)?(?:换|切换|切|改|用|使用|调整|变|设)?(?:到|成|为|用)?(?:风格|模板|样式)?(.+?)(?:风格|风|版|模板)?", re.sub(r"\s+", "", s))
    if style:
        if style[1] in NAMES and not re.search(r"风|模板|样式|版", s):
            raise ValueError("请明确要改哪个部位的颜色，或指定要换的风格")
        for code, aliases in STYLE.items():
            if style[1].upper() == code or style[1] in aliases.split():
                return "style", scope, code
    match = re.fullmatch(r"(.+?)(?:换成|改成|改为|调成|变成|设成|设为|调整为|换为|换|用|为|=|改)\s*(#[a-fA-F0-9]+|[一-鿿]+)", s)
    if not match:
        raise ValueError("请明确页码、部位和颜色，或指定风格 A、B、C")
    target = re.sub(r"(?:的颜色|颜色|的色彩)$", "", match[1].strip())
    phrase = re.fullmatch(r"""[「『“‘"'](.+?)[」』”’"'](?:这)?(?:[一二两三四五六七八九十\d]+个字|几个字|字样|这行字|的字)?""", target)
    if phrase and re.search(r"""[「」『』“”‘’"']""", phrase[1]):
        raise ValueError("请把多个部位分别指定")
    key = role_name("word:" + phrase[1] if phrase else target)
    return key, scope, color_value(match[2])


def clauses(request):
    """Keep punctuation inside cited copy. Never discard an unrecognised second instruction."""
    close = None
    start = 0
    quotes = dict(zip("「『“‘\"'", "」』”’\"'"))
    for pos, ch in enumerate(request):
        if close:
            if ch == close:
                close = None
        elif ch in quotes:
            close = quotes[ch]
        elif ch in "，,；;":
            yield request[start:pos].strip()
            start = pos+1
    tail = request[start:].strip().rstrip("。！!")
    if not re.fullmatch(r"(?:其余|其他|其它|别的|剩下的)(?:地方|部分|内容)?(?:都|保持|全部|一律)*不(?:变|动|改)", tail):
        yield tail


def read_previous(folder):
    try:
        doc = json.loads((folder / "brief.json").read_text(encoding="utf-8"))
        qa = json.loads((folder / "qa" / "qa-manifest.json").read_text(encoding="utf-8"))
        if (doc["skill"] != "text-motion-card" or qa["skill"] != doc["skill"]
                or doc["audio_mode"] != "bgm_only" or not isinstance(doc["source_text"], str)
                or not isinstance(doc["title"], str) or not isinstance(doc["metadata"], dict)
                or not isinstance(qa["extra"], dict) or not isinstance(qa["audio"], dict)):
            raise ValueError("工程类型或配乐不匹配")
        return doc, qa
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError("上一版需保留完整的 brief.json 和验收清单") from exc


def initial(code):
    return dict(base=code, style=code, pages={}, colors={}, linked=True)


def visible(text):
    return re.sub(r"[，,。；;！？!?：:\s]+", "", text)


def matches(brief, state, key, scope):
    for beat in brief.beats:
        i = str(beat.index)
        style = state["pages"].get(i, state["style"])
        if scope not in ("0", i) or style not in SPECIAL.get(key, "ABC"):
            continue
        if key.startswith("word:") and visible(key[5:]) not in visible(beat.headline):
            continue
        if key == "title" and beat.role != "hook":
            continue
        if key == "strike" and not beat.strike_text:
            continue
        if key == "wipe" and beat is brief.beats[-1]:
            continue
        if key == "book" and (beat.role != "point" or
                             not re.search(r"《[^》\n]{1,13}》", brief.source_text)):
            continue
        if key in ("number", "progress") and style == "C" and beat.role == "hook":
            continue
        if key == "progress" and style == "A" and beat.role == "hook":
            continue
        yield i


def validate(state, brief):
    if (not isinstance(state, dict) or set(state) != set(initial("A"))
            or state["base"] not in STYLE or state["style"] not in STYLE
            or not isinstance(state["pages"], dict) or not isinstance(state["colors"], dict)
            or not isinstance(state["linked"], bool)):
        raise ValueError("原工程的样式数据不完整")
    ids = {str(b.index) for b in brief.beats}
    for i, style in state["pages"].items():
        if i not in ids or style not in STYLE:
            raise ValueError(f"第 {i} 页或模板不存在")
    for scope, entries in state["colors"].items():
        if scope not in ids | {"0"} or not isinstance(entries, dict):
            raise ValueError(f"第 {scope} 页不存在或配色格式错误")
        for key, value in entries.items():
            if role_name(key) != key or color_value(value) != value:
                raise ValueError("原工程含未识别的调整")
            indices = list(matches(brief, state, key, scope))
            if key.startswith("word:") and indices:
                if len(indices) > 1:
                    raise ValueError("多页出现相同文字，请指定页码")
                text = visible(brief.beats[int(indices[0])-1].headline)
                word = visible(key[5:])
                if text.find(word, text.index(word) + 1) >= 0:
                    raise ValueError("同页出现多处相同文字，请给出更完整的原文")
            if not indices:
                raise ValueError(f"找不到对应的文字或部位 {key}，请核对页码和风格")


def switch_page(state, brief, scope, value):
    if scope not in {str(b.index) for b in brief.beats}:
        raise ValueError(f"第 {scope} 页不存在")
    if state["pages"].get(scope, state["style"]) == value:
        return
    # Freeze global colours on all other pages. Only this page gets a new preset.
    colors = state["colors"]
    for key, paint in colors.pop("0", {}).items():
        for i in matches(brief, state, key, "0"):
            colors.setdefault(i, {}).setdefault(key, paint)
    colors.pop(scope, None)
    state["pages"][scope] = value


def resolve(code, brief, prior=None, *, requests=(), colors=(), reset=False, linked=None):
    state = copy.deepcopy(prior if prior is not None else initial(code))
    validate(state, brief)
    if reset:
        state = initial(state["base"])
    operations = []
    for request in requests:
        parts = list(clauses(request))
        if not parts:
            raise ValueError("请明确要调整的部位")
        operations.extend(parse(part) for part in parts)
    for spec in colors:
        match = re.fullmatch(r"(?:(\d+)\.)?(.+)=(.+)", spec)
        if not match:
            raise ValueError("颜色参数示例 2.underline=#116653")
        operations.append((role_name(match[2]), page_number(match[1]) if match[1] else "0",
                           color_value(match[3])))
    for target, scope, value in operations:
        if target == "reset":
            state = initial(state["base"])
        elif target == "style":
            if scope == "0":
                state["style"] = value
                state["pages"].clear()
                state["colors"].clear()
            else:
                switch_page(state, brief, scope, value)
        else:
            if scope == "0" and target != "accent":
                targets = list(matches(brief, state, target, scope))
                if len(targets) == 1:
                    scope = targets[0]
            if scope == "0":
                for entry in state["colors"].values():
                    entry.pop(target, None)
            state["colors"].setdefault(scope, {})[target] = value
        validate(state, brief)
    state["colors"] = {k: v for k, v in state["colors"].items() if v}
    if linked is not None:
        state["linked"] = linked
    return state
