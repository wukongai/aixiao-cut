"""Only use an existing offline preset model. No reference voice or network."""
import hashlib
import json
import os
from pathlib import Path
import sys
import wave

def perform(model_dir,job):
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    import numpy as np
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    req=json.loads((job/'delivery.json').read_text(encoding='utf-8'))
    speaker=req['speaker']
    model=load_model(str(model_dir.resolve(strict=True)))
    if getattr(model.config,'tts_model_type','')!='custom_voice' or speaker.lower() not in model.supported_speakers:
        raise ValueError('未安装所选预设音色')
    for i,line in enumerate(req['lines']):
        for turn in range(4):
            tag=f'{speaker}{line}{turn}'
            mx.random.seed(int(hashlib.sha256(tag.encode()).hexdigest()[:8],16))
            parts=[]
            clean=line.translate(str.maketrans('','','，,、；;')) if turn in (0,2) else line
            for chunk in model.generate_custom_voice(text=clean,speaker=speaker,language='chinese',
                    instruct=req['tone'] if turn<2 else '普通话，正常交谈。',temperature=.62-.035*turn,top_p=.93,top_k=42,repetition_penalty=1.05,
                    max_tokens=min(900,40+len(line)*6)):
                mx.eval(chunk.audio)
                parts.append(np.asarray(chunk.audio,dtype=np.float32).reshape(-1))
                rate=chunk.sample_rate
            mx.clear_cache()
            if not parts:continue
            y=np.concatenate(parts)
            if not (.36<=len(y)/rate<=len(line)*.33+1 and len(y)/rate>=len(line)*.083 and np.isfinite(y).all()):continue
            unit=rate//100
            rms=np.sqrt(np.mean(y[:len(y)//unit*unit].reshape(-1,unit)**2,axis=1))
            keep=np.flatnonzero(rms>max(.001,rms.max()*.012))
            if len(keep)<max(11,len(rms)*.29) or np.diff(keep).max()>115 or np.mean(np.abs(y)>.995)>.003:continue
            y=y[max(0,keep[0]-5)*unit:(keep[-1]+7)*unit]
            edge=rate//125
            y[:edge]*=np.linspace(0,1,edge)
            y[-edge:]*=np.linspace(1,0,edge)
            with wave.open(str(job/f'take-{i}.wav'),'wb') as f:
                f.setparams((1,2,rate,0,'NONE',''))
                f.writeframes((y*min(3.,.88/max(abs(y)))*32767).astype('<i2').tobytes())
            break
        else:raise ValueError('语音时长或停顿异常，需重听')
if __name__=='__main__':perform(*map(Path,sys.argv[1:]))
