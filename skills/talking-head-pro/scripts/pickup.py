"""Patch an approved standalone narration. Never applies a voice replacement to camera originals."""
from pathlib import Path
import wave,subprocess as sp,array,sys,argparse
from source import probe,read,save
RATE=48000
def pcm(path):
    raw=sp.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar',str(RATE),'-f','s16le','-'])
    return array.array('h',raw)
def wav(path,data):
    with Path(path).open('xb') as f:
        with wave.open(f,'wb') as w:w.setparams((1,2,RATE,0,'NONE',''));w.writeframes(data.tobytes())
def fade(samples,ms=7):
    y=array.array('h',samples);n=min(ms*48,len(y)//2)
    for i in range(n):
        for j in (i,-i-1):y[j]=round(y[j]*i/n)
    return y
def patch(src,part,cfg,output):
    a=probe(src);b=probe(part)
    if 'video' in a['streams'] or 'video'in b['streams'] or cfg.get('type')!='narration':raise ValueError('只允许独立旁白')
    if [a['sha256'],b['sha256']]!=cfg.get('sha256'):raise ValueError('补录对应音轨已变')
    before=pcm(src);insert=pcm(part);x,y=cfg['replace'];l,r=cfg.get('use',[0,len(insert)//48])
    if not (0<=x<y<=len(before)//48 and 0<=l<r<=len(insert)//48 and cfg.get('reason')):raise ValueError('需要有效原声与补录区间和原因')
    clip=insert[l*48:r*48];parts=[]
    last=l
    for p,wait in cfg.get('pauses',[]):
        if not last<p<r or not 0<=wait<=2000:raise ValueError('停顿位置或时长越界')
        parts+=[fade(insert[last*48:p*48]),array.array('h',[0])*(wait*48)];last=p
    parts+=[fade(insert[last*48:r*48])]
    data=fade(before[:x*48]);join=len(data)
    for z in parts:data.extend(z)
    finish=len(data);data.extend(fade(before[y*48:]))
    d=Path(output);d.mkdir(parents=True,exist_ok=False);wav(d/'speech.wav',data)
    save(d/'splice.json',dict(reason=cfg['reason'],sha256=cfg['sha256'],original=[x,y],after=[join//48,finish//48],used=[l,r],shift=finish//48-y,duration=len(data)//48))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['src','pickup','spec','out']:p.add_argument('--'+k,required=True)
    a=p.parse_args();patch(a.src,a.pickup,read(a.spec),a.out)
