"""Choose the production method before the palette. Natural language never becomes executable code."""
import re,collections
from pathlib import Path
from source import read,fingerprint
MULTI='大博主多轨特效'
CARD='轻结构化信息卡'
STORY='文艺口播空镜'
TYPES=(MULTI,CARD,STORY)
def select(kind,look,style=None):
    from plan import style_id,STYLES
    if kind not in TYPES:raise ValueError('请先选制作类型')
    family='graphite' if kind==CARD and look=='graphite' else (style_id(look) if look else None)
    colours=dict(bg='#434448',ink='#F7F6F1',accent='#FFDB82') if family=='graphite' else dict(STYLES[family]['palette']) if family else {}
    out=dict(kind=kind,look=family,palette=colours)
    if style:
        from identity import load,palette
        p=load(style);out['preferences']=p;pair=palette(p)
        if pair:out['palette'].update(bg=pair[0],accent=pair[1],ink='#172E35' if p['tone']=='浅白' else '#F5F9FF')
        if p.get('accent'):out['palette']['accent']=p['accent']
    return out
def protect(style,raw):
    if style['kind']==STORY:return dict(edits={r['id']:dict(pause=True) for r in raw['lines']})
    return {}
def apply(seq,style):
    from rhythm import replace
    from relations import headline
    if style['kind']==MULTI and not style['look'] and not style.get('preferences'):return
    seq['production']=style
    seq['adaptive']['production']=style
    if style['kind']==MULTI:return
    count=collections.Counter()
    for i,r in enumerate(seq['shots']):
        if r.get('request')=='证据待核' or r['graphic']=='document':continue
        art=bool(r.get('asset') and not r['asset'].startswith('mesh-'))
        r.pop('backword',None);r.pop('echo',None)
        f=r.get('figure') or {};r['figure']=None
        if art:
            r.update(graphic='cutaway',words=[],tiles=[],host='full' if style['kind']==CARD else 'off')
            r['why'].insert(0,'把原词对应的素材放进下方信息卡' if style['kind']==CARD else '保留口述，只让场景和动作接过画面')
        elif style['kind']==CARD and not r['closing'] and (r['graphic'] not in ('talk','restore') or r.get('opening') or r.get('ask')):
            labels=[a for a in f.get('items',[]) if isinstance(a,str) and a in r['text'] and 1<=len(a)<=10][:3]
            if not labels:labels=[a for a in r['words'] if a in r['text'] and len(a)<=11][:3]
            if not labels:
                key=headline(r) or next((k for k in r['terms'] if k in r['text'] and len(k)<=7),'')
                if key:labels=[key]
            replace(r,'card' if labels else 'talk',labels,'full')
            r['why'].insert(0,'主讲位置稳定，卡片在原词出现时展开')
        else:
            replace(r,'talk',[],'full')
            r['why'].insert(0,'回到讲述者，留出表情与停顿')
        r['layer_hash']=fingerprint([r['layer_hash'],style,r['graphic'],r['words'],r.get('asset')])
        if r.get('asset'):count[r['asset']]+=1
    seq['used']=dict(count);seq['graphics']=dict(collections.Counter(r['graphic'] for r in seq['shots']))
    seq['framing']=dict(collections.Counter(r['host'] for r in seq['shots']))
def stage(seq,rows):
    import framing
    from blocking import enter
    kind=seq['production']['kind'];card=kind==CARD
    shots=[];hidden=[]
    for i,r in enumerate(rows):
        a=r['first_frame'];b=r['end_frame'];op=r['graphic']
        def write(st,en,layout,mode,focus,lead=False):
            if en<=st:return
            shots.append(dict(cue=r['id'],row=i,chapter=r['chapter'],first=st,end=en,mode=mode,layout=layout,side='center' if mode=='full' else 'none',
                anchor='center' if mode=='full' else 'none',room='footage' if layout in ('window','plate') else 'camera' if seq.get('recording') else 'studio',
                zoom=[.797,.797 if card else .805],pulse=st,transition='hold',lead=lead,reason=r['why'][0] if not lead else '原声连续，等听到相关词再切入',backdrop=None,focus=focus))
        default='lesson' if card else 'memoir'
        if op=='document':write(a,b,'original','off','原件');continue
        if op=='cutaway':
            t=max(a,min(b,(enter(r)+39)//40))
            if t-a<18:t=a
            span=min((r.get('asset_len',0)-80)//40 if r.get('asset_kind')=='video' else 168,174)
            ratio=seq.get('preferences',{}).get('stock')
            if ratio and not card:span=min(span,max(30,round((b-a)*ratio)))
            z=min(b,t+span)
            if 0<b-z<18:z=b-18
            if z-t<28:
                hidden.append(r['id']);write(a,b,default,'full','讲述者',True);continue
            write(a,t,default,'full','讲述者',True)
            write(t,z,'plate' if card else 'window','full' if card else 'off','素材')
            write(z,b,default,'full','讲述者',True)
        elif card and op=='card':write(a,b,'glass','full','信息卡')
        else:write(a,b,default,'full','讲述者')
    if not shots or shots[0]['first'] or shots[-1]['end']!=seq['frames'] or any(x['end']!=y['first'] for x,y in zip(shots,shots[1:])):raise ValueError('类型调度漏帧')
    return dict(spans=shots,suppressed=hidden,composition=framing.inspect(shots),signature=fingerprint([shots,seq['production'],seq.get('vertical')]))
