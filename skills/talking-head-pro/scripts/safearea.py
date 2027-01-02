"""One measured caption lane. Shape once, use the same raster for media verification."""
from screen import glyph,snow,cv2,np,cache
from identity import options,layout
from PIL import Image,ImageDraw,ImageFont
import bisect, math, re
@cache(128)
def typeface(s,size,limit,face):
    if face!='宋体':return glyph(s,size,snow,limit,2)
    name='/System/Library/Fonts/Supplemental/Songti.ttc'
    font=ImageFont.truetype(name,size,index=1)
    if font.getlength(s)>limit-18:
        size=int((limit-18)*size/font.getlength(s))
        if size<40:raise ValueError('请减小单行字数')
        font=ImageFont.truetype(name,size,index=1)
    a,b,c,d=font.getbbox(s);im=Image.new('RGBA',(c-a+12,d-b+12))
    ImageDraw.Draw(im).text((6-a,6-b),s,font=font,fill=(255,255,255,255),stroke_width=1,stroke_fill=(18,16,9,255))
    return np.asarray(im),size
@cache(160)
def lines_for(s,size,limit,face):
    s=s.strip('，。；、, ') or '…'
    def width(v):return sum(.57 if c.isascii() else 1 for c in v)
    n=math.ceil(width(s)*size/max(1,limit-20))
    n=min(n,2)
    if n==2:
        points=[k for k in range(1,len(s)) if not re.fullmatch('[A-Za-z0-9._%+-]{2}',s[k-1:k+1]) and s[k] not in '，。；、,？！']
        mid=min(points,key=lambda i:abs(width(s[:i])-width(s)/2)-1.5*(s[i-1] in '，。；, ')) if points else 0
        chunks=[s[:mid],s[mid:]] if mid else [s]
    else:chunks=[s]
    return [typeface(x,size,limit,face) for x in chunks]
def shapes(d,row,sub):
    p=options(d,row);geo=layout(d,p)
    size=round(p.get('size',62 if d.get('vertical') else 66))
    im=lines_for(sub,size,geo['r']-geo['l']-46,p.get('font','系统'))
    y=geo['floor']-12;rects=[]
    for img,sz in reversed(im):
        h,w=img.shape[:2];x=(geo['w']-w)//2
        rects.append((img,sz,x,y-h));y-=h+19
    return rects
def draw(show,p,row,t):
    from portrait import put
    sub=show.caps[max(0,bisect.bisect_right(show.times,t)-1)]['text']
    blocks=shapes(show.job,row,sub)
    for im,size,x,y in blocks:
        h,w=im.shape[:2]
        roi=p[y-9:y+h+9,x-19:x+w+19]
        cv2.addWeighted(roi,.16,np.full_like(roi,(29,24,14)),.84,0,dst=roi)
        put(p,im,x,y);show.minfont=min(size,show.minfont)
    return blocks
def bottom(d,row):
    g=layout(d,options(d,row))
    return g['floor']-int(2*(options(d,row).get('size',62)+35))-24
