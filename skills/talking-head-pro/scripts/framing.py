"""Frame the speaker with one primary visual task. Decisions use only already-performed speech and cleared material."""
import re,collections
def mass(r):
    f=r.get('figure') or {}
    return max([len(f[k]) if isinstance(f.get(k),(list,tuple)) else 0 for k in ('nodes','readings','items','times','previous','edges','markers','offsets')]+[len(r.get('words') or []),1])
def spoken_side(r):
    # Do not flip footage. When a single location is named, that side is reserved for its subject.
    t=r['text']
    a=bool(re.search('左边|左侧|左上|左下|左手边|往左|向左',t))
    b=bool(re.search('右边|右侧|右上|右下|右手边|往右|向右',t))
    if a!=b:return 'right' if a else 'left'
def choose_side(r,spans,field=None):
    side=spoken_side(r)
    if side:return side
    op=r['graphic'];ref=r.get('echo',{}).get('cue') or (r.get('figure') or {}).get('source')
    old=[s for s in spans if s['side'] in ('left','right')]
    if ref:
        found=next((s for s in reversed(old) if s['cue']==ref),None)
        if found:return found['side']
    t=r['text'];left=0.;right=0.
    if field and abs(field['x']-.5)>.035:
        left+=(field['x']-.5)*28
    if op in ('network','process','trend','clockline','schedule','bracket'):right+=1.8
    if r.get('ask') or r['feeling'] in ('悬念','共情'):left+=1.55
    if r['feeling'] in ('紧张','推演'):right+=.87
    if op in ('ledger','series','restore','share'):left+=1.2
    for j,s in enumerate(reversed(old[-4:])):
        weight=(.71**j)*min(1,(s['end']-s['first'])/95)
        if s['side']=='left':left-=weight
        else:right-=weight
    if old and spans and old[-1]==spans[-1] and not r['tab']:
        # A steady eye trace usually beats a gratuitous side change.
        if old[-1]['side']=='left':left+=1.48
        else:right+=1.48
    return 'left' if left>right else 'right'
def reserved(r,field,history,seconds):
    """No overlay across a crowded frame. A separate panel always beats covering the subject."""
    side=choose_side(r,history,field)
    z=(field or {}).get('zones',{});fixed=spoken_side(r)
    keys=[k for k in z if not fixed or k.startswith(fixed)]
    key=min(keys,key=lambda k:z[k]+.105*(not k.startswith(side))+.05*(k.endswith('mid')),default=None)
    if key:side,corner=key.split('-')
    else:corner='high';side=r.get('empty') or side
    activity=(field or {}).get('motion',0)
    mood=r['feeling'];still=r.get('asset_kind')=='still';aspect=(field or {}).get('aspect',1.777)
    if seconds<1.73 or r.get('tab') or mood in ('紧张','释放') or activity>=27 or (r.get('asset') or '').startswith('mesh-'):
        return 'insert','off','none','mid','动作、短暂细节或转章需要全幅，先看素材'
    if (mood in ('共情','收束','推演') or r.get('ask')) and activity<22:
        return 'split','wide',side,corner,'让表情和物件分别占一块画面，保持主体完整'
    recent=[h['layout'] for h in history[-6:] if h['room']=='footage']
    if key and z[key]<.86 and activity<23 and 1.32<aspect<2.5 and (not recent or recent[-1]!='floating'):
        return 'floating','small',side,corner,'检测到较空区域，窗口避开素材的主要动作和细节'
    if (still or activity<13) and (not recent or recent[-1]!='split'):
        return 'split','wide',side,corner,'没有把握安全叠放，人物和主体分区'
    return 'insert','off','none','mid','画面拥挤或刚用过分屏，避免遮挡和重复'
def graph(r,previous,history,rows):
    op=r['graphic'];info=r.get('figure') or {};count=mass(r);energy=r['performance']['drive']
    same=history and previous==op and not history[-1]['lead'] and not r['tab']
    if r.get('asset'):return 'diagram'
    if same and history[-1]['layout'] in ('round','inset','explainer','diagram'):
        old=rows[history[-1]['row']].get('figure') or {}
        if info.get('chain') or (op in ('schedule','ledger','slots','restore','matrix') and old.get('hypothesis')==info.get('hypothesis')):return history[-1]['layout']
    dense=(count>=5 or op in ('bracket','groups','matrix') or (op=='schedule' and len(info.get('markers',[]))>=2))
    if dense and op not in ('ledger','slots') and (not history or history[-1]['mode']!='off' or same):return 'diagram'
    if op in ('pitch','process','clockline','scale','allocation') and count<4 and (r['feeling'] in ('叙述','推演','共情','悬念') or energy<.57):return 'explainer'
    if op in ('ledger','slots','schedule','trend','matrix','restore','series') or info.get('chain') or count>=4:return 'inset'
    return 'round'
