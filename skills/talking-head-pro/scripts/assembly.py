"""A reusable two-part assembly rig. Events are constraints on parts, not slides or canned shot order."""
from math import sin,pi
def state(d,row,t):
    from choreography import timeline
    rows=d['shots'];chain=[row];first=row
    while first['intent'].get('handoff') and len(chain)<12:
        link=first['intent']['handoff']
        r=next((s for s in reversed(rows) if s['id']==link),None)
        if not r or r in chain or r['graphic']!='kinetic' or r['chapter']!=first['chapter']:break
        chain.insert(0,r);first=r
    lines=[(s,e) for s in chain for e in s['intent']['events'] if 'begin_ms' in e]
    if not lines:return
    shell=next((e for s,e in lines if e['operation'] in ('separate','join')),None)
    if not shell:return
    # Attach a movable secondary part only while a cavity is open; never infer new steps.
    primary=shell['id'];gap=1. if shell['operation']=='join' else 0.
    actor=None;position=0.;shift=0.;contact=0.;name=None;active=None
    for s,e in lines:
        op=e['operation']
        if e['begin_ms']>t:break
        current,_,u,bump,revealed=timeline(s,t)
        if current is not e:u,bump,revealed=1.,0.,True
        if op in ('join','separate') and e['id']==primary:
            if revealed:name=e['object']
            gap=gap*(1-u)+(1 if op=='separate' else 0)*u
        elif op=='insert' and gap>.85 and e['id']!=primary:
            actor=e['id'];position=u
        elif op=='remove' and e['id']==actor:position=1-u
        elif op in ('cause','carry') and actor and e['id'] in (actor,primary) and position>.9:
            shift+=.12*u
        else:return
        active=e;contact=bump
    if active is None and row is not first:return
    return dict(gap=gap,part=position if actor else None,shift=shift,pulse=contact,name=name)
def draw(sheet,v,accent,ink,dim,dark,shape,line,text):
    import cv2
    h,w=sheet.shape[:2];u=v['part'];gap=v['gap'];delta=v['shift']
    size=min(w*.255,h*.442);x=w*(.5+min(.13,delta*.6));y=h*.495
    def point(dx,dy):return round(x+dx*size),round(y+dy*size)
    def disk(dx,dy,rr,color,thick=-1):
        cv2.circle(sheet,point(dx,dy),max(1,round(rr*size)),color,thick,cv2.LINE_AA)
    # Guide rail and opposing jaw travel are measured in the same coordinate system.
    for sign in (-1,1):
        line(point(.08*sign,.36),point(1.18*sign,.36),dim,2)
        for n in range(13):
            a=sign*(.12+n*.085);line(point(a,.36),point(a,.37+(.033 if n%3==0 else 0)),dim,2)
    for sign in (-1,1):
        dx=sign*(.295+gap*.40)
        shape(*point(dx,.045),.56*size,.54*size,tuple(int(c*.55) for c in dim))
        shape(*point(dx,0),.56*size,.54*size,ink)
        for dy in [-.166,.166]:
            disk(dx+sign*.166,dy,.044,dark);disk(dx+sign*.166,dy,.018,dim)
        for b in range(3):
            line(point(dx+sign*(-.17+b*.06),-.13),point(dx+sign*(-.17+b*.06),.13),dim,4)
    if u is not None:
        dy=-(1-u)*.49
        shape(*point(0,dy),size*.31,size*.67,accent)
        shape(*point(0,dy-.215),size*.16,size*.042,dark)
        line(point(-.062,dy+.15),point(.062,dy+.15),dark,3)
        for sign in (-1,1):
            dx=sign*(.295+gap*.4)
            if gap<.35:
                shape(*point(dx-sign*.175,.015),.15*size,.25*size,ink)
    if v['pulse']:
        for sign in (-1,1):
            for a in (-.15,0,.15):
                x0=sign*(.63+.4*gap)
                line(point(x0,a),point(x0+sign*.23*v['pulse'],a*1.22),accent,5)
    if v['name']:text(sheet,v['name'],w*.77,h*.225,round(min(h*.07,45)),w*.3,ink)
