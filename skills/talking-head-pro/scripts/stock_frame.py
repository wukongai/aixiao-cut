"""Evaluate motion, safe start points and empty side in a silent licensed clip."""
import cv2,numpy as np,sys,json
def scan(path):
    cv2.setNumThreads(1);cap=cv2.VideoCapture(path);frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=cap.get(cv2.CAP_PROP_FPS)
    w,h=map(int,[cap.get(cv2.CAP_PROP_FRAME_WIDTH),cap.get(cv2.CAP_PROP_FRAME_HEIGHT)])
    if w<960 or h<540 or w/h<1.34 or fps<10:return dict(ok=False)
    stats=[];last=None
    for f in np.linspace(0,frames-3,17).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES,int(f));ok,im=cap.read()
        if not ok:return dict(ok=False)
        img=cv2.cvtColor(cv2.resize(im,(224,126),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        edge=cv2.Laplacian(img,cv2.CV_32F)
        diff=cv2.absdiff(img,last) if last is not None else np.zeros_like(img)
        activity=np.abs(edge)+1.7*diff
        stats.append([round(f*1000/fps),float(img.mean()),float(edge.var()),float(diff.mean()),float(activity[:,:76].mean()),float(activity[:,-76:].mean())])
        last=img
    cap.release()
    t=np.array(stats);span=np.clip(int(round(5100/max(1,t[-1,0])*16)),3,15)
    strength=np.log1p(t[:,2])+.067*np.minimum(25,t[:,3])-np.maximum(0,np.abs(t[:,1]-129)-69)*.15-np.maximum(0,t[:,3]-48)*.22
    i=int(np.argmax(np.convolve(strength,np.ones(int(span)),'valid')))
    sl=t[i:i+span];side='left' if sl[:,4].mean()<sl[:,5].mean() else 'right'
    return dict(ok=bool(np.median(t[:,2])>36 and t[1:,3].mean()>.85 and 25<t[:,1].mean()<231),in_ms=max(0,min(round(t[-1,0]-5000),round(t[i,0]))),empty=side,dimensions=[w,h],motion=round(float(sl[:,3].mean()),2),sharpness=round(float(sl[:,2].mean()),2))
if __name__=='__main__':print(json.dumps(scan(sys.argv[1])))
