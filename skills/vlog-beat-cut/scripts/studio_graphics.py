"""Responsive title, kinetic product identifiers, real-frame finale and optical wipes."""
from pathlib import Path
import re

import cv2 as cv
import numpy as np
from PIL import Image,ImageColor,ImageDraw,ImageFont

from lettering import W,H,face
from studio_plan import RULES
from studio_optics import isolate,grade


def ease(t):
    return 1-(1-max(0,min(float(t),1)))**3


def bgr(color):
    return ImageColor.getrgb(color)[::-1]


def raster(text,width,height,font=None,bold=False,serif=False):
    f=None
    if re.fullmatch(r'[A-Za-z0-9 /+_.-]+',text) and not font and not serif:
        for p in ['/System/Library/Fonts/Supplemental/Impact.ttf',
                  '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','C:/Windows/Fonts/impact.ttf']:
            if Path(p).is_file():
                f=ImageFont.truetype(p,180)
                break
    if not f:f=face(text,2000,168,0,serif=serif,custom=font)
    x,y,r,b=f.getbbox(text)
    if b<=y or r<=x:raise ValueError('请提供可显示的产品名。')
    im=Image.new('L',(r-x+18,b-y+18))
    ImageDraw.Draw(im).text((9-x,9-y),text,font=f,fill=255,stroke_width=3 if bold else 1)
    a=np.asarray(im.crop(im.getbbox()))
    h,w=a.shape
    scale=min(height/h,width/w)
    return cv.resize(a,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv.INTER_AREA)


def headline(model,font):
    a=raster(model,1600,365,font,True)
    h,w=a.shape
    # An italic display face without distorting long model names or CJK glyphs.
    ratio=w/h
    if re.fullmatch(r'[A-Za-z0-9 ._+-]+',model):
        w=min(740,max(325,int(324*ratio)))
        h=min(302,max(105,int(1.4*w/ratio)))
    else:
        w=min(726,round(248*ratio));h=round(w/ratio)
    a=cv.resize(a,(w,h),interpolation=cv.INTER_AREA)
    return cv.warpAffine(a,np.float32([[1,-.155,h*.155],[0,1,0]]),(w+int(h*.155)+2,h))


def put(canvas,mask,x,y,color,amount=1):
    h,w=mask.shape[:2]
    x,y=round(x),round(y)
    if x<0 or x+w>W or y<0 or y+h>H:raise ValueError('字幕超出画面。')
    roi=canvas[y:y+h,x:x+w]
    if isinstance(color,str):color=bgr(color)
    ink=np.broadcast_to(np.array(color,dtype=np.uint8),roi.shape)
    a=mask.astype('f')*(amount/255)
    roi[:]=cv.blendLinear(ink,roi,a,1-a)


def measure(parts):
    x,y,r,b=W,H,0,0
    for layer,left,top,_ in parts:
        x=min(x,left);y=min(y,top)
        r=max(r,left+layer.shape[1]);b=max(b,top+layer.shape[0])
    if not (x>=0 and y>=H*.15 and r<=W*.85 and b+26<=H*.78):
        raise ValueError('标题或标签超出手机安全区，请缩短。')
    return [x,y,r,b+26]


def title_card(product,title,font,hero,accent):
    main=product.get('model') or 'OPEN'
    kicker=product.get('brand') or 'UNBOXING'
    color=RULES['ink'] if hero else accent
    dark=sum(bgr(accent))<295
    if dark:color=RULES['white']
    top=raster(kicker,495,43,font,True)
    heading=headline(main,font)
    if hero and heading.shape[0]>238:
        heading=cv.resize(heading,(heading.shape[1],234),interpolation=cv.INTER_AREA)
    sub=raster(title,754,67,font,True)
    parts=[(top,102,320,color),(heading,94,412,color),
           (sub,106,1350,color if hero else RULES['white'])]
    return parts


