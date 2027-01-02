"""Camera clips have priority. Always copy original picture and movements from the corresponding frame."""
from screen import *
class Camera:
    def __init__(self,folder):
        self.root=Path(folder)
        self.f=-1;self.cap=cv2.VideoCapture(str(Path(folder)/'camera.mp4'))
        if not self.cap.isOpened():raise ValueError('无法打开原画')
    def get(self,f):
        if self.f!=f:
            if f!=self.f+1:self.cap.set(cv2.CAP_PROP_POS_FRAMES,f)
            ok,self.im=self.cap.read()
            if not ok or abs(self.cap.get(cv2.CAP_PROP_POS_FRAMES)-1-f)>.51:raise ValueError('原片未读到同位画面')
            self.f=f
        return self.im
    def image(self,f,w,h,zoom=1):
        im=self.get(f);hh,ww=im.shape[:2]
        if .8<(ww/float(hh))/(w/h)<1.28:return cover(im,w,h,max(1.,zoom),py=.2)
        back=cv2.convertScaleAbs(cover(cv2.GaussianBlur(cv2.resize(im,(45,45)),(11,11),3),w,h),alpha=.37)
        scale=min(h/hh,w/ww)
        iw,ih=round(ww*scale),round(hh*scale)
        y=(h-ih)//2;x=(w-iw)//2
        back[y:y+ih,x:x+iw]=cv2.resize(im,(iw,ih))
        return back
    def panel(self,f,w,h,cue):
        """Keep a single face in a stable crop. Decline ambiguous compositions."""
        im=self.get(f);hh,ww=im.shape[:2]
        if not hasattr(self,'seats'):self.seats={}
        k=(cue,w,h)
        if k not in self.seats:
            detector=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
            scale=420/max(ww,hh)
            mini=cv2.cvtColor(cv2.resize(im,None,fx=scale,fy=scale),cv2.COLOR_BGR2GRAY)
            faces=detector.detectMultiScale(mini,1.1,5,minSize=(34,34))
            self.seats[k]=None
            if len(faces)==1 and hh>ww:
                x,y,a,b=[float(v)/scale for v in faces[0]]
                ht=round(ww*h/w)
                top=max(0,min(hh-ht,round(y+.5*b-ht*.43)))
                if y-top>=.09*ht and y+b-top<.88*ht and 1.48*b<=ht<hh:
                    self.seats[k]=top,ht
        bounds=self.seats[k]
        if bounds:
            top,ht=bounds
            return cv2.resize(im[top:top+ht],(w,h),interpolation=cv2.INTER_AREA)
    def horizontal(self,p,f,s,z):
        mode=s['mode'];left=s['side']=='left'
        if mode=='full':p[:]=self.image(f,W,H,max(1,z/.801))
        elif mode!='off':
            w,h=(376,494) if mode=='small' else (481,768) if s['layout']=='explainer' else (622,818)
            x=53 if left else W-w-53;y=475-h//2
            if mode=='small':y={'high':138,'mid':227,'low':353}.get(s.get('anchor'),y)
            fill(p,x-5,y-5,w+10,h+10,ice)
            overlay(p,self.image(f,w,h),x,y)
