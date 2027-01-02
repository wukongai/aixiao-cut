"""Parametric hand-offs. The same object state is evaluated at any requested frame."""
from math import sin,cos,pi,exp
from identity import options,palette
def clamp(t):return min(1.,max(0.,t))
def panel(d,row,s):
    if d.get('vertical'):
        from safearea import bottom
        if s['mode']=='off':return 66,386,848,704
        return 66,bottom(d,row)-525 if s['side']=='upper' else 200,848,505
    if s['mode']=='off':return 130,103,1660,694
    return 575 if s['side']=='left' else 94,103,1250,694
def move(x):
    x=clamp(x)
    return .5-.5*cos(pi*x)
def timeline(row,t):
    events=row['intent']['events'];speed=row['reading']['pace']
    idx=max([i for i,e in enumerate(events) if t>=e['begin_ms']] or [0])
    event=events[idx];start=event['begin_ms'];hit=event['reveal_ms']
    reach=hit+round(320/speed)
    p=clamp((t-start)/max(1,reach-start))
    q=move(p) if p>.18 else -.06*sin(pi*p/.18)+move(p)
    late=max(0,t-reach-40)*speed/1000
    recoil=sin(late*pi/.22)*exp(-late*9) if late<=.22 else 0
    return event,idx,q,recoil,t>=hit
def pose(op,u,prior):
    # two solid parts + the receiving body. Offsets are in object-space units.
    start={'delivered':.245,'inside':.245,'outside':-.245}.get(prior,0)
    end={'carry':.245,'cause':.245,'insert':.245,'remove':-.245}.get(op,0.)
    if op in ('carry','insert','cause') and start==0:start=-.245
    if op=='remove' and not start:start=.245
    gap=(.158 if prior=='apart' else 0)*(1-u)+(.158 if op=='separate' else 0)*u
    if op=='join' and prior!='apart':gap=.158*(1-u)
    return dict(x=start+(end-start)*u,y=-.106*sin(pi*clamp(u)) if abs(end-start)>.1 else 0,
                gap=gap,zoom=1+.48*u if op=='inspect' else 1.,path=(start,end))
