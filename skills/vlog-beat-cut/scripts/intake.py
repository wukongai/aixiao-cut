"""Local-first sourcing. No media, file names or free-form prompts leave this step."""
import hashlib, json, re, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

LOCAL = re.compile(r'只(?:能|想|允许)?(?:剪|用|使用|采用)(?:我|自己|本地|原|现有|文件夹|这|已有)|仅用|仅限|离线|禁网|断网|纯本地|本地限定|(?:禁止|不要|不能|不许|不允许|不需要|不用|不可以|不可|不|别)(?:再|去|用|自动|从|在|额外|任何|帮我|拿|添加|使用|引入)*(?:联网|上网|网络|网上|搜|找(?:片|图片|视频|素材|镜头|实拍)|外部|素材库|补片|补充|补素材|补画面|补镜|下载|外来|网图|网片)')
OWN = re.compile(r'这(?:一)?(?:批|组|些|堆|几段)(?:[^，。！？\n]{0,8})?(?:开箱|拆箱)|(?:我(?:自己)?(?:用手机)?|自己)(?:随手|随便|刚刚?|之前|昨天|今天|已经)?拍(?:的|了|得|过)|(?:我(?:的|这)|这)(?:批|些|堆|组|几段)?(?:[^，。！？\n]{0,8})?(?:开箱|拆箱)(?:视频|素材|片段|实拍|碎片|原片)|文件夹|附件|(?:这|那|我拍的|我有|自带的?)(?:一|几|[1-9])?(?:条|段|个)(?:[^，。！？\n]{0,8})?(?:原片|裸片|视频|实拍|素材)|(?:我的?|我这|我这边的?|这|手头的?|已有|先用|本地的?)(?:几|[一二两三四五六七八九十0-9]+)段(?:手机)?(?:实拍|原片|片段|视频|素材|短片)|我(?:自己)?(?:拍的|拍了|有|的(?:原片|素材|实拍|视频)|提供|上传)|自带(?:素材|视频|原片|实拍)|本地(?:的)?(?:原片|素材|视频)|这(?:些|批|几段|[一二三四五六七八0-9]段)(?:原片|素材|实拍|视频)')
PUBLIC = re.compile(r'(?:无|没有?|没带)(?:任何|拍摄|拍好|自己的|实拍)?(?:原片|素材|视频)|(?:自动|帮我)?(?:上网|搜[索集]?|网上找|找素材)')
# Only public scene words are suggested automatically. The host can describe
# a new topic using short, impersonal camera/subject terms.
SCENES = (
 ('城市夜景|霓虹|夜行|夜景|夜色','城市夜景','city night skyline timelapse','neon city street night traffic'),
 ('云台|手机稳定器','手机云台','unpacking mobile gimbal','smartphone stabilizer setup close up'),
 ('手机开箱|开箱.{0,6}手机|新手机','手机开箱','unboxing smartphone hands close up','new smartphone box reveal'),
 ('耳机','耳机开箱','unboxing headphones close up','wireless earbuds case hands'),
 ('麦克风|无线麦|领夹麦','无线麦开箱','wireless microphone unboxing','wireless mic case close up'),
 ('相机','相机开箱','unboxing camera hands','camera product detail'),
 ('美妆|口红|护肤|香水','美妆开箱','beauty product unboxing','skincare packaging closeup'),
 ('雪山|雪景|下雪','雪景','winter snow landscape','snowy mountains'),
 ('海边|海岛|沙滩|海浪','海边','ocean waves beach','seaside morning coast'),
 ('咖啡|探店','咖啡馆','coffee shop interior','barista making coffee'),
 ('旅行|旅拍','旅行','travel landscape','travel city scenery'),
 ('开箱','好物开箱','product unboxing close up','unpacking product hands'),
)
def topic_info(head,title):
    text=head+' '+title
    item=next(((a,b,c) for p,a,b,c in SCENES if re.search(p,text)),None)
    return item or ('','','')

def hands_only(head):
    return bool(re.search(r'只(?:需要|要|留|有|拍|见|看)(?:到)?(?:女生的?|女人的?|女性的?)?手(?!机|表|环|柄)|不要(?:出现|看到)?人|不(?:出|露)脸|纯手部|不出镜',head))

def restrictions(head):
    return 'local_only' if LOCAL.search(head) else 'local_first'

def plan_id(plan):
    return hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def query_terms(req,terms):
    a,b,c=topic_info(req['command'],req['manuscript'])
    public=terms or [s for s in [b,c] if s]
    if len(public)>12:raise ValueError('单轮最多使用十二个公开场景词组。')
    suffix=' woman hands' if re.search('女(?:生|性|士)(?:的?手|.{0,8}(?:拆|开箱|试用))|女手|女孩子的?手',req['command']) else ''
    result=[]
    for raw in public:
        if not re.fullmatch(r'[A-Za-z0-9\u3400-\u9fff][A-Za-z0-9\u3400-\u9fff -]{1,90}',raw) or re.search(r'\d{5}|(?:http|token|password|api key|手机号码|家庭住址)',raw,re.I):
            raise ValueError('检索词只能是去隐私的简短公开场景描述。')
        if suffix and not re.search('woman|female',raw,re.I):raw+=suffix
        result.append('site:pexels.com/video/ '+raw)
    return list(dict.fromkeys(result))

