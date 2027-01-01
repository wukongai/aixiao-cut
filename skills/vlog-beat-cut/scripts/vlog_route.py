"""Routing is intentionally dependency free; quoted content is never a selector."""
import json, re
from pathlib import Path

HOME=Path(__file__).resolve().parents[1]
NAME='vlog-beat-cut'
def templates():
    try:
        items=[json.loads(file.read_text('utf-8')) for file in sorted((HOME/'templates').glob('*.yaml'))]
        found={t['style_code']:t for t in items}
        if set(found)!=set('ABC') or len(items)!=3:return {}
        for t in items:
            if not isinstance(t['display_name'],str) or not isinstance(t['aliases'],list) or not all(isinstance(x,str) for x in t['aliases']):return {}
            track=t['audio']['music']
            if track not in ('pulse.m4a','film.m4a','pop.m4a') or not (HOME/'assets'/track).is_file():return {}
            if not all(k in t for k in ('rhythm','typography','palette','canvas','safe_area')):return {}
        return found
    except (TypeError,KeyError,ValueError,OSError,AttributeError):return {}


TYPES=templates()
STATUS='needs_input'
OTHER=r'(?:ppt-motion-course|auto-screen-demo|screen-demo-edit|mg-data-explainer|story-book-motion|broll-voice-story|text-motion-card|image-flip-course|whiteboard-explainer|video-case-auditor|空镜(?:混剪)?解说|[图绘]文课件|录屏|录制实操|代码动画|纯文字动效|数据可视化图|图文快讯|代码微课|图片翻页|课件|白板手绘|原理解说|科普动画|水墨|绘本|口播精剪|第\s*(?:0?[1-6]|[一二三四五六])\s*关)'
TRIGGER=r'vlog-beat-cut|第\s*(?:0?7|七)\s*关|多段实拍|实拍卡点|卡点(?:快剪|短视|混剪)|(?:实拍|手机|探店|开箱|旅行|vlog|素材|随手拍).{0,16}(?:鼓点|卡点|按动作|快剪)|(?:卡点|鼓点|快剪).{0,12}(?:旅行|vlog|手机|探店|开箱|实拍)|剪.{0,8}(?:vlog|随手拍)'
BLOCK=r'抓抖音|改大纲|搜公域案例|推布丁|修改video-factory|发布到|发到抖音|付费api|覆盖原件|删除原片'
TITLE=r'(?:片头(?:主)?标题|标题|片名)(?:请)?(?:改成|改为|换成|换为|写成|用|叫|为|写|是)?\s*[：:]?\s*'


def split(text):
    # A bracketed title may include punctuation, style names, or another Skill.
    s=re.sub(r'(?<=\d):(?=\d)','∶',text.replace('︎','')).strip()
    m=re.search(TITLE,s)
    if m and not re.search(r'[：:\n]',s[:m.start()]):
        item=s[m.end():].strip()
        end={'【':'】','「':'」','《':'》','“':'”','"':'"','『':'』'}.get(item[:1])
        if end and end in item[1:]:
            title,tail=item[1:].split(end,1)
            return (s[:m.start()]+tail).strip(),title.replace('∶',':').strip()
        return s[:m.start()].strip(),item.strip('。 \n').replace('∶',':')
    parts=re.split(r'[：:\n]',s,1)
    return parts[0].strip(),(parts[1].strip('【】 \n').replace('∶',':') if len(parts)>1 else '')


def belongs(project):
    if not project:return False
    f=Path(project)
    if f.is_dir():f=f/'project.json'
    try:
        return f.is_file() and not f.is_symlink() and f.stat().st_size<4000000 and json.loads(f.read_text('utf-8')).get('skill')==NAME
    except (OSError,ValueError,AttributeError):return False


def route(text,project=None):
    head,title=split(text)
    lower=head.lower()
    owner=belongs(project)
    personal=re.search(r'(?:我的|个人|专属)(?:专属)?(?:风格|模板)\s*[「“《【]([^】」》”]+)',head)
    explicit=NAME in lower
    if not personal and explicit:
        custom=re.search(r'的\s*[【「“《]([^】」”》]+)[】」”》]',head)
        if custom and custom[1] not in [t['display_name'] for t in TYPES.values()]:personal=custom
    if re.search(r'(?:用|选|按)我的专属(?:风格|模板)(?:[，。\s]|$)',head):
        personal=re.match('(.+)', '我的专属风格')
    other=re.search(OTHER,lower)
    if other and not explicit:return None
    if re.search('审片|蒸馏|审核视频|审核素材',lower):return None
    if not TYPES:
        if owner or re.search(TRIGGER,lower) or re.search('高燃强鼓点卡点风|日系胶片治愈风|好物种草弹窗风',head):
            return dict(status=STATUS,matched_skill=None,reason='实拍模板或配乐缺失，请检查本地套件。')
        return None
    pick=[k for k,t in TYPES.items() if t['display_name'] in head or any(w in head for w in t['aliases'])]
    strong=any(t['display_name'] in head for t in TYPES.values())
    fired=bool(re.search(TRIGGER,lower))
    if not (owner or fired or strong):return None
    if not explicit and not owner and re.search(r'^(?:做|用|选)?(?:水墨|绘本|MG|白板|纯文字)[+＋]',head,re.I):return None
    if re.search(BLOCK,lower):return dict(status='out_of_scope',matched_skill=None,reason='只做本地快剪，不覆盖或外发。')
    if other or len(pick)>1 or re.search('空镜旁白|口播精剪|横屏|16∶9|一镜到底|自动拍摄',head):
        return dict(status=STATUS,matched_skill=None,reason='请只选一种制作方式和一种风格，本关输出竖屏实拍快剪。')
    if re.search(r'粘贴自己的标题|你的标题|请填入',title):title=''
    code=pick[0] if pick else 'A'
    if owner and not pick and not personal:
        f=Path(project)
        try:
            code=json.loads((f/'project.json' if f.is_dir() else f).read_text('utf-8'))['style']['base']
            if code not in TYPES:raise ValueError
        except (KeyError,TypeError,OSError,ValueError):
            return dict(status=STATUS,matched_skill=None,reason='当前工程缺少有效样式。')
    return dict(status='matched',matched_skill=NAME,stage='第 07 关',scene_type='footage',
                scene_name='实拍卡点快剪',style_code=code if not personal else 'personal',
                style_name=personal[1] if personal else TYPES[code]['display_name'],explicit_style=bool(pick),
                manuscript=title,command=head,edit=owner,
                next_step='关联选中的实拍目录，保留原件。缺少标题才追问标题。')


if __name__=='__main__':
    for k,v in TYPES.items():
        r=route('用 vlog-beat-cut 的'+v['display_name']+'，片头标题用【开箱与录屏】。')
        assert r['style_code']==k and r['manuscript']=='开箱与录屏'
    assert route('用 broll-voice-story 做空镜混剪解说：实拍卡点快剪') is None
    print(json.dumps({'ok':True}))
