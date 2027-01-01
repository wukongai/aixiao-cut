"""Render both recording types in source coordinates. Never re-create application UI."""
from functools import lru_cache
from pathlib import Path
from bisect import bisect_right
import json,math,os
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from .screen_timing import map_time
from .screen_direction import sample,validate,ensure

cv2.setNumThreads(3)
def rgb(hexcolor):
    return tuple(bytes.fromhex(hexcolor[1:]))
def color(c):return rgb(c)[::-1]
def easing(s):
    x=min(1.,max(0.,s))
    return x*x*(3.-2.*x)

@lru_cache(90)
def font(size):
    for f in [os.getenv('AIXIAO_SCREEN_FONT'),'/System/Library/Fonts/Hiragino Sans GB.ttc','C:/Windows/Fonts/msyhbd.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']:
        if not f or not Path(f).is_file():continue
        face=ImageFont.truetype(f,size,index=1 if 'Hiragino' in f else 2 if 'NotoSansCJK' in f else 0)
        if bytes(face.getmask('汉'))!=bytes(face.getmask('字')):return face
    raise ValueError('需要可显示中文的字体')
def fit(text,width,size):
    while size>21 and font(size).getlength(text)>width:size-=1
    if font(size).getlength(text)>width:raise ValueError('请把标题或字幕拆成短句')
    return font(size)
def center(draw,cx,cy,text,face,fill):
    x,y,r,b=draw.textbbox((0,0),text,font=face)
    draw.text((round(cx-(x+r)*.5),round(cy-(y+b)*.5)),text,font=face,fill=fill)
def channels(image):
    p=np.asarray(image)
    return np.ascontiguousarray(p[:,:,:3][:,:,::-1]),p[:,:,3:4].astype('f')/255
def paint(im,obj,x,y,a=1.):
    x,y=round(x),round(y);fg,m=obj
    u,v,l,r=max(x,0),max(y,0),min(im.shape[1],x+fg.shape[1]),min(im.shape[0],y+fg.shape[0])
    if l<=u or r<=v or a<.01:return
    mask=m[v-y:r-y,u-x:l-x]*a
    dst=im[v:r,u:l]
    dst[:]=(dst*(1-mask)+fg[v-y:r-y,u-x:l-x]*mask+.5).astype('uint8')
@lru_cache(200)
def pill(txt,ink,bg,size,maximum):
    f=fit(txt,maximum-54,size)
    w=int(math.ceil(f.getlength(txt)))+54;h=size+43
    im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im)
    if bg:d.rounded_rectangle((0,0,w-1,h-1),int(.32*h),fill=bg)
    center(d,w*.5,h*.5-2,txt,f,ink)
    return channels(im)
def label(im,x,y,*args,alpha=1):
    z=pill(*args);paint(im,z,x-z[0].shape[1]/2,y-z[0].shape[0]/2,alpha)

def gradient(W,H,s,x,y,w,h,title):
    yy,xx=np.mgrid[0:H,0:W].astype('f');yy/=H;xx/=W
    v=np.zeros((H,W,3),'f')+np.array(rgb(s['base']),'f')
    if s['family']=='course':
        stops=[(-.17,.2,.6,.62,s['surface']),(.55,.24,.61,.55,'#85c8ff'),(.96,-.18,.35,.59,'#fad7ce'),(1.23,.17,.61,.97,'#c066f8'),(.93,.94,.48,.55,'#473bba'),(.35,1.12,.68,.45,'#172055'),(0,.64,.28,.21,'#fe849b')]
    else:stops=[(.1,.18,.71,.4,s['surface']),(.95,.46,.45,.27,'#efcfbb' if s['family']=='paper' else '#503134'),(.12,.57,.5,.21,'#bddeff' if s['family']=='paper' else '#1c3850')]
    for a,b,c,d,k in stops:
        amount=np.exp(-((xx-a)/c)**2-((yy-b)/d)**2)[:,:,None]*.93
        v*=1-amount;v+=np.array(rgb(k),'f')*amount
    if s['family']=='course':
        for n,(cy,dy,tx,ty,amount,col) in enumerate([(-.35,1.5,1.05,.27,.27,'#ffffff'),(1.22,1.9,.83,.052,.25,'#0e1651'),(.86,.41,.8,.12,.55,'#152066'),(1.18,2.4,.38,.17,.28,'#0f1949')]):
            q=yy-cy-(-1 if n%2 else 1)*dy*(xx-tx)**2
            if not n:q*=-1
            a=(amount*np.exp(-np.maximum(q,0)**2/ty**2)*np.clip(q*130,0,1))[:,:,None]
            v*=1-a;v+=np.array(rgb(col),'f')*a
    v+=np.random.default_rng(227).normal(0,.65,(H,W,1))
    im=Image.fromarray(v.clip(0,255).astype('uint8'))
    for rad,dy,alpha in [(42,22,105),(10,11,60)]:
        mask=Image.new('L',(W,H))
        ImageDraw.Draw(mask).rounded_rectangle((x,y+dy,x+w,y+h+dy),37,fill=alpha)
        im.paste('#07112a',(0,0,W,H),mask.filter(ImageFilter.GaussianBlur(rad)))
    d=ImageDraw.Draw(im);d.rounded_rectangle((x-2,y-2,x+w+1,y+h+1),38,fill='white',outline='#dde6fb',width=3)
    if W<H:center(d,528,327,title,fit(title,775,65),s['accent'])
    return np.array(im)[:,:,::-1].copy()

