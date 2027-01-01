"""Bind fresh typography to a manuscript. Never execute a file supplied by the user."""
from __future__ import annotations
import math
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from edits import ROLES, STYLE, initial, matches, resolve, color_value, read_previous
from golden_render import choose_music
from run_text_motion import load_local_template as template, TEMPLATES_DIR

NAME = 'text-motion-card'


def require(ok, message):
    if not ok:raise ValueError(message)


def library(name):
    from engine.direction import looks
    looks.safe_name(name)
    for code in STYLE:
        spec=template(code)
        require(name not in (spec['display_name'],*spec['aliases']), '个人风格请避开内置样式名')
    folder=looks.library()/NAME/name
    require(not folder.parent.is_symlink() and not folder.is_symlink(), '个人风格目录不能是链接')
    return folder


def clean(look):
    """A positive allowlist, even if the source project came from another machine."""
    base,style=look['base'],look['style']
    require(base in STYLE and style in STYLE and type(look['linked']) is bool,'风格格式无效')
    result=initial(base)
    result.update(style=style,linked=look['linked'])
    for k,v in look['pages'].items():
        require(re.fullmatch('[1-9][0-9]{0,2}',k) and v in STYLE,'无效的页面样式')
        result['pages'][k]=v
    for k,colors in look['colors'].items():
        require(re.fullmatch('0|[1-9][0-9]{0,2}',k),'无效的页码')
        safe={r:color_value(c) for r,c in colors.items() if r in ROLES}
        if safe:result['colors'][k]=safe
    return result


def save(folder,name):
    from engine.direction import VERSION, read, write
    if (folder/'project.json').is_file():
        prior=read(folder/'project.json')
        require(prior.get('skill')==NAME and prior.get('schema')==VERSION,'请选择本关文字工程')
        look=prior['look']
    else:
        source,_=read_previous(folder)
        meta=source['metadata']
        look=meta.get('look') or initial(meta['style_code'])
    data=clean(look)
    dest=library(name)
    dest.mkdir(parents=True,exist_ok=True)
    n=next(i for i in range(1,1000000) if not (dest/f'v{i:06}.json').exists())
    file=dest/f'v{n:06}.json'
    write(file,{'skill':NAME,'version':n,'look':data})
    return file


def recall(name):
    from engine.direction import read
    versions=sorted(library(name).glob('v??????.json'))
    require(versions and not versions[-1].is_symlink(),'没有找到此个人风格')
    doc=read(versions[-1])
    require(doc['skill']==NAME,'风格来源有误')
    return clean(doc['look'])


def trim(look,brief):
    ids={str(b.index) for b in brief.beats}
    look['pages']={i:v for i,v in look['pages'].items() if i in ids}
    look['colors']={i:{k:v for k,v in values.items() if list(matches(brief,look,k,i))}
                    for i,values in look['colors'].items() if i in ids|{'0'}}
    return look


def palette(code,look,i):
    spec=template(code)
    p=spec['palette']
    colors={**look['colors'].get('0',{}),**look['colors'].get(str(i),{})}
    ink=colors.get('body',p['text'])
    accent=colors.get('accent',p['accent'])
    return dict(bg=colors.get('background',p['background']),ink=ink,accent=accent,
                focus=colors.get('focus',accent),strike=colors.get('strike',p.get('strike',accent)),
                muted=p['muted'],font=spec['typography']['family'],weight=spec['typography']['weight'],
                align=spec['layout']['text_align'],code=code,colors=colors,linked=look['linked'])


def script(text,pages):
    require(isinstance(pages,list) and 1<=len(pages)<=99,'请按语义分镜')
    require(not re.search(r'\bwatermark\b|测试水印|样片水印',text,re.I),'请移除测试水印')
    beats=[];lines=[];scenes=[];frames=[0]
    for i,p in enumerate(pages):
        require(isinstance(p,dict) and set(p)<={'text','focus','strike','why','action','seconds'},
                '分镜只接受原句、重音、划词、理由、动作描述和时间')
        for k in ('text','why','action'):
            require(isinstance(p.get(k),str) and p[k].strip(),'请补齐原句、动作与语义理由')
        line=p['text']
        require(len(line)<=500 and any(c.isalnum() for c in line),'页面缺少文字或应继续分句')
        for k in ('focus','strike'):
            word=p.get(k,'')
            require(isinstance(word,str) and (not word or word.strip() and line.count(word)==1),
                    '重音和划词必须是该页原文中的明确片段')
        sec=p.get('seconds')
        require(type(sec) in (int,float) and math.isfinite(sec) and .4<=sec<=120,'页长应为 0.4 至 120 秒')
        frames.append(frames[-1]+round(30*sec))
        lines.append(line)
        scenes.append(dict(p,start=i))
        beats.append(SimpleNamespace(index=i+1,headline=line,role='point' if i else 'hook',
                                     strike_text=p.get('strike','')))
    require(re.sub(r'\s+','',''.join(lines))==re.sub(r'\s+','',text),'分镜须按顺序保留全部原稿')
    require(frames[-1]<=10800,'长稿请分段')
    return SimpleNamespace(beats=beats,source_text=text),dict(lines=lines,cuts=[n/30 for n in frames],scenes=scenes)


