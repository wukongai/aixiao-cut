"""Derive a transcript and phrase times from the user's own recording, offline."""
from __future__ import annotations
import difflib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np
from captions import norm
from soundtrack import energy, HZ, read
from footage import inspect

def extract(data,duration):
    lines=[];chars=[];seconds=[];uncertain=[]
    for row in data:
        for token in row.get('tokens',[]):
            word=token['text']
            if word.startswith('[_'):continue
            lines.append(word)
            s=norm(word)
            if not s:continue
            a,b=(token['offsets'][key]/1000 for key in ('from','to'))
            if not 0<=a<=b:raise ValueError('识别时间异常，请提供对应稿件')
            if token['p']<.65:uncertain.append(round(a,2))
            chars.extend(s)
            seconds.extend(a+(b-a)*i/len(s) for i in range(len(s)))
        if lines and not re.search(r'[，。,!?！？]\s*$',lines[-1]):lines.append('，')
    script=''.join(lines).strip(' \n，').replace(',','，')
    if not chars or ''.join(chars)!=norm(script) or seconds[-1]>duration+1.5:
        raise ValueError('录音没有可核对的连续语音，请检查音轨或补对应稿件')
    return script,np.maximum.accumulate(np.minimum(seconds,duration)),sorted(set(uncertain))

def available():
    return bool(shutil.which('whisper-cli') and Path(os.getenv('WHISPER_MODEL','~/.local/share/aixiao-cut/whisper/ggml-small.bin')).expanduser().is_file())

def recognize(path):
    model=Path(os.getenv('WHISPER_MODEL','~/.local/share/aixiao-cut/whisper/ggml-small.bin')).expanduser()
    binary=shutil.which('whisper-cli')
    if not (model.is_file() and binary):
        raise ValueError('没有可用的本机语音识别。保留录音并附上原稿即可继续，无需安装配音模型。')
    if inspect(path,'a')['seconds']>440:raise ValueError('请把长录音分成几段')
    audio=read(path)
    energy(audio)
    with tempfile.TemporaryDirectory(prefix='broll-asr-') as folder:
        file=Path(folder)/'in.wav'
        prefix=Path(folder)/'result'
        def run(args):
            subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE,timeout=900,check=True)
        try:
            run(['ffmpeg','-nostdin','-loglevel','error','-n','-i',path,'-vn','-ar','16000','-ac','1',file])
            run([binary,'-m',model,'-ng','-t','4','-l','zh','-ojf','-of',prefix,'-f',file,
                 '--prompt','以下为普通话解说，使用简体中文、全角标点。'])
            data=json.loads(prefix.with_suffix('.json').read_text(encoding='utf-8'))['transcription']
            return (*extract(data,len(audio)/HZ),audio)
        except (OSError,subprocess.SubprocessError,KeyError,TypeError,json.JSONDecodeError) as exc:
            raise ValueError('未能在本机识别这段声音，请检查录音或补充文案') from exc

def align(result,items):
    text,times,weak,x=result
    parts=[norm(a+b) for a,b,_ in items]
    target=''.join(parts)
    blocks=difflib.SequenceMatcher(None,norm(text),target,autojunk=False)
    if blocks.ratio()<.78:raise ValueError('录音与文案内容有明显差异，请确认对应的文件')
    matches=[(b+i,times[a+i]) for a,b,k in blocks.get_matching_blocks() for i in range(k)]
    if not matches:raise ValueError('没有可靠的语音锚点')
    hints=np.interp(np.cumsum([0]+list(map(len,parts[:-1]))),*zip(*matches))
    vol=energy(x)
    quiet=np.convolve(vol,np.ones(6)/6,'same')/np.percentile(vol,95).clip(.0001)
    marks=[0.]
    for h in hints[1:]:
        lo=max(int((marks[-1]+.29)*100),int(100*h)-31)
        hi=min(len(vol)-22,int(100*h)+31)
        if hi<lo:raise ValueError('句子过密，需核对识别分句')
        idx=np.arange(lo,hi+1)
        cost=quiet[idx]+.28*((idx*.01-h)/.31)**2
        marks.append(round(float(idx[np.argmin(cost)])*.01,3))
    return marks,dict(source='whisper-cli',text=text,review_seconds=weak)

def snap(edges,cuts):
    """Keep the duration. Move an interior cut to a nearby phrase when legal."""
    updated=[0]
    for i,edge in enumerate(edges[1:-1],1):
        lo=max(updated[-1]+75,edges[i+1]-90)
        hi=min(updated[-1]+90,edges[i+1]-75)
        choices=[v for v in cuts[1:-1] if lo<=v<=hi and abs(edge-v)<=7]
        updated.append(min(choices,key=lambda v:abs(v-edge)) if choices else edge)
    return updated+[edges[-1]]

if __name__=='__main__':
    data=[{'tokens':[dict(text='落日',p=.58,offsets=dict(**{'from':100,'to':500})),
                     dict(text='余晖',p=.92,offsets=dict(**{'from':600,'to':900}))]}]
    transcript,seconds,weak=extract(data,1.)
    assert transcript=='落日余晖' and weak==[.1] and len(seconds)==4
    test=(transcript,seconds,weak,np.ones(HZ,dtype=np.float32)*.1)
    starts,_=align(test,[('落日','',''),('余晖','','')])
    assert starts[0]==0 and .56<starts[1]<.64
    try:align(test,[('银河星辰','','')])
    except ValueError:pass
    else:raise AssertionError('different audio and copy')
    assert snap([0,83,166,249],[0,78,165,248])==[0,78,165,249]
    print(json.dumps({'ok':True}))
