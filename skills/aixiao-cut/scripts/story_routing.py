"""Source in story-book-motion. A tested copy ships with the standalone workbench.
Only a request header goes through the matcher. Never infer motion from narration.
"""
from __future__ import annotations
import re

STILL='static_camera'
ANIMATED='code_animation'
SCENES = {
    STILL: ('静态插画运镜', 'hyperframes'),
    ANIMATED: ('代码动画', 'canvas'),
}
CLEAN = re.compile(r'[\s`《》「」“”]')
NEGATE = r'(?:不需要|不希望|不想|不要|不能|不用|不让|无需|别|禁止|取消|不做|不加|不使用|不必)'
CODE = r'(?:代码动画|代码动效|canvas动画)'
CAMERA = r'(?:(?:静态)?(?:插画|图片|图像|图)(?:[+＋]|加)?(?:镜头)?运镜|四图(?:静态)?运镜|静态运镜|静态插画模式|只(?:做|要|用)?(?:镜头|运镜|推拉)|只(?:让|动)镜头)'
MOVE = r'(?:动起来|动一动|动一下|独立运动|自己运动|单独运动|自己动|独立动|单独动|眨眼|挥手|转身|点头|走动|跑起来|飘起来|飞起来|游起来|摇摆|抬头|摆动|划动|起飞|摇曳|航行|驶离|离岸|漂移|漂走|飞过|飘落|跑动|跳起来|起身|抬手|睁眼|闭眼|开口|转头|走路|走出|走向|站起来|走起来|挥动|运动起来|动$)'
OBJECT = r'(?:人物|人和物|人或物|主体|角色|主角|人像|道具|物件|物体|动物|小船|小猫|女孩|男孩|小人|画中人|画里的人|画面里的人|人偶)'
ACTION = re.compile(r'(?:'+OBJECT+r'.{0,10}?|(?:让|使|叫|希望|需要|要求|把|要|画[面里中上]*的).{1,16}?)'+MOVE)
DIVIDER = re.compile(r'[：:\n]')


def separate(text, catalog=None):
    """Accept the lesson sentence, a bare style, or a label followed by the story."""
    parts = DIVIDER.split(text.strip(), maxsplit=1)
    head = parts[0].strip()
    narrative=re.search(r'[，,。；;](?:故事里|文案里|原稿中|故事是|故事写的是|文案是|故事内容是)',head)
    if narrative:
        return head[:narrative.start()].strip(), text.strip()[narrative.start()+1:].strip()
    # A plus can join a style to a mode or mark the beginning of a manuscript.
    for match in re.finditer(r'[+＋]',head):
        rest = head[match.end():].strip()
        mode=re.fullmatch(CODE+'|'+CAMERA+'|镜头运镜|运镜',rest,re.I)
        if catalog and re.search(CAMERA+'|'+CODE,head[:match.start()],re.I):
            # In “类型 + 画风：正文” the optional style still belongs to the header.
            part = CLEAN.sub('',re.split('[+＋]',rest,maxsplit=1)[0]).strip('【】')
            if any(part in [s['display_name'],*s['aliases']] for s in catalog.values()):
                continue
        request=re.match(r'(?:让|使|要求|希望|需要|请把|请让)',rest) and not re.search(r'[，。！？；,]',rest)
        if mode or (request and ACTION.search(rest)):
            continue
        return head[:match.start()].strip(),text.strip()[match.end():].strip()
    return head, parts[1].strip() if len(parts)>1 else ''


def describe(kind):
    label, engine = SCENES[kind]
    return dict(scene_type=kind,scene_name=label,engine=engine)


def scene_question(reason='想让镜头动，还是让画里的人或物自己动？'):
    """The learner sees two choices. Only the developer catalogue lists styles."""
    return dict(status='needs_input',reason=reason,scene_types=[describe(k) for k in SCENES])


def default_selection(kind, catalog):
    defaults=[k for k,t in catalog.items() if t['scene_type']==kind and t.get('scene_default')]
    if len(defaults)!=1:
        raise ValueError('每种类型都需要一个默认画风，请检查模板配置。')
    return selection(defaults[0],catalog)


def selection(code, catalog):
    style=catalog[code]
    return dict(style_code=code,style_name=style['display_name'],template_id=style['id'],
                **describe(style['scene_type']))


def style_menu(catalog):
    return [{**describe(kind),'styles':[selection(k,catalog) for k,t in catalog.items()
                                        if t['scene_type']==kind]} for kind in SCENES]


def ask(reason,catalog,kind=None,codes=None):
    if not kind and not codes:
        return scene_question(reason)
    return dict(status='needs_input',reason=reason,
                styles=[item['display_name'] for code,item in catalog.items()
                        if (not kind or item['scene_type']==kind) and (not codes or code in codes)],
                **(describe(kind) if kind else {}))


