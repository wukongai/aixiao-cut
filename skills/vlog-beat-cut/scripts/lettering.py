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


def product_type(shot,k,title,font,accent):
    """Small product labels or a matte framing a wide, uncropped object."""
    wide=shot.get('panel_width')
    im=Image.new('RGBA',(W,220))
    d=ImageDraw.Draw(im)
    if wide:
        big,small=title_parts(title)
        end=line(d,big,115,124,'#FAFAF6',5,x=76,stroke=3,width=540,custom=font)
        if small:line(d,small,132,48,'#F5F4F1',3,x=end+49,width=849-end,custom=font)
        else:d.rounded_rectangle((end+38,98,end+103,110),5,fill=accent)
        d.rectangle((77,204,891,206),fill='#75787A')
        d.rectangle((77,201,208,207),fill=accent)
        return im,264
    if not k:
        big,small=title_parts(title)
        d.rounded_rectangle((94,13,181,23),4,fill=accent)
        line(d,big,100,114,'white',3,x=88,stroke=2,width=778,custom=font)
        if small:line(d,small,188,41,'white',4,x=94,width=730,custom=font)
    else:
        line(d,f'{shot.get("tag_no",k):02}',79,43,accent,3,x=95,stroke=1,width=137,custom=font)
        d.rounded_rectangle((176,76,254,81),2,fill=accent)
        line(d,shot['label'],156,71,'white',2,x=91,stroke=1,width=775,custom=font)
    return im,311

def art(shot,k,title,font=None,repeat=False):
    code=shot['style']
    accent=shot['accent'] or TYPES[code]['palette']['accent']
    im=Image.new('RGBA',(W,460))
    d=ImageDraw.Draw(im)
    y=604
    if code=='C' and shot.get('action_cut'):
        if k and not shot.get('panel_width') and (repeat or not shot['label']):return None
        im,y=product_type(shot,k,title,font,accent)
    elif k==0:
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
            y=1060 if shot.get('hands_only') else 676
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
    if code=='C' and 'product_box' in shot and not shot.get('panel_width'):
        # Choose the least obstructed title band, away from the product's center.
        l,t,r,b=shot['product_box']
        def cost(baseline):
            y1=(baseline+top)/H;y2=(baseline+bottom+28)/H
            overlap=max(0,min(y2,b)-max(y1,t))*max(0,min(right/W,r)-max(left/W,l))
            return overlap-.002*abs((y1+y2-t-b)/2)
        candidates=[307,1235] if shot.get('action_cut') else ([308,1195] if k else [270,1070])
        y=min(candidates,key=cost)
    pad=24
    crop=im.crop((max(left-pad,0),max(top-pad,0),min(W,right+pad),min(bottom+pad,im.height)))
    pts=np.asarray(crop)
    carry=42 if k else 28
    bounds=[left-carry,y+top,right,y+bottom+carry]
    if bounds[0]<28 or bounds[1]<H*.15 or bounds[2]>W*.85 or bounds[3]>H*.78:
        raise ValueError('文字进入手机遮挡区，请简化片头或标签。')
    alpha=pts[:,:,3].astype('f')/255
    main=(max(0,left-pad),y+max(top-pad,0),pts[:,:,:3].copy(),alpha,
          cv2.GaussianBlur(alpha,(0,0),8),bounds,'plate' if shot.get('panel_width') else code,k)
    if not shot.get('panel_width'):return main
    info=Image.new('RGBA',(W,148))
    d=ImageDraw.Draw(info)
    d.rounded_rectangle((82,13,227,21),radius=3,fill=accent)
    line(d,f'{k+1:02}',83,51,'#FBFCF9',2,x=83,width=110,custom=font)
    d.line((189,61,189,108),fill='#888889',width=2)
    text=shot['label'] or shot['action']
    line(d,text,82,63,'#FFFDFA',3,x=228,width=637,custom=font)
    x1,y1,x2,y2=info.getbbox()
    tag_y=1350
    if x2>W*.85 or y2+tag_y+17>H*.78:raise ValueError('请简化产品标签。')
    pixels=np.asarray(info.crop((x1,0,min(W,x2+4),148)))
    bounds[2]=max(bounds[2],x2);bounds[3]=tag_y+y2+17
    return (*main,(x1,tag_y,pixels[:,:,:3].copy(),pixels[:,:,3].astype('f')/255))


def stamp(rgb,artwork,frame,n):
    if not artwork:return
    left,y,layers,mask,shade,_,code,k=artwork[:8]
    if code=='plate':
        patch=rgb[y:y+mask.shape[0],left:left+mask.shape[1]]
        m=mask[:,:,None]
        patch[:]=np.clip(patch*(1-m)+layers*m+.5,0,255).astype(np.uint8)
        x0,y0,layer,alpha=artwork[8]
        a=min(1,(frame+1)/6,(n-frame)/4)
        y0+=int(17*(1-a)**2)
        dst=rgb[y0:y0+alpha.shape[0],x0:x0+alpha.shape[1]]
        f=alpha[:,:,None]*a
        dst[:]=np.clip(dst*(1-f)+layer*f+.5,0,255).astype(np.uint8)
        return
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
