"""Advanced four-scene templates. Stories supply data only, never drawing code."""
from __future__ import annotations
import copy
import json
import re
import shutil
import creative
import performance
from pathlib import Path
from story_data import ROOT,load,save,require,story,timeline
from story_render import audio,check_art,digest,stream_canvas,srt

from story_request import resolve,catalog
from story_routing import selection,ANIMATED
from story_data import ILLUSTRATION_PRESET, LEGACY_ILLUSTRATION
DRAW={'D':'water','E':'dot'}
NAME=r'[\w-]{1,32}'
SCHEMA='story-book-motion/animation-v2'
LEGACY='story-book-motion/animation-v1'


def template(code):
    require(code in DRAW,'请选择水墨代码动画或黑白心理漫画代码动画')
    files=list((ROOT/'templates').glob(f'style-{code.lower()}-*.yaml'))
    require(len(files)==1,'进阶模板缺失或重名')
    result=load(files[0])
    require(result['style_code']==code and result['default_mode'] in ('style','character') and result['keep']
            and len(result['fixed']['beats'])==4 and len(result['fixed']['time'])==5,
            '进阶模板结构错误')
    return result


def validate(spec):
    require(isinstance(spec,dict) and spec.get('schema') in (SCHEMA,LEGACY),'风格文件版本错误')
    keys={'schema','style','scenes','voice'}
    if spec['schema']==SCHEMA:
        keys|={'mode','cast'}
        require(spec.get('mode') in ('style','character','fixed') and
                spec.get('cast')==(creative.CAST if spec['mode']=='character' else None),'角色标识与复用方式不符')
    require(set(spec)==keys and spec['style'] in DRAW,'风格文件字段不匹配')
    require(isinstance(spec['voice'],str) and re.fullmatch(r'[\w][\w ()（）.-]{0,63}',spec['voice']),
            '仅支持本机语音名称')
    scenes=spec['scenes']
    require(isinstance(scenes,list) and len(scenes)==4,'风格应有四幕')
    for row in scenes:
        require(isinstance(row,dict) and set(row)=={'accent','paper','speed','size'},'未识别的风格字段')
        require(isinstance(row['accent'],str) and re.fullmatch('#[a-fA-F0-9]{6}',row['accent']),'点缀色使用 #RRGGBB')
        require(type(row['speed']) in (float,int) and .5<=row['speed']<=2,'动作倍率应为 0.5 至 2')
        require(type(row['size']) is int and (42<=row['size']<=80 or row['size']==0),'字号应为 42 至 80，0 自动')
        options=['xuan','rough','warm'] if spec['style']=='D' else ['print']
        require(row['paper'] in options,'宣纸选项仅适用于水墨代码动画，支持 xuan、rough、warm')
    return spec


def defaults(code):
    tpl=template(code)
    return validate(dict(schema=SCHEMA,style=code,voice='auto',
                         mode=tpl['default_mode'],cast=creative.CAST if tpl['default_mode']=='character' else None,
                         scenes=[dict(accent=tpl['palette']['accent'],speed=1,size=0,paper=tpl['paper'])
                                 for _ in range(4)]))


def direction(request):
    """Common phrasings. Reject unparsed clauses so no edits get lost."""
    edits=[]
    colors={'湖蓝':'#2385a4','青绿':'#267c65','墨绿':'#246b54','朱红':'#cf392e','金色':'#dbab54','蓝色':'#3675c1'}
    for clause in re.split('[、，,。；;]',request.replace(' ','').strip('。')):
        m=re.fullmatch(r'(?:(?:只改|只把|把|仅)?第([一二三四1-4])幕的?|全片|全部)?(.+)',clause)
        require(m,'调整指令为空，请拆成独立改动')
        n,what=m.groups()
        prefix='' if not n else str('一二三四1234'.index(n)%4+1)+'.'
        what=re.sub(r'^(把|将|让)','',what)
        what=re.sub(r'^(动作|动画|运镜)(速度)?','',what)
        color=re.fullmatch(r'(?:点缀色|强调色|红色)(?:换成|改为|改成|换为|调成)(.+)',what)
        paper=re.fullmatch(r'(?:宣纸|纸张|纸纹)(?:质感)?(?:改成|换成|改为|调成|更)?(粗糙|粗粝|粗|暖黄|暖|细腻|原样)(?:一点|些)?',what)
        speed=re.fullmatch(r'(?:调|变|再)?(慢|快)(?:一?点|一些|些|一点点)?',what)
        if color: modification='accent='+colors.get(color[1],color[1])
        elif paper: modification='paper='+('rough' if '粗' in paper[1] else 'warm' if '暖' in paper[1] else 'xuan')
        elif speed: modification='speed='+('0.75' if speed[1]=='慢' else '1.35')
        else: raise ValueError('未识别的微调，请明确目标并转换成参数 '+clause)
        edits.append(prefix+modification)
    return edits