def prepare(args,text):
    from engine.direction import VERSION, fingerprint, looks, medium, read, sound_duration, write
    require(not args.render,'请由宿主审核本稿的绘图函数并调用 directed_render.render，不从附件执行代码')
    require(args.out is not None,'请选择新的作品目录')
    require(not (args.scale or args.fps or args.align or args.title),'自由分镜使用本稿标题、排版和 1080×1920 / 30 帧')
    old=None
    if args.from_project:
        require(not (text or args.style or args.preset or args.direct),'续改沿用原稿，新稿请单独生成分镜')
        old=read(args.from_project/'project.json')
        require(old['skill']==NAME and old['schema']==VERSION,'工程类型不匹配')
        pages=[{k:v for k,v in s.items() if k!='start'} for s in old['plan']['scenes']]
        text=''.join(old['plan']['lines'])
        if old['track']['source']=='user_bgm':
            require(args.bgm,'使用个人配乐的工程请重新关联授权音频')
    else:
        require(args.direct and text.strip(),'新稿需由宿主先给出逐页分镜')
        pages=read(args.direct)
    brief,plan=script(text,pages)
    require(not (args.style and args.preset),'请在内置画风和个人风格中选一个')
    prior=old['look'] if old else (trim(recall(args.preset),brief) if args.preset else None)
    code=prior['base'] if prior else template(args.style or 'A')['style_code']
    look=resolve(code,brief,prior,requests=args.edit,colors=args.color+(['accent='+args.accent] if args.accent else []),
                 reset=args.reset,linked=args.gradient)
    pages=[palette(look['pages'].get(str(b.index),look['style']),look,b.index) for b in brief.beats]
    info={'warnings':[]}
    music=choose_music(TEMPLATES_DIR,template(code)['audio'],args.bgm,info)
    if old:
        require(info['audio']['sha256']==old['track']['sha256'],'续改需保留原配乐')
    out=args.out.resolve()
    looks.protect_output(out)
    out.mkdir(parents=True,exist_ok=False)
    length=plan['cuts'][-1]
    if abs(sound_duration(music)-length)>.001:
        target=out/'music.wav'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-stream_loop','-1','-i',str(music),
                        '-map','0:a:0','-t',str(length),'-af',f'afade=t=out:st={max(0,length-.32):.6f}:d=0.32',
                        '-ar','48000',str(target)],check=True)
        music=target
    require(abs(sound_duration(music)-length)<.04,'配乐时长错误')
    a=medium(music)
    key=dict(schema=VERSION,skill=NAME,framesize=[1080,1920],fps=30,audio_mode='bgm_only',plan=plan)
    doc=dict(key,audio=a,images=[],style_code=look['style'],palettes=pages,look=look,track=info['audio'],
             cut_id=fingerprint(dict(key,audio=a['sha'],photos=[])))
    write(out/'project.json',doc)
    return dict(mode='needs_director',template_id=code,passed=True,project=str(out/'project.json'),
                cut_id=doc['cut_id'],warnings=info['warnings'],mp4=None)


if __name__=='__main__':
    import json
    data=initial('A')
    data['colors']={'1':{'accent':'#fc9','word:私有词':'#115511'}}
    assert clean(data)['colors']=={'1':{'accent':'#ffcc99'}}
    row=dict(text='请看原句。',focus='原句',action='出字',why='阅读',seconds=1.1)
    assert script(row['text'],[row])[1]['cuts']==[0,1.1]
    try:
        script('换稿。',[row])
    except ValueError:
        print(json.dumps({'passed':True,'isolated':True}))
    else:
        raise AssertionError('stale plan')
