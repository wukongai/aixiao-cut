"""Reorder host-observed product actions, then score and cut on the score's grid."""
from collections import defaultdict
from math import isfinite
import re

from composition import product, signature, similar
from cutlist import FPS
from scout import options
from vlog_route import TYPES

RULES = TYPES['C']['studio']
PHASES = ('外盒','封条','拆封','开盒','内托','收纳','解锁','揭盖','亮相','取出','正面','细节','背面','配件','使用','展示')
FIELDS = {'action','label','phase','primary','hands_checked','box','sample','moment','detail','window','beats','hero','outline'}
STEP = round(60 * FPS / TYPES['C']['audio']['bpm'])


def word(x, size, hint, optional=False):
    if not x and optional:return ''
    if not isinstance(x,str) or not x.strip() or not x.isprintable() or len(x)>size:
        raise ValueError('请核对'+hint+'，限 '+str(size)+' 字。')
    return x.strip()


def unpack(observations):
    if 'clips' not in observations:return {},observations
    if set(observations)-{'clips','product'}:raise ValueError('请核对本批产品观察。')
    info=observations.get('product',{})
    allowed={'brand':16,'model':16,'credit':800}
    if not isinstance(info,dict) or set(info)-set(allowed):raise ValueError('请核对产品描述。')
    return {k:word(v,allowed[k],k) for k,v in info.items()},observations['clips']


def collect(data, notes, hands):
    rows=[]
    for i,m in enumerate(data):
        entry=notes.get(m['name'],{})
        actions=entry.get('actions',[entry] if entry else [])
        if not isinstance(actions,list) or len(actions)>12:raise ValueError('请逐片核对动作，最多十二个。')
        for j,a in enumerate(actions):
            if not isinstance(a,dict) or set(a)-FIELDS:raise ValueError('开箱观察含未知字段。')
            product(a,hands)
            if 'outline' in a:
                points=a['outline']
                if (not isinstance(points,list) or not 4<=len(points)<=96 or
                    any(not isinstance(p,list) or len(p)!=2 or
                        not all(type(v) in (float,int) and 0<=v<=1 for v in p) for p in points)):
                    raise ValueError('请核对真实产品轮廓。')
                l,t,r,b=a['box']
                if any(not l-.05<=x<=r+.05 or not t-.05<=y<=b+.05 for x,y in points):
                    raise ValueError('轮廓偏离本次主体。')
            if a.get('phase') is not None and a['phase'] not in PHASES:raise ValueError('请按开箱环节标注。')
            seq=PHASES.index(a['phase']) if a.get('phase') else len(PHASES)
            name=word(a['action'],22,'产品动作')
            key=re.sub(r'[\W_]+','',name.casefold())
            if len(key)<2:raise ValueError('请核对开箱动作。')
            sample=a.get('sample')
            if sample is not None and (type(sample)!=int or not 1<=sample<=8):
                raise ValueError('请用看样图从左到右第 1–8 格。')
            here=(sample-.5)/8*m['seconds'] if sample else a.get('moment',m['seconds']/2)
            lo,hi=a.get('window',[0,m['seconds']])
            if not all(type(v) in (int,float) and isfinite(v) for v in (lo,hi,here)) or not 0<=lo<=here<=hi<=m['seconds']+.001:
                raise ValueError('观察时刻不在原片内。')
            if 'beats' in a and (type(a['beats'])!=int or not 2<=a['beats']<=6):
                raise ValueError('节拍超出可用范围。')
            rows.append((seq,i,j,key,here,lo,hi,a))
    if not 1<=len(rows)<=36:raise ValueError('需要宿主先看样，确认产品是主体，标出各片实际动作。')
    return sorted(rows)


def action_center(meta,obs,hint):
    """For an opening, anchor the beat on the actual change between survey samples."""
    if obs.get('hero') or not obs.get('sample') or obs.get('phase') not in {'揭盖','开盒','拆封','解锁','取出'}:
        return hint
    import numpy as np
    curve=np.array(meta['features'],float)
    t=np.arange(len(curve))/meta['rate']
    # Favor sustained movement over a one-frame flash, cut, or camera bump.
    smooth=np.convolve(np.minimum(curve[:,3],36),[.25,.5,.25],mode='same')
    radius=min(.84,meta['seconds']/11)
    activity=smooth-curve[:,6]*.23-6*abs(t-hint)
    i=int(np.argmax(np.where(abs(t-hint)<=radius,activity,-1e6)))
    return float(t[i]) if activity[i]>8 else hint


