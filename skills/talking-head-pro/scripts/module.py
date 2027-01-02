"""Render one standalone layer or any stack as a silent plate. No shot-specific Python."""
import sys,argparse,copy,math,json
from pathlib import Path
from source import read,save,probe
from score import stagebook,scoped
from plan import compile_plan
from program import TOOLS,THEMES,Sources,canvas,run,sp,REGISTRY
def unit(spec,root,output,size,fps,packet=None,key=None):
    if packet:
        p=read(packet)['shots'][key];cursor=p['relative']
        ms=cursor['duration']-cursor['visual']['trigger'];fps=cursor['fps']
        if ms<=0:raise ValueError('镜头没有可展示区域')
        size=tuple(cursor['output'])
    else:ms=spec.get('ms',3200)
    w,h=size
    if type(ms)!=int or not 100<=ms<=180000 or min(w,h)<256 or max(w,h)>3840 or w%2 or h%2 or fps not in (10,12,15,24,25,30):raise ValueError('画幅、时长或帧率不支持')
    stack=spec.get('layers') or [spec['layer']]
    if any(l.get('module')=='host' for l in stack):raise ValueError('人物请用原声节目和 --solo，单模块不能凭空生成讲述者')
    raw={'duration':ms,'lines':[dict(id='L1',start=0,end=ms,text='独立图层')]}
    job=compile_plan(raw,{'cues':{'L1':{'rule':'TYPE'}}})
    x={k:spec[k] for k in ('style','model','tables','assets') if k in spec}
    x.update(title='独立图层',locks=[['L1','独立图层']],scenes=[dict(id='unit',start=0,end=ms,chapter='',layers=stack)])
    ref=stagebook(x,job,root)
    if ref['style'] not in THEMES:raise ValueError('风格不存在')
    if output is None:return dict(ms=ms,layers=ref['visuals'][0]['layers'],claims=ref['computed'])
    dest=Path(output);dest.mkdir(parents=True,exist_ok=False)
    scene=ref['visuals'][0];warn=set();sources=Sources(root,ref['media'],fps)
    total=math.ceil(ms*fps/1000)
    # Plate form deliberately omits program branding, subtitles and audio.
    scene['clean']=True
    movie=dest/'module.mp4';hits=set()
    proc=sp.Popen(['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','16','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(movie)],stdin=sp.PIPE)
    try:
        for i in range(total):
            t=1000*i/fps
            im=canvas(ref,scene,t,size,sources,warn)
            if i==int(total*.78):im.save(dest/'view.jpg',quality=93)
            hits.update(k['id'] for k in scene['layers'] if k['in']<=t<k['out'])
            proc.stdin.write(im.tobytes())
    finally:
        proc.stdin.close();code=proc.wait();sources.flush()
    if code or warn or len(hits)!=len(scene['layers']):raise ValueError('图层未完整渲染 '+str(warn))
    run('-xerror','-i',movie,'-f','null','-')
    info=probe(movie)
    if abs(info['ms']-ms)>1000/fps+10:raise ValueError('片段长度漂移')
    receipt=dict(modules=[q['module'] for q in scene['layers']],ms=ms,media=info,claims=ref['computed'],clips=sources.log)
    save(dest/'result.json',receipt)
    if packet:
        if ref['media']:raise ValueError('资料镜头不能包装成原创图解')
        save(dest/'handoff.json',{'version':1,'layers':[dict(id='diagram1',cue=key,slot=p['slot'],file=movie.name,role='diagram',sha256=info['sha256'],start=cursor['visual']['trigger'],end=cursor['duration'],z=1,box=[0,0,1,1],verified=False,source='本地图解',rights='',**{'in':0})]})
    return receipt
if __name__=='__main__':
    if len(sys.argv)==1 and not sys.stdin.isatty():
        print(json.dumps(unit(json.load(sys.stdin),Path.cwd(),None,(1280,720),25),ensure_ascii=False))
        raise SystemExit(0)
    a=argparse.ArgumentParser()
    for name in ('spec','out'):a.add_argument('--'+name,required=True)
    a.add_argument('--packet');a.add_argument('--cue');a.add_argument('--size',default='1280x720');a.add_argument('--fps',type=int,default=25)
    args=a.parse_args();path=Path(args.spec).resolve()
    r=unit(read(path),path.parent,args.out,tuple(map(int,args.size.split('x'))),args.fps,args.packet,args.cue)
    print('module.mp4',r['modules'],r['media']['ms'])
