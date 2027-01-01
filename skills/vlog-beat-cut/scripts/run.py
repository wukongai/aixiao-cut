#!/usr/bin/env python3
"""Offline quick-cut workflow. All output uses fresh paths."""
import argparse,json,os,subprocess,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from copy import deepcopy
sys.dont_write_bytecode=True
from vlog_route import route,NAME,TYPES,HOME,belongs


def read(path,limit=4000000):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:raise ValueError('请选择当前工程或本次实拍的有效记录。')
    return json.loads(path.read_text('utf-8'))


def save(p,obj):
    with p.open('x',encoding='utf-8') as fp:json.dump(obj,fp,ensure_ascii=False,indent=2,allow_nan=False)


def checked_media(files,index):
    from scout import inspect,digest,probe
    if not index:return inspect(files)
    data=read(index)
    if not isinstance(data,list) or len(data)!=len(files):raise ValueError('素材列表已变，请重新看样。')
    for file,row in zip(files,data):
        if not isinstance(row,dict) or not all(row.get(k)==v for k,v in probe(file).items()) or row.get('rate')!=10:
            raise ValueError('原片已变，请重新看样。')
        if not isinstance(row.get('features'),list) or abs(len(row['features'])-row['seconds']*10)>4:raise ValueError('看样记录不完整。')
    return data


def build(args):
    from choice import decide,preset
    prev=None
    if args.from_project:
        if not belongs(args.from_project):raise ValueError('请给出实拍卡点快剪工程。')
        p=args.from_project
        prev=read(p/'project.json' if p.is_dir() else p)
    req=route(args.intent,args.from_project)
    if not req or req.get('matched_skill')!=NAME:raise ValueError((req or {}).get('reason','需要实拍卡点快剪请求、5–8 段素材和一句片头标题。'))
    if args.route_only:return req
    lib=args.library or Path.home()/'.local'/'share'/'aixiao-cut'/'styles'/NAME
    def protect(p):
        real=p.expanduser().resolve()
        if real==HOME or HOME in real.parents or 'skills' in real.parts and 'aixiao-cut' in real.parts:
            raise ValueError('请把输出或个人模板放在套件以外的独立目录。')
        return real
    lib=protect(lib)
    if not args.survey:
        config=decide(req,prev,lib)
        if 'save' in config:
            if args.apply:
                if not args.approved:raise ValueError('另存个人风格需确认。')
                target=preset(lib,config['save'],config['style'])
                return dict(status='saved',path=str(target))
            return dict(status='preview',preset=config['save'],style=config['style'])
    if not args.media or not args.media.is_dir():raise ValueError('请选择含 5–8 段实拍的文件夹。')
    media=args.media.resolve()
    from scout import sources,digest
    files=sources(media)
    if args.apply and not args.approved:raise ValueError('预览后需要本次制作授权。')
    if args.out and (args.out.exists() or args.out.is_symlink()):raise ValueError('同名输出已存在，请选择新目录，原件不变。')
    out=protect(args.out) if args.out else None
    if args.survey:
        if not out or not args.apply:return dict(status='preview',sources=[x.name for x in files],action='看样')
        from survey import make
        out.mkdir(parents=True,exist_ok=False)
        return make(files,out)
    from cutlist import note_map,editlist,FPS
    from lettering import art
    from picture import render,cube
    from mix import check,mux
    data=checked_media(files,args.index)
    if prev and [q['sha'] for q in prev['media']]!=[q['sha'] for q in data]:
        raise ValueError('源素材已变。请用原素材继续，或按个人风格新建项目。')
    notes=read(args.notes,32000) if args.notes else (prev['notes'] if prev else {})
    notes=note_map(notes,data)
    prefs=config['style']
    shots=editlist(data,prefs,notes)
    texts=[];seen=set()
    for i,s in enumerate(shots):
        repeat=s['label'] in seen
        a=art(s,i,config['title'],args.font,repeat)
        if a and i:seen.add(s['label'])
        s['ink']=a[5] if a else None
        texts.append(a)
    frames=sum(s['frames'] for s in shots)
    warnings=[]
    if prefs['room'] and not any(q['audio'] for q in data):
        if args.apply and not args.music_only_if_silent:
            raise ValueError('原片没有同期声。请确认仅用配乐，或提供带现场声的原片。')
        warnings.append('所选实拍均为静音。')
    initial=prev['initial'] if prev else deepcopy(config)
    info=dict(skill=NAME,version='1.0.0',title=config['title'],style=prefs,
              style_name=TYPES[prefs['base']]['display_name'],initial=initial,
              media=[{k:v for k,v in x.items() if k!='features'} for x in data],notes=notes,
              timeline=shots,seconds=frames/FPS,frames=frames,warnings=warnings)
    if not args.apply:return dict(status='preview',**info)
    if not out:raise ValueError('需要新的本地工程目录。')
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=out,prefix='render-') as name:
        folder=Path(name)
        for transfer in set(x['hdr'] for x in data):cube(transfer,folder)
        def part(i):
            s=shots[i];f=s['file']
            return render(files[f],data[f],s,i,folder,texts[i])
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(part,range(len(shots))))
        stage=folder/'output.mp4'
        mix=mux(folder,stage,shots,files,data,prefs,warnings)
        qc=check(stage,frames)
        if any(digest(file)!=row['sha'] for file,row in zip(files,data)):raise ValueError('导出期间素材变动，请重试。')
        qc.update(dict(video_sha=digest(stage),sound=mix,all_ink_safe=True,frames=frames))
        save(out/'project.json',info)
        save(out/'quality.json',qc)
        # Exclusive final filename. Only a fully decoded movie becomes visible.
        stage.rename(out/'video.mp4')
    return dict(status='rendered',file=str(out/'video.mp4'),style=info['style_name'],count=len(shots),
                title=config['title'],seconds=info['seconds'],warnings=warnings)


def main():
    p=argparse.ArgumentParser(description='实拍卡点快剪，默认先预览')
    p.add_argument('--intent',default='')
    for k in ('media','index','notes','out','from-project','font','library'):
        p.add_argument('--'+k,type=Path)
    for k in ('survey','route-only','apply','approved','music-only-if-silent'):
        p.add_argument('--'+k,action='store_true')
    args=p.parse_args()
    try:r=build(args)
    except ImportError as e:r=dict(status='needs_input',reason='请先准备本地剪辑依赖。缺少 '+str(e.name))
    except (ValueError,OSError,TypeError,KeyError,AttributeError,IndexError,subprocess.SubprocessError,RuntimeError) as e:
        reason=str(e)[:290] if isinstance(e,ValueError) else '请检查输入、依赖或可写目录。'+type(e).__name__
        r=dict(status='needs_input',reason=reason)
    print(json.dumps(r,ensure_ascii=False))
    if args.apply and r['status']=='needs_input':sys.exit(2)


if __name__=='__main__':main()
