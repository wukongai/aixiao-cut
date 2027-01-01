"""Classify the request before choosing a style. Do not parse the pasted lesson as instructions."""
import json
import re
from pathlib import Path

EDIT,AUTO='screen-demo-edit','auto-screen-demo'
KINDS={EDIT:'已有录屏精剪',AUTO:'AI 全自动录屏'}

FAMILIES={'极简浅白风':'paper','浅白风':'paper','科技深色风':'dark','科技深黑风':'dark','横版课程风':'course','横屏课程风':'course'}
def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))
def split_request(text):
    parts=re.split(r'[\n：]|(?<!https)(?<!http)(?<!\d):',text.strip(),maxsplit=1)
    return parts[0].strip().lower(),parts[1].strip() if len(parts)>1 else ''
def route(text,project=None,forced=None):
    head,content=split_request(text)
    head=re.sub(r'(?:不用|不要|不想|无需|不需要|别)(?:再|重新|自己|从头|帮我|自动){0,3}录屏','',head)
    if re.search('改大纲|搜公域案例|抓抖音|修改video-factory|推布丁|付费api',head) and (forced or project or '录屏' in head or any(n in head for n in KINDS)):
        return dict(status='out_of_scope',matched_skill=None,reason='外发和工作台以外的操作需另行处理')
    if not forced and re.search('story-book-motion|mg-data-explainer|ppt-motion-course|text-motion-card|video-case-auditor|image-flip-course|whiteboard-explainer|审片|蒸馏|审核素材|搜公域案例|审核视频',head):return None
    if project:
        try:
            manifest=Path(project)/'project.json'
            if manifest.is_symlink() or manifest.stat().st_size>4000000:raise ValueError('工程不可读取')
            n=read(manifest).get('skill')
        except (ValueError,OSError,AttributeError):n=None
        if isinstance(n,str) and n in KINDS:
            if forced and forced!=n:raise ValueError('请使用原工程所属入口')
            forced=n
        elif forced:raise ValueError('需要本入口的可编辑工程')
        else:return None
    head=re.sub(r'(?:不要|别|不需要|不用|无需)(?:再|重新|从头|重)录(?:一遍|一次|制|屏)?','',head)
    named=[n for n in KINDS if n in head]
    existing=bool(re.search(r'(?:文件夹|目录|附件|本地|上传|拖进来).{0,7}录屏|录屏.{0,3}剪成|精剪.{0,12}录屏|已有.{0,6}录[屏像]|(?:我有|手上有|这边有|已经有).{0,5}录屏|录屏已经有了|已经录.{0,6}屏|自己的录屏|手里有.{0,6}录屏|已经有.{0,8}录屏|剪.{0,5}这.{0,3}录屏|(?:已经|刚|自己|我|有|刚才|原来).{0,6}录(?:好|过|完|了|制了|屏了)|这[段条份个].{0,6}录屏|录屏.{0,12}(精剪|剪好|剪辑|去停顿|去气口|包装|剪一下|剪短|剪掉)|帮我剪.{0,8}录屏|录屏原片|\.mp4',head))
    fresh=bool(re.search(r'(没有|还没|没录|无需|不用|不想自己).{0,8}录屏|想做.{0,12}录屏|录屏.{0,10}演示|自动.{0,9}录屏|想.{0,15}录[个一屏]|需要.{0,6}录屏|录.{0,8}(教程|操作|演示)|操作.{0,8}录[屏制]|(帮我|替我|给我).{0,10}录|从零录屏|录屏.{0,12}(需要准备|怎么准备)',head))
    if re.search(r'(没有|还没|没|不想自己).{0,8}录屏',head):
        existing=False
        fresh=True
    if existing and not re.search(r'重录|从头录|重新录',head) and re.search(r'剪|包装|去掉停顿|加字幕',head):fresh=False
    if existing and re.search('录好|录完|录了|有录屏|录屏了|这段录屏',head) and not re.search('再录|重录|重新录|从头录',head):fresh=False
    asks_to_record=re.search(r'(?:操作教程.{0,14}(?:帮我|给我|替我)录|(?:重新|再|从零|从头|先|重)录(?:屏|一遍|一次|个|制)|(?:帮我|为我|替我|给我|从零|自动)(?:先)?录屏|录屏(?:之后|以后|后|完了?)(?:再)?剪|(?:没|还没|没有)录屏|录(?:个|一个).{0,22}操作(?:视频|教程)|录(?:制|一个|个).{0,24}的教程)',head)
    has_recording=re.search(r'录好(?:了)?(?:这段|一个|的)?(?:视频|素材|屏)|(?:刚|已经|我|自己)录好(?:了)?.{0,10}剪|(?:我|已经|刚)录了.{0,4}视频.{0,12}(?:停顿|字幕|精剪|放大)',head)
    explicit_capture=re.search(r'(?:帮我|给我|替我|从头|自动|先)?录(?:一个|个|一段|制(?:一段|一个)?).{0,20}?(?:操作|教程|演示)',head)
    if explicit_capture and not re.search('(?:已有|录好|录过|刚录|已经录|之前录|自己录|我录了|我有)',head):
        asks_to_record=explicit_capture
        existing,fresh=False,True
    if existing and re.search(r'精剪|剪成|剪好|剪辑|剪掉|去停顿|加字幕',head) and not re.search('再录|重录|重新录|从头录|从零录|先录|帮我录|自动录屏|没录屏|录屏后再剪',head):
        asks_to_record=None
        fresh=False
    if asks_to_record and not re.search('不需要重录|别重录|不要重录|不用重新录|别重新录',head):
        existing,fresh=False,True
    elif has_recording:
        existing,fresh=True,False
    if not forced and not named and not asks_to_record and not has_recording and not re.search(r'录屏|录制.{0,12}(教程|演示|操作)|录.{0,8}(教程|演示|操作)',head):return None
    if not (named or forced or existing or fresh or '录屏' in head):return None
    if re.search('发布到|发抖音|推布丁|同步布丁|付费api|改大纲|上传到|上传oss|推送到',head):
        return dict(status='out_of_scope',matched_skill=None,reason='先交付本地成片，外发另行处理')
    if forced and named and forced not in named:return dict(status='needs_input',matched_skill=None,reason='制作类型冲突，请确认使用哪个入口')
    n=forced or (named[0] if len(named)==1 else EDIT if existing and not fresh else AUTO if fresh and not existing else None)
    if not n or len(named)>1:return dict(status='needs_input',matched_skill=None,reason='你手里有录屏了，还是想让我从头操作并录下来？')
    if not project and ((n==EDIT and fresh and not existing) or (n==AUTO and existing and not fresh)):
        return dict(status='needs_input',matched_skill=None,reason='要剪已有录屏，还是重新演示操作？')
    matches={v for k,v in FAMILIES.items() if k in head}
    if len(matches)>1 or (re.search(r'9:16|竖[版屏]',head) and re.search(r'16:9|横[版屏]',head)):
        return dict(status='needs_input',matched_skill=None,reason='请确认希望使用的画幅或风格')
    goal='沿用上次工程，另存修改版' if project else '使用已有录屏，缺少时只问文件位置' if n==EDIT else '先确认演示的操作和结果，能从上下文识别入口就直接规划步骤'
    family=next(iter(matches),None if project else ('course' if n==EDIT else 'dark'))
    styles={'paper':('A','极简浅白风'),'dark':('B','科技深色风'),'course':('C','16:9 横版课程风')}
    code,style=styles.get(family,(None,None))
    return dict(status='matched',stage='第 05 关',matched_skill=n,scene_name=KINDS[n],
                scene_type='edit' if n==EDIT else 'capture',family=family,style_name=style,
                style_code=code,manuscript=content,next_step=goal)

if __name__=='__main__':
    import sys
    decision=route(sys.stdin.read())
    print(json.dumps(decision or dict(status='unmatched',matched_skill=None),ensure_ascii=False))
