"""One text input. Local resources are configured once, not authored as an episode rundown."""
from pathlib import Path
import argparse,sys,tempfile,subprocess as sp
from source import save,sha,read,fingerprint
HERE=Path(__file__).parent.resolve()
def call(*cmd):
    sp.run(list(map(str,cmd)),check=True)
def freeze(path,obj):
    if path.exists():
        if fingerprint(read(path))!=fingerprint(obj):raise ValueError(str(path.name)+' 发生变化，请开新输出目录')
    else:save(path,obj)
def execute(script,profile,out,work,stage='direct',adaptive=False,fetch=False,external=None,vertical=False,methods=None):
    import director,sequence
    out=Path(out).resolve();work=Path(work).resolve();script=Path(script).resolve(strict=True)
    out.mkdir(parents=True,exist_ok=True);work.mkdir(parents=True,exist_ok=True)
    text=script.read_text('utf-8-sig')
    if script.suffix.lower() not in ('.txt','.md') or not text.strip():raise ValueError('需要非空纯口播稿')
    # The source type, never a previous installation, determines editorial authority.
    imported=adaptive and script==out.parent/'manuscript.txt' and (out.parent/'upstream.json').is_file()
    guide=None
    if imported:
        from factory_sync import direct,steer
        guide=direct(text,out,None,(methods or {}).get('kind','大博主多轨特效'),True)
    d=director.decide(text,guide)
    freeze(out/'decisions.json',d);freeze(out/'needs.json',d['requests'])
    freeze(out/'receipt.json',dict(inputs=['brief'] if imported else ['text'],input_sha256=sha(script),normalized=d['script_hash'],decision_sha256=fingerprint(d),chapters=len(d['chapters']),beats=len(d['beats']),pending_sources=sum(r['purpose']=='证据待核' for r in d['requests'])))
    print('director',len(d['chapters']),len(d['beats']),fingerprint(d),flush=True)
    if (fetch or external or vertical or stage=='handoff') and not adaptive:raise ValueError('请同时启用 --adaptive')
    if adaptive:
        import scout,craft,rhythm
        if methods:freeze(out/'production.json',methods)
        freeze(out/'design.json',rhythm.semantic(d))
        import visual
        from reader import read_semantics
        reader=(read(profile).get('reader','off') if profile and Path(profile).is_file() else 'off')
        cache=out/'semantics.json'
        if cache.exists():
            result=read(cache)
            if result['input']!=d['script_hash'] or result['reader']!=reader:raise ValueError('语义输入或模型变化，另建工程')
            assist=result['assist']
        else:
            assist,log=read_semantics(d['beats'],reader)
            freeze(cache,dict(input=d['script_hash'],reader=reader,assist=assist,analysis=log))
        book=visual.plan(d['beats'],(methods or {}).get('kind',visual.MULTI),assist)
        freeze(out/'visual.json',book)
        freeze(out/'scout.json',dict(search=scout.topics(d),create=craft.requests(d)))
    if stage=='direct':return
    if adaptive and (out/'reading.json').is_file():
        from meaning import overlay
        book=visual.plan(d['beats'],(methods or {}).get('kind',visual.MULTI),overlay(out,d,assist))
        freeze(out/'reviewed-visual.json',book)
    # Model paths are local deployment resources, never supplied by manuscript metadata.
    config=read(profile);allow={'library','factory','voice_python','render_python','asr_model','driver','device','workers','hop','bed','reader','video_factory'}
    if set(config)-allow:raise ValueError('配置只能包含资源和性能选项，不接受导演单或时间码')
    def path(k):
        return (Path(profile).resolve().parent/config[k]).resolve(strict=True)
    index=(Path(profile).resolve().parent/config['library']).resolve()
    # Use the configured render environment for probing stills.
    py=path('render_python') if not Path(config['render_python']).is_symlink() else Path(config['render_python']).absolute()
    if adaptive:
        if fetch and index.name!='approved.json':raise ValueError('自主选材请指向独立图库的 approved.json')
        stock=scout.produce(d,index.parent,py,True) if fetch else (read(index) if index.exists() else [])
        call(py,'-B',HERE/'craft.py','--director',out/'decisions.json','--root',index.parent)
        made=craft.create(d,index.parent)
        index=index.parent/('program-'+fingerprint([stock,made])[:16]+'.json')
        freeze(index,stock+made)
        freeze(out/'media.json',dict(index=index.name,items=stock+made))
    preview=out/('links.json' if adaptive else 'edit.json')
    call(py,'-B',HERE/'sequence.py','--director',out/'decisions.json','--library',index,'--out',preview,*(['--check'] if preview.exists() else []))
    seq=read(preview)
    if seq!=sequence.sequence(d,read(index)):raise ValueError('成片编排并非该稿的自动决策')
    if adaptive:
        seq=rhythm.arrange(d,seq,read(index));seq['vertical']=vertical;preview=out/'edit.json'
        if guide:steer(seq,guide)
        if methods:
            from production import apply
            apply(seq,methods)
        visual.assign(seq,book,methods or {'kind':visual.MULTI},read(index))
        freeze(out/'intent.json',[r['intent'] for r in seq['shots']])
        import json
        keys=sorted({r['asset'] for r in seq['shots'] if r['graphic']=='cutaway' and r.get('asset')}|set(seq['adaptive'].get('sets',[]))|{k for group in seq['adaptive'].get('backgrounds',{}).values() for k in group})
        if keys:
            space=json.loads(sp.check_output([py,'-B',HERE/'sight.py',index],input=json.dumps(keys).encode()))
            freeze(out/'space.json',space);seq['adaptive']['space']=space
        from structures import route
        freeze(out/'coverage.json',visual.report(seq,route(seq['shots'])))
        freeze(preview,seq);print('adaptive',seq['graphics'],flush=True)
    if stage=='bind':return
    if any(work.is_relative_to(Path(p).resolve()) for p in ('/tmp',tempfile.gettempdir())):
        print('提醒：长任务工作目录在系统临时区，重启后可能丢失。请优先给 --work 指定持久化目录。',file=sys.stderr)
    if any(z['purpose']=='证据' for z in seq['missing']):raise ValueError('仍需核实的证据已写入 edit.json。其余镜头的编排保留')
    batch=work/'batches';audio=out/'timed';master=out/'mix';face=work/'visemes';parts=work/'chapters'
    illustrated=(face/'actor.json').is_file()
    if illustrated:
        from illustration import check_actor
        if not adaptive or external or imported:raise ValueError('动漫试演须与纯稿对应')
        actor=check_actor(face)
        if not (audio/'timeline.json').exists():
            call(py,'-B',HERE/'illustration.py',preview,script,work/'preview-speech',audio)
        timed=read(audio/'timeline.json')
        if (not timed.get('illustration') or sha(audio/'voice.wav')!=timed['voice_sha'] or
            timed['input']!=d['script_hash'] or timed['catalog']!=seq['catalog']):raise ValueError('试声与稿件、素材不匹配')
        freeze(face/'binding.json',dict(type='illustration',actor=actor['sha256'],spec=sha(face/'actor.json'),voice=timed['voice_sha'],frames=timed['frames']))
    else:
        voice_id=(read(out.parent/'upstream.json')['brief'].get('assets_ref',{}).get('voice_template') if imported else None) or 'aixiao-light-v1'
        if voice_id not in ('aixiao-light-v1','aixiao-healing-v1'):raise ValueError('原工厂指定音色尚未绑定，拒绝擅自替换')
        if not (batch/'voice.json').exists():
            call(config['voice_python'],'-B',HERE/'chapter_voice.py','--script',script,'--out',batch,'--factory',path('factory'),'--template',voice_id)
        rec=read(batch/'voice.json')
        if rec['template']!=voice_id:raise ValueError('本机音色与编导包不对应')
        if rec['input_sha256']!=sha(script):raise ValueError('录音不属于本稿')
        from chapter_voice import signed_audio,norm
        plan=read(batch/'parts.json')
        if plan['input_sha256']!=rec['input_sha256'] or plan['template']!=rec['template'] or plan['template'] not in ('aixiao-light-v1','aixiao-healing-v1'):raise ValueError('音色或切分锁已改变')
        ptr=0
        for item in rec['parts']:
            signed_audio(batch,item,rec['template'])
            if item['start']!=ptr or item['end']!=ptr+len(norm(item['text'])):raise ValueError('录音范围有重叠或缺漏')
            ptr=item['end']
        if ''.join(norm(item['text']) for item in rec['parts'])!=norm(text):raise ValueError('录音与原文不符')
        # Do not stretch a short program. The 20–30 min editorial brief is checked after performance.
        if not (audio/'timeline.json').exists():
            call(py,'-B',HERE/'clockbook.py','--seq',preview,'--base',batch,'--model',path('asr_model'),'--cache',work/'asr','--out',audio)
        timed=read(audio/'timeline.json')
        if any(z['purpose']=='证据' for z in timed['missing']):raise ValueError('原件展示时长不足，请复核时间轴中的缺项')
        if [z['sha256'] for z in read(audio/'alignment.json')['parts']]!=[z['sha256'] for z in rec['parts']]:raise ValueError('音频已改变，不能复用旧时钟')
        if timed['input']!=d['script_hash'] or timed['catalog']!=seq['catalog'] or [r['layer_hash'] for r in seq['shots']]!=[r['layer_hash'] for r in timed['shots']]:raise ValueError('已计时的版本过期')
        if sha(audio/'voice.wav')!=timed['voice_sha']:raise ValueError('口播已变更')
        gaps=[r['part'] for r in read(audio/'alignment.json')['parts'] if r['coverage']<.64 or any(k['short'] and len(k['text'])>=8 for k in r['review'])]
        if gaps:raise ValueError('需核听'+str(gaps))
    if adaptive and (timed.get('sequence_hash')!=sha(preview) or timed.get('adaptive')!=seq['adaptive'] or not timed.get('stage') or timed.get('vertical')!=vertical):raise ValueError('请重新绑定表演时间轴')
    if stage=='voice':return
    if stage=='handoff':
        import bridge
        bridge.export(out,out/'handoff')
        return
    if not (master/'mix.json').exists():
        call(py,'-B',HERE/'chapter_mix.py','--folder',audio,'--out',master,*(['--bed',path('bed')] if config.get('bed') else []))
    hop=config.get('hop',2)
    if external:
        face=Path(external).resolve(strict=True)
        if read(face/'binding.json').get('type')!='external':raise ValueError('需要已验收的外部表演')
        call(py,'-B',HERE/'bridge.py','check','--master',out,'--out',face)
    elif not illustrated and not (face/'complete.json').exists():
        call(py,'-B',HERE/'viseme.py','--portrait',index.parent/'presenter.png','--voice',audio/'voice.wav','--driver',path('driver'),'--out',face,'--device',config.get('device','cpu'),'--batch','8','--hop',hop)
        freeze(face/'complete.json',dict(binding=read(face/'binding.json'),frames=timed['frames']))
    if stage=='actor':return
    binary=work/('skin-'+sha(HERE/'surface.cpp')[:14]+'.dylib')
    if adaptive:parts=work/('chapters-'+fingerprint([timed['stage'],read(face/'binding.json')])[:16])
    if not external and not illustrated and not binary.exists():call('clang++','-std=c++17','-O3','-dynamiclib',HERE/'surface.cpp','-o',binary)
    call(py,'-B',HERE/'chapter_render.py','render','--job',audio/'timeline.json','--out',parts,'--index',index,'--driver',face,'--binary',binary,'--workers',int(config.get('workers',2)))
    if not (out/'film.mp4').exists():call(py,'-B',HERE/'chapter_render.py','mux','--job',audio/'timeline.json','--out',out/'film.mp4','--chapters',parts,'--mix',master)
    if read(out/'film.receipt.json')['sha256']!=sha(out/'film.mp4'):raise ValueError('成片复核失败')
    freeze(out/'renders.json',read(parts/'chapters.json'));print('done',out/'film.mp4',timed['frames']/25,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--script',required=True);p.add_argument('--profile',default='resources.json')
    p.add_argument('--out',default='result');p.add_argument('--work',default='work')
    p.add_argument('--stage',choices=['direct','bind','voice','actor','handoff','film'],default='direct')
    p.add_argument('--adaptive',action='store_true');p.add_argument('--fetch',action='store_true');p.add_argument('--external')
    p.add_argument('--vertical',action='store_true')
    execute(**vars(p.parse_args()))
