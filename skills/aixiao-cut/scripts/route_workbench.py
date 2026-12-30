#!/usr/bin/env python3
"""aixiao-cut（爱小智剪）确定性路由脚本（零外部依赖，可独立自测）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

STORY_STYLES = json.loads(Path(__file__).with_name('story-styles.json').read_text(encoding='utf-8'))

ROUTE_RULES = [
    {
        "skill": "text-motion-card",
        "stage": "第 01 关",
        "label": "纯文字动效视频（纯 BGM）",
        "keywords": ["纯文字", "书单", "金句", "文字动效", "纯bgm", "纯 bgm", "text-motion", "纳瓦尔", "清单片"],
        "styles": [
            "风格 A｜暖白书单治愈风 (text-motion-warm-book)",
            "风格 B｜暗黑冲击痛点风 (text-motion-dark-impact)",
            "风格 C｜极简快讯清单风 (text-motion-minimal-list)",
        ],
    },
    {
        "skill": "ppt-motion-course",
        "stage": "第 02 关",
        "label": "PPT 课程讲解（默认横版，可选竖版）与图文动效",
        "keywords": ["ppt", "开营介绍", "开营三问", "开营导言", "课程讲解", "课程介绍", "课件", "图文", "微课", "白板", "手绘", "科普", "热点新闻", "补图", "ppt-motion"],
        "styles": [
            "风格 A｜浅米白学院微课风 (ppt-course-academy)",
            "风格 B｜白板手绘科普风 (ppt-course-whiteboard)",
            "风格 C｜热点新闻图文快讯风 (ppt-course-news-flash)",
        ],
    },
    {
        "skill": "story-book-motion",
        "stage": "第 03 关",
        "label": "四幕插画绘本与按故事创作的代码动画",
        "keywords": ["story-book-motion", "插画绘本", "绘本动效", "绘本故事", "绘本动画", "四幕绘本",
                     "水墨画风", "水墨动画", "水墨动效", "水墨寓言", "水墨风", "水墨短片",
                     "黑白漫画", "心理漫画", "剪贴漫画", "剪贴画风", "春水风格", "春水模板", "一个句号的女孩",
                     "第03关", "第三关", "一个句号风格", "一个句号模板", "动效代码", "代码动画"],
        "styles": [item["display_name"] for item in STORY_STYLES.values()],
        "templates": STORY_STYLES,
    },
    {
        "skill": "video-case-auditor",
        "stage": "5-搜案例 / 第 11–12 关",
        "label": "视频视觉审核与爆款风格蒸馏（audit + profile->library-index）",
        "keywords": ["审片", "审核视频", "视觉硬门槛", "蒸馏", "爆款风格", "视觉dna", "风格库", "auditor", "微升级"],
        "styles": [
            "模式 1｜audit 自动审片（PASS/REJECT + 4 层逐项原因）",
            "模式 2A｜高保真骨架复刻",
            "模式 2B｜跨行业换肤微升级",
            "模式 2C｜只借节奏融入已有模板",
        ],
    },
]

OUT_OF_SCOPE_KEYWORDS = ["改大纲", "搜公域案例", "抓抖音", "发布到抖音", "推布丁", "付费api", "修改video-factory"]


# Only the request before the first content boundary determines routing.
# Treat everything after it as text, including quoted instructions or other skill names.
def separate_request(text):
    parts = re.split(r"[：:\n+＋]", text, maxsplit=1)
    if len(parts) == 1:
        return text, ""
    if re.search(r"第\s*(?:0?3|三)\s*关|【[^】]+】",parts[0]):
        return parts[0].strip(),parts[1].strip()
    # A colon in an unrelated request must not hide a prohibited action.
    if not any(rule.get("templates") and
               (rule["skill"] in parts[0].lower() or match_styles(parts[0],[rule]))
               for rule in ROUTE_RULES):
        return text, ""
    return parts[0].strip(), parts[1].strip()


def match_styles(header, rules):
    """Prefer explicit selectors. Resolve overlapping names by position, not keywords."""
    normalized = re.sub(r"[\s`《》「」“”]", "", header)
    labels = list(re.finditer(r"【([^】]+)】", normalized))
    hits = []
    for rule in rules:
        for code, item in rule.get("templates", {}).items():
            title = item["display_name"]
            for name in [title, *item.get("aliases", [])]:
                token = re.sub(r"\s", "", name)
                if not labels and token in ("一个句号","春水") and normalized != token:
                    if not re.search(r"(?:用|按|的)"+token+r"(?:模板|风格|$)", normalized):
                        continue
                for match in re.finditer(re.escape(token),normalized):
                    # Bracketed selectors match only as a whole. Bare selectors
                    # elsewhere in the same request are still independent choices.
                    if any(b.start()<match.start()<b.end() and match.span()!=b.span(1) for b in labels):
                        continue
                    hits.append((*match.span(),(rule["skill"],code,title)))
    # A short alias can be part of another public name, e.g. 心理漫画.
    return list(dict.fromkeys(key for start,end,key in hits if not any(
        a<=start and end<=b and b-a>end-start for a,b,_ in hits)))


def route_intent(intent: str) -> dict[str, Any]:
    text = intent.strip()
    if not text:
        return {
            "status": "needs_input",
            "matched_skill": None,
            "reason": "缺少具体视频形态或需求描述，请补充你要做的视频类型与文案。",
            "available_skills": [r["skill"] for r in ROUTE_RULES],
        }

    header, manuscript = separate_request(text)
    lowered = header.lower()
    for term in OUT_OF_SCOPE_KEYWORDS:
        if term in lowered:
            return {
                "status": "out_of_scope",
                "matched_skill": None,
                "reason": f"请求命中越界词 '{term}'：工作台仅负责工程化剪辑出片，不修改大纲、不搜公域案例、不自动外部发布。",
                "redirect": "请确认是否回到视频剪辑制作，或将此需求交由对应专责产线处理。",
            }

    explicit = [r for r in ROUTE_RULES if r["skill"] in lowered]
    if len(explicit) > 1:
        return {"status": "needs_input", "matched_skill": None, "reason": "请确认先调用哪一个子 Skill。",
                "available_skills": [r["skill"] for r in explicit]}
    normal = re.sub(r"第\s*0?3\s*关", "第03关", lowered.replace("《", "").replace("》", ""))
    best = explicit[0] if explicit else None
    if best is None and any(word in normal for word in ("审片", "审核视频", "蒸馏", "视觉硬门槛")):
        best = next(r for r in ROUTE_RULES if r["skill"] == "video-case-auditor")
    matches = match_styles(header, explicit or ROUTE_RULES)
    if best is None or best.get("templates"):
        if len(matches)>1:
            return {"status":"needs_input","matched_skill":None,"reason":"请选一个风格。","styles":[m[2] for m in matches],"manuscript":manuscript}
        if matches:
            best = next(r for r in ROUTE_RULES if r["skill"]==matches[0][0])
    if best is None:
        best_score = 0
        for rule in ROUTE_RULES:
            score = sum(1 for kw in rule["keywords"] if kw in normal)
            if score > best_score:
                best_score = score
                best = rule

    # Preserve unknown personal names for the host. Never silently pick a
    # nearby public template when one of the choices is unresolved.
    labels = re.findall(r"【([^】]+)】", header)
    rules = explicit or ROUTE_RULES
    if labels and (best is None or best.get("templates")):
        unknown = [name for name in labels if not match_styles("【"+name+"】",rules)]
        if unknown:
            return {"status":"needs_input","matched_skill":explicit[0]["skill"] if explicit else None,
                    "manuscript":manuscript, "requested_styles":labels,
                    "reason":"请先核对个人风格，如有多个选择只问要用哪个。"}
    if best and best["skill"] == "story-book-motion" and any(x in lowered for x in ("操作录屏", "实操录屏", "真人剪辑")):
        best = None
    if best is None:
        return {
            "status": "unmatched",
            "matched_skill": None,
            "reason": "未匹配到可制作的视频形态。请按可用清单选择。",
            "available_skills": [
                {"skill": r["skill"], "stage": r["stage"], "label": r["label"]} for r in ROUTE_RULES
            ],
        }

    if best.get("templates"):
        choice = {"style_code":matches[0][1], "style_name":matches[0][2]} if matches else {}
        return {
            **choice, "manuscript": manuscript,
            "status": "matched", "stage": best["stage"], "matched_skill": best["skill"],
            "label": best["label"], "styles": best["styles"],
            "next_step": "读取同级子 Skill，传入已选风格及原文。缺正文先用已有稿件。主动预览分镜，确认后导出。明确要求沿用原分镜才选 fixed。",
        }

    return {
        "status": "matched",
        "matched_skill": best["skill"],
        "stage": best["stage"],
        "label": best["label"],
        "styles": best["styles"],
        "next_step": f"调用子 Skill `{best['skill']}`，先生成分页/分镜大纲给用户确认，再执行渲染。",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Editing Workbench 总控路由检查")
    parser.add_argument("--intent", default="", help="用户一句话剪辑意图；为空时尝试从 stdin 读取")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出")
    args = parser.parse_args(argv)

    intent = args.intent
    from_stdin = False
    if not intent and not sys.stdin.isatty():
        intent = sys.stdin.read().strip()
        from_stdin = True

    result = route_intent(intent)
    if args.json or from_stdin:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"状态: {result['status']} | 路由目标: {result.get('matched_skill') or '无'}")
        if result.get("style_name"):
            print("风格", result["style_name"])
        print(result.get("reason") or result.get("next_step", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
