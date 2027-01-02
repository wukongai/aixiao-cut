"""Local illustration rehearsal. Authorised transparent art, immutable spoken phrases and cel mouth."""
from pathlib import Path
import concurrent.futures as cf, math, re, subprocess as sp, sys
from source import read,sha,fingerprint
from director import norm
def check_actor(folder):
    root=Path(folder)
    if any((root/k).is_symlink() for k in ('actor.json','actor.png')):raise ValueError('角色包不能包含链接')
    meta=read(root/'actor.json');m=meta.get('mouth')
    if (meta.get('approved') is not True or not meta.get('rights') or not meta.get('source') or
        meta.get('sha256')!=sha(root/'actor.png') or meta.get('speech')!='system-preview'):raise ValueError('缺少授权、形象已变化或未指定系统试声')
    if not (isinstance(m,list) and len(m)==3 and all(type(v) in (int,float) and .01<=v<.99 for v in m)
            and .014<m[2]<.25 and m[2]/2<min(m[0],1-m[0],m[1],1-m[1])):raise ValueError('请在角色包中标注嘴中心和宽度')
    return meta
class Actor:
    def __init__(self,folder,job):
        import cv2,numpy as np
        self.xy=check_actor(folder)['mouth']
        self.img=cv2.imread(str(folder/'actor.png'),cv2.IMREAD_UNCHANGED)
        if self.img is None or self.img.ndim!=3 or self.img.shape[2]!=4 or self.img.dtype!=np.uint8 or self.img[:,:,3].min()>5 or self.img[:,:,3].max()<180:raise ValueError('需要透明 RGBA 立绘')
        self.sound=np.convolve(job['power'],[.2,.6,.2],mode='same');self.scales={}
    def draw(self,f,z,phase,ask,compact=False):
        import cv2
        h=max(1,round(z*1350));w=round(h*self.img.shape[1]/self.img.shape[0])
        if h not in self.scales:
            if len(self.scales)>=12:self.scales.pop(next(iter(self.scales)))
            self.scales[h]=cv2.resize(self.img,(w,h),interpolation=cv2.INTER_AREA if h<self.img.shape[0] else cv2.INTER_LINEAR)
        p=self.scales[h].copy();x,y,width=self.xy
        u=float(self.sound[min(max(0,f),len(self.sound)-1)])
        if u>.115:
            r=w*width/2
            q=round(max(1,r*(.06+.32*u)))
            c=(round(w*x),round(h*y+q*.24))
            cv2.ellipse(p,c,(max(1,round(r*.89)),q),0,0,360,(44,36,76,255),-1,cv2.LINE_AA)
            if q>=4:
                cv2.ellipse(p,(c[0],c[1]+round(.49*q)),(round(r*.5),round(.33*q)),0,0,360,(108,107,203,255),-1,cv2.LINE_AA)
        pad=max(0,math.ceil((354-w)/2)) if compact else 0
        return cv2.copyMakeBorder(p,0,0,pad,pad,cv2.BORDER_CONSTANT) if pad else p
def phrases(text):
    if '[[' in text or ']]' in text or '\0' in text:raise ValueError('试声只接受纯文本')
    phrases=[s.strip() for s in re.findall(r'[^。！？!?；\n]+[。！？!?；]*',text) if norm(s)]
    if not phrases or ''.join(map(norm,phrases))!=norm(text):raise ValueError('试声文本覆盖不符')
    return phrases
def breathe(seq,chars,track,receipts):
    """Budget a new synthetic take only. Lengthen real inter-phrase breaks, never shift facts over speech."""
    import copy,numpy as np
    from clockbook import bind
    from budget import prepare
    if not seq.get('illustration') or seq.get('recording'):raise ValueError('只允许给系统试声留停顿')
    pilot=bind(copy.deepcopy(seq),chars);prepare(pilot)
    boundaries={part['offset']:part for part in receipts[1:]}
    pads={}
    for row in pilot['shots']:
        q=row.get('reading') or {}
        # A cut through a word or clause cannot create a new pause.
        if row['end'] not in boundaries or not q.get('short') or not row['text'].rstrip().endswith(('。','！','？','?','!')):continue
        add=min(q['short']+80,1360)
        pads[row['end']]=40*math.ceil(add/40)
    seq['illustration']['added_breaths']=[]
    if not pads:return track
    blocks=[];start=0;delay=0
    for part in receipts:
        idx=part['offset'];extra=pads.get(idx,0)
        if extra:
            stop=48*chars[idx];blocks.extend((track[start:stop],np.zeros(48*extra,np.int16)))
            start=stop;delay+=extra
            seq['illustration']['added_breaths'].append(dict(at=idx,ms=extra))
        part['start']+=delay;part['stop']+=delay
    blocks.append(track[start:]);delay=0
    for i in range(len(chars)):
        delay+=pads.get(i,0);chars[i]+=delay
    return np.concatenate(blocks)
def speak(seq_file,script,cache,out):
    from clockbook import raw,finish_clock
    import numpy as np
    seq=read(seq_file);text=script.read_text('utf-8-sig')
    if ''.join(norm(r['text']) for r in seq['shots'])!=norm(text):raise ValueError('台词不对应')
    units=phrases(text);cache.mkdir(exist_ok=True,parents=True)
    def voice(task):
        i,s=task;key=fingerprint([s,'Tingting',244]);file=cache/('%04d-'%i+key[:16]+'.aiff');paper=file.with_suffix('.txt')
        if paper.is_symlink() or file.is_symlink():raise ValueError('试声缓存不能为链接')
        if not paper.exists():
            with paper.open('x',encoding='utf8') as w:w.write(s)
        if paper.read_text()!=s:raise ValueError('试声缓存变化')
        if not file.exists():
            sp.run(['/usr/bin/say','-v','Tingting','-r','244','-o',str(file),'-f',str(paper)],check=True,timeout=120)
        if file.stat().st_size<300:raise ValueError('系统试声未输出有效音频，请检查语音资源和权限')
        pcm=raw(file,1);valid=np.flatnonzero(np.abs(pcm.astype(float))>110)
        if not len(valid):raise ValueError('空试声')
        pcm=pcm[max(0,int(valid[0])-1900):int(valid[-1])+2450]
        return pcm,dict(part=i,script=s,sha256=sha(file),clock='phrase-measured/character-estimate')
    track=[np.zeros(6720,np.int16)];n=len(track[0]);chars=[];receipts=[]
    with cf.ThreadPoolExecutor(3) as pool:
        for pcm,receipt in pool.map(voice,enumerate(units)):
            receipt.update(start=round(n/48),stop=round((n+len(pcm))/48),offset=len(chars))
            s=receipt['script'];weights=[]
            for c in s:
                if norm(c):weights.append(1.)
                elif weights and c in '，：、,':weights[-1]+=.65
            coords=np.cumsum([0]+weights)
            chars.extend(round((n+len(pcm)*k/coords[-1])/48) for k in coords[:-1])
            pause=10560 if s.endswith(('？','?','！')) else 7680
            track.extend([pcm,np.zeros(pause,np.int16)]);n+=len(pcm)+pause;receipts.append(receipt)
    end=math.ceil((n+24000)/1920)*1920;chars.append(end//48)
    track.append(np.zeros(end-n,np.int16))
    seq['illustration']=dict(voice='macOS Tingting',status='仅供预演，按句实测，句内估时，口型按响度切换')
    audio=breathe(seq,chars,np.concatenate(track),receipts)
    finish_clock(seq,sha(seq_file),out,audio,chars,receipts,1)
if __name__=='__main__':speak(*map(Path,sys.argv[1:]))