def adjust(spec,edits):
    out=copy.deepcopy(spec)
    for item in edits:
        m=re.fullmatch(r'(?:([1-4])\.)?(speed|accent|paper|size)=(.+)',item)
        require(m,'进阶样式支持 [幕号.]speed/size/accent/paper')
        index,key,value=m.groups()
        val={'speed':float,'size':int}.get(key,str)(value)
        for i,row in enumerate(out['scenes'],1):
            if index is None or i==int(index):row[key]=val
    return validate(out)


def restore_v1(code,data):
    """Only v1 project snapshots could omit their selected variant."""
    raw=data.get('motion',{})
    require(isinstance(raw,dict),'旧版动作参数有误')
    text=''.join(data['lines'])
    if code=='D':
        key='boat' if re.search('船|帆|舟',text) else 'fish' if re.search('尾巴|摆尾|鱼|锦鲤',text) else 'lotus'
    else:
        key='bowls' if re.search('粥|饭|碗',text) else 'cat' if '猫' in text else 'letter'
    data['motion']={template(code)['fixed']['key']:key,**raw}


def artwork(code,data):
    """Explicitly requested fixed shots. Never classify a new story."""
    raw=data.get('motion',{})
    require(isinstance(raw,dict),'motion 应为一个对象')
    fixed=template(code)['fixed']
    field=fixed['key']
    key=raw.get(field,fixed['default'])
    require(isinstance(key,str) and key in fixed['variants'],'原分镜中没有指定的旧版动作')
    plan={field:key,**fixed['variants'][key]}
    fields={'before':(2,2),'after':(2,2),'seal':(1,1)} if code=='D' else {'note':(1,4),'reply':(1,6)}
    require(set(raw)<=set(plan),'存在跨模板或未知动作字段')
    plan.update(raw)
    require(plan.get('symbol','dot') in ('dot','clock'),'漫画符号可用 dot 或 clock')
    for field,(low,high) in fields.items():
        value=plan[field]
        require(isinstance(value,str) and low<=len(value)<=high and re.fullmatch(r'[\w，。！？…]+',value),
                f'{field} 请用 {low} 到 {high} 个文字或标点')
    return plan


def write_project(board,spec,art,project):
    code=spec['style']
    kind=DRAW[code]
    tpl=template(code)
    fresh='design' in art
    config=dict(kind=kind,cuts=board['cuts'],cues=board['cues'],art=art,scenes=spec['scenes'],
                time=[0,1,2,3,4] if fresh else tpl['fixed']['time'],defaultAccent=tpl['palette']['accent'])
    json_text=json.dumps(config,ensure_ascii=False,allow_nan=False)
    payload=json_text.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    base=ROOT/'templates'/'golden'
    page=(base/'animation.html').read_text(encoding='utf-8')
    script='composition' if fresh else kind
    draw=(base/(script+'.js')).read_text(encoding='utf-8')
    if script!='water':
        draw=(base/'character.js').read_text(encoding='utf-8')+'\n'+draw
    page=page.replace('@@DRAW@@',draw).replace('@@SECONDS@@',str(float(board['cuts'][-1])))
    (project/'index.html').write_text(page.replace('@@PARAMS@@',payload),encoding='utf-8')


