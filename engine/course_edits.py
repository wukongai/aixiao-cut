"""Small, deliberately scoped changes. The storyboard never changes in place."""
from __future__ import annotations
import copy
import re

COLORS = {
    "浅蓝": "#E2F0FF", "湖蓝": "#14758E", "藏蓝": "#172F51", "浅灰": "#ECEEF0",
    "奶油白": "#FFF8E7", "米黄色": "#F5E9C9", "浅米白": "#FAF7EF", "珊瑚红": "#E55347",
    "暖灰": "#EAE7DF", "深绿": "#215944", "浅绿": "#DDF2E5", "深灰": "#3C4149",
    "天蓝": "#168ADA", "深蓝": "#163668", "蓝": "#2563DB", "墨绿": "#185441",
    "绿色": "#16835B", "绿": "#16835B", "橘": "#E84B1F", "橙": "#E84B1F",
    "红": "#D43131", "粉": "#ED5D91", "紫": "#7343CA", "金": "#AD761F",
    "黄": "#FFDA39", "暖白": "#FFF9EE", "米白": "#FAF6EC", "白": "#FFFFFF",
    "黑": "#18191C", "灰": "#626469", "青": "#087D83",
}
PARTS = [
    ("下划线|底线|划线|画线|强调线", "line"), ("边框|外框|框线|框选线", "edge"),
    ("字幕", "sub"), ("背景|底色|纸张|底板|底纸", "bg"), ("标题字|标题|正文|文字", "ink"),
    ("点缀|主色|强调|高亮|主题色|重点|橙色|配色", "accent"),
]
PAGE = re.compile(r"第?\s*(\d+|[一二两三四五六七八九十]+)\s*[页屏幕张]")
FONTS = {"宋体": '"Songti SC","STSong","Noto Serif CJK SC","SimSun",serif',
         "黑体": '"Heiti SC","SimHei","Noto Sans CJK SC","PingFang SC",sans-serif',
         "楷体": '"Kaiti SC","STKaiti","KaiTi","Noto Serif CJK SC",serif',
         "苹方": '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif',
         "微软雅黑": '"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif',
         "思源黑体": '"Source Han Sans SC","Noto Sans CJK SC","PingFang SC",sans-serif',
         "思源宋体": '"Source Han Serif SC","Noto Serif CJK SC","Songti SC",serif'}
FIELDS = {"font", "stroke", "line", "edge", "sub", "bg", "ink", "accent", "style", "title", "lead", "accentText"}


def number(s):
    if s.isdigit():
        return int(s)
    if s == "两":
        return 2
    digits = "零一二三四五六七八九"
    if "十" in s:
        a, b = s.split("十", 1)
        return (digits.index(a) if a else 1)*10 + (digits.index(b) if b else 0)
    if len(s) != 1:
        raise ValueError("请用阿拉伯数字指定页码")
    return digits.index(s)


def checked(key, value):
    if key == "font":
        if value not in FONTS:
            raise ValueError("请指定一种支持的中文字体，如宋体、黑体、楷体、苹方")
    elif key == "stroke":
        if isinstance(value, bool) or not .4 <= float(value) <= 2.5:
            raise ValueError("笔触粗细可选 0.4 至 2.5 倍")
        return float(value)
    elif key == "style":
        if value not in ("A","B"):
            raise ValueError("请指定 A 或 B")
    elif key in {"title","lead","accentText"}:
        if not isinstance(value,str):
            raise ValueError("页面文字无效")
    elif key not in FIELDS or not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
        raise ValueError("颜色请使用 #RRGGBB")
    return value