def alternate(look,kind,parts,product,title,label,font):
    """Preserve the product cut, use the chosen visual hierarchy."""
    if not parts:return parts
    film=look=='B'
    if kind=='tag':
        mask=raster(label,714,53 if film else 82,font,not film,film)
        return [parts[0],(mask,104,parts[1][2],parts[1][3])]
    line=raster(title,714,91 if film else 132,font,not film,film)
    sub=raster(product.get('model') or 'OPEN',654,48 if film else 71,font,not film,film)
    x=lambda word:round(508-word.shape[1]/2) if film else 108
    return [parts[0],(line,x(line),479,parts[1][3]),(sub,x(sub),1350,parts[2][3])]


def typography(shots,product,title,font):
    styles=[]
    tag=0
    used=set()
    for i,s in enumerate(shots):
        ac=s['accent'] or RULES['accent']
        hero='freeze_of' in s
        if not i or hero:
            parts=title_card(product,title,font,hero,ac)
            kind='poster' if hero else 'title'
        elif s['label'] and s['label'] not in used:
            tag+=1;used.add(s['label'])
            y=340 if tag%3==2 else 1285
            number=raster(f'{tag:02d}',51,28,None)
            parts=[(number,122,y+10,RULES['ink'] if sum(bgr(ac))>295 else RULES['white']),
                   (raster(s['label'],748,70,font,True),102,y+77,RULES['white'])]
            kind='tag'
        else:
            parts=[];kind='detail'
        if s.get('visual_ip'):parts=alternate(s['visual_ip'],kind,parts,product,title,s['label'],font)
        s['ink']=measure(parts) if parts else None
        s['graphic']=kind
        styles.append((kind,parts,ac))
    return styles


def mark(pic,style,j,n):
    kind,parts,accent=style
    c=bgr(accent)
    amount=min(ease((j+1)/6),ease((n-j)/5))
    if kind=='detail':
        for u in (-1,1):
            for v in (-1,1):
                x=round(540+u*(392+45*(1-amount)));y=round(946+v*(169+55*(1-amount)))
                cv.polylines(pic,[np.int32([[x-u*39,y],[x,y],[x,y-v*39]])],False,c,4,cv.LINE_AA)
        return
    hero=kind=='poster'
    if hero:amount=ease((j+2)/8)
    dx=round(25*(1-amount))
    if kind=='tag':
        y=parts[0][2]-10+dx
        dim(pic,y+93,373,.80)
        cv.rectangle(pic,(102,y),(182,y+48),c,-1)
        cv.line(pic,(202,y+23),(203+int(287*amount),y+23),c,3)
    else:
        c=bgr(parts[0][-1])
        if not hero:
            dim(pic,502,403,.76)
            dim(pic,1381,350,.74)
        cv.line(pic,(136+parts[0][0].shape[1],342+dx),(806,342+dx),c,3)
        for d in range(3):
            x=826+24*d
            cv.fillConvexPoly(pic,np.int32([(x-9,361+dx),(x+6,322+dx),(x+18,322+dx),(x+3,361+dx)]),c,cv.LINE_AA)
        if hero:cv.line(pic,(106,1456),(895,1456),c,3)
    for k,(mask,x,y,color) in enumerate(parts):
        if k==1 and kind=='title':
            a=ease((j+3)/10)
            mask=mask[:,:max(1,int(mask.shape[1]*a))]
        put(pic,mask,x,y+dx,color,amount)


def brand(pic,style,j,n):
    # Release the label before the action resolves into a transition.
    kind=style[0]
    if kind=='detail':return
    if kind=='tag':
        tail=max(0,j-round(n*.55))
        fade=1-ease(tail/6)
        if fade<=0:return
        if tail:
            clean=pic.copy()
            mark(pic,style,j,n)
            cv.addWeighted(pic,fade,clean,1-fade,0,dst=pic)
            return
    mark(pic,style,j,n)


