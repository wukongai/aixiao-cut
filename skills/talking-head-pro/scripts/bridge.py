"""Offline, provider-independent performance interchange. Never contacts a vendor or replaces audio."""
import argparse,json,subprocess as sp,shutil,wave,math
from fractions import Fraction
from pathlib import Path
from source import read,sha,save,fingerprint
def conditions(master):
    folder=Path(master)/'timed';d=read(folder/'timeline.json');audio=folder/'voice.wav';sub=folder/'captions.srt'
    if 'recording' in d:raise ValueError('原片时间轴不允许替换出镜者')
    if sha(audio)!=d['voice_sha'] or d['frames']*40!=d['ms']:raise ValueError('表演时钟不匹配')
    with wave.open(str(audio)) as w:
        if w.getnframes()*25!=w.getframerate()*d['frames'] or w.getnchannels()!=1:raise ValueError('时长不一致')
    chapters=[]
    for r in d['shots']:
        if not chapters or chapters[-1]['chapter']!=r['chapter']:chapters.append(dict(chapter=r['chapter'],start=r['first_frame']))
        chapters[-1]['end']=r['end_frame']
    return dict(schema=1,voice=d['voice_sha'],subtitles=sha(sub),frames=d['frames'],fps=25,ms=d['ms'],chapters=chapters,
                delivery='按配音原长提供定机位竖幅胸像。画面居中，顶部留白 4% 左右，肩膀至底，双手留在画外。绿幕或逐帧对齐的白前景黑背景遮罩。保留开头停顿和尾部静音。画面中的音频不会使用。')
def export(master,out,provider='heygen'):
    folder=Path(master)/'timed';out=Path(out);contract=conditions(master)
    out.mkdir(exist_ok=False,parents=True)
    for f in ('voice.wav','captions.srt'):
        with (folder/f).open('rb') as s,(out/f).open('xb') as dst:shutil.copyfileobj(s,dst)
    save(out/'job.json',dict(provider=provider,transport='offline',request=contract,identity=fingerprint(contract)))
    return contract
def inspect(path,frames):
    file=Path(path).resolve(strict=True)
    meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height,avg_frame_rate,nb_frames:frame=best_effort_timestamp_time','-of','json',str(file)]))
    video=meta['streams'][0];pts=meta['frames']
    if Fraction(video['avg_frame_rate'])!=25 or len(pts)!=frames or any(abs(float(f['best_effort_timestamp_time'])-.04*i)>.001 for i,f in enumerate(pts)):raise ValueError('需要 25fps、从 0 起始且逐帧同长的表演')
    size=[int(video['width']),int(video['height'])]
    if size[0]<720 or size[1]<850 or not .72<=size[0]/size[1]<=.94:raise ValueError('需要适合全屏的竖版半身构图')
    return size
def matte(image,mask=None):
    import numpy as np,cv2
    if mask is not None:return cv2.cvtColor(mask,cv2.COLOR_BGR2GRAY)
    b,g,r=cv2.split(image);spill=cv2.subtract(g,cv2.max(b,r))
    a=np.uint8(np.clip((58.-spill.astype('float32'))*(255/41.),0,255))
    image[:,:,1]=cv2.min(g,cv2.add(cv2.max(b,r),20))
    return cv2.GaussianBlur(a,(3,3),0)
