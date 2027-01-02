"""Independent talking-head editor. No reading of project-supplied executables."""
from pathlib import Path
import argparse,json,re,sys,subprocess as sp
from brief_route import installed_route as route,split
from source import read,save,sha
from production import TYPES
HERE=Path(__file__).resolve().parent
MOVIES=('.mp4','.mov','.m4v','.webm','.mkv')
TEXT=('.txt','.md','.yaml','.yml','.json')
def resolve(src):
    src=Path(src).expanduser().resolve(strict=True)
    if src.is_dir():
        files=[f for f in src.iterdir() if f.is_file() and not f.is_symlink() and not f.name.startswith('.')]
        hits=[f for f in files if f.suffix.lower() in MOVIES] or [f for f in files if f.suffix.lower() in ('.txt','.md')]
        if len(hits)!=1:raise ValueError('目录中需要唯一主片或唯一口播稿，请指定文件')
        src=hits[0]
    if src.suffix.lower() not in MOVIES+TEXT:raise ValueError('需要视频、讲稿或明确指定的分镜数据')
    return src
def upright(src):
    if src.suffix.lower() not in MOVIES:return False
    m=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height:stream_side_data=rotation','-of','json',str(src)]))['streams'][0]
    portrait=m['height']>m['width']
    return not portrait if any(int(x.get('rotation',0))%180 for x in m.get('side_data_list',[])) else portrait
def show(root,stage,py=None):
    from rundown import publish
    frames=None
    if stage=='timed' and py and (root/'output/timed/camera.mp4').exists():
        sp.run([str(py),'-B',str(HERE/'stills.py'),str(root)],check=True)
    if stage in ('timed','film') and (root/'stills/index.json').exists():
        idx=read(root/'stills/index.json')
        if idx['timeline']!=sha(root/'output/timed/timeline.json'):raise ValueError('过期的试画')
        frames={x['cue']:x['file'] for x in idx['frames']}
    return publish(root,stage,frames)
def creative_gate(gaps,missing,level,library_preview,preview_gaps):
    if any('证据' in str(x['purpose']) for x in missing):
        raise ValueError('原件缺失，已保留逐句编排和取材任务')
    pending=[key for key in gaps if '未兑现制作类型' in key]
    if pending and not preview_gaps and (level!=3 or library_preview):
        raise ValueError('当前编排未兑现所选类型，详见 02-剪辑单，补充授权素材或使用明确的预演模式')
    return pending

