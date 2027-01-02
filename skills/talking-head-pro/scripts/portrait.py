"""Reflow the subject and graphics separately; never crop a completed widescreen master."""
from broadcast import Show,copy_frame
from screen import *
from staging import SPECIAL,EMPHASIS
from figures import graphic,mint
from long_stage import relations
import bisect
def put(dst,im,x,y):
    x,y=round(x),round(y);h,w=im.shape[:2];H0,W0=dst.shape[:2]
    a=max(0,x);b=max(0,y);c=min(W0,x+w);d=min(H0,y+h)
    if a>=c or b>=d:return
    im=im[b-y:d-y,a-x:c-x]
    if im.shape[2]==3:dst[b:d,a:c]=im
    else:
        alpha=cv2.merge([im[:,:,3]]*3)
        dst[b:d,a:c]=cv2.add(cv2.multiply(dst[b:d,a:c],cv2.bitwise_not(alpha),scale=1/255),cv2.multiply(im[:,:,:3],alpha,scale=1/255))
def text(dst,s,x,y,size,cap=941,col=snow,alpha=1):
    if not s or alpha<=0:return
    im,sz=glyph(s,size,col,cap,2);h,w=im.shape[:2]
    height,width=dst.shape[:2];left,top=round(x-w/2),round(y-h/2)
    if left<0 or top<0 or left+w>width or top+h>height:raise ValueError('标题越界 '+s)
    if alpha<1:im=im.copy();im[:,:,3]=cv2.convertScaleAbs(im[:,:,3],alpha=alpha)
    put(dst,im,x-w/2,y-h/2);return sz