def route(args):
    specs=catalog()
    if args.style:
        args.style=resolve(args.style)
    requested=specs[args.style or 'A']['scene_type']==ANIMATED
    require(not (args.preset and args.from_project),'个人风格搭配新故事使用')
    require(not args.save_preset or re.fullmatch(NAME,args.save_preset),'预设名限 1 到 32 个文字、数字、横线或下划线')
    if args.preset:
        args.spec=load(args.preset)
        advanced=args.spec.get('schema') not in (ILLUSTRATION_PRESET,LEGACY_ILLUSTRATION)
        if not advanced:require(not args.style,'已选个人插画风格，无需再指定模板')
    elif args.from_project:
        advanced=(args.from_project/'animation.json').is_file()
        if args.style: require(requested==advanced,'跨插画与动画请用 --story 另建工程')
    else: advanced=requested
    if not advanced:
        require(not (args.mode or args.design),'分层动作与角色模式仅用于代码动画')
    return advanced


def read_version(root):
    receipt=load(root/'qa-manifest.json')
    require(receipt.get('passed') is True and receipt.get('engine')=='canvas','来源动画未通过验收')
    for name in ('sound.wav','story.json','animation.json'):
        require(receipt['inputs'][name]==digest(root/name),'源工程已变化，请从完整版本另存')
    performance.verify_project(root)
    data=story(root/'story.json')
    timeline(data,data['cuts'][-1])
    if receipt.get('plates'):
        pics=creative.illustration_files(root/'plates')
        require(receipt['plates']==[digest(p) for p in pics],'已保存背景发生变化')
    return data,validate(load(root/'animation.json')),receipt


def save_original(root,work):
    snap=work/'original'
    snap.mkdir()
    performance.snapshot(root,snap)
    if load(root/'qa-manifest.json').get('plates'):
        creative.copy_pictures(creative.illustration_files(root/'plates'),snap/'plates')
    for name in ('qa-manifest.json','sound.wav','story.json','animation.json','music.wav'):
        if (root/name).is_file(): shutil.copyfile(root/name,snap/name)


def mark_words(board):
    marks=board.get('emphasis',[])
    require(isinstance(marks,list) and all(isinstance(m,str) and m and any(m in c[2] for c in board['cues'])
                                         for m in marks),'强调词需完整出现在单段字幕中')
    for cue in board['cues']:
        cue[3]=next((m for m in marks if m in cue[2]),'')


