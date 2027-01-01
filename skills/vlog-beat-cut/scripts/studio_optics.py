"""Recover framing from features on the product, not the moving hands around it."""
import subprocess as sp

import cv2 as cv
import numpy as np
from cutlist import FPS
from lettering import W,H
from picture import cube
from scout import FF,SAFE
from studio_plan import RULES


def read_take(file,meta,s,folder):
    scale=min(1,1920/max(meta['w'],meta['h']))
    w,h=[round(meta[k]*scale/2)*2 for k in ('w','h')]
    freeze='freeze_of' in s
    n=1 if freeze else s['frames']
    space=':in_color_matrix=bt2020' if meta['hdr'] else ''
    vf=f'fps={FPS},scale={w}:{h}:flags=lanczos{space}'+cube(meta['hdr'],folder)+',format=bgr24'
    start=s['source_start'] if freeze else s['start']
    if freeze:vf+=f",select=eq(n\\,{s['anchor']})"
    cmd=[*FF,*SAFE,'-ss',str(start),'-i',str(file),'-map','0:v:0','-an',
         '-vf',vf,'-frames:v',str(n),'-f','rawvideo','-']
    # Limit allocations when a phone delivers very wide or 4K material.
    result=np.empty((n,h,w,3),np.uint8)
    with sp.Popen(cmd,stdout=sp.PIPE,cwd=folder,bufsize=6*w*h) as p:
        try:
            for row in result:
                if p.stdout.readinto(row)!=w*h*3:raise ValueError('实拍时段缺帧，请核对原片。')
            if p.wait(timeout=45):raise ValueError('原片解码失败。')
        finally:
            if p.poll() is None:p.kill()
    return result