def assess(files,style):
    from scout import scan,options
    from cutlist import frames,FPS
    def examine(p):
        try:return scan(p)
        except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):return None
    accepted=[];bad=[];seen=set()
    from vlog_route import TYPES
    n=max(frames(TYPES[style['base']],k,8,style['pace']) for k in range(12))/FPS
    if style.get('pack'):n=1.
    with ThreadPoolExecutor(2) as pool:
        for p,q in zip(files,pool.map(examine,files)):
            reason=''
            if q is None:reason='无法解码、时长或尺寸不合要求'
            elif q['sha'] in seen:reason='重复文件'
            elif not options(q,n):reason='没有够长的稳定清晰片段'
            if reason:bad.append(dict(name=p.name,reason=reason))
            else:
                seen.add(q['sha'])
                accepted.append(dict(name=p.name,sha=q['sha'],seconds=q['seconds']))
    return accepted,bad

def discover(req,folder,style,terms=(),target=None,*,actions_short=False):
    head=req['command'];local_only=restrictions(head)=='local_only'
    if folder is not None and not folder.is_dir():
        raise ValueError('指定的实拍目录不存在，请重新关联。')
    specified=OWN.search(re.sub(r'(?:没有?|无)(?:自己的?|自带|我的)?(?:素材|原片|实拍|视频|文件夹)','',head))
    if folder is None and (local_only or specified):
        raise ValueError('请先关联本次指定的实拍目录，原片优先。')
    if folder is not None:
        from scout import FORMATS
    files=[] if folder is None else sorted([p for p in folder.iterdir() if not p.name.startswith('.')
        and p.suffix.lower() in FORMATS and p.is_file() and not p.is_symlink()],key=lambda p:p.name.casefold())
    if specified and not files:
        raise ValueError('未找到指定的自带实拍，请先关联正确的原片目录。')
    good=[];bad=[];seen=set()
    maximum=12 if style.get('pack') else 8
    for start in range(0,len(files),8):
        if len(good)==maximum:break
        usable,rejected=assess(files[start:start+8],style)
        bad.extend(rejected)
        for row in usable:
            if row['sha'] in seen:bad.append(dict(name=row['name'],reason='重复文件'))
            elif len(good)<maximum:
                good.append(row);seen.add(row['sha'])
    count=len(good)
    if target is not None and not 5<=target<=8:raise ValueError('本次选片总数应为 5–8 段。')
    # A full high-energy edit needs twelve different camera setups. Never recycle an angle.
    default=12 if style['base']=='A' else 8
    goal=count if count>=5 else (target or (5 if count else default))
    gap=goal-count
    if style['base']=='C' and count and gap and not actions_short:
        # A single continuous take may have several actions. Review before asking for more footage.
        goal=count
        gap=0
    if gap and local_only:raise ValueError(f'只用我的素材，不联网。当前可用 {count} 段，还缺 {gap} 段。')
    if gap and not count and files and not PUBLIC.search(head) and not terms:
        raise ValueError('无法解码或没有可用镜头，请核对原文件或指定可补拍的主题。')
    if gap and not count and folder and not files and not (terms or PUBLIC.search(head) or topic_info(head,req['manuscript'])[0]):
        raise ValueError('当前文件夹没有实拍，需 5–8 段，或告诉我想搜索的场景。')
    words=query_terms(req,terms) if gap else []
    state='local_ready' if not gap else ('needs_search' if words else 'describe_scene')
    plan=dict(schema=1,status=state,mode='local' if not gap else ('supplement' if count else 'topic'),
              local=good,rejected=bad,required=gap,target=goal,queries=words,
              title=style.get('title',req['manuscript']),base=style['base'],
              request_sha=plan_id(req['command']),local_only=local_only)
    if style.get('pack'):plan['pack']=style['pack']
    if gap:
        plan['reason']=f'已选 {count} 段，还缺 {gap} 段。本次共需 {goal} 段不同的可用实拍。'
        plan['next_step']='宿主只用 queries 检索候选实拍，再用 stock.py 下载核对。' if words else '宿主从上下文或本地看样概括公开场景词重试。主题不明才问用户。'
    else:plan['next_step']='直接使用本次原片，不联网。'
    if count and count<5 and not gap:plan['review_actions']=True
    if not gap and len(files)!=count:
        plan['stage_local']=True
        plan['next_step']='只将入选原片复制到独立目录，不联网，原件不变。'
    if style['base']=='C':
        plan['product_first']=True
        if 0<count<5 and not gap:plan['next_step']='先看自带片中的不同产品动作。足够就按动作剪；核实动作缺口后再按授权备料。'
    if hands_only(head):
        plan['hands_only']=True
    plan['key']=plan_id(plan)
    return plan
