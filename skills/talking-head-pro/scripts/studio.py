"""Composable drawing surface. All module coordinates live inside their supplied box."""
import os,math,subprocess as sp,json
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps,ImageColor
from paint import FONTS
from render import Reader
from score import scoped
THEMES={
'business':dict(bg='#101F28',ink='#FFF5E3',soft='#A3B7BE',faint='#344853',hi='#FFAA56',cool='#59DCCC',hot='#FF7868',tile='#1D343F',black='#101D25'),
'knowledge':dict(bg='#FAF7EF',ink='#123B3C',soft='#506F71',faint='#C8D9D3',hi='#BC481C',cool='#007E73',hot='#B12442',tile='#ECE9DE',black='#FFFFFE'),
'commerce':dict(bg='#271B31',ink='#FFFBEE',soft='#D9BCCC',faint='#603E54',hi='#FFCD53',cool='#95E3BD',hot='#FF758E',tile='#46293F',black='#21162B')}
def clamp(v):return min(1,max(0,v))
def ease(v):return 1-(1-clamp(v))**3
def mix(a,b,s):
    return tuple(round(u+(v-u)*s) for u,v in zip(ImageColor.getrgb(a),ImageColor.getrgb(b)))
@lru_cache(380)
def font(sz,number):
    candidates=[os.getenv('THP_NUM_FONT'),'/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if number else []
    name=next((v for v in [*candidates,os.getenv('THP_FONT'),*FONTS] if v and Path(v).is_file()),None)
    if not name:raise ValueError('缺中文字体，请设置 THP_FONT')
    return ImageFont.truetype(name,max(8,sz))
def fit(size,b):
    w,h=size;x,y,bw,bh=b
    return (round(x*w),round(y*h),max(1,round(bw*w)),max(1,round(bh*h)))
def boxes(n):
    if n==1:return [[0,0,1,1]]
    if n==2:return [[0,0,.497,1],[.503,0,.497,1]]
    if n==3:return [[0,0,.497,1],[.503,0,.497,.495],[.503,.505,.497,.495]]
    return [[.503*(i%2),.505*(i//2),.497,.495] for i in range(4)]
class Sources:
    def __init__(self,root,media,fps):
        self.root=root;self.media=media;self.fps=fps;self.live={};self.log=[]
    def flush(self):
        for v in self.live.values():
            if isinstance(v,Image.Image):v.close()
            else:v.close()
        self.live={}
    def media_frame(self,layer,row,k,w,h,t,first):
        src=self.media[row['asset']];uid=(layer['id'],k)
        if uid not in self.live:
            path=scoped(self.root,src['file'])
            if src['ms']==0:
                with Image.open(path) as f:q=f.convert('RGB')
            else:
                if row.get('purpose') in ('evidence','product') or 'from_box' in layer:
                    v=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height:stream_side_data=rotation','-of','json',str(path)]))['streams'][0]
                    ww,hh=v['width'],v['height']
                    if any(e.get('rotation',0)%180 for e in v.get('side_data_list',[])):ww,hh=hh,ww
                    qscale=min(1,1920/max(ww,hh))
                    w=2*math.ceil(ww*qscale/2);h=2*math.ceil(hh*qscale/2)
                q=Reader(path,w,h,self.fps,None,row['offset']+max(0,t-first))
            self.live[uid]=q
            self.log.append(dict(shot=layer['id'],asset=row['asset'],source=src['source'],sha256=src['sha256'],timeline=first,source_in=row['offset'],source_out=row['offset']+layer['out']-layer['in'],purpose=row.get('purpose','context')))
        q=self.live[uid]
        return q.copy() if isinstance(q,Image.Image) else q.get()
class Brush:
    def __init__(self,im,theme,ratio,box=(0,0,1,1),warn=None):
        self.im=im;self.d=ImageDraw.Draw(im);self.P=theme;self.u=ratio
        self.x,self.y,self.w,self.h=fit(im.size,box);self.warn=warn if warn!=None else set()
    def color(self,c):
        return self.P.get(c,c)
    def xy(self,x,y):return self.x+round(x*self.w),self.y+round(y*self.h)
    def rect(self,x,y,w,h,c,r=0,stroke=False):
        if w<=0 or h<=0:return
        self.d.rounded_rectangle([*self.xy(x,y),*self.xy(x+w,y+h)],radius=round(r*self.u),**({'outline':self.color(c),'width':max(1,round(2*self.u))} if stroke else {'fill':self.color(c)}))
    def line(self,pts,c,width=2):
        self.d.line([self.xy(*p) for p in pts],fill=self.color(c),width=max(1,round(width*self.u)),joint='curve')
    def dot(self,x,y,r,c):
        a,b=self.xy(x,y);v=max(1,round(r*self.u));self.d.ellipse((a-v,b-v,a+v,b+v),fill=self.color(c))
    def txt(self,x,y,text,size,c='ink',align='left',limit=1,bold=False,num=False):
        if text is None or str(text)=='':return
        text=str(text);a,b=self.xy(x,y);sz=round(size*self.u);minsz=max(8,round(min(16,size)*self.u))
        for sz in range(max(sz,minsz),minsz-1,-1):
            f=font(sz,num);l,top,r,bottom=f.getbbox(text)
            if r-l<=self.w*limit:break
        if r-l>self.w*limit+2:self.warn.add('宽度不足 '+text)
        xx=a-l-round((r-l)*{'left':0,'center':.5,'right':1}[align])
        yy=b-round((top+bottom)/2)
        if min(xx+l,yy+top)<-2 or xx+r>self.im.width+2 or yy+bottom>self.im.height+2:self.warn.add('文字越界 '+text)
        st=max(0,round(sz*.024)) if bold else 0
        self.d.text((xx,yy),text,font=f,fill=self.color(c),stroke_width=st,stroke_fill=self.color(c))
    def center(self,x,y,text,size,c='ink',limit=1,bold=False,num=False):self.txt(x,y,text,size,c,'center',limit,bold,num)
def step(row,t):
    c=dict(row);c['_time']=t-row['in'];c['_age']=c['_time'];c['_u']=ease(c['_age']/390)
    for e in row.get('events',[]):
        if t<e['at']:break
        c.update(e);c['_age']=t-e['at']
    return c
def film(c,d,src,t):
    n=len(c['clips'])
    for i,(box,item) in enumerate(zip(boxes(n),c['clips'])):
        x,y,w,h=fit((d.w,d.h),box);x+=d.x;y+=d.y
        pic=src.media_frame(c,item,i,w,h,t,c['in'])
        if item.get('purpose') in ('product','evidence'):
            pic=ImageOps.pad(pic,(w,h),color=d.P['bg'])
        elif pic.size!=(w,h):pic=ImageOps.fit(pic,(w,h),method=Image.Resampling.LANCZOS)
        if c.get('shade'):pic=Image.blend(pic,Image.new('RGB',(w,h),d.P['bg']),c['shade'])
        d.im.paste(pic,(x,y))
        if item.get('label'):
            d.rect(box[0]+.024,box[1]+box[3]-.164,box[2]*.69,.115,'bg',8)
            d.txt(box[0]+.04,box[1]+box[3]-.107,item['label'],25,'ink','left',box[2]*.61,True)
    if c.get('credit'):
        d.txt(.965,.955,c['credit'],14,'ink','right',.92)
def headline(c,d):
    a=c.get('align','left');x=0 if a=='left' else .5
    up=(1-c['_u'])*.11
    d.txt(x,.12+up,c.get('kicker',''),23,c.get('accent','hi'),a,.98,True)
    d.txt(x,.49+up,c['text'],c.get('size',72),c.get('color','ink'),a,.98,True)
    d.txt(x,.86+up*.4,c.get('sub'),c.get('small',28),c.get('subcolor','soft'),a,.98)
def metric(c,d):
    d.txt(0,.09,c.get('name'),26,'soft','left',1,True)
    val=c['value'];s=str(val)
    if type(val)==int and c.get('roll',False):s=str(round(val*ease(c['_time']/400)))
    d.txt(0,.50+(1-c['_u'])*.08,s,c.get('size',143),c.get('color','hi'),'left',.95,True,True)
    d.txt(.01,.92,c['unit'],28,'ink','left',.99,True)
def focus(c,d):
    x,y,w,h=c['target'];z=c['_u']
    d.line([(x,y+h),(x+z*w,y+h)],'hi',6)
    if z>.88:d.rect(x,y,w,h,'hi',4,True)
    if c.get('note'):d.txt(x,max(.06,y-.06),c['note'],20,'hi','left',1-x,True)
def ribbon(c,d):
    n=len(c['items']);u=c['_u'];q=ease(c['_age']/350) if c.get('reveal') else 0
    if q<.98:
        for i,lab in enumerate(c['items']):
            if i>=c.get('show',n):continue
            x=.5+(1-q)*((i+.5)/n-.5)
            d.rect(x-.46/n,.18,.92/n,.64,'hi' if i==c.get('active') else 'tile',10)
            d.center(x,.5+(1-u)*.16,lab,26,'black' if i==c.get('active') else 'ink',.83/n,True)
    else:
        d.rect(.19,.13,.62,.74,'hi',12)
        d.center(.5,.50,c.get('note',''),35,'black',.58,True)
def board(c,d):
    n=len(c['items']);cols=c.get('cols',2);rows=math.ceil(n/cols);r=c.get('reject',[])
    for i,item in enumerate(c['items']):
        x=i%cols/cols;y=(i//cols)/rows;w=1/cols-.018;h=1/rows-.045
        a=i==c.get('active');hidden=i>=c.get('show',n);old=i in r
        color='hi' if a and not old else 'tile';ink='black' if a and not old else ('soft' if old or hidden else 'ink')
        d.rect(x,y,w,h,color,13)
        d.txt(x+w*.055,y+h*.5,str(i+1).zfill(2),23,'hot' if old else ink,'left',w*.15,True,True)
        d.txt(x+w*.24,y+h*.5,'?' if hidden else item,32,ink,'left',w*.65,True)
        if old:
            u=ease(c['_age']/290)
            d.line([(x+.21*w,y+.55*h),(x+w*(.21+.68*u),y+.51*h)],'hot',4)
def rail(c,d):
    items=c['items'];n=len(items);goal=c.get('active',0);u=ease(c['_age']/370);g=c.get('prev',max(0,goal-1))
    d.line([(.03,.20),(.97,.20)],'faint',2)
    d.line([(.03,.20),((g+(goal-g)*u+.5)/n,.2)],'hi',3)
    for i,row in enumerate(items):
        x=(i+.5)/n;color='hi' if i==goal else ('ink' if i<goal else 'soft')
        d.dot(x,.2,6 if i==goal else 4,color);d.center(x,.69,row,18,color,.91/n,True)
def share(c,d):
    total=c['total'];p=c.get('active',0);f=ease(c['_time']/710)
    x,y=d.xy(.5,.50);r=min(d.w,d.h)*.43;v=-90
    for i,q in enumerate(c['values']):
        z=v+360*f*q/total
        if q and z-v>1.5:d.d.arc((x-r,y-r,x+r,y+r),v,z-1.3,fill=d.color('hi' if i==p else ('cool' if i==1 else 'faint')),width=round(r*.205))
        v=z
    d.center(.5,.456,f"{c['values'][p]} / {total}",55,'ink',.7,True,True)
    d.center(.5,.614,c['labels'][p],25,'hi',.65,True)
def compare(c,d):
    items=c['items'];n=len(items)
    if c['max']<=0:raise ValueError('标尺必须为正')
    for i,it in enumerate(items):
        if not 0<=it['value']<=c['max']:raise ValueError('数值超出比较范围')
        y=(i+.50)/n;sel=c.get('active',n-1)==i
        if i>=c.get('show',n):continue
        d.txt(0,y,it['label'],25,'ink' if sel else 'soft','left',.27,sel)
        w=.52*it['value']/c['max'];f=ease((c['_time']-100*i)/520)
        d.rect(.30,y-.086/n,.52,.172/n,'faint',4)
        d.rect(.30,y-.095/n,w*f,.19/n,'hi' if sel else 'cool',4)
        d.txt(.854,y,str(it['value'])+c['unit'],29,'hi' if sel else 'ink','left',.146,True)
