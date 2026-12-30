"""Isolated worker for a pre-installed MLX Audio Qwen3-TTS CustomVoice runtime."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from performance import PACES, SPEAKERS, check
from story_data import load, norm, require, save


def clean(wave,sr,n):
    """Reject runaways and long gaps. Trim exterior dead air, never mid-word silence."""
    import numpy as np
    x=np.asarray(wave).reshape(-1)
    require(sr>=16000 and .45<=len(x)/sr<=min(75,1.15+n*.40)
            and len(x)/sr>=max(.45,n*.10) and np.isfinite(x).all(), '语速或时长异常')
    peak=np.max(np.abs(x))
    require(.012<peak and np.mean(np.abs(x)>.995)<.003,'音量过低或削波')
    width=sr//100
    rms=np.sqrt(np.mean(x[:len(x)//width*width].reshape(-1,width)**2,axis=1))
    active=np.flatnonzero(rms>max(.001,peak*.012))
    require(len(active)>max(14,len(rms)*.29) and np.diff(active).max()<92,'静音或句中停顿过长')
    start=max(0,int((active[0]-6)*width))
    end=min(len(x),int((active[-1]+12)*width))
    y=x[start:end].copy()
    edge=sr//125
    y[:edge]*=np.linspace(0,1,edge)
    y[-edge:]*=np.linspace(1,0,edge)
    return y*min(2.,.86/peak)


def split_take(wave,sr,counts):
    """Prefer a single read. Fall back to individual lines if pauses are ambiguous."""
    import numpy as np
    require(sum(counts)*.11<len(wave)/sr<sum(counts)*.40+5,'整段时长异常')
    width=sr//100
    rms=np.sqrt(np.mean(wave[:len(wave)//width*width].reshape(-1,width)**2,axis=1))
    quiet=rms<max(.00085,float(rms.max())*.018)
    edges=np.flatnonzero(np.diff(np.r_[0,quiet.astype(int),0])).reshape(-1,2)
    gaps=sorted([(b-a,a,b) for a,b in edges if a and b<len(rms) and b-a>=19],reverse=True)
    require(len(gaps)>=3 and (len(gaps)==3 or gaps[2][0]>=gaps[3][0]*1.24),'分句边界不明确')
    stops=sorted((a+b)//2*width for _,a,b in gaps[:3])
    clips=[clean(x,sr,n) for x,n in zip(np.split(wave,stops),counts)]
    speeds=[len(c)/sr/n for c,n in zip(clips,counts)]
    require(max(speeds)<min(speeds)*1.63,'分句语速偏差大')
    return clips


def read_aloud(model,plan):
    import mlx.core as mx
    import numpy as np
    speaker=plan['speaker']
    def take(line,phrase,attempt):
        seed=int.from_bytes(hashlib.sha256((speaker+line+str(attempt)).encode()).digest()[:4],'big')
        mx.random.seed(seed)
        parts=[]
        for chunk in model.generate_custom_voice(text=line,speaker=speaker,language='chinese',
                instruct=phrase,temperature=.62-.035*attempt,top_p=.93,top_k=42,
                repetition_penalty=1.055,max_tokens=min(1000,round(40+len(norm(line))*6))):
            mx.eval(chunk.audio)
            parts.append(np.asarray(chunk.audio,dtype=np.float32).reshape(-1))
            sr=chunk.sample_rate
        mx.clear_cache()
        require(parts,'没有生成声音')
        return np.concatenate(parts),sr,dict(take=attempt+1,seed=seed,instruction=phrase)

    lines=plan['lines']
    counts=[len(norm(x)) for x in lines]
    require(all(0<n<=180 for n in counts),'请核对句长')
    base='清晰自然的标准普通话，语速适中，连贯地讲述一个故事。'
    tone=plan['tone']
    if sum(counts)<=92:
        passage=''.join(line if line[-1] in '。！？!?…' else line.rstrip('，,；;')+'。' for line in lines)
        arc='，'.join(s['delivery'].split('，')[0][:8] for s in plan['scenes'])
        for attempt,phrase in enumerate((base+tone+'。'+arc,base+tone)):
            try:
                raw,sr,info=take(passage,phrase,attempt)
                return [(clip,sr,dict(info,mode='continuous')) for clip in split_take(raw,sr,counts)]
            except ValueError:
                pass
    result=[]
    for i,(line,scene) in enumerate(zip(lines,plan['scenes']),1):
        for attempt,phrase in enumerate((base+tone+'。'+scene['delivery'].split('，')[0],base+tone,base,'普通话，正常交谈。')):
            try:
                spoken=line if attempt<3 else line.translate(str.maketrans('','','，,、；;'))
                raw,sr,info=take(spoken,phrase,attempt)
                result.append((clean(raw,sr,counts[i-1]),sr,dict(info,mode='individual')))
                break
            except ValueError:
                pass
        else:
            raise ValueError(f'第 {i} 幕连续出现静音、断句或时长异常，请调整语气后重配')
    return result


def main(model_path,file):
    from mlx_audio.tts.utils import load_model
    plan=load(file)
    check(plan,plan['lines'])
    model=load_model(str(model_path))
    speaker=plan['speaker']
    require(getattr(model.config,'tts_model_type','')=='custom_voice'
            and speaker in SPEAKERS and speaker.lower() in model.supported_speakers,
            '需要支持所选预设音色的 Qwen3-TTS CustomVoice')
    results=[]
    for i,(samples,sr,info) in enumerate(read_aloud(model,plan),1):
        scene=plan['scenes'][i-1]
        speed=PACES[scene['pace']]
        dest=file.parent/f'{i:02d}.wav'
        subprocess.run(['ffmpeg','-v','error','-n','-f','f32le','-ac','1','-ar',str(sr),'-i','pipe:0',
                        '-af',f'atempo={speed},apad=whole_dur=0.56','-c:a','pcm_s24le',str(dest)],
                       input=samples.astype('<f4').tobytes(),check=True,timeout=45)
        results.append(dict(info,scene=i,rate=speed,
                            source_seconds=round(len(samples)/sr,3)))
    save(file.parent/'measurements.json',results)


if __name__=='__main__':
    model_path,file=map(Path,sys.argv[1:3])
    try:
        main(model_path,file)
    except Exception as exc:
        hint=str(exc) if isinstance(exc,ValueError) and str(exc).startswith(('第 ','需要支持')) else \
             '本机合成未完成，请核对 MLX Audio、模型和 FFmpeg，或用授权四段录音。'
        (file.parent/'issue.txt').write_text(hint,encoding='utf8')
        sys.exit(1)
