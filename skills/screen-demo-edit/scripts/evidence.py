"""Look for the named control in the same passage. Never infer a click from motion alone."""
import csv
from difflib import SequenceMatcher
import io
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from collections import Counter,defaultdict

from engine.screen_timing import map_time,split

def norm(text):
    return re.sub(r'[^一-龥a-zA-Z0-9]','',text).lower()

def visible(img,crop):
    import cv2
    h,w=img.shape[:2]
    frame=img[:int(h*crop)]
    payload=cv2.imencode('.png',frame)[1].tobytes()
    try:
        res=sp.run(['tesseract','stdin','stdout','-l','chi_sim+eng','--psm','6','tsv'],input=payload,
                   capture_output=True,check=True,timeout=24)
    except (OSError,sp.SubprocessError):return []
    lines=defaultdict(list)
    for word in csv.DictReader(io.StringIO(res.stdout.decode('utf8','ignore')),delimiter='\t',quoting=csv.QUOTE_NONE):
        raw=norm(word['text'] or '')
        if not raw or float(word['conf'])<12:continue
        x,y,a,b=[int(word[k]) for k in ['left','top','width','height']]
        if y+b*.5<.032*h or b<6:continue
        key=tuple(word[k] for k in ('block_num','par_num','line_num'))
        lines[key].append((raw,x/w,y/h,(x+a)/w,(y+b)/h))
    return [v for v in lines.values() if v]

def scan(src,edl,crop,rows=None):
    import cv2
    if not shutil.which('tesseract'):return []
    dur=edl[-1][3]
    if rows:
        times=[(a+b)/2 for a,b,_ in rows]
    else:
        times=[(c+d)*.5 for _,_,c,d in edl if d-c>.48]
        if len(times)<dur/3:times.extend([n*2.0+1 for n in range(int(dur/2))])
    times=sorted(set(times))
    if len(times)>28:times=[times[round(i*(len(times)-1)/27)] for i in range(28)]
    cap=cv2.VideoCapture(str(src))
    try:
        result=[]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for i,second in enumerate(times):
                cap.set(cv2.CAP_PROP_POS_MSEC,map_time(second,edl,True)*1000)
                ok,f=cap.read()
                if not ok:continue
                if f.shape[1]>2350:f=cv2.resize(f,(2304,round(f.shape[0]*2304/f.shape[1])),interpolation=cv2.INTER_AREA)
                if i>=4 and len(result)>=4:result[-4][1].result()
                result.append((second,pool.submit(visible,f,crop)))
        return [(t,f.result()) for t,f in result if f.result()]
    finally:cap.release()

def glossary(scans):
    freq=Counter()
    for _,lines in scans:
        hits=set()
        for line in lines:
            s=''.join(w[0] for w in line)
            for v in re.findall(r'[一-龥]{2,10}|[a-z]{4,14}',s):
                if v not in {'状态','doing','done','今日','block','展开','关闭'}:hits.add(v)
        freq.update(hits)
    ordered=sorted((s for s in freq if freq[s]>=2),key=lambda s:(-min(5,freq[s]),-min(5,len(s)),s))
    return '、'.join(ordered[:20])[:100]

def align(raw,edl,limit=17):
    """Align clauses to retained speech intervals, accounting for pauses removed before ASR."""
    duration=edl[-1][3]
    def parts(text):
        return [s.strip() for s in re.split('[、，,。！？!?；;]',text) if norm(s)]
    items=[s for _,_,text in raw for s in parts(text)]
    beats=[(a+.055,b-.06) for _,_,a,b in edl if b-a>=.42]
    if not items:raise ValueError('未识别到完整语句')
    if not beats or len(items)<len(beats) or len(items)>250 or any(b-a>15 for a,b in beats):
        a=max(raw[-1][1],.1)
        factor=min(1,duration/a)
        return [pair for x,y,s in raw for pair in split(x*factor,y*factor,s,limit)]
    total=sum(len(norm(v)) for v in items)
    speed=total/sum(b-a for a,b in beats)
    best={0:(0,[])}
    for i,(a,b) in enumerate(beats):
        scores={}
        for left,(error,have) in best.items():
            for end in range(left+1,min(len(items)-len(beats)+i+1,left+12)+1):
                clause='，'.join(items[left:end])
                cost=(len(norm(clause))-speed*(b-a))**2/max(.5,b-a)
                if end not in scores or scores[end][0]>cost+error:
                    scores[end]=(cost+error,have+split(a,b,clause,limit))
        best=scores
    if len(items) not in best:
        return [[a,min(duration,b),s] for a,b,s in raw if a<duration]
    return best[len(items)][1]

def locate(scans,rows,edl,crop):
    result=[]
    for a,b,txt in rows:
        if b-a<.65:continue
        t=(a+b)/2
        if not scans:break
        sec,scan=min(scans,key=lambda v:abs(v[0]-t))
        if not a-.45<=sec<=b+.45:continue
        options=[]
        for line in scan:
            s=''.join(w[0] for w in line)
            hit=SequenceMatcher(None,s,norm(txt),autojunk=False).find_longest_match()
            key=s[hit.a:hit.a+hit.size]
            if s.count(key)!=1:continue
            if hit.size<3 or key.isdigit() or key in {'再点击','然后点','这一步','看这里','点这里','看一下'}:continue
            idx=0;rect=[]
            for w in line:
                if idx<hit.a+hit.size and idx+len(w[0])>hit.a:rect.append(w)
                idx+=len(w[0])
            l,u,r,d=min(v[1] for v in rect),min(v[2] for v in rect),max(v[3] for v in rect),max(v[4] for v in rect)
            if r-l>.56 or d-u>.15 or u>=crop:continue
            box=[max(0,l-.012),max(0,u-.011),min(1,r+.021),min(crop,d+.011)]
            options.append((hit.size,key,box))
        options.sort(reverse=True)
        if not options or len(options)>1 and options[0][0]==options[1][0]:continue
        _,key,box=options[0]
        if result and a-result[-1]['cut_time']<1.15:continue
        result.append(dict(start=map_time(a,edl,True),cut_time=a,span=b-a,box=box,label=key,
                           evidence='ocr+speech',sample=map_time(sec,edl,True)))
    return result

def audit(out,rows,steps,automatic):
    weak=[]
    if automatic:
        raw=json.loads((out/'recognized.json').read_text(encoding='utf8'))
        for segment in raw['transcription']:
            for token in segment.get('tokens',[]):
                if token['p']<.59 and norm(token['text']) and not token['text'].startswith('['):weak.append(token['text'])
    return dict(transcribed=automatic,review_words=list(dict.fromkeys(weak))[:60],
                verified_focus=sum(s.get('evidence')=='ocr+speech' for s in steps),
                unconfirmed=[i+1 for i,s in enumerate(steps) if s.get('evidence')=='motion-only'],
                cues=len(rows),review_required=bool(automatic or any(s.get('evidence')=='motion-only' for s in steps)))
