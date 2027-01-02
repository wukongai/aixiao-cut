"""Per-title resource isolation for a shared deployment. No cues, timing or editorial exceptions."""
from pathlib import Path
import shutil,sys
from source import read,save,sha,fingerprint
from longfilm import freeze,call,HERE
def copy_checked(source,dest,identity):
    if source.is_symlink() or not source.is_file() or sha(source)!=identity:raise ValueError('原始资源未通过身份核对 '+source.name)
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.is_symlink():raise ValueError('资源目标不能为链接')
    if not dest.exists():
        with source.open('rb') as fi,dest.open('xb') as fo:shutil.copyfileobj(fi,fo)
    if sha(dest)!=identity:raise ValueError('已有资源与来源不符 '+dest.name)
def stage(profile,target,fetch,recording,shelf=None):
    """Each new episode gets a fresh collection. No material from unrelated previous searches."""
    cfg=read(profile);base=Path(profile).resolve().parent
    if set(cfg)-{'library','factory','voice_python','render_python','asr_model','driver','device','workers','hop','bed','reader','video_factory'}:raise ValueError('配置只允许本机资源')
    cfg.pop('video_factory',None)  # legacy settings cannot override the installed director
    index=base/cfg['library'];root=index.parent.resolve()
    if not root.is_dir() or root==target.resolve():raise ValueError('请选择独立的公共资源目录')
    reserved=[];refhash=set()
    from taste import collection
    locations={root}
    if shelf:locations.add(Path(shelf).expanduser().resolve(strict=True))
    for loc in locations:
        for ref in collection(loc):
            meta=read(loc/ref['folder']/'edition.json')
            refhash.update(meta['frames'].values())
        reserved.extend([loc/'styles',loc/'gallery'])
    def separate(src,digest):
        real=src.resolve()
        if digest in refhash or any(real.is_relative_to(k.resolve()) for k in reserved):
            raise ValueError('审美参考不能作为画面素材，请单独提供授权原件')
    target.mkdir(parents=True,exist_ok=True)
    if target.is_symlink():raise ValueError('独立图库不能为链接')
    for k in ('render_python','asr_model','bed','factory','driver','voice_python','video_factory'):
        if cfg.get(k) and (k!='voice_python' or '/' in cfg[k]):cfg[k]=str((base/cfg[k]).absolute())
    cfg['library']='assets/approved.json'
    for name in (['studio.png'] if recording else ['studio.png','presenter.png','mesh.npy']):
        src=root/name;meta=src.with_suffix('.json')
        if not src.exists() and not meta.exists():continue
        m=read(meta)
        if not (m.get('approved') is True and m.get('rights') and m.get('source')):raise ValueError('需演播资源授权 '+name)
        separate(src,m['sha256'])
        copy_checked(src,target/name,m['sha256'])
        freeze((target/name).with_suffix('.json'),m)
    table=root/'local.json' if (root/'collection.json').exists() or (root/'local.json').exists() else index
    if table.exists() and (table.is_symlink() or table.resolve().parent!=root):raise ValueError('公共索引越界')
    items=read(table) if table.exists() else []
    pools=[(root,items,'')]
    if shelf:
        base0=Path(shelf).expanduser().resolve(strict=True)
        if not base0.is_dir() or base0==target.resolve():raise ValueError('请指定独立的素材风格库')
        indexes=[]
        for key in ('','materials','images','footage','motion'):
            manifest=base0/key/'approved.json'
            if not manifest.is_file():continue
            if manifest.is_symlink() or not manifest.resolve().is_relative_to(base0):raise ValueError('素材库索引越界')
            indexes.append((manifest.parent,read(manifest),'shelf-'+(key or 'local')))
        if not indexes and not any((base0/g).is_dir() for g in ('styles','gallery')):raise ValueError('库里还没有 approved.json 或 styles')
        pools.extend(indexes)
    combined=[];ids=set()
    for root,entries,prefix in pools:
      for item in entries:
        a=dict(item)
        if prefix:
            if not all(isinstance(v,str) and v.strip() for v in a.get('keywords',[])) or not a.get('keywords'):raise ValueError('请给素材标明语义关键词')
            if not isinstance(a.get('id'),str) or not a['id'] or a['id'].startswith('mesh-'):raise ValueError('请提供独立的素材编号')
            if a.get('kind') not in ('video','still'):raise ValueError('素材只支持静帧或无声视频')
            if prefix=='shelf-motion':
                if a.get('verified'):raise ValueError('动效不能作为事实原件')
                a.update(role='原创动效',generated=True)
        if a.get('id') in ids:raise ValueError('素材编号重复')
        ids.add(a['id'])
        rel=Path(a['file'])
        if (rel.is_absolute() or '..' in rel.parts or any(x.startswith('.') for x in rel.parts) or
            rel.suffix.lower() not in ('.jpg','.jpeg','.png','.webp','.mp4','.mov','.webm','.mkv') or not (root/rel).resolve().is_relative_to(root) or
            not (target/rel).resolve().is_relative_to(target.resolve())):raise ValueError('只接收图库内的普通媒体')
        if a.get('approved') is not True or not a.get('rights') or not a.get('source'):raise ValueError('需素材授权')
        dest=Path(prefix)/rel
        if not (target/dest).resolve().is_relative_to(target.resolve()):raise ValueError('素材目标越界')
        separate(root/rel,a['sha256'])
        copy_checked(root/rel,target/dest,a['sha256'])
        a['file']=str(dest);combined.append(a)
    freeze(target/('local.json' if fetch else 'approved.json'),combined)
    return cfg
