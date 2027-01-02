"""Translate the original reading director's beats. Text anchors are advisory, audio owns time."""
from director import norm
from source import sha,read
def score(base,parts,chars):
    result=[];sources=[];gaps=[]
    for p in parts:
        f=base/p['name']/'reading-plan.json'
        if not f.exists():
            gaps.append([p['name'],'无朗读导演单，仅依演出强度']);continue
        if f.is_symlink() or not f.resolve().is_relative_to(base.resolve()):raise ValueError('朗读导演单越界')
        key=sha(f)
        if p.get('plan_hash') and p['plan_hash']!=key:raise ValueError('朗读导演单已变化')
        plan=read(f);text=norm(p['text']);cursor=0
        sources.append(dict(batch=p['name'],hash=key,profile=plan.get('director_profile'),template=plan.get('director_template')))
        segments=plan.get('segments',[])
        if ''.join(norm(s.get('raw_text','')) for s in segments)!=text:
            gaps.append([p['name'],'分段与锁稿不符，不采纳表演提示']);continue
        for s in segments:
            raw=norm(s['raw_text']);ix=0
            for b in s.get('director',{}).get('beats',[]):
                phrase=norm(b.get('text_excerpt',''))
                a=raw.find(phrase,ix)
                if not phrase or a<0 or raw.find(phrase,a+1)>=0:
                    gaps.append([p['name'],'重音范围无法唯一定位']);continue
                ix=a+len(phrase);start=p['start']+cursor+a;end=start+len(phrase)
                stress=[]
                for value in b.get('stress_words',[]):
                    word=norm(value) if isinstance(value,str) else ''
                    if word and phrase.count(word)==1:
                        pos=start+phrase.index(word)
                        stress.append(dict(word=word,at=chars[pos],until=chars[pos+len(word)]))
                level=b.get('energy')
                result.append(dict(batch=p['name'],first=start,last=end,role=b.get('dramatic_function'),pace=b.get('pace'),
                    energy=level if type(level) in (int,float) and 1<=level<=5 else None,
                    stress=stress,pause=b.get('silence_after'),start=chars[start],end=chars[end]))
            cursor+=len(raw)
    return dict(authority='audio-factory' if result else 'waveform',sources=sources,beats=result,gaps=gaps)

def conduct(seq,row,p):
    a=row['start'];b=row['stop']
    beats=[x for x in seq.get('reading_plan',{}).get('beats',[]) if x['start']<b and x['end']>a]
    if not beats:return p
    strongest=max(beats,key=lambda x:min(b,x['end'])-max(a,x['start']))
    level=strongest['energy']
    bias=0 if level is None else (level-3)*.041
    if strongest['pace'] in ('slow','relaxed'):bias-=.032
    if strongest['pace'] in ('fast','brisk'):bias+=.032
    p['drive']=round(min(.93,max(.13,p['drive']+bias)),3)
    p['direction']=dict(role=strongest['role'],energy=level,pace=strongest['pace'],delta=round(bias,3))
    # Keep the peak within a voiced part of a uniquely anchored emphasis.
    peaks=[]
    for v in beats:
        for w in v['stress']:
            left=max(row['first_frame'],(w['at']+39)//40);right=min(row['end_frame'],(w['until']+39)//40)
            peaks.extend(k for k in range(left,right) if seq['power'][k]>.22)
    if peaks:p['stress_frame']=max(peaks,key=lambda k:seq['power'][k])
    return p
