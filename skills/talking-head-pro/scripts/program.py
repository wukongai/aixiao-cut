"""Run a module, layered scene or complete timed show. No user executable expressions."""
from pathlib import Path
import sys,subprocess as sp,json,argparse,math,hashlib,copy,shutil,re
from PIL import Image,ImageDraw
from score import stagebook,REGISTRY,load_job,scoped
from studio import Brush,THEMES,Sources,step,film,headline,metric,focus,board,ribbon,share,compare,rail,ease
from graphs import network,series,line,queue
from source import save,read,probe,stamp,fingerprint
from plan import compile_plan,dump
from mixdown import mix,run
TOOLS={f.__name__:f for f in [headline,metric,focus,board,ribbon,share,compare,rail,network,series,line,queue]}
TOOLS.update(footage=film,host=film)
assert set(TOOLS)==set(REGISTRY)
def brand(frame,p,s,t,warn):
    w,h=frame.size;d=Brush(frame,THEMES[p['style']],w/1280,warn=warn)
    if s.get('image'):
        d.rect(.034,.04,.272,.055,'bg',8)
        d.rect(.722,.04,.247,.055,'bg',8)
    d.rect(.047,.056,.009,.023,'hi',2)
    d.txt(.066,.068,s['chapter'],19,'ink',limit=.29,bold=True)
    d.txt(.954,.068,p['mark'],17,'soft','right',.33)
    d.rect(0,.993,t/p['duration'],.007,'hi')
    if s.get('source'):
        d.txt(.953,.834,s['source'],15,'ink' if s.get('image') else 'soft','right',.59)
def caption(frame,p,t,warn):
    active=next((x for x in p['lines'] if x['start']<=t<x['end']),None)
    if not active:return
    w,h=frame.size;palette=THEMES[p['style']]
    d=Brush(frame,palette,w/1280,warn=warn)
    line=active['text'];c=.025+.0143*len(line)
    c=min(.464,c)
    d.rect(.5-c,.873,2*c,.085,'black',12)
    d.center(.5,.916,line,30,'ink',2*c-.019,True)
def canvas(program,scene,t,size,sources,warn,only=None):
    palette=THEMES[program['style']];w,h=size
    im=Image.new('RGB',size,palette['bg'])
    for original in scene['layers']:
        if only and original['id']!=only:continue
        if not original['in']<=t<original['out']:continue
        opts=step(original,t);kind=opts['module']
        box=[0,0,1,1] if only else opts['box']
        if 'from_box' in opts and not only:
            u=ease((t-opts['in'])/max(1,opts.get('move_ms',420)))
            box=[a+(b-a)*u for a,b in zip(opts['from_box'],box)]
        pen=Brush(im,palette,w/1280,box,warn)
        if kind in ('footage','host'):film(opts,pen,sources,t)
        else:TOOLS[kind](opts,pen)
    if not only and not scene.get('clean'):
        brand(im,program,scene,t,warn);caption(im,program,t,warn)
    return im
def makebook(config,source,dest):
    root=source.parent
    if 'lines' in config:
        speech=read(scoped(root,config['lines']))
        # A fully authored show replaces only automatic visual suggestions, never editorial cuts or evidence.
        director={'dedupe':False,'cues':{s['id']:{'rule':'TYPE','quote':s['text']} for s in speech['lines']}}
        job=compile_plan(speech,director,profile={'family':config.get('style','business')})
        dump(job,dest/'edit')
    else:job=load_job(scoped(root,config['job']+'/manifest.json').parent)
    p=stagebook(config,job,root)
    p['editorial']=job['review']['issues']
    p['transcript']=job['direction']['transcript_id']
    if 'voice' not in p['media']:
        p['editorial'].append(['整片','缺同源音轨，仅可作无声预演或取单镜头'])
    elif 'lines'in config and (speech.get('sync_pending') or config.get('speech_review')!=fingerprint([speech['media']['sha256'],[[v['start'],v['end'],v['text']] for v in speech['lines']]])):
        p['editorial'].append(['整片','口播与时间锁未听校'])
    save(dest/'program.json',p)
    subs=[];rows=['# 视觉编排清单','','|源句|成片入点|讲解|镜头|使用模块|素材|','|---|---|---|---|---|---|']
    for i,r in enumerate(p['lines']):
        subs.append(str(i+1)+'\n'+stamp(r['start'])+' --> '+stamp(r['end'])+'\n'+r['text']+'\n')
        scenes=[s for s in p['visuals'] if s['end']>r['start'] and s['start']<r['end']]
        hits=[l for s in scenes for l in s['layers'] if l['out']>r['start'] and l['in']<r['end']]
        assets=[q['asset'] for l in hits for q in l.get('clips',[])]
        rows.append('|'+ '|'.join([r['id'],stamp(r['start']),r['text'].replace('|','／'),','.join(s['id'] for s in scenes),'、'.join(dict.fromkeys(REGISTRY[l['module']]['name'] for l in hits)),','.join(assets)])+'|')
    (dest/'captions.srt').write_text('\n'.join(subs))
    (dest/'plan.md').write_text('\n'.join(rows)+'\n')
    return p,job
