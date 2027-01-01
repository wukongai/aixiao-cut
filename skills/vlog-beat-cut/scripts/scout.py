"""Probe local files, score unstaged movement and retain real action."""
from pathlib import Path
import hashlib, json, math, subprocess as sp
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2

cv2.setNumThreads(1)
RATE = 10
SAFE = ['-protocol_whitelist','file,pipe','-format_whitelist','mov,matroska,webm,avi,mpegts,mpeg,asf,flv']
FF = ['ffmpeg','-nostdin','-v','error','-xerror','-filter_threads','2','-threads','3']
FORMATS = {'.mp4','.mov','.m4v','.mkv','.webm','.avi','.mts','.m2ts'}


def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as fp:
        for block in iter(lambda:fp.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def sources(root,short_roll=False):
    files=sorted((p for p in root.iterdir() if not p.name.startswith('.') and p.suffix.lower() in FORMATS),key=lambda p:p.name.casefold())
    if not (1 if short_roll else 5)<=len(files)<=12: raise ValueError('请选择含 5–12 段实拍的文件夹，当前找到 %s 段。'%len(files))
    if any(p.is_symlink() or not p.is_file() for p in files): raise ValueError('素材应为本目录的普通视频文件。')
    return files


def probe(file):
    cmd=['ffprobe','-v','error',*SAFE,'-show_entries',
         'stream=width,height,codec_type,duration,color_transfer:stream_side_data=rotation:format=duration','-of','json',str(file)]
    data=json.loads(sp.check_output(cmd,timeout=22,stderr=sp.PIPE))
    v=next((x for x in data['streams'] if x['codec_type']=='video'),None)
    if not v: raise ValueError('缺少画面 '+file.name)
    w,h=v['width'],v['height']
    if any(abs(s.get('rotation',0))%180==90 for s in v.get('side_data_list',[])): w,h=h,w
    seconds=float(v.get('duration',data.get('format',{}).get('duration',0)))
    if not 1.2<seconds<=60 or min(w,h)<240 or w*h>36000000:
        raise ValueError('请给出可用短片，建议每段 3–10 秒，最长 60 秒。请检查 '+file.name)
    transfer=v.get('color_transfer','')
    hdr=transfer if transfer in ('smpte2084','arib-std-b67') else ''
    return dict(name=file.name,w=w,h=h,hdr=hdr,seconds=seconds,audio=any(x['codec_type']=='audio' for x in data['streams']),sha=digest(file))


def travel(a,b):
    """Ignore parallax and moving foreground unless features span the frame."""
    pts=cv2.goodFeaturesToTrack(a,154,.008,7)
    zero=(0.,0.,0.,0.)
    if pts is None or len(pts)<9: return zero
    q,ok,_=cv2.calcOpticalFlowPyrLK(a,b,pts,None,winSize=(17,17),maxLevel=3)
    ok=ok.ravel()>0
    if ok.sum()<9:return zero
    src=pts[ok].reshape(-1,2)
    t,ids=cv2.estimateAffinePartial2D(src,q[ok],ransacReprojThreshold=1.7,maxIters=200)
    if t is None or not .951<np.linalg.norm(t[0,:2])<1.051:return zero
    center=np.array([a.shape[1]/2,a.shape[0]/2])
    spread=np.ptp(src[ids.ravel()>0],axis=0)/(center*2)
    confidence=float(ids.sum()/len(pts)*min(1,np.prod(spread)/.33))
    delta=(t@np.r_[center,1]-center)/min(a.shape)
    return float(delta[0]),float(delta[1]),float(math.atan2(t[1,0],t[0,0])),confidence


def track_changes(motion):
    data=np.asarray(motion,float)
    steps=data[:,:3].copy()
    valid=(data[:,3]>.51)&(np.abs(steps[:,:2]).max(axis=1)<.115)&(abs(steps[:,2])<.072)
    steps[~valid]=0
    # A steady pan has zero second difference. Avoid linking unreliable estimates.
    accel=np.linalg.norm(np.diff(steps,prepend=steps[:1],axis=0),axis=1)
    accel[~(valid & np.r_[False,valid[:-1]])]=0
    return accel*1000,valid


def scan(file):
    try:
        info=probe(file)
        ratio=info['w']/info['h']
        w,h=(288,max(60,2*round(144/ratio))) if ratio>=1 else (max(80,2*round(170*ratio)),340)
        size=w*h
        frames=sp.check_output([*FF,*SAFE,'-i',str(file),'-map','0:v:0','-an','-t',str(info['seconds']),
            '-vf',f'fps={RATE},scale={w}:{h}:flags=area,format=gray','-f','rawvideo','-'],timeout=165,stderr=sp.PIPE)
        shots=np.frombuffer(frames,np.uint8).reshape(-1,h,w)
        if len(shots)<RATE: raise ValueError('有效画面太短 '+file.name)
        stats=[];motion=[];action=[]
        for k,frame in enumerate(shots):
            prev=shots[max(0,k-1)]
            dx,dy,theta,conf=travel(prev,frame)
            motion.append((dx,dy,theta,conf))
            delta=cv2.absdiff(frame,prev).astype('float32')
            sharp=float(cv2.Laplacian(frame,cv2.CV_32F).var())
            contrast=float(frame.std())
            # Local motion locates e.g. a pour or a hand. Fall back to a centered crop.
            detail=cv2.absdiff(frame,cv2.GaussianBlur(frame,(9,9),2))
            fweights=np.clip(delta-np.mean(delta),0,45)+detail*.50+1
            yy,xx=np.ogrid[-1:1:complex(h),-1:1:complex(w)]
            fweights*=np.exp(-.8*(xx*xx+yy*yy))
            m=cv2.moments(fweights)
            fx,fy=m['m10']/m['m00']/w,m['m01']/m['m00']/h
            local=float(np.percentile(delta,92)-np.median(delta))
            action.append(float(np.clip(local/36,0,1)))
            stats.append([sharp,frame.mean(),contrast,delta.mean(),fx,fy])
        accel,valid=track_changes(motion)
        record=np.column_stack([stats,accel,valid,action])
        info.update(rate=RATE,features=record.round(5).tolist(),tracked=round(float(valid.mean()),3))
        return info
    except (sp.SubprocessError,KeyError,TypeError) as exc:
        raise ValueError('无法解码，请换用普通本地 MP4 或 MOV 文件。'+file.name) from exc


def inspect(files):
    with ThreadPoolExecutor(max_workers=2) as pool: data=list(pool.map(scan,files))
    if len(set(e['sha'] for e in data))!=len(files): raise ValueError('素材有完全相同的副本，请换用不同片段。')
    return data


def options(info,duration,occupied=(),hint=None):
    """Do not repeat a frame. Reject black, defocused and unstable windows."""
    a=np.asarray(info['features'])
    sharp,exposure,contrast,change,fx,fy,shake,valid,action=a.T
    clarity=np.minimum(1.15,np.log1p(sharp)/max(.25,np.percentile(np.log1p(sharp),83)))
    motion=np.clip((change-10)/30,0,2)
    utility=(clarity*1.65+action*.48+.4*np.clip(contrast/50,0,1)
             -.23*motion-2.2*np.clip(shake/32,0,1.6)-np.clip((abs(exposure-125)-78)/30,0,2))
    n=math.ceil(duration*RATE-1e-7)
    result=[]
    for k in range(1,len(a)-n):
        t=k/RATE
        if any(t<end+.06 and t+duration>start-.06 for start,end in occupied):continue
        if info['seconds']<t+duration+.08:continue
        s=slice(k,k+n)
        if np.quantile(contrast[s],.12)<7 or np.median(sharp[s])<2.5 or np.quantile(shake[s],.8)>37:continue
        if np.mean(change[s]>53)>.42 or np.max(change[s])>96:continue
        if np.mean(exposure[s]<12)>.3 or np.mean(exposure[s]>245)>.3:continue
        q=utility[s]
        margin=min(t,info['seconds']-duration-t)
        score=float(.67*q.mean()+.33*np.percentile(q,14)+.22*min(1,margin/.52))
        score+=.47*float(np.mean(valid[s]))+.10*float(np.max(action[s]))-.13*float(np.std(clarity[s]))
        score-=.07*abs((t+duration/2)/info['seconds']-.54)
        if hint is not None: score+=float(.92*math.exp(-((t+duration*.55-hint)/(.3+duration*.25))**2))
        area=[float(np.clip(.5+1.65*(np.mean(b[s])-.5),.22,.78)) for b in (fx,fy)]
        result.append(dict(start=t,score=round(score,4),focus=area,exposure=float(np.mean(exposure[s])),
                     shake=round(float(np.mean(shake[s])),3),tracked=round(float(valid[s].mean()),2),
                     detail=round(float(np.mean(action[s])),2)))
    return sorted(result,key=lambda r:-r['score'])


if __name__=='__main__':
    a,v=track_changes([[.01,0.,0.,1.]]*8)
    assert a.max()==0 and v.all()
    print(json.dumps({'ok':True}))
