"""Motion drawing for a typed, speech-indexed relation. No file access, video-specific layout or timing."""
from math import sin, pi
def paint(p,row,t,accent,ink,dim,dark):
    from portrait import text
    import cv2
    h,w=p.shape[:2];meta=row['intent']['diagram'];kind=meta['kind'];ev=row['intent']['events']
    def blend(a,b,u):return tuple(int(x+(y-x)*u) for x,y in zip(a,b))
    def ease(u):
        u=min(max(0.,u),1.)
        return u*u*(3-2*u)
    def pos(x,y):return round(w*x),round(h*y)
    def line(x,y,X,Y,c,b=2):cv2.line(p,pos(x,y),pos(X,Y),c,b,cv2.LINE_AA)
    def dot(x,y,r,c,b=-1):cv2.circle(p,pos(x,y),max(1,round(r*h)),c,b,cv2.LINE_AA)
    def word(s,x,y,em,cap,c=ink):
        size=max(42,round(h*em))
        limit=max(2,int((w*cap-16)//43))
        if len(s)>limit and sum(1 if ord(l)>255 else .59 for l in s)>limit:
            split=(len(s)+1)//2
            for j,part in enumerate((s[:split],s[split:])):
                text(p,part,x*w,y*h+(j-.5)*min(size+4,.108*h),min(size,max(42,round(.094*h))),round(w*cap),c)
        else:text(p,s,x*w,y*h,size,round(w*cap),c)
    def u(i,span=385):return ease((t-ev[i]['begin_ms'])*row['reading']['pace']/span)
    def number(n):return format(n,'.12g')
    grid=blend(dark,dim,.16);wash=blend(dark,accent,.08)
    def tag(s,x,y,cap,progress):
        if not progress:return
        col=blend(dark,accent,progress)
        line(x-cap/2*progress,y-.059,x+cap/2*progress,y-.059,col,3)
        word(s,x,y+.012,.063,cap,col)
    title={'pair':'并列对照','route':'传递路径','readout':'读数','sum':'合计','parallel':'同口径对照'}[kind]
    line(.052,.13,.946,.13,grid);line(.052,.13,.122,.13,accent,5)
    word(title,.222,.067,.060,.352,dim)
    if kind=='route':
        sign=-1 if meta.get('reverse') else 1
        a=.5-.305*sign;b=1-a
        v=u(2,535);hot=blend(dim,accent,v)
        for i,x in [(0,a),(2,b)]:
            active=u(i,210)
            c=blend(grid,accent if i==0 else hot,active)
            dot(x,.548,.135,wash);dot(x,.548,.135,c,4)
            dot(x,.548,.099,c,3);dot(x,.548,.048,c)
            if active:word(ev[i]['label'],x,.824-.025*active,.087,.357,blend(dark,ink,active))
        line(a+.135*sign,.548,b-.135*sign,.548,grid,4)
        if u(1)>0:
            word(ev[1]['role'],.5,.27,.065,.277,dim)
            word(ev[1]['label'],.5,.386,.093,.34,blend(dark,accent,u(1)))
            edge=b-.126*sign;start=a+.126*sign;end=start+(edge-start)*v
            line(start,.548,end,.548,accent,6)
            dot(end,.548,.021,accent)
            if v>.6:
                line(end,.548,end-.022*sign,.510,accent,5)
                line(end,.548,end-.022*sign,.586,accent,5)
            if .6<v<1:dot(b,.548,.14+.056*ease((v-.6)/.4),blend(accent,dark,ease((v-.6)/.4)),5)
        return
    if kind=='sum':
        a,b=meta['base'];r=a/(a+b);v=u(0,540)
        for x,n in [(.249,a),(.751,b)]:
            word(number(n)+' '+meta['unit'],x,.31,.098,.34)
        word('+',.5,.31,.112,.1,accent)
        line(.102,.527,.102+.795*r-.008*(1-v),.527,accent,32)
        line(.102+.795*r+.008*(1-v),.527,.897,.527,blend(dim,accent,v),32)
        if v:word(number(meta['values'][0])+' '+meta['unit'],.5,.815-.058*v,.157,.76,blend(dark,accent,v))
        return
    if kind=='pair':
        v=u(1);x=.5-.237*v
        for i,cx in enumerate((x,.737)):
            z=u(i)
            if not z:continue
            tag(ev[i]['role'],cx,.339,.291,z)
            name=ev[i]['label'];middle=(len(name)+1)//2
            lines=[name[:middle],name[middle:]] if len(name)>6 else [name]
            for j,part in enumerate(lines):
                word(part,cx,.602+.148*(j-(len(lines)-1)/2)+.05*(1-z),.12,.387,blend(dark,ink,z))
        if v:line(.5,.525-v*.206,.5,.525+v*.206,grid,4)
        return
    unit=meta['unit'];values=meta.get('base',[])+meta['values']
    if len(values)==1:
        v=u(0,490)
        if not v:return
        if ev[0]['role']!='读数':tag(ev[0]['role'],.5,.272,.282,v)
        word(number(values[0])+' '+unit,.5,.532+(1-v)*.07,.211,.815,blend(dark,ink,v))
        if unit=='%':
            line(.113,.765,.887,.765,grid,21)
            line(.113,.765,.113+.774*v*values[0]/100,.765,accent,21)
        else:
            line(.5-.154*v,.737,.5+.154*v,.737,accent,7)
        return
    limit=100 if unit=='%' else max(values)
    for i,val in enumerate(values):
        prior=kind=='parallel' and i==0;v=1 if prior else u(0 if kind=='parallel' else i,530)
        y=.358+.341*i
        if not v:continue
        label=meta['first'] if prior else ev[0 if kind=='parallel' else i]['role']
        c=accent if i else blend(ink,accent,.29)
        word(label,.235,y,.075,.406,blend(dark,ink,v))
        word(number(val)+' '+unit,.743,y,.119,.39,blend(dark,c,v))
        line(.075,y+.128,.925,y+.128,grid,22)
        line(.075,y+.128,.075+.85*v*val/limit,y+.128,c,22)
