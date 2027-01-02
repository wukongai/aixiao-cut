"""Immutable native 1080p chapter renders. Reuse only byte-verified, completely decoded source units."""
from pathlib import Path
import subprocess as sp,sys,collections,hashlib,concurrent.futures as cf,math,time,json,argparse,os
from source import read,save,sha,fingerprint,probe
from sequence import library
from long_stage import Film,performer,cv2,np
def stream(path):
    return json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_frames,codec_name,pix_fmt','-of','json',str(path)]))['streams'][0]
def valid(path,frames,vertical=False):
    obj=stream(path)
    if (obj['width'],obj['height'])!=((1080,1920) if vertical else (1920,1080)) or obj['avg_frame_rate']!='25/1' or int(obj['nb_frames'])!=frames:raise ValueError('章节帧数或尺寸错误')
def cast(d,cfg):
    if ('recording' in d)!=(cfg.get('type')=='recording'):raise ValueError('原画和原声须使用同一录制来源')
    if 'recording' in d and (not d['recording'] or d['recording']!=cfg.get('original') or cfg.get('kind')!='recording'):raise ValueError('原片身份不一致')
def init(job,index,driver,binary):
    global film
    cv2.setNumThreads(1)
    d=read(job);cfg=read(Path(driver)/'binding.json');draw=None
    cast(d,cfg)
    camera=None
    if cfg.get('type')=='recording':
        from camera import Camera
        camera=Camera(driver)
    elif cfg.get('type')=='illustration':
        from illustration import Actor
        draw=Actor(Path(driver),d).draw
    elif cfg.get('type')=='external':
        from bridge import External
        draw=External(driver).draw
        d['human']=cfg['kind']=='human'
    else:performer.init(Path(index).parent,driver,binary,d['power'],d['voice_sha'])
    if d.get('adaptive'):
        from broadcast import Show
        if d.get('vertical'):
            from portrait import Portrait
            film=Portrait(d,index,draw,camera)
        else:film=Show(d,index,draw,camera)
    else:film=Film(d,index)
def chapter(args):
    ch,first,stop,folder,key=args
    path=folder/('chapter-%03d.mp4'%ch);meta=path.with_suffix('.json')
    if meta.exists():
        old=read(meta)
        if key!=old['binding'] or not path.exists() or sha(path)!=old['sha256']:raise ValueError('章节变化，请改用新目录')
        valid(path,stop-first,film.job.get('vertical'));return old
    if path.exists():raise ValueError('存在未签收章节')
    work=folder/('render-%03d-%d.mp4'%(ch,time.time_ns()))
    t0=time.time();film.minfont=999
    proofs=[]
    proc=sp.Popen(['ffmpeg','-v','error','-xerror','-n','-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920' if film.job.get('vertical') else '1920x1080','-r','25','-i','-','-an','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709','-c:v','libx264','-threads','3','-preset','veryfast','-crf','16','-g','50','-movflags','+faststart',str(work)],stdin=sp.PIPE)
    try:
        for f in range(first,stop):
            img=film.frame(f)
            if img.shape!=((1920,1080,3) if film.job.get('vertical') else (1080,1920,3)) or img.dtype!=np.uint8:raise ValueError('无效画布')
            if film.job.get('visual_version') and (f%8==0 or f==first or f+1==stop):
                from verify_media import stamp
                proofs.append([f,stamp(img)])
            proc.stdin.write(memoryview(np.ascontiguousarray(img)))
            if (f+1-first)%750==0:print('chapter',ch,f+1-first,stop-first,'fps',round((f+1-first)/(time.time()-t0),2),flush=True)
    finally:
        proc.stdin.close()
        rc=proc.wait()
    if rc:raise RuntimeError('视频编码中止')
    valid(work,stop-first,film.job.get('vertical'))
    r=dict(ch=ch,first=first,stop=stop,frames=stop-first,seconds=round(time.time()-t0,1),binding=key,sha256=sha(work),file=path.name,min_subtitle=film.minfont)
    if proofs:r['pictures']=proofs
    if path.exists():raise ValueError('同章节正在由其他进程处理')
    work.rename(path);save(meta,r);print('ok',ch,r['frames'],r['seconds'],flush=True)
    return r
