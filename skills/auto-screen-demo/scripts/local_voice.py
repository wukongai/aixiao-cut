"""Offline CustomVoice only. No reference recordings, identity transfer or model downloads."""
import hashlib
import json
from pathlib import Path
import sys
import wave

def generate(model_path,project):
    import mlx.core as mx
    import numpy as np
    from mlx_audio.tts.utils import load_model
    data=json.loads((project/'voice-request.json').read_text(encoding='utf8'))
    model=load_model(str(model_path.resolve(strict=True)))
    speaker=data['speaker']
    if getattr(model.config,'tts_model_type','')!='custom_voice' or speaker.lower() not in model.supported_speakers:
        raise ValueError('预设音色不可用')
    def one(line,seed=0):
        for attempt in range(3):
            mx.random.seed(int(hashlib.sha256(f'{speaker}-lesson-{attempt+seed}'.encode()).hexdigest()[:8],16))
            parts=[]
            for chunk in model.generate_custom_voice(text=line,speaker=speaker,language='chinese',
                    instruct='标准普通话，语速适中，像一位有经验的老师耐心讲课，自然流畅，语气平实。'
                    if not attempt else '自然交谈，普通话，语速适中。',
                    temperature=.52-.025*attempt,top_p=.93,top_k=40,repetition_penalty=1.05,
                    max_tokens=min(1000,40+len(line)*6)):
                mx.eval(chunk.audio)
                parts.append(np.asarray(chunk.audio,dtype=np.float32).reshape(-1))
                rate=chunk.sample_rate
            mx.clear_cache()
            if not parts:continue
            y=np.concatenate(parts)
            if not (.38<=len(y)/rate<=len(line)*.31+.9 and len(y)/rate>=len(line)*.095 and np.isfinite(y).all()):continue
            unit=rate//100
            rms=np.sqrt(np.mean(y[:len(y)//unit*unit].reshape(-1,unit)**2,axis=1))
            peak=np.abs(y).max()
            keep=np.flatnonzero(rms>max(.001,peak*.012))
            if len(keep)<max(12,len(rms)*.29) or np.diff(keep).max()>97 or peak<.012 or np.mean(np.abs(y)>.995)>.003:continue
            y=y[max(0,keep[0]-6)*unit:(keep[-1]+14)*unit]
            return y,rate
        raise ValueError('语速、音量或停顿异常')

    def continuous(lines,seed):
        lengths=[len(line.strip('。！？，')) for line in lines]
        if not 2<=len(lines)<=6 or sum(lengths)>133:raise ValueError()
        y,sr=one(''.join(v.rstrip('。！？，')+'。' for v in lines),seed)
        width=sr//100
        rms=np.sqrt(np.mean(y[:len(y)//width*width].reshape(-1,width)**2,axis=1))
        quiet=rms<max(.001,rms.max()*.022)
        edges=np.flatnonzero(np.diff(np.r_[0,quiet.astype(int),0])).reshape(-1,2)
        stops=[]
        for frac in np.cumsum(lengths)[:-1]/sum(lengths):
            gaps=[(b-a-.6*abs(.5*(a+b)-frac*len(rms)),(a+b)//2) for a,b in edges
                  if b-a>=14 and abs(.5*(a+b)/len(rms)-frac)<.08]
            if not gaps:raise ValueError()
            stops.append(max(gaps)[1]*width)
        parts=np.split(y,stops)
        rates=[len(x)/sr/n for x,n in zip(parts,lengths)]
        if min(rates)<.115 or max(rates)>min(rates)*1.55:raise ValueError()
        return [(x,sr) for x in parts]

    for seed in (0,4,7):
        try:
            chunks=continuous(data['lines'],seed)
            mode='continuous'
            break
        except ValueError:continue
    else:
        chunks=[one(line) for line in data['lines']]
        mode='individual'
    with (project/'voice-mode.json').open('x') as report:json.dump(dict(mode=mode),report)
    for i,(y,rate) in enumerate(chunks,1):
        peak=np.abs(y).max()
        with wave.open(str(project/f'step-{i}.wav'),'wb') as f:
            f.setparams((1,2,rate,0,'NONE',''))
            f.writeframes((y*min(2.,.88/peak)*32767).astype('<i2').tobytes())

if __name__=='__main__':
    generate(*map(Path,sys.argv[1:]))