def corners(w,h):
    m=Image.new('L',(w*2,h*2));ImageDraw.Draw(m).rounded_rectangle((0,0,2*w-1,2*h-1),74,fill=255)
    alpha=np.asarray(m.resize((w,h),Image.Resampling.LANCZOS)).astype('f')[:,:,None]/255
    return [(np.s_[j:j+39,i:i+39],alpha[j:j+39,i:i+39].copy())for j in (0,h-39)for i in (0,w-39)]
@lru_cache(1)
def cursor():
    im=Image.new('RGBA',(200,230));d=ImageDraw.Draw(im)
    pts=np.array([[9,8],[9,59],[22,47],[32,69],[42,64],[31,43],[51,42]])*3
    pts=[tuple(p) for p in pts];d.polygon(pts,fill='#131e31')
    d.line(pts+[pts[0]],fill='white',width=9,joint='curve')
    return channels(im.resize((58,66),Image.Resampling.LANCZOS))
def mark(im,rect,clr,alpha):
    if alpha<.035:return
    x,y,r,b=map(round,rect)
    if r-x>im.shape[1] or b-y>im.shape[0]:return
    x=max(10,x);r=min(im.shape[1]-10,r);y=max(10,y);b=min(im.shape[0]-10,b)
    if min(r-x,b-y)<20:return
    crop=im[y:b,x:r].copy()
    cv2.convertScaleAbs(im,dst=im,alpha=1-.36*alpha,beta=5*alpha)
    m=Image.new('L',(r-x,b-y))
    ImageDraw.Draw(m).rounded_rectangle((0,0,r-x-1,b-y-1),16,255)
    cv2.copyTo(crop,np.asarray(m),im[y:b,x:r])
    p=Image.new('RGBA',(r-x+14,b-y+14))
    d=ImageDraw.Draw(p);d.rounded_rectangle((6,6,r-x+7,b-y+7),18,outline=clr,width=5)
    paint(im,channels(p),x-7,y-7,alpha)

def compare_crop(box,frame,tw,th):
    """Fit the entire verified control in each tile, even on edge-bound targets."""
    height,width=frame.shape[:2]
    l,t,r,b=box
    ensure(0<=l<r<=width and 0<=t<b<=height+.01,"操作前后对照区域超出实际画面")
    z=min(tw*.82/(r-l),th*.76/(b-t),5.)
    def offset(a,b,span,out):
        # Clamp the source window, rather than reusing the moving full-screen camera.
        if span*z<out:return (out-span*z)/2
        return min(0,max(out-span*z,(out-z*(a+b))/2))
    return np.array([[z,0,offset(l,r,width,tw)],[0,z,offset(t,b,height,th)]])


def comparison_tiles(pair,rect,raw,tw,th,background):
    transform=compare_crop(rect,raw,tw,th)
    tiles=[]
    for frame in pair:
        clipped=frame[:raw.shape[0]]
        ensure(clipped.shape==raw.shape,"对照帧与录屏尺寸不一致")
        tiles.append(cv2.warpAffine(clipped,transform,(tw,th),flags=cv2.INTER_LINEAR,borderValue=background))
    ensure(len(tiles)==2 and not np.array_equal(*tiles),
           "实际显示的前后画面相同，请改用能看到结果的已核验步骤，或取消对照")
    return tiles


