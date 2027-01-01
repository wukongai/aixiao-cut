#!/usr/bin/env python3
"""Produce one immutable four-scene project. Preview is side-effect free."""
from __future__ import annotations
import argparse
import shutil
import json
import sys
from pathlib import Path
sys.dont_write_bytecode=True
from story_data import EXT, numbered, story, require, scene, visual_plan, edit, load,save,validate_looks
import performance
from story_request import read_source, parse_request, catalog, ChoiceNeeded
from story_routing import selection, style_menu
from story_data import illustration_preset, restore_illustration, reframe
from story_render import audio,make_project,check_art,render,srt,digest


def parse():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument('--list-styles',action='store_true',help='按场景列出公开画风与渲染方式')
    source.add_argument('--story',type=Path)
    source.add_argument('--intent',help='风格名和故事，可直接传入完整的一句话')
    source.add_argument('--from-project',type=Path)
    p.add_argument('--style',help='公开风格名，如治愈水彩绘本、水墨代码动画或黑白心理漫画代码动画')
    p.add_argument('--mode',help='style 只锁画风 | character 固定角色 | fixed 复用旧片分镜')
    p.add_argument('--design',type=Path,help='宿主按稿创作的四幕图层 JSON')
    p.add_argument('--preset',type=Path)
    p.add_argument('--camera-plan',type=Path,help='本稿看图后设计的分幕运镜路径')
    p.add_argument('--save-preset',metavar='NAME')
    p.add_argument('--direction',help='局部调整，例如第三幕慢一点')
    p.add_argument('--pictures',type=Path)
    p.add_argument('--replace',action='append',default=[],metavar='N=FILE')
    p.add_argument('--edit',action='append',default=[],metavar='[N.]KEY=VALUE')
    p.add_argument('--reset',action='store_true')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--mix',type=Path)
    mode.add_argument('--speech',type=Path)
    mode.add_argument('--tts',metavar='LOCAL_VOICE',help='明确要求系统试音时使用')
    p.add_argument('--voice-model',type=Path,help='已有 Qwen3-TTS CustomVoice 模型目录')
    p.add_argument('--voice-plan',type=Path,help='宿主根据原稿编排的四句配音方案')
    mode.add_argument('--auto-voice',action='store_true',help='使用已配置的本地 Ollama 和 Qwen3-TTS 自动配音')
    p.add_argument('--music',type=Path)
    p.add_argument('--out',type=Path)
    p.add_argument('--hyperframes',default='hyperframes')
    p.add_argument('--workers',default=2,choices=range(1,7),type=int)
    output=p.add_mutually_exclusive_group()
    output.add_argument('--render',action='store_true')
    output.add_argument('--voice-only',action='store_true',help='仅合成四段旁白供试听，不需要插画')
    return p.parse_args()


def previous(root):
    root=root.resolve()
    require((root/'qa-manifest.json').is_file(),'只能从已完成的工程续改')
    performance.verify_project(root)
    data=story(root/'story.json')
    looks=load(root/'looks.json')
    validate_looks(looks)
    audio=root/'sound.wav'
    images=numbered(root/'project',EXT)
    require(all(images),'原工程不完整')
    return data,looks,images,audio


