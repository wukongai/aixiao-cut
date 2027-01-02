"""Source-backed reasoning moves. The renderer only sees phrases, references and relations."""
import re
from director import norm,uid

# Relational grammar, no list of industries, brands, shots or timings.
CLAUSES=(
    ('turn',r'(?:原以为|本以为|以为|看起来|看似)(.{2,14}?)(?:其实|实际上|结果却|没想到|反而)(.{2,14})'),
    ('switch',r'(?:原先|以前|过去|原来)(.{2,14}?)(?:如今|现在|后来|如今却)(.{2,14})'),
    ('contrast',r'(?:一边是|一方是|一个是|一种是)(.{2,12}?)(?:另一边是|另一方是|另一种是|另一个是|一边是)(.{2,12})'),
    ('cause',r'因为(.{2,13}?)(?:所以|因而|于是)(.{2,13})'),
    ('growth',r'越([^越]{2,9})越([^越]{2,9})$'))
NAMES={'turn':('直觉','实际'),'switch':('之前','之后'),'contrast':('一边','另一边'),'cause':('原因','结果'),'growth':('变化','随之变化')}
def match(text):
    if re.search(r'[？?%％\d]|不是|并非|假如|如果|可能|未必|不要|别把|不一定|不代表|没说|假设|比如说|不意味着|不等于|有人说|听说|[。！？].+因为',text.rstrip('。')):return
    for kind,rx in CLAUSES:
        for clause in re.split(r'[。!！?？;；]',text):
            clean=norm(clause)
            m=re.search(rx,clean)
            if not m:continue
            a,b=m.groups()
            if a==b or any(not 2<=len(s)<=11 or norm(text).count(s)!=1 for s in (a,b)):continue
            if any(s.endswith(('和','或','因为','所以','这个','这样','而且','以及','一种','另外','但是')) for s in (a,b)):continue
            return kind,[a,b]

def parallel(text):
    """One shared predicate anchors two different subjects and their matching outcomes."""
    if re.search(r'[？?%％\d]|如果|没有|并非|不|未|无|假|可能|也许|有人说|更正|不要',text):return
    chunks=[norm(z) for z in re.split(r'[，。；、,:：;!！\n]',text) if norm(z)]
    if len(chunks)!=2 or not all(5<=len(z)<=11 for z in chunks):return
    a,b=chunks
    from visual import parts
    predicates=[w for w,pos in parts(a) if len(w)>=2 and pos.startswith('v') and a.count(w)==b.count(w)==1]
    for verb in predicates:
        x,y=a.split(verb);z,w=b.split(verb)
        if (x!=z and y!=w and min(map(len,(x,y,z,w)))>=2 and
            not any(re.match('然后|再把|先把|接着|要把|因此|所以|因为|结果|随后|最后|于是|接下来|我们|你们|他们',q) for q in (x,z)) and
            all(any(pos.startswith('n') or pos=='eng' for _,pos in parts(q)) for q in (x,z))):
            return 'contrast',[a,b]

def propose(rows,goals,assist=None):
    for i,(r,g) in enumerate(zip(rows,goals)):
        if g.get('hold') or r.get('request') in ('证据','证据待核'):continue
        extra=(assist or {}).get(r['id'],{})
        pair=extra.get('pair')
        if not pair and g['events']:continue
        pair=pair or match(r['text']) or parallel(r['text']);text=norm(r['text'])
        if not pair:continue
        op,labels=pair;events=[]
        for j,s in enumerate(labels):
            at=text.index(s)
            # The label is spoken verbatim. Trigger at the onset of each phrase.
            events.append(dict(id=uid(s),operation='argument',object=s,target='',label=s,at=at,reveal=at,
                verb='',state=op,prior=None,from_state='spoken',role=NAMES[op][j]))
        g.update(events=events,subject=labels[0],mode='action',relation=op,aim='看清'+NAMES[op][0]+'与'+NAMES[op][1]+'的关系',
                 gain='同一画面保留前项，在后项说出时'+('画出因果路径' if op=='cause' else '并置两项'),handoff=None)
        if extra.get('pair'):g.update(aim=extra['aim'],gain=extra['gain'],reader='host')
    return goals

def render(sheet,row,t,accent,ink,dim,dark):
    from portrait import text
    import cv2
    events=row['intent']['events'];h,w=sheet.shape[:2]
    relation=row['intent']['relation'];pace=row['reading']['pace']
    center=.5*w;y=.514*h
    def ease(u):
        u=min(max(0,u),1);return u*u*(3-2*u)
    def blend(a,b,u):return tuple(int(x+(y-x)*u) for x,y in zip(a,b))
    def line(x,y,X,Y,c,width=3):cv2.line(sheet,(round(x),round(y)),(round(X),round(Y)),c,width,cv2.LINE_AA)
    p=ease((t-events[1]['begin_ms'])*pace/385)
    for i,e in enumerate(events):
        if t<e['begin_ms']:continue
        progress=ease((t-e['begin_ms'])*pace/320)
        cx=(.5-.264*p)*w if not i else (.79-.026*progress)*w
        cy=y+(1-progress)*.064*h
        c=accent if i else blend(accent,dim,p*.83)
        sub=blend(dark,c,progress)
        col=blend(dark,ink,progress)
        a=.187*w;b=.26*h
        line(cx-a*progress,cy-b,cx+a*progress,cy-b,sub,5)
        text(sheet,e['role'],cx,cy-b*.52,max(42,round(.062*h)),round(w*.34),sub)
        label=e['label'];lines=[label] if len(label)<=5 else [label[:(len(label)+1)//2],label[(len(label)+1)//2:]]
        for j,s in enumerate(lines):text(sheet,s,cx,cy+h*(.095+.133*(j-(len(lines)-1)/2)),round(.111*h),round(.38*w),col)
    if p>.58:
        u=ease((p-.58)/.42)
        if relation in ('switch','cause','growth'):
            edge=center+w*(u*.09-.045)
            line(center-.045*w,y,edge,y,accent,5)
            line(edge,y,edge-.014*w,y-.027*h,accent,4);line(edge,y,edge-.014*w,y+.027*h,accent,4)
        else:line(center+.012*w,y-u*h*.16,center-.012*w,y+u*h*.16,dim,4)
