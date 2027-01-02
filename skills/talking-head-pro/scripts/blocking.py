"""Stage a shot against the performed words. Units are integer 25fps frames. No topic vocabulary."""
import bisect
def ledger_tail(left,right):
    """A rhetorical reaction or a direct continuation can start over the final score."""
    if left['graphic']!='ledger' or left['chapter']!=right['chapter'] or right.get('tab') or right.get('closing'):return False
    if any(right.get(k) for k in ('asset','words','backword','echo','show','triggers','display_until')) or right.get('request')=='证据待核':return False
    prior=left.get('figure') or {};events=prior.get('events') or []
    if not events or not events[-1].get('after'):return False
    if right['graphic']=='talk':return bool(right.get('ask'))
    follow=right.get('figure') or {}
    return (right['graphic']=='ledger' and not follow.get('events') and follow.get('source')==left['id'] and
            follow.get('hypothesis')==prior.get('hypothesis') and follow.get('previous')==events[-1]['after'])
def ledger_room(left,right):
    """Reject occupied beats before considering a silent lead-in. Never fall through to the generic hold."""
    if left['chapter']!=right['chapter'] or any(right.get(k) for k in ('tab','opening','closing','asset','backword','display_until')):return 0
    if right.get('request') in ('证据','证据待核'):return 0
    room=right['end_frame']-right['first_frame']-36
    if ledger_tail(left,right):return room
    if right['graphic']=='keyline':
        hits=[x for x in (right.get('show') or []) if x is not None]
        if not hits:return 0
        return min(room,staging(right)[0]-right['first_frame']-4,(min(hits)-right['start'])//40-4)
    if right['graphic']!='talk' or right.get('ask') or any(right.get(k) for k in ('show','words','echo','triggers')):return 0
    at=right.get('focus_time')
    return 0 if at is None else min(room,(at-right['start'])//40-4)
def readable(rows):
    """Hold late graphics over a neutral lead-in. Leave speech, caption times and chapters intact."""
    visual=[dict(r) for r in rows]
    if visual and visual[0].get('display_policy')=='speech':
        from budget import align
        return align(visual)
    for left,right in zip(visual,visual[1:]):
        if left['chapter']!=right['chapter'] or left['graphic'] in ('document','chapter','talk','cutaway'):continue
        hits=[t for t in left.get('show',[]) if t is not None]
        if not hits:continue
        span=1380 if left['graphic'] in ('parallax','series','compute','travel') else 1100
        needed=(max(hits)+span+39)//40-left['end_frame']
        if needed<=0:continue
        target=right['graphic']
        if left['graphic']=='ledger':
            free=ledger_room(left,right)
        elif target=='talk':
            if any(right.get(k) for k in ('tab','opening','closing','asset','display_until')) or right.get('request') in ('证据','证据待核'):continue
            free=right['end_frame']-right['first_frame']-32
            anchors=[x for x in (right.get('show') or []) if x is not None]
            if anchors:free=min(free,(min(anchors)-right['start'])//40-4)
            elif right.get('backword'):continue
            if right.get('ask') and right.get('focus_time') is not None:
                free=min(free,(right['focus_time']-right['start'])//40-4)
        elif target in ('cutaway','value','return','keyline','quote'):
            free=staging(right)[0]-right['first_frame']-4
        else:continue
        hold=min(needed,free,25)
        if hold<=0:continue
        cut=left['end_frame']+hold
        left.update(end_frame=cut,stop=cut*40,extra_frames=hold)
        right.update(first_frame=cut,start=cut*40)
    return visual

def enter(r):
    if r.get('graphic')=='document':return r['first_frame']*40
    return max(r['start'],r['material_start']-220) if r.get('material_start') is not None else r['start']
def material_at(r,ms):
    if not r.get('asset') or r['graphic'] not in ('cutaway','chapter','contrast','value','return','document'):return False
    if r['graphic']=='cutaway' and r['stop']-enter(r)<890:return False
    return ms>=enter(r) and r['first_frame']<=ms//40<r['end_frame']
def staging(r):
    """Keep the narrator facing the camera until the first useful visual can arrive."""
    first,last=r['first_frame'],r['end_frame']
    kind,mode=r['graphic'],r['host']
    if kind=='talk':return first,'full'
    if kind=='document':return first,'off'
    if kind=='cutaway':
        t=enter(r)
        if not r.get('asset') or r['stop']-t<890:return last,'full'
        return max(first,(t+39)//40),mode
    if kind=='restore':return first,mode
    triggers=[v for v in r.get('show',[]) if v is not None]
    if kind=='keyline' and r.get('focus_time') is not None:triggers.append(r['focus_time'])
    if r.get('asset'):triggers.append(enter(r))
    lead={'chapter':800,'series':680}.get(kind,470)
    cue=(min(triggers,default=r['start'])-lead)//40
    return (min(last-1,cue) if cue-first>=20 else first),mode
def ease(n):
    n=max(0,min(n,1))
    return n*n*(3-2*n)
def pose(mode,tight):
    if mode=='small':return .284,1715.,572.,1.
    if mode=='wide':return .708,1461.,125.,0.
    return (.886 if tight else .802),960.,7.,0.
class Blocking:
    def __init__(self,rows):
        self.spans=[];self.cuts=[]
        for row in rows:
            a,b=row['first_frame'],row['end_frame']
            k,mode=staging(row)
            if row['graphic']=='talk':k=a
            self.cuts.append(k)
            if a<k:self.spans.append((a,k,'full',False,row['chapter']))
            if k<b:self.spans.append((k,b,mode,mode=='full' and bool(row.get('tight')),row['chapter']))
        assert self.spans and self.spans[0][0]==0
        if any(l[1]!=r[0] for l,r in zip(self.spans,self.spans[1:])):raise ValueError('景别不连续')
        self.starts=[s[0] for s in self.spans]
        self.moves={}
        for previous,current in zip(self.spans,self.spans[1:]):
            a,b,left,lt,chapter=previous
            c,d,right,rt,ch=current
            if chapter!=ch or left=='off' or right=='off' or left==right:continue
            if min(b-a,d-c)<18:continue
            # Use lead time on the host frame. On return, clear any text before crossing it.
            n=12 if 'small' in (left,right) else 10
            early={('full','small'):8,('full','wide'):7,('wide','small'):7}.get((left,right),0)
            lo=pose(left,lt);hi=pose(right,rt)
            for j in range(n):
                u=ease((j+1)/n)
                self.moves[c-early+j]=tuple(x+(y-x)*u for x,y in zip(lo,hi))
    def mode(self,f):
        return self.spans[bisect.bisect_right(self.starts,f)-1][2]
    def frame(self,f):
        if f in self.moves:return self.moves[f]
        _,_,mode,tight,_=self.spans[bisect.bisect_right(self.starts,f)-1]
        return None if mode=='off' else pose(mode,tight)
