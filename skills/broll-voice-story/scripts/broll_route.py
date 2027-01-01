"""Small standard-library router also used by the workbench. Never scan a manuscript as an instruction."""
from __future__ import annotations
import json
import re
from pathlib import Path

SKILL = "broll-voice-story"
TYPE = "空镜混剪解说"
ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT.parents[1] if ROOT.parent.name=='skills' and (ROOT.parents[1]/'engine/registry.py').exists() else ROOT
TEMPLATES = {s['style_code']:s for s in
             (json.loads(f.read_text('utf-8')) for f in sorted((ROOT/'templates').glob('*.yaml')))}
EDITS = r'改|换|保存|另存|存成|做成我的|恢复|只把|重新|调|快些|慢些|配乐|音乐|伴奏|BGM|音量|原声|去掉|保留|风格|版本|重剪|再出|再来|换稿'
OTHER = r'auto-screen-demo|screen-demo-edit|text-motion-card|story-book-motion|mg-data-explainer|ppt-motion-course|image-flip-course|whiteboard-explainer|video-case-auditor|vlog-beat-cut'
REAL = r'(?:vlog|开箱|拆箱|探店|实拍).{0,24}(?:卡点|动作剪|按动作|节奏|鼓点|快剪|剪辑|展示|同期声)|(?:卡点|剪成|按动作|节奏|鼓点|快剪|混剪成|改[为成]).{0,24}(?:vlog|开箱|拆箱|探店|实拍卡点)|实拍(?:视频|素材)?卡点|开箱过程|拆箱过程'
OTHER_TASK = r'录制实操|操作录屏|实操录屏|(?:已有|自动|重做|重录|剪辑|制作|改为|切[到换]|改成|帮我).{0,5}录屏|录屏.{0,6}(?:精剪|剪辑|演示)|录制.{0,6}(?:教程|操作)|绘本动效|代码动画|动态图表|原理解说科普|微课|PPT\s*(?:代码|课件)|白板手绘|图片翻页课件'
OUTSIDE = r'推送|发布|外发|搜公域|抓抖音|付费|改大纲|审片|审核(?:视频|素材)|蒸馏|上传|推布丁|同步布丁|修改video-factory|视觉硬门槛|爆款风格|视觉dna|风格库|auditor|微升级'
MARK = r'空镜(?:实景)?(?:混剪|解说|视频|实拍)|(?:不露脸|实景)(?:空镜)?混剪|不露脸.{0,5}解说|按.{0,5}(?:文案|句意|解说).{0,6}空镜|(?:做|配|用|找|补).{0,7}空镜|第\s*(?:0?6|六)\s*关|b[- ]?roll.{0,4}(?:voice|解说|混剪)'
def split_request(text):
    # A trailing 【manuscript】 may itself contain line breaks, labels or quoted speech.
    bracket=re.search(r'【([^【】]+)】\s*$',text)
    if bracket:
        prefix=text[:bracket.start()].strip()
        known=any(bracket[1] in [v['display_name'],*v['aliases']] for v in TEMPLATES.values())
        if not known and not re.search(r'\n|(?<!\d)[:：]',prefix) and prefix:
            return prefix,bracket[1].strip()
    parts=re.split(r'\n|(?<!https)(?<!http)(?<!\d)[:：]|(?<=\d)[:：](?!\d)',text.strip(),maxsplit=1)
    head,body=parts[0],parts[1].strip() if len(parts)>1 else ''
    if len(parts)==1:
        m=re.search(r'【([^】]+)】\s*$',head)
        if m and not any(m[1] in [v['display_name'],*v['aliases']] for v in TEMPLATES.values()):
            body=m[1];head=head[:m.start()]
    if body.startswith('【') and body.endswith('】'):body=body[1:-1]
    return head.strip(),body.strip()

def owner(project):
    if not project:return {}
    p=Path(project)
    if p.is_dir():p=p/'project.json'
    try:
        if p.is_symlink() or p.stat().st_size>4000000:return {}
        obj=json.loads(p.read_text('utf-8'))
        return obj if obj.get('skill')==SKILL else {}
    except (ValueError,OSError,AttributeError):return {}

def only_local_footage(head):
    return bool(re.search(r'只用[^，。；,;]{0,12}(?:实拍|画面|空镜素材|素材|视频片段|本地视频|自带视频|拍的视频)|不要补素材',head))

