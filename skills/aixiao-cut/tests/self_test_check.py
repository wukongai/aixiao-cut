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
    assert route_intent("心理漫画制作的操作录屏")["matched_skill"] == "auto-screen-demo"
    assert route_intent("已有录屏，帮我剪好")["matched_skill"] == "screen-demo-edit"
    assert route_intent("我要录屏")["status"] == "needs_input"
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
    assert route_intent("水墨代码动画的操作录屏")["matched_skill"]=="auto-screen-demo"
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
    for s in ['我已经有录屏了，帮我剪好','我录好了，帮我剪掉停顿','帮我把这段录屏剪好','用 screen-demo-edit 的极简浅白风，把我文件夹里的录屏精剪并包装成教程视频。']:
        assert route_intent(s)['matched_skill']=='screen-demo-edit',s
        count+=1
    for s in ['我希望要做录屏，你需要准备什么？','我要做一段操作教程，能帮我录吗？','帮我录屏后剪好','已有录屏，重新录一遍','没有录屏，替我从头录','用 auto-screen-demo，打开网页自动操作录屏并配音成片。']:
        assert route_intent(s)['matched_skill']=='auto-screen-demo',s
        count+=1
    assert route_intent('录屏')['status']=='needs_input'
    assert route_intent('用图片翻页课件：已有录屏，帮我剪好')['matched_skill']=='image-flip-course'
    assert route_intent('不用再录屏，我已经录好了帮我剪')['matched_skill']=='screen-demo-edit'
    assert route_intent('我不需要录屏，只要做代码微课：这段课')['matched_skill']=='ppt-motion-course'
    assert route_intent('代码动画+她说帮我把这段录屏剪掉。')['manuscript']=='她说帮我把这段录屏剪掉。'
    assert route_intent('水墨，故事里她说帮我录屏。')['matched_skill']=='story-book-motion'
    assert route_intent('MG+数据可视化动态图表+科技深黑数据风+已有录屏帮我剪')['matched_skill']=='mg-data-explainer'
    for s in ['帮我剪录屏，修改video-factory','帮我剪掉录屏停顿，再抓抖音']:
        assert route_intent(s)['status']=='out_of_scope'
    for s in ['已有录屏，只审核素材','把这段录屏做风格蒸馏']:
        assert route_intent(s)['matched_skill']=='video-case-auditor'
    for s in ['我有录屏，帮我剪','我有一段录屏，帮我加字幕','手上有录屏，能不能精剪','录屏已经有了']:
        assert route_intent(s)['matched_skill']=='screen-demo-edit',s
    assert route_intent('用 auto-screen-demo 帮我录屏演示如何在PPT课件里导出视频')['matched_skill']=='auto-screen-demo'
    assert route_intent('用 screen-demo-edit 剪好我的白板录屏')['matched_skill']=='screen-demo-edit'
    assert route_intent('我自己录好了，帮我剪')['matched_skill']=='screen-demo-edit'
    for body in ['讲讲用 story-book-motion 做动画。','先审核视频，再给我看看。','推布丁']:
        result=route_intent('帮我录屏后剪好，科技深色风：'+body)
        assert result['matched_skill']=='auto-screen-demo' and result['manuscript']==body
    for sep in [' : ','\r\n',' ： ']:
        body='讲讲用 story-book-motion 做动画。'
        result=route_intent('帮我录屏后剪好，科技深色风'+sep+body)
        assert result['matched_skill']=='auto-screen-demo' and result['manuscript']==body
    count+=24
    item=route_intent('用 broll-voice-story 的黑金认知观点风做空镜混剪解说：如何做录屏操作。')
    if (SKILL_DIR.parent/'broll-voice-story/scripts/broll_route.py').exists():
        assert item['matched_skill']=='broll-voice-story' and item['manuscript']=='如何做录屏操作。'
    else:
        assert item['status']=='needs_input' and '未安装' in item['reason']
    assert route_intent('把开箱视频剪成卡点 Vlog').get('matched_skill')!='broll-voice-story'
    for cmd,owner in [('国风新中式水墨+她把实拍剪成卡点短视频。','story-book-motion'),
                      ('水墨，故事里她在剪卡点 Vlog。','story-book-motion'),
                      ('用 MG 做原理解说科普动画+什么是实拍卡点？','mg-data-explainer')]:
        assert route_intent(cmd).get('matched_skill')==owner
        count+=1
    assert route_intent('把手机实拍剪成卡点 Vlog，标题用【PPT课件】。').get('matched_skill') in (None,'vlog-beat-cut')
    count+=1
    sub=(SKILL_DIR.parent/'vlog-beat-cut/scripts/vlog_route.py').is_file()
    for style in ('高燃强鼓点卡点风','日系胶片治愈风','好物种草弹窗风'):
        r=route_intent('用 vlog-beat-cut 的'+style+'剪实拍，片头标题用【如何录屏】。')
        if sub:
            assert r['matched_skill']=='vlog-beat-cut' and r['style_name']==style and r['manuscript']=='如何录屏'
        else:
            assert r['status']=='needs_input' and '入口' in r['reason']
        count+=1
    for query in ('用 vlog-beat-cut 没有素材，找城市夜景剪卡点', '用 vlog-beat-cut 只用我的素材剪夜景'):
        r=route_intent(query)
        if sub:
            assert r['matched_skill']=='vlog-beat-cut'
            assert r['source_policy']==('local_only' if '只用' in query else 'local_first')
        else:
            assert r['status']=='needs_input'
        count+=1
    count+=2
    for choice in ('轻结构化信息卡','大博主多轨特效','文艺口播空镜'):
        req='用 talking-head-pro，制作类型选'+choice+'，把我文件夹里的口播原片做成视频。'
        r=route_intent(req+'：讲稿中提到白板和录屏')
        if (SKILL_DIR.parent/'talking-head-pro/scripts/desk.py').exists():
            assert r['matched_skill']=='talking-head-pro' and r['production_type']==choice and r['manuscript']=='讲稿中提到白板和录屏'
        else:assert r['status']=='needs_input'
        count+=1
    for kind in ('带货','故事金句'):
        live=route_intent('用 live-highlight-clipper 把文件夹里的直播视频切出 2 条'+kind+'切片')
        if (SKILL_DIR.parent/'live-highlight-clipper/scripts/run.py').is_file():
            assert live['matched_skill']=='live-highlight-clipper'
        else:
            assert live['status']=='needs_input'
        count+=1
    assert route_intent('用 PPT 动效课件：直播带货切片的操作方法')['matched_skill']!='live-highlight-clipper'
    assert route_intent('用 live-highlight-clipper 切片并自动发布')['status']=='out_of_scope'
    for verb in ['制作直播切片教程','直接挂车','讲解如何剪带货切片','写脚本','写一份带货切片脚本']:
        assert route_intent('用 live-highlight-clipper '+verb)['status']=='out_of_scope'
        count+=1
    assert route_intent('不用 live-highlight-clipper，给我剪气口')['matched_skill']!='live-highlight-clipper'
    assert route_intent('给直播切片审核视频')['matched_skill']=='video-case-auditor'
    count+=2
    if (SKILL_DIR.parent/'live-highlight-clipper/scripts/run.py').is_file():
        for verb in ['先看看直播候选切点','把访谈切成两段，只看候选']:
            assert route_intent(verb)['matched_skill']=='live-highlight-clipper'
            count+=1
    count+=2
    assert route_intent('用 talking-head-pro，轻结构化信息卡和大博主多轨特效')['status']=='needs_input'
    assert route_intent('用 PPT 动效课件：文艺口播空镜与大博主多轨特效')['matched_skill']!='talking-head-pro'
    count+=2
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
