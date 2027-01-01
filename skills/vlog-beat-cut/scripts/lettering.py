"""Type on transparent canvases. Measure actual ink including stroke and motion."""
from pathlib import Path
import json,math,re
import numpy as np, cv2
from PIL import Image,ImageDraw,ImageFont
from vlog_route import TYPES

W,H=1080,1920
FONTSETS=[
    ('/System/Library/Fonts/Supplemental/Songti.ttc',1),
    ('/System/Library/Fonts/Hiragino Sans GB.ttc',1),
    ('/System/Library/Fonts/STHeiti Medium.ttc',0),
    ('/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc',2),
    ('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',2),
    ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',2),
    ('C:/Windows/Fonts/msyhbd.ttc',0),('C:/Windows/Fonts/simsun.ttc',0)]


def face(text,width,top,spacing,serif=False,custom=None):
    paths=[(str(custom),0)] if custom else [FONTSETS[i] for i in ([0,3,7,1,4,5,6,2] if serif else [1,4,6,2,5,0,3,7])]
    for p,index in paths:
        if not Path(p).is_file():continue
        try:
            f=ImageFont.truetype(p,42,index=index)
            fallback=bytes(f.getmask('\U0010ffff'))
            if any(not c.isspace() and (not f.getmask(c).getbbox() or bytes(f.getmask(c))==fallback) for c in set(text)):continue
            for size in range(top,30,-2):
                f=ImageFont.truetype(p,size,index=index)
                if sum(f.getlength(c) for c in text)+spacing*(len(text)-1)<=width:return f
        except (OSError,ValueError):continue
    raise ValueError('缺少能清晰显示这些字的中文字体，或文字过长。请换字体或缩短标题。')


def line(draw,text,y,size,color,tracking=0,x=None,serif=False,stroke=0,width=714,custom=None):
    font=face(text,width,size,tracking,serif,custom)
    advances=[font.getlength(c) for c in text]
    if x is None:x=(W-sum(advances)-tracking*(len(text)-1))/2
    for c,length in zip(text,advances):
        draw.text((round(x),y),c,fill=color,font=font,anchor='lm',stroke_width=stroke)
        x+=length+tracking
    return round(x-tracking)


def title_parts(title):
    res=re.split(r'\s*[·｜|—，]\s*',title,maxsplit=1)
    if len(res)==1 and len(title)>9:
        k=min(9,(len(title)+1)//2)
        res=[title[:k],title[k:]]
    if len(title)>29 or not title.isprintable() or not res[0].strip():raise ValueError('片头请用简短的单行标题，建议 20 字以内。')
    return res[0].strip(),(res[1].strip() if len(res)>1 else '')


def art(shot,k,title,font=None,repeat=False):
    code=shot['style']
    accent=shot['accent'] or TYPES[code]['palette']['accent']
    im=Image.new('RGBA',(W,460))
    d=ImageDraw.Draw(im)
    y=604
    if k==0:
        big,small=title_parts(title)
        if code=='B':
            line(d,big,133 if small else 210,130,'#FFF9EA',11,serif=True,custom=font)
            if small:
                d.line((443,244,514,244),fill=accent,width=3)
                d.ellipse((534,238,546,250),fill=accent)
                d.line((566,244,637,244),fill=accent,width=3)
                line(d,small,309,47,'#FFFBF1',5,custom=font)
        elif code=='A':
            line(d,big,158,147,'#FFFEF5',-1,stroke=4,width=705,custom=font)
            if small:
                line(d,small,296,52,accent,4,stroke=1,width=702,custom=font)
            d.polygon([(457,39),(628,39),(618,51),(447,51)],fill=accent)
            d.polygon([(637,39),(660,39),(650,51),(627,51)],fill=accent)
        else:
            y=676
            d.rounded_rectangle((100,52,194,66),7,fill=accent)
            line(d,big,169,133,'white',2,x=96,stroke=2,width=790,custom=font)
            if small:line(d,small,292,49,'#FFFAF2',4,x=102,width=782,custom=font)
    elif code=='C' and shot['label'] and not repeat:
        y=308
        label=shot['label']
        edge=line(d,label,105,51,'#1C201F',2,x=195,width=598,custom=font)
        d.rounded_rectangle((80,42,edge+51,168),radius=59,fill=(255,254,249,247))
        d.ellipse((103,63,187,147),fill=accent)
        d.polygon([(145,75),(153,97),(175,105),(153,113),(145,135),(137,113),(115,105),(137,97)],fill='#FFFFF9')
        line(d,label,105,51,'#17201E',2,x=204,width=598,custom=font)
    else:return None
    left,top,right,bottom=im.getbbox()
    pad=24
    crop=im.crop((max(left-pad,0),max(top-pad,0),min(W,right+pad),min(bottom+pad,460)))
    pts=np.asarray(crop)
    carry=42 if k else 28
    bounds=[left-carry,y+top,right,y+bottom+carry]
    if bounds[0]<28 or bounds[1]<H*.15 or bounds[2]>W*.85 or bounds[3]>H*.78:
        raise ValueError('文字进入手机遮挡区，请简化片头或标签。')
    alpha=pts[:,:,3].astype('f')/255
    return (left-pad,y+top-pad,pts[:,:,:3].copy(),alpha,
        cv2.GaussianBlur(alpha,(0,0),8),bounds,code,k)


def stamp(rgb,artwork,frame,n):
    if not artwork:return
    left,y,layers,mask,shade,_,code,k=artwork
    start=4 if k else 0
    t=frame-start
    if t<0:return
    speed=5 if code=='A' else 9
    a=max(0,min(1,(t+1)/speed,(n-frame)/(4 if code=='A' else 7)))
    a=1-(1-a)**2
    if k:
        # Snap into position, short overshoot. Caption stays flat for reading.
        left+=int(-41*math.exp(-t*.38)*math.cos(.47*t))
    else:y+=int(27*(1-min(1,t/(speed+3)))**3)
    h,w=mask.shape
    patch=rgb[y:y+h,left:left+w]
    under=patch*(1-(.54*a)*shade[:,:,None])
    m=mask[:,:,None]*a
    patch[:]=np.clip(under*(1-m)+layers*m+.5,0,255).astype(np.uint8)


if __name__=='__main__':
    assert title_parts('海边 · 黄昏')==('海边','黄昏')
    print(json.dumps({'ok':True}))
