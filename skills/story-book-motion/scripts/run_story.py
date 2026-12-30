#!/usr/bin/env python3
"""Produce one immutable four-scene project. Preview is side-effect free."""
from __future__ import annotations
import argparse
import copy
import json
import os
import sys
from pathlib import Path
sys.dont_write_bytecode=True
from story_data import EXT, numbered, story, require, scene, visual_plan, edit, load,save,validate_looks
import performance
from story_render import audio,make_project,check_art,render,srt,digest


def parse():
    p=argparse.ArgumentParser(description=__doc__)
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument('--story',type=Path)
    source.add_argument('--from-project',type=Path)
    p.add_argument('--style',help='A/B/C 插画，D 春水，E 一个句号')
    p.add_argument('--mode',help='style 只锁画风 | character 固定角色 | fixed 复用旧片分镜')
    p.add_argument('--design',type=Path,help='宿主按稿创作的四幕图层 JSON')
    p.add_argument('--preset',type=Path)
    p.add_argument('--save-preset',metavar='NAME')
    p.add_argument('--direction',help='进阶模板的局部调整，例如第三幕慢一点')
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
    from animation import route, produce
    require(not args.voice_model or ((args.voice_plan or args.auto_voice) and not args.speech),'模型路径只用于本机合成')
    require(not (args.voice_plan and (args.mix or args.tts or args.auto_voice)),'配音方案只能单独使用或配合四段授权旁白')
    if args.voice_only:
        require(args.story and args.out and (args.voice_plan or args.auto_voice),'配音试听需要 --story、--out 和 --voice-plan 或 --auto-voice')
        require(not any([args.speech,args.music,args.reset,args.from_project,args.edit,args.replace,args.direction,args.save_preset]),'配音试听只处理新稿四句')
        lines=story(args.story)['lines']
        choice=performance.selection(args,lines)
        performance.require_source(choice,args.voice_model)
        path=args.out.resolve()
        require(not path.exists(),'请用新目录保留旧配音')
        plan=performance.perform(choice,lines,path,args.voice_model)
        print(json.dumps(dict(out=str(path),voice=plan,clips=4),ensure_ascii=False))
        return
    if route(args):
        return produce(args)
    if args.from_project:
        require(not (args.music or args.tts or args.mix or args.speech or args.voice_plan or args.auto_voice),'续改保留声音，换稿请新建工程')
        base=args.from_project.resolve()
        saved=load(base/'qa-manifest.json')
        require(saved.get('passed') is True,'上次未通过技术检查')
        initial=base/'original' if (base/'original').is_dir() else base
        data,looks,images,args.mix=previous(initial if args.reset else base)
        if args.style: looks=[scene(args.style,i) for i in range(4)]
        if args.reset: require(not (args.replace or args.edit or args.style or args.pictures),'恢复样板请单独执行')
    else:
        require(not args.reset,'恢复需要提供 --from-project')
        data=story(args.story)
        looks=[scene(args.style or 'A',i) for i in range(4)]
        images=[None]*4
    if args.pictures: images=numbered(args.pictures,EXT)
    for v in args.replace:
        key,sep,name=v.partition('=')
        f=Path(name)
        require(sep and key in ['1','2','3','4'] and f.is_file() and f.suffix.lower() in EXT,'使用 --replace 3=新插画.png')
        images[int(key)-1]=f
    looks=edit(looks,args.edit)
    plan=visual_plan(data,looks,images)
    plan['voice']=performance.selection(args,data['lines'])
    if args.from_project: performance.inherit(plan['voice'],data['lines'],args.mix.parent)
    if not args.render:
        print(json.dumps(plan,ensure_ascii=False,indent=2))
        return
    require(not plan['missing_images'],'缺图清单 '+str(plan['missing_images']))
    require(args.out,'渲染需要独立的 --out 目录')
    work=args.out.resolve()
    if args.from_project: require(base not in work.parents,'请在旧工程以外另存')
    performance.require_source(plan['voice'],args.voice_model)
    require(args.mix or (args.music and args.music.is_file()),'四图绘本需要授权音乐 --music 或已对齐混音')
    work.mkdir(parents=True,exist_ok=False)
    if args.from_project:
        # Save the initial, trusted media under fixed file names. No user-defined paths in a manifest.
        import shutil
        snap=work/'original'
        (snap/'project').mkdir(parents=True)
        for p in numbered(initial/'project',EXT):
            shutil.copyfile(p,snap/'project'/p.name)
        performance.snapshot(initial,snap)
        for name in ('story.json','sound.wav','looks.json','qa-manifest.json'):
            shutil.copyfile(initial/name,snap/name)
    performance.prepare(args,plan,data['lines'],work)
    save(work/'board.json',plan)
    project=work/'project'
    project.mkdir()
    board,mix=audio(args,data,work)
    save(work/'story.json',board)
    save(work/'looks.json',looks)
    (work/'subtitles.srt').write_text(srt(board['cues']),encoding='utf-8')
    shots=make_project(board,looks,images,project)
    qa=check_art(project)
    save(work/'bounds.json',qa)
    v=render(project,mix,board,work,args.hyperframes,args.workers)
    save(work/'qa-manifest.json',dict(qa,video=v,passed=True,pictures=[digest(x) for x in shots],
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