def run(a):
    import project
    from longfilm import freeze
    selection=route(a.request or 'talking-head-pro')
    if selection and selection.get('defaulted'):
        print(json.dumps(dict(source='personal-default',level=3,method='按本片内容创作'),ensure_ascii=False))
    if not selection or selection.get('status')!='matched':raise ValueError((selection or {}).get('reason','未识别口播制作类型'))
    src=resolve(a.source);root=Path(a.project).expanduser().resolve()
    if selection.get("defaulted") and src.suffix.lower() not in MOVIES+('.txt','.md'):
        raise ValueError('个人默认只处理单个口播稿或主片，导入工程需单独指定')
    if a.profile:
        profile=Path(a.profile).expanduser().absolute()
        if not profile.is_file():raise ValueError('找不到指定的本机资源表')
    else:
        profile=Path.home()/'.config'/'aixiao-cut'/'talking-head-pro.json'
    want=a.stage or selection['stage'];recording=src.suffix.lower() in MOVIES
    if a.library_preview and selection['level']!=3:raise ValueError('库内对照只适用于第三档')
    if selection['level']==1:
        if not recording or any((a.cartoon,a.shelf,a.style_name,a.lines,a.style,a.meaning,a.fetch,a.external,a.preview_gaps,a.stage=='voice')):
            raise ValueError('第一档仅接收有声原片，不接受其他包装')
        from aircut import run as aircut
        return aircut(src,root,want)
    if not profile.exists() and recording:raise ValueError('首次处理原片需配置本机模型、渲染器和授权图库，参见 references/adaptive.md')
    vertical=selection['vertical'] if selection['vertical'] is not None else upright(src)
    if selection['level']==3 and not a.shelf:
        personal=Path.home()/'.config'/'aixiao-cut'/'director-library'
        if personal.is_dir() and not personal.is_symlink():a.shelf=str(personal)
    if a.style_name:
        if not a.shelf or a.style or not re.fullmatch(r'[一-鿿A-Za-z0-9 _-]{1,45}',a.style_name):raise ValueError('请指定素材风格库和一个已保存的风格名')
        shelf=Path(a.shelf).resolve(strict=True);f=shelf/'styles'/(a.style_name+'.json')
        if f.is_symlink() or not f.resolve(strict=True).is_relative_to(shelf):raise ValueError('外观越界')
        a.style=str(f)
    lines=a.lines
    if recording and not lines and src.with_suffix('.srt').is_file():lines=str(src.with_suffix('.srt'))
    if a.cartoon and (recording or a.external or src.suffix.lower() not in ('.txt','.md')):raise ValueError('动漫试演仅接收正文，不能替代实拍或外部表演')
    params=dict(source=str(src),profile=str(profile),fetch=a.fetch,lines=lines,external=a.external,vertical=vertical,
        worker=False,kind=selection['production_type'],look=selection['look'],style=a.style)
    def step(stage):project.run(root,dict(params,stage=stage,shelf=a.shelf,cartoon=a.cartoon))
    step('direct')
    show(root,'direct')
    if want=='direct':return
    if a.meaning:
        import meaning
        file=root/'output/reading.json';payload=read(a.meaning)
        if not file.exists() and (root/'output/edit.json').exists():raise ValueError('已绑定，修改语义请用新工程')
        meaning.validate(read(root/'output/decisions.json'),payload)
        freeze(file,payload)
    if not profile.exists():raise ValueError('已交开拍单，尚缺本机制作资源表')
    step('bind')
    board=show(root,'bind')
    original=selection['level']==3
    if original:
        from original import brief
        from taste import prepare
        data=read(root/'output/edit.json')
        study=prepare(root,data,a.shelf)
        if not a.library_preview:
            from material_review import prepare as prepare_materials
            study.update(prepare_materials(root,data))
        freeze(root/'本片创作.json',brief(data))
        print(json.dumps(dict(**study,art='本片创作.json',role='宿主按片设计，库内画面仅供比较',guide='references/original.md'),ensure_ascii=False))
    cfg=read(root/'runtime.json')
    if want=='bind' and not recording:return
    pending=creative_gate(board['bind_gaps'],read(root/'output/edit.json')['missing'],selection['level'],a.library_preview,a.preview_gaps)
    if not recording and not a.cartoon and not cfg.get('factory'):raise ValueError('纯稿缺声音工厂，可先检查剪辑单')
    step('voice')
    show(root,'timed',cfg['render_python'])
    if original:
        from original import clockbook
        job,lock=clockbook(root/'output/timed')
        if recording:
            tails=read(root/'output/timed/binding.json').get('tail_review',{})
            if any(tails.values()):print(json.dumps(dict(tail_review=tails,check='按原声时长保留末帧或补短静音，复听尾句'),ensure_ascii=False))
        freeze(root/'本片时钟.json',dict(clock=lock,brief=brief(job)))
        if pending and not a.library_preview:
            freeze(root/'创作待核.json',dict(clock=lock,provisional=pending,source_gaps=job.get('missing',[]),
                status='待逐片创作与成片复核',next='按原句设计有效变化，回接后逐项核对实片。无动效时不能交成片。'))
    if want in ('voice','bind'):return
    if original and not a.library_preview:
        print(json.dumps(dict(status='host-render-required',ready=False,guide='references/original.md',clock='本片时钟.json',
            study='参考选择.json',sourcing='取材复核.json',provisional=pending,
            next='先通读，检查真实素材与指代。零命中时按语义重找，交由宿主自由制作，按原句回看。此处未出片。'),ensure_ascii=False))
        return
    if not recording and not a.cartoon and not a.external and (not cfg.get('driver') or not (root/'assets/presenter.png').is_file()):
        raise ValueError('已完成配音与字幕，缺少授权表演。可用 bridge.py 输出离线交接包')
    step('film')
    board=show(root,'film')
    qa=read(root/'review/quality.json')
    freeze(root/'handoff.json',dict(schema='talking-head-project/v1',master='output/film.mp4',source=board['input'],
        review='04-审片.html',review_state=qa['status'],requires_review=True,asr_review=len(board['review_asr']),
        editorial_review=board['editorial_review'],
        original_pending=original,preview_voice=bool(a.cartoon),blocked=original or bool(a.cartoon) or qa['status']=='blocked' or bool(board['bind_gaps']) or bool(board['editorial_review']),versions='revisions',timeline='output/timed/timeline.json',
        sheet='04-审片.json',director='import' if (root/'upstream.json').exists() else 'talking-head-pro',master_hash=qa['movie'],timeline_hash=qa['timeline']))
def main():
    p=argparse.ArgumentParser(description='口播包装，先交编排，按需继续合成')
    p.add_argument('--planner',action='store_true',help=argparse.SUPPRESS)
    p.add_argument('--route',action='store_true');p.add_argument('--resume')
    p.add_argument('--request');p.add_argument('--source');p.add_argument('--project');p.add_argument('--profile')
    p.add_argument('--stage',choices=['direct','bind','voice','film']);p.add_argument('--style');p.add_argument('--lines')
    p.add_argument('--cartoon',help='授权透明角色包，使用本机系统试声，输出仅供预演')
    p.add_argument('--library-preview',action='store_true',help='显式测试第三档内置首版，不能视为定制验收')
    p.add_argument('--shelf',help='本地已授权的素材、动效与风格目录');p.add_argument('--style-name')
    p.add_argument('--meaning',help='首轮后绑定原句动作的可选宿主理解文件')
    p.add_argument('--external');p.add_argument('--fetch',action='store_true');p.add_argument('--preview-gaps',action='store_true')
    a=p.parse_args()
    if a.route or (len(sys.argv)==1 and not sys.stdin.isatty()):
        d=json.load(sys.stdin)
        print(json.dumps(route(d['request'],a.resume),ensure_ascii=False));return
    if not (a.source and a.project):p.error('需要主片或稿件和工程目录')
    # Only a user-controlled installation resource can choose the planning interpreter.
    if not a.profile:
        local=Path.home()/'.config'/'aixiao-cut'/'talking-head-pro.json'
        runfile=local.with_name('planner.json')
        if runfile.is_file() and not runfile.is_symlink():
            spec=read(runfile);exe=Path(spec['python'])
            if not exe.is_absolute() or not exe.is_file():p.error('请检查本机规划解释器')
            if str(exe)!=sys.executable and not a.planner:
                raise SystemExit(sp.call([str(exe),'-B',str(HERE/'desk.py'),'--planner',*sys.argv[1:]]))
    try:run(a)
    except (OSError,ValueError,KeyError,ImportError,sp.CalledProcessError) as e:
        print('未完成，已保留此前步骤。'+str(e),file=sys.stderr);sys.exit(2)
if __name__=='__main__':main()
