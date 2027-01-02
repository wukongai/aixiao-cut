"""Two quiet treatments of the same camera stream. The subtitle lane is independent."""
from screen import *
from production import CARD,MULTI,STORY
import bisect
def colour(d,k,fallback):
    val=d.get('production',{}).get('palette',{}).get(k)
    return tuple(bytes.fromhex(val[1:])[::-1]) if val else fallback
def host(show,p,s,r,f,test):
    h,w=p.shape[:2]
    if show.camera is not None:
        p[:]=show.camera.image(f,w,h,1.);return
    img=show.draw(f if test is None else test, h/1350.,(f*40-r['start'])/1000,r['ask'])
    from portrait import put
    put(p,img,(w-img.shape[1])/2,max(0,h-img.shape[0]))
def fit(im,w,h):
    k=min(w/im.shape[1],h/im.shape[0])
    return cv2.resize(im,(max(1,round(im.shape[1]*k)),max(1,round(im.shape[0]*k))),interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC)
def surface(p,x,y,w,h,tint):
    chunk=p[y:y+h,x:x+w]
    b=cv2.resize(cv2.GaussianBlur(cv2.resize(chunk,(68,32)),(11,11),3),(w,h))
    b=cv2.addWeighted(b,.29,np.full_like(b,tint),.71,0)
    if max(tint)-min(tint)<12:
        yy,xx=np.ogrid[0:h,0:w]
        shade=22*np.exp(-((xx/w-.28)**2*3+(yy/h)**2*1.4))-14*(yy/h)
        b=np.clip(b.astype('float32')+shade[:,:,None],0,255).astype('uint8')
    rad=30;alpha=np.zeros((h,w),np.uint8)
    for i,j in [(rad,rad),(rad,h-rad),(w-rad,rad),(w-rad,h-rad)]:cv2.circle(alpha,(i,j),rad,255,-1,cv2.LINE_AA)
    alpha[rad:-rad,:]=255;alpha[:,rad:-rad]=255
    cv2.copyTo(b,alpha,chunk)
def picture(show,r,frame,s):
    span=(s['end']-s['first'])*40
    pos=max(0,min(r.get('asset_in',0),(r.get('asset_len') or 0)-span-45))
    return show.P.get(r['asset'],pos+40*(frame-s['first']))
def card_box(d,r,plate=False):
    from safearea import bottom
    port=d.get('vertical')
    if port:
        count=min(3,max(1,len(r.get('words',[]))+bool(r.get('carry_item'))))
        # Reserve the chin before allocating space for a short label.
        x,cw,ch=66,846,267 if plate else 96+count*56
    else:x,cw,ch=280,1360,240
    return x,bottom(d,r)-ch,cw,ch

def frame(show,s,r,f,test=None):
    from portrait import text,put
    d=show.job;port=d.get('vertical');kind=d.get('production',{}).get('kind',MULTI)
    if kind==MULTI or s['layout']=='original':return None
    w,h=(1080,1920) if port else (1920,1080);t=f*40;lay=s['layout']
    accent=colour(d,'accent',gold if kind==STORY else (165,229,122))
    ink0=colour(d,'ink',ivory);bg=colour(d,'bg',(53,37,16));p=cover(show.P.set,w,h)
    if lay=='window':
        img=picture(show,r,f,s)
        base=cv2.resize(cv2.GaussianBlur(cv2.resize(img,(62,42)),(13,13),4),(w,h))
        p=cv2.addWeighted(base,.28,np.full_like(base,(24,26,30)),.72,0)
        from safearea import bottom
        ceiling=round(h*.085);floor=bottom(d,r)-16
        bar=60 if port else 49
        room=floor-ceiling-bar-20
        if room<140:raise ValueError('窗口留白不足')
        u=min(1,(f-s['first']+1)/max(1,min(15,(s['end']-s['first'])*.24)))
        factor=.89+.11*u*u*(3-2*u)
        art=fit(img,int((.77 if port else .85)*w*factor),int(room*factor));ah,aw=art.shape[:2]
        x=(w-aw)//2;y=ceiling+bar+round((room-ah)/2)
        paper=(209,220,230)
        cv2.rectangle(p,(x-8,y-bar),(x+aw+8,y+ah+8),paper,-1)
        for j,shade in enumerate(((98,113,204),(128,178,216),(141,166,107))):
            cv2.circle(p,(x+19+25*j,y-bar//2),7,shade,-1,cv2.LINE_AA)
        put(p,art,x,y)
        if aw>480:text(p,'情境示意',w//2,y-bar/2,40,aw-184,(55,52,49))
    else:
        host(show,p,s,r,f,test)
        if kind==CARD and lay in ('glass','plate'):
            from safearea import bottom
            from identity import options,palette
            pref=options(d,r)
            x,y,cw,ch=card_box(d,r,lay=='plate')
            pair=palette(pref)
            if pair:bg=tuple(bytes.fromhex(pair[0][1:])[::-1]);ink0=(53,42,27) if sum(bg)>560 else ivory
            if pref.get('accent'):accent=tuple(bytes.fromhex(pref['accent'][1:])[::-1])
            elif pair:accent=tuple(bytes.fromhex(pair[1][1:])[::-1])
            if pref.get('card')=='实色':cv2.rectangle(p,(x,y),(x+cw,y+ch),bg,-1)
            else:surface(p,x,y,cw,ch,bg)
            if pref.get('card')=='描边':cv2.rectangle(p,(x,y),(x+cw,y+ch),accent,4,cv2.LINE_AA)
            if lay=='plate':
                art=fit(picture(show,r,f,s),int(cw*.62),ch-28)
                put(p,art,x+24+(int(cw*.62)-art.shape[1])//2,y+(ch-art.shape[0])//2)
                text(p,'情境示意',x+cw*.815,y+ch*.28,43,cw*.32,ink0)
                key=r.get('match') or ''
                if t>=(r.get('material_start') or r['start']):
                    for i,v in enumerate(lines(key,4)[:2]):
                        text(p,v,x+cw*.815,y+ch*.57+i*70,68,cw*.32,accent)
            else:
                visible=[(k,tm) for k,tm in zip(r['words'],r['show']) if tm is not None and t>=tm][-3:]
                carry=r.get('carry_item')
                if carry and t<carry['until'] and len(visible)<3:visible.insert(0,(carry['text'],t-1000))
                if not visible:host(show,p,s,r,f,test)
                for j,(key,at) in enumerate(visible):
                    if port:cx=x+cw/2;cy=y+ch/2+(j-(len(visible)-1)/2)*min(85,ch/len(visible));limit=cw-84
                    else:limit=(cw-40)/len(visible)-16;cx=x+20+(j+.5)*(limit+16);cy=y+ch/2
                    chunks=lines(key,7) if limit<520 else [key]
                    for i,v in enumerate(chunks):
                        text(p,v,cx,cy+78*(i-(len(chunks)-1)/2),75 if len(visible)==1 else 58,limit,accent if j==len(visible)-1 else ink0,scroll((t-at+5)*pref.get('pace',1)/210))
        if show.camera is None and r['opening'] and f<56:text(p,'合成旁白' if d.get('human') else '动漫试演' if d.get('illustration') else '数字人演示',202,105,43,367)
    from safearea import draw
    draw(show,p,r,t)
    if f>d['frames']-13:p=cv2.convertScaleAbs(p,alpha=max(0,(d['frames']-1-f)/12))
    return p
