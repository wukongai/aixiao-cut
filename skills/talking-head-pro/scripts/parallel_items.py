"""Accumulate parallel noun phrases from speech. Positions persist across repeated mentions."""
import re
from director import norm,uid

def groups(rows):
    # Accept literal parallel compounds with a repeated nominal head. Reject clauses and negations.
    from visual import parts,DENY
    cluster=[];root=''
    for i,r in enumerate(rows):
        for m in re.finditer(r'[^，。,、；：:;？！!?\n]+',r['text']):
            raw=m[0];s=norm(raw)
            word=re.split(r'包括了?|包含了?|分别为|还有|以及|(?:你|我|他|她|它)(?:们)?的|也有|比如说?|也就是|分别是',s)[-1]
            tags=parts(word) if 3<=len(word)<=9 and not DENY.search(raw) and not re.search(r'没|否|不|如果|或者|可能|的|再|然后|还是',word) else []
            head=word[-2:] if tags and (tags[-1][1].startswith('n') or tags[-1][1]=='vn') and len(word)>=4 else ''
            if not head or len(head)<2 or any(t in ('u','r','p','c','d','m','v','ul') for w,t in tags[:-1]):head=''
            if cluster and (root!=head or r['chapter']!=rows[cluster[-1][0]]['chapter']):
                if len(set(p[1] for p in cluster))>=3:yield root,cluster
                cluster=[]
            if head:
                root=head;at=len(norm(r['text'][:m.end()]))-len(word)
                if not cluster or cluster[-1][:2]!=(i,word):cluster.append((i,word,at))
    if cluster and len(set(p[1] for p in cluster))>=3:yield root,cluster

def assign(rows,book):
    for topic,matches in groups(rows):
        first=matches[0][0];last=matches[-1][0];names=list(dict.fromkeys(m[1] for m in matches))
        if len(names)>6 or any(book[k]['events'] or len(norm(rows[k]['text']))>50 for k in range(first,last+1)):continue
        state=[]
        for k in range(first,last+1):
            g=book[k];events=[]
            for n,name,start in matches:
                if n!=k:continue
                revisit=name in state
                if not revisit:state.append(name)
                events.append(dict(id=uid(name),operation='collect',object=name,target=topic,label=name,at=start,
                    verb='',reveal=start+len(name)-1,visible=state.copy(),slot=state.index(name),count=len(names),revisit=revisit,
                    prior=book[k-1]['cue'] if k>first else None,from_state='set',state='member'))
            if not events:continue
            g.update(mode='action',subject=topic,aim='区分并列的'+topic,gain='逐个归类，保留前项并回指重复项',events=events,
                     exit='保留同一组位置' if k!=last else '让出焦点',handoff=book[k-1]['cue'] if k>first else None)
            if k>first:book[k-1]['next']='延续同一组位置'
    return book

def debut(row):
    items=(row.get('intent') or {}).get('events',[])
    if row.get('graphic')!='kinetic' or not items or items[0]['operation']!='collect':return None
    first=items[0]
    if row['intent'].get('handoff') or first.get('revisit') or len(first['visible'])!=1:return None
    # Leave the speaker visible until just before the first item. Don't cut for a lone flash.
    return max(row['first_frame'],first['reveal_ms']//40-4)

def persistent(a,b):
    if a['chapter']!=b['chapter'] or b.get('tab') or a['graphic']!='kinetic' or b['graphic']!='kinetic':return False
    old=a.get('intent') or {};new=b.get('intent') or {}
    if new.get('handoff')!=a['id'] or not old.get('events') or not new.get('events'):return False
    e=old['events'][-1]
    def aligned(t):
        pos=t.get('slot');names=t.get('visible',[])
        return t.get('operation')=='collect' and type(pos)==int and 0<=pos<len(names)<=t['count'] and names[pos]==t.get('object') and len(set(names))==len(names)
    if not aligned(e):return False
    retained=e['visible']
    for t in new['events']:
        if not aligned(t) or t['count']!=e['count'] or t['target']!=e['target']:return False
        if t['visible']!=(retained if t.get('revisit') else retained+[t['object']]):return False
        retained=t['visible']
    return True

def slot_box(e):
    rows=(e['count']+1)//2;j=e['slot']
    return (.264 if j%2==0 else .736),.22+.6*(j//2+.5)/rows,.39,.49/rows

def paint(sheet,e,visible,u,accent,ink,dim,dark,shape,text,line):
    import cv2
    h,w=sheet.shape[:2];n=e['count'];rows=(n+1)//2
    mid=round(w*.50);y0=h*.22
    text(sheet,'并列关系',w*.17,h*.105,40,w*.29,dim)
    if visible or len(e['visible'])>1:text(sheet,e['target'],w*.50,h*.105,48,w*.29,ink)
    for j,name in enumerate(e['visible']):
        active=j==e['slot'];p=max(0,min(1,u)) if active else 1.
        if active and not visible:
            if not e.get('revisit'):continue
            active=False;p=1.
        cx,cy,ww,hh0=slot_box(dict(count=n,slot=j))
        y=round(cy*h);x=round(cx*w)
        if j%2==0:
            line((mid,round(y0 if j==0 else y-h*.6/rows)),(mid,y),dim,3)
            cv2.circle(sheet,(mid,y),6,accent,-1,cv2.LINE_AA)
        edge=round(mid+(x-mid)*.16*p)
        line((mid,y),(edge,y),accent if active else dim,4)
        hh=h*hh0
        shape(x,y,w*ww,hh,accent if active else dim,4 if active else 2)
        text(sheet,name,x,y,round(min(60,.53*hh)),w*.352,ink,.6+.4*p)
