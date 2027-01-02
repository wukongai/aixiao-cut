"""Keep real word offsets when trustworthy. Skip low-confidence boundaries rather than guessing edits."""
import re,subprocess as sp,math
from director import norm

def positions(line):
    a,b=line['start'],line['end']
    n=len(norm(line['text']))
    approx=[a+round((b-a)*i/n) for i in range(n)]
    words=[w for w in line.get('words',[]) if norm(w['text'])]
    if not words or not n:return approx,'estimate'
    heard=norm(''.join(w['text'] for w in words))
    if heard!=norm(line.get('heard',line['text'])) or len(heard)!=n:return approx,'estimate'
    old=line.get('src',[a,b])[0];starts=[];prev=a
    for w in words:
        lo,hi=w['start']-old+a,w['end']-old+a
        if lo<prev or hi<=lo or hi>b or hi-lo>max(1800,1000*len(norm(w['text']))):return approx,'estimate'
        k=len(norm(w['text']))
        starts.extend(lo+round((hi-lo)*i/k) for i in range(k))
        prev=hi
    return starts,'word'

def room_tone(path,rows):
    """A noisy room may never hit -38dB. Require sustained floor and a real gap in speech."""
    gaps=[(x['end'],y['start']) for x,y in zip(rows,rows[1:]) if y['start']-x['end']>=900]
    if not gaps:return []
    data=sp.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar','8000','-f','s16le','-'])
    from array import array
    samples=array('h',data)
    level=[10*math.log10(1+sum(v*v for v in samples[j:j+320])/320)-90.31 for j in range(0,len(samples)-319,320)]
    if len(level)<50:return []
    order=sorted(level);floor=order[len(order)//12];speech=order[len(order)*8//10]
    if speech-floor<13:return []
    cap=min(-29.,floor+4,speech-13);result=[]
    for a,b in gaps:
        start=None
        for i in range(math.ceil(a/40),min(len(level),b//40)+1):
            if i<min(len(level),b//40) and level[i]<cap:
                if start is None:start=i
            elif start is not None:
                if i-start>=19:result.append([start*40,i*40])
                start=None
    return result

def retries(rows):
    """Two matching attempts enclosing an isolated repeated tail, separated by pauses."""
    result={}
    for a,b,c in zip(rows,rows[1:],rows[2:]):
        group=(a,b,c)
        if any(x.get('protect') or not x.get('unverified') for x in group):continue
        if min(b['start']-a['end'],c['start']-b['end'])<420 or c['start']-a['end']>7200:continue
        def clean(t):return re.sub('就是|就|的话|嗯|呃','',norm(t))
        x,y,z=[clean(v['text']) for v in group]
        if not (x==z and x.endswith(y) and len(x)>len(y)>=7 and len(y)/len(x)>.48):continue
        if any(re.search(r'[\dA-Za-z%％]|没|未|不|别|无|千万|再说|再一遍|强调|反复|重要|从来|仅仅|只要|但|才|[？！!?]',r['text']) for r in group):continue
        if any((not v.get('words') or sum(w.get('p',0) for w in v['words'])/len(v['words'])<.88) and not (v is c and v.get('confirmed_restart') is True) for v in group):continue
        if any(v['id'] in result for v in group):continue
        for v in (a,b):result[v['id']]=(c['id'],c['start'])
    return result

def overlap_review(record):
    """An ASR segment can straddle a very long pause. Flag without deleting a word."""
    return [[r['id'],max(r['start'],a),min(r['end'],b)] for a,b in record.get('silence',[])
            for r in record['lines'] if min(r['end'],b)-max(r['start'],a)>950]