def render(p,d,row,t,box):
    import cv2,numpy as np
    from portrait import text,put
    from screen import ivory
    from alternate import colour
    x0,y0,w,h=box
    pref=options(d,row);pair=palette(pref)
    accent=tuple(bytes.fromhex(pref['accent'][1:])[::-1]) if pref.get('accent') else colour(d,'accent',(191,224,79))
    dark=(45,34,21);ink=(245,249,246);dim=(178,169,148)
    if pair:dark=tuple(bytes.fromhex(pair[0][1:])[::-1]);accent=tuple(bytes.fromhex(pref.get('accent',pair[1])[1:])[::-1])
    if sum(dark)>550:ink=(50,46,27);dim=(105,95,76)
    sheet=np.full((h,w,3),dark,np.uint8)
    if row['intent'].get('diagram'):
        from plot import paint as diagram
        diagram(sheet,row,t,accent,ink,dim,dark)
        put(p,sheet,x0,y0)
        return
    if row['intent'].get('relation') and row['intent']['events'][0]['operation']=='argument':
        from argument import render as reason
        reason(sheet,row,t,accent,ink,dim,dark)
        put(p,sheet,x0,y0)
        return
    ev,i,u,k,arrived=timeline(row,t);op=ev['operation']
    if op in ('change','carry','cause') and ev.get('target') and len(row['intent']['events'])==1 and ev['object'] in row['text']:
        from transformation import paint
        paint(sheet,row,t,ev,ink,accent,dim,dark)
        put(p,sheet,x0,y0)
        return
    a=pose(op,u,ev['from_state'])
    path=op in ('carry','cause','insert','remove')
    base=min(w*.158,h*.29)
    # Camera follows the carrier part-way. The remaining relative motion stays visible.
    cam=.18*a['x']*w if path else 0
    cy=h*.465
    def pt(x,y=0):return (round(w*.5+w*x-cam),round(cy+h*y))
    def line(A,B,c,width=3):cv2.line(sheet,A,B,c,width,cv2.LINE_AA)
    def shape(cx,cy,ww,hh,c,edge=0):
        x,y=round(cx),round(cy);a,b=round(ww/2),round(hh/2)
        cut=min(round(ww*.09),round(hh*.15))
        pts=np.int32([(x-a+cut,y-b),(x+a-cut,y-b),(x+a,y-b+cut),(x+a,y+b-cut),(x+a-cut,y+b),(x-a+cut,y+b),(x-a,y+b-cut),(x-a,y-b+cut)])
        if edge:cv2.polylines(sheet,[pts],True,c,edge,cv2.LINE_AA)
        else:cv2.fillConvexPoly(sheet,pts,c,cv2.LINE_AA)
    progress=move(clamp((t-ev['reveal_ms']+1)/max(1,row['reading']['motion']*.44)))
    def component(x,y,q=1.,gap=0,marked=False):
        size=base*q;dist=gap*w
        for sign in [-1,1]:
            cx=x+sign*(size*.262+dist)
            shade=accent if sign<0 else tuple(round(v*.79) for v in accent)
            shape(cx,y+size*.067,size*.50,size*.9,tuple(int(c*.46) for c in shade))
            shape(cx,y,size*.50,size*.9,shade)
            if marked:
                cv2.circle(sheet,(round(cx),round(y)),round(size*.10),dark,-1,cv2.LINE_AA)
            else:
                for b in (-.15,0,.15):
                    line((round(cx-size*.121),round(y+size*b)),(round(cx+size*.121),round(y+size*b)),dark,max(2,round(size*.028)))
    if op=='collect':
        from parallel_items import paint
        paint(sheet,ev,arrived,u,accent,ink,dim,dark,shape,text,line)
        put(p,sheet,x0,y0)
        return
    tag={'cause':'因果','join':'组合','separate':'拆分','compare':'对照','inspect':'局部','insert':'装配','remove':'拆卸','carry':'传递','clone':'复制','change':'变化'}[op]
    text(sheet,tag+'示意',w*.19,h*.105,42,w*.35,dim)
    # The stage count is navigation only. Future results or names are never printed.
    items=row['intent']['events'];prev=items[max(0,i-1)]
    if len(items)>1:
        for n in range(min(len(items),8)):
            u0=w*.91-(min(8,len(items))-n-1)*32
            cv2.circle(sheet,(round(u0),round(h*.105)),8 if n==i else 5,accent if n<=i else dim,-1,cv2.LINE_AA)
    import assembly
    rig=assembly.state(d,row,t)
    if rig:
        assembly.draw(sheet,rig,accent,ink,dim,dark,shape,line,text)
    elif path:
        left,right=a['path'];sgn=1 if right>left else -1
        hub=.245;receiver=pt(hub)
        line(pt(-.245),pt(.245),dim,3)
        for j in range(1,7):
            x,y=pt(-.245+j*.07)
            line((x-5*sgn,y-6),(x+3*sgn,y),dim);line((x-5*sgn,y+6),(x+3*sgn,y),dim)
        radius=base*(1.50+.17*k)
        shape(*receiver,radius,radius*.94,accent if k else dim,6)
        cx,cy0=pt(a['x'],a['y'])
        component(cx,cy0,.88,0,op=='cause' and u>=1)
        if op in ('insert','remove'):
            shape(receiver[0],receiver[1]+base*.33,radius+6,base*.68,dark)
            shape(receiver[0],receiver[1]+base*.33,radius+6,base*.68,dim,5)
            line((receiver[0]-30,receiver[1]+round(base*.32)),(receiver[0]+30,receiver[1]+round(base*.32)),accent,8)
        if op=='cause':
            for turn in range(6):
                angle=turn*pi/3+1.5*max(0,u-.66)
                point=(int(receiver[0]+cos(angle)*radius*.61),int(receiver[1]+sin(angle)*radius*.61))
                cv2.circle(sheet,point,round(base*(.05+.05*k)),accent,-1,cv2.LINE_AA)
    elif op in ('compare','clone'):
        if op=='compare':
            for j,e in enumerate(items[max(0,i-1):i+1]):
                if t<e['reveal_ms']:continue
                dx=-.224 if i>0 and j==0 else .224*move(u) if i>0 else -.224
                x,y=pt(dx)
                shape(x,y,w*.405,base*1.33,accent if e==ev else dim,5)
                text(sheet,e['object'],x,y,61,w*.37,ink)
        else:
            component(*pt(-.195*clamp(u)),1)
            if u>0:component(*pt(.195*u),max(.18,clamp(u)))
    else:
        x,y=pt(a['x'],a['y'])
        if op=='separate':
            blade=clamp(u*2.2)
            line((x,round(y-base*.84)),(x,round(y+base*(1.44*blade-.84))),dim,5)
        if op=='change':
            component(x,y,1.14-.34*sin(pi*u),a['gap'],u>.58)
            if u<1:
                ix=round(x+base*(u-.5));line((ix,round(y-base*.63)),(ix,round(y+base*.63)),ink,5)
        else:
            component(x,y,a['zoom']*(1+.08*k),a['gap'])
            if op=='inspect':cv2.circle(sheet,(x+round(base*.22),y),round(base*.55),ink,5,cv2.LINE_AA)
    if arrived:
        label=ev['label']
        if op!='compare':
            text(sheet,label,w/2,h*.825,round(min(78,h*.139)),w*.89,ink,progress)
        elif i:text(sheet,'并列比较',w/2,h*.825,47,w*.8,dim,progress)
    elif i and op!='compare':
        text(sheet,prev['label'],w/2,h*.825,55,w*.87,dim)
    put(p,sheet,x0,y0)
