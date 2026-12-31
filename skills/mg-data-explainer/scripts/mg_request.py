"""Type first, then its visual styling. Standalone copies are byte-checked in CI."""
import re

SKILL='mg-data-explainer'
MODES={
    'chart':('数据可视化动态图表','A',('数据可视化图表','数据可视化','动态图表','数据图表','排名竞速','柱状图动画','数据动画','数据对比')),
    'explain':('原理解说科普动画','C',('原理解说科普图','原理解科普图','原理解说','原理讲解','原理科普','科普动画','讲解机制','原理动画')),
}
OTHER=r'ppt-motion-course|story-book-motion|image-flip-course|whiteboard-explainer|text-motion-card|video-case-auditor|白板手绘|图片翻页|静态插画|心理漫画|代码动画|静态图片运镜|治愈水彩绘本|纯文字动效|实操录屏|操作录屏|审片|蒸馏|审核视频|视觉硬门槛|故事绘本|PPT\s*动效'
PERSON=r'(?:个人|专属)(?:风格|模板)\s*[「“『【]?([\w-]{1,32}?)(?:[」”』】，, ]|做成|把|制作|$)'

def mg_alias(head):
    return bool(re.search(r'(?:(?:用|调用|制作|生成|做|切到|换成|第\s*0?4\s*关)\s*|^\s*)mg(?![a-z0-9_-])',head,re.I))

def options(styles):
    """Only names and defaults go to the UI. No subject or motion preset lives here."""
    return {mode:dict(name=title,default=default,styles={
        k:v['display_name'] for k,v in sorted(styles.items()) if v['scene_type']==mode
    }) for mode,(title,default,_) in MODES.items()}

def split(text,styles):
    text=text.strip()
    # Only expand exact, delimited controls before the manuscript starts.
    fields={x for v in styles.values() for x in [v['display_name'],*v['aliases']]}
    fields.update(x for title,_,aliases in MODES.values() for x in [title,*aliases])
    for m in re.finditer(r'(?<!\d)(?:16[:：]9|9[:：]16)(?!\d)|[:：\n+＋【]',text):
        ch=m.group()
        if len(ch)>1:continue
        head=text[:m.start()].strip()
        tail=text[m.end():].strip()
        if ch in ('+','＋'):
            value=re.split(r'[+＋:：\n，,]',tail,1)[0].strip().strip('【】')
            if value in fields and (re.search(r'[:：\n+＋]',tail) or tail.strip('【】')==value):continue
            control=re.split(r'[+＋:：\n]',tail,1)
            if len(control)==2 and re.fullmatch(r'(?:套用|选用|选)?(?:个人|专属)(?:风格|模板)\s*(?:[\w-]{1,32}|[「“『【][\w-]{1,32}[」”』】])',control[0].strip()):continue
        if ch=='【':
            if not head or head.endswith(('的','用','选','选择','使用','套用','模板','风格','专属','个人','另存为','存成','保存为','保存成')):continue
            if re.search(r'(另存|保存|存成|恢复)',head):continue
            part,sep,rest=tail.partition('】')
            if sep and part in fields and (rest.strip() or mg_alias(head) or head.lower()==SKILL):continue
        body=tail
        if body.startswith('【') and body.endswith('】'):body=body[1:-1]
        elif ch=='【' and body.endswith('】'):body=body[:-1]
        return head,body
    return text,''

