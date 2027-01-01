"""Local b-roll author. Preview by default, explicit apply to a NEW project only."""
from __future__ import annotations
import argparse,json,os,re,shutil,sys,tempfile,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from broll_route import KIT,ROOT,SKILL,TYPE,route,owner,TEMPLATES,replace_recording,only_local_footage,needs_new_voice
from looks import checked,tweak,preset,save_style,local_name,music_choice

def dump(file,obj):
    file.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
def val(p):
    return Path(p).expanduser().resolve() if p else None
def outside(p):
    if p and p.resolve().is_relative_to(KIT):
        raise ValueError('成片和缓存请放在套件外的新目录')
    return p
def create(opt):
    old=owner(opt.from_project)
    if opt.from_project and not old:raise ValueError('需要本关的可编辑工程')
    text=opt.request or ('' if sys.stdin.isatty() else sys.stdin.read().strip())
    req=route(text,opt.from_project,force=True,has_attachment=bool(opt.voice or opt.media))
    if req.get('status')!='matched':return req
    body=req['manuscript']
    prev=old if not body else {}
    head=req['head']
    if prev and ('保存成' in head or '存成' in head or '保存为' in head or '另存为' in head or '专属' in head and '保存' in head):
        name=opt.save or re.sub(r'^(?:.*?(?:保存成|存成|保存为|另存为))','',head).split('，')[0].strip('「」“”【】。 ')
        label=re.search(r'[「“【]([^」”】]+)[」”】]',head)
        if not opt.save and label:name=label[1]
        elif not opt.save and ('专属' in name or not name):name='我的专属风格'
    else:name=opt.save
    if name:
        if not prev:raise ValueError('请指定要保存样式的旧工程')
        created=save_style(name,prev['style']) if opt.apply else None
        return dict(status='saved' if created else 'preview',name=name,file=str(created or ''),matched_skill=SKILL)
    manuscript=body or prev.get('manuscript','')
    personal=opt.preset or local_name(head)
    if personal and req['explicit_style']:raise ValueError('请选择个人样式或内置样式中的一个')
    start=preset(personal) if personal else (old['style'] if old and not req['explicit_style'] else TEMPLATES[req['style_code']])
    style=tweak(start,head)
    if re.search(r'16[:：]9|横屏|横版',head):
        raise ValueError('本关当前仅输出竖屏，请确认是否继续用竖屏')
    if '换成我的实拍' in head and not opt.media:raise ValueError('请关联这次的实拍文件夹')
    changed=bool(prev and (personal or req['explicit_style'] or opt.media or opt.board or opt.generated or opt.user_only))
    source='generated' if opt.generated else ('user-only' if opt.user_only else req['source'])
    if prev and prev.get('source') and source=='auto' and not opt.media:source=prev['source']
    if only_local_footage(head):
        if source=='generated':raise ValueError('请确认只用实拍或只用生成空镜')
        source='user-only'
        changed=True
    board=json.loads(opt.board.read_text('utf8')) if opt.board else prev.get('board',{})
    if not isinstance(board,dict):raise ValueError('镜头说明需要结构化映射')
    media=val(opt.media) or val(prev.get('media'))
    from footage import candidates,arrange,take_audio,prepare,inspect,fingerprint
    from captions import wording,timing,srt_text,intent,norm
    from soundtrack import read,energy,size,mix,HZ
    from delivery import deliver,local_engine
    if source=='generated' and not opt.generated and not manuscript:
        raise ValueError('请先完成录音转写并确认分镜，再创作新空镜')
    if source=='generated' and not opt.generated and not (prev and prev.get('source')=='generated'):
        return dict(status='needs_generated_video',matched_skill=SKILL,
            reason='需经授权的生成视频文件，保留来源。无需把实拍包装为生成画面。',
            prompts=['竖屏实景感空镜，主体和镜头有真实运动，避免人物正脸、标志和字幕，'+s
                     for s in (board.get('visuals') or [a+b for a,b,_ in wording(manuscript,board)])])
    voice=val(opt.voice) or (take_audio(media,'voice') if opt.media and not opt.speaker else None)
    replacing=bool(prev and replace_recording(head))
    if replacing and not voice:
        return dict(status='needs_input',matched_skill=SKILL,reason='请指定本次的新配音文件，旧录音保持不动。')
    if prev and voice and (replacing or opt.voice or voice!=val(prev.get('voice'))):
        # A different recording may be a different story. Never bind it to old caption positions.
        if replacing and voice==val(prev.get('voice')):
            return dict(status='needs_input',matched_skill=SKILL,reason='选中的是上一版的录音，请指定新配音文件。')
        if voice!=val(prev.get('voice')):
            manuscript=''
            changed=True
            if not opt.board:board={}
            if not opt.media:
                media=None
    if not voice and not opt.speaker:voice=val(prev.get('voice'))
    generated_before=str(prev.get('voice_origin','')).startswith('离线预设')
    if generated_before and not (opt.voice or opt.media) and (req['explicit_style'] or personal or re.search('人声|讲得|语气|换配音|重新配音|换个声音|女声|男声',head)):
        voice=None
    if voice and not generated_before and not (opt.voice or opt.media) and re.search('女声|男声|语气.{0,7}(轻快|有力|轻柔)|人声.{0,7}(轻快|有力|轻柔)',head):
        raise ValueError('当前为外部录音，改语气需另配人声。请确认新音色或关联另一段录音。')
    if not personal and not req['explicit_style'] and re.search('选(?:我的)?(?:专属|个人)(?:风格|模板)',head) and not prev:
        raise ValueError('没有找到已保存的个人风格，请核对本机的名称')
    if opt.voice and opt.speaker:raise ValueError('请选录音或新配音')
    if prev and needs_new_voice(head) and not (opt.voice or opt.speaker or opt.media or generated_before):
        raise ValueError('请关联新录音或确定要使用的音色')
    use_builtin=music_choice(head,style['style_code'])
    attached=val(opt.music) or (take_audio(media,'music') if opt.media and not use_builtin else None)
    if prev and re.search(r'(?:换|改|用我).{0,5}(?:配乐|音乐|BGM|伴奏)|(?:音乐|配乐|BGM|伴奏).{0,2}(?:换|改成)',head,re.I) and not (attached or use_builtin):
        raise ValueError('请关联授权音乐，或说低频脉冲、明快节拍、轻柔钢琴中的一种')
    custom=attached or (None if use_builtin else val(prev.get('custom_music')))
    if attached:style['audio']['mute']=False
    music=custom or ROOT.parent/'text-motion-card'/'templates'/'music'/style['audio']['music']
    fonts=val(opt.fonts) or val(prev.get('fonts'))
    cache=outside(val(opt.cache) or val(prev.get('cache')) or Path.home()/'.cache/aixiao-cut/footage')
    binding=val(opt.generated) or val(prev.get('generated')) if source=='generated' else media
    rows=candidates(source,binding,cache,board.get('media',{}))
    marks=board.get('starts',[])
    if (opt.voice or opt.speaker or opt.media) and prev and not opt.board:marks=[]
    recording=None
    review=prev.get('recognition') if not (opt.voice or opt.speaker or opt.media) else None
    if not voice and (not manuscript or req['recording']):
        return dict(status='needs_input',matched_skill=SKILL,reason='请关联本次解说录音或文件夹。只有音乐时，请另附解说稿或人声。')
    from recording import recognize,available
    if not manuscript or (req['recording'] and voice and not marks and available()):
        recording=recognize(voice)
        if not manuscript:manuscript=recording[0]
    words=wording(manuscript,board)
    if recording:
        from recording import align
        marks,review=align(recording,words)
        board['starts']=marks
    if voice:
        length=len(recording[3])/HZ if recording else inspect(voice,'a')['seconds']
        if length>440:raise ValueError('旁白过长，请先分段')
    else:
        length=len(norm(manuscript))/style['audio']['syllables']
        marks=[]
    model_ready=all(f.exists() for f in local_engine())
    voice_name=opt.speaker or style['audio']['speaker']
    def timeline(seconds):
        frames,n,edges=size(seconds,style['audio']['speed'])
        if voice and marks:
            cuts=[int(round(m*30/style['audio']['speed'])) for m in marks]+[frames]
            if len(cuts)!=len(words)+1:raise ValueError('字幕起点数与文案不符')
        else:cuts=[round(frames*i/len(words)) for i in range(len(words)+1)]
        if review and marks and style['audio'].get('beats_per_shot')!=6:
            from recording import snap
            edges=snap(edges,cuts)
        return frames,edges,cuts
    frames,edges,cuts=timeline(length)
    def plan(edges,cuts):
        if not changed and prev and len(prev['shots'])==len(edges)-1:return prev['shots']
        hints=intent(words,cuts,edges,board)
        return arrange(hints,rows,style,manuscript if not board.get("visuals") else "")
    if not opt.apply:
        view=plan(edges,cuts)
        return dict(status='preview',matched_skill=SKILL,scene_name=TYPE,style_name=style['display_name'],
                    style=style,shots=view,seconds=frames/30,voice=str(voice or ('离线预设 '+voice_name if model_ready else '需关联授权人声或配置本地音色')),music=str(music) if not style['audio']['mute'] else None,
                    fetch_needed=[r['id'] for r in view if not Path(r['path']).is_file()],recognition=review,
                    caption_starts=marks if review else None)
    if not opt.out:raise ValueError('请指定新工程目录')
    dest=outside(opt.out.resolve())
    if dest.exists() or opt.out.is_symlink():raise ValueError('新工程目录已存在，请另存，原件已保留')
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Keep a reviewed shot order whenever the new recording fits the same number of cuts.
    selected=plan(edges,cuts) if not voice else None
    with tempfile.TemporaryDirectory(prefix='.broll-',dir=dest.parent) as tmpdir:
        tmp=Path(tmpdir);stage=tmp/'project';stage.mkdir()
        generated_voice=not voice
        if generated_voice:
            voice,marks=deliver(words,manuscript,tmp,style['audio'],opt.speaker)
        elif not marks and prev and 'starts' in board:
            board.pop('starts',None)
        arr=read(voice);energy(arr)
        if not .08<=len(arr)/HZ/len(norm(manuscript))<=1.23:raise ValueError('录音和稿件时长不符，请确认')
        frames,edges,_=timeline(len(arr)/HZ)
        cuts,timing_mode=timing(words,arr,marks,style['audio']['speed'],frames)
        if board.get('end') is not None and not generated_voice and not (prev and (opt.voice or opt.media) and not opt.board):
            end=round(float(board['end'])*30/style['audio']['speed'])
            if not cuts[-2]+6<=end<=frames:raise ValueError('字幕尾点超出当前时间轴')
            cuts[-1]=end
        elif generated_voice or opt.voice or opt.media:
            board.pop('end',None)
        shots=prepare(selected if selected and len(selected)==len(edges)-1 else plan(edges,cuts),opt.fetch)
        tmpmix=tmp/'mix.wav'
        sound=mix(voice,music,frames/30,style,tmpmix,len(edges)-1)
        from film import render
        v=stage/'video.mp4'
        qa=render(shots,edges,words,cuts,style,fonts,tmpmix,tmp,v)
        (stage/'captions.srt').write_text(srt_text(words,cuts),'utf-8')
        if generated_voice:
            shutil.copyfile(voice,stage/'narration.wav')
            voice=dest/'narration.wav'
            sound['narration']=str(voice)
        if marks:board['starts']=marks
        else:board.pop('starts',None)
        project=dict(schema=1,skill=SKILL,manuscript=manuscript,source=source,style=style,shots=shots,board=board,recognition=review,
            edges=edges,subtitle_frames=cuts,media=str(media or ''),cache=str(cache),voice=str(voice),
            generated=str(binding or '') if source=='generated' else '',custom_music=str(custom or ''),fonts=str(fonts or ''),
            soundtrack=sound,voice_origin='离线预设 '+voice_name if generated_voice else opt.credit or (prev.get('voice_origin','provided') if not opt.voice and not opt.media else 'provided'))
        qa.update(timing='sentence-aligned' if generated_voice else ('recognized' if review else timing_mode),source_count=len(shots),intervals=[round((b-a)/30,3) for a,b in zip(edges,edges[1:])],
                  sha256=fingerprint(v),requires_review=['镜头语义与来源','音色与字幕同步','无明显水印或人物正脸'])
        dump(stage/'project.json',project);dump(stage/'checks.json',qa)
        refs=[f"{i+1}. {r['source']}  {r['url'] or Path(r['path']).name}" for i,r in enumerate(shots)]
        (stage/'credits.txt').write_text('\n'.join(refs+['语音　'+project['voice_origin'],'配乐　'+(music.name if sound['music'] else '无')]),'utf-8')
        if dest.exists():raise ValueError('新目录在渲染时已被占用，未覆盖')
        stage.rename(dest)
    return dict(status='rendered',matched_skill=SKILL,output=str(dest/'video.mp4'),checks=qa)

def main():
    p=argparse.ArgumentParser(description='空镜混剪解说，默认仅预览')
    for k in ('from-project','media','cache','voice','music','fonts','board','out','generated'):p.add_argument('--'+k,type=Path)
    for k in ('request','save','preset','speaker','credit'):p.add_argument('--'+k)
    for k in ('fetch','apply','user-only'):p.add_argument('--'+k,action='store_true')
    try:
        r=create(p.parse_args())
    except (OSError,ValueError,KeyError,ImportError,TypeError,IndexError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(status='blocked',reason=str(exc)[:350]),ensure_ascii=False));return 2
    print(json.dumps(r,ensure_ascii=False));return 0
if __name__=='__main__':raise SystemExit(main())
