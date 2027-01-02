"""Draw native-resolution motion typography and analytical figures from typed relationships."""
from screen import title,rule,fill,dot,paragraph,overlay,clamp,scroll,ease,ivory,ink,snow,ice,gold,cv2,np
import math,bisect,re
mint=(177,242,117);muted=(178,187,166);slate=(75,79,57);panel=(42,43,24)
colors=[(255,157,64),(108,99,251),(144,223,42),(57,206,255),(248,145,199),(200,196,121)]
def swatch(word,i):
    return next((col for name,col in zip('蓝红绿黄紫灰',colors) if word.startswith(name)),colors[i%len(colors)])
def team_mark(pic,x,y,c,scale=1):
    v=np.array([(-32,-30),(0,-37),(32,-30),(29,10),(21,22),(0,36),(-21,22),(-29,10)],np.float32)
    def shape(s,color):
        pts=np.int32(v*s*scale+(x,y));cv2.fillConvexPoly(pic,pts,color,cv2.LINE_AA)
    shape(1,c);shape(.78,panel);shape(.6,c)
    rule(pic,x-10*scale,y-13*scale,x+11*scale,y+6*scale,panel,max(2,int(6*scale)))
def labelpic(p,text,x,y,c=mint,w=620):
    fill(p,x,y-21,9,42,c);title(p,text,x+29,y,52,ivory,w,1,'left')
def at(r,i,ms,d=380):
    if i<(r.get('figure') or {}).get('held',0):return 1
    seq=r['show'];v=seq[i] if i<len(seq) else r['start']
    if v is None:return 0
    if r.get('reading'):
        pace=r['reading']['pace'] if r['graphic'] in ('share','trend','balance') else 1
        return scroll((ms-v)*pace/d)
    return scroll((ms-v+28)/max(100,min(d,(r['stop']-v)*.56)))
