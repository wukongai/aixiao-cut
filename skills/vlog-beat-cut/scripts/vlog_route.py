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
OTHER=r'(?:ppt-motion-course|auto-screen-demo|screen-demo-edit|mg-data-explainer|story-book-motion|broll-voice-story|text-motion-card|image-flip-course|whiteboard-explainer|video-case-auditor|空镜(?:混剪)?解说|(?:按|用|跟着|根据)?(?:文稿|旁白|文案|稿件|录音|语音|口播).{0,24}(?:配画面|解说|配空镜)|配音解说|[图绘]文课件|录屏|录制实操|代码动画|纯文字动效|数据可视化图|图文快讯|代码微课|图片翻页|课件|白板手绘|原理解说|科普动画|水墨|绘本|口播精剪|第\s*(?:0?[1-6]|[一二三四五六])\s*关)'
TRIGGER=r'开箱.{0,9}(?:裸视频|原片|随手拍).{0,20}(?:做|剪)|(?:拍|剪|找|搜).{0,10}开箱(?:裸视频|原片)|vlog-beat-cut|第\s*(?:0?7|七)\s*关|多段实拍|实拍卡点|卡点(?:快剪|短视|混剪)|(?:实拍|手机|探店|开箱|旅行|vlog|素材|随手拍|视频|片段|原片|我拍的|我拍了).{0,16}(?:鼓点|卡点|按动作|快剪)|(?:卡点|鼓点|快剪).{0,12}(?:旅行|vlog|手机|探店|开箱|实拍|视频|片段|原片|素材)|剪.{0,8}(?:vlog|随手拍)|(?:没有?素材|找|搜|补).{0,22}(?:开箱|实拍|夜景|旅行|探店).{0,16}(?:剪|做|短片|出片)|(?:没有?素材|搜(?:索)?(?:实拍|素材)?|找素材).{0,20}(?:卡点|鼓点|快剪|vlog|开箱短片)'
ROUGH=r'高级(?:感|包装|质感)|精包装|质感大片|质感开箱|产品大片|剪精致|剪得精致|随手拍|拍得?[很太有点]*[乱碎]|粗糙|零碎|[很太又好]乱|[很太又好]碎|碎片|乱序|散乱'
def finish_mode(head):
    if re.search(r'普通版|原版弹窗|基础版|普通弹窗|(?:别|不要|不用|去掉)(?:做|加|用)?高级(?:感|包装)',head):return False
    if re.search(ROUGH,head):return True
    return None

BLOCK=r'抓抖音|改大纲|搜公域案例|推布丁|修改video-factory|发布到|发到抖音|付费api|覆盖原件|删除原片'
TITLE=r'(?:片头(?:主)?标题|标题|片名)(?:请)?(?:改成|改为|换成|换为|写成|用|叫|为|写|是)?\s*[：:]?\s*'


