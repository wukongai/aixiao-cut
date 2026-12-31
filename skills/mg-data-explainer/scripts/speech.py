"""Time captions against voiced audio, keeping phrase interiors intact."""
import math
from array import array
from pathlib import Path
import subprocess as sp
import json
import sys
import re
from style import ensure,write

def read_pcm(path):
    raw=sp.check_output(['ffmpeg','-nostdin','-v','error','-i',str(Path(path).resolve()),'-vn',
                         '-ac','1','-ar','48000','-f','s16le','pipe:1'])
    a=array('h',raw)
    if sys.byteorder!='little':a.byteswap()
    ensure(16000<=len(a)<=48000*600,'音轨时长须在 1/3 秒和十分钟之间')
    return a

def features(a):
    # Use 10ms windows. Only shorten sustained quiet spans on generated reads.
    level=[max(map(abs,a[i:i+480])) for i in range(0,len(a),480)]
    ensure(max(level)>280,'配音近乎静音')
    threshold=max(40,sorted(level)[int(.91*len(level))]*.018)
    active=[i for i,n in enumerate(level) if n>=threshold]
    ensure(len(active)>min(15,len(level)*.35),'配音无有效语音')
    gaps=[(a+1,b) for a,b in zip(active,active[1:]) if b-a>7]
    return active,gaps

def pace(a):
    live,gaps=features(a)
    result=array('h',[0]*3840)
    pos=max(live[0]-8,0)
    for l,r in gaps:
        if r-l<42:continue
        keep=min(40,22+int((r-l)*.115))
        end=l+keep//2
        result.extend(a[pos*480:end*480])
        pos=r-(keep-keep//2)
    result.extend(a[pos*480:(live[-1]+12)*480])
    return result

def align(a,spoken):
    # Dynamic programming favours phrase breaks near predicted syllable counts.
    live,gaps=features(a)
    lengths=[max(1,len(re.sub(r'[\W_]', '',s))) for s in spoken]
    total=sum(lengths)
    end=math.ceil(len(a)/480)
    ensure(len(live)/total>=4,'配音过短或文案和音频不匹配')
    debt=0
    prev={0:(0,[])}
    for i,n in enumerate(lengths):
        debt+=n
        expected=end*debt/total
        if i==len(lengths)-1:points={end:0}
        else:
            guess=live[min(len(live)-1,int(len(live)*debt/total))]
            points={guess+j:2.7 for j in range(-40,41,5)}
            for l,r in gaps:
                if abs(r-guess)<max(230,end*.12):points[round(.35*l+.65*r)]=-.055*min(40,r-l)
        after={}
        for b,bonus in points.items():
            choices=[(cost+5*(math.log((b-k)/(n*end/total)))**2+((b-expected)/max(60,end*.06))**2+bonus,acc+[b])
                     for k,(cost,acc) in prev.items() if b-k>=min(40,n*6) and b<=end]
            if choices:after[b]=min(choices)
        ensure(after,'无法自动分句，请核对录音或提供时间点')
        prev=after
    return [0]+[round(k/100,3) for k in prev[end][1][:-1]]

def stamp(t):
    minute,rest=divmod(round(t*1000),60000)
    return f"{minute//60:02}:{minute%60:02}:{rest//1000:02},{rest%1000:03}"

def build(out,story,voice,marks,generated=False):
    a=read_pcm(voice)
    if generated:a=pace(a)
    live,_=features(a)
    ensure(live[-1]-live[0]>.36*len(a)/480,'请检查录音头尾空白')
    lines=story['lines']
    starts=marks or align(a,story.get('spoken',lines))
    frames=math.ceil((len(a)+(25440 if generated else 0))/1600)
    ensure(len(starts)==len(lines) and starts[0]==0,'每行字幕应有一个开始点，首行从零开始')
    ends=starts[1:]+[frames/30]
    ensure(all(0<=x<y-.19 for x,y in zip(starts,ends)),'分句时间应递增，且在配音时长内')
    cues=[dict(text=s,start=t,end=e) for s,t,e in zip(lines,starts,ends)]
    a.extend([0]*(frames*1600-len(a)))
    if sys.byteorder!='little':a.byteswap()
    args=['ffmpeg','-v','error','-n','-f','s16le','-ar','48000','-ac','1','-i','pipe:0',
          '-af','highpass=f=65,loudnorm=I=-16:TP=-2:LRA=7,aresample=48000,apad,atrim=end_sample='+str(frames*1600),
          '-ar','48000','-ac','1',str(out/'narration.wav')]
    sp.run(args,check=True,input=a.tobytes())
    (out/'captions.srt').write_text(''.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n" for i,c in enumerate(cues)),encoding='utf-8')
    return dict(cues=cues,duration=frames/30,frames=frames)

def synth(story,style,out,seed=None):
    python=Path.home()/'.local/share/aixiao-cut/voice/.venv/bin/python'
    ensure(python.is_file(),'缺少离线配音环境，请使用授权录音或本地语音服务生成音轨')
    v=style['voice']
    job=dict(story)
    if v!='auto':job['speaker']=v
    job.setdefault('speaker','Vivian' if story['kind']=='dissect' else 'Serena')
    job.setdefault('tone',('像身旁的老师动手演示，轻快好奇。' if story['kind'] in ('dissect','sequence','conversion')
                           else '和朋友看图说话，数字连贯，转折自然，像在现场解说。')+'清晰自然的普通话，不用播音腔。')
    write(out/'voice-plan.json',job)
    args=[str(python),str(Path(__file__).with_name('local_voice.py')),str(out/'voice-plan.json'),str(out/'take.wav')]
    if seed is not None:args.extend(['--seed',str(int(seed))])
    sp.run(args,check=True)
    return out/'take.wav'