def dim(pic,center,span,amount):
    y0,y1=max(0,center-span),min(H,center+span)
    v=(1-amount*np.clip(1-np.abs(np.arange(y0,y1,dtype='f')-center)/span,0,1))[:,None]
    m=cv.merge([np.broadcast_to(v,(y1-y0,W))]*3)
    pic[y0:y1]=cv.multiply(pic[y0:y1],m,dtype=cv.CV_8U)


def poster(frames,s,style,clean=False):
    _,_,accent=style
    src,mask,s['extraction']=isolate(frames[0],s['source_box'],s.get('outline'))
    obj=grade(frames,s)(src)
    if np.median(obj[mask>127])<75:
        obj=cv.LUT(obj,np.uint8(246*(np.arange(256)/255)**.81))
    # Real product only. No newly generated detail is introduced.
    x,y,w,h=cv.boundingRect(mask)
    mask=mask[y:y+h,x:x+w];obj=obj[y:y+h,x:x+w]
    scale=min(923/w,637/h)
    yy,xx=np.ogrid[0:H,0:W]
    light=np.clip(1.02-.10*yy/H+.025*np.cos(.005*(xx+.34*yy))-.06*(xx/W-.5)**2,0,1.02)
    base=np.uint8(np.clip(light[:,:,None]*bgr(accent),0,255))
    color=bgr(style[1][0][-1])
    # Rotate a single captured frame gently, casting a separate moving shadow.
    for j in range(s['frames']):
        pic=base.copy()
        t=j/(s['frames']-1);arrival=ease((j+2)/12)
        if clean:
            matrix=cv.getRotationMatrix2D((w/2,h/2),0,scale)
            matrix[:,2]+=np.array([536-w/2,991-h/2])
            alpha=cv.warpAffine(mask,matrix,(W,H))
            fg=cv.warpAffine(obj,matrix,(W,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
            put(pic,alpha,0,0,fg)
            alpha.setflags(write=False)
            yield pic,alpha
            continue
        mark(pic,style,j,s['frames'])
        for cx in [99,890]:
            for cy in [817,1229]:cv.drawMarker(pic,(cx,cy),color,cv.MARKER_CROSS,19,2,cv.LINE_AA)
        angle=(-6+10*t+8*(1-arrival))
        matrix=cv.getRotationMatrix2D((w/2,h/2),angle,scale*(1-.21*(1-arrival)+.032*t))
        matrix[:,2]+=np.array([536-w/2,993-h/2-16*t+59*(1-arrival)])
        alpha=cv.warpAffine(mask,matrix,(W,H))
        fg=cv.warpAffine(obj,matrix,(W,H),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        shadow=cv.GaussianBlur(cv.resize(alpha,(135,240)),(0,0),4)
        shadow=cv.warpAffine(shadow,np.float32([[1,0,2],[0,1,6]]),(135,240))
        put(pic,cv.resize(shadow,(W,H)),0,0,RULES['ink'],.49)
        put(pic,alpha,0,0,fg)
        yield pic


def transitions(pic,s,pos,last,j,accent):
    n=s['frames']
    y,x=np.ogrid[0:H,0:W]
    if pos==0 and j<15:
        d=abs(y-916+.20*(x-525)+4*np.sin(x*.046)+3*np.cos(x*.16))-(62+1110*ease((j+1)/16))
        pic[d>0]=bgr(RULES['ink'])
        pic[np.abs(d)<12]=bgr(accent)
    elif last and j>=n-4:
        pic[x-.31*(y-900)<(j-n+4)*400-260]=bgr(accent)
    elif pos and j<4 and s['close']:
        edge=x+y*.2-ease((j+1)/5)*1540+80
        lum=np.uint8(np.clip(1-abs(edge)/140,0,1)*41)
        cv.add(pic,cv.cvtColor(lum,cv.COLOR_GRAY2BGR),dst=pic)

