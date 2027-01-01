"""Narration supplies the timeline. An optional music bed is ducked under speech."""
from __future__ import annotations
import math,wave
from pathlib import Path
import numpy as np
from broll_route import ROOT
from footage import inspect,check

HZ=48000
def read(p):
    inspect(p,'a')
    return np.frombuffer(check(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file',
        '-i',p,'-vn','-ar','48000','-ac','1','-f','f32le','pipe:1']),np.float32)
def wav(path,x):
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(HZ)
        f.writeframes(np.round(np.clip(x,-.999,.999)*32767).astype('<i2').tobytes())
def energy(x):
    rms=np.sqrt((np.pad(x,(0,(-len(x))%480)).reshape(-1,480)**2).mean(1))
    if not np.all(np.isfinite(rms)) or rms.max()<.003 or (rms>.001).mean()<.09:
        raise ValueError('音轨过轻或长时间静音，请更换录音')
    return rms
def size(total,speed,count=None):
    # Quantize every cut to a real frame. Fill a short tail without dropping speech.
    frames=math.ceil(total*30/speed-1e-6)
    n=count or max(1,math.ceil(frames/90))
    if not 1<=n<=160:raise ValueError('请把内容拆成较短的段落')
    if frames>90*n or (count and frames<75*n-20 and frames>90):raise ValueError('镜头数量与配音不匹配，请按新语速重排')
    frames=max(75*n,frames)
    if frames>90*n:raise ValueError('镜头数不足')
    return frames,n,[round(frames*i/n) for i in range(n+1)]

def mix(voice,music,duration,style,out,shots=None,*,fixed_beats=True):
    cfg=style['audio']
    samples=round(duration*HZ)
    args=['ffmpeg','-nostdin','-n','-v','error','-i',voice]
    warp='atempo='+str(cfg['speed'])+',' if cfg['speed']!=1 else ''
    tight=bool(fixed_beats and music and not cfg['mute'] and cfg.get('beats_per_shot')==6 and
               music.resolve()==(ROOT.parent/'text-motion-card'/'templates'/'music'/'dark_tension.wav').resolve())
    bpm=None
    orig=music
    if tight:
        from pulse import pulse
        music,bpm=pulse(music,out.parent,duration,shots or math.ceil(duration/3))
    level='I=-15.8:LRA=6:TP=-2.3' if tight else 'I=-16:TP=-2.6:LRA=6'
    f=f'[0:a]{warp}loudnorm={level},aresample=48000,pan=stereo|c0=c0|c1=c0,asetpts=N/SR/TB,apad=whole_len={samples},atrim=end_sample={samples}[vo];'
    if music and not cfg['mute']:
        if music.resolve()==voice.resolve():raise ValueError('旁白和配乐不能使用同一文件')
        bed=read(music);energy(bed)
        d=len(bed)/HZ
        if tight:d=duration
        if d<1:raise ValueError('配乐过短')
        args+=['-i',music]
        # Crossfade repeated instrumental phrases. Keep each loop local and bounded.
        xf=min(.68,d*.2)
        n=max(1,math.ceil((duration-xf)/(d-xf)-.0001))
        if tight:n=1
        if n>40:raise ValueError('请提供更长的音乐')
        params='LRA=7:TP=-4.2' if tight else 'TP=-5:LRA=6'
        f+=f"[1:a]loudnorm=I={cfg['lufs']}:{params},aresample=48000,aformat=channel_layouts=stereo"
        if n>1:
            f+=f',asplit={n}'+''.join(f'[b{i}]'for i in range(n))+';'
            key='b0'
            for i in range(1,n):
                f+=f'[{key}][b{i}]acrossfade=d={xf:.4f}:c1=qsin:c2=qsin[loop{i}];'
                key=f'loop{i}'
            f+='['+key+']'
        else:f+=','
        fade=min(1.12 if style['style_code']=='C' else .55,duration*.26)
        if tight:fade=.46
        opening=.012 if tight else .08
        f+=f'afade=t=in:d={opening},afade=t=out:st={duration-fade:.5f}:d={fade:.5f},asetpts=N/SR/TB,apad=whole_len={samples},atrim=end_sample={samples}[bed];'
        if tight and cfg['duck']:
            f+='[vo]asplit=2[speech][side];[bed][side]sidechaincompress=threshold=.065:ratio=2.3:attack=24:release=172:mix=.61[low];[speech][low]'
        elif cfg['duck']:
            f+='[vo]asplit=2[speech][side];[bed]volume=1.23[lift];[lift][side]sidechaincompress=threshold=0.078:ratio=2.1:attack=45:release=250:mix=0.56[low];[speech][low]'
        else:f+='[vo][bed]'
        f+='amix=inputs=2:duration=first:normalize=0,'
    else:f+='[vo]'
    f+=f'alimiter=limit={.86 if tight else .91}:level=0:latency=1,asetpts=N/SR/TB,apad=whole_len={samples},atrim=end_sample={samples}[m]'
    check(args+['-filter_complex',f,'-map','[m]','-ar','48000','-c:a','pcm_s24le',out])
    x=read(out);energy(x)
    if abs(len(x)-samples)>1:raise ValueError('混音采样长度与时间轴不符')
    return dict(narration=str(voice),beat_bpm=bpm,music=str(orig) if music and not cfg['mute'] else None,
                speed=cfg['speed'],duck=cfg['duck'] and not cfg['mute'],music_lufs=cfg['lufs'],duration=duration)

if __name__=="__main__":
    for d in [16.13,18.,19.,25.7,33.,41.2]:
        total,n,edges=size(d,1)
        assert edges[-1]==total and min(np.diff(edges))>=75 and max(np.diff(edges))<=90
    try:energy(np.zeros(4800))
    except ValueError:pass
    else:raise AssertionError('empty audio accepted')
    print('{"ok":true}')
