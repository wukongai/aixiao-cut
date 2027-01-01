"""Host interface for two independent authors using the same recording engine."""
import argparse,hashlib,json,sys,re
from pathlib import Path
import subprocess as sp
from .screen_request import route,style_from,save,read,store_style,EDIT,AUTO,FAMILIES

def run(owner,argv=None):
    p=argparse.ArgumentParser()
    for name in ('intent','source','captions','model','music','narration','speaker','take','plan','title','personal','save-as','from-project','out','settings'):
        p.add_argument('--'+name)
    for name in ('render','preview','restore'):
        p.add_argument('--'+name,action='store_true')
    if owner==EDIT:p.add_argument('--review-silences',action='store_true')
    a=p.parse_args(argv)
    text=a.intent or (sys.stdin.read().strip() if not sys.stdin.isatty() else '')
    home=Path(a.from_project).resolve() if a.from_project else None
    r=route(text,home,owner)
    if r['status']!='matched':return r
    previous=read(home/'project.json')if home else {}
    current=previous.get('style')
    command=re.split(r'[\n：]|(?<!https)(?<!http)(?<!\d):',text.strip(),maxsplit=1)[0]
    command=re.sub(r'[「『【“"][^」』】”"]*[」』】”"]','',command)
    save_requested=bool(re.search(r'(?:保存(?:成|为)|存成|另存为).{0,10}(?:样式|风格|模板)|以后照这个出',command))
    if re.search(r'不.{0,5}(?:存|保存|固化)|别.{0,5}存|取消.{0,4}存|要不要|[?？]|怎么.{0,5}存',command):
        save_requested=False
    if home and (a.save_as or save_requested):
        name=a.save_as
        if not name:
            key=re.search(r'[「『【“](.+?)[」』】”]',text)
            name=key[1] if key else '我的专属风格'
        s=store_style(owner,name,current)
        return dict(status='saved',file=str(s),name=name,matched_skill=owner)
    if a.save_as:raise ValueError('请先打开想要保存的成片工程')
    original=previous.get('original')
    restore=a.restore or text.strip() in ('恢复原样','恢复原版','还原')
    if restore and not original:raise ValueError('缺少最初工程')
    base=original if restore else previous
    # Only the leading invocation can name a template. Keep all following lesson text intact.
    lesson_text=text
    prefix=(r'^\s*(?:请你?|麻烦|替我|帮我|我想|想|给我|\s)*(?:(?:用|使用|套用|按)\s*'
            + re.escape(owner)+r'\s*的\s*|(?:用|按|套用)\s*(?:专属风格|个人风格|模板)\s*)')
    named=re.match(prefix+r'[「『【“"]([^」』】”"\n]{1,36})[」』】”"]',text)
    if named:
        name=named[1].strip()
        lesson_text='用 '+owner+'，'+text[named.end():]
        if name in FAMILIES:
            text='用 '+owner+' 的'+name+text[named.end():]
        else:
            a.personal=a.personal or name
            text=lesson_text
    ambiguous_quotes=re.search(r'[「『【“][^」』】”\n]*[「『【“"]|["][^"\n]*[「『【“]',lesson_text)
    if owner==AUTO and not a.speaker:
        spoken=re.sub(r'(?:不|无须|无需|别|取消)[^，。；;]{0,9}(?:女声|男声)','',command)
        if re.search('(?:换|改|使用|用|配).{0,5}女声',spoken):a.speaker='Serena'
        elif re.search('(?:换|改|使用|用|配).{0,5}男声',spoken):a.speaker='Ryan'
    if a.render and owner==AUTO and (a.speaker or a.narration):
        a.preview=True
        a.render=False
    sty=style_from(owner,text,base.get('style'),a.personal,read(a.settings) if a.settings else None)
    files=dict(base.get('files',{}))
    if owner==EDIT:
        from .screen_direction import silence_policy
        if restore and a.review_silences:raise ValueError('恢复与重新检查静音请分开执行')
        files["cut_policy"]=silence_policy(files,home is not None,a.review_silences)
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
        if a.speaker!=files.get('speaker'):files.pop('speech_cache',None)
        files['speaker']=a.speaker
        files.pop('narration',None)
        if not a.captions:files.pop('captions',None)
    if a.narration:
        files.pop('speech_cache',None)
        files.pop('speaker',None)
        if not a.captions:files.pop('captions',None)
    if a.source and not a.captions:files.pop('captions',None)
    if a.take:files.pop('take_digest',None)
    if a.source or a.take:
        if home:raise ValueError('换原片或重新录制请按新工程制作，个人样式可单独套用')
    plan=read(a.plan) if a.plan else base.get('plan',{})
    title=a.title or plan.get('title') or (Path(files['source']).stem[:12] if 'source'in files else '操作演示')
    plan['title']=title
    missing=None
    if owner==EDIT and not files.get('source'):missing='把录好的视频发给我，或告诉我它在哪个文件夹。'
    recipe=None
    if owner==AUTO and not files.get('take'):
        if files.get('source'):
            return dict(r,status='needs_input',question='要精剪这条已有录屏，还是从头演示一次？')
        from .screen_parts import load
        lesson=load(AUTO,'lesson')
        recipe=plan if ('url' in plan or 'window_session' in plan) and plan.get('steps') else None if ambiguous_quotes else lesson.infer(lesson_text)
        if recipe:
            plan=lesson.narrative(recipe)
            if a.title:plan['title']=a.title
            if not a.preview or a.render:
                return dict(r,status='prepare_capture',prepared=True,style=sty,question=None,
                            actions=[s.get('action','view') for s in recipe['steps']],next_action='先按原话录制预览，确认后用预览工程导出')
        elif re.search(r'桌面|客户端|workbuddy|本机软件|系统设置|虚拟机',text,re.I):
            return dict(r,status='needs_desktop',prepared=False,question=None,
                        next_action='需要获准的独立桌面和真实录制轨迹。由 Codex 核实权限与画面，不能用网页或仿制界面替代')
        elif a.plan or a.title or re.search(r'https://|(?:导入|导出|下载|勾选|整理|筛选|批量|设置|权限|配置|清单|备课|分享|分类|汇总|新建|打开|搜索|表格)|(?:如何|怎样|怎么).{2,18}(?:教程|操作|录屏)|(?:演示|教大家|展示|教我).{3,30}',text):
            return dict(r,status='prepare_capture',prepared=False,question=None,
                        next_action='由 Codex 核实真实操作入口，定位控件，补全每个动作、讲解和结果校验，再用同一入口预览',style=sty)
        else:missing='想演示哪个软件或网页里的什么操作？有链接一起发，步骤我来拆。'
    if not(a.render or a.preview):
        return dict(r,status='needs_input' if missing else 'matched',style=sty,question=missing,prepared=not bool(missing),next_action='请宿主检查已有附件或自动准备动作清单' if missing else '检查录屏、字幕和放大区域')
    if missing:return dict(r,status='needs_input',question=missing)
    if not a.out:raise ValueError('由宿主指定新的独立工程目录')
    target=Path(a.out).resolve()
    if target.exists():raise ValueError('新工程不能覆盖已有文件夹')
    if target.is_relative_to(Path(__file__).resolve().parents[1]):raise ValueError('输出目录必须在 Skill 外')
    if owner==AUTO and not plan.get('steps'):raise ValueError('宿主应先自动整理讲解步骤')
    from .screen_direction import validate
    for step in plan.get('steps',[]):
        validate(step,owner==AUTO,before_capture=True)
    target.mkdir(parents=True,mode=0o700)
    from .screen_sound import build_sound
    from .screen_timing import probe
    from .screen_movie import Studio,font,cv2,np
    font(42)
    if recipe:
        if 'window_session' in recipe:
            files['take']=load(AUTO,'desktop').assemble(recipe,target)
            for step in plan['steps']:step['pointer']=False
        else:files['take']=lesson.record(recipe,target)
    if owner==AUTO:
        from .screen_movie import Take
        actual=Take(files['take'])
        digest=hashlib.sha256((actual.root/'take.json').read_bytes()).hexdigest()
        if files.get('take_digest',digest)!=digest:raise ValueError('动作轨迹已变化，请重新预览')
        files['take_digest']=digest
        if len(actual.steps)!=len(plan['steps']):raise ValueError('动作数量和讲解不一致')
        save(target/'verification.json',dict(kind=actual.kind,actions=[dict(index=s['index'],action=s.get('action','view'),verified=bool(s.get('verified'))) for s in actual.steps],final_verified=True))
    else:
        from .screen_direction import source_id
        digest=source_id(files['source'])
        if files.get('source_digest',digest)!=digest:raise ValueError('录屏已变化，请重新看原片编排')
        files['source_digest']=digest
    clock=build_sound(owner,files,sty,target,plan)
    studio=Studio(files,sty,plan,clock,owner)
    box=studio.text_bounds()
    doc=dict(style=sty,files=files,plan=plan)
    cfg=dict(skill=owner,version='1.2.0',original=original or doc,**doc)
    save(target/'project.json',cfg)
    save(target/'timeline.json',dict(**clock,focus=studio.steps))
    length=clock['duration']
    beats=[1.1]+[x+.88 for x in studio.starts[:14]]
    if studio.auto:
        ends=studio.starts[1:]+[length]
        beats=[x+(y-x)*.81 for x,y in zip(studio.starts,ends)]
    for start,end,step in zip(studio.starts,studio.starts[1:]+[length],studio.steps):
        d=step.get("direction") or {}
        beats.extend(start+(end-start)*(a+b)/2 for a,b,*_ in d.get("notes",[]))
        if "compare" in d:beats.append(start+(end-start)*sum(d["compare"])/2)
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
    if files.get('speech_cache'):
        cache=files['speech_cache']
        result.update(voice=cache['request']['speaker'],provider=cache['provider'])
    if owner==EDIT:
        report=read(target/'review.json')
        result.update(ocr_matches=report['verified_focus'],review=report['review_required'])
        if report['transcribed'] and a.render:
            return dict(result,status='review_first',next_action='由 Codex 对照原声复听 source-review.srt，再经 --captions 载入核过的原片时间轴字幕')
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
    except (ValueError,OSError,TypeError,RuntimeError,AttributeError,KeyError,IndexError,ImportError,sp.SubprocessError) as exc:
        result=dict(status='stopped',reason=str(exc)[:280],matched_skill=owner)
    print(json.dumps(result,ensure_ascii=False))
    if result.get('status')=='stopped':raise SystemExit(2)
