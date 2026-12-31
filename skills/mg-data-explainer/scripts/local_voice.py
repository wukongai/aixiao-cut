"""Offline, phrase-aware reads. Run only in a configured MLX environment."""
import argparse
from pathlib import Path
import json
import wave
import hashlib

def generate(text, speaker, tone, model, seed, out):
    import mlx.core as mx
    from mlx_audio.tts.utils import load_model
    import numpy as np
    synth = load_model(str(Path(model).expanduser().resolve(strict=True)))
    mx.random.seed(seed)
    parts = []
    for chunk in synth.generate_custom_voice(text=text, speaker=speaker,
            language='chinese', instruct=tone, temperature=.62, top_p=.93,
            top_k=48, repetition_penalty=1.05, max_tokens=min(1850, 180+8*len(text))):
        mx.eval(chunk.audio)
        parts.append(np.asarray(chunk.audio, dtype=np.float32).reshape(-1))
        rate = chunk.sample_rate
    a = np.concatenate(parts)
    dur = len(a)/rate
    if (not np.isfinite(a).all() or not .09*len(text)<dur<.45*len(text)+3
            or np.abs(a).max()<.02 or np.mean(np.abs(a)>.996)>.002):
        raise ValueError("配音时长或音量异常，请换一遍读法，或提供录音")
    with Path(out).open('xb') as f, wave.open(f,'wb') as w:
        w.setparams((1,2,rate,len(a),'NONE','not compressed'))
        w.writeframes((np.clip(a,-1,1)*32760).astype('<i2').tobytes())
    print(speaker, seed, dur, out,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('job')
    p.add_argument('out')
    p.add_argument('--model',default='~/.local/share/aixiao-cut/voice/model')
    p.add_argument('--seed',type=int)
    a=p.parse_args()
    j=json.loads(Path(a.job).read_text(encoding='utf-8'))
    text=''.join(j.get('spoken') or j['lines'])
    seed=a.seed if a.seed is not None else int.from_bytes(hashlib.sha256(text.encode()).digest()[:4],'big')
    generate(text,j['speaker'],j['tone'],a.model,seed,a.out)