def render(job,index,driver,binary,out,workers=2,proof=False,reuse=None,locked=None):
    d=read(job);driver=Path(driver);index=Path(index)
    if d['frames']!=len(d['power']) or d['shots'][-1]['end_frame']!=d['frames']:raise ValueError('未覆盖节目')
    if any(q['purpose']=='证据' for q in d['missing']) and not proof:raise ValueError('缺原始材料，只能预演')
    items=library(index)
    if fingerprint(items)!=d['catalog']:raise ValueError('图库已改变')
    cfg=read(driver/'binding.json');ext=cfg.get('type')=='external'
    cast(d,cfg)
    files=[index.parent/n for n in (('studio.png',) if ext or cfg.get('type')=='illustration' else ('studio.png','mesh.npy','presenter.png'))]
    if cfg.get('type')=='recording':files=[index.parent/'studio.png'] if (index.parent/'studio.png').is_file() else []
    for f in files:
        m=read(f.with_suffix('.json'))
        if not m.get('approved') or not m.get('rights') or m['sha256']!=sha(f):raise ValueError('未授权演播素材')
    if not 1<=workers<=4:raise ValueError('并发数超界')
    groups=collections.defaultdict(list)
    if d.get('visual_version'):
        from blocking import readable
        for i,row in enumerate(readable(d['shots']),1):groups[i].append(row)
    else:
        for row in d['shots']:groups[row['chapter']].append(row)
    folder=Path(out);folder.mkdir(parents=True,exist_ok=True)
    cfg=read(driver/'binding.json')
    if cfg['voice']!=d['voice_sha']:raise ValueError('口型对应不同录音')
    if cfg.get('type')=='recording':
        if not d.get('recording') or cfg['original']!=d['recording'] or sha(driver/'camera.mp4')!=cfg['camera'] or cfg['frames']!=d['frames']:raise ValueError('原画改变')
        from depth import verify
        verify(d,cfg,driver)
        parts={}
    elif cfg.get('type')=='illustration':
        from illustration import check_actor
        meta=check_actor(driver)
        if cfg['actor']!=meta['sha256'] or cfg['spec']!=sha(driver/'actor.json') or cfg['frames']!=d['frames'] or not d.get('illustration'):raise ValueError('动漫形象或预演时钟不匹配')
        parts={}
    elif ext:
        from bridge import verified
        if not d.get('adaptive'):raise ValueError('外部轨仅用于自适应舞台')
        verified(driver,d['voice_sha'],d['frames'])
        parts={}
    else:parts={i:sha(driver/('chunk-%07d.npz'%i)) for i in range(0,d['frames'],600)}
    code=[sha(Path(__file__).parent/k) for k in ('chapter_render.py','long_stage.py','blocking.py','screen.py','performer.py','surface.cpp')]
    if d.get('adaptive'):
        from staging import compose
        if compose(d)!=d.get('stage'):raise ValueError('表演调度与声音特征不符')
        code.extend(sha(Path(__file__).parent/k) for k in ('broadcast.py','figures.py','field.py','rhythm.py','staging.py','bridge.py','portrait.py','analytical.py','camera.py','episode.py'))
        if d.get('visual_version'):
            code.extend(sha(Path(__file__).parent/k) for k in ('identity.py','choreography.py','argument.py','plot.py','transformation.py','assembly.py','parallel_items.py','budget.py','safearea.py','verify_media.py'))
        else:code.append(fingerprint(d['stage']))
        code.extend(sha(Path(__file__).parent/k) for k in ('framing.py','sight.py','production.py','alternate.py','depth.py','person.swift'))
    if cfg.get('type')=='illustration':code.append(sha(Path(__file__).parent/'illustration.py'))
    jobs=[]
    for n,rows in groups.items():
        a=rows[0]['first_frame'];b=rows[-1]['end_frame']
        bind=fingerprint([rows,parts_subset(parts,a,b),cfg,d['catalog'],code,d['power'][a:b],list(map(sha,files)),[c for c in d['captions'] if a*40-40<=c['start']<=b*40+40]])
        if d.get('visual_version'):
            spans=[s for s in d['stage']['spans'] if s['first']<b and a<s['end']]
            deps=[d['shots'][s['art_row']] for s in spans if 'art_row' in s]
            by_id={x['id']:x for x in d['shots']}
            for current in rows:
                parent=current.get('intent',{}).get('handoff') if current.get('graphic')=='kinetic' else None
                for _ in range(11):
                    if parent not in by_id or by_id[parent]['graphic']!='kinetic':break
                    previous=by_id[parent];deps.append([previous['intent'],previous.get('reading')])
                    parent=previous['intent'].get('handoff')
            captions=[c for c in d['captions'] if c['stop']>a*40 and c['start']<b*40]
            bind=fingerprint([bind,spans,deps,captions,d.get('vertical'),d.get('preferences'),d.get('production'),d['frames']])
            if reuse:
                from shutil import copyfile
                fn='chapter-%03d.mp4'%n
                old=Path(reuse)/fn;meta=old.with_suffix('.json');dst=folder/fn
                if meta.is_file() and not dst.exists():
                    signature=read(meta)
                    frozen=(locked or {}).get(n)
                    if frozen:
                        if (signature!=frozen or signature['first']!=a or signature['stop']!=b or old.is_symlink() or
                            sha(old)!=signature['sha256'] or signature['file']!=fn):raise ValueError('历史镜头未能核验')
                        # An explicit unchanged shard keeps its original binding and encoder evidence.
                        bind=signature['binding']
                    if signature['binding']==bind and signature['sha256']==sha(old):
                        copyfile(old,dst);save(dst.with_suffix('.json'),signature)
        jobs.append((n,a,b,folder,bind))
    if workers==1:
        init(job,index,driver,binary);result=list(map(chapter,jobs))
    else:
        with cf.ProcessPoolExecutor(max_workers=workers,initializer=init,initargs=(job,index,driver,binary)) as pool:result=list(pool.map(chapter,jobs))
    if sum(r['frames'] for r in result)!=d['frames']:raise ValueError('合计帧数错误')
    receipt=dict(job=sha(job),chapters=result,preview=proof)
    if d.get('adaptive'):receipt.update(actor=cfg.get('kind','digital'),provider=cfg.get('provider','local'),performance=fingerprint(cfg))
    if cfg.get('type')=='illustration':receipt.update(preview=True,actor='illustration',provider='macOS Tingting')
    if not (folder/'chapters.json').exists():save(folder/'chapters.json',receipt)
    elif read(folder/'chapters.json')!=receipt:raise ValueError('旧的渲染清单已失效')
