"""Native-resolution typography and a safe media reader. Colors in OpenCV BGR."""
import math,re,glob,functools,os
from pathlib import Path
import numpy as np,cv2
from PIL import Image,ImageFont,ImageDraw
from source import read
cv2.setNumThreads(1)
W,H=1920,1080
ivory=(237,247,254);gold=(75,197,255);ice=(207,225,102);ink=(28,23,11);snow=(255,255,255)
cache=functools.lru_cache
def clamp(x):return min(1.,max(0.,x))
def ease(x):
 x=clamp(x);return x*x*(3.-2.*x)
def scroll(x):return 1-(1-clamp(x))**3
def overlay(pic,data,x,y,opacity=1.):
 x,y=round(x),round(y);h,w=data.shape[:2]
 if opacity<=0 or y>=H or x>=W or x+w<1 or y+h<1:return
 l,t=max(0,x),max(0,y);r,b=min(W,x+w),min(H,y+h)
 if r<=l or b<=t:return
 d=pic[t:b,l:r];u=data[t-y:b-y,l-x:r-x]
 if u.shape[2]==3:
  if opacity==1:d[:]=u
  else:cv2.addWeighted(u,opacity,d,1-opacity,0,dst=d)
  return
 a=u[:,:,3]
 if opacity!=1:a=cv2.convertScaleAbs(a,alpha=opacity)
 mask=cv2.merge((a,a,a))
 cv2.add(cv2.multiply(d,cv2.bitwise_not(mask),scale=1/255.),cv2.multiply(u[:,:,:3],mask,scale=1/255.),dst=d)
def fill(pic,x,y,w,h,color,a=1.):
 x,y,w,h=map(round,(x,y,w,h));a=clamp(a)
 if w<1 or h<1 or x+w<0 or y+h<0 or x>=W or y>=H:return
 d=pic[max(0,y):min(H,y+h),max(0,x):min(W,x+w)]
 if not d.size:return
 if a==1:d[:]=color
 else:cv2.addWeighted(d,1-a,np.full_like(d,color),a,0,dst=d)
def rule(pic,x,y,xx,yy,col,width=4):
 cv2.line(pic,(round(x),round(y)),(round(xx),round(yy)),col,width,cv2.LINE_AA)
def dot(pic,x,y,r,c,w=-1):cv2.circle(pic,(round(x),round(y)),round(r),c,w,cv2.LINE_AA)
@cache(90)
def face(sz):
 paths=glob.glob('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/**/AssetData/PingFang.ttc',recursive=True)
 if paths:return ImageFont.truetype(paths[0],sz,index=11)
 for p in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc','C:/Windows/Fonts/msyhbd.ttc']:
  if Path(p).exists():return ImageFont.truetype(p,sz,index=2 if 'Noto' in p else 0)
 raise ValueError('请安装简体中文粗体字库')
@cache(240)
def glyph(s,sz,color,maximum,stroke):
 f=face(sz);margin=stroke+4
 if f.getlength(s)>maximum-2*margin:
  sz=int(sz*(maximum-2*margin)/f.getlength(s));f=face(sz)
 x0,y0,x1,y1=f.getbbox(s)
 if sz<40:raise ValueError('文案拥挤，请在排版层分行 '+s)
 w=x1-x0+2*margin;h=y1-y0+2*margin
 im=Image.new('RGBA',(w,h),(0,0,0,0));p=ImageDraw.Draw(im)
 p.text((margin-x0,margin-y0),s,font=f,fill=(*color,255),stroke_width=stroke,stroke_fill=(14,11,6,240))
 return np.asarray(im),sz
def title(pic,s,x,y,size=72,color=ivory,cap=1560,a=1.,align='center',stroke=1):
 if not s or a<=0:return 0
 data,sz=glyph(s,int(size),color,int(cap),int(stroke));h,w=data.shape[:2]
 px=x-w*(.5 if align=='center' else 1 if align=='right' else 0)
 if px<-1 or px+w>W+1 or y-h*.5<0 or y+h*.5>H:raise ValueError(('标题越界',s,px,y,w))
 overlay(pic,data,px,y-h/2,a)
 return sz
def lines(s,cap):
 if not s:return []
 if len(s)<=cap:return [s]
 count=math.ceil(len(s)/cap);ideal=math.ceil(len(s)/count)
 pick=min(range(max(2,len(s)-(count-1)*cap),min(cap,len(s)-1)+1),key=lambda k:abs(ideal-k)-2*(s[k-1] in '，。？、')+1*(s[k] in '的了。？！、，'))
 return [s[:pick].rstrip('，。')]+lines(s[pick:],cap)
