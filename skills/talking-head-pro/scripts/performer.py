"""A calibrated 3-D relief rig for one fictional cast, or live footage via the standard timeline.
No hand generation. Audio drives the articulators; blinks and breathing continue across edits."""
from pathlib import Path
from source import sha,read
import math,ctypes as ct,functools
import cv2,numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import gaussian_filter,gaussian_filter1d
from scipy.spatial.transform import Rotation
def s(x):
 x=np.clip(x,0.,1.);return x*x*(3.-2.*x)
def g(x,y,w):return math.exp(-.5*((x-y)/w)**2)
@functools.lru_cache(2)
def block(start):
 with np.load(where/('chunk-%07d.npz'%start),allow_pickle=False) as d:
  ids=d['ids'];patch=d['patch']
  if len(ids)!=len(patch) or ids[0]!=start or not (np.diff(ids)==hop).all():raise ValueError('缺口型帧')
  return patch
def lips(f):
 anchor=f//600*600;seq=block(anchor)
 j,frac=divmod(f-anchor,hop)
 if j>=len(seq):raise ValueError('口型驱动短于节目')
 p=seq[j]
 if frac and j+1<len(seq):p=cv2.addWeighted(p,1-frac/hop,seq[j+1],frac/hop,0)
 elif frac and f+hop-frac<frames:p=cv2.addWeighted(p,1-frac/hop,block(anchor+600)[0],frac/hop,0)
 roi=cv2.remap(p,lx,ly,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype('float32')
 roi+=np.clip(np.mean(base[rim]-roi[rim],axis=0),-15,15)
 roi+=.66*(roi-cv2.GaussianBlur(roi,(0,0),1.5))
 return roi

def init(root,driver,binary,power,voice_sha):
 global where,tex,pts,h,w,hop,frames,raster,energy,blink_at
 root=Path(root);where=Path(driver);cfg=read(root/'presenter.json');bind=read(where/'binding.json')
 if not cfg.get('approved') or cfg['kind']!='fictional' or sha(root/'presenter.png')!=cfg['sha256'] or bind['art']!=cfg['sha256'] or bind['voice']!=voice_sha:raise ValueError('角色或声音绑定不符')
 if bind['box']!=[369,123,783,767] or bind['fps']!=25:raise ValueError('角色需要独立标定')
 hop=bind['hop'];frames=len(power);energy=gaussian_filter1d(np.asarray(power,np.float32),1.46)
 tex=cv2.imread(str(root/'presenter.png'),-1);pts=np.load(root/'mesh.npy',allow_pickle=False);h,w=tex.shape[:2]
 if (h,w)!=(1402,1122) or pts.shape!=(478,3) or not np.isfinite(pts).all():raise ValueError('无效角色网格')
 raster=ct.CDLL(str(Path(binary).resolve())).project
 raster.argtypes=[ct.c_void_p,ct.c_int,ct.c_int,ct.c_int,ct.c_int,ct.c_void_p,ct.c_void_p,ct.c_float];raster.restype=None
 block.cache_clear()
 rng=np.random.default_rng(728);b=np.cumsum(rng.uniform(2.7,6.3,int(frames/60)+4))
 blink_at=np.zeros(frames+9,np.float32)
 for t in b:
  if t*25>=frames-8:break
  k=int(t*25);k+=int(np.argmin(energy[k:k+8]))
  blink_at[k:k+7]=[.08,.54,.96,1.,.65,.28,.06]
 calibrate()
def calibrate():
 global X,Y,rows,cols,x0,y0,z0,head,jaw,lower,outer,cheek,browL,browR,lowerLid,tail,light_x,light_y,cover,rim,base,lx,ly
 # Compute a face relief in camera space. Hair, skull, neck, blazer have separate depth and weights.
 X,Y=np.meshgrid(np.linspace(0,w-1,121,dtype='float32'),np.linspace(0,h-1,151,dtype='float32'))
 rows,cols=X.shape
 def gaussian(x,y,sx,sy):return np.exp(-.5*(((X-x)/sx)**2+((Y-y)/sy)**2))
 skull=np.sqrt(np.maximum(0,1-((X-561)/370)**2-((Y-410)/446)**2))*262-210
 hair=skull+32*gaussian(295,387,109,298)-24*gaussian(808,692,76,82)
 torso=-170-130*((X-561)/565)**2+45*gaussian(560,1150,500,190)
 neck=s((Y-716)/186)
 zbase=hair*(1-neck)+torso*neck
 js=LinearNDInterpolator(pts[:468,:2],pts[:468,2])(X,Y)
 edge=np.isfinite(js)
 weight=gaussian_filter(edge.astype('float32'),2)
 skin=gaussian_filter(np.nan_to_num(js),1.34)/np.maximum(.00001,gaussian_filter(edge.astype('float32'),1.34))
 Z=(skin*weight+zbase*(1-weight)).astype('float32')
 head=s((913-Y-54*gaussian(592,920,101,80))/123)
 Z+=38*gaussian(600,865,145,103)
 # Unproject at neutral depth so the calibrated portrait matches frame zero.
 XX=(X-561)*(1-Z/3000)
 YY=(Y-515)*(1-Z/3000)
 x0=XX;y0=YY;z0=Z+136
 dzy,dzx=np.gradient(gaussian_filter(Z,2),9.32)
 light_x=dzx/np.sqrt(1+dzx*dzx+dzy*dzy)
 light_y=dzy/np.sqrt(1+dzx*dzx+dzy*dzy)
 jaw=s((Y-622)/100)*s((858-Y)/85)*np.exp(-((X-583)/167)**4)
 lower=gaussian(584,655,73,16)
 outer=gaussian(498,615,30,30)+gaussian(661,611,30,30)
 cheek=gaussian(478,564,64,55)+gaussian(691,554,62,57)
 browL=gaussian(478,361,52,24);browR=gaussian(670,354,52,24)
 lowerLid=gaussian(479,440,42,14)+gaussian(665,435,42,14)
 # UV region for the talking face. Only the phoneme-dependent region uses MuseTalk.
 labial=gaussian(584,631,61,31)
 move_lip=(s((Y-626+.046*(X-582))/15)-.35)*labial
 tail=171*s((Y-1160)/244)
 ux,uy=np.meshgrid(np.arange(424,741,dtype='float32'),np.arange(548,740,dtype='float32'))
 mx=(ux-582)/147;my=(uy-638+.046*(ux-582))/98
 cover=s((1.-np.sqrt((mx**2+my**2)))/.335)[...,None]
 # Chroma and local light are matched in an annulus outside the lips.
 rim=((abs(mx)>.65)&(abs(mx)<.9)&(abs(my)<.46))|((my>.70)&(my<.85)&(abs(mx)<.4))
 base=tex[548:740,424:741,:3].astype('float32')

 lx=(ux-369)*256/414.-24
 ly=(uy-123)*256/644.-153
# Upper and lower eyelids travel over the stationary cornea. Rim lashes stay at the edge.
def eyegeo(cx,cy,side):
 x,y=np.meshgrid(np.arange(cx-76,cx+76,dtype='float32'),np.arange(cy-51,cy+56,dtype='float32'))
 d=side*(x-cx)/47
 arch=np.maximum(0,1.-d*d)
 edge=cy+6+5*d
 upper=edge-25*arch
 bottom=edge+11*arch
 return x,y,d,upper,bottom,arch
eyes=[eyegeo(482,416,1),eyegeo(668,411,-1)]
def eyelids(dst,B,look,dy):
 for k,(x,y,d,u,b,arch) in enumerate(eyes):
  blink=max(0,min(1,B*(1 if k==0 else 1.012)))
  dilation=np.exp(-((d/1.05)**6))
  top=u+blink*((b-u)*.90+4.4*arch)
  low=b-blink*(b-u)*.095
  f=s((y-u+30)/22)*s((u+48-y)/15)*dilation
  tx=x-look*f;ty=y-dy*f
  if blink>.035:
   # model lid roll by keeping a nearly fixed lash band, while stretching the fold
   shift=(top-u)*s((y-u+36)/np.maximum(8,top-u+29))
   band=(y<top+2.6)&(abs(d)<1.05)
   ty=np.where(band,y-shift,np.where((y>low-1)&(abs(d)<1.01),y+blink*(b-u)*.095*s((b+24-y)/16),ty))
   tx=np.where(band,x,tx)
  chip=cv2.remap(tex,tx.astype('float32'),ty.astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
  y0=int(y[0,0]);x0=int(x[0,0]);dst[y0:y0+y.shape[0],x0:x0+x.shape[1]]=chip

def draw(f,sz,phase,ask=False,compact=False):
 t=f/25;sn=math.sin
 op=min(1.,float(energy[f])*1.23)
 tilt=g(phase,.64,.27)*(1 if ask else .22)
 yaw=1.62*sn(1.71*t)+.93*sn(.745*t+1.6)+.71*sn(2.17*t)+tilt
 pitch=.98*sn(1.84*t-.5)+.84*sn(3.3*t+1)-.78*tilt+.62*(op-.6)
 roll=.87*sn(1.35*t+.6)+.74*sn(.67*t)+.52*tilt
 brow=.23*sn(t*2.1)+.68*tilt+.18*op
 lean=5.2*sn(.77*t)+2.55*sn(t*1.86)
 smile=.14+.24*(1-op)
 ty=7.7*jaw*op+1.4*lower*op-4.2*outer*smile-2.7*cheek*op
 ty-=(browL*(9*brow+1.3*math.sin(t*2.2))+browR*7.3*brow)+2.42*lowerLid*smile
 tx=(X-575)*(.022*smile*outer+.007*op*cheek)
 H0=np.stack([x0+tx,y0+ty,z0-jaw*op*1.8],axis=2)
 rotate=Rotation.from_euler('xyz',[-pitch,yaw,roll],degrees=True).as_matrix().astype('float32')
 moved=H0@rotate.T
 # Hip and neck use different skinning weights. Inhalation and head lean are not locked together.
 breath=math.cos(2.04*t+.6);swing=.27*math.sin(1.7*t)+lean*.038
 sv=np.stack([x0-(y0-636)*swing*.009,y0+(x0*.0042*swing)-breath*4.7,z0+breath*6],axis=-1)
 sv[:,:,0]+=lean*.72
 mesh=sv+(moved-sv)*head[...,None]
 mesh[:,:,0]+=561+lean+3.6*math.sin(t*2.2)
 mesh[:,:,1]+=515+(.75*breath+pitch*1.05)*head
 mesh[:,:,2]+=(-136+lean*.84)
 mesh[:,:,1]+=tail
 lit=1+np.clip(((yaw*light_x-pitch*light_y)*.0098)*head,-.045,.045)
 verts=np.dstack((mesh,X,Y,lit)).astype('float32',order='C')

 HH,WW=round((1360 if not compact else 1150)*sz),round((w+96)*sz)
 uv=np.full((HH,WW,2),-10,dtype='float32');light=np.ones((HH,WW),dtype='float32')
 raster(verts.ctypes.data,rows,cols,WW,HH,uv.ctypes.data,light.ctypes.data,sz)
 texture=tex.copy();roi=lips(f)
 texture[548:740,424:741,:3]=np.clip(base+cover*(roi-base)*min(1.,op*3.8+.08),0,255).astype('uint8')
 eyelids(texture,float(blink_at[f]),-yaw*.85+.38*sn(t*3.7),-pitch*.66)
 pic=cv2.remap(texture,uv,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
 if not compact:
  for k in range(3):pic[:,:,k]=cv2.multiply(pic[:,:,k],light,dtype=cv2.CV_8U)
 return pic
