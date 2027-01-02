"""Adaptive compositor. The motion plan owns camera coordinates. The performer supplies pixels only."""
from screen import *
from blocking import readable
from staging import Playback,SPECIAL,EMPHASIS
from long_stage import document,relations,performer,circle_mask
import bisect
from figures import graphic,mint,muted,panel
from alternate import frame as other,colour
def badge(p,s,x,y):
    w=min(542,45*len(s)+50);fill(p,x,y-37,w,74,(23,21,11),.87)
    fill(p,x,y-37,7,74,mint)
    title(p,s,x+27,y,41,ivory,w-30,1,'left')
def hardtext(p,r,ms,span,accent=mint):
    s=r['words'][0];at=r['show'][0] if r['show'][0] is not None else r['start']
    side=span['side'];anchor=555 if side=='right' else 1375
    v=scroll((ms-at+40)/max(100,min(395,(r['stop']-at)*.5)))
    if r['graphic']=='quote':
        title(p,'“',anchor-333,256,225,mint,217,v)
        paragraph(p,s,anchor,492+16*(1-v),82,899,ivory,v,9);return
    if r['graphic']=='return':title(p,'回到第 %02d 章'%r['origin']['chapter'],anchor,281,58,mint,730)
    if not v:return
    tone=gold if r['feeling'] in ('紧张','悬念') or r.get('echo') else accent
    echo=r.get('echo')
    if echo and echo['variant']:
        title(p,echo['line'],anchor,211,65,muted,774)
        fill(p,anchor-210,211,420*v,5,gold)
        tone=mint
    if len(s)<=6:
        title(p,s,anchor,466+60*(1-v),196 if len(s)<5 else 151,tone,906,v,'center',3)
    else:
        paragraph(p,s,anchor,447+56*(1-v),116,860,ivory,v,7)
    fill(p,anchor-308*v,669,616*v,10,tone)
def copy_frame(span,f):
    a,b=span['first'],span['end'];q=clamp((f-a)/max(1,b-a-1))
    u,v=span['zoom'];z=u+(v-u)*ease(.7*q+.3*clamp((f-span['pulse']+10)/26))
    return q,z
def draw_cast(p,r,f,z,span,draw,phase):
    side=span['side'];left=side=='left';mode=span['mode'];lay=span['layout']
    if mode=='off':return
    if mode=='small':
        im=draw(f,z,phase,r.get('ask'),True);h,w=im.shape[:2]
        if lay in ('round','floating','legacy'):
            d=min(h,w,round(z*1052));xx=(w-d)//2;yo={'high':152,'mid':321,'low':529}.get(span.get('anchor'),343)
            xo=80 if left else 1840-d
            dot(p,xo+d/2,yo+d/2,d/2+6,ivory);dot(p,xo+d/2,yo+d/2,d/2,panel)
            clip=im[:d,xx:xx+d].copy();clip[:,:,3]=cv2.min(clip[:,:,3],circle_mask(d))
            overlay(p,clip,xo,yo)
        else:
            ww=346;hh=min(h,364);xx=(w-ww)//2;xo=72 if left else 1502;yo={'high':182,'mid':298,'low':386}.get(span.get('anchor'),316)
            fill(p,xo-5,yo-5,ww+10,hh+10,mint)
            fill(p,xo,yo,ww,hh,(82,77,32))
            overlay(p,im[:hh,xx:xx+ww],xo,yo)
            title(p,'第 %02d 章'%r['chapter'],xo+ww/2,yo+hh+71,48,ivory,327)
        return
    im=draw(f,z,phase,r.get('ask'));h,w=im.shape[:2]
    center=960+span.get('offset',0) if mode=='full' else (385 if left else 1535) if lay=='headline' else (327 if left else 1593) if lay=='split' else (261 if left else 1659)
    y=max(H+4-h,4)
    overlay(p,im,center-w/2,y)
