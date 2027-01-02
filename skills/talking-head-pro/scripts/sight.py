"""Low-resolution layout probes on cleared assets. Do not use as evidence of who or what is pictured."""
from pathlib import Path
import sys,json,math
from screen import Plates,cv2,np
def sample(images):
    maps=[];centres=[];flow=[];prev=None
    for im in images:
        img=cv2.resize(im,(192,108),interpolation=cv2.INTER_AREA)
        gray=cv2.cvtColor(img,cv2.COLOR_BGR2GRAY)
        edges=cv2.convertScaleAbs(cv2.Laplacian(gray,cv2.CV_32F))
        detail=edges.astype(float)+cv2.absdiff(cv2.GaussianBlur(gray,(25,25),6),gray)
        if prev is not None:
            activity=cv2.absdiff(prev,gray)
            detail+=np.minimum(120.,2*activity.astype(float))
            flow.append(float(activity.mean()))
        prev=gray
        maps.append(detail);s=detail.sum()+1.e-4
        centres.append([float((detail.sum(axis=0)@np.arange(192))/s/191),float((detail.sum(axis=1)@np.arange(108))/s/107)])
    h,w=im.shape[:2]
    # Judge the noisiest sampled moment in each zone, not only the first frame.
    zones={}
    for side,x in [('left',slice(0,45)),('right',slice(-45,None))]:
        for anchor,y in [('high',slice(7,48)),('mid',slice(31,72)),('low',slice(49,90))]:
            zones[side+'-'+anchor]=round(float(np.percentile([(a[y,x].mean()+1)/(a.mean()+1) for a in maps],80)),3)
    return dict(aspect=round(w/h,3),x=round(float(np.median([v[0] for v in centres])),3),y=round(float(np.median([v[1] for v in centres])),3),
        zones=zones,motion=round(float(np.mean(flow)),2) if flow else 0,frames=len(maps))
def probe(index,keys):
    p=Plates(index);out={}
    for k in sorted(set(keys)):
        item=p.items[k]
        if not item.get('approved') or item.get('verified'):continue
        at=int(item.get('in_ms',0));over=max(at,min(at+4950,item.get('ms',0)-95))
        points=(0,) if item['kind']=='still' else np.linspace(at,over,9).astype(int)
        out[k]=sample([p.get(k,int(t)) for t in points])
    if p.cap is not None:p.cap.release()
    return out
if __name__=='__main__':
    print(json.dumps(probe(sys.argv[1],json.load(sys.stdin)),allow_nan=False))
