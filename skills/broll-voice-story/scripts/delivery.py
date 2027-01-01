"""Turn intact sentences into directed reads, retain the actual audio boundaries."""
from pathlib import Path
import json
import re
import subprocess
import numpy as np
from footage import check

def sentence_groups(words,manuscript):
    # Keep connective clauses in a sentence so short caption lines aren't read as a list.
    from captions import norm
    stops=set();size=0
    for line in re.split(r'[，,。！？；!?\n]+',manuscript):
        size+=len(norm(line));stops.add(size)
    full=set();size=0
    for line in re.split(r'[。！？；!?\n]+',manuscript):
        size+=len(norm(line));full.add(size)
    groups=[];buf=[];n=0
    for i,(a,b,_) in enumerate(words):
        buf.append(a+b);n+=len(norm(a+b))
        if (i==len(words)-1 or
            (len(norm(manuscript))-n>=6 and ((n in full and sum(map(len,buf))>=9) or
                (n in stops and sum(map(len,buf))>=16 and not any(0<end-n<=7 for end in full)) or sum(map(len,buf))>=36))):
            groups.append(buf);buf=[]
    return groups

def local_engine():
    root=Path.home()/'.local/share/aixiao-cut/voice'
    return root/'.venv/bin/python',root/'model'

def deliver(words,manuscript,job,cfg,speaker):
    from soundtrack import read,energy,wav,HZ
    from captions import norm,timing
    exe,model=local_engine()
    if not (exe.is_file() and (model/'config.json').is_file()):
        raise ValueError('本机没有离线自然人声，请关联授权解说、由宿主提供配音，或先配置本机语音。')
    groups=sentence_groups(words,manuscript)
    lines=[];cursor=0
    for group in groups:
        limit=sum(len(norm(s)) for s in group)
        start=cursor
        while cursor<len(manuscript) and limit>0:
            limit-=len(norm(manuscript[cursor]));cursor+=1
        while cursor<len(manuscript) and not norm(manuscript[cursor]):cursor+=1
        line=manuscript[start:cursor].strip()
        lines.append(line if line.endswith(('。','！','？','!','?')) else line.rstrip('，,、')+'。')
    spec=dict(speaker=speaker or cfg['speaker'],tone=cfg['tone'],lines=lines)
    (job/'delivery.json').write_text(json.dumps(spec,ensure_ascii=False),encoding='utf-8')
    try:
        check([exe,'-I','-B',Path(__file__).with_name('expressive.py'),model,job],timeout=max(300,len(groups)*110))
    except (ValueError,subprocess.SubprocessError) as e:
        raise ValueError('离线自然人声未完成，请核对可用预设或关联原声。'+str(e)[-105:]) from e
    tracks=[];starts=[];cursor=0;first=0
    for i,group in enumerate(groups):
        raw=read(job/f'take-{i}.wav');energy(raw)
        gap=cfg['pause'] if i<len(groups)-1 else .14
        length=sum(len(norm(s)) for s in group)
        target=max(.38,length/cfg['syllables']-gap)
        if i==len(groups)-1 and i>0:target*=1.035
        # Trim only long, quiet gaps. Pacing is applied to intact syllables.
        e=energy(raw)
        spans=np.flatnonzero(np.diff(np.r_[0,(e<max(.001,e.max()*.022)).astype(int),0])).reshape(-1,2)
        limit=round(100*cfg['pause'])
        for left,right in spans[::-1]:
            if left>0 and right<len(e)-1 and right-left>limit+4:
                q=(left+limit//2)*480;z=(right-(limit-limit//2))*480
                raw=np.r_[raw[:q],raw[z:]]
        ratio=np.clip(len(raw)/HZ/target,.90,1.2)
        wav(job/f'breath-{i}.wav',raw)
        data=check(['ffmpeg','-v','error','-nostdin','-i',job/f'breath-{i}.wav','-af',f'atempo={ratio:.6f}',
                    '-ac','1','-ar',str(HZ),'-f','f32le','pipe:1'])
        take=np.frombuffer(data,dtype='<f4')
        e=energy(take)
        take=take*min(.92/max(abs(take)),.132/np.percentile(e,82))
        ends,_=timing(words[first:first+len(group)],take,[],1,round(len(take)*30/HZ))
        starts.extend(cursor/HZ+t/30 for t in ends[:-1])
        first+=len(group)
        part=np.pad(take,(0,round(gap*HZ)))
        tracks.append(part);cursor+=len(part)
    # Reserve slightly more time for the last line, fit the performance as a whole.
    # Never apply these editorial changes to a supplied recording.
    dry=np.concatenate(tracks)
    goal=len(norm(manuscript))/cfg['syllables']
    tempo=float(np.clip(len(dry)/HZ/goal,.96,1.13))
    if abs(tempo-1)>.006:
        wav(job/'continuous.wav',dry)
        y=check(['ffmpeg','-v','error','-nostdin','-i',job/'continuous.wav','-af',f'atempo={tempo:.7f}',
                 '-ac','1','-ar',str(HZ),'-f','f32le','pipe:1'])
        dry=np.frombuffer(y,dtype='<f4')
        starts=[s/tempo for s in starts]
    wav(job/'local.wav',dry)
    return job/'local.wav',starts
