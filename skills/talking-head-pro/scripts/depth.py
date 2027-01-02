"""Automatic local foreground from the frame actually spoken, only for confirmed rear titles."""
from pathlib import Path
from source import sha,save,read
import tempfile,subprocess as sp,sys,shutil,io,struct,math
import numpy as np,cv2
def request(seq):
    if seq.get('production',{}).get('kind','大博主多轨特效')!='大博主多轨特效':return []
    work=[]
    for r in seq['shots']:
        if not r.get('backword') or r['graphic']!='talk' or len(r['backword']) not in (2,4) or not r['show'] or r['show'][0] is None:continue
        a=max(r['first_frame'],math.ceil(r['show'][0]/40));b=min(r['end_frame'],a+99)
        if b-a>=35:work.append(dict(id=r['id'],first=a,end=b))
    return work
def convert(blob,n):
    f=io.BytesIO(blob);images=[];last=None
    for i in range(n):
        w,h=struct.unpack('<II',f.read(8))
        if not 32<=w<=2048 or not 32<=h<=2048:raise ValueError('遮罩尺寸')
        im=np.frombuffer(f.read(w*h),np.uint8).reshape(h,w)
        score=np.mean(im>160)
        if not .075<score<.86 or np.mean(im[h//5:h*2//3,w*2//5:w*3//5])<72:raise ValueError('主体位置不稳或遮挡')
        if last is not None and np.mean(cv2.absdiff(last,im))>21:raise ValueError('前景突变')
        last=im;images.append(im)
    if f.read(1):raise ValueError('多余数据')
    return np.stack(images)
def measure(seq,folder):
    tasks=request(seq);ok={};fail={}
    if not tasks:return dict(files=ok,issues=fail)
    def stop(reason):
        return dict(files=ok,issues={x['id']:reason for x in tasks if x['id'] not in ok})
    if sys.platform!='darwin' or not shutil.which('swiftc'):return stop('缺少本机人像分割，保留完整原画')
    src=folder/'camera.mp4';helper=Path(__file__).with_name('person.swift')
    with tempfile.TemporaryDirectory() as tmp:
        app=Path(tmp)/'person'
        try:
            sp.run(['swiftc','-module-cache-path',str(folder/'swift-cache'),'-O',str(helper),'-o',str(app)],timeout=220,stderr=sp.PIPE,check=True)
        except (OSError,sp.SubprocessError):return stop('未编译分割工具，保留原画')
        movie=cv2.VideoCapture(str(src))
        try:
            for e in tasks:
                n=e['end']-e['first'];movie.set(cv2.CAP_PROP_POS_FRAMES,e['first'])
                try:
                    chunk=io.BytesIO();w=h=0
                    for j in range(n):
                        yes,im=movie.read()
                        if not yes or abs(movie.get(cv2.CAP_PROP_POS_FRAMES)-1-j-e['first'])>.5:raise ValueError('分割时钟与底片不一致')
                        ratio=im.shape[1]/im.shape[0]
                        if seq.get('vertical')!=(ratio<.95):raise ValueError('画幅不匹配，保留原画')
                        if not .46<=ratio<=2.15:raise ValueError('原片比例需要单独复核')
                        scale=640/max(im.shape[:2]);h,w=[round(x*scale) for x in im.shape[:2]]
                        chunk.write(cv2.cvtColor(cv2.resize(im,(w,h),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2BGRA).tobytes())
                    run=sp.run([str(app),str(w),str(h),str(n)],input=chunk.getvalue(),stdout=sp.PIPE,stderr=sp.PIPE,timeout=180)
                    if run.returncode:return stop('本机 Vision 不可用，保留完整原画')
                    mattes=convert(run.stdout,n)
                    path=folder/('alpha-'+e['id']+'.npz')
                    with path.open('xb') as f:np.savez_compressed(f,alpha=mattes)
                    ok[e['id']]=dict(**e,file=path.name,sha256=sha(path),frames=n,source='Apple Vision 本机人像分割')
                except (ValueError,struct.error,sp.TimeoutExpired) as exc:fail[e['id']]=str(exc)[:95]
        finally:movie.release()
    return dict(files=ok,issues=fail)
def verify(d,cfg,root):
    if cfg.get('depth')!=d.get('depth'):raise ValueError('遮罩记录不匹配')
    required={x['id']:x for x in request(d)}
    for k,item in d.get('depth',{}).get('files',{}).items():
        if k not in required or any(item[i]!=v for i,v in required[k].items()) or item['file']!='alpha-'+k+'.npz' or sha(root/item['file'])!=item['sha256']:raise ValueError('前景与原片不一致')
def behind(show,p,r,f):
    item=show.job.get('depth',{}).get('files',{}).get(r['id'])
    if not item or not item['first']<=f<item['end']:return False
    from portrait import text,put
    from screen import gold,ivory,cover,scroll
    if getattr(show,'mask_id',None)!=r['id']:
        with np.load(show.camera.root/item['file'],allow_pickle=False) as z:show.masks=z['alpha']
        if len(show.masks)!=item['frames']:raise ValueError('分割帧数不同')
        show.mask_id=r['id']
    idx=f-item['first'];a=show.masks[idx];im=show.camera.get(f)
    h,w=p.shape[:2];vert=h>w
    bg=cv2.GaussianBlur(cv2.resize(im,(55,55)),(13,13),3)
    p[:]=cv2.addWeighted(cv2.resize(bg,(w,h)),.44,np.full_like(p,(37,24,13)),.56,0)
    word=r['backword'];v=scroll((idx+1)/8);half=len(word)//2
    if vert:
        for j,s in enumerate([word[:half],word[half:]]):
            text(p,s,[294,786][j],523+52*(1-v),414 if half==1 else 221,463,gold if not j else ivory,v)
    else:
        for j,s in enumerate([word[:half],word[half:]]):
            text(p,s,[415,1505][j],403+46*(1-v),397 if half==1 else 279,674,gold if not j else ivory,v)
    # Use median support for a stable crop. Only the true source mask varies from frame to frame.
    if getattr(show,'crop_id',None)!=r['id']:
        support=np.max(show.masks[::6],axis=0)>100;yy,xx=np.where(support)
        show.crop=(max(0,np.min(yy)-3)/a.shape[0],min(a.shape[0],np.max(yy)+1)/a.shape[0],(np.min(xx)+np.max(xx)+1)/2/a.shape[1]);show.crop_id=r['id']
    lo,hi,cx=show.crop;l=round(lo*im.shape[0]);u=round(hi*im.shape[0])
    fg=im[l:u];k=min((h-(598 if vert else 85))/len(fg),w*1.20/im.shape[1])
    size=(round(im.shape[1]*k),round(len(fg)*k))
    alpha=cv2.resize(a,(im.shape[1],im.shape[0]),interpolation=cv2.INTER_LINEAR)[l:u]
    fg=cv2.resize(fg,size,interpolation=cv2.INTER_LINEAR);a=cv2.GaussianBlur(cv2.resize(alpha,size),(5,5),1.1)
    put(p,np.dstack([fg,a]),round(w/2-size[0]*cx),h-size[1])
    return True
