"""Progressive proportional and relational diagrams. No improvised values or inferred rates."""
import math
from screen import *
from figures import at,mint,panel,slate,muted,labelpic,colors
def share(p,r,ms,x,w,q):
    nums=r['figure']['readings'];cx=x+w*.272;cy=506
    angle=-90;rad=245
    dot(p,cx,cy,rad,slate,64)
    for i,m in enumerate(nums):
        a=at(r,i,ms,740);n=m['value'];sweep=n*3.6
        if a:
            if sweep*a>.01:
                theta=np.linspace(angle,angle+sweep*a,max(3,1+round(sweep*a)))*math.pi/180
                dirs=np.stack((np.cos(theta),np.sin(theta)),axis=1)
                polygon=np.vstack((dirs*(rad+31),dirs[::-1]*(rad-31)))+[cx,cy]
                cv2.fillPoly(p,[np.rint(polygon).astype(np.int32)],colors[i],cv2.LINE_AA)
            u=angle*math.pi/180
            rule(p,cx+(rad-35)*math.cos(u),cy+(rad-35)*math.sin(u),cx+(rad+35)*math.cos(u),cy+(rad+35)*math.sin(u),panel,4)
            y=500+125*(i-(len(nums)-1)/2)
            fill(p,x+w*.536,y-24,12,48,colors[i],a)
            title(p,m['name'],x+w*.56,y,57,ivory,w*.281,a,'left')
            title(p,str(n)+'%',x+w,y,69,colors[i],w*.157,a,'right')
        angle+=sweep
    title(p,'占比',cx,cy,89,ivory,304)
def balance(p,r,ms,x,w,q):
    f=r['figure'];nums=f['readings'];unit=f['unit'];total=nums[0]['value'];remain=total;cursor=x;last=0
    title(p,'原有',x,202,60,muted,303,1,'left')
    title(p,str(total)+' '+unit,x+w,202,92,gold,w*.70,at(r,0,ms),'right')
    fill(p,x,355,w,142,slate)
    for j,m in enumerate(nums[1:],1):
        v=at(r,j,ms,580)
        if not v:break
        dx=w*m['value']/total
        fill(p,cursor,355,dx*v,142,colors[j]);cursor+=dx*v;last=j
        remain=m['remain']
    fill(p,cursor,355,x+w-cursor,142,mint,at(r,0,ms,680))
    for j,m in enumerate(nums[1:],1):
        v=at(r,j,ms);dx=w/(len(nums)-1);xx=x+dx*(j-.5)
        title(p,m['name']+' '+str(m['value']),xx,588,53,colors[j],dx-14,v)
    u=at(r,len(nums),ms)
    title(p,'剩余  '+str(remain)+' '+unit,x+w/2,770,91,ivory,w,u)
def trend(p,r,ms,x,w,q):
    f=r['figure'];nums=f['readings'];start=nums[0]['tick'];span=nums[-1]['tick']-start;high=max(1,max(i['value'] for i in nums))
    unit=f['unit'];labelpic(p,'单位  '+unit,x,149)
    for i in range(5):
        y=732-110*i;rule(p,x+57,y,x+w-57,y,slate,2)
    prev=None
    for j,m in enumerate(nums):
        a=at(r,j,ms,555);xx=x+100+(w-200)*(m['tick']-start)/span;yy=732-440*m['value']/high
        if not a:continue
        if prev and m['tick']==nums[j-1]['tick']+1:
            sx,sy=prev;rule(p,sx,sy,sx+(xx-sx)*a,sy+(yy-sy)*a,mint,8)
        elif prev and xx-prev[0]>280:
            title(p,'间隔',.5*(prev[0]+xx),516,43,muted,147,a)
        dot(p,xx,yy,20,ink);dot(p,xx,yy,12*a,gold)
        # Alternate close point labels, preserving true x distance.
        title(p,m['name'],xx,798+(j%2)*51,46,ivory,226,a)
        title(p,str(m['value']),xx,yy-54-(j%2)*39,56,gold,201,a)
        prev=(xx,yy)
def network(p,r,ms,x,w,q):
    f=r['figure'];nodes=f['nodes'];n=len(nodes);seen=set();coords={}
    for i,node in enumerate(nodes):
        a=i*math.tau/n-math.pi/2
        coords[node]=(x+w*(.5+.342*math.sin(i*math.tau/n)) if n>2 else x+w*(.21+.58*i),494+273*math.sin(a) if n>2 else 488)
    for j,e in enumerate(f['edges']):
        v=at(r,j,ms,803)
        if not v:continue
        seen.update([e['a'],e['b']]);a,b=map(lambda z:np.array(coords[z]),(e['a'],e['b']))
        vec=b-a;l=max(1,np.linalg.norm(vec));normal=np.array([-vec[1],vec[0]])/l
        bend=145 if n==2 else 66
        point=lambda t:a+t*vec+normal*bend*4*t*(1-t)
        col=colors[j];end=1.
        for u in np.linspace(1.,.55,91):
            diff=np.abs(point(u)-b)
            if diff[0]>=165 or diff[1]>=69:end=u;break
        for i in range(1,31):
            rule(p,*point(v*end*(i-1)/30),*point(v*end*i/30),col,5)
        tail=point(v*end-.04);head=point(v*end)
        cv2.arrowedLine(p,tuple(np.int32(tail)),tuple(np.int32(head)),col,6,cv2.LINE_AA,0,.94)
        if j>=f.get('held',0):dot(p,*point((clamp((ms-r['show'][j])/760)) *end),10,ivory)
        xx,yy=point(.49);span=max(132,min(306,47*len(e['label'])+25))
        fill(p,xx-span/2,yy-34,span,68,panel,v)
        title(p,e['label'],xx,yy,45,col,span,v)
    for node in nodes:
        xx,yy=coords[node];on=node in seen
        fill(p,xx-155,yy-58,310,116,panel)
        fill(p,xx-155,yy-58,310,7,mint if on else slate)
        title(p,node if on else '· · ·',xx,yy,58,ivory if on else muted,298)
def draw(p,r,ms,x,w,q):
    if r['figure']['scope']=='假设' and r['graphic'] not in ('balance','trend'):
        labelpic(p,'假设',x,145)
    return {'balance':balance,'network':network,'share':share,'trend':trend}[r['graphic']](p,r,ms,x,w,q)