def seat(r,s,history,rows):
    prev=history[-1] if history else None
    if prev and prev.get('anchor') and prev['mode']==s['mode'] and prev.get('side')==s['side'] and rows[prev['row']]['graphic']==r['graphic'] and not r['tab']:return prev['anchor']
    if r['graphic'] in ('network','share','allocation','pitch'):return 'mid'
    if r['graphic'] in ('trend','slots','schedule','balance','process','matrix'):return 'high'
    if r['feeling'] in ('共情','收束','释放'):return 'low'
    if r.get('ask') or r['feeling']=='推演':return 'high'
    return 'mid'
def refine(seq,rows,spans):
    history=[];portrait=seq.get('vertical');recording=bool(seq.get('recording'));look=seq['adaptive'].get('space',{})
    for s in spans:
        r=rows[s['row']];k=s['cue'];f=r.get('figure') or {}
        prev=history[-1] if history else None;m=r['feeling'];op=r['graphic']
        s['anchor']=s.get('anchor') or seat(r,s,history,rows)
        s['focus']='讲述者' if s['mode']=='full' or s['layout']=='headline' else '素材' if s['room']=='footage' else '信息图'
        s['priority']='原片' if recording else '演出'
        if s['mode']=='full':
            if recording:s.update(room='camera',backdrop=None)
            offset=0
            if not recording and not portrait and s['layout']!='behind':
                field=look.get(s.get('backdrop'))
                if field and abs(field['x']-.5)>.03:offset=-164 if field['x']>.5 else 164
                elif m in ('共情','收束') or r['opening'] or r['closing']:offset=0
                elif s['lead'] and op in ('keyline','quote','value') and not r.get('echo'):offset=116 if choose_side(r,history)=='right' else -116
                elif m=='转折':offset=129 if prev and prev.get('side')=='right' else -129
                if prev and prev['mode']=='full' and not r['tab'] and prev['room']==s['room'] and not r['closing'] and prev['layout']!='behind':offset=prev.get('offset',0)
            s['offset']=offset
            if prev and prev['mode']=='full' and prev['room']==s['room'] and prev['layout']==s['layout'] and not r['tab'] and not r['closing']:
                # Don't produce a jump cut every time a sentence boundary is crossed.
                end=prev['zoom'][1];s['zoom']=[end,round(max(.780,min(.92,end+.34*(s['zoom'][1]-end))),4)]
            if m in ('收束','共情') or s['end']-s['first']<32 or s['lead']:s['transition']='hold'
        if s['mode']=='small' and s['layout']!='floating':
            z=.33 if s['layout']=='inset' else .326 if r.get('ask') else .287 if mass(r)>2 else .306
            s['zoom']=[z,z]
        if portrait and s['mode'] in ('wide','small'):
            if s['layout']=='legacy':
                s.update(layout='stack',side='lower',anchor='low')
            else:
                old=s['side'];s['facing']=old
                if s['room']=='footage':
                    if m in ('共情','收束') or r['ask']:
                        s.update(layout='upper',side='upper',mode='wide',anchor='high',reason='表情承担回答，人物靠上，整幅素材在下方')
                    else:
                        s.update(layout='beside',side=old,anchor='low',reason='主体完整保留，人物贴近素材留白一侧，另一侧只强调一个原词')
                elif s['layout']=='headline':
                    if r.get('echo'):
                        oldshot=next((v for v in reversed(history) if v['cue']==r['echo']['cue'] and not v['lead']),None)
                        if oldshot:s['facing']=oldshot.get('facing',old)
                    s.update(layout='line',side='upper',anchor='high',mode='wide',reason='先看人物表情，原句在下方揭晓')
                else:
                    same=prev and prev.get('layout')=='stack' and rows[prev['row']]['graphic']==op
                    high=prev['side']=='upper' if same else (m in ('转折','悬念') and mass(r)<=3 and not f.get('chain'))
                    s.update(layout='stack',side='upper' if high else 'lower',anchor='high' if high else 'low',reason='先见讲述者，再看图形' if high else '给图形保留整行，人物在下方解释')
        if s['mode']=='off':s['anchor']='none'
        if s['mode']=='full':s['anchor']='center'
        if s['mode']!='off' and s['layout']!='legacy' and s['room']!='footage' and spoken_side(r):s['reason']+='，保留原话指出的方向'
        history.append(s)
    return spans
def inspect(spans):
    by=collections.Counter();held=[];last=None;run=0;warn=[];time=collections.Counter();variants=collections.Counter()
    for s in spans:
        n=s['end']-s['first'];by[s['focus']]+=n
        if s['mode'] in ('small','wide'):
            key=(s['side'],s['anchor']);time['/'.join(key)]+=n;variants[s['layout']]+=1
            if s['mode']=='small' and key==last:run+=n
            else:run=n
            if s['mode']=='small' and run>375:held.append(s['cue'])
            last=key if s['mode']=='small' else None
        else:last=None;run=0
        if n<20:warn.append(s['cue'])
    return dict(primary=by,positions=time,layouts=variants,review_stationary=held,review_short=warn)
