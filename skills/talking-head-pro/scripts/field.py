"""Parametric field simulation. Positions in metres, perspective projection and ballistic flight."""
from screen import *
def play(pic,r,ms,x,w,q):
    f=r['figure'];typ=f['pass_type'];arc=typ=='pass';flank=typ=='flank'
    label='跑位示意' if flank else '进攻示意'
    if re.search('如果|假如|要是|假设|取消|让.{0,10}消失',r['text']):label='假设推演'
    title(pic,label,x,153,58,ivory,w*.48,1,'left')
    value=scroll((ms-(r['show'][0] or r['start']))/300)
    title(pic,r['words'][0],x+w,147,83,gold,w*.42,value,'right')
    anchor=clamp(((r['show'][0] or r['start'])-r['start'])/max(1,r['stop']-r['start']))
    # Eye height and focal length are keyed to the spoken action. Keep the chalk lines inside the box.
    t=clamp((q-min(.54,max(.08,anchor-.16)))/max(.33,.91-min(.54,max(.08,anchor-.16))))
    def project(X,Y,Z=0):
        perspective=1/(1.26-.00382*Y)
        return (x+w*.5+(X-52.5-1.6*(q-.5))*w/115*perspective,260+(Y*8.48-12.4*Z)*perspective)
    def line(a,b,col=(184,203,148),s=3):rule(pic,*project(*a),*project(*b),col,s)
    def rect(x0,y0,xd,yd,c):
        pts=[project(x0,y0),project(x0+xd,y0),project(x0+xd,y0+yd),project(x0,y0+yd)]
        cv2.fillConvexPoly(pic,np.int32(pts),c,cv2.LINE_AA)
    def box(a,b,c,d):
        for i,j in [((a,b),(c,b)),((c,b),(c,d)),((c,d),(a,d)),((a,d),(a,b))]:line(i,j)
    for i in range(10):rect(10.5*i,0,10.5,68,(74,104,17) if i%2 else (65,93,17))
    box(0,0,105,68);line((52.5,0),(52.5,68))
    for i in range(60):
        pt=lambda u:(52.5+9.15*math.cos(u*math.pi/30),34+9.15*math.sin(u*math.pi/30))
        line(pt(i),pt(i+1))
    for ax,sign in [(0,1),(105,-1)]:
        box(ax,13.84,ax+sign*16.5,54.16);box(ax,24.84,ax+sign*5.5,43.16)
        for y in (30.34,37.66):line((ax,y),(ax,y,2.44),ivory,5)
        line((ax,30.34,2.44),(ax,37.66,2.44),ivory,6)
        dot(pic,*project(ax+sign*11,34),5,ivory)
    runner=ease(t)
    def player(xx,yy,m,active=False):
        px,py=project(xx,yy);rad=round(16+yy*.087)
        cv2.ellipse(pic,(round(px+7),round(py+13)),(rad+6,10),0,0,360,(36,55,13),-1,cv2.LINE_AA)
        dot(pic,px,py,rad+4,ivory);dot(pic,px,py,rad,m)
        if active:dot(pic,px,py,rad+10,gold,3)
    home=(245,121,42);away=(75,55,245)
    if '红队' in r['text'] and '蓝队' not in r['text']:home,away=away,(22,188,229)
    if '黄队' in r['text'] and '红队' not in r['text']:away=(22,188,229)
    for xx,yy in [(42,24),(56,54),(73,16),(63,29),(83,49)]:player(xx+3*runner,yy,away)
    for xx,yy in [(28,36),(41,45),(50,15)]:player(xx+4*runner,yy,home)
    player(101-5*runner if not f['score'] else 101,34+(3 if f['score'] else -1)*runner,away)
    if flank:
        for y in (9,59):
            line((18,y),(80,y),gold,4)
            for j in (-1,1):line((80,y),(76,y+j*4),gold,4)
            player(18+60*runner,y,home,True)
        return
    origin,dest=((28,36),(75,22)) if arc else ((71,24),(105,32) if f['score'] else (96,33))
    player(*origin,home)
    player(58+runner*17 if arc else 75+runner*11,22 if arc else 24+runner*4,home,True)
    duration=2.34 if arc else .80
    def route(dt):
        u=dt/duration
        return (origin[0]+(dest[0]-origin[0])*u,origin[1]+(dest[1]-origin[1])*u,.22+4.905*dt*(duration-dt))
    for i in range(1,round(45*t)+1):
        line(route(duration*(i-1)/45),route(duration*i/45),gold,4)
    ball=route(t*duration);bx,by=project(*ball)
    dot(pic,*project(*ball[:2]),10,(32,55,15))
    dot(pic,bx,by,14,ink);dot(pic,bx,by,11,snow);dot(pic,bx+3*math.sin(22*t),by-4,4,ink)
