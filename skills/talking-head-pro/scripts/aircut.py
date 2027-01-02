"""One narrow route. Only remove interior stationary air, never reframe or deduplicate speech."""
from pathlib import Path
import json,subprocess as sp,shutil
from source import save,probe,sha,read
from longfilm import freeze
from brief_route import BASIC
def analyse(levels,duration):
    import numpy as np
    p=np.asarray(levels,float)
    if len(p)<45:return [],None
    floor,voice=np.percentile(p,[7,85])
    if voice<-53:raise ValueError('没有可辨认的原声，不剪')
    if voice-floor<13:return [],None
    cap=min(-31.,voice-16.,floor+6.)
    cap=max(-61.,cap)
    # 20 ms RMS. Preserve a quiet margin on each side. Never join across a loud event.
    active=p>cap
    boundaries=np.flatnonzero(np.diff(np.r_[1,active.astype(int),1]))
    cuts=[]
    for j,k in zip(boundaries[::2],boundaries[1::2]):
        if j==0 or k>=len(p) or k-j<26:continue
        if not (np.any(p[:j]>cap+6) and np.any(p[k:]>cap+6)):continue
        pad=min(12,7+(k-j)//23)
        a=int((j+pad)*20);b=int((k-pad)*20)
        if b-a>=180 and b<duration:
            cuts.append([a,b,round(float(p[j:k].max()),2)])
    return cuts,round(float(cap),2)
def plan(movie,meta):
    import numpy as np
    levels=[]
    with sp.Popen(['ffmpeg','-v','error','-i',str(movie),'-map','0:a:0','-af','aresample=16000:first_pts=0','-ac','1','-f','f32le','-'],stdout=sp.PIPE) as proc:
        for chunk in iter(lambda:proc.stdout.read(320*4*1500),b''):
            v=np.frombuffer(chunk,dtype='<f4')
            if len(v)>=320:levels.extend(10*np.log10(1.e-11+(v[:len(v)//320*320].reshape(-1,320)**2).mean(axis=1)))
    if proc.returncode or not levels:raise ValueError('声音解码不完整')
    duration=meta['ms'];cuts,threshold=analyse(levels,duration)
    intervals=[];at=0
    for a,b,peak in cuts:intervals.append([at,a]);at=b
    intervals.append([at,duration])
    return dict(kind=BASIC,source=meta['sha256'],threshold_db=threshold,source_ms=duration,cuts=cuts,keep=intervals,
        length_ms=sum(b-a for a,b in intervals),tracks=['原画','原声'],deduplicate=False,subtitles=False)
def render(movie,out,data):
    if not data['cuts'] and movie.suffix.lower()=='.mp4':
        with movie.open('rb') as r,out.open('xb') as w:shutil.copyfileobj(r,w)
        return
    defs=[];nodes=[]
    for i,(a,b) in enumerate(data['keep']):
        defs.append(f'[0:v:0]trim=start={a/1000:.3f}:end={b/1000:.3f},setpts=PTS-STARTPTS[v{i}]')
        defs.append(f'[0:a:0]aresample=48000:first_pts=0,atrim=start_sample={48*a}:end_sample={48*b},asetpts=PTS-STARTPTS[a{i}]')
        nodes.append(f'[v{i}][a{i}]')
    # Audio stays on the sample clock. Variable-frame-rate video uses the source timestamps.
    defs.append(''.join(nodes)+f'concat=n={len(nodes)}:a=1:v=1[v][a]')
    script=out.parent/'trim.ffgraph'
    with script.open('x') as h:h.write(';\n'.join(defs))
    sp.run(['ffmpeg','-v','error','-xerror','-n','-i',str(movie),'-filter_complex_script',str(script),
        '-map','[v]','-map','[a]','-fps_mode','vfr','-c:v','libx264','-crf','15','-threads','3','-preset','veryfast',
        '-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)],check=True)
def run(src,root,want):
    src=Path(src).resolve(strict=True);root=Path(root).resolve()
    if root==src.parent or root in src.parents:raise ValueError('请选择独立的输出工程')
    meta=probe(src)
    if not {'video','audio'}<=set(meta['streams']):raise ValueError('只剪气口需要有声原片')
    if root.exists() and any(root.iterdir()) and not (root/'input.json').is_file():raise ValueError('需要空目录')
    root.mkdir(parents=True,exist_ok=True)
    freeze(root/'input.json',dict(sha256=meta['sha256'],recording=True))
    freeze(root/'production.json',dict(kind=BASIC,level=1))
    d=plan(src,meta);freeze(root/'气口清单.json',d)
    if want in ('direct','bind'):print(json.dumps(d,ensure_ascii=False));return
    out=root/'output';out.mkdir(exist_ok=True);movie=out/'film.mp4'
    if (root/'delivery.json').exists():
        if sha(movie)!=read(root/'delivery.json')['master']:raise ValueError('文件已改变')
        print(movie);return
    render(src,movie,d)
    check=probe(movie)
    if not {'video','audio'}<=set(check['streams']) or abs(check['ms']-d['length_ms'])>max(100,len(d['cuts'])*43):
        raise ValueError('声画时长与剪口不符，待核')
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(movie),'-f','null','-'],check=True)
    rec=dict(source=d['source'],master=check['sha256'],level=1,film='output/film.mp4',removed_ms=d['source_ms']-d['length_ms'],
        measured_ms=check['ms'],joins=len(d['cuts']),deduplicate=False,human_review='pending',warning='' if d['cuts'] else '无可信的长气口，保留整段')
    save(root/'delivery.json',rec)
    print(json.dumps(rec,ensure_ascii=False))