def parse_edit(command):
    s = command.strip()
    exact = re.fullmatch(r"(\d+|all)\.([a-zA-Z]+)=(.+)", s)
    if exact:
        page, key, val = exact.groups()
        n = None if page == "all" else int(page)
        return n, key, checked(key,val)
    s = re.sub(r"[，,。；;\s]*(?:其他|其它|其余|别的)(?:页|页面|部分|都|的)*(?:保持原样|保持不变|不要动|别动|不动|不变)[。！!]*$","",s)
    guard = re.search(r"[，,。；;\s]+前([一二两三四五六七八九十\d]+)页(?:保持原样|保持不变|不动|不变)[。！!]*$", s)
    if guard:
        s = s[:guard.start()]
        selected = PAGE.findall(s)
        if len(selected) != 1 or number(selected[0]) <= number(guard[1]):
            raise ValueError("目标页与要求保留的页码冲突")
    if re.search(r"最后|倒数|上[一半]|下[一半]|前几|后几|部分|[前后][一二两三四五六七八九十0-9]+页", s):
        raise ValueError("请明确目标页码")
    s = s.replace("每一页", "每页")
    pages = PAGE.findall(s)
    if len(pages) > 1 or re.search(r"[到至、\-]\s*第?[\d一二两三四五六七八九十]+\s*页", s):
        raise ValueError("每条 --edit 请只指定一页，可以重复传入")
    n = number(pages[0]) if pages else 1 if "封面" in s or "首页" in s else None
    if n is None and re.search(r"最后|其中|那张|第|某|这个|这张|只把.{1,4}张|(?<!每)(?<!所有)页", s):
        raise ValueError("未能确定目标页，请明确页码")
    label = re.search(r"(副标题|主标题|标题)(?:文字)?(?:改成|换成|改为|换为)[“「\"](.+?)[”」\"]", s)
    if label:
        return n, "lead" if label[1] == "副标题" else "title", label[2]
    if re.search("还原|恢复.*(?:原|样板|默认|页)|重置", s):
        return n, "reset", ""
    value = re.split(r"换成|调成|换为|设为|改成|改为|变成|页为|用", s)[-1]
    fonts = [f for f in sorted(FONTS,key=len,reverse=True) if f in value]
    if fonts:
        return n, "font", fonts[0]
    if "字体" in s and not re.search("颜色|字色",s):
        raise ValueError("请指定支持的中文字体")
    if re.search("笔触|笔画|线条|线宽|画笔|描边|粗细|划线",s):
        multiple = re.search(r"(\d+(?:\.\d+)?)\s*(倍|%|％)",value)
        if multiple:
            factor=float(multiple[1])/(1 if multiple[2]=="倍" else 100)
            if multiple[2]!="倍" and re.search("加粗|粗一点|调粗|细一点|调细|减细",s):
                factor=1+(-factor if "细" in s else factor)
            return n,"stroke",checked("stroke",factor)
        if re.search("加粗|粗点|粗一|变粗|调粗|更粗|粗$|细点|细一|变细|调细|更细|细$",s):
            return n,"stroke",.72 if "细" in s.replace("粗细","") else 1.4
    for pattern, style in [("白板|手绘|风格\\s*B|B\\s*风格", "B"),
                           ("学院|微课|开营|风格\\s*A|A\\s*风格", "A")]:
        if re.search(pattern, value, re.I):
            return n, "style", style
    matches = re.findall(r"#[a-fA-F0-9]{6}(?![a-fA-F0-9])|" + "|".join(sorted(COLORS,key=len,reverse=True)), value)
    if len(matches) != 1:
        raise ValueError("请指定一个颜色或 #RRGGBB，或明确学院风 / 白板手绘风")
    if re.search("笔触|画笔|笔画|描边",s):
        return n,"ink",COLORS.get(matches[0],matches[0])
    key = next((v for pattern, v in PARTS if re.search(pattern, s)), "accent")
    return n, key, COLORS.get(matches[0], matches[0])


def command_steps(commands):
    for command in commands or []:
        if re.match(r"(?:all|\d+)\.",command) or re.search(r"[“「\"]",command):
            yield command
            continue
        # Carry the scope only inside the same request. Never widen a page edit silently.
        scope=""
        for clause in re.split(r"[，,；;。](?!\s*(?:前.{1,3}页|其他|其它|其余|别的))",command.strip(" 。")):
            clause=clause.strip()
            if not clause:
                continue
            if re.search(r"整片|全部|所有|全局|每页|每一页",clause):
                scope=""
            target = re.search(r"最后一页|末页|首页|封面|第\s*(?:\d+|[一二两三四五六七八九十]+)\s*[页屏幕张]",clause)
            if target:
                scope=target[0]
            elif scope:
                clause=scope+clause
            yield clause


def apply_edits(base, previous, commands, reset=False, *, history=None, author="A"):
    edits = {} if reset else copy.deepcopy(previous)
    for cmd in command_steps(commands):
        # Resolve explicit last-page references before interpreting Chinese numerals.
        cmd = re.sub(r"最后一页|末页", "第"+str(len(base["pages"]))+"页", cmd)
        page, key, value = parse_edit(cmd)
        if page is not None and not 1 <= page <= len(base["pages"]):
            raise ValueError(f"第 {page} 页不存在")
        if author != "A" and key not in {"accent","ink","sub","bg","font","stroke","reset","line"}:
            raise ValueError("该类型没有此部件，请核对目标")
        if history is not None:
            history.append((page,key,value))
        changed = False
        for i, p in enumerate(base["pages"], 1):
            if page is not None and page != i:
                continue
            k = str(i)
            if key == "reset":
                edits.pop(k, None)
                changed = True
                continue
            field = key
            illustration = p["kind"] == "illustration" and base["aspect"] == "9:16"
            if illustration and field in {"title", "lead", "accentText", "font", "stroke"}:
                raise ValueError("竖版插画使用手绘字形，换文案请用通用分镜")
            if illustration:
                style = edits.get(k, {}).get("style", base["style"])
                if field == "line" and (style != "B" or p["art"] not in (1, 4)):
                    continue
                if field == "edge" and (p["art"] not in (3, 4) and not (style == "B" and p["art"] == 0)):
                    continue
            if field == "edge" and p["kind"] != "cards" and not illustration:
                if page is None:
                    continue
                field = "line"
            if field == "line" and not p.get("accent") and not illustration:
                continue
            if field == "lead" and p["kind"] == "cards":
                continue
            edits.setdefault(k, {})[field] = value
            changed = True
        if not changed:
            raise ValueError("目标页没有这项元素，请指定匹配的页码或部件")
    return edits
