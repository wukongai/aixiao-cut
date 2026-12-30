"""Small, deliberately scoped changes. The storyboard never changes in place."""
from __future__ import annotations
import copy
import re

COLORS = {
    "天蓝": "#168ADA", "深蓝": "#163668", "蓝": "#2563DB", "墨绿": "#185441",
    "绿色": "#16835B", "绿": "#16835B", "橘": "#E84B1F", "橙": "#E84B1F",
    "红": "#D43131", "粉": "#ED5D91", "紫": "#7343CA", "金": "#AD761F",
    "黄": "#FFDA39", "暖白": "#FFF9EE", "米白": "#FAF6EC", "白": "#FFFFFF",
    "黑": "#18191C", "灰": "#626469", "青": "#087D83",
}
PARTS = [
    ("下划线|底线|划线|画线|强调线", "line"), ("边框|外框|框线|框选线", "edge"),
    ("字幕", "sub"), ("背景|底色|纸张", "bg"), ("标题字|标题|正文|文字", "ink"),
    ("主色|强调|高亮|主题色|重点|橙色|配色", "accent"),
]
PAGE = re.compile(r"第?\s*(\d+|[一二两三四五六七八九十]+)\s*[页屏幕张]")
FIELDS = {"line", "edge", "sub", "bg", "ink", "accent", "style", "title", "lead", "accentText"}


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


def parse_edit(command):
    s = command.strip()
    exact = re.fullmatch(r"(\d+|all)\.([a-zA-Z]+)=(.+)", s)
    if exact:
        page, key, val = exact.groups()
        n = None if page == "all" else int(page)
        if key not in FIELDS or (key == "style" and val not in ("A", "B")):
            raise ValueError("不支持的局部修改字段或风格")
        if key not in {"style", "title", "lead", "accentText"} and not re.fullmatch("#[0-9a-fA-F]{6}", val):
            raise ValueError("颜色请使用 #RRGGBB")
        return n, key, val
    if re.search(r"最后|倒数|上[一半]|下[一半]|前几|后几|部分|[前后][一二两三四五六七八九十0-9]+页", s):
        raise ValueError("请明确目标页码")
    s = s.replace("每一页", "每页")
    pages = PAGE.findall(s)
    if len(pages) > 1 or re.search(r"[到至、\-]\s*第?[\d一二两三四五六七八九十]+\s*页", s):
        raise ValueError("每条 --edit 请只指定一页，可以重复传入")
    n = number(pages[0]) if pages else 1 if "封面" in s or "首页" in s else None
    if n is None and re.search(r"最后|其中|那张|第|某|这个|这张|只把.{1,4}张|(?<!每)(?<!所有)页", s):
        raise ValueError("未能确定目标页，请明确页码")
    if re.search("还原|恢复.*(?:原|样板|默认)|重置", s):
        return n, "reset", ""
    for pattern, style in [("白板|手绘|风格\\s*B|B\\s*风格", "B"),
                           ("学院|微课|开营|风格\\s*A|A\\s*风格", "A")]:
        if re.search(pattern, s, re.I):
            return n, "style", style
    label = re.search(r"(副标题|主标题|标题)(?:文字)?(?:改成|换成|改为|换为)[“「\"](.+?)[”」\"]", s)
    if label:
        return n, "lead" if label[1] == "副标题" else "title", label[2]
    value = re.split(r"换成|调成|换为|设为|改成|改为|变成|用", s)[-1]
    matches = re.findall(r"#[a-fA-F0-9]{6}(?![a-fA-F0-9])|" + "|".join(COLORS), value)
    if len(matches) != 1:
        raise ValueError("请指定一个颜色或 #RRGGBB，或明确学院风 / 白板手绘风")
    key = next((v for pattern, v in PARTS if re.search(pattern, s)), "accent")
    return n, key, COLORS.get(matches[0], matches[0])


def apply_edits(base, previous, commands, reset=False):
    edits = {} if reset else copy.deepcopy(previous)
    for cmd in commands or []:
        # Resolve explicit last-page references before interpreting Chinese numerals.
        cmd = re.sub(r"最后一页|末页", "第"+str(len(base["pages"]))+"页", cmd)
        page, key, value = parse_edit(cmd)
        if page is not None and not 1 <= page <= len(base["pages"]):
            raise ValueError(f"第 {page} 页不存在")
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
            if illustration and field in {"title", "lead", "accentText"}:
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
