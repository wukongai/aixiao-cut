"""Geometry consumes scene states and art direction, never transcripts or source filenames."""
from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
from functools import lru_cache
from math import sin,cos,pi,hypot
import os
from plates import over
FONTS=['/System/Library/Fonts/STHeiti Medium.ttc','/System/Library/Fonts/PingFang.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','C:/Windows/Fonts/msyh.ttc']
@lru_cache(maxsize=120)
def font(n):
    f=os.environ.get('THP_FONT') or next((p for p in FONTS if Path(p).is_file()),None)
    if not f:raise ValueError('需要中文字体，请设置 THP_FONT')
    return ImageFont.truetype(f,max(9,int(n)))
def fmt(n):
    return ('%g'%n).replace('-','−')
def ease(z):
    z=max(0,min(z,1));return z*z*(3-2*z)
def cover(src,w,h):
    return ImageOps.fit(src,(max(1,int(w)),max(1,int(h))),method=Image.Resampling.BILINEAR,centering=(.5,.42))
class Paint:
    def __init__(self,w,h):
        self.w=w;self.h=h;self.unit=min(w,h)/540;self.wide=w>h
        self.warnings=set()
    def text(self,x,y,s,size,col,width,anchor='lm'):
        s=str(s).replace('\n',' ')
        if not s:return
        n=round(size*self.unit);minimum=max(9,round(min(size,14)*self.unit))
        while n>minimum and self.d.textlength(s,font=font(n))>width:n-=1
        if self.d.textlength(s,font=font(n))>width:
            self.warnings.add((self.key,'文字超出安全区域，请拆句或精简标题'))
            while len(s)>1 and self.d.textlength(s+'…',font=font(n))>width:s=s[:-1]
            s+='…'
        self.d.text((int(x),int(y)),s,font=font(n),anchor=anchor,fill=col)
    def box(self,x,y,w,h,col,r=7):
        self.d.rounded_rectangle((int(x),int(y),int(x+max(1,w)),int(y+max(1,h))),radius=int(r*self.unit),fill=col)
    def line(self,p,col,width=2):
        self.d.line(p,fill=col,width=max(1,round(width*self.unit)),joint='curve')
    def area(self,g,v,u,rect):
        x,y,w,h=rect;st=v['after'];pre=v['before'];items=st['items']
        if u==0 and v['op']!='restore':
            st=pre;items=st['items']
        if not items:return
        rows=items[-6:];n=len(rows);ink,muted,ac,alt=self.colors;small=self.unit
        kind=st['kind'];unit=st['unit'];f=v.get('focus')
        known={a['id']:a for a in pre['items']}
        if u==0 and v['op']!='restore':f=None
        def visible(it):return it['id'] in known or u>0
        def amount(it):
            old=known.get(it['id'],{}).get('v',0)
            return old+(it['v']-old)*u
        def labelval(it):return fmt(it['v'])+unit if it['id']!=f or u>=.96 or v['op']=='restore' else ''
        focus_color=self.local or ac
        if kind in ('bars','balance','series'):
            lo,hi=v['scale'];den=max(1e-6,hi-lo)
            if kind=='series' and n>=2:
                pos=lambda i,z:(x+w*(.12+.75*i/5),y+h*(.77-.59*(z-lo)/den))
                self.line([pos(0,0),pos(5,0)],muted,1)
                for i,it in enumerate(rows):
                    if not visible(it):continue
                    a,b=pos(i,it['v']);colour=focus_color if it['id']==f else alt
                    if i:
                        q,r=pos(i-1,rows[i-1]['v']);k=u if it['id'] not in known else 1
                        self.line([(q,r),(q+(a-q)*k,r+(b-r)*k)],colour,3)
                        if k<.95:continue
                    self.box(a-5*small,b-5*small,10*small,10*small,colour)
                    self.text(a,b-23*small,labelval(it),18,ink,w*.16,'mm')
                    self.text(a,y+h*.92,it['label'],16,muted,w*.15,'mm')
                return
            if kind=='balance':
                total=pre.get('total')
                if u>=.96 or v['op']=='restore':total=st['total']
                self.text(x,y+h*.09,'余量' if unit not in ('元','万元','亿元','美元') else '余额',19,muted,w*.24)
                if total is not None:self.text(x+w*.99,y+h*.09,fmt(total)+unit,38,ac if total>=0 else alt,w*.7,'rm')
                y+=.23*h;h*=.77
            # Stable rows, signed axis and allocation independent of how many terms have appeared.
            step=h/6
            zero=x+w*(.24+.48*(-lo)/den)
            self.line([(zero,y),(zero,y+step*n)],muted,1)
            for i,it in enumerate(rows):
                if not visible(it):continue
                mid=y+(i+.5)*step;val=amount(it);width=.48*w*val/den
                colour=(ac if it['id']==f else alt) if val>=0 else (alt if it['id']==f else muted)
                self.text(x,mid,it['label'],19,ink if f==it['id'] else muted,.216*w)
                if self.local and f==it['id']:colour=focus_color
                self.box(min(zero,zero+width),mid-step*.15,abs(width),step*.3,colour,3)
                self.text(x+w,mid,labelval(it),20,ink if it['id']!=f else focus_color,.26*w,'rm')
            return
        if kind in ('network','route'):
            pos={}
            for i,it in enumerate(rows):
                col,row=([(0,0),(1,0),(2,0),(2,1),(1,1),(0,1)][i])
                pos[it['id']]=(x+w*(.14+col*.36),y+h*(.26+row*.48))
            for z in st['links']:
                if z['src'] not in pos or z['dst'] not in pos:continue
                a,b=pos[z['src']];c,d=pos[z['dst']]
                k=u if z['id']==self.key else 1
                if not k:continue
                path=[]
                for i in range(33):
                    r=i*k/32;path.append((a+(c-a)*r,b+(d-b)*r-h*.11*sin(pi*r)))
                self.line(path,ac if z['id']==self.key else muted,3)
                if k>.96:
                    dx,dy=c-a,d-b;norm=hypot(dx,dy) or 1;dx/=norm;dy/=norm
                    mx=(a+c)/2;my=(b+d)/2-h*.11;t=8*small
                    self.d.polygon([(mx+t*dx,my+t*dy),(mx-t*dx+.7*t*dy,my-t*dy-.7*t*dx),(mx-t*dx-.7*t*dy,my-t*dy+.7*t*dx)],fill=ac)
                    self.text(mx,my-21*small,z['text'],16,ink,w*.32,'mm')
            for it in rows:
                if not visible(it):continue
                a,b=pos[it['id']];col=focus_color if it['id']==f else alt
                self.box(a-7*small,b-7*small,14*small,14*small,col)
                self.text(a,b+h*.127,it['label'],19,col,w*.29,'mm')
            return
        for i,it in enumerate(rows):
            if not visible(it):continue
            step=h/6;cy=y+step*(i+.5);on=it['id']==f
            if kind=='layers':
                width=w*(.86-i*.07);left=x+(w-width)/2
                self.box(left,cy-step*.39,width*(u if it['id'] not in known else 1),step*.78,ac if on else alt)
                self.text(x+w*.5,cy,it['label'],18,self.bg,width*.9,'mm')
            else:
                self.text(x,cy,'%02d'%(i+1),20,ac if on else muted,w*.1)
                self.text(x+w*.14,cy,it['label'],22,ink if on else muted,w*.83)
                self.line([(x,cy+step*.42),(x+w,cy+step*.42)],ac if on else muted,1)
    def frame(self,t,cue,state,host=None,image=None,mask=None,passes=()):
        w=self.w;h=self.h;l=cue['layers'];g=l['graphic'];p=g['palette'];wide=self.wide
        self.key=cue['id'];self.bg=p['bg'];self.colors=ink,muted,ac,alt=[p[x] for x in ['ink','muted','accent','second']]
        im=Image.new('RGB',(w,h),self.bg);self.d=ImageDraw.Draw(im)
        cam=l['host']['camera'];u=ease((t-g['trigger'])/min(360,max(80,(cue['end']-g['trigger'])*.46)))
        self.local=g.get('accent_after') if u>0 else None
        if self.local=='#16856C' and p['bg'] in ('#091927','#241C26'):self.local='#53C3A1'
        f=g['family'];left=w*.078;right=w*(.925 if wide else .845);top=h*.115;bot=h*(.765 if wide else .68)
        if cam=='face':
            if host is not None:
                pic=cover(host,w,h)
                if l['host']['zoom']!=1:
                    z=l['host']['zoom'];pic=cover(pic.crop(((1-1/z)*w/2,(1-1/z)*h/2,(1+1/z)*w/2,(1+1/z)*h/2)),w,h)
                im.paste(pic)
            if u>.01:
                if host is None:
                    self.text(w*.46,h*(.43-.04*u),g['title'],54,self.local or ink,w*.75,'mm')
                elif mask is not None and g.get('behind'):
                    self.text(w*.46,h*.4,g['title'],89,self.local or ac,w*.76,'mm')
                    im.paste(pic,(0,0),cover(mask,w,h).convert('L'))
                else:
                    ww=w*(.32 if wide else .71);hh=65*self.unit
                    self.box(left,bot-hh-u*10*self.unit,ww,hh,self.bg)
                    self.text(left+ww*.055,bot-hh*.5-u*10*self.unit,g['title'],28,self.local or ac,ww*.89)
        else:
            x=left;y=top;rw=right-left
            if f=='commerce' and not wide and cam=='compare':
                self.box(x,top+h*.128,rw,3*self.unit,alt,0)
                inset=rw*.06;x+=inset;rw-=inset*2
            if f=='knowledge':
                left+=w*(.205 if wide else .21);rw=right-left;x=left
            if f=='business' and wide:rw-=w*.17
            if f=='commerce' and wide:rw-=w*.21
            self.box(x,top,42*self.unit,4*self.unit,ac,0)
            if t>=g['trigger']:self.text(x,y+h*.079,g['title'],32,(self.local or ink) if state['after']['kind']=='title' else ink,rw*(.76 if not wide and f!='knowledge' else 1))
            rect=(x,top+h*.161,rw,bot-top-h*.201)
            if image is not None and l['evidence'] is not None:
                src=l['evidence'];px,py,pw,ph=rect
                if f=='commerce' and not wide:py-=h*.03;ph+=h*.045
                tile=ImageOps.contain(image,(int(pw),int(ph)),Image.Resampling.LANCZOS)
                xx=int(px+(pw-tile.width)/2);yy=int(py+(ph-tile.height)/2)
                im.paste(tile,(xx,yy))
                if src.get('focus') and u>0:
                    a,b,c,d=src['focus']
                    self.d.rectangle((xx+a*tile.width,yy+b*tile.height,xx+(a+c*u)*tile.width,yy+(b+d)*tile.height),outline=ac,width=max(2,int(self.unit*3)))
                self.text(px,bot-.009*h,src['mark']+' · '+src['source']+' '+src['locator'],14,muted,pw)
            else:
                if not any(row['role']=='diagram' for row,_ in passes):
                    self.area(g,state,u,rect)
                if g['caption']:self.text(x,bot-h*.012,g['caption'],15,muted,rw)
            if passes:
                over(im,rect,passes)
                self.text(x+rw*.97,rect[1]+rect[3]*.92,'图解示意' if any(r['role']=='diagram' for r,_ in passes) else '图示标注',14,ink,rw*.35,'rm')
            if host is not None and cam!='cutaway':
                size=int(min(w,h)*(.21 if wide else .158))
                pos=l['host']['pip']
                hx=round(w*.061 if pos[0]=='左' else right-size)
                hy=round(top if not wide or pos[1]=='上' else bot-size)
                crop=cover(host,size,size);m=Image.new('L',(size,size));ImageDraw.Draw(m).rounded_rectangle((1,1,size-2,size-2),radius=size//2 if f=='business' else 9,fill=255)
                im.paste(crop,(hx,hy),m)
        # Use one or two lines without revealing the next beat.
        text=l['subtitle'];capw=int(w*(.83 if wide else .775));mid=int(w*(.5 if wide else .46))
        for sz in range(22 if wide else 25,13,-1):
            lines=['']
            ft=font(round(sz*self.unit))
            for ch in text:
                if self.d.textlength(lines[-1]+ch,font=ft)>capw:lines.append(ch)
                else:lines[-1]+=ch
            if len(lines)<=2:break
        if len(lines)>2:self.warnings.add((self.key,'字幕超过两行，请拆分'))
        center=h*(.857 if wide else .754)
        for i,line in enumerate(lines):
            cy=center+(i-(len(lines)-1)/2)*sz*self.unit*1.27
            box=self.d.textbbox((mid,cy),line,font=ft,anchor='mm')
            if box[3]>h*(.94 if wide else .80) or box[1]<bot:self.warnings.add((self.key,'字幕越界'))
            self.d.rounded_rectangle((box[0]-6,box[1]-3,box[2]+6,box[3]+3),radius=4,fill='#0A1724')
            self.d.text((mid,cy),line,font=ft,anchor='mm',fill='white')
        return im
