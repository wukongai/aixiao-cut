"""Host-authored vector storyboards. A visual policy never selects a plot."""
from __future__ import annotations
import base64
import json
import math
import re
import shutil
from pathlib import Path
from story_data import ROOT, EXT, require, numbered, load
from story_render import digest

MODES={'画风':'style','画风型':'style','固定角色':'character','固定角色型':'character',
       '固定模板':'fixed','固定模板型':'fixed','原样板':'fixed',**{k:k for k in ('style','character','fixed')}}
CAST='ink-girl-01'
LOCKS=['短黑发与双发夹','同一张脸与耳钉','条纹衫与外套']
COLORS={'ink','paper','accent','white','shade','black','none'}
BASE={'type','x','y','turn','scale','opacity'}
PAINT={'fill','stroke','pen'}
FIELDS={
    'path':PAINT|{'d','draw'},'wash':PAINT|{'d'},'hatch':PAINT|{'d'},
    'oval':PAINT|{'w','h'},'rect':PAINT|{'w','h','radius'},
    'group':{'layers','clip'},'use':{'name'},
    'girl':{'fear','smile','tilt','left','right','look','nod'},
    'glow':{'r','fill'},'rain':{'count','wind','stroke','pen'},
    'mist':{'w','h','fill'},'ripple':{'w','h','stroke','pen'}
}
LIMITS={'x':(-12000,12000),'y':(-12000,12000),'turn':(-3600,3600),'scale':(.001,12),
        'opacity':(0,1),'pen':(.1,140),'w':(.01,9000),'h':(.01,9000),'radius':(0,3000),
        'r':(1,3000),'wind':(-600,600),'draw':(0,1),'look':(-1,1),'nod':(-40,40),
        'left':(-165,165),'right':(-165,165),'fear':(0,1),'smile':(0,1),'tilt':(-55,55)}
MAX_BYTES=2_000_000


def policy(tpl,mode):
    return {'mode':mode,'keep':tpl['keep']+(LOCKS if mode=='character' else []),
            'invent':['空间、构图与光线','动作与物件','情绪和转折','四幕衔接'] if mode!='fixed' else [],
            'cast':CAST if mode=='character' else None,'reuse_shots':mode=='fixed'}


def prepare(spec,args,data,legacy):
    from animation import SCHEMA,template
    mode=MODES.get(args.mode) if args.mode else spec.get('mode')
    if args.mode: require(mode,'模式应为 style、character 或 fixed')
    if legacy and not args.mode:mode='fixed'
    if args.preset and not args.mode and mode=='fixed':mode=None
    mode=mode or template(spec['style'])['default_mode']
    spec.update(schema=SCHEMA,mode=mode,cast=CAST if mode=='character' else None)
    if mode=='fixed':
        require(not (args.design or 'design' in data or args.pictures),'固定样板与原创分镜不能混用')
    else:
        require('motion' not in data,'旧 motion 指定了固定情节。复用旧片用 --mode fixed，新稿请去掉 motion 并设计新分镜')
        if args.design:
            require(args.design.stat().st_size<=MAX_BYTES,'原创分镜超过 2 MB')
            data['design']=load(args.design)
    return mode


def number(x,lo,hi):
    require(type(x) in (int,float) and math.isfinite(x) and lo<=x<=hi,
            f'关键帧数值应在 {lo} 和 {hi} 之间')


def curve(value,key):
    lo,hi=LIMITS[key]
    if isinstance(value,list):
        require(2<=len(value)<=36,'每项动画需 2 到 36 个值')
        if isinstance(value[0],list):
            last=-1
            for pair in value:
                require(isinstance(pair,list) and len(pair)==2,'关键点使用 [进度,值]')
                at,v=pair
                number(at,0,1);number(v,lo,hi)
                require(at>last,'关键帧进度必须递增')
                last=at
        else:
            for v in value:number(v,lo,hi)
    else:number(value,lo,hi)


def pigment(v):
    require(isinstance(v,str) and (v in COLORS or re.fullmatch(r'#[a-fA-F0-9]{6}(?:[a-fA-F0-9]{2})?',v)),
            '颜色限调色板名称或 #RRGGBB[AA]')


def path_data(d):
    require(isinstance(d,str) and 3<=len(d)<=14000 and
            re.fullmatch(r'[Mm][MmLlHhVvQqTtCcSsAaZz0-9+.,\s-]+',d),'只允许矢量路径数据')
    require(len(re.findall(r'\d+',d))>=2 and not re.search(r'\d{9}',d),'路径数值异常')