def parts_subset(parts,a,b):
    return [p for i,p in parts.items() if a-600<=i<=b+2]
def mux(job,chapters,mix,out):
    d=read(job);root=Path(chapters);mix=Path(mix);out=Path(out)
    renders=read(root/'chapters.json');m=read(mix/'mix.json');master=mix/'master.wav'
    if renders['job']!=sha(job) or m['voice']!=d['voice_sha'] or m['master']!=sha(master) or abs(probe(master)['ms']-d['ms'])>2:raise ValueError('画面或混音版本不一致')
    if out.exists():raise ValueError('已有输出，请换片名')
    listing=[];meta=[';FFMETADATA1']
    for q in renders['chapters']:
        f=root/('chapter-%03d.mp4'%q['ch'])
        if sha(f)!=q['sha256']:raise ValueError('章节文件变动')
        listing.append('file '+f.name)
        row=d['shots'][q['ch']-1] if d.get('visual_version') else next(r for r in d['shots'] if r['chapter']==q['ch'])
        if d.get('visual_version') and q['ch']>1 and d['shots'][q['ch']-2]['chapter']==row['chapter']:continue
        finish=max((c['stop'] for c in renders['chapters'] if d['shots'][c['ch']-1]['chapter']==row['chapter']),default=q['stop']) if d.get('visual_version') else q['stop']
        name=row.get('chapter_word') or (row['words'] or row['terms'] or [''])[0]
        title=('第 %02d 章  '%row['chapter'])+''.join(x for x in name if x.isalnum())
        meta+=['[CHAPTER]','TIMEBASE=1/1000','START='+str(q['first']*40),'END='+str(finish*40),'title='+title]
    name='join-'+str(time.time_ns())
    idx=root/(name+'.txt');info=root/(name+'.ffmeta')
    for path,ls in [(idx,listing),(info,meta)]:
        with path.open('x') as w:w.write('\n'.join(ls)+'\n')
    label='真人出镜' if renders.get('actor')=='human' else '数字人演示'
    comment={'recording':'口播原声剪辑','illustration':'动漫试演，旁白使用 macOS Tingting 系统试声'}.get(renders.get('actor'),label+'，旁白由 IndexTTS2 合成')
    sp.run(['ffmpeg','-v','error','-xerror','-n','-f','concat','-safe','1','-i',str(idx),'-i',str(master),'-f','ffmetadata','-i',str(info),'-map','0:v:0','-map','1:a:0','-map_chapters','2','-c:v','copy','-c:a','aac','-b:a','224k','-ar','48000','-metadata','comment='+comment,'-movflags','+faststart',str(out)],check=True)
    valid(out,d['frames'],d.get('vertical'))
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(out),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    res=probe(out)
    if 'audio' not in res['streams'] or abs(res['ms']-d['ms'])>45:raise ValueError('成片音画长度错误')
    save(out.with_suffix('.receipt.json'),dict(**res,stream=stream(out),chapters=len(listing),verified_decode=True,preview=renders['preview']))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['render','mux']);p.add_argument('--job',required=True);p.add_argument('--out',required=True)
    for k in ('index','driver','binary','chapters','mix','reuse'):p.add_argument('--'+k)
    p.add_argument('--workers',type=int,default=2);p.add_argument('--proof',action='store_true');a=p.parse_args()
    if a.mode=='render':render(a.job,a.index,a.driver,a.binary,a.out,a.workers,a.proof,a.reuse)
    else:mux(a.job,a.chapters,a.mix,a.out)
