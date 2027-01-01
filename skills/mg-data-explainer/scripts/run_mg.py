"""Run with one intent. Storyboards and timings are handled by the host agent."""
from pathlib import Path
import argparse
import sys
import subprocess
import json
from style import NAME,T,read,write,ensure,route,default,adjust,recall,save,style_only
from planning import validate,quick
from mg_request import options
import movie
import style as library
import speech

def prepare(a):
    prev=read(a.previous/'project.json') if a.previous else None
    if prev:ensure(prev.get('skill')==NAME,'请选择第 04 关工程。独立三维工程要先按原稿、动作和声音导入。')
    if prev:
        code=prev['style']['code']
        ensure(code in T and prev.get('scene_type',library.scene(code))==library.scene(code),'请核对旧工程的类型与风格')
    request=route(a.intent,prev['style']['code'] if prev else None)
    if not request or request['status']!='matched':
        print(json.dumps(request or dict(status='unmatched'),ensure_ascii=False));return
    cmd=request['command'];body=request['manuscript']
    import re
    save_cmd=re.search(r'(?:保存|存成|另存)(?:成|为)?(?:我的)?(?:个人|专属)?(?:风格|模板)?\s*[「“『【]?([\w-]{1,32})?',cmd)
    if a.save or (save_cmd and not a.out):
        ensure(prev and not body,'请指定需要保存风格的原工程')
        name=a.save or save_cmd[1] or '我的数据风格'
        if name in ('风格','模板','以后照这个出'):name='我的数据风格'
        ensure(library.scene(prev['style']['code'])==request['scene_type'],'不能将旧工程存为另一类型')
        print(save(name,prev['style']));return
    if prev and prev.get('schema')=='aixiao-cut/direction-1':
        raise ValueError('独立动效须从原工程用 --direct 续改，不转换成固定分镜')
    if not a.out:
        print(json.dumps(request,ensure_ascii=False));return
    reuse=prev and not body and not a.plan
    style=default(request['style_code'])
    if reuse:
        if style['code']==prev['style']['code']:
            style=dict(prev['style'])
            if request['style_source']=='named':
                style.pop('original_tone',None)
                style['scene_type']=request['scene_type']
        else:
            for key in ('ratio','voice','local','speed','font'):style[key]=prev['style'][key]
    if request['personal'] or a.preset:
        style=recall(a.preset or request['personal'],a.version)
        ensure(library.scene(style['code'])==request['scene_type'],'请选择当前类型下的个人风格')
    restore=bool(reuse and '恢复原样' in cmd)
    initial_style=a.previous/'original-style.json' if reuse else None
    if restore:style=read(initial_style) if initial_style.is_file() else prev['style']
    raw=read(a.plan) if a.plan else prev['story'] if reuse else quick(body,style['code'])
    kind=raw.get('kind')
    mode=request['scene_type']
    expected='chart' if kind in ('series','pair') else 'explain'
    # v1.0 allowed chart and explanation looks on any 2D storyboard. Only grandfather existing edits.
    legacy=bool(reuse and prev.get('legacy_visual', 'scene_type' not in prev) and
                kind!='spatial' and expected!=mode and prev['style']['code'] in ('A','B','C') and
                style['code']==prev['style']['code'])
    ensure(legacy or expected==mode,'文案动作和制作类型不一致，请先核对类型')
    story=validate(raw)
    if body and a.plan:
        original=story.get('brief') or ''.join(story['lines'])
        ensure(''.join(body.split())==''.join(original.split()),'分镜和原文不一致，请核对原文')
        if story.get('brief'):ensure(story.get('approved_narration')==''.join(story['lines']),'创作提纲扩写成旁白后请核对全文再制作')
    style=adjust(style,cmd,len(story['lines']))
    if not reuse:style['local']={k:v for k,v in style['local'].items() if int(k)<=len(story['lines'])}
    if a.props:
        changes=read(a.props)
        for key,values in changes.items():
            ensure(key in ('palette','ratio','voice','local','font','speed'),'请通过制作指令选择类型和画风')
            if key in ('palette','local'):style[key].update(values)
            else:style[key]=values
        style=style_only(style)
    ensure(library.scene(style['code'])==mode,'此处只能更改当前类型下的画风')
    out=a.out.resolve()
    ensure(not out.exists() and library.external(out),'在套件外选择新目录，旧工程保持不变')
    out.mkdir(parents=True)
    write(out/'original-style.json',read(initial_style) if reuse and initial_style.is_file() else prev['style'] if reuse else style)
    source=a.audio
    if reuse:
        import shutil
        original=a.previous/'initial'
        if not original.is_dir():original=a.previous
        (out/'initial').mkdir()
        for name in ('narration.wav','captions.srt','project.json'):
            shutil.copyfile(original/name,out/'initial'/name)
    if reuse and not source and (style['voice']==prev['style']['voice'] or restore) and not a.reread:
        ref=original if restore else a.previous
        source=read(ref/'project.json')
        for f in ('narration.wav','captions.srt'):shutil.copyfile(ref/f,out/f)
        timing={k:source[k] for k in ('cues','frames','duration')}
    else:
        if source is None:source=speech.synth(story,style,out,a.seed)
        marks=read(a.starts) if a.starts else None
        timing=speech.build(out,story,source,marks,a.audio is None or a.generated)
    movie.compose(out,story,style,timing,legacy=legacy)
    print(out/'project.json',flush=True)
    if a.check:movie.verify(out,True)
    if save_cmd:print(save(save_cmd[1] or '我的数据风格',style))
    if a.render:movie.run(out,a.hyperframes)

def main():
    if "--direct" in (sys.argv[1:]):
        sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
        from engine.direction import cli
        return cli("mg-data-explainer", sys.argv[1:])
    p=argparse.ArgumentParser()
    p.add_argument('--intent',default='')
    p.add_argument('--list-types',action='store_true')
    p.add_argument('--render',action='store_true')
    p.add_argument('--check',action='store_true')
    p.add_argument('--generated',action='store_true',help='收短合成音频中的长静音，原声默认保留停顿')
    p.add_argument('--reread',action='store_true')
    for key in ('previous','plan','audio','starts','props','out','export','proof','library'):
        p.add_argument('--'+key,type=Path)
    for key in ('save','preset','hyperframes'):p.add_argument('--'+key)
    for key in ('version','seed'):p.add_argument('--'+key,type=int)
    a=p.parse_args()
    if a.list_types:
        print(json.dumps(options(T),ensure_ascii=False));return
    if a.library:library.LIBRARY=a.library.absolute()
    if a.export:movie.run(a.export.resolve(),a.hyperframes)
    elif a.proof:movie.verify(a.proof.resolve(),True)
    else:
        if not a.intent and not sys.stdin.isatty():a.intent=sys.stdin.read().strip()
        prepare(a)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,KeyError,ImportError,subprocess.SubprocessError) as err:
        print('停止出片，请检查输入或依赖。',str(err),file=sys.stderr)
        sys.exit(2)