class Portrait(Show):
    def frame(self,f,test_frame=None):
        ms=f*40;s=self.clock.at(f);r=self.rows[s['row']];source_row=self.rows[s.get('art_row',s['row'])];op='lead' if s['lead'] else source_row['graphic']
        from alternate import frame as other,colour
        alternate=other(self,s,r,f,test_frame)
        if alternate is not None:return alternate
        accent=colour(self.job,'accent',mint)
        q,z=copy_frame(s,f);elapsed=(f-s['first'])*40;mode=s['mode'];room=s['room'];P=self.P
        area=self.background(room,s['backdrop']);p=cover(area,1080,1920)
        if mode=='full' and self.camera is not None:
            from depth import behind
            if not behind(self,p,r,f):p=self.camera.image(f,1080,1920,max(1.,z/.802))
        elif mode=='full':
            title_at=r.get('show',[None])[0] if r.get('backword') and r.get('show') else None
            rear=title_at is not None and 0<=ms-title_at<3960 and not s['lead']
            if rear:
                word=r['backword'];half=len(word)//2;progress=scroll((ms-title_at+34)/290)
                p=cv2.convertScaleAbs(p,alpha=.71)
                for i,a in enumerate([word[:half],word[half:]]):text(p,a,[294,786][i],599+42*(1-progress),414 if half==1 else 221,463,gold if not i else ivory,progress)
            im=self.draw(f if test_frame is None else test_frame,1.04 if rear else z*1.74,(ms-r['start'])/1000,r.get('ask'))
            put(p,im,540-im.shape[1]/2,max(60,1920-im.shape[0]))
        else:
            layout=s['layout'];upper=s['side']=='upper'
            from safearea import bottom as content_end
            edge=content_end(self.job,r)
            top=(edge-525 if upper else 200) if mode!='off' else 386
            bottom=top+505
            if op=='kinetic':
                from choreography import panel,render
                render(p,self.job,source_row,ms,panel(self.job,r,s))
            elif op in SPECIAL:
                art=area.copy();graphic(art,source_row,ms,270,1380,1. if 'art_row' in s else q)
                put(p,cv2.resize(art[74:903,206:1714],(890,489),interpolation=cv2.INTER_AREA),38,top)
                if r.get('asset'):
                    put(p,P.photo(r['asset'],elapsed,520,490,q),280,1072)
                    text(p,'三维示意',540,1039,46)
            elif op in EMPHASIS:
                u=scroll((ms-(r['show'][0] or r['start'])+32)/310)
                if r.get('echo',{}).get('variant'):text(p,r['echo']['line'],540,1037 if upper else 255,62,910,ivory)
                words=lines(r['words'][0],8)
                for j,v in enumerate(words):text(p,v,489,(edge-245 if upper else 518)+(j-(len(words)-1)/2)*124+20*(1-u),101,838,accent,u)
                bar=edge-32 if upper else 790
                cv2.line(p,(540-int(390*u),bar),(540+int(390*u),bar),gold,8)
            elif op=='cutaway':
                off=max(0,min(r['asset_in'],(r.get('asset_len') or 0)-(s['end']-s['first'])*40-40))
                image=P.get(r['asset'],off+elapsed);hh,ww=image.shape[:2]
                aspect=ww/max(1,hh)
                base=cv2.resize(image,(46,48),interpolation=cv2.INTER_AREA)
                wash=cv2.resize(cv2.GaussianBlur(base,(11,11),3),(1080,1920),interpolation=cv2.INTER_LINEAR)
                p=cv2.addWeighted(p,.32,wash,.43,0)
                limit=1310 if mode=='off' else 702 if upper else 780
                h=min(limit,round(1080/aspect));w=min(1080,round(h*aspect))
                top=round(774-h/2) if mode=='off' else edge-h if upper else 265
                bottom=top+h
                panel=cover(image,w,h,1.+(.024*q if r['asset_kind']=='still' else 0))
                put(p,panel,(1080-w)//2,top)
                tag='三维示意' if P.items[r['asset']].get('generated') else '情境示意'
                text(p,tag,540,top-55,43,830,ivory)
                if layout=='beside' and r.get('match'):
                    u=scroll((ms-(r.get('material_start') or r['start'])+20)/340)
                    xx=788 if s['side']=='left' else 292;yy=(bottom+1565)//2
                    for j,chunk in enumerate(lines(r['match'],4)[:2]):
                        text(p,chunk,xx,yy+116*j-24,97,465,accent,u)
                    cv2.line(p,(xx-int(118*u),yy-121),(xx+int(118*u),yy-121),gold,6)
            elif op=='document':
                raise ValueError('竖屏原件需要可读性复核，请使用横版或已重排证据')
            else:
                art=area.copy();relations(art,r,ms,P)
                put(p,cv2.resize(art[:920,:1610],(1080,617),interpolation=cv2.INTER_AREA),0,top)
            if mode!='off':
                if upper:y=141;h=min(856,top-y-110 if op=='cutaway' else top-y-36)
                elif layout=='beside':y=bottom+24;h=max(240,edge-y)
                else:y=bottom+34;h=max(245,edge-y)
                h=max(195,h);w=round(h*.875)
                center=540 if layout!='beside' else 275 if s['side']=='left' else 805
                cap=476 if layout=='beside' else 988
                if layout=='stack' and self.job.get('preferences',{}).get('position','自动')!='自动':
                    center=307 if s.get('facing')=='left' else 684;cap=430
                if self.camera is not None:
                    im=self.camera.get(f)
                    w=min(cap,round(h*1.13),884)
                    actor=self.camera.panel(f,w,h,s['first']) if layout!='beside' else None
                    if actor is None:
                        w=min(cap,round(h*im.shape[1]/im.shape[0]))
                        h=min(h,round(w*im.shape[0]/im.shape[1]))
                        actor=self.camera.image(f,w,h)
                else:
                    w=min(cap,w)
                    actor=p[y:y+h,center-w//2:center-w//2+w].copy()
                    im=self.draw(f if test_frame is None else test_frame,h/1190,(ms-r['start'])/1000,r.get('ask'))
                    put(actor,im,w//2-im.shape[1]/2,0)
                put(p,actor,center-w//2,y)
                if self.camera is not None:cv2.line(p,(center-w//2,y+h),(center+w//2,y+h),mint,5)
        if self.camera is None and r['opening'] and f<56:text(p,'合成旁白' if self.job.get('human') else '动漫试演' if self.job.get('illustration') else '数字人演示',193,110,45,349)
        elif r['tab'] and f-r['first_frame']<46 and op!='cutaway':text(p,'第 %02d 章'%r['chapter'],540,109,57,541)
        from safearea import draw
        draw(self,p,r,ms)
        if f>self.job['frames']-13:p=cv2.convertScaleAbs(p,alpha=max(0,(self.job['frames']-1-f)/12))
        return p