def clock(t):return '%02d:%02d'%((t//60)%24,t%60)
def ledger(p,r,ms,x,w,q):
    f=r['figure'];flags=f['events'];i=bisect.bisect_right(r['triggers'],ms)-1
    event=flags[i] if i>=0 else None;before=event['before'] if event else f['previous'];after=event['after'] if event else before
    u=at(r,i,ms,580) if event else 1;hot=gold if f['hypothesis'] else mint
    title(p,'假设推演' if f['hypothesis'] else '小组积分',x,160,77,hot,w*.42,1,'left',2)
    if event:
        s=event['a']+'  '+str(event['x'])+' : '+str(event['y'])+'  '+event['b']
        title(p,s,x+w,158,70,ivory,w*.59,u,'right',2)
    else:
        title(p,'积分  /  净胜球  /  进球数',x+w,158,44,muted,w*.57,1,'right')
    rule(p,x,232,x+w,232,slate,3)
    ab=[.058,.278,.52,.716,.903];heads=['名次','球队','积分','净胜球','进球数']
    for s,ratio in zip(heads,ab):title(p,s,x+ratio*w,284,45,hot if f['focus']==s else muted,166)
    h=min(125,505/len(after))
    for offset,obj in enumerate(after):
        j=next(k for k,row in enumerate(before) if row['name']==obj['name'])
        y=335+(u*offset+(1-u)*j+.5)*h
        cx=x+ab[1]*w;c=swatch(obj['name'],j)
        # A lane curves slightly forward through a pass; fade labels during crossings.
        alpha=1-.90*(math.sin(math.pi*u)**3) if j!=offset else 1
        fill(p,x,y-h*.455,w,h*.91,panel,.96*alpha)
        fill(p,x,y-h*.455,10,h*.91,c,alpha)
        v=obj if u>.48 else before[j];siz=min(68,int(h*.60))
        title(p,str(v['rank'])+('=' if v['tie'] else ''),x+w*ab[0],y,siz-5,muted,118,alpha)
        if alpha>.66:team_mark(p,cx-115,y,c,h*.0074)
        title(p,obj['name'],cx+17,y,siz,ivory,w*.192,alpha)
        for ix,key in enumerate(['points','diff','gf']):
            altered=before[j][key]!=obj[key] and u>.4
            col=hot if altered or f['focus']==heads[2+ix] else ivory
            s=str(v[key]);s=('+'+s) if key=='diff' and v[key]>0 else s
            title(p,s,x+ab[2+ix]*w,y,siz+(4 if altered else 0),col,w*.15,alpha)
    cut=f['rules']['cut'];ty=335+h*cut
    if 0<cut<len(after):rule(p,x,ty,x+w,ty,hot,4)
def matrix(p,r,ms,x,w,q):
    f=r['figure'];n=f['n'];stage=f.get('stage')
    cx=x+.316*w;cy=502;radius=min(.25*w,294)
    coords=[(cx+radius*math.cos(i*math.tau/n-1.57),cy+radius*math.sin(i*math.tau/n-1.57)) for i in range(n)]
    pairs=[(i,j) for i in range(n) for j in range(i+1,n)];active=stage-1 if stage else None
    if stage:pairs=[z for z in pairs if z[0]==active]
    assert stage or len(pairs)==f['total']
    v=at(r,0,ms,1350)
    for idx,(i,j) in enumerate(pairs):
        a,b=coords[i],coords[j];u=clamp(q*1.2*len(pairs)-idx)
        if u:rule(p,*a,a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u,mint if stage or idx>=q*1.2*len(pairs)-8 else (118,123,60),4 if stage else 2)
    for i,(a,b) in enumerate(coords):
        dot(p,a,b,26,panel);dot(p,a,b,21,gold if i==active else slate if stage and i<active else mint);dot(p,a,b,9,ink)
    xx=x+.805*w
    title(p,'还要约的对手' if stage else '不同的配对',xx,276,58,ivory,w*.364)
    title(p,str(len(pairs)),xx,491+40*(1-v),199,gold,w*.365,v,'center',3)
    if stage:title(p,'第 '+str(stage)+' 支',xx,685,60,ivory,w*.325)
    else:title(p,f'{n} × {n-1} ÷ 2',xx,692,63,ivory,w*.365,v)
def slots(p,r,ms,x,w,q):
    f=r['figure'];n=f['n'];state=f['state'];v=at(r,0,ms)
    brief={'setup':'抽签','seed':'固定第一个位置','free':'可选位置','exclude':'避开首轮对手','opposite':'分到另一个半区'}[state]
    labelpic(p,brief,x,179)
    half=n//2;cols=min(4,half);rows=math.ceil(half/cols);step=(w*.45)/cols;ht=min(204,488/rows)
    for k in range(n):
        m=k%half;col=m%cols;row=m//cols;lx=x+w*(.01 if k<half else .54)+col*step
        y=537+(row-(rows-1)/2)*ht
        on=(state in ('free','seed') and k>0) or (state=='exclude' and k>1) or (state=='opposite' and k>=half)
        forbidden=state=='exclude' and k==1
        c=gold if k==0 and state!='setup' else mint if on else colors[1] if forbidden else slate
        u=scroll(q*n*1.6-k) if state=='setup' else 1
        fill(p,lx+5,y-ht*.405,step-22,ht*.81,panel,u)
        fill(p,lx,y-ht*.405,step-22,9,c,u*v)
        if forbidden and v:
            for sign in (-1,1):rule(p,lx+step*.45-25,y-25*sign,lx+step*.45+25,y+25*sign,c,8)
        else:title(p,str(k+1).zfill(2),lx+step*.5-10,y,66,c if state!='setup' and v else muted,step-28,u)
    rule(p,x+w*.5,263,x+w*.5,824,muted,3)
    if state in ('free','opposite','setup'):
        title(p,str({'free':n-1,'opposite':half,'setup':n}[state])+' 个位置',x+w,171,73,gold,w*.43,v,'right')
def bracket(p,r,ms,x,w,q):
    nodes=r['figure']['nodes'];step=(w-150)/max(1,len(nodes)-1);coords=[]
    for i,count in enumerate(nodes):
        xx=x+75+i*step;u=at(r,i,ms,545)
        title(p,str(count)+' 场',xx,170,64,mint if i<len(nodes)-1 else gold,223,u)
        col=[]
        for j in range(count):
            y=250+590*(j+.5)/count;col.append((xx,y))
            if i:
                for x0,y0 in coords[2*j:2*j+2]:
                    xc=(x0+xx)/2
                    for a,b,c,d in [(x0,y0,xc,y0),(xc,y0,xc,y),(xc,y,xx,y)]:
                        rule(p,a,b,c,d,slate,4)
                        if u:rule(p,a,b,a+(c-a)*u,b+(d-b)*u,mint if i!=len(nodes)-1 else gold,5)
            dot(p,xx,y,16 if count>8 else 23,panel)
            dot(p,xx,y,(12 if count>8 else 18)*u,mint if i<len(nodes)-1 else gold)
        coords=col
def schedule(p,r,ms,x,w,q):
    f=r['figure'];plan=f['plan'];n=plan['lanes'];lo=plan['start'];hi=plan['finish'];gap=plan['gap']
    labelpic(p,'场次与休息' if gap else '场地占用',x,158,ice)
    marker=f['previous'];now=marker
    for j,t in enumerate(f['markers']):
        if ms<r['triggers'][j]:break
        target=t['value'];now=marker+(target-marker)*at(r,j,ms,670);marker=target
    title(p,'轮间休息 '+str(gap)+' 分钟' if gap else '连续进行',x+w,158,57,gold,w*.52,1,'right')
    st=x+148;end=x+w-62;l=hi-lo;pos=lambda tm:st+(end-st)*(tm-lo)/l
    count=math.ceil(l/plan['length']);delta=max(1,math.ceil(count/7))
    h=min(205,447/n);top=530-n*h/2
    for j in range(n):
        y=top+j*h;title(p,chr(j+65)+' 场',x+58,y+h/2,50,ivory,143)
        fill(p,st,y+6,end-st,h-13,panel,.95)
    for j in range(count+1):
        xx=pos(lo+j*plan['length']);rule(p,xx,top-12,xx,top+n*h+12,slate,2)
        if j%delta==0 and (j==0 or lo+j*plan['length']<=max([f['previous']]+[v['value'] for i,v in enumerate(f['markers']) if ms>=r['triggers'][i]])):
            title(p,clock(lo+j*plan['length']),xx,top-54,41,muted,144)
    for e in plan['events']:
        a,b=pos(e['start']),pos(min(e['end'],now));ww=b-a-8
        if ww<4:continue
        rest=e['kind']=='wait';y=top+e['lane']*h if not rest else top
        ht=h if not rest else h*n;accent=gold if rest else [mint,ice,colors[0],colors[4],ivory][e['stage']%5]
        fill(p,a+4,y+10,ww,ht-20,accent,.15 if rest else .45)
        fill(p,a+4,y+10,ww,8,accent)
        s='休息' if rest else str(e['stage']+1)+' 轮'
        if ww>=133:title(p,s,a+4+ww/2,y+ht/2,46 if rest else 48,ivory,ww-8)
    head=pos(now)
    rule(p,head,top-7,head,top+n*h+19,gold,5);dot(p,head,top+n*h+19,9,gold)
    title(p,clock(round(now)),head,top+n*h+82,60,gold,194)
def allocation(p,r,ms,x,w,q):
    f=r['figure'];v=at(r,0,ms,900);total=f['total']
    for j,(count,lab) in enumerate(zip(f['parts'],['一方','另一方','未分出'])):
        cx=x+w*(j+.5)/3
        title(p,lab,cx,213,56,ivory,w*.30)
        for i in range(4):cv2.ellipse(p,(int(cx),691+i*3),(round(w*.137),50),0,0,360,slate,3,cv2.LINE_AA)
        title(p,str(count),cx,815,62,gold,w*.30,v)
        for i in range(count):
            u=ease(v*1.68-.6*i/max(1,count-1));xx=x+w*.5+u*(cx-x-w*.5);y=390+u*(286-i*min(36,270/total))-100*math.sin(math.pi*u)
            for k,col in enumerate(((32,110,184),(43,134,202),(54,159,233),gold)):
                cv2.ellipse(p,(round(xx),round(y-k*5)),(80,29),0,0,360,col,-1,cv2.LINE_AA)
            cv2.ellipse(p,(round(xx),round(y-15)),(63,20),0,0,360,(54,159,233),3,cv2.LINE_AA)
def misc(p,r,ms,x,w,q):
    f=r.get('figure') or {};op=r['graphic']
    if op=='groups':
        n=f['groups'];size=f['each'];v=at(r,0,ms,900)
        labelpic(p,'分组',x,171)
        for k in range(n):
            cx=x+(k+.5)*w/n
            title(p,chr(65+k),cx,328,94,gold,w/n-30,v)
            for i in range(size):
                y=433+(i+.5)*390/size;u=scroll(v*1.5-.50*(k*size+i)/(n*size))
                if u:dot(p,cx+(x+w/2-cx)*(1-u),y+28*(1-u),min(37,170/size)*u,mint)
    elif op in ('clockline','process','series','restore'):
        if op=='clockline':words=[v['word'] for v in f['times']]
        else:words=f['items'] if op=='process' else r['words']
        n=len(words);cw=w/n
        label={'series':'登场','restore':'回看第 %02d 章'%r.get('restore',{}).get('ch',1) if r.get('restore') else '回看','clockline':'时间','process':'顺序'}[op]
        labelpic(p,label,x,182)
        for i,s in enumerate(words):
            v=at(r,i,ms);a=1 if op=='restore' else v;cx=x+cw*(i+.5)
            cc=swatch(s,i);mark=cc if v else slate
            fill(p,cx-cw*.5+6,279,cw-13,508,panel,.96)
            fill(p,cx-cw*.5+6,279,(cw-13)*a,8,mark)
            if s.endswith('队'):
                team_mark(p,cx,445,cc if a else slate,2.5)
            else:title(p,'%02d'%(i+1),cx,413,89,mark,cw-20)
            paragraph(p,s,cx,653+18*(1-a),min(67,int((cw-32)/min(len(s),max(1,int((cw-32)/49))))),cw-25,gold if v else ivory,a,max(1,int((cw-32)/49)))
    elif op=='scale':
        nums=f['readings'];mx=max(k['value'] for k in nums)
        labelpic(p,'数量对照',x,170)
        for j,v in enumerate(nums):
            yy=275+540*(j+.5)/len(nums);u=at(r,j,ms,900)
            fill(p,x,yy-31,w-302,62,slate,.45)
            width=(w-302)*u*v['value']/mx
            if u:fill(p,x,yy-31,max(3,width),62,colors[j])
            title(p,str(v['value'])+' '+v['unit'],x+w,yy,64,ivory,290,u,'right')
def graphic(pic,r,ms,x,w,q):
    op=r['graphic']
    if op in ('network','balance','share','trend'):
        from analytical import draw
        return draw(pic,r,ms,x,w,q)
    if op=='pitch':
        from field import play
        play(pic,r,ms,x,w,q)
    else:
        fn={'ledger':ledger,'slots':slots,'bracket':bracket,'schedule':schedule,'allocation':allocation,'matrix':matrix}.get(op,misc)
        fn(pic,r,ms,x,w,q)
