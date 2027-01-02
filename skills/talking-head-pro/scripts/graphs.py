"""Animated graph, time-series and bottleneck diagrams share the module drawing surface."""
from math import sin,cos,pi,hypot,ceil,floor
from studio import clamp,ease,mix
def network(c,d):
    nodes={n['id']:n for n in c['nodes']};ratio=d.w/d.h
    def path(a,b,curve,s):
        x=a['x']+(b['x']-a['x'])*s;y=a['y']+(b['y']-a['y'])*s
        return x-curve*sin(pi*s)*(b['y']-a['y'])/ratio,y+curve*sin(pi*s)*(b['x']-a['x'])*ratio
    for i,e in enumerate(c['edges']):
        if i>=c.get('show',len(c['edges'])):continue
        u=ease((c['_time']-e.get('delay',i*210))/560)
        if not u:continue
        a=nodes[e['a']];b=nodes[e['b']];curve=e.get('bend',0)
        col=e.get('color','hi' if i%2==0 else 'cool')
        pts=[path(a,b,curve,t*u/44) for t in range(45)]
        d.line(pts,col,3)
        v=.7*u;x,y=path(a,b,curve,v);xx,yy=path(a,b,curve,v-.04)
        dx=(x-xx)*d.w;dy=(y-yy)*d.h;mag=max(.01,hypot(dx,dy))
        dx=dx/mag;dy=dy/mag
        ox,oy=d.xy(x,y)
        d.d.polygon([(ox+dx*9*d.u,oy+dy*9*d.u),(ox+(-dx*8+dy*8)*d.u,oy+(-dy*8-dx*8)*d.u),(ox+(-dx*8-dy*8)*d.u,oy+(-dy*8+dx*8)*d.u)],fill=d.color(col))
        z=(c['_time']/1620+i*.36)%1
        if z<u:d.dot(*path(a,b,curve,z),6,col)
        if u>.7:
            mx,my=path(a,b,curve,.5);my+=e.get('dy',-.09)
            d.center(mx,my,e.get('label'),20,col,.34,True)
    for i,n in enumerate(nodes.values()):
        if n.get('delay',0)>c['_time']:continue
        x=n['x'];y=n['y'];sel=i==c.get('active');w=n.get('w',.19)
        d.rect(x-w/2,y-.108,w,.216,'hi' if sel else 'tile',9)
        d.rect(x-w/2,y-.108,w,.216,'hi' if sel else 'faint',9,True)
        d.center(x,y,n['label'],25,'black' if sel else 'ink',w*.89,True)
def series(c,d):
    n=len(c['x']);lines=c['series'];u=ease(c['_time']/900)
    lower,upper=c.get('range',[min([0]+[min(p['y']) for p in lines]),max([0]+[max(p['y']) for p in lines])])
    if lower>=upper:raise ValueError('纵轴范围不足')
    a,b=c.get('window',[0,n-1]);aa,bb=c.get('initial',[a,b])
    if not (0<=a<b<n and 0<=aa<bb<n):raise ValueError('横轴窗口越界')
    m=ease(c['_age']/690)
    a=aa+(a-aa)*m;b=bb+(b-bb)*m
    x=lambda i:.075+.85*(i-a)/(b-a)
    y=lambda z:.83-.60*(z-lower)/(upper-lower)
    if 'band' in c:
        L=max(a,c['band'][0]);R=min(b,c['band'][1])
        if R>L:d.rect(x(L),.17,x(R)-x(L),.66,'tile')
    for i in range(4):
        v=lower+i*(upper-lower)/3;d.line([(.075,y(v)),(.925,y(v))],'faint',1)
        d.txt(.055,y(v),f'{v:g}',16,'soft','right',.055,False,True)
    for j,r in enumerate(lines):
        color=r.get('color',['hi','cool','hot'][j%3])
        if 'active'in c and j!=c['active']:color='soft'
        d.txt(.08+j*.24,.055,r['label'],20,color,'left',.222,True)
        ys=r['y']
        if min(ys)<lower or max(ys)>upper:raise ValueError('坐标轴截断数据')
        for i in range(n-1):
            left=max(a,i);right=min(b,i+1,(n-1)*u if c.get('draw',True) else n-1)
            if left>=right:continue
            pos=lambda v:(x(v),y(ys[i]+(ys[i+1]-ys[i])*(v-i)))
            d.line([pos(left),pos(right)],color,4)
            if left==i:d.dot(*pos(left),4,color)
            if right==i+1:d.dot(*pos(right),5,color)
    d.txt(.98,.055,c['unit'],18,'soft','right',.2)
    for i in range(ceil(a),floor(b)+1):
        if i%max(1,ceil((b-a+1)/8))==0:d.center(x(i),.93,c['x'][i],18,'soft',.12)
    if 'mark'in c and a<=c['mark']<=b:
        j=c['mark'];d.line([(x(j),.19),(x(j),.83)],'hi',2)
        d.center(max(.18,min(.82,x(j))),.148,c.get('note'),17,'hi',.34,True)