def paragraph(pic,s,x,y,size,cap,col=ivory,a=1.,limit=9,align='center'):
 rows=lines(s,limit)
 for j,u in enumerate(rows):
  title(pic,u,x,y+(j-(len(rows)-1)/2)*size*1.26,size,col,cap,a,align)
def subtitle(pic,s):
 s=s.strip().strip('，。；：、, ')
 if not s:return
 data,sz=glyph(s,66,snow,1610,2);h,w=data.shape[:2]
 y=956
 fill(pic,(W-w)//2-23,y-51,w+46,102,(16,12,7),.9)
 overlay(pic,data,(W-w)//2,y-h/2)
 return sz
def cover(im,w,h,z=1.,px=.5,py=.5):
 a,b=im.shape[:2];scale=max(w/b,h/a)*z;ww=min(b,round(w/scale));hh=min(a,round(h/scale))
 l=max(0,min(b-ww,round((b-ww)*px)));t=max(0,min(a-hh,round((a-hh)*py)))
 return cv2.resize(im[t:t+hh,l:l+ww],(int(w),int(h)),interpolation=cv2.INTER_LINEAR if scale>1 else cv2.INTER_AREA)
class Plates:
 def __init__(self,index):
  self.root=Path(index).resolve().parent;self.items={r['id']:r for r in read(index)}
  self.set=cover(cv2.imread(str(self.root/'studio.png')),W,H) if (self.root/'studio.png').is_file() else np.full((H,W,3),(58,43,22),np.uint8)
  self.dim=cv2.convertScaleAbs(self.set,alpha=.42)
  self.cap=None;self.key=None;self.last=-1
  self.grid=cv2.GaussianBlur(cv2.resize(cv2.resize(self.dim,(96,54)),(W,H)),(9,9),0)
  self.grid=cv2.addWeighted(self.grid,.62,np.full_like(self.grid,(42,34,16)),.38,0)
  for x in range(0,W,58):rule(self.grid,x,0,x,1080,(38,33,19),1)
  for y in range(0,H,58):rule(self.grid,0,y,1920,y,(38,33,19),1)
 @cache(26)
 def still(self,k):
  r=self.items[k];im=cv2.imread(str(self.root/r['file']));h,w=im.shape[:2]
  j,n,m=r.get('grid',[0,1,1]);x=j%n;y=j//n;b=6 if n*m>1 else 0
  return im[y*h//m+b:(y+1)*h//m-b,x*w//n+b:(x+1)*w//n-b].copy()
 def get(self,k,ms):
  r=self.items[k]
  if r['kind']=='still':return self.still(k)
  if self.key!=k:
   if self.cap is not None:self.cap.release()
   self.cap=cv2.VideoCapture(str(self.root/r['file']));self.key=k;self.last=-1;self.im=None
  cap=self.cap
  j=int((ms%r['ms'])*cap.get(cv2.CAP_PROP_FPS)/1000.)
  j=min(j,int(cap.get(cv2.CAP_PROP_FRAME_COUNT))-2)
  if j==self.last and self.im is not None:return self.im
  if j<self.last or j>self.last+4:cap.set(cv2.CAP_PROP_POS_FRAMES,max(0,j))
  else:
   for _ in range(self.last+1,j):cap.grab()
  ok,self.im=cap.read()
  if not ok:raise ValueError('解码失败 '+k)
  self.last=j
  return self.im
 @cache(80)
 def tile(self,k,w,h):
  return cover(self.get(k,0),w,h)
 def photo(self,k,ms,w,h,progress):
  a=self.items[k];img=self.get(k,ms)
  if a['kind']=='video':return cover(img,w,h)
  if img.shape[1]/img.shape[0]<w/h*.90:
   plate=self.grid[:h,:w].copy();sw=int(h*img.shape[1]/img.shape[0])
   x=(w-sw)//2
   plate[:,x:x+sw]=cv2.resize(img,(sw,h),interpolation=cv2.INTER_CUBIC)
   for p in [x-4,x+sw+2]:rule(plate,p,0,p,h-1,ivory,4)
   return plate
  return cover(img,w,h,1+.044*progress,.49+.05*progress)