def names(header, catalog):
    """Keep the longest match at each position. A bracketed name must match in full."""
    labels=list(re.finditer(r'【([^】]+)】',header))
    matched=set()
    spans=[]
    for code,style in catalog.items():
        for title in [style['display_name'],*style.get('aliases',[])]:
            term=CLEAN.sub('',title)
            for m in re.finditer(re.escape(term),header):
                bracket=next((b for b in labels if b.start()<m.start()<b.end()),None)
                if bracket:
                    if m.span()!=bracket.span(1):continue
                    matched.add(bracket.start())
                elif term in ('春水','一个句号') and header!=term and not re.search(
                        r'(?:用|按|的)'+term+r'(?:模板|风格|$)',header):
                    continue
                spans.append((*m.span(),code))
    unknown=[b[1] for b in labels if b.start() not in matched
             and not re.fullmatch(CAMERA+'|'+CODE,b[1])]
    hits={k for a,b,k in spans if not any(x<=a and b<=y and y-x>b-a for x,y,_ in spans)}
    return hits,unknown


def signals(head):
    """Camera motion is independent of action in the illustrated world."""
    static=active=False
    for clause in re.split(r'[，,。；;！!？?、]|但是|而是|只需',head):
        if not clause:continue
        clean=re.sub(NEGATE+r'(?:用|做|加|使用)?'+CODE,'',clause)
        if clean!=clause:static=True
        if re.fullmatch(r'(?:让|想让|要让)?镜头动(?:起来)?',classroom_selector(clean)):
            static=True
        static |= bool(re.search(CAMERA,re.sub(NEGATE+r'(?:做)?'+CAMERA,'',clean)))
        # Retain the positive request in "不要只运镜，要让船动起来".
        if re.search(CODE,clean):active=True
        # Exclude camera-only movement and negated subject motion before matching.
        subject=re.sub(NEGATE+r'.{0,16}?'+MOVE,'',clean)
        subject=re.sub(r'(?:不|没|未)(?:再|会|能|用)?'+MOVE,'',subject)
        subject=re.sub(OBJECT+r'(?:保持静止|保持不动|不要动|不动)','',subject)
        subject=re.sub(r'(?:镜头|画面|相机|摄像机|机位|整张图|图片|整幅画)(?:自己|慢慢|缓慢|也|轻轻)?'+MOVE,'',subject)
        if ACTION.search(subject):
            active=True
    return static,active


def classroom_selector(head):
    """Keep the legacy exact-name, template-ID and short-code forms."""
    text=re.sub(r'^(?:请)?(?:帮我)?(?:用|使用|调用|按)?(?:story-book-motion的?)?', '', head)
    text=re.sub(r'[,，]?(?:把|将)?(?:下面|以下)?(?:这段|这篇|这个)?(?:内容|故事|文案|稿子|文字|原文)?(?:做成|制成|生成)(?:视频|短片|动画)$','',text)
    text=re.sub(r'[,，]?(?:做|做成|制作)(?:这个|这篇|这段)(?:故事|稿子|内容|文案)$','',text)
    return text.removesuffix('模板').strip('【】')


def choose(header, catalog, *, child=False):
    head=CLEAN.sub('',header).casefold()
    key=classroom_selector(head)
    for code,item in catalog.items():
        if key in ('春水','一个句号') and key in item['aliases']:
            return selection(code,catalog)
        if key==item['id'] or ((child or 'story-book-motion' in head) and key==code.lower()):
            return selection(code,catalog)
    hits,unknown=names(head,catalog)
    if unknown:
        return dict(ask('请先核对个人风格，再确认要用的画风。',catalog),requested_styles=unknown)
    if len(hits)>1:
        return ask('这句话里有多个风格，请选一个。',catalog,codes=hits)
    static,active=signals(head)
    if static and active:
        return ask('只移动镜头，还是让人物或道具也动起来？',catalog)
    if not hits:
        if active or static:
            return default_selection(ANIMATED if active else STILL,catalog)
        if child or 'story-book-motion' in head or re.fullmatch(r'第(?:0?3|三)关',head):
            return scene_question()
        return {}
    code=next(iter(hits))
    item=catalog[code]
    if active and item['scene_type']==STILL:
        available=[k for k,t in catalog.items()
                   if t['family']==item['family'] and t['scene_type']==ANIMATED]
        if len(available)!=1:
            return ask('当前画风没有独立动作模板。代码动画要选水墨还是黑白心理漫画？',catalog,ANIMATED)
        code=available[0]
    elif static and item['scene_type']==ANIMATED:
        return ask('已点名代码动画，又指定只运镜，请确认想让什么动。',catalog)
    return selection(code,catalog)