def select(text,styles,previous=None,blocked=(),resolve=None,find_personal=None,old_type=None):
    head,body=split(text,styles)
    explicit=SKILL in head.lower() or mg_alias(head)
    # A new manuscript starts a new work. Edits without a manuscript inherit its type.
    old=previous if not body else None
    active=(old_type or styles[old]['scene_type']) if old else None
    saving=bool(re.search(r'另存|保存|存成',head))
    personal=None
    if not saving:
        match=re.search(PERSON,head)
        if match:personal=match[1]
    query=head[:match.start()]+head[match.end():] if personal else head
    if not personal and not saving and body and find_personal:
        prior=find_personal(head)
        if prior and not any(prior in (title,*aliases) for title,_,aliases in MODES.values()):
            personal=prior
            query=head.replace(prior,' ',1)
    if saving:query=re.split('另存|保存|存成',query,1)[0]
    # First resolve an explicit type. A color name cannot change an active type.
    other=re.search(OTHER,query,re.I)
    if other and not explicit:return None
    # Remove style tokens before reading short type names, e.g. the 数据 in 科技深黑数据风.
    clean=query
    hits=[]
    for code,s in styles.items():
        for label in sorted([s['display_name'],*s['aliases']],key=len,reverse=True):
            if label in clean:
                if code not in hits:hits.append(code)
                clean=clean.replace(label,' ')
    modes=[k for k,(title,_,aliases) in MODES.items() if any(x in clean for x in [title,*aliases])]
    if explicit or modes or hits or old:
        for k,short in [('chart','图表|数据|柱状图|排名'),('explain','原理|科普')]:
            if k not in modes and re.search(r'(?:^|mg|explainer|做|讲|制作|生成|类型|切到|换成|还是|或|和|及|的|[，,、+＋])\s*【?(?:'+short+r')(?=】?[\s，,、。+＋]|】?$|还是|或|和|及|用|选|风格|动画|视频)',clean,re.I):
                modes.append(k)
    if not (explicit or modes or hits or old or re.search(r'第\s*(?:04|4|四)\s*关',query)):return None
    def ask(reason):
        return dict(status='needs_input',matched_skill=None,reason=reason)
    actions=re.sub(r'(?:不要|不使用|不|无需|禁止)付费(?:API|服务)?','',head,flags=re.I)
    if any(k in actions.lower() for k in blocked) or re.search('发布到|推布丁|付费|改大纲|搜公域|抓抖音|修改video-factory',actions,re.I):
        return dict(status='out_of_scope',matched_skill=None,reason='请独立确认发布或外部操作')
    if other:return ask('请确定本次只做哪一种效果')
    if len(modes)>1:return ask('请选择数据可视化动态图表或原理解说科普动画')
    if len(hits)>1 or (hits and personal):return ask('请选择一种风格')
    if re.search('横屏|横版|16[:：]9',head) and re.search('竖屏|竖版|9[:：]16',head):return ask('请确认本次的画幅')
    if re.search('女声|女老师',head) and re.search('男声|男老师',head):return ask('请确认本次的声音')
    mode=modes[0] if modes else active
    if mode and active and mode!=active:return ask('当前作品是'+MODES[active][0]+'。切换类型需要新稿或重新编排。')
    result=dict(status='matched',stage='第 04 关',matched_skill=SKILL,manuscript=body,command=head,personal=personal,
                next_step='先按类型编排内容和动作，再套用该类型的画风。')
    if not hits and not personal and not saving and body:
        # A named preference must never silently fall back to the type default.
        bare=re.search(r'(?:套用|选择|选)\s*[「“『【]?([\w-]{1,32})[」”』】]?(?=[，,。 ]|$)',head)
        if bare and not any(bare[1] in (title,*aliases) for title,_,aliases in MODES.values()):
            if re.search(r'未知|不存在|风格|风$|模板',bare[1]):return ask('请核对风格名或指定个人模板')
            result['personal']=personal=bare[1]
    if not hits and not personal and not mode and body and resolve is None:
        bare=re.fullmatch(r'(?:用|调用)?\s*(?:mg-data-explainer|mg)\s*的\s*[「“『【]?([\w-]{1,32})[」”』】]?',head,re.I)
        if bare and not re.search('视频|未知|风格|模板|动画|数据|科普|图表|原理',bare[1]):
            result['personal']=personal=bare[1]
    if personal:
        if mode:result.update(scene_type=mode,type_name=MODES[mode][0])
        if resolve is None:
            return dict(result,next_step='在子 Skill 核对个人模板及所属类型。')
        try:code=resolve(personal)
        except (KeyError,ValueError,TypeError,OSError):return ask('没有可用的个人风格，请核对名字和类型')
    elif hits:code=hits[0]
    else:
        if not saving:
            residual=query
            for title,_,aliases in MODES.values():
                for name in (title,*aliases):residual=residual.replace(name,'')
            if re.search(r'【[^】]+】|(?:选择|选|的|用|换成|换为|改成|风格为)[^，,。！ ]{1,30}(?:风格|风|模板)|未知风格',residual):
                return ask('请核对风格名或指定个人模板')
        code=None
    # Compatibility with v1.0 style-only calls, after type and project checks.
    if not mode and code:mode=styles[code]['scene_type']
    if not mode and re.search('数据|图表|排名|柱状图|对比|数值',query):mode='chart'
    if not mode and re.search('原理|科普',query):mode='explain'
    if not mode:return ask('要做数据可视化动态图表，还是原理解说科普动画？')
    choices=options(styles)[mode]
    if code and code not in choices['styles']:
        return ask(choices['name']+'可选'+ '、'.join(choices['styles'].values())+'，或指定同类型的个人模板。')
    if not body and not old:return ask('请提供文案或已有工程')
    source='personal' if personal else 'named' if code else 'project' if old else 'default'
    use=code or old or choices['default']
    return dict(result,scene_type=mode,type_name=choices['name'],style_code=use,
                style_name=personal or styles[use]['display_name'],style_source=source)
