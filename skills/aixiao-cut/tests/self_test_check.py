#!/usr/bin/env python3
"""总控 Skill 独立自测脚本（供 skill_self_test.py 在隔离副本中执行）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from route_workbench import route_intent  # noqa: E402


def main() -> int:
    r1 = route_intent("帮我把纳瓦尔宝典做成纯文字动效纯BGM视频")
    r2 = route_intent("把这份干货做成白板手绘科普PPT图文动效视频")
    r3 = route_intent("帮我搜公域案例并改大纲")
    r4 = route_intent("")

    assert r1["status"] == "matched" and r1["matched_skill"] == "text-motion-card"
    assert r2["status"] == "matched" and r2["matched_skill"] == "whiteboard-explainer"
    assert r3["status"] == "out_of_scope"
    assert r4["status"] == "needs_input"

    for request in ("按《春水》风格", "按《一个句号》风格", "第 03 关", "第三关", "水墨画风做一条原创故事", "用一个句号的女孩讲一个故事", "黑白心理漫画",
                    "把四张图做成绘本动效", "story-book-motion 让水墨动画里的白板动起来",
                    "用 story-book-motion 给课件中的小故事做动画"):
        new = route_intent(request)
        assert new["matched_skill"] == "story-book-motion" and "fixed" in new["next_step"]
    assert route_intent("心理漫画制作的操作录屏")["status"] == "unmatched"
    assert route_intent("把水墨画风推布丁")["status"] == "out_of_scope"
    assert route_intent("给视频做蒸馏审片")["matched_skill"] == "video-case-auditor"

    assert route_intent("给这条水墨动画审片")["matched_skill"] == "video-case-auditor"
    assert route_intent("水墨风格分镜蒸馏")["matched_skill"] == "video-case-auditor"
    assert route_intent("story-book-motion 和 ppt-motion-course")["status"] == "needs_input"

    for head,owner in [('代码微课','ppt-motion-course'),('图片翻页课件','image-flip-course'),('白板手绘科普','whiteboard-explainer')]:
        hit=route_intent(head+'：如何发布到抖音，如何用水墨代码动画。')
        assert hit['matched_skill']==owner and hit['manuscript'].startswith('如何发布')
    assert route_intent("保存成我的专属风格，以后照这个出")["status"]=="needs_input"
    assert route_intent("用 ppt-motion-course 的图片翻页课件，纯配乐快讯：请用白板解释。")["audio_mode"]=="bgm_only"
    assert route_intent("图片翻页课件，配音讲解，纯配乐快讯：这段内容。")["status"]=="needs_input"
    for key,style in zip('ABC',('科技深黑数据风','商业浅白财经风','原理解说科普风')):
        line='用水墨代码动画做一张 PPT，推布丁。'
        result=route_intent('用 mg-data-explainer 的【'+style+'】，把下面内容做成视频：'+line)
        assert result['matched_skill']=='mg-data-explainer' and result['style_code']==key
        assert result['manuscript']==line
    assert route_intent('用 mg-data-explainer 和 story-book-motion：这段。')['status']=='needs_input'
    assert route_intent('科技深黑数据风，推布丁：原文。')['status']=='out_of_scope'
    assert route_intent('用原理解说科普风做视频')['status']=='needs_input'
    assert route_intent('用图片翻页课件：原理解说科普风。')['matched_skill']=='image-flip-course'
    assert route_intent("科技深黑数据风，16:9：2020 年 10。")['manuscript']=='2020 年 10。'
    assert route_intent("用 mg-data-explainer 的【未知风格】：2020 年 10。")['status']=='needs_input'
    assert route_intent("用 mg-data-explainer 的科技深黑数据风【第 02 关，原理解说科普风】")['style_code']=='A'
    assert route_intent("审核视频里的动态图表")['matched_skill']=='video-case-auditor'
    for shot in ('水墨+她在课堂看到了商业浅白财经风。','代码动画+她请老师讲解原理科普。'):
        assert route_intent(shot)['matched_skill']=='story-book-motion'
    assert route_intent("用 mg-data-explainer 的未知风格：2020 年 10。")['status']=='needs_input'
    for msg in ('用水墨，故事是她在课堂看到了商业浅白财经风。','代码动画，故事里她请老师讲解原理科普。'):
        assert route_intent(msg)['matched_skill']=='story-book-motion'
    count=42
    for msg,expected in [('把【纳瓦尔宝典】做成纯文字动效','text-motion-card'),
                         ('把【开营介绍】做成 PPT 课程讲解','ppt-motion-course'),
                         ('给【去年夏天】这条视频审片','video-case-auditor'),
                         ('用【白板手绘科普风】做 PPT 课程讲解','whiteboard-explainer')]:
        assert route_intent(msg)['matched_skill']==expected
        count+=1
    for code, name in zip('ABCDE', ['治愈水彩绘本','国风新中式水墨','黑白极简心理漫画','水墨代码动画','黑白心理漫画代码动画']):
        for head in [name, f'用 story-book-motion 的【{name}】模板，把下面这段内容做成视频', f'用{name}']:
            text='她打开 PPT，写下一个句号，又删掉「用水墨代码动画审片」这句话。'
            hit=route_intent(head+'：'+text)
            assert hit['matched_skill']=='story-book-motion' and hit['style_code']==code
            assert hit['engine']==('hyperframes' if code in 'ABC' else 'canvas')
            assert hit['manuscript']==text and hit['style_name']==name
            assert 'styles' not in hit and 'scene_types' not in hit
            count+=1
    assert route_intent("水墨代码动画或黑白心理漫画代码动画")["status"]=="needs_input"
    assert route_intent("用 story-book-motion 的【星际风格】：小鸟飞了")["status"]=="needs_input"
    assert route_intent("给这条水墨代码动画审片")["matched_skill"]=="video-case-auditor"
    assert route_intent("水墨代码动画的操作录屏")["status"]=="unmatched"
    assert route_intent("用《春水》模板：晚风")["style_code"]=="D"
    assert route_intent("用《一个句号》模板：晚风")["style_code"]=="E"
    assert route_intent("用 story-book-motion 的【未知心理漫画】：故事")["status"]=="needs_input"
    assert route_intent("请帮忙：推布丁")["status"]=="out_of_scope"
    assert route_intent("用水墨代码动画，推布丁：故事")["status"]=="out_of_scope"
    count+=9
    for head in ("第 03 关", "第三关","第3关"):
        r=route_intent(head+"：她拿着PPT去审片，又想推布丁")
        assert r["matched_skill"]=="story-book-motion" and r["manuscript"].startswith("她拿着")
        count+=1
    for head in ("【未知画风】","用【黑白极简心理漫画】或水墨代码动画",
                 "用 story-book-motion 的【水墨代码动画】和【晚风】二选一",
                 "用【治愈水彩绘本】和黑白极简心理漫画二选一"):
        r=route_intent(head+"：她在审片")
        assert r["status"]=="needs_input" and r["manuscript"]=="她在审片" and "style_code" not in r
        count+=1
    for head,code in [('水墨','B'),('黑白心理漫画','C'),('水墨，让船动','D'),('水墨，人物不眨眼','B'),('水墨，不让道具动','B'),
                      ('水墨，不要让人物动','B'),('心理漫画，别让人物动','C'),('水墨，让画中人走起来','D'),
                      ('国风新中式水墨，让画面里的帆船在水面航行','D'),
                      ('黑白极简心理漫画，让女孩抬手','E'),
                      ('水墨，不要代码动画，镜头推近','B'),
                      ('黑白极简心理漫画，人物不动，只让镜头动起来','C')]:
        r=route_intent(head+'：女孩眨眼，纸船离岸。')
        assert r['style_code']==code and r['engine']==('hyperframes' if code in 'ABC' else 'canvas')
        count+=1
    for head,engine in [('静态插画运镜','hyperframes'),('静态图片运镜','hyperframes'),('代码动画','canvas'),('让画面里的道具动起来','canvas'),('镜头动','hyperframes'),('画里的人或物自己动','canvas')]:
        r=route_intent(head)
        assert r['status']=='matched' and r['engine']==engine and 'styles' not in r
        count+=1
    for head in ('story-book-motion', '第 03 关', '静态插画运镜还是代码动画'):
        r=route_intent(head)
        assert r['status']=='needs_input' and 'styles' not in r
        assert [s['scene_name'] for s in r['scene_types']]==['静态插画运镜','代码动画']
        count+=1
    raw=route_intent('国风新中式水墨+女孩眨眼，纸船离岸。')
    assert raw['style_code']=='B' and raw['manuscript']=='女孩眨眼，纸船离岸。'
    count+=1
    print(
        json.dumps(
            {
                "passed": True,
                "cases_checked": count,
                "routed_skills": [r1["matched_skill"], r2["matched_skill"], new["matched_skill"]],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
