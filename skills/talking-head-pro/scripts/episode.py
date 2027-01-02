"""One episode source. Script and camera recording converge before selection, timing and rendering."""
import subprocess as sp,sys,math,re,argparse,json
from pathlib import Path
from source import read,probe,save,sha,ingest,edit,stamp,fingerprint
from director import norm
from longfilm import execute,freeze,call,HERE
import production
def intake(movie,lines,model):
    obj=ingest(lines,movie,None if lines else model)
    if obj.get('asr'):
        import shutil
        icu=shutil.which('uconv') or '/opt/homebrew/opt/icu4c/bin/uconv'
        texts=[re.sub(r'\s+', '，',s['text'].strip()).replace(',','，').replace('?','？') for s in obj['lines']]
        if Path(icu).exists():
            texts=sp.check_output([icu,'-x','Traditional-Simplified'],input='\n'.join(texts),text=True).split('\n')
        for z,t in zip(obj['lines'],texts):z['heard']=z['text'];z['text']=t
        obj['asr_model']=sha(model)
    if 'video' not in obj['media']['streams']:raise ValueError('口播视频需要画面与原声')
    duration=obj['duration'];source=[];end=0
    for r in obj['lines']:
        r=r.copy()
        if not norm(r['text']):continue
        if r.get('unverified') and (r['end']>duration or r['start']>=duration or r['end']<=r['start']):
            obj.setdefault('boundary_review',[]).append([r['id'],r['start'],r['end'],r['text']])
            if r['start']>=duration or r['end']<=r['start']:continue
            r['end']=duration
        if r.get('unverified') and 0<end-r['start']<60:r['start']=end
        if not norm(r['text']) or not (end<=r['start']<r['end']<=duration):raise ValueError('需复核转写边界 '+r['id'])
        source.append(r);end=r['end']
    if not source:raise ValueError('转写时间不落在原片内，需核对录音')
    obj['lines']=source
    if obj.get('asr') and model:
        from relisten import check
        check(movie,obj,model,icu)
    from speech_clock import room_tone,overlap_review
    extra=room_tone(movie,source)
    if extra:
        obj['adaptive_quiet']=[x for x in extra if not any(x[0]<b and x[1]>a for a,b in obj.get('silence',[]))]
        obj['silence']=sorted([list(x) for x in obj['silence']]+obj['adaptive_quiet'])
    obj['check_pauses']=overlap_review(obj)
    return obj
def dialogue(edl):
    pieces=[];a=None
    for j,r in enumerate(edl['lines']):
        part=r['text'].strip()
        if not re.search('[，,。！?？；、!：]$',part):part+='。' if j==len(edl['lines'])-1 or edl['lines'][j+1]['start']-r['end']>=320 else '，'
        if a is None or r['start']-a>=500 or len(norm(pieces[-1]))>=75:pieces.append(part)
        else:pieces[-1]+=part
        a=r['end']
    return '\n'.join(pieces)+'\n'
def packet_end(movie,track):
    """Matroska often has no per-stream duration. Use presentation order, not decode order."""
    args=['ffprobe','-v','error','-select_streams',track,'-show_entries','packet=pts_time,duration_time','-of','csv=p=0',str(movie)]
    last=None
    with sp.Popen(args,stdout=sp.PIPE,text=True) as proc:
        for row in proc.stdout:
            fields=row.strip().split(',')
            if len(fields)<2 or fields[0] in ('','N/A'):continue
            pts=float(fields[0])
            if last is None or pts>last[0]:
                last=(pts,float(fields[1]) if fields[1] not in ('','N/A') else 0)
        proc.stdout.close()
        if proc.wait() or last is None or last[1]<=0:raise ValueError('无法确定原片流终点，请核实媒体')
    return sum(last)

def media_tails(movie,end):
    """Only compensate short measured container tails, never stretch speech."""
    p=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','format=start_time:stream=codec_type,start_time,duration','-of','json',str(movie)]))
    zero=float(p.get('format',{}).get('start_time',0))
    out={}
    for media in ('video','audio'):
        stream=next(s for s in p['streams'] if s['codec_type']==media)
        lag=round(1000*(float(stream.get('start_time',zero))-zero))
        if media=='video' and abs(lag)>80:raise ValueError('画面非零起点，请先核对画面与原声起点')
        duration=stream.get('duration')
        stop=(lag+round(1000*float(duration)) if duration not in (None,'N/A') and float(duration)>0
              else round(1000*(packet_end(movie,media[0]+':0')-zero)))
        gap=max(0,end-stop)
        if gap>500:raise ValueError('片尾声画差超过半秒，请核实原片是否缺失')
        out[media+'_tail_ms']=gap
    return out