class Show:
    def __init__(self,d,index,draw=None,camera=None):
        self.camera=camera
        self.job=d;self.P=Plates(index);self.rows=readable(d['shots']);self.clock=Playback(d)
        self.caps=d['captions'];self.times=[c['start'] for c in self.caps];self.minfont=999;self.draw=draw or performer.draw
    @cache(11)
    def background(self,scene,k=None):
        if scene=='studio':return self.P.set
        if scene=='location' and k:
            bg=self.P.tile(k,320,180);bg=cv2.GaussianBlur(bg,(11,11),1.93)
            return cv2.addWeighted(cv2.resize(bg,(W,H)),.77,np.full_like(self.P.set,(47,42,17)),.23,0)
        yy,xx=np.mgrid[:108,:192];l=xx/191.;h=yy/107.
        palette={'pitch':((51,65,14),(22,23,10)),'draft':((63,67,30),(19,25,11)),'paper':((116,69,33),(39,23,14)),'night':((94,59,34),(24,16,15))}
        c1,c2=palette.get(scene,palette['draft'])
        radius=np.clip(1-np.hypot(l-.26,(h-.1)*.85),0,1)[:,:,None]
        plate=np.uint8(np.array(c2)+(np.array(c1)-np.array(c2))*radius)
        bg=cv2.resize(plate,(W,H),interpolation=cv2.INTER_CUBIC)
        if scene=='night':bg=cv2.addWeighted(bg,.60,self.P.dim,.4,0)
        if scene in ('paper','night'):
            for j in range(6):
                dot(bg,1635,523,361+64*j,(77,59,29) if scene=='night' else (82,61,34),2)
        if scene in ('pitch','draft'):
            for ax in range(44,W,64):
                for ay in range(46,H,64):dot(bg,ax,ay,1,(75,79,52))
        return bg
    def frame(self,f,test_frame=None):
        s=self.clock.at(f);r=self.rows[s['row']];art=self.rows[s.get('art_row',s['row'])];op='lead' if s['lead'] else art['graphic']
        alternate=other(self,s,r,f,test_frame)
        if alternate is not None:return alternate
        q,z=copy_frame(s,f);ms=40*f;elapsed=(f-s['first'])*40;left=s['side']=='left';mode=s['mode']
        entry=scroll(elapsed/285);room=s['room'];lay=s['layout'];P=self.P
        def source(w,h):
            duration=(s['end']-s['first'])*40
            offset=max(0,min(r['asset_in'],(r.get('asset_len') or 0)-duration-40))
            return P.photo(r['asset'],offset+elapsed,w,h,q)
        if room=='footage':
            if lay=='split':
                p=self.background('night').copy()
                xx=649 if left else 0;overlay(p,source(1271,1080),xx,0)
                fill(p,xx-3 if left else 1266,0,7,H,gold)
            else:p=source(W,H)
            isart=P.items[r['asset']].get('generated')
            badge(p,'三维示意' if isart else '情境示意',1556 if left else 83,110)
        else:
            p=self.background(room,s['backdrop']).copy()
            if room=='location' and op in EMPHASIS:fill(p,0,0,W,H,ink,.48)
            if op=='kinetic':
                from choreography import panel,render
                render(p,self.job,art,ms,panel(self.job,r,s))
            elif op in SPECIAL:
                if mode=='off' and not r['asset']:x,w=246,1428
                elif mode=='off':x,w=84,1180
                elif mode=='wide':x,w=(608 if left else 89),1224
                else:x,w=(507 if left else 94),1319
                graphic(p,art,ms,x,w,1. if 'art_row' in s else q)
                if r.get('asset'):
                    overlay(p,source(464,526),1351,252)
                    badge(p,'三维示意',1465,821)
            elif op in EMPHASIS:hardtext(p,r,ms,s,colour(self.job,'accent',mint))
            elif lay=='behind':
                txt=r['backword'];half=len(txt)//2;v=scroll((ms-r['show'][0]+25)/449)
                if v:
                    fill(p,0,0,W,H,ink,.33*v)
                    for i,word in enumerate([txt[:half],txt[half:]]):
                        title(p,word,[413,1507][i],411+64*(1-v),389 if half==1 else 267,ivory if i else gold,626,v,'center',5)
            elif op=='document':document(p,P,r,ms)
            elif lay=='legacy':relations(p,r,ms,P)
        if r['tab'] and op!='document' and (f-r['first_frame'])<48:
            # The tab lives in the opposite gutter from media and never overlaps the subtitle.
            k=f-r['first_frame'];a=scroll(k/7)*ease((48-k)/12)
            xpos=100 if mode=='full' or s['side']=='right' else 1504
            if room=='footage':xpos=91 if left else 1481
            fill(p,xpos,30,327*a,74,ink,.93)
            if a>.2:title(p,'第 %02d 章'%r['chapter'],xpos+157,67,47,ivory,306,a)
            fill(p,0,0,W*scroll(k/21),9,mint,a)
        if self.camera is not None:
            from depth import behind
            if mode!='full' or not behind(self,p,r,f):self.camera.horizontal(p,f,s,z)
        else:
            if r['opening'] and f<65:badge(p,'合成旁白' if self.job.get('human') else '动漫试演' if self.job.get('illustration') else '数字人演示',91,104)
            draw_cast(p,r,f if test_frame is None else test_frame,z,s,self.draw,(ms-r['start'])/1000)
        if s['transition']=='accent' and elapsed<400:
            fill(p,0 if not left else W-14,0,14,H*ease(elapsed/300),gold,clamp((400-elapsed)/160))
        cap=self.caps[bisect.bisect_right(self.times,ms)-1]
        from safearea import draw
        draw(self,p,r,ms)
        if f>self.job['frames']-13:p=cv2.convertScaleAbs(p,alpha=max(0,(self.job['frames']-1-f)/12))
        return p