def plan(files,data,notes,prefs,hands):
    rows=collect(data,notes,hands)
    groups=defaultdict(list)
    for r in rows:groups[r[3]].append(r)
    at=0
    selected=[];seen=[];used=defaultdict(list);reasons=[]
    for key,group in groups.items():
        if len(selected)==RULES['max_actions']:break
        candidates=[]
        for seq,i,j,_,hint,lo,hi,a in group:
            m=data[i]
            center=action_center(m,a,hint)
            length=a.get('beats',RULES['beats'][len(selected)])
            beats=max(2,length+prefs['pace'])
            # A shorter complete action is preferable to a blurred extension.
            for b in range(beats,1,-1):
                n=STEP*b
                choice=next((q for q in options(m,n/FPS,used[i],center)
                         if lo-.001<=q['start']<=hint<=q['start']+n/FPS<=hi+.001
                         and q['start']<=center<=q['start']+n/FPS),None)
                if choice:
                    candidates.append((choice['score'],choice,i,a,n,hint))
                    break
        for _,pick,i,a,n,hint in sorted(candidates,key=lambda x:-x[0]):
            local=prefs['shots'].get(str(len(selected)+1),{})
            shot=dict(pick,file=i,at=at,frames=n,action_cut=True,close=a.get('detail') is True,
                      style=local.get('look',prefs.get('visual','C')),warm=local.get('warm',prefs['warm']),
                      accent=local.get('accent',prefs['accent']),focus=product(a,hands),
                      label=word(a.get('label'),12,'特点',True),action=a['action'],phase=a.get('phase',''),
                      source_box=a['box'],anchor=max(0,min(n-1,round((hint-pick['start'])*FPS))),
                      hero_candidate=a.get('hero') is True)
            if 'outline' in a:shot['outline']=a['outline']
            thumb=signature(files[i],shot)
            if any(similar(thumb,earlier) for earlier in seen):continue
            seen.append(thumb)
            selected.append(shot);used[i].append((pick['start'],pick['start']+n/FPS))
            at+=n
            break
        else:reasons.append(group[0][-1]['action'])
    if len(selected)<3:raise ValueError('不足三个不同的可用产品动作，请重新看样或补拍。')
    if not any(s['label'] for s in selected[1:]):raise ValueError('需要核实至少一项可见特点。')
    if not any(s['phase'] in ('亮相','正面','取出','使用','展示') or s['hero_candidate'] for s in selected):
        raise ValueError('需要一处看清产品的镜头作定格，不能只剪包装盒。')
    # Only a verified, unobstructed subject may close the film. Never reuse a motion interval.
    def merit(k):
        s=selected[k]
        return (s['hero_candidate'],s['phase'] in ('正面','展示','亮相'),s['score']-.55*s['detail'])
    hero=max((i for i,s in enumerate(selected) if s['hero_candidate'] or
              s['phase'] in ('亮相','正面','取出','使用','展示')),key=merit)
    s=selected[hero]
    local=prefs['shots'].get(str(len(selected)+1),{})
    end=dict(file=s['file'],at=at,frames=RULES['end_beats']*STEP,freeze_of=hero,
             source_start=s['start'],start=round(s['start']+s['anchor']/FPS,6),anchor=s['anchor'],
             source_box=s['source_box'],action='产品定格',label='',style=local.get('look',prefs.get('visual','C')),close=False,
             accent=local.get('accent',prefs['accent']),warm=local.get('warm',prefs['warm']))
    if 'outline' in s:end['outline']=s['outline']
    selected.append(end)
    return selected,dict(skipped_actions=reasons,unused=[m['name'] for i,m in enumerate(data) if not used[i]],
                         beat_frames=STEP,mode='studio')