def replace_recording(head):
    for clause in re.split(r'[，。！？；,;]',head):
        if re.search('不换|保留|不动|不改|沿用',clause):continue
        if re.search(r'(?:换|改用|改成|替换|重新用).{0,8}(?:录音|解说音频|配音文件|配音音频|原声|人声文件|配音\s*(?:mp3|wav|m4a))',clause,re.I):
            return True
        if not re.search(r'配乐|背景音乐|bgm|伴奏',clause,re.I) and re.search(r'(?:换|改用|改成|替换).{0,5}(?:mp3|wav|m4a)',clause,re.I):
            return True
    return False

def needs_new_voice(head):
    for clause in re.split(r'[，。！？；,;]',head):
        if re.search('不换|保留|不动|不改|沿用',clause):continue
        if re.search('换配音|换.{0,6}(?:旁白|录音)',clause):return True
    return False

def route(text,project=None,force=False,has_attachment=False):
    head,body=split_request(text)
    old=owner(project)
    head=re.sub(r'(?:别|不用|不需要|不要|无需|不做)(?:再|做|自动|重新|自己|剪辑){0,3}(?:录屏|开箱|vlog|实拍卡点)', '',head,flags=re.I)
    if re.search(r'(?:别|不用|不要|无需|不做|不想做)(?:做|用|走|再做)?(?:空镜|broll-voice-story)',head,re.I):
        return dict(status='needs_input',matched_skill=None,reason='请确认新的制作类型。') if force else None
    selected=[k for k,v in TEMPLATES.items()
              if any(x in head for x in [v['display_name'],*v['aliases']])]
    named=SKILL in head.lower()
    positive=named or re.search(MARK,head,re.I) or selected
    def ask(msg):
        return dict(status='needs_input',matched_skill=SKILL if named or force else None,
                    reason=msg,manuscript=body,scene_name=TYPE)
    capture=r'(?:录(?:制)?|演示).{0,32}(?:操作教程|操作过程|操作步骤)|(?:精剪|剪辑|剪好|优化|处理).{0,26}录屏|录屏.{0,20}(?:剪好|去停顿|去静音|放大)'
    if any(re.search(pattern,head,re.I) for pattern in (OTHER,REAL,OTHER_TASK,capture)):
        if force or named:return ask('请确认要做解说配空镜，还是按现场实拍剪辑。')
        return None
    if re.search(OUTSIDE,head,re.I):
        return ask('请单独核对授权或制作范围。') if named or force else None
    if not (positive or force or (old and re.search(EDITS,head,re.I) and (not body or re.search('换稿|换文案|换成这段|改稿|新稿',head)))):return None
    if len(selected)>1:return ask('一次选一种风格。需要对比时用同一份文案分别出片。')
    recording=bool(re.search(r'配音\s*(?:mp3|wav|m4a)|解说\.(?:mp3|wav|m4a)|(?:我|原|已有|这段|外部|文件夹|手机|用|附).{0,9}(?:录音|解说音频|配音文件|配音音频|原声)|(?:按|用).{0,8}mp3.{0,8}(?:解说|录音|做成)',head,re.I))
    if re.search('没有录音|没录音|不用录音|不使用录音|无录音',head):recording=False
    if not (old or body or recording or has_attachment):
        return ask('请发解说稿或一份已有的解说录音。')
    prior=old.get('style',{})
    if not isinstance(prior,dict):return ask('请核对上一版的空镜工程。')
    code=selected[0] if selected else prior.get('style_code','A')
    if not isinstance(code,str) or code not in TEMPLATES:return ask('请核对上一版的空镜工程。')
    source='generated' if re.search(r'(?:生成|创作|原创|合成|文生视频).{0,6}空镜|空镜.{0,4}(?:全部生成|直接生成)',head) and not re.search('不要生成|不生成',head) else 'auto'
    return dict(status='matched',matched_skill=SKILL,stage='第 06 关',scene_type='broll',scene_name=TYPE,
                style_code=code,style_name=TEMPLATES[code]['display_name'],explicit_style=bool(selected),
                head=head,manuscript=body,source=source,edit=bool(old and not body),recording=recording,
                next_step=('关联本次配音文件，在本机转写并核对字幕。' if not (old or body) else
                           '沿用授权实拍和录音，按句意补空镜并选配乐，换稿时重排。'))

if __name__=="__main__":
    assert route('用空镜解说，选黑金认知观点风：先录屏。')['style_code']=='B'
    assert route('把开箱素材剪成卡点 Vlog') is None
    print('{"ok":true}')