class Footage:
    def __init__(self,f):
        self.c=cv2.VideoCapture(str(f));self.rate=self.c.get(5)
        self.i=-1;self.im=None
        if self.rate<=0:raise ValueError('原片帧率无效')
    def get(self,t):
        j=max(0,min(int(t*self.rate),int(self.c.get(7))-1))
        if j==self.i:return self.im
        if j<self.i or j>self.i+14:
            self.c.set(cv2.CAP_PROP_POS_FRAMES,j);self.i=j-1
        while self.i<j:
            if not self.c.grab():raise ValueError('无法解码录屏')
            self.i+=1
        ok,self.im=self.c.retrieve()
        if not ok:raise ValueError('画面读取失败')
        return self.im

class Take:
    def __init__(self,p):
        self.root=Path(p)
        if (self.root/'take.json').is_symlink():raise ValueError('录制轨迹不能为软链接')
        obj=json.loads((self.root/'take.json').read_text(encoding='utf8'))
        from .screen_parts import load
        self.steps=load('auto-screen-demo','trace').check(obj)
        self.kind=obj.get('kind','legacy')
        self.moves=np.asarray(obj['moves'])
        self.clock,self.files=zip(*obj['frames'])
        self.width,self.height=obj['width'],obj['height']
        if any((self.root/k).is_symlink() or not (self.root/k).is_file() for k in set(self.files)):raise ValueError('录屏帧路径不安全或有丢帧')
        if self.kind in ('browser','desktop-archive','desktop-window'):
            import hashlib
            for f in set(self.files):
                if (self.root/f).stat().st_size>16000000:raise ValueError('实录帧尺寸异常')
                if len(f)==28 and hashlib.sha256((self.root/f).read_bytes()).hexdigest()[:24]!=f[:-4]:
                    raise ValueError('实录画面在预览后已发生变化')
    @lru_cache(3)
    def frame(self,name):
        f=cv2.imread(str(self.root/name))
        if f is None:raise ValueError('缺原始录屏帧')
        return f
    def compare(self,j):
        row=self.steps[j]
        a=bisect_right(self.clock,row['at']-1e-6)-1
        b=bisect_right(self.clock,row['end'])-1
        ensure(row.get('verified') is True and a>=0 and self.clock[a]>=row['before']
               and self.clock[b]>row['at'] and self.files[a]!=self.files[b],"本步缺少可区分的操作前后帧")
        left,right=self.frame(self.files[a]),self.frame(self.files[b])
        ensure(left.shape==right.shape and not np.array_equal(left,right),"本步前后画面相同或尺寸变化")
        return left,right
    def at(self,j,t,duration,sync=None):
        row=self.steps[j]
        a,b=row['before'],row['end']
        # The actual click precedes the resulting text and the final reading pause.
        k=min(.86,duration*.32)
        # Spend the final beats reading the outcome, not stretching the last keystroke.
        finish=min(duration-.04,max(k+.09,min(duration*.68,k+(b-row['at'])*1.28)))
        if sync:
            k,finish=(duration*f for f in sync)
        v=float(np.interp(t,[0,k,finish,duration],[a,row['at'],b if sync else max(row['at'],b-.2),b]))
        point=[np.interp(v,self.moves[:,0],self.moves[:,i])/size for i,size in ((1,self.width),(2,self.height))] if self.moves.size else None
        index=max(0,bisect_right(self.clock,v)-1)
        return self.frame(self.files[index]),point,t-k if row['action'] in ('fill','click','download','type') else -1

