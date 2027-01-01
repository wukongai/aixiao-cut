"""Edition timeline, built-in local speech and optional aligned narration."""
from pathlib import Path
import json,math,os,shutil,wave
import numpy as np
from .screen_timing import run,probe,silences,asr,cuts,retime,split,srt_read,srt_write,map_time

RATE=48000
def read_audio(path):
    return np.frombuffer(run(['ffmpeg','-nostdin','-v','error','-i',path,'-vn','-ac','1','-ar',str(RATE),'-f','f32le','-']).stdout,dtype='<f4')
def write_audio(out,samples):
    with wave.open(str(out),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE',''))
        w.writeframes((np.clip(samples,-.997,.997)*32767).astype('<i2').tobytes())
def timewarp(src,edl):
    frames=[]
    for a,b,_,_ in edl:
        z=src[round(a*RATE):round(b*RATE)].copy()
        pad=round((b-a)*RATE)-len(z)
        if pad>0:z=np.pad(z,(0,pad))
        d=min(len(z)//2,round(.006*RATE))
        if d:
            v=np.linspace(0,1,d)
            z[:d]*=v;z[-d:]*=v[::-1]
        frames.append(z)
    return np.concatenate(frames)

def voice_files(steps,out,bundle):
    import hashlib,subprocess
    from .screen_request import save,read
    root=Path.home()/'.local/share/aixiao-cut/voice'
    python=root/'.venv/bin/python'
    available=python.is_file() and (root/'model/config.json').is_file()
    speaker=bundle.get('speaker') or ('Serena' if available else 'Tingting' if shutil.which('say') else 'cmn')
    request=dict(speaker=speaker,lines=[s.get('say','').strip() for s in steps])
    if not steps or any(not v or len(v)>180 for v in request['lines']):raise ValueError('请先按画面核对讲解')
    def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    previous=bundle.get('speech_cache')
    if previous and previous.get('request')==request:
        paths=[Path(previous['directory'])/f'step-{i+1}.wav' for i in range(len(steps))]
        if any(p.is_symlink() or not p.is_file() for p in paths) or [digest(p) for p in paths]!=previous['sha256']:
            raise ValueError('预览配音已变化或缺失，请重新确认试听')
        for p in paths:shutil.copyfile(p,out/p.name)
        provider=previous['provider']
    elif speaker in ('Vivian','Serena','Ryan','Aiden','Dylan','Eric','Sohee','Ono_Anna','Uncle_Fu'):
        if not available:raise ValueError('未安装所选自然音色，请使用已授权录音或本机可用音色')
        save(out/'voice-request.json',request)
        worker=Path(__file__).resolve().parents[1]/'skills/auto-screen-demo/scripts/local_voice.py'
        try:
            subprocess.run([python,'-I','-B',worker,root/'model',out],check=True,capture_output=True,timeout=1200,
                           env={**os.environ,'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'})
        except subprocess.SubprocessError:
            raise ValueError('本地自然讲解未通过检查，请核对 MLX 环境或换用授权音轨') from None
        provider='local-customvoice'
    else:
        provider='system-voice'
        for i,line in enumerate(request['lines'],1):
            wav=out/f'step-{i}.wav'
            if shutil.which('say'):
                temp=out/f'step-{i}.aiff'
                run(['say','-v',speaker,'-r','187','-o',temp,'--',line])
                write_audio(wav,read_audio(temp))
            elif shutil.which('espeak-ng'):
                run(['espeak-ng','-v',speaker,'-s','164','-w',wav,'--',line])
            else:raise ValueError('请由宿主接入可用中文语音或提供授权旁白')
    files=[out/f'step-{i+1}.wav' for i in range(len(steps))]
    bundle['speech_cache']=dict(directory=str(out),request=request,provider=provider,sha256=[digest(p) for p in files])
    return files

def speak(steps,out,bundle):
    seq=[];words=[];starts=[];time=0
    for s,f in zip(steps,voice_files(steps,out,bundle)):
        clause=s['say'].strip()
        raw=read_audio(f);n=len(raw)/RATE
        if n<.29 or max(abs(raw))<.02:raise ValueError('本地合成未产生有效人声')
        seq.extend([raw,np.zeros(round(.32*RATE),np.float32)])
        starts.append(time);words+=split(time,time+n,clause)
        time+=n+.32
    return np.concatenate(seq),words,starts

def speech_only(lines,quiet,edl):
    # Some source subtitles describe silent actions. Do not flash the edge of
    # such a card for a fraction of a second after its long pause is removed.
    for a,b,text in lines:
        remain=map_time(b,edl)-map_time(a,edl)
        if b-a>1 and remain<.48:
            silence=sum(max(0,min(b,end)-max(a,start)) for start,end in quiet)
            if silence>=(b-a)*.94:continue
        yield [a,b,text]

def build_sound(owner,bundle,sty,out,plan):
    auto=owner=='auto-screen-demo'
    src=bundle.get('source')
    voice=bundle.get('narration')
    if not auto:
        length,video,has_speech=probe(src)
        if not video:raise ValueError('缺可读画面')
        if not voice and not has_speech:raise ValueError('原片静音，请接入已授权的讲解')
    steps=plan.get('steps',[])
    if auto and not voice:
        pcm,lines,starts=speak(steps,out,bundle)
        length=len(pcm)/RATE
        edl=[[0.,length,0.,length]];source_audio='local-speech'
    else:
        audio=voice or src
        pcm=read_audio(audio)
        if not len(pcm) or np.max(abs(pcm))<.002:raise ValueError('原片静音，停止出片，等可用讲解')
        if auto:length=len(pcm)/RATE
        elif abs(len(pcm)/RATE-length)>.44:raise ValueError('替换音轨与录屏时长不合，请先对齐')
        source_audio='provided-narration' if voice else 'source-audio'
        lines=srt_read(bundle['captions'],18 if sty['ratio']=='9:16' else 24) if bundle.get('captions') else asr(audio,out,bundle.get('model'),plan.get('glossary','')) if auto else []
        if lines and lines[-1][1]>length+.45:raise ValueError('字幕时间超出音频')
        if auto:
            starts=[float(x['start']) for x in steps] if all('start' in x for x in steps) else [lines[int(x['cue'])-1][0] for x in steps]
            edl=[[0.,length,0.,length]]
        else:
            quiet=silences(audio,sty['threshold'])
            if sum(b-a for a,b in quiet)>length*.96:raise ValueError('有效人声不足，请确认录音')
            from .screen_direction import automatic_protection,merge
            active=bundle.get("cut_policy","activity")=="activity"
            automatic=automatic_protection(src,length,quiet,float(plan.get('visible_height',1))) if active else []
            explicit=plan.get('protect',[])
            if not isinstance(explicit,list):raise ValueError("请给出原片时间轴保护区")
            protected=merge(automatic+explicit,length) if active else explicit
            edl=cuts(length,quiet,sty['breath'],protected)
            from .screen_parts import load
            from .screen_request import save
            evidence=load('screen-demo-edit','evidence')
            crop=float(plan.get('visible_height',1))
            if not .45<=crop<=1:raise ValueError('请核实画面有效范围')
            pcm=timewarp(pcm,edl)
            if lines:
                lines=retime(speech_only(lines,quiet,edl),edl)
            scans=evidence.scan(src,edl,crop,lines) if not steps or not lines else []
            if not lines:
                write_audio(out/'retained.wav',pcm)
                terms=evidence.glossary(scans)
                prompt='请用简体中文准确转写软件讲解。'+plan.get('glossary','')+terms
                raw=asr(out/'retained.wav',out,bundle.get('model'),prompt)
                lines=evidence.align(raw,edl,17 if sty['ratio']=='9:16' else 22)
                back=[[map_time(a,edl,True),map_time(b,edl,True),v] for a,b,v in lines]
                srt_write(out/'source-review.srt',back)
            if not steps:
                steps=evidence.locate(scans,lines,edl,crop)
                if not scans:
                    from .screen_movie import detect_focus
                    steps=detect_focus(src,edl,crop)
                    for step in steps:
                        step.update(start=map_time(step['start'],edl,True),highlight=False,evidence='motion-only',zoom=1.15)
                plan['steps']=steps
            starts=[map_time(float(s['start']),edl) for s in steps]
            report=evidence.audit(out,lines,steps,not bundle.get('captions'))
            report.update(ocr_frames=len(scans),no_focus=not bool(steps),
                          motion_protection=automatic,protection=protected,cut_policy=bundle.get("cut_policy","activity"))
            save(out/'review.json',report)
    duration=len(pcm)/RATE
    if any(not 0<=n<duration for n in starts) or any(b-a<.18 for a,b in zip(starts,starts[1:])):raise ValueError('步骤顺序或时间无效，请核对切口')
    # Add a pause at a single boundary. Picture, captions and audio share the same mapping.
    pauses=[]
    for idx in range(len(starts)):
        extra=sty['steps'].get(str(idx+1),{}).get('hold',0)
        if not extra:continue
        ideal=starts[idx+1] if idx+1<len(starts)else duration
        gaps=[(l[1]+r[0])*.5 for l,r in zip(lines,lines[1:])if abs(l[1]-ideal)<.9 and r[0]-l[1]>.08]
        p=min(gaps,key=lambda t:abs(ideal-t)) if gaps else ideal
        if p<duration:
            lo=max(0,int((p-.21)*RATE));block=pcm[lo:int((p+.21)*RATE)]
            units=len(block)//480
            if units<1:raise ValueError('找不到安全的停留点')
            rms=np.mean(block[:units*480].reshape(units,480)**2,axis=1)
            if rms.min()>.0008:raise ValueError('这里正在说话，请在相邻停顿处加时')
            p=(lo+480*int(rms.argmin())+240)/RATE
        pauses.append((p,extra,idx))
    if pauses:
        for p,extra,i in reversed(pauses):
            k=round(p*RATE);pcm=np.concatenate((pcm[:k],np.zeros(round(extra*RATE),'f'),pcm[k:]))
        starts=[a+sum(dt for p,dt,j in pauses if j<i) for i,a in enumerate(starts)]
        def shifted(t):return t+sum(dt for p,dt,_ in pauses if p<t)
        lines=[[shifted(a),shifted(b),s] for a,b,s in lines]
    secs=math.ceil(len(pcm)/1600)/30
    if not lines or secs<1:raise ValueError('没有可播放的声音和字幕')
    for a,b,s in lines:
        if not 0<=a<b<=secs+.12:raise ValueError('字幕时间异常')
    write_audio(out/'speech-cut.wav',np.pad(pcm,(0,round(secs*RATE)-len(pcm))))
    args=['ffmpeg','-v','error','-nostdin','-n','-i',out/'speech-cut.wav']
    voicefx='loudnorm=I=-17.2:TP=-2.3:LRA=7,aresample=48000,pan=stereo|c0=c0|c1=c0'
    if bundle.get('music'):
        args+=['-stream_loop','-1','-i',bundle['music'],'-filter_complex',f'[0:a]{voicefx}[vo];[1:a]atrim=duration={secs},loudnorm=I=-23:TP=-6:LRA=8,aresample=48000,volume=0.16,afade=t=in:d=0.5,afade=t=out:st={max(0,secs-1)}:d=1[bg];[vo][bg]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.90:level=0:latency=1']
    else:args+=['-af',voicefx]
    run(args+['-t',str(secs),out/'mix.wav'])
    # Some loudness filters keep part of the final frame. Match WAV to the 30 fps frame grid.
    with wave.open(str(out/'mix.wav'),'rb') as stream:
        missing=round(secs*RATE)-stream.getnframes()
        channels=stream.getnchannels();width=stream.getsampwidth()
        params=stream.getparams()
        if missing:
            if abs(missing)>.15*RATE:raise ValueError('混音与画面时间轴不符')
            content=stream.readframes(round(secs*RATE))
    if missing:
        fixed=out/'mix-aligned.wav'
        with wave.open(str(fixed),'wb') as w:
            w.setparams(params)
            w.writeframes(content+bytes(max(0,missing)*channels*width))
        fixed.replace(out/'mix.wav')
    srt_write(out/'captions.srt',lines)
    return dict(source_duration=length,duration=secs,lines=lines,starts=starts,edits=edl,pauses=pauses,source_audio=source_audio)