def render_source(movie,plan,path):
    intervals=plan['keep'];frames=math.ceil(plan['duration']/40)
    tails=media_tails(movie,intervals[-1][1])
    hold=(120+tails['video_tail_ms'])/1000
    silence=4800+48*tails['audio_tail_ms']
    defs=[];vs=[];aa=[]
    cursor=0
    for j,(x,y,a,b) in enumerate(intervals):
        if a!=cursor or b-a!=y-x or b<=a:raise ValueError('剪点映射不连续')
        cursor=b
        # Quantise the cumulative output clock. Rounding each source clip separately drifts.
        count=(frames if j+1==len(intervals) else (b+20)//40)-(a+20)//40
        if count:
            vs.append(f'[v{j}]')
            defs.append(f'[0:v:0]trim=start={x/1000:.3f}:end={y/1000:.3f},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={hold:.3f},fps=25:start_time=0,trim=end_frame={count},setpts=N/(25*TB)'+vs[-1])
        aa.append(f'[a{j}]')
        defs.append(f'[0:a:0]aresample=48000:first_pts=0,atrim=start_sample={48*x}:end_sample={48*y},asetpts=PTS-STARTPTS,apad=pad_len={silence},atrim=end_sample={48*(b-a)},asetpts=N/SR/TB'+aa[-1])
    if cursor!=plan['duration']:raise ValueError('剪点总时长错误')
    defs+=[''.join(vs)+f'concat=n={len(vs)}:v=1:a=0,setpts=N/(25*TB),setsar=1[vout]',
           ''.join(aa)+f'concat=n={len(aa)}:v=0:a=1,aresample=48000,apad,atrim=end_sample={1920*frames}[aout]']
    call('ffmpeg','-v','error','-xerror','-n','-i',movie,'-filter_complex',';'.join(defs),'-map','[vout]','-an','-c:v','libx264','-crf','14','-preset','veryfast','-threads',3,'-pix_fmt','yuv420p',path/'camera.mp4','-map','[aout]','-ac',1,'-c:a','pcm_s16le',path/'voice.wav')
    m=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,nb_frames','-of','json',str(path/'camera.mp4')]))['streams'][0]
    if int(m['nb_frames'])!=frames or probe(path/'voice.wav')['ms']!=frames*40:raise ValueError('原声与画面对齐失败，请检查可变帧率或尾部缺帧')
    m['tails']=tails
    return frames,m
def timed(movie,out,vertical):
    import numpy as np,wave
    from clockbook import bind
    from rhythm import finish
    raw=read(out/'capture.json');edl=read(out/'cuts.json')
    methods=read(out/'capture.lock.json').get('production') or production.select(production.MULTI,None)
    if raw['media']!=probe(movie) or edl!=edit(raw,production.protect(methods,raw)):raise ValueError('原声锁不匹配')
    base=out/'timed';base.mkdir(exist_ok=False);frames,meta=render_source(movie,edl,base)
    from speech_clock import positions
    chars=[];sources={}
    for r in edl['lines']:
        times,sources[r['id']]=positions(r)
        chars.extend(times)
    chars.append(frames*40)
    seq=bind(read(out/'edit.json'),chars)
    if ''.join(norm(r['text']) for r in seq['shots'])!=''.join(norm(r['text']) for r in edl['lines']):raise ValueError('口播文本变化')
    with wave.open(str(base/'voice.wav')) as w:pcm=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype('float32').reshape((-1,1920))
    rms=np.sqrt((pcm**2).mean(axis=1));power=np.clip((rms-90)/max(1,np.percentile(rms,84)-90),0,1)**.68
    seq.update(power=power.round(3).tolist(),voice_sha=sha(base/'voice.wav'),recording=raw['media']['sha256'],vertical=vertical,sequence_hash=sha(out/'edit.json'))
    from depth import measure
    seq['depth']=measure(seq,base)
    finish(seq)
    save(base/'binding.json',dict(type='recording',kind='recording',provider='source',tail_review=meta['tails'],voice=seq['voice_sha'],frames=frames,camera=sha(base/'camera.mp4'),original=seq['recording'],size=[meta['width'],meta['height']],depth=seq['depth']))
    save(base/'alignment.json',dict(chars=chars,mode='mixed' if 'word' in sources.values() else 'segment_interpolation',anchors=sources,review=edl['review'],pauses=raw.get('check_pauses',[])))
    with (base/'captions.srt').open('x',encoding='utf8') as h:
        for i,c in enumerate(seq['captions'],1):h.write(str(i)+'\n'+stamp(c['start'])+' --> '+stamp(c['stop'])+'\n'+c['text']+'\n\n')
    save(base/'timeline.json',seq)
def produce(source,profile,out,work,stage='direct',fetch=False,lines=None,external=None,vertical=False,worker=False,kind=production.MULTI,look=None,style=None):
    source=Path(source).resolve(strict=True);out=Path(out).resolve();work=Path(work).resolve()
    if worker:return timed(source,out,vertical)
    methods=production.select(kind,look,style)
    if source.suffix.lower() in ('.txt','.md'):
        if lines:raise ValueError('校对字幕只用于原片入口')
        return execute(source,profile,out,work,stage,True,fetch,external,vertical,methods)
    if stage=='handoff' or external:raise ValueError('真人口播沿用原表演，不能替换出镜人')
    config=read(profile);base=Path(profile).resolve().parent
    if set(config)-{'library','factory','voice_python','render_python','asr_model','driver','device','workers','hop','bed','reader','video_factory'}:raise ValueError('资源表不能预置镜头')
    py=base/config['render_python'];out.mkdir(parents=True,exist_ok=True)
    lock=dict(media=sha(source),lines=sha(lines) if lines else None,vertical=vertical)
    if kind!=production.MULTI or look or style:lock['production']=methods
    freeze(out/'capture.lock.json',lock)
    if not (out/'capture.json').exists():
        raw=intake(source,lines,base/config['asr_model'] if not lines else None)
        save(out/'capture.json',raw)
    raw=read(out/'capture.json');edl=edit(raw,production.protect(methods,raw))
    if raw['media']['sha256']!=lock['media'] or (raw.get('asr') and raw.get('asr_model')!=sha(base/config['asr_model'])):raise ValueError('原片或识别器不一致')
    freeze(out/'cuts.json',edl)
    script=out/'spoken.txt';text=dialogue(edl)
    if not script.exists():
        with script.open('x',encoding='utf8') as f:f.write(text)
    if script.read_text()!=text:raise ValueError('稿件应来自保留的语句')
    execute(script,profile,out,work,'direct' if stage=='direct' else 'bind',True,fetch,None,vertical,methods)
    if stage in ('direct','bind'):return
    folder=out/'timed';mix=out/'mix'
    if not (folder/'timeline.json').exists():
        call(py,'-B',HERE/'episode.py',source,'--worker','--out',out,*(['--vertical'] if vertical else []))
    d=read(folder/'timeline.json')
    if d.get('sequence_hash')!=sha(out/'edit.json') or d['recording']!=lock['media'] or d['voice_sha']!=sha(folder/'voice.wav') or d['catalog']!=read(out/'edit.json')['catalog'] or d['input']!=read(out/'edit.json')['input']:raise ValueError('原片或音轨已更改')
    if any(z['purpose']=='证据' for z in d['missing']):raise ValueError('需核实原件，不能伪造现场')
    if stage in ('voice','actor'):return
    if not (mix/'mix.json').exists():
        call(py,'-B',HERE/'chapter_mix.py','--folder',folder,'--out',mix,*(['--bed',base/config['bed']] if config.get('bed') else []))
    parts=work/('capture-'+fingerprint([d['stage'],lock])[:16]);index=(base/config['library']).parent/read(out/'media.json')['index']
    call(py,'-B',HERE/'chapter_render.py','render','--job',folder/'timeline.json','--out',parts,'--index',index,'--driver',folder,'--workers',int(config.get('workers',2)),*(['--proof'] if edl['review'] else []))
    if not (out/'film.mp4').exists():call(py,'-B',HERE/'chapter_render.py','mux','--job',folder/'timeline.json','--out',out/'film.mp4','--chapters',parts,'--mix',mix)
    freeze(out/'renders.json',read(parts/'chapters.json'))
    if read(out/'film.receipt.json')['sha256']!=sha(out/'film.mp4'):raise ValueError('成片复核失败')
    print('original',len(edl['lines']),'kept',len(edl['cuts']),'edits',len(edl['review']),'review flags',out/'film.mp4')
if __name__=='__main__':
    if len(sys.argv)==1 and not sys.stdin.isatty():
        import structures
        case=json.load(sys.stdin)
        figure=structures.share(case['utterance'])
        if not figure:raise ValueError('需给各部分和正确的总占比')
        print(json.dumps(figure,ensure_ascii=False));sys.exit(0)
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--profile',default='resources.json')
    p.add_argument('--stage',choices=['direct','bind','voice','actor','handoff','film'],default='direct')
    p.add_argument('--out',default='result');p.add_argument('--work',default='work')
    p.add_argument('--lines');p.add_argument('--external');p.add_argument('--vertical',action='store_true');p.add_argument('--fetch',action='store_true');p.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--project',help='独立片库、工作区、输出、审片与摘录')
    p.add_argument('--type',dest='kind',choices=production.TYPES,default=production.MULTI)
    p.add_argument('--look',help='可选视觉配色名称，使用现有样式注册表')
    p.add_argument('--style',help='个人风格文件')
    options=vars(p.parse_args());root=options.pop('project')
    if root:
        if options['worker'] or options['out']!='result' or options['work']!='work':p.error('--project 自动管理输出与工作目录')
        import project
        project.run(root,options)
    else:produce(**options)