def run(project,options):
    from episode import produce
    shelf=options.pop('shelf',None);cartoon=options.pop('cartoon',None)
    project=Path(project).resolve();src=Path(options['source']).resolve(strict=True)
    if project.exists() and (not (project/'input.json').exists() and any(project.iterdir())):raise ValueError('请选择空的新工程目录')
    project.mkdir(parents=True,exist_ok=True)
    brief=src.suffix.lower() in ('.yaml','.yml','.json')
    recording=not brief and src.suffix.lower() not in ('.txt','.md')
    if recording and (options.get('external') or options['stage']=='handoff'):raise ValueError('原片不能替换出镜者')
    cast={}
    if cartoon:
        if recording or brief or options.get('external'):raise ValueError('动漫预演仅适用纯稿')
        from illustration import check_actor
        pack=Path(cartoon).expanduser().resolve(strict=True);meta=check_actor(pack)
        cast['illustration']=sha(pack/'actor.json')
    freeze(project/'input.json',dict(**cast,sha256=sha(src),captions=sha(options['lines']) if options.get('lines') else None,recording=recording,
               external=sha(Path(options['external'])/'binding.json') if options.get('external') else None,vertical=options['vertical'],search=options['fetch']))
    if cartoon:
        dest=project/'work/visemes'
        if not dest.resolve().is_relative_to(project):raise ValueError('演员目录越界')
        copy_checked(pack/'actor.png',dest/'actor.png',meta['sha256'])
        copy_checked(pack/'actor.json',dest/'actor.json',cast['illustration'])
    if brief:
        from factory_sync import intake
        options['source']=intake(project,src,options['stage'])
    import production
    freeze(project/'production.json',production.select(options['kind'],options['look'],options.get('style')))
    dest=project/'output';options.update(out=dest,work=project/'work')
    if options['stage']!='direct' or recording:
        profile=project/'runtime.json'
        cfg=stage(options['profile'],project/'assets',options['fetch'],recording or cartoon,shelf)
        freeze(profile,cfg);options['profile']=profile
    produce(**options)
    if options['stage']!='film':return
    if brief:
        from factory_sync import project_back
        project_back(project,None)
    review=project/'review'
    if not review.exists():
        call(cfg['render_python'],'-B',HERE/'audit_long.py','--master',dest,'--out',review,'--preview')
    receipt=read(dest/'film.receipt.json');audit=read(review/'review.json')
    if receipt['sha256']!=audit['source'] or sha(dest/'film.mp4')!=audit['source'] or sha(review/'inspection.mp4')!=read(review/'inspection.json')['sha256']:raise ValueError('审片版本与成片不符')
    qa=review/'quality.json'
    if not qa.exists():call(cfg['render_python'],'-B',HERE/'verify_media.py',project,'--out',qa)
    check=read(qa)
    if check['movie']!=receipt['sha256'] or check['timeline']!=sha(dest/'timed/timeline.json'):raise ValueError('审片摘要过期')
    revision=project/'revisions'/'auto-1'
    if not revision.exists() and any(v.get('repair') for v in check['risks']) and not options.get('external'):
        call(cfg['render_python'],'-B',HERE/'revise.py',project,'--auto','--version','auto-1')
    change=read(revision/'revision.json') if (revision/'revision.json').exists() else None
    if change and sha(revision/'film.mp4')!=change['film']:raise ValueError('修订母片不符')
    freeze(project/'delivery.json',dict(source=sha(src),master=receipt['sha256'],film='output/film.mp4',
        quality='review/quality.json',verdict=check['status'],human_review='pending',repair=change,
        preview=True,review='review/审片台.html',review_hash=sha(review/'审片台.html'),
        extract='review/inspection.mp4',gaps=read(dest/'coverage.json')['summary'],fallbacks=audit['skipped'],
        check_captions=len(audit['rapid_captions']),frames=audit['frames'],camera=audit['mode_frames']))
    print('review',review/'审片台.html')