def main(args):
    from animation import route, produce, direction
    if args.list_styles:
        require(not (args.render or args.voice_only),'查询风格只读')
        print(json.dumps(dict(scene_types=style_menu(catalog())),ensure_ascii=False,indent=2))
        return
    require(not args.voice_model or ((args.voice_plan or args.auto_voice) and not args.speech),'模型路径只用于本机合成')
    require(not (args.voice_plan and (args.mix or args.tts or args.auto_voice)),'配音方案只能单独使用或配合四段授权旁白')
    if args.intent is not None:
        require(not (args.style or args.preset),'调用中已经包含风格，请勿重复指定')
        try:
            args.style, args.intent=parse_request(args.intent)
        except ChoiceNeeded as exc:
            if args.render or args.voice_only:raise
            print(json.dumps(exc.result,ensure_ascii=False))
            return
    advanced=route(args)
    require(not args.camera_plan or not (advanced or args.voice_only or args.reset),
            '自定义运镜仅用于静态插画的新稿或续改')
    data=read_source(args)
    if data is not None and 'lines' not in data:
        print(json.dumps(data,ensure_ascii=False))
        return
    if args.voice_only:
        require(data and args.out and (args.voice_plan or args.auto_voice),'配音试听需要 --story、--out 和 --voice-plan 或 --auto-voice')
        require(not any([args.speech,args.music,args.reset,args.from_project,args.edit,args.replace,args.direction,args.save_preset]),'配音试听只处理新稿四句')
        lines=data['lines']
        choice=performance.selection(args,lines)
        performance.require_source(choice,args.voice_model)
        path=args.out.resolve()
        require(not path.exists(),'请用新目录保留旧配音')
        plan=performance.perform(choice,lines,path,args.voice_model)
        print(json.dumps(dict(out=str(path),voice=plan,clips=4),ensure_ascii=False))
        return
    if advanced:
        return produce(args,data)
    replacing=bool(args.from_project and (args.tts or args.speech or args.voice_plan or args.auto_voice))
    premixed=bool(args.mix)
    if args.from_project:
        require(not (args.music or args.mix),'续改保留配乐')
        require(not args.reset or not (args.replace or args.edit or args.style or args.pictures or args.direction or replacing),'恢复样板请单独执行')
        base=args.from_project.resolve()
        saved=load(base/'qa-manifest.json')
        require(saved.get('passed') is True,'上次未通过技术检查')
        initial=base/'original' if (base/'original').is_dir() else base
        src=initial if args.reset else base
        data,looks,images,original_audio=previous(src)
        receipt=load(src/'qa-manifest.json')
        premixed=receipt.get('premixed',True)
        if receipt.get('music'):
            args.music=src/'music.wav'
            require(digest(args.music)==receipt['music'],'原配乐已变化')
        if replacing:
            require(not premixed and args.music,'原工程只保留整轨混音，需原分轨才能只换配音')
        else:
            args.mix=original_audio
        if args.style: looks=edit(looks,["style="+args.style])
    else:
        require(not args.reset,'恢复需要提供 --from-project')
        looks=restore_illustration(args.spec) if args.preset else [scene(args.style or 'A',i) for i in range(4)]
        images=[None]*4
    if args.pictures: images=numbered(args.pictures,EXT)
    for v in args.replace:
        key,sep,name=v.partition('=')
        f=Path(name)
        require(sep and key in ['1','2','3','4'] and f.is_file() and f.suffix.lower() in EXT,'使用 --replace 3=新插画.png')
        images[int(key)-1]=f
    # Spoken pacing changes when the camera arrives. Keep the approved framing.
    local=[e.replace('speed=','pace=') for e in direction(args.direction)] if args.direction else []
    looks=edit(looks,args.edit+local)
    tracks=load(args.camera_plan) if args.camera_plan else {}
    if args.camera_plan:
        require(tracks and (args.from_project or set(tracks)==set("1234")), "新稿需按实际四图逐幕编排")
    looks=reframe(looks,images,data['lines'],tracks)
    plan=visual_plan(data,looks,images)
    plan.update(style=looks[0]['style_code'],**selection(looks[0]['style_code'],catalog()),lines=data['lines'])
    plan['voice']=performance.selection(args,data['lines'])
    if args.from_project and not replacing: performance.inherit(plan['voice'],data['lines'],src)
    plan['preset']=args.save_preset
    if not args.render:
        print(json.dumps(plan,ensure_ascii=False,indent=2))
        return
    require(not plan['missing_images'],'缺图清单 '+str(plan['missing_images']))
    require(args.out,'渲染需要独立的 --out 目录')
    work=args.out.resolve()
    if args.from_project: require(base!=work and base not in work.parents,'请在旧工程以外另存')
    performance.require_source(plan['voice'],args.voice_model)
    require(args.from_project or not (args.mix and args.music),'混音不能叠加配乐')
    require(args.mix or (args.music and args.music.is_file()),'四图绘本需要授权音乐 --music 或已对齐混音')
    work.mkdir(parents=True,exist_ok=False)
    if args.from_project:
        # Save the initial, trusted media under fixed file names. No user-defined paths in a manifest.
        snap=work/'original'
        (snap/'project').mkdir(parents=True)
        for p in numbered(initial/'project',EXT):
            shutil.copyfile(p,snap/'project'/p.name)
        performance.snapshot(initial,snap)
        if (initial/'music.wav').is_file(): shutil.copyfile(initial/'music.wav',snap/'music.wav')
        for name in ('story.json','sound.wav','looks.json','qa-manifest.json'):
            shutil.copyfile(initial/name,snap/name)
    performance.prepare(args,plan,data['lines'],work)
    save(work/'board.json',plan)
    project=work/'project'
    project.mkdir()
    if args.music:
        from story_render import ff
        if args.music.suffix.lower()=='.wav':shutil.copyfile(args.music,work/'music.wav')
        else:ff('-i',args.music,'-vn','-c:a','pcm_s16le',work/'music.wav')
        args.music=None if args.mix else work/'music.wav'
    board,mix=audio(args,data,work,locked=replacing)
    save(work/'story.json',board)
    save(work/'looks.json',looks)
    (work/'subtitles.srt').write_text(srt(board['cues']),encoding='utf-8')
    shots=make_project(board,looks,images,project)
    qa=check_art(project)
    save(work/'bounds.json',qa)
    v=render(project,mix,board,work,args.hyperframes,args.workers)
    if args.save_preset:
        (work/'presets').mkdir()
        save(work/'presets'/(args.save_preset+'.json'),illustration_preset(looks))
    music=digest(work/'music.wav') if (work/'music.wav').is_file() else None
    save(work/'qa-manifest.json',dict(qa,engine=plan['engine'],scene_type=plan['scene_type'],video=v,passed=True,music=music,premixed=premixed,pictures=[digest(x) for x in shots],
                                    sound=digest(mix),voice_plan=performance.plan_hash(work),style=[t['style_code'] for t in looks]))
    print(json.dumps({'out':str(work),'safe':qa['safe_margins'],'fonts':qa['fonts'],'video':v},ensure_ascii=False))


if __name__=='__main__':
    try:
        if len(sys.argv)==1 and not sys.stdin.isatty():
            request=json.loads(sys.stdin.read(1024) or '{}')
            require(request=={'self_test':True},'请指定 --story 或 --from-project')
            for style in 'ABC':
                validate_looks([scene(style,i) for i in range(4)])
            from animation import defaults
            for style in 'DE': defaults(style)
            print(json.dumps({'passed':True,'templates_checked':5}))
        else: main(parse())
    except Exception as ex:
        print('未交付成片 · '+str(ex),file=sys.stderr)
        sys.exit(1)