def split(text):
    # A bracketed title may include punctuation, style names, or another Skill.
    s=re.sub(r'(?<=\d):(?=\d)','∶',text.replace('︎','')).strip()
    # Listing the title among things to preserve does not assign a new title.
    def assignment(hit):
        left,right=s[:hit.start()],s[hit.end():]
        if re.search(r'(?:用|为|成|写|叫|是|[：:])\s*$',hit[0]) or re.match(r'[【「《“"『]',right):return True
        if re.search(r'(?:沿用|保持|保留|维持|别改|不改|不要改|不用改)[^，。；,\n]{0,24}$',left):return False
        if re.match(r'(?:和|与|跟|、|也|都|先|请|保持|不|别|照旧|沿用|原样|维持|[，,。；;]|$)',right):return False
        return True
    m=next((h for h in re.finditer(TITLE,s) if assignment(h)),None)
    if m and not re.search(r'[：:\n]',s[:m.start()]):
        item=s[m.end():].strip()
        end={'【':'】','「':'」','《':'》','“':'”','"':'"','『':'』'}.get(item[:1])
        if end and end in item[1:]:
            title,tail=item[1:].split(end,1)
            return (s[:m.start()]+tail).strip(),title.replace('∶',':').strip()
        # Trailing instructions after unquoted titles still govern network use.
        # Bracketed titles above are always literal.
        from intake import restrictions
        for sep in re.finditer(r'[，,。；;！!\n]',item):
            if restrictions(item[sep.end():])=='local_only':
                return (s[:m.start()]+item[sep.start():]).strip(),item[:sep.start()].strip().replace('∶',':')
        return s[:m.start()].strip(),item.strip('。 \n').replace('∶',':')
    parts=re.split(r'[：:\n]',s,maxsplit=1)
    if len(parts)>1 and parts[1].strip()[:1] not in ('【','「','《','“','"','『'):
        from intake import restrictions
        for sep in re.finditer(r'[，,。；;！!\n]',parts[1]):
            if restrictions(parts[1][sep.end():])=='local_only':
                return (parts[0]+parts[1][sep.start():]).strip(),parts[1][:sep.start()].strip().replace('∶',':')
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
    fired=bool(re.search(TRIGGER,lower) or ('开箱' in head and re.search(ROUGH,head) and re.search('剪|处理|快切|出片|做成|包装',head)))
    if not (owner or fired or strong):return None
    if not explicit and not owner and re.search(r'^(?:做|用|选)?(?:水墨|绘本|MG|白板|纯文字)[+＋]',head,re.I):return None
    if re.search(BLOCK,lower):return dict(status='out_of_scope',matched_skill=None,reason='只做本地快剪，不覆盖或外发。')
    if other or len(pick)>1 or re.search('空镜旁白|口播精剪|横屏|16∶9|一镜到底|自动拍摄',head):
        return dict(status=STATUS,matched_skill=None,reason='请只选一种制作方式和一种风格，本关输出竖屏实拍快剪。')
    if re.search(r'粘贴自己的标题|你的标题|请填入',title):title=''
    code=pick[0] if pick else ('C' if not owner and '开箱' in head else 'A')
    if owner and not pick and not personal:
        f=Path(project)
        try:
            code=json.loads((f/'project.json' if f.is_dir() else f).read_text('utf-8'))['style']['base']
            if code not in TYPES:raise ValueError
        except (KeyError,TypeError,OSError,ValueError):
            return dict(status=STATUS,matched_skill=None,reason='当前工程缺少有效样式。')
    from intake import topic_info,restrictions
    if not title and not owner:
        title=topic_info(head,'')[0]
    advanced='开箱' in head and bool(re.search(r'高级(?:感|包装|质感)|产品大片|质感开箱|乱序|很碎|很乱',head))
    finish=finish_mode(head) if (code=='C' or advanced) and not personal else None
    classic=bool(re.search(r'沿用内置动效|使用内置动效|照原版动效|只用预设动效',head))
    clauses=re.split(r'[，。；,;!\n]',head)
    change=any(re.search(r'(?:重做|换|改|重想|创作|重新设计|不同|新的|另做|设计|另想|取消|去掉).{0,10}(?:动效|转场|动画)|(?:动效|转场|动画).{0,12}(?:重做|换|改|新|不同|创作|设计|丰富|减弱|取消|去掉)',clause)
               and not re.search(r'(?:动效|转场|动画)(?:都|也|先)?(?:保持不变|不要改|不用改|不改|不动|别改|照旧|沿用|不变)|(?:别改|不改|不要改)(?:动效|转场|动画)',clause)
               for clause in clauses)
    if change and classic:return dict(status=STATUS,matched_skill=None,reason='请明确本次要重新设计还是沿用内置动效。')
    mode='classic' if classic else 'author' if not owner or change else 'inherit'
    return dict(status='matched',motion_mode=mode,motion_change=change,packaging='studio' if finish else 'standard' if finish is False else None,matched_skill=NAME,source_policy=restrictions(head),stage='第 07 关',scene_type='footage',
                scene_name='实拍卡点快剪',style_code=code if not personal else 'personal',
                style_name=personal[1] if personal else TYPES[code]['display_name'],explicit_style=bool(pick),
                manuscript=title,command=head,edit=owner,
                next_step='先备料看样。按本次实拍和选定画风逐镜创作，核对后导出。' if mode=='author' else '按原工程或指定内置动效处理，保留原片。')


if __name__=='__main__':
    for k,v in TYPES.items():
        r=route('用 vlog-beat-cut 的'+v['display_name']+'，片头标题用【开箱与录屏】。')
        assert r['style_code']==k and r['manuscript']=='开箱与录屏'
    assert route('用 broll-voice-story 做空镜混剪解说：实拍卡点快剪') is None
    print(json.dumps({'ok':True}))