def produce(args,data):
    require(not args.replace,'单图替换使用 A/B/C，原创动画可使用 --pictures 四幅新背景')
    replacing=bool(args.tts or args.speech or args.voice_plan or args.auto_voice)
    legacy=False
    pics=[]
    if args.from_project:
        require(not (args.music or args.mix),'续改保留原音乐，换旁白请用 --speech、--voice-plan、--auto-voice 或 --tts')
        require(not args.reset or not (args.style or args.mode or args.design or args.pictures or args.edit or args.direction or replacing),'恢复样板请单独执行')
        base=args.from_project.resolve()
        initial=base/'original' if (base/'original').is_dir() else base
        src=initial if args.reset else base
        data,spec,previous=read_version(src)
        legacy=spec['schema']==LEGACY
        original_style=spec['style']
        if previous.get('plates'):pics=creative.illustration_files(src/'plates')
        if args.mode and creative.MODES.get(args.mode)!=spec.get('mode','fixed'):
            data.pop('motion',None)
            data.pop('design',None)
            pics=[]
        if args.style and spec['style']!=args.style:
            old_mode=spec.get('mode','fixed')
            spec=dict(defaults(args.style),voice=spec['voice'])
            if old_mode=='fixed' and not args.mode:args.mode='fixed'
            if old_mode!='fixed':
                data.pop('design',None)
                pics=[]
            data.pop('motion',None)
        if previous.get('music'):
            require(digest(src/'music.wav')==previous['music'],'原配乐已变化')
            if replacing: args.music=src/'music.wav'
        if replacing: require(not previous['premixed'],'整轨混音无法无损分离，请用分轨素材另建工程')
        else: args.mix=src/'sound.wav'
        premixed=previous['premixed']
    else:
        require(not args.reset,'恢复需要提供 --from-project')
        spec=validate(args.spec) if args.preset else defaults(args.style)
        require(not args.style or args.style==spec['style'],'预设和风格冲突')
        # Legacy presets stored a system voice even if the author never chose it.
        # Re-assess every new story unless the caller pins the narrator.
        spec['voice']='auto'
        premixed=bool(args.mix)
    if args.tts: spec['voice']=args.tts
    elif replacing: spec['voice']='auto'
    validate(spec)
    voice=performance.selection(args,data['lines'])
    if args.from_project and not replacing: performance.inherit(voice,data['lines'],src)
    code=spec['style']
    mode=creative.prepare(spec,args,data,legacy)
    if args.pictures:pics=creative.illustration_files(args.pictures)
    spec=adjust(spec,args.edit+(direction(args.direction) if args.direction else []))
    if mode=='fixed':
        if legacy and code==original_style:restore_v1(code,data)
        art=artwork(code,data)
        data['motion']=art
        beats=template(code)['fixed']['beats']
        ready=True
    else:
        art=creative.direct(data,spec,pics)
        ready=art['ready']
        beats=[item['shot'] for item in art['design']['frames']] if ready else []
    plan=dict(style=code,**selection(code,catalog()),mode=mode,policy=creative.policy(template(code),mode),ready=ready,beats=beats,motion=art,
              lines=data['lines'],looks=spec,missing_images=[],preset=args.save_preset,
              voice=voice,narration=args.tts if args.tts else voice['source'])
    if args.mix:
        require(not args.music and all(k in data for k in ('cuts','cues')),'整轨混音需匹配时间轴，不能叠加第二条配乐')
        timeline(data,data['cuts'][-1])
    if not args.render:
        print(json.dumps(plan,ensure_ascii=False,indent=2))
        return
    require(ready,'新稿尚未编排。请由宿主根据预览创作四幕并传 --design，固定样板需明确指定 --mode fixed')
    require(args.out,'渲染需要独立的 --out 目录')
    work=args.out.resolve()
    if args.from_project:
        require(base!=work and base not in work.parents,'请在旧工程以外另存')
    performance.require_source(voice,args.voice_model)
    work.mkdir(parents=True,exist_ok=False)
    if args.from_project: save_original(initial,work)
    if pics:
        creative.copy_pictures(pics,work/'plates')
        pics=creative.illustration_files(work/'plates')
        art['plates']=[p.name for p in pics]
    performance.prepare(args,plan,data['lines'],work)
    save(work/'board.json',plan)
    project=work/'project'
    project.mkdir()
    if args.music:
        from story_render import ff
        if args.music.suffix.lower()=='.wav':shutil.copyfile(args.music,work/'music.wav')
        else:ff('-i',args.music,'-vn','-c:a','pcm_s16le',work/'music.wav')
        args.music=work/'music.wav'
    elif args.from_project and previous.get('music'):
        shutil.copyfile(src/'music.wav',work/'music.wav')
    board,mix=audio(args,data,work,locked=bool(args.from_project and replacing),voice_only=True)
    if not args.from_project and not args.mix: mark_words(board)
    save(work/'story.json',board)
    save(work/'animation.json',spec)
    (work/'subtitles.srt').write_text(srt(board['cues']),encoding='utf-8')
    for pic in pics:shutil.copyfile(pic,project/pic.name)
    write_project(board,spec,art,project)
    qa=check_art(project)
    save(work/'bounds.json',qa)
    art_hashes=creative.clean_frames(project,work,board) if mode!='fixed' else []
    video=stream_canvas(project,mix,board,work)
    if args.save_preset:
        folder=work/'presets'
        folder.mkdir()
        save(folder/(args.save_preset+'.json'),spec)
    assets={n:digest(work/n) for n in ('story.json','sound.wav','animation.json')}
    music=digest(work/'music.wav') if (work/'music.wav').is_file() else None
    save(work/'qa-manifest.json',dict(qa,engine='canvas',scene_type=plan['scene_type'],video=video,passed=True,inputs=assets,
                                     sound=digest(mix),voice_plan=performance.plan_hash(work),style=[code]*4,music=music,premixed=premixed,
                                     mode=mode,cast=spec['cast'],plates=[digest(p) for p in pics],illustrations=art_hashes))
    print(json.dumps(dict(out=str(work),safe=qa['safe_margins'],fonts=qa['fonts'],video=video),ensure_ascii=False))
