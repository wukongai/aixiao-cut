#!/usr/bin/env python3
"""aixiao-cut（爱小智剪）确定性路由脚本（零外部依赖，可独立自测）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
import live_routes

kit = Path(__file__).resolve().parents[3]
if (kit / 'engine/course_presets.py').is_file():
    sys.path.insert(0, str(kit))

from course_routes import select_course, split_course, SAVE, TYPES
from mg_routes import route_mg, mg_alias, split as split_mg, STYLES as MG_STYLES
from screen_routes import route as route_screen, split_request as split_recording
from story_routing import choose, separate, scene_question

STORY_STYLES = json.loads(Path(__file__).with_name('story-styles.json').read_text(encoding='utf-8'))

def vlog_entry(text, project, header):
    path=kit/'skills'/'vlog-beat-cut'/'scripts'
    missing=dict(status='needs_input',matched_skill=None,reason='请检查本地实拍卡点快剪入口和模板。')
    selector=re.split(r'[：:\n+＋]|(?:片头)?标题',header,maxsplit=1)[0]
    trigger=re.search(r'vlog-beat-cut|第\s*(?:0?7|七)\s*关|实拍卡点|卡点短视频|强鼓点卡点风|日系胶片治愈风|好物种草弹窗风|卡点\s*vlog|(?:手机|实拍|随手拍|开箱|探店|vlog).{0,16}(?:鼓点|按动作|卡点|快剪)',selector)
    if not trigger and (choose(selector,STORY_STYLES) or re.search(r'原理解说|代码微课|图片翻页|录制实操|空镜混剪解说',selector)):
        return None
    if (path/'vlog_route.py').is_file() and (path/'run.py').is_file():
        if str(path) not in sys.path:
            sys.path.insert(0,str(path))
        try:
            from vlog_route import route as vlog_route, split
            if len(header)<len(split(text)[0]) and not vlog_route(header):
                return None
            return vlog_route(text,project)
        except (ImportError,ValueError,OSError,KeyError,TypeError,SyntaxError):
            return missing if trigger else None
    return missing if trigger else None


def broll_entry(text, project, header):
    if any(w in header for w in OUT_OF_SCOPE_KEYWORDS + ROUTE_RULES[-1]['keywords']):
        return None
    path=kit/'skills'/'broll-voice-story'/'scripts'
    if (path/'broll_route.py').is_file():
        if str(path) not in sys.path:
            sys.path.insert(0,str(path))
        from broll_route import route, split_request
        # Existing modes can introduce content with + or a comma. Don't route on that text.
        if len(header)<len(split_request(text)[0]) and not route(header,project):
            return None
        return route(text,project)
    if 'broll-voice-story' in re.split(r'[：:\n]',text,maxsplit=1)[0].lower():
        return dict(status='needs_input',matched_skill=None,reason='空镜混剪解说未安装，请检查套件入口。')
    return None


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
        "label": "PPT 动效课件与已有工程修改",
        "keywords": ["ppt", "开营介绍", "开营三问", "开营导言", "课程讲解", "课程介绍", "课件", "图文", "微课", "补图", "ppt-motion"],
        "styles": [
            "风格 A｜浅米白学院微课风 (ppt-course-academy)",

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
        "templates": STORY_STYLES,
    },
    {
        "skill": "video-case-auditor",
        "stage": "5-搜案例 / 第 11–12 关",
        "label": "视频视觉审核与爆款风格蒸馏（audit + profile->library-index）",
        "keywords": ["审片", "审核视频", "审核素材", "视觉硬门槛", "蒸馏", "爆款风格", "视觉dna", "风格库", "auditor", "微升级"],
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
    head, story = separate(text,STORY_STYLES)
    if (not story or "story-book-motion" in head.lower()
            or re.search(r"第\s*(?:0?3|三)\s*关|【[^】]+】", head) or choose(head,STORY_STYLES)):
        return head,story
    return text,""


def route_intent(intent: str, from_project=None) -> dict[str, Any]:
    text = intent.strip()
    if not text:
        return {
            "status": "needs_input",
            "matched_skill": None,
            "reason": "缺少具体视频形态或需求描述，请补充你要做的视频类型与文案。",
            "available_skills": [r["skill"] for r in ROUTE_RULES] + ["image-flip-course","whiteboard-explainer","mg-data-explainer","screen-demo-edit","auto-screen-demo","broll-voice-story","vlog-beat-cut","talking-head-pro",live_routes.NAME],
        }

    command, content = split_course(text)
    story_head, story_text = separate_request(text)
    is_story = bool(story_text and (choose(story_head, STORY_STYLES).get("scene_type")
                    or re.search(r"story-book-motion|第\s*(?:0?3|三)\s*关",story_head,re.I)))
    # Inspect just the first command, even when the material mentions a different Skill.
    mg_head,mg_body=split_mg(text,MG_STYLES)
    narrow=min([command,story_head,mg_head if mg_body else text],key=len).strip().lower()
    live = live_routes.route(kit, narrow, from_project)
    if live is not None:
        return live
    from talk_routes import route as talk_route
    talk=talk_route(kit,text,narrow,from_project)
    if talk is not None:return talk
    vlog=vlog_entry(text,from_project,narrow)
    if vlog is not None:
        return vlog
    broll=broll_entry(text,from_project,narrow)
    if broll is not None:
        return broll
    if (from_project and not any(w in narrow for w in OUT_OF_SCOPE_KEYWORDS + ROUTE_RULES[-1]['keywords'])
            and re.search(r'(?:改为|改成|切到|换成|转为).{0,6}(?:录制实操|已有录屏精剪|全自动录屏)',narrow)):
        target=route_screen(narrow.replace('录制实操','自动录屏'))
        if target:
            target['manuscript']=split_recording(text)[1]
            return target
    screen_name=any(n in narrow for n in ('screen-demo-edit','auto-screen-demo'))
    named_elsewhere=any(n in narrow for n in [*(x['skill'] for x in ROUTE_RULES),*TYPES,'mg-data-explainer'])
    recording_header,recording_content=split_recording(text)
    recording_instruction=bool(recording_content and recording_header==narrow and not named_elsewhere)
    if screen_name or recording_instruction:
        if screen_name and named_elsewhere:
            return dict(status='needs_input',matched_skill=None,reason='请确认本次使用哪个制作入口')
        chosen=route_screen(narrow)
        if chosen is not None:
            if chosen['status']=='matched':
                chosen['manuscript']=recording_content
            return chosen
    if not is_story or 'mg-data-explainer' in story_head.lower() or mg_alias(story_head):
        mg = route_mg(text,from_project,OUT_OF_SCOPE_KEYWORDS)
        if mg is not None:
            return mg
    course = None if is_story else select_course(text)
    non_course = any(term in command.lower() for term in
                     ("story-book-motion", "video-case-auditor", "text-motion-card", "实操录屏", "操作录屏",
                      "审片", "蒸馏", "审核视频"))
    if course and not non_course:
        header, manuscript = command, content
    else:
        header, manuscript = story_head, story_text
        course = None
    lowered = header.lower()
    for term in OUT_OF_SCOPE_KEYWORDS:
        if term in lowered:
            return {
                "status": "out_of_scope",
                "matched_skill": None,
                "reason": f"请求命中越界词 '{term}'：工作台仅负责工程化剪辑出片，不修改大纲、不搜公域案例、不自动外部发布。",
                "redirect": "请确认是否回到视频剪辑制作，或将此需求交由对应专责产线处理。",
            }

    # Selectors above separate the command from the lesson before we consider a recording.
    audit = any(s in lowered for s in ROUTE_RULES[-1]['keywords'])
    selected = any(r['skill'] in lowered for r in ROUTE_RULES) or any(n in lowered for n in TYPES)
    continuing=from_project and not content and not selected and not audit and not is_story and not story_text
    other = selected or audit or bool(course and not continuing and not ('录屏' in lowered and not content)) or bool(story_text and choose(story_head, STORY_STYLES))
    if not other:
        screen = route_screen(header,from_project if not manuscript else None)
        if screen is not None:
            return screen
    if not content and not non_course and not is_story and not audit:
        if continuing:
            try:
                from engine.course_presets import read_project, author
                owner=author(read_project(Path(from_project)))
            except (ImportError, OSError, ValueError, TypeError, AttributeError):
                return dict(status="needs_input", matched_skill=None, reason="请指定可编辑的第 02、04、05、06 或 07 关工程")
            return dict(status="matched", matched_skill=owner, scene_name=TYPES[owner], stage="第 02 关",
                        edit=text, manuscript="", next_step="沿用所选工程处理原话，不修改套件。")
        if re.search(SAVE,command) and not course:
            return dict(status="needs_input",matched_skill=None,reason="请沿用最近修改的作品，缺少上下文时只确认要保存的工程。")
    if course is not None:
        return course
    explicit = [r for r in ROUTE_RULES if r["skill"] in lowered]
    if explicit and any(x in lowered for x in ("whiteboard-explainer","image-flip-course")):
        return {"status": "needs_input", "matched_skill": None, "reason": "请先选一个子 Skill。"}
    if len(explicit) > 1:
        return {"status": "needs_input", "matched_skill": None, "reason": "请确认先调用哪一个子 Skill。",
                "available_skills": [r["skill"] for r in explicit]}
    normal = re.sub(r"第\s*0?3\s*关", "第03关", lowered.replace("《", "").replace("》", ""))
    best = explicit[0] if explicit else None
    if best is None and any(word in normal for word in ("审片", "审核视频", "蒸馏", "视觉硬门槛")):
        best = next(r for r in ROUTE_RULES if r["skill"] == "video-case-auditor")
    choice = choose(header,STORY_STYLES) if best is None or best.get("templates") else {}
    if choice.get("style_code") or choice.get("scene_type"):
        best = next(r for r in ROUTE_RULES if r["skill"]=="story-book-motion")
    if best is None:
        best_score = 0
        for rule in ROUTE_RULES:
            score = sum(1 for kw in rule["keywords"] if kw in normal)
            if score > best_score:
                best_score = score
                best = rule

    if best and best["skill"] == "story-book-motion" and any(x in lowered for x in ("操作录屏", "实操录屏", "真人剪辑")):
        best = None
        choice = {}
    if choice.get("status")=="needs_input" and not best:
        return {**choice, "matched_skill":None, "manuscript":manuscript}
    if best is None:
        return {
            "status": "unmatched",
            "matched_skill": None,
            "reason": "未匹配到可制作的视频形态。请按可用清单选择。",
            "available_skills": [
                {"skill": r["skill"], "stage": r["stage"], "label": r["label"]} for r in [*ROUTE_RULES, live_routes.LABEL]
            ],
        }

    if best.get("templates"):
        choice = choice or scene_question()
        return {
            "status": "matched", **choice, "manuscript": manuscript,
            "stage": best["stage"], "matched_skill": best["skill"], "label": best["label"],
            "next_step": "只展示两种类型。沿用已选画风，未指定时使用该类型的默认画风。保留原稿，先预览分镜。明确要求沿用原分镜才选 fixed。",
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
    parser.add_argument("--from-project",type=Path,help="第 02、04、05、06、07、08 或 10 关已有工程，按原类型处理后续操作")
    parser.add_argument("--video", type=Path, help="显式传入本地直播文件或目录时调用直播切片入口")
    parser.add_argument("--out", type=Path, help="直播切片新工程目录")
    args = parser.parse_args(argv)
    if args.out and not args.video:
        parser.error("--out 需要 --video")
    if args.video and args.json:
        parser.error("--json 仅查询路由，执行时请去掉该选项")

    intent = args.intent
    from_stdin = False
    if not intent and not sys.stdin.isatty():
        intent = sys.stdin.read().strip()
        from_stdin = True

    result = route_intent(intent,args.from_project)
    if args.video:
        args.intent = intent
        return live_routes.execute(kit, result, args)
    if args.json or from_stdin:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result.get("matched_skill") == "story-book-motion":
        if result.get("scene_types"):
            print(result["reason"])
            print(" / ".join(item["scene_name"] for item in result["scene_types"]))
        elif result.get("reason"):
            print(result["reason"])
        else:
            print(result["scene_name"])
    else:
        print(f"状态: {result['status']} | 路由目标: {result.get('matched_skill') or '无'}")
        print(result.get("reason") or result.get("next_step", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