def line(c,d):
    q=c['case'];stages=q['stages'];n=len(stages);maxq=q['max']
    count=c.get('show',n);reveal=c.get('reveal',True);age=c['_age']
    y=.49
    for i in range(n+1):
        xx=.025 if i==0 else (i-.5)/n+.174
        xx2=.975 if i==n else (i+.5)/n-.174
        if xx2<=xx:continue
        d.line([(xx,y),(xx2,y)],'faint',5)
        if i<count+1:
            for j in range(3):
                f=(c['_time']/1450+j/3)%1
                d.dot(xx+(xx2-xx)*f,y,5,'cool' if i==n else 'hi')
    for i,row in enumerate(stages):
        x=(i+.5)/n;w=min(.351,.87/n);x0=x-w*.5
        if i>=count:
            d.rect(x0,.12,w,.73,'hi' if i==c.get('active') else 'faint',16,True)
            d.txt(x0+w*.09,.243,str(i+1).zfill(2)+'    '+row['name'],26,'ink','left',w*.84,True)
            d.center(x,.56,'?',65,'soft',w*.8,True)
            continue
        a=c.get('active',-1)==i
        hi='hi' if a else 'cool'
        d.rect(x0,.12,w,.73,'tile',16)
        if a:d.rect(x0,.12,w,.73,hi,16,True)
        d.txt(x0+w*.09,.243,str(i+1).zfill(2)+'    '+row['name'],26,'ink','left',w*.84,True)
        d.txt(x0+w*.09,.461,str(row['capacity']),78,hi,'left',w*.52,True,True)
        d.txt(x0+w*.91,.49,'上限 / '+q['unit'],19,'soft','right',w*.38)
        d.rect(x0+w*.09,.648,w*.82,.024,'faint',3)
        v=row['capacity']/maxq
        d.rect(x0+w*.09,.648,w*.82*v*ease((c['_time']-i*100)/500),.024,hi,3)
        if reveal:
            what=('等待 '+str(row['wait']) if row['wait'] else '通过 '+str(row['actual']))+' '+q['unit']
            d.txt(x0+w*.09,.755,what,21,'hot' if row['wait'] else 'ink','left',w*.82,True)
    if c.get('note'):d.center(.5,.977,c['note'],23,'soft',.92)
def queue(c,d):
    q=c['case'];rows=q['stages'];step=c['step']
    total=q['demand']//step
    if not 1<=total<=120:raise ValueError('更换图标数量单位')
    groups=[(row['waiting'],row['wait']//step) for row in rows]+[('已完成',q['output']//step)]
    n=len(groups);colors=['hi','hot','soft','hi','cool'];s=0
    for i,(lab,m) in enumerate(groups):
        x=(i+.5)/n;w=.93/n;col=colors[i] if i<n-1 else 'cool'
        d.rect(x-w/2,.055,w,.874,'tile',14)
        d.center(x,.19,lab,22,'ink',w*.91,True)
        if not c.get('reveal',True):
            d.center(x,.50,'?',58,'soft',w*.86,True)
            continue
        d.center(x,.424,m*step,66,col if m else 'faint',w*.86,True,True)
        cols=max(2,min(10,ceil(total/2)));ny=ceil(total/cols)
        rad=min(9,d.w*w*.77/cols/2.7/d.u,d.h*.245/ny/2.6/d.u)
        for j in range(m):
            u=ease((c['_age']-(s+j)*min(65,650/total))/420)
            if u:
                xx=x+w*.78*((j%cols+.5)/cols-.5)
                yy=.665+.198*(j//cols)/max(1,ny-1)
                d.dot(xx-.07*(1-u),yy,rad*u,col)
        s+=m
    d.center(.5,.988,'每个圆点代表 '+str(step)+' '+q['unit'],16,'soft',1)
