"""Preserve observable changes before cutting. Authored motion stays inside real recordings."""
from __future__ import annotations
import hashlib
import math
from pathlib import Path
from bisect import bisect_right


def ensure(ok,why):
    if not ok:
        raise ValueError(why)


def source_id(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else _digest(f)


def _digest(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(262144),b""):
        h.update(b)
    return h.hexdigest()


def number(v):
    return type(v) in (float,int) and math.isfinite(v)


def silence_policy(files,editing,replan=False):
    """Stick to the original cuts on stylistic edits, including later versions of old projects."""
    value=files.get("cut_policy","classic" if editing else "activity")
    ensure(value in ("classic","activity"),"请确认原工程的剪辑版本")
    return "activity" if replan else value


def automatic_protection(source,duration,quiet,crop):
    """A gray thumbnail pass. A change can protect footage but cannot establish click evidence."""
    import cv2
    import numpy as np
    ensure(.45<=crop<=1,"请核实画面有效范围")
    if not quiet:
        return []
    windows=[]
    cap=cv2.VideoCapture(str(source))
    try:
        rate=cap.get(cv2.CAP_PROP_FPS)
        ensure(cap.isOpened() and rate>0,"无法检查静音段画面")
        stride=max(1,round(rate/8))
        k=0
        prev=None
        for a,b in quiet:
            if b<=a:continue
            start=max(0,int(a*rate)-stride)
            stop=min(math.ceil(duration*rate),math.ceil(b*rate)+stride)
            if k!=start:
                ensure(cap.set(cv2.CAP_PROP_POS_FRAMES,start),"无法定位静音段")
                k=start
            prev=None
            while k<stop:
                if not cap.grab():
                    # Never delete an uninspected pause on decoder/clock mismatch.
                    if k<stop-stride:
                        windows.append([a,min(duration,b)])
                    break
                i=k
                k+=1
                if (i-start)%stride:continue
                ok,im=cap.retrieve()
                ensure(ok,"无法检查静音段，请核对原录屏")
                gray=cv2.cvtColor(cv2.resize(im[:round(im.shape[0]*crop)],(240,136),
                                            interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
                if prev is not None:
                    delta=cv2.absdiff(gray,prev)
                    # Ignore isolated codec noise and cursor specks.
                    if np.count_nonzero(delta>24)>=35 or np.count_nonzero(delta>70)>=14:
                        l=max(a,i/rate-stride/rate-.22)
                        r=min(b,i/rate+.52,duration)
                        if r>l:
                            windows.append([l,r])
                prev=gray
    finally:
        cap.release()
    return merge(windows,duration)


def merge(ranges,duration):
    parts=[]
    for pair in ranges:
        ensure(isinstance(pair,(tuple,list)) and len(pair)==2 and all(map(number,pair))
               and 0<=pair[0]<pair[1]<=duration+.001,"保护区须在原录屏内")
    for l,r in sorted(ranges,key=lambda p:p[0]):
        if parts and l<=parts[-1][1]+.08:
            parts[-1][1]=max(r,parts[-1][1])
        else:
            parts.append([l,r])
    return parts


def validate(step,auto=False,action=None,*,before_capture=False):
    """[fraction, focus pull, magnification, emphasis]. Repeated values hold a frame's composition."""
    d=step.get("direction")
    if d is None:
        return
    ensure(isinstance(d,dict) and {"why","points"}<=set(d)<={"why","points","compare","notes","sync"}
           and isinstance(d["why"],str) and d["why"].strip(),"请按本步操作说明运镜目的")
    points=d["points"]
    ensure(isinstance(points,list) and 2<=len(points)<=96,"请提供完整镜头轨迹")
    last=-1
    for p in points:
        ensure(isinstance(p,list) and len(p)==4 and all(map(number,p)),"录屏镜头点需要四个数")
        u,pull,zoom,halo=p
        ensure(last<u<=1 and 0<=pull<=1 and 1<=zoom<=5 and 0<=halo<=1,"镜头时间或放大范围无效")
        if pull or halo:
            ensure(auto or step.get("box") and step.get("evidence") in ("ocr+speech","reviewed-frame"),
                   "精确运镜须有原帧核对或文字与语音证据")
        last=u
    ensure(points[0][0]==0 and last==1,"轨迹需从 0 覆盖到 1")
    if "sync" in d:
        q=d["sync"]
        ensure(auto and isinstance(q,list) and len(q)==2 and all(map(number,q)) and
               .04<=q[0]<q[1]<=.97,"动作与结果节拍须依次落在讲解内")
    if "compare" in d:
        v=d["compare"]
        ensure(auto and (before_capture or action and action.get("verified") is True) and isinstance(v,list)
               and len(v)==2 and all(map(number,v)) and d.get("sync",[.32,.68])[1]<=v[0]<v[1]<=1,
               "仅在已核验结果后对比真实操作前后帧")
    notes=d.get("notes",[])
    ensure(isinstance(notes,list),"提示时间格式不符")
    last=0
    for q in notes:
        ensure(isinstance(q,list) and len(q)==3 and all(map(number,q[:2])) and last<=q[0]<q[1]<=1
               and isinstance(q[2],str) and 0<len(q[2].strip())<=19 and q[2].isprintable(),
               "请按先后顺序精简本步提示")
        last=q[1]


def sample(points,u):
    k=max(0,min(len(points)-2,bisect_right([p[0] for p in points],u)-1))
    a,b=points[k:k+2]
    t=max(0,min(1,(u-a[0])/(b[0]-a[0])))
    q=t*t*(3-2*t)
    return tuple(x+(y-x)*q for x,y in zip(a[1:],b[1:]))