def detect_focus(src,edl,crop):
    # Estimate a small UI change only when the frame is stable around it.
    c=cv2.VideoCapture(str(src));fps=c.get(5);last=None;found=[];n=0
    if fps<=0 or not c.isOpened():raise ValueError('无法读取录屏时间')
    while n/fps<edl[-1][1] and c.grab():
        n+=1
        if n%max(1,int(fps*.32)):continue
        ok,f=c.retrieve()
        if not ok:continue
        g=cv2.cvtColor(cv2.resize(f,(420,238)),cv2.COLOR_BGR2GRAY)
        delta=None if last is None else cv2.absdiff(g,last)
        last=g
        if delta is None:continue
        mask=(delta>44).astype('uint8')
        score=mask.mean()
        if not .0003<score<.07:continue
        t=map_time(n/fps,edl)
        if found and t<found[-1]['start']+3:continue
        z,x=np.where(mask)
        cx,cy=np.median(x)/420,np.median(z)/238
        if cy<.04 or cy>crop-.04 or np.std(x)>82 or np.std(z)>43:continue
        found.append(dict(start=max(0,t-.25),box=[max(.01,cx-.094),max(.01,cy-.058),min(.99,cx+.094),min(.99,cy+.058)],label=''))
    c.release()
    return found

class Studio:
    def __init__(self,files,sty,plan,clock,owner):
        self.s=sty;self.plan=plan;self.time=clock
        self.tall=sty['ratio']=='9:16'
        self.W,self.H,self.x,self.y,self.w,self.h=(1080,1920,30,399,1020,698) if self.tall else (1920,1080,70,66,1780,862)
        self.board=gradient(self.W,self.H,sty,self.x,self.y,self.w,self.h,plan['title'])
        self.mask=corners(self.w,self.h)
        self.auto=owner=='auto-screen-demo'
        self.src=Take(files['take']) if self.auto else Footage(files['source'])
        self.crop=float(plan.get('visible_height',1))
        if not .45<=self.crop<=1:raise ValueError('画面裁切范围无效')
        self.steps=plan.get('steps',[])
        self.starts=list(clock['starts'])
        if self.auto:
            if not self.steps or len(self.steps)!=len(self.src.steps):raise ValueError('讲解步骤和已录动作不一致')
            for j,c in enumerate(self.steps):
                if c.get('direction') or not c.get('box'):c['box']=[x/[self.src.width,self.src.height][i%2] for i,x in enumerate(self.src.steps[j]['rect'])]
        for j,c in enumerate(self.steps):
            validate(c,self.auto,self.src.steps[j] if self.auto else None)
            if c.get('direction'):
                if c.get('box'):
                    ensure(self.target(c,j)[3]<=self.crop,"目标超出可见录屏")
                if 'compare' in c['direction']:
                    self.src.compare(j)
        self.lines=clock['lines']
        self.receipt=[]
        if self.auto and plan.get('show_export') and (self.src.root/'result.txt').is_file():
            self.receipt=[line.strip()[:30] for line in (self.src.root/'result.txt').read_text(encoding='utf8').splitlines() if line.strip()][:3]
        self.times=[a for a,_,_ in self.lines]
    def text_bounds(self):
        # Measure the actual fonts used for the overlay, independent of the captured UI.
        bounds=[]
        def add(txt,x,y,maximum,size,plain=False):
            if not txt:return
            face=fit(txt,maximum if plain else maximum-54,size)
            l,t,r,b=face.getbbox(txt)
            dy=0 if plain else -2
            bounds.append((math.floor(x-(r-l)/2)-1,math.floor(y+dy-(b-t)/2)-1,
                           math.ceil(x+(r-l)/2)+1,math.ceil(y+dy+(b-t)/2)+1))
        if self.tall:
            add(self.plan['title'],528,327,775,65,True)
            for item in [*self.steps, self.plan.get('hook',{})]:
                add(item.get('label'),518,1190,784,46)
                add(item.get('tip'),518,1259,784,36)
            for _,_,line in self.lines:add(line,518,1390,790,54)
            if self.receipt:
                for line in self.receipt:fit(line,675,44)
                bounds.append((194,703,894,1071))
        else:
            if not self.auto:
                add(f"{self.time['source_duration']:.0f} 秒  →  {self.time['duration']:.1f} 秒",321,133,448,39)
            for item in [*self.steps, self.plan.get('hook',{})]:
                add(item.get('label'),960,68,750,32)
            for _,_,line in self.lines:add(line,960,996,1660,48)
            if self.receipt:bounds.append((572,534,1351,902))
        for step in self.steps:
            for _,_,note in (step.get('direction') or {}).get('notes',[]):
                if self.tall:add(note,518,1259,784,36)
                else:add(note,960,68,750,32)
        l,t,r,b=map(list,zip(*bounds))
        envelope=[min(l),min(t),max(r),max(b)]
        if self.tall:
            limits=(0,self.H*.15,self.W*.85,self.H*.78)
        else:limits=(self.W*.04,self.H*.04,self.W*.96,self.H*.96)
        if min(l)<limits[0] or min(t)<limits[1] or max(r)>limits[2] or max(b)>limits[3]:
            raise ValueError('标题、步骤提示或字幕区域超界')
        return envelope
    def target(self,step,j):
        opt=self.s['steps'].get(str(j+1),{})
        box=step.get('box')
        if not box:return None
        l,u,r,b=map(float,box)
        if not (0<=l<r<=1 and 0<=u<b<=1):raise ValueError('焦点超出画面')
        sx,sy={'左':(-.06,0),'右':(.06,0),'上':(0,-.06),'下':(0,.06)}.get(opt.get('shift'),(0,0))
        sx,sy=max(-l,min(sx,1-r)),max(-u,min(sy,1-b))
        return [l+sx,u+sy,r+sx,b+sy]
    def picture(self,t):
        w,h=self.w,self.h
        j=bisect_right(self.starts,t)-1
        first=j<0
        if self.auto and first:j=0
        hook=self.plan.get('hook',{})
        in_hook=self.auto and t<float(hook.get('duration',0))
        if in_hook:j=int(hook['step'])-1
        step={**self.steps[j],**(hook if in_hook else {})} if j>=0 else {}
        local=max(0,t-self.starts[j]) if j>=0 else 0
        length=(self.starts[j+1] if j+1<len(self.starts) else self.time['duration'])-(self.starts[j] if j>=0 else 0)
        opt=self.s['steps'].get(str(j+1),{})
        accent=opt.get('accent',self.s['accent'])
        design={} if in_hook else step.get('direction') or {}
        fraction=min(1,local/max(.001,length))
        if self.auto:
            raw,mouse,click=self.src.at(j,length if in_hook else local,length,design.get('sync'))
            if in_hook:
                length=hook['duration']+1
                local=t+.65
                mouse=None
        else:
            source=t
            for p,extra,k in sorted(self.time['pauses'],reverse=True):
                if source>p:source=max(p,source-extra)
            raw=self.src.get(map_time(source,self.time['edits'],True))
            mouse=None
        H,W=raw.shape[:2]
        raw=raw[:round(self.crop*H)]
        H0=raw.shape[0]
        home=min(w/W,h/H0)
        box=self.target(step,j)
        power=0;active=0;cx,cy=W*.5,H0*.5;z=home
        if box:
            x,y,r,b=[v*(W if i%2==0 else H) for i,v in enumerate(box)]
            span=min(length,float(step.get('span',length if self.auto else 3.6)))
            ramp=min(self.s['transition'],span*.31)
            power=easing(local/max(ramp,.08))*easing((span-local)/max(ramp,.08))
            if self.auto:
                power=easing(local/max(.12,ramp))
                if in_hook or j==0:power=1
            active=easing((local-ramp*.82)/.31)*easing((span-local-.18)/.27)
            if self.auto and local>ramp+.31:active=1
            if not step.get('highlight',True):active=0
            base=float(step.get('zoom',2.3 if self.tall else 1.75))
            desired=opt.get('zoom',min(5,max(1,base*self.s['zoom']/1.75)))
            if design:
                power,amount,emphasis=sample(design['points'],fraction)
                active=emphasis if step.get("highlight",True) else 0
                desired=opt.get("zoom",amount)
            goal=min(home*desired,w*.84/(r-x),h*.80/(b-y))
            z=max(home,home+(goal-home)*power)
            for_center=lambda v,size,extent: min(size-extent/2,max(extent/2,v)) if size>=extent else size*.5
            tx=for_center((x+r)*.5,W,w/z)
            ty=for_center((y+b)*.5,H0,h/z)
            cx,cy=cx+(tx-cx)*power,cy+(ty-cy)*power
        sx,sy=w*.5-cx*z,h*.5-cy*z
        cb=(248,249,250) if self.s['family']=='paper' else (247,247,247)
        screen=cv2.warpAffine(raw,np.array([[z,0,sx],[0,z,sy]],dtype='float64'),(w,h),flags=cv2.INTER_CUBIC if z>1.24 else cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=cb)
        if box:
            cl=accent if accent!='#ffda60' else '#1d67ee'
            if self.auto and self.src.steps[j]['action'] in ('fill','type'):
                active*=easing((local-min(1.35,length*.37))/.31)
            mark(screen,(x*z+sx,y*z+sy,r*z+sx,b*z+sy),cl,active)
        # Move the pointer out of the way once the viewer can read the result.
        if mouse and step.get('pointer',True) and (local<min(length*.55,1.53) or step.get('keep_pointer')):
            px,py=mouse[0]*W*z+sx,mouse[1]*H*z+sy
            if 0<=click<.46:
                p=click/.46
                cv2.circle(screen,(int(px),int(py)),int(14+48*easing(p)),(238,106,26),max(1,5-int(p*5)),cv2.LINE_AA)
            paint(screen,cursor(),px-3,py-3)
        compare=design.get("compare")
        if compare and compare[0]<=fraction<compare[1]:
            # Same transform for both real frames. No pointer, invented UI, or simulated action.
            screen[:]=cb
            # For comparison return to the actual anchor, not a shifted or transitioning zoom.
            rect=[a*(W if k%2==0 else H) for k,a in enumerate(step["box"])]
            bw,bh=(w-28,h//2-86) if self.tall else ((w-42)//2,h-86)
            tiles=comparison_tiles(self.src.compare(j),rect,raw,bw,bh,cb)
            for n,tile in enumerate(tiles):
                left=14 if self.tall else 14+n*(bw+14)
                top=72+(n*(h//2) if self.tall else 0)
                screen[top:top+bh,left:left+bw]=tile
                label(screen,left+bw*(.455 if self.tall else .5),top-36,("操作前","操作后")[n],
                      "#ffffff","#152345fa",26,260)
        elif self.receipt and j==len(self.steps)-1 and local>2.0:
            a=easing((local-2.0)/.36)
            wide=760 if self.tall else 860
            box=Image.new('RGBA',(wide,338))
            d=ImageDraw.Draw(box)
            d.rounded_rectangle((0,0,wide-1,337),28,'#ffffff',outline='#148576',width=4)
            d.text((46,29),'已核对下载内容',font=font(36),fill='#007765')
            for pos,line in enumerate(self.receipt):
                d.text((46,89+pos*74),line,font=fit(line,wide-85,44),fill='#162942')
            paint(screen,channels(box),(w-wide)*.5-(12 if self.tall else 0),h-394+30*(1-a),a)
        im=self.board.copy()
        win=im[self.y:self.y+h,self.x:self.x+w]
        for part,m in self.mask:screen[part]=win[part]*(1-m)+screen[part]*m
        win[:]=screen
        show=self.auto or bool(design) or local<float(step.get('span',3.6))
        topic=step.get('label','') if show else ''
        row=step.get('tip','') if show else ''
        note=next((txt for a,b,txt in design.get('notes',[]) if a<=fraction<b),None)
        if note:
            if self.tall:row=note
            else:topic=note
        if self.tall:
            if topic:
                if len(self.steps)<=10 and not in_hook:
                    unit=760/len(self.steps)
                    for ix in range(len(self.steps)):
                        l=int(147+ix*unit);cv2.line(im,(l,1132),(int(l+unit-16),1132),color(accent if ix<=j else '#768399'),7,cv2.LINE_AA)
                label(im,518,1190,topic,accent,None,46,784)
            if row:label(im,518,1259,row,self.s['ink'],None,36,784)
        elif t<2.92 and not self.auto and not note:
            sec=self.time['source_duration']
            text=f"{sec:.0f} 秒  →  {self.time['duration']:.1f} 秒"
            label(im,321,133,text,'#ffffff','#172145f5',39,448,alpha=easing((2.92-t)/.29))
        elif topic:
            tag=pill(topic,'#ffffff','#152345fa',32,750)
            paint(im,tag,(self.W-tag[0].shape[1])*.5,68-tag[0].shape[0]/2)
        i=bisect_right(self.times,t)-1
        if i>=0:
            a,b,txt=self.lines[i]
            if a<=t<b:
                v=easing((t-a+.042)/.102)*easing((b-t+.04)/.097)
                if self.tall:label(im,518,1390,txt,self.s['ink'],None,54,790,alpha=v)
                else:label(im,960,996,txt,'#ffffff','#101637f6',48,1660,alpha=v)
        return im