def validate_design(design,lines,mode):
    require(isinstance(design,dict) and set(design)<={'frames','symbols'} and
            len(json.dumps(design,ensure_ascii=False,allow_nan=False).encode())<=MAX_BYTES,'分镜仅含 frames、symbols，最多 2 MB')
    frames=design.get('frames')
    symbols=design.get('symbols',{})
    require(isinstance(frames,list) and len(frames)==4,'请为新故事创作四幕')
    require(isinstance(symbols,dict) and len(symbols)<=64 and all(re.fullmatch(r'[\w-]{1,36}',k) for k in symbols),
            '符号名限文字、数字、下划线和短横线')
    touched=set()
    total=0
    def inspect(layers,depth=0,stack=(),still=False):
        nonlocal total
        require(depth<=10 and isinstance(layers,list) and 0<len(layers)<=480,'图层列表为空、过长或嵌套过深')
        actors=0
        for item in layers:
            total+=1
            require(total<=5000 and isinstance(item,dict),'分镜过于复杂或图层无效')
            kind=item.get('type')
            require(isinstance(kind,str) and kind in FIELDS,'不支持的图层 '+str(kind))
            unknown=set(item)-BASE-FIELDS[kind]
            require(not unknown,'不支持的图层属性 '+str(sorted(unknown)))
            for key,value in item.items():
                if key in LIMITS:
                    require(not (still and isinstance(value,list)),'动态参数请放到 layers 中')
                    curve(value,key)
                if key in ('d','clip'):path_data(value)
                if key in ('fill','stroke'):
                    if key=='fill' and isinstance(value,list):
                        require(2<=len(value)<=6 and kind in ('path','rect','oval','wash','hatch'),'渐变仅用于图形')
                        for v in value:pigment(v)
                    else:pigment(value)
            if kind in ('path','hatch','wash'):path_data(item.get('d'))
            if kind in ('oval','rect','mist','ripple'):require('w' in item and 'h' in item,'此图层需要 w、h')
            if kind=='rain':
                require(type(item.get('count',120)) is int and 1<=item.get('count',120)<=400,'雨线数量超限')
            if kind in ('rain','ripple','girl'):require(not still,'活动角色和效果须放在 layers 内')
            if kind=='girl':
                actors+=1
                if mode=='character':
                    require(not stack and depth==0,'固定主角须在主图层，不能藏在符号或裁切中')
                    require(all(k in item for k in ('x','y')),'请设置主角脸部中心位置')
                    require(item.get('opacity',1)==1,'主角不能透明')
                    for k,lo,hi,default in [('x',115,950,540),('y',230,1270,720),('scale',.26,1.72,1)]:
                        vals=item.get(k,default)
                        for v in (vals if isinstance(vals,list) else [vals]):
                            number(v[1] if isinstance(v,list) else v,lo,hi)
            if kind=='group':actors+=inspect(item.get('layers'),depth+1,stack,still)
            if kind=='use':
                key=item.get('name')
                require(isinstance(key,str) and key in symbols and key not in stack,'未定义或循环引用的符号')
                touched.add(key)
                actors+=inspect(symbols[key],depth+1,stack+(key,),still)
        return actors
    for i,(row,line) in enumerate(zip(frames,lines)):
        require(isinstance(row,dict) and set(row)<={'line','shot','background','back','layers','dark'},
                f'第 {i+1} 幕字段超出约定')
        require(row.get('line')==line,f'第 {i+1} 幕与旁白不匹配，请为新稿重新编排')
        require(isinstance(row.get('shot'),str) and 1<=len(row['shot'].strip())<=240,'请逐幕注明内容和动作')
        require(type(row.get('dark',False)) is bool,'dark 只能为布尔值')
        bg=row.get('background','paper')
        if isinstance(bg,list):
            require(2<=len(bg)<=6,'背景渐变需 2 至 6 色')
            for v in bg:pigment(v)
        else:pigment(bg)
        if row.get('back')!=[] and 'back' in row:inspect(row['back'],still=True)
        n=inspect(row.get('layers'))
        if mode=='character':require(n==1,f'第 {i+1} 幕需一个固定女孩图层')
    require(set(symbols)==touched,'删除未使用的符号，防止带入旧稿素材')
    return design


def illustration_files(folder):
    if folder is None:return []
    pics=numbered(folder,EXT)
    require(all(pics),'原创配图按 01 至 04 提供，需四张')
    require(len({digest(f) for f in pics})==4,'四幅背景必须不同')
    return pics


def copy_pictures(pics,target):
    if not pics:return
    target.mkdir()
    for i,p in enumerate(pics,1):
        shutil.copyfile(p,target/(f'{i:02}'+p.suffix.lower()))


def direct(data,spec,pics):
    mode=spec['mode']
    if 'design' not in data:
        return dict(ready=False,author='host',
                    briefs=[dict(line=line,shot=moment,back=[],layers=[]) for line,moment in
                            zip(data['lines'],data.get('visuals',data['lines']))],
                    next_action='由宿主阅读创作指南，逐幕设计新的图层和动作，写入 design.frames。不得用旧片替代。')
    plan=validate_design(data['design'],data['lines'],mode)
    return dict(ready=True,design=plan,
                plates=[p.name for p in pics])


def clean_frames(project,work,board):
    """Check motion in caption-free art independently of the narration."""
    from playwright.sync_api import sync_playwright
    saved=work/'illustrations'
    saved.mkdir()
    rows=[]
    with sync_playwright() as driver:
        browser=driver.chromium.launch(headless=True)
        try:
            p=browser.new_page(viewport={'width':1080,'height':1920})
            p.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
            p.goto((project/'index.html').as_uri())
            p.evaluate('window.readyArt')
            p.evaluate('window.cleanFrame=true')
            for i,(a,b) in enumerate(zip(board['cuts'],board['cuts'][1:]),1):
                pixels=p.evaluate("""([a,b])=>{
                  const get=f=>{window.__timelines.story.seek(a+(b-a)*f)
                    return document.querySelector('canvas').toDataURL().split(',')[1]}
                  return [get(.13),get(.56),get(.84)]
                }""",[a,b])
                require(len(set(pixels))>=2,f'第 {i} 幕画面静止，请给主体或环境设置动作')
                path=saved/f'{i:02}.png'
                path.write_bytes(base64.b64decode(pixels[1],validate=True))
                rows.append(digest(path))
        finally:browser.close()
    require(len(set(rows))==4,'分镜重复，请按旁白重新创作画面')
    return rows