def track(frames,s):
    n,h,w=frames.shape[:3]
    k=540/max(w,h)
    ww,hh=round(k*w),round(k*h)
    gray=[cv.cvtColor(cv.resize(a,(ww,hh),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY) for a in frames]
    left,top,right,bottom=np.array(s['source_box'])*[ww,hh,ww,hh]
    ctr=np.array([(left+right)/2,(top+bottom)/2])
    anchor=s['anchor']
    path=np.tile(ctr,(n,1));hits=0
    # Track in both directions from the verified observation. Freeze framing if anchors fail.
    for direction in (1,-1):
        for i in range(anchor+direction,n if direction>0 else -1,direction):
            j=i-direction
            path[i]=path[j]
            x,y=path[j]
            rx,ry=(right-left)*.43,(bottom-top)*.43
            mask=np.zeros_like(gray[j])
            cv.rectangle(mask,(int(x-rx),int(y-ry)),(int(x+rx),int(y+ry)),255,-1)
            pts=cv.goodFeaturesToTrack(gray[j],120,.008,5,mask=mask)
            if pts is None or len(pts)<6:continue
            f,ok,_=cv.calcOpticalFlowPyrLK(gray[j],gray[i],pts,None,winSize=(21,21))
            rev,back,_=cv.calcOpticalFlowPyrLK(gray[i],gray[j],f,None,winSize=(21,21))
            usable=(ok.ravel()>0)&(back.ravel()>0)&(np.linalg.norm((rev-pts).reshape(-1,2),axis=1)<1.35)
            if usable.sum()<5:continue
            a,inliers=cv.estimateAffinePartial2D(pts[usable],f[usable],ransacReprojThreshold=2.6)
            if a is None or inliers.sum()<max(5,.48*usable.sum()) or not .86<np.linalg.norm(a[0,:2])<1.15:continue
            delta=a@np.r_[x,y,1]-path[j]
            if np.linalg.norm(delta)>min(ww,hh)*.19:continue
            path[i]+=delta; hits+=1
    path=cv.GaussianBlur(path,(1,11),sigmaX=2.1,borderType=cv.BORDER_REPLICATE)
    path=np.clip(path/[ww,hh],.01,.99)
    s['track']=path.round(5).tolist()
    s['stability']={'method':'subject-flow' if hits else 'anchor','confidence':round(hits/(n-1),3)}
    return path


def bounds(pic,box):
    h,w=pic.shape[:2]
    l,t,r,b=np.rint(np.array(box)*[w,h,w,h]).astype(int)
    return pic[t:b,l:r]


def grade(frames,s):
    # Once per take, using robust quantiles. Avoid brightness pumping across frames.
    sample=np.concatenate([cv.resize(m,(216,216),interpolation=cv.INTER_AREA)
                           for m in frames[::max(1,len(frames)//7)]])
    mono=cv.cvtColor(sample,cv.COLOR_BGR2GRAY)
    lo,hi=np.percentile(mono,[2,96])
    low=min(34,max(1,lo-3));high=min(250,max(78,hi*1.08))
    if np.median(mono)<52:high=max(72,high*.80)
    x=(np.arange(256)-low)/(high-low)
    y=np.interp(x,[-1,0,.06,.19,.4,.62,.85,1,1.6],[2,7,16,56,118,172,213,233,250])
    s['luma_bounds']=[int(low),int(high)]
    sat=RULES['detail_saturation' if s['close'] else 'saturation']
    if s['style']!='C':sat=.65
    warm=s['warm']+(10 if s['style']=='B' else 0)
    lut=y.clip(0,255).astype('uint8')
    def paint(src):
        bw=cv.cvtColor(src,cv.COLOR_BGR2GRAY)
        mapped=cv.LUT(bw,lut)
        mapped=cv.addWeighted(mapped,1.55,cv.GaussianBlur(mapped,(0,0),1.6),-.55,0)
        fill=cv.resize(cv.GaussianBlur(cv.resize(mapped,(144,192)),(0,0),1.8),mapped.shape[::-1])
        mapped=cv.addWeighted(mapped,1.19,fill,-.19,0)
        base=cv.merge([cv.convertScaleAbs(mapped,alpha=g,beta=2)
                       for g in (1.056-warm*.005,1.014,.982+warm*.005)])
        chroma=cv.subtract(src,cv.cvtColor(bw,cv.COLOR_GRAY2BGR),dtype=cv.CV_16S)
        return cv.addWeighted(base,1,chroma,sat,0,dtype=cv.CV_8U)
    return paint


def frame_views(frames,s):
    n,h,w=frames.shape[:3]
    path=track(frames,s);paint=grade(frames,s)
    l,t,r,b=s['source_box']
    fill=RULES['close_fill' if s['close'] else 'wide_fill']
    cw=min(w,max(w*(r-l)/fill,h*(b-t)/.95,min(w,h*.55),min(600,w)))
    if s['close']:cw=max(min(w,526),cw*.91)
    s['view_width']=round(cw/w,5)
    # Keep the real edges. Only diffuse the room, never mirror the product.
    xx=np.arange(W,dtype=np.float32)
    yy=np.arange(H,dtype=np.float32)[:,None]
    vign=np.clip(1.09-.22*((xx-520)/622)**2-.32*((yy-942)/924)**2,.36,1)
    center=np.clip(1.52-((xx-540)/790)**2-((yy-950)/758)**2,.34,1)
    vign*=center
    for j,(x,y) in enumerate(path):
        t0=j/(n-1)
        zoom=1+.052*(t0*t0*(3-2*t0))
        sc=W/cw*zoom
        tx,ty=W*.5-sc*w*x,H*.495-sc*h*y
        if sc*w>=W:tx=np.clip(tx,W-w*sc,0)
        if sc*h>=H:ty=np.clip(ty,H-h*sc,0)
        view=cv.warpAffine(frames[j],np.float32([[sc,0,tx],[0,sc,ty]]),(W,H),
                        flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        pic=paint(view)
        dy=np.minimum(yy-ty,ty+h*sc-yy)
        ramp=np.clip(dy/min(h*sc*.16,168),0,1).astype('f')
        m=vign*ramp*ramp*(3-2*ramp)
        soft=cv.GaussianBlur(cv.resize(pic,(38,66),interpolation=cv.INTER_AREA),(0,0),4.3)
        soft=cv.addWeighted(soft,.22,soft,0,12)
        bg=cv.resize(soft,(W,H))
        yield cv.blendLinear(pic,bg,m,1-m)


def isolate(pic,box,outline=None):
    """Extraction from a verified frame. Conservative editorial inset if separation is uncertain."""
    h,w=pic.shape[:2]
    l,t,r,b=np.rint(np.array(box)*[w,h,w,h]).astype(int)
    x0,y0=max(l-22,0),max(t-22,0)
    raw=pic[y0:b+22,x0:r+22]
    if outline:
        pts=np.rint(np.array(outline)*[w,h]-[x0,y0]).astype(np.int32)
        mask=cv.fillPoly(np.zeros(raw.shape[:2],np.uint8),[pts],255,lineType=cv.LINE_AA)
        if np.mean(mask)<48:raise ValueError('轮廓没有覆盖产品，请重新看样。')
        return raw,cv.GaussianBlur(mask,(0,0),1.8),'outline'
    k=min(1,580/max(raw.shape[:2]))
    small=cv.resize(raw,None,fx=k,fy=k,interpolation=cv.INTER_AREA)
    sh,sw=small.shape[:2]
    x,y,ww,hh=[int(z*k) for z in (l-x0,t-y0,r-l,b-t)]
    rect=(max(1,x),max(1,y),min(sw-x-2,ww),min(sh-y-2,hh))
    mask=np.zeros((sh,sw),np.uint8)
    cv.setRNGSeed(271)
    # An unseeded cut often drops the two ends of a dark device against a dark case.
    a,bx,c,d=rect
    margin=.055 if ww>hh*1.62 else .15
    mx,my=max(1,int(c*margin)),max(1,int(d*margin))
    mask[bx:bx+d,a:a+c]=cv.GC_PR_FGD
    mask[bx+my:bx+d-my,a+mx:a+c-mx]=cv.GC_FGD
    try:
        cv.grabCut(small,mask,None,None,None,4,cv.GC_INIT_WITH_MASK)
    except cv.error:
        mask.fill(0)
    contours=cv.findContours(((mask&1)*255).astype(np.uint8),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
    if contours:
        c=max(contours,key=cv.contourArea)
        _,_,cw,ch=cv.boundingRect(c)
        fill=cv.contourArea(c)/(ww*hh)
        hull=cv.contourArea(cv.convexHull(c))
        strong=fill>.90 if ww>hh*1.62 else fill>.59
        if strong and cv.contourArea(c)>.84*hull and cw>ww*.87 and ch>hh*.84:
            m=cv.drawContours(np.zeros_like(mask),[c],-1,255,-1,cv.LINE_AA)
            m=cv.resize(m,(raw.shape[1],raw.shape[0]))
            return raw,cv.GaussianBlur(m,(0,0),1.55),'foreground'
    cut=pic[t:b,l:r]
    mh,mw=cut.shape[:2]
    m=np.zeros((mh,mw),np.uint8)
    radius=max(2,round(min(mh,mw)*(.16 if mw>mh*1.62 else .070)))
    cv.rectangle(m,(radius,radius),(mw-radius-1,mh-radius-1),255,-1)
    m=cv.dilate(m,cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*radius+1,2*radius+1)))
    return cut,cv.GaussianBlur(m,(0,0),1.25),'framed'