def accept(master,out,delivery,voice,rights,provider='other',mask=None,kind='digital'):
    c=conditions(master)
    if not isinstance(rights,str) or len(rights.strip())<3 or voice!=c['voice'] or kind not in ('digital','human') or provider not in ('heygen','other','local'):raise ValueError('需要授权说明、来源和该版声音签名')
    import numpy as np,cv2
    src=[Path(delivery).resolve(strict=True)]
    if mask:src.append(Path(mask).resolve(strict=True))
    size=inspect(src[0],c['frames'])
    if mask and inspect(src[1],c['frames'])!=size:raise ValueError('遮罩尺寸不符')
    caps=[cv2.VideoCapture(str(f)) for f in src];coverage=[]
    try:
        for j in sorted(set(round(i*(c['frames']-1)/16) for i in range(17))):
            ims=[]
            for cap in caps:
                cap.set(cv2.CAP_PROP_POS_FRAMES,j);ok,im=cap.read()
                if not ok or list(im.shape[:2][::-1])!=size:raise ValueError('无效画幅')
                ims.append(im)
            a=matte(*ims);ratio=float(np.mean(a>160))
            if not .09<ratio<.88 or np.mean(a[:size[1]//5,:size[0]//7])>60 or np.mean(a[size[1]//4:size[1]//2,size[0]*2//5:size[0]*3//5])<125:raise ValueError('前景或头部位置异常，检查构图和抠像')
            coverage.append(round(ratio,3))
    finally:
        for cap in caps:cap.release()
    out=Path(out);out.mkdir(exist_ok=False,parents=True);files=[]
    for n,f in enumerate(src):
        name=('mask' if n else 'talent')+f.suffix.lower()
        with f.open('rb') as a,(out/name).open('xb') as b:shutil.copyfileobj(a,b)
        files.append(dict(file=name,sha256=sha(f)))
    cfg=dict(type='external',kind=kind,voice=voice,frames=c['frames'],request=fingerprint(c),rights=rights,provider=provider,
        alpha='mask' if mask else 'green',files=files,coverage=coverage,size=size,fps=25)
    save(out/'binding.json',cfg)
    return check(master,out)
def verified(out,voice,frames):
    out=Path(out).resolve();cfg=read(out/'binding.json')
    if cfg['type']!='external' or not cfg.get('rights','').strip() or cfg.get('voice')!=voice or cfg['frames']!=frames or cfg.get('fps')!=25:raise ValueError('外部表演与声音或帧数不符')
    if len(cfg['files'])!={'mask':2,'green':1}[cfg['alpha']]:raise ValueError('遮罩缺失')
    for file in cfg['files']:
        path=(out/file['file']).resolve(strict=True)
        if not path.is_relative_to(out) or sha(path)!=file['sha256']:raise ValueError('表演文件发生变化')
    return cfg
def check(master,out):
    c=conditions(master);cfg=verified(out,c['voice'],c['frames'])
    if fingerprint(c)!=cfg['request']:raise ValueError('该版本字幕或章节边界不同')
    return cfg
class External:
    def __init__(self,out):
        import cv2
        self.info=read(Path(out)/'binding.json');self.pos=-1
        self.caps=[cv2.VideoCapture(str(Path(out)/r['file'])) for r in self.info['files']]
    def draw(self,f,sz,phase,ask=False,compact=False):
        import numpy as np,cv2
        if f!=self.pos:
            frames=[]
            for cap in self.caps:
                if f!=self.pos+1:cap.set(cv2.CAP_PROP_POS_FRAMES,f)
                ok,im=cap.read()
                if not ok or abs(cap.get(cv2.CAP_PROP_POS_FRAMES)-f-1)>.51:raise ValueError('演员轨缺帧')
                frames.append(im)
            self.pos=f;a=matte(*frames);self.im=np.dstack([frames[0],a])
        h=round(1360*sz);w=round(1218*sz);nw=round(self.im.shape[1]*h/self.im.shape[0])
        src=cv2.resize(self.im,(nw,h),interpolation=cv2.INTER_LINEAR)
        out=np.zeros((h,w,4),np.uint8);cut=min(w,nw);x=(w-cut)//2;left=(nw-cut)//2
        out[:,x:x+cut]=src[:,left:left+cut]
        return out[:round(1150*sz)] if compact else out
    def close(self):
        for cap in self.caps:cap.release()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['export','accept','check']);p.add_argument('--master',required=True);p.add_argument('--out',required=True)
    p.add_argument('--delivery');p.add_argument('--mask');p.add_argument('--voice');p.add_argument('--rights')
    p.add_argument('--provider',choices=['heygen','other','local'],default='heygen')
    p.add_argument('--kind',choices=['human','digital'],default='digital')
    a=p.parse_args()
    if a.action=='export':cfg=export(a.master,a.out,a.provider)
    elif a.action=='accept':cfg=accept(a.master,a.out,a.delivery,a.voice,a.rights,a.provider,a.mask,a.kind)
    else:cfg=check(a.master,a.out)
    print(a.action,'offline',cfg['frames'],cfg['voice'])
