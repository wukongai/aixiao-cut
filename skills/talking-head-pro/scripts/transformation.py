"""A common trajectory for changes of representation. No product icon or fake interface."""
def paint(sheet,row,t,ev,ink,accent,dim,dark):
    import cv2,numpy as np,math
    from portrait import text
    h,w=sheet.shape[:2]
    def ease(q):
        u=min(1.,max(0.,q));return u*u*(3-2*u)
    def mix(a,b,f):return tuple(int(i+(j-i)*f) for i,j in zip(a,b))
    a,b=ev['begin_ms'],ev['reveal_ms']
    phase=ease((t-a)/max(140,b-a))
    end=ease((t-b)*row['reading']['pace']/325)
    u=ease((t-row['start'])/210)
    def pt(x,y):return int(x*w),int(y*h)
    def stroke(x,y,X,Y,c,th=4):cv2.line(sheet,pt(x,y),pt(X,Y),c,th,cv2.LINE_AA)
    def word(s,x,y,sz,c,cap,alpha=1):
        text(sheet,s,w*x,h*y,max(42,round(h*sz)),round(w*cap),c,alpha)
    def tag(label,x,c,alpha):
        is_east=not label.isascii()
        lines=[label] if len(label)<7 or not is_east else [label[:(len(label)+1)//2],label[(len(label)+1)//2:]]
        # Keep mixed alphabet tokens together.
        if any(ord(v)<128 and v.isalnum() for v in label):
            from screen import face
            if face(42).getlength(label)<.385*w-12:lines=[label]
            else:lines=[label[:(len(label)+1)//2],label[(len(label)+1)//2:]]
        for j,line in enumerate(lines):word(line,x,.75+.099*j,.093,c,.385,alpha)
    source=.22;target=.78
    live=mix(accent,dim,end*.75);pane=mix(dark,ink,.075)
    # One payload unfolds and regroups. The result is silent until its spoken anchor.
    cv2.rectangle(sheet,pt(.057,.156),pt(.384,.873),pane,-1)
    cv2.rectangle(sheet,pt(.616,.156),pt(.943,.873),mix(pane,accent,end*.085),-1)
    stroke(.383,.433,.615,.433,dim,2)
    if t>=a:
        word(ev['verb'],.5,.29,.061,ink,.206)
        stroke(.383,.433,.383+.23*phase,.433,accent,5)
    tag(ev['object'],source,ink,u)
    if end:tag(ev['target'],target,accent,end)
    for j in range(5):
        shift=j*.052
        q=ease((phase-shift)/.79)
        cx=source+q*(target-source);y=.315+.056*j-.09*math.sin(q*math.pi)
        span=.093-.023*(j%2)
        stroke(source-span,.315+.056*j,source+span,.315+.056*j,mix(live,pane,q*.73),9)
        if q>0:
            radius=span*(1-q)+.015*q
            stroke(cx-radius,y,cx+radius,y,mix(ink,accent,q),10)
            if q>.97:
                length=.088*end
                stroke(target-length,y,target+length,y,accent,9)
    if end:
        stroke(.57,.401,.593,.433,accent)
        stroke(.57,.465,.593,.433,accent)
