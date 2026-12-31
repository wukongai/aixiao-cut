"""Host interface for two independent authors using the same recording engine."""
import argparse,json,sys,re
from pathlib import Path
import subprocess as sp
from .screen_request import route,style_from,save,read,store_style,EDIT,AUTO

def run(owner,argv=None):
    p=argparse.ArgumentParser()
    for name in ('intent','source','captions','model','music','narration','speaker','take','plan','title','personal','save-as','from-project','out','settings'):
        p.add_argument('--'+name)
    for name in ('render','preview','restore'):
        p.add_argument('--'+name,action='store_true')
    a=p.parse_args(argv)
    text=a.intent or (sys.stdin.read().strip() if not sys.stdin.isatty() else '')
    home=Path(a.from_project).resolve() if a.from_project else None
    r=route(text,home,owner)
    if r['status']!='matched':return r
    previous=read(home/'project.json')if home else {}
    current=previous.get('style')
    if home and (a.save_as or re.search(r'保存(?:成|为|到)|存成|以后照这个出',text)):
        name=a.save_as
        if not name:
            key=re.search(r'[「【“](.+?)[」】”]',text)
            name=key[1] if key else '我的专属风格'
        s=store_style(owner,name,current)
        return dict(status='saved',file=str(s),name=name,matched_skill=owner)
    if a.save_as:raise ValueError('请先打开想要保存的成片工程')
    original=previous.get('original')
    restore=a.restore or text.strip() in ('恢复原样','恢复原版','还原')
    if restore and not original:raise ValueError('缺少最初工程')
    base=original if restore else previous
    sty=style_from(owner,text,base.get('style'),a.personal,read(a.settings) if a.settings else None)
    files=dict(base.get('files',{}))
    for field in ('source','take','captions','model','narration','music'):
        val=getattr(a,field)
        if val:files[field]=str(Path(val).expanduser().resolve(strict=True))
    if owner==EDIT and files.get('source') and Path(files['source']).is_dir():
        videos=sorted(f for f in Path(files['source']).iterdir() if not f.is_symlink() and f.is_file() and f.suffix.lower() in {'.mp4','.mov','.mkv','.webm','.m4v'} and not f.name.startswith('.'))
        if len(videos)!=1:
            msg='找到了多条录屏，请选一个文件。' if videos else '这里没有可读录屏，请告诉我原片的位置。'
            return dict(r,status='needs_input',question=msg,choices=[f.name for f in videos])
        files['source']=str(videos[0])
    if a.speaker and owner==EDIT:raise ValueError('换讲解请先按录屏时长准备授权的替换旁白')
    if a.speaker and a.narration:raise ValueError('请确定使用新的音色还是现成的旁白')
    if a.speaker:
        files['speaker']=a.speaker
        files.pop('narration',None)
        if not a.captions:files.pop('captions',None)
    if a.narration and not a.captions:files.pop('captions',None)
    if a.source and not a.captions:files.pop('captions',None)
    plan=read(a.plan) if a.plan else base.get('plan',{})
    title=a.title or plan.get('title') or (Path(files['source']).stem[:12] if 'source'in files else '操作演示')
    plan['title']=title
    missing=None
    if owner==EDIT and not files.get('source'):missing='把录好的视频发给我，或告诉我它在哪个文件夹。'
    if owner==AUTO and not files.get('take'):
        if files.get('source'):
            return dict(r,status='needs_input',question='要精剪这条已有录屏，还是从头演示一次？')
        concrete=bool(a.plan or a.title or re.search(r'https://|(?:导入|导出|下载|勾选|整理|筛选|批量|设置|权限|配置|清单|备课|分享|分类|汇总|新建|打开|搜索|表格)|(?:如何|怎样|怎么).{2,18}(?:教程|操作|录屏)|(?:演示|教大家|展示|教我).{3,30}',text))
        if concrete:
            return dict(r,status='prepare_capture',prepared=False,question=None,next_action='宿主核实操作目标和入口，拆步骤，预检后在授权环境实录并核对最后结果',style=sty)
        missing='想演示哪个软件或网页里的什么操作？有链接一起发，步骤我来拆。'
    if not(a.render or a.preview):
        return dict(r,status='needs_input' if missing else 'matched',style=sty,question=missing,prepared=not bool(missing),next_action='请宿主检查已有附件或自动准备动作清单' if missing else '检查录屏、字幕和放大区域')
    if missing:return dict(r,status='needs_input',question=missing)
    if not a.out:raise ValueError('由宿主指定新的独立工程目录')
    target=Path(a.out).resolve()
    if target.exists():raise ValueError('新工程不能覆盖已有文件夹')
    if target.is_relative_to(Path(__file__).resolve().parents[1]):raise ValueError('输出目录必须在 Skill 外')
    if owner==AUTO and not plan.get('steps'):raise ValueError('宿主应先自动整理讲解步骤')
    target.mkdir(parents=True,mode=0o700)
    from .screen_sound import build_sound
    from .screen_timing import probe
    from .screen_movie import Studio,font,cv2,np
    font(42)
    clock=build_sound(owner,files,sty,target,plan)
    studio=Studio(files,sty,plan,clock,owner)
    box=studio.text_bounds()
    doc=dict(style=sty,files=files,plan=plan)
    cfg=dict(skill=owner,version='1.0.0',original=original or doc,**doc)
    save(target/'project.json',cfg)
    save(target/'timeline.json',dict(**clock,focus=studio.steps))
    length=clock['duration']
    beats=[1.1]+[x+.88 for x in studio.starts[:14]]
    pics=[]
    for t in sorted(set(round(min(max(t,0),length-.1),3) for t in beats)):
        im=studio.picture(t)
        if len(pics)==0:
            cv2.imwrite(str(target/'poster.jpg'),im,[1,95])
        if studio.tall:im=im[260:1480]
        pics.append(cv2.resize(im,(364,411) if studio.tall else (450,253),interpolation=cv2.INTER_AREA))
    size=3 if len(pics)>=3 else len(pics)
    while len(pics)%size:pics.append(np.full_like(pics[0],242))
    cv2.imwrite(str(target/'review.jpg'),np.vstack([np.hstack(pics[j:j+size])for j in range(0,len(pics),size)]),[1,93])
    result=dict(matched_skill=owner,status='preview',directory=str(target),seconds=length,steps=len(studio.steps),captions=len(clock['lines']),source_audio=clock['source_audio'])
    if not a.render:return result
    if not studio.auto:studio.src.c.release()
    studio=Studio(files,sty,plan,clock,owner)
    mp=target/'rendering.mp4'
    args=['ffmpeg','-nostdin','-v','error','-n','-f','rawvideo','-pix_fmt','bgr24','-s',f'{studio.W}x{studio.H}','-framerate','30','-i','-','-i',str(target/'mix.wav'),'-c:v','libx264','-preset','veryfast','-crf','16','-threads','6','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709:out_range=tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-c:a','aac','-b:a','192k','-movflags','+faststart',str(mp)]
    process=sp.Popen(args,stdin=sp.PIPE)
    try:
        for i in range(round(length*30)):process.stdin.write(studio.picture(i/30).tobytes())
    finally:
        process.stdin.close()
        code=process.wait()
        if not studio.auto:studio.src.c.release()
    if code:raise ValueError('视频渲染失败')
    dur,v,aud=probe(mp)
    if not (v and aud and abs(dur-length)<.08 and v['width']==studio.W and v['height']==studio.H):raise ValueError('成片流或时长异常')
    mp.rename(target/'video.mp4')
    result.update(status='rendered',width=studio.W,height=studio.H,video='video.mp4',subtitle='captions.srt',text_envelope=box,action_coverage='review.jpg')
    save(target/'check.json',result)
    return result

def execute(owner):
    try:result=run(owner)
    except (ValueError,OSError,TypeError,RuntimeError,KeyError,IndexError,ImportError,sp.SubprocessError) as exc:
        result=dict(status='stopped',reason=str(exc)[:280],matched_skill=owner)
    print(json.dumps(result,ensure_ascii=False))
    if result.get('status')=='stopped':raise SystemExit(2)