def revise_title(cfg,note,solo=None):
    m=re.fullmatch(r'(?:请)?(?:把|将)?标题\s*[“「]([^”」\n]+)[”」]\s*改[成为]\s*[“「]([^”」\n]+)[”」][。]?',note.strip())
    if not m or not m[2].strip() or m[2].startswith('$'):
        raise ValueError('请限定为一条明确改字指令，例如把标题“原文”改为“新文”')
    new=copy.deepcopy(cfg)
    hits=[(s['id'],i,l) for s in new['scenes'] for i,l in enumerate(s['layers'])
          if l.get('module')=='headline' and l.get('text')==m[1]]
    if len(hits)!=1:raise ValueError('标题不唯一或未命中，保留原节目')
    scene,i,layer=hits[0]
    target=scene+':'+layer.get('id','headline'+str(i))
    if solo and solo not in (scene,target):
        raise ValueError('局部预览必须选择修改的场景或标题层 '+target)
    layer['text']=m[2]
    return new,dict(scene=scene,layer=i,field='text',before=m[1],after=m[2])

def run_show(a):
    path=Path(a.show).resolve(strict=True);cfg=read(path)
    if a.note:
        cfg,patch=revise_title(cfg,a.note,a.solo)
    dest=Path(a.out);dest.mkdir(parents=True,exist_ok=False)
    if a.note:save(dest/'change.json',patch)
    p,job=makebook(cfg,path,dest)
    if a.check:print('已编排',len(p['visuals']),'场景',p['editorial']);return
    if p['editorial'] and not a.draft and not a.solo:raise ValueError('存在未听校或未确认项，只能输出草样')
    fps=a.fps;size=tuple(map(int,a.size.split('x')))
    if len(size)!=2 or min(size)<300 or max(size)>3840 or any(x%2 for x in size) or abs(size[0]/size[1]-16/9)>.02:raise ValueError('模块舞台当前使用横向 16 比 9，竖向沿用 render.py')
    start=0;end=p['duration'];only=None;scenes=p['visuals']
    if a.solo:
        sel=a.solo.split(':');scenes=[s for s in scenes if s['id']==sel[0]]
        if len(scenes)!=1 or len(sel)>2:raise ValueError('目标镜头无效')
        start,end=scenes[0]['start'],scenes[0]['end']
        if len(sel)>1:
            only=sel[1];picked=[l for l in scenes[0]['layers'] if l['id']==only]
            if len(picked)!=1:raise ValueError('模块编号无效')
            start,end=picked[0]['in'],picked[0]['out']
    src=Sources(path.parent,p['media'],fps)
    warn=set();manifest=[];images=dest/'checks';images.mkdir()
    total=math.ceil((end-start)*fps/1000)
    movie=dest/('module.mp4' if a.solo else 'rough.mp4' if a.draft else 'show.mp4')
    silent='voice' not in p['media']
    video=movie if a.solo or silent else dest/'picture.mp4'
    proc=sp.Popen(['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s',a.size,'-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(video)],stdin=sp.PIPE)
    pos=-1;made=set();hashes={};hits=set()
    try:
        for i in range(total):
            t=start+i*1000/fps
            while pos+1<len(scenes) and t>=scenes[pos+1]['start']:
                src.flush();pos+=1
            s=scenes[pos]
            for row in s['layers']:
                if (not only or only==row['id']) and row['in']<=t<row['out']:hits.add((s['id'],row['id']))
            img=canvas(p,s,t,size,src,warn,only)
            if a.draft and not a.solo:Brush(img,THEMES[p['style']],size[0]/1280).center(.5,.07,'制作预演',17,'hot',.2,True)
            raw=img.tobytes();hashes[str(i)]=hashlib.sha256(raw).hexdigest()
            if s['id'] not in made and (t>=s['start']+.74*(s['end']-s['start']) or i==total-1):
                img.save(images/(s['id']+'.jpg'),quality=94);made.add(s['id'])
            proc.stdin.write(raw)
    finally:
        src.flush();proc.stdin.close();rc=proc.wait()
    if rc:raise ValueError('画面渲染失败')
    expected={(s['id'],l['id']) for s in scenes for l in s['layers'] if not only or l['id']==only}
    if hits!=expected:raise ValueError('图层短于一帧 '+str(expected-hits))
    save(dest/'frames.json',hashes)
    if not a.solo and not silent:
        mix(p,job,path.parent,dest)
        run('-i',video,'-i',dest/'master.wav','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',movie)
    run('-xerror','-i',movie,'-f','null','-')
    info=probe(movie)
    if abs(info['ms']-(end-start))>1000/fps+30:raise ValueError('音画时长漂移')
    qa=dict(frames=total,source_ms=end-start,media=info,range_ms=[start,end],module_count=len(hits),clips=src.log,warnings=sorted(warn),solo=a.solo,draft=a.draft,teaching_approved=False)
    save(dest/'qa.json',qa)
    print(movie.name,total,'frames',len(hits),'layers',sorted(warn))
    if warn and not (a.solo or a.draft):raise ValueError('待核对安全区，暂不交付')
def main():
    q=argparse.ArgumentParser()
    q.add_argument('--list',action='store_true');q.add_argument('--show');q.add_argument('--out');q.add_argument('--check',action='store_true')
    q.add_argument('--size',default='1280x720');q.add_argument('--fps',type=int,choices=[10,12,15,24,25,30],default=25)
    q.add_argument('--solo');q.add_argument('--draft',action='store_true')
    q.add_argument('--note',help='仅修改一个唯一的可见标题，例如把标题“原文”改为“新文”')
    a=q.parse_args()
    if a.list or len(sys.argv)==1:print(json.dumps(REGISTRY,ensure_ascii=False));return
    if not a.show or not a.out:q.error('需要节目数据和新输出目录')
    run_show(a)
if __name__=='__main__':main()
