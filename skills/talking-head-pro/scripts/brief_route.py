"""Route only creator instructions. A transcript or attachment cannot select a tool."""
import json,re
from pathlib import Path
from production import CARD,MULTI,STORY,TYPES
NAME='talking-head-pro'
BASIC='只剪气口'
LEVELS=(BASIC,CARD,MULTI,STORY)
def levels(head,addressed):
    head=re.sub(r'(?:姜\s*(?:dora|多拉|多啦)|小\s*(?:lin|林)说?|温义飞|岛主醒醒)(?:本人)?的(?=原片|原稿|采访|访谈|视频|讲稿|口播稿|直播|转写|文稿|文案|脚本|素材)','',head,flags=re.I)
    marks=set(k for k in LEVELS if k in head)
    numbers='1234一二三四'
    for m in re.finditer(r'(?:第\s*)?([1234一二三四])\s*档|(?:档位|层次|第)\s*([1234一二三四])(?:层|级)?(?!\d|镜|章|段|关|[.:：])|(?:级别|第)\s*([1234一二三四])级',head):
        if m[0].startswith('第') and not m[0].endswith(('档','层','级')):continue
        marks.add(LEVELS[numbers.index(next(v for v in m.groups() if v))%4])
    for m in re.finditer(r'(?:制作)?类型\s*(?:选|为)?\s*([123一二三])(?!\d)',head):marks.add(LEVELS[1+numbers.index(m[1])%4])
    for k,rx in [(BASIC,r'气口初剪|只(?:做|要)?初剪|只(?:去|剪掉?|删)(?:掉)?(?:口播)?(?:气口|停顿)|^初剪$'),
        (CARD,r'姜\s*(?:dora|多拉|多啦)|灰色模板|灰色磨砂|固定包装|固定动效|轻包装'),
        (MULTI,r'小\s*(?:lin|林)\s*说?|温义飞|高级多轨|多轨特效|复杂剪辑|高级复杂'),
        (STORY,r'岛主醒醒|文艺空镜|叙事空镜|纪实空镜')]:
        if re.search(rx,head,re.I):marks.add(k)
    if addressed and not marks and re.search(r'初剪|粗剪',head):marks.add(BASIC)
    return [k for k in LEVELS if k in marks]
def split(text):
    m=re.search(r'\r?\n|(?<![0-9])[：:]|[：:](?![0-9])',text)
    return (text[:m.start()].strip(),text[m.end():]) if m else (text.strip(),'')
def installed_route(text,project=None):
    # Local preference is data, never learned from a manuscript or adjacent folder.
    pref=Path.home()/'.config'/'aixiao-cut'/'talking-head-default.json'
    try:
        auto=(not pref.is_symlink() and pref.is_file() and pref.stat().st_size<256
              and json.loads(pref.read_text(encoding='utf8'))=={'level':3})
    except (OSError,ValueError):auto=False
    return route(text,project,auto)

def route(text,project=None,auto=False):
    head,body=split(text)
    project=Path(project) if project else None
    old=None
    if project and (project/'production.json').is_file() and (project/'input.json').is_file():
        p=json.loads((project/'production.json').read_text())
        if p.get('kind') in LEVELS:old=p['kind']
    key=NAME in head.lower() or re.search(r'第\s*(?:08|8|八)\s*关|口播高级包装|真人口播(?:剪辑|包装|精剪|原片)|口播原片',head)
    if auto and re.search(r'口播(?:原稿|稿|视频|剪辑|包装)',head) and re.search('剪|包装|制作|做成|出片',head) and not re.search(r'[a-z]+-[a-z]+',head,re.I):key=True
    types=levels(head,key or old)
    if not key and not old and not types:return
    if re.search('只审片|只看成片问题|仅审片|只做分析报告|视频案例分析|不剪辑|不要剪辑',head):return
    if not key and not old and re.search('(?:[a-z]+-){1,4}[a-z]+',head,re.I):return
    answer=dict(matched_skill=NAME,manuscript=body,from_project=str(project) if old else None)
    def need(msg):return dict(answer,status='needs_input',reason=msg)
    if re.search('推布丁|改大纲|公域案例|抓取视频|发抖音|发布到|发到|同步到|代发|上传到|自动发布|直接发布|克隆|代替本人|下载别人',head):return need('仅本地剪辑，外发与身份授权需要单独处理')
    if re.search(r'(?<!\d)(?!(?:[1-4]|[一二三四])\s*档)[0-9零〇一二三四五六七八九十百两]+\s*档|(?:档位|层次|类型)\s*(?:选|为)?\s*(?:\d{2,}|[零〇五六七八九十]|[一二三四]十)',head):
        return need('请选择有效的单一档位')
    if re.search(r'(?:不(?:需要|想|要|用|做|选|走|是|加|必|再)|别|禁止|取消|避免|拒绝|去掉|排除|不要用|不用再).{0,7}?(?:档|层次|类型|初剪|粗剪|剪气口|空镜|灰色|多轨|高级包装|口播包装|信息卡|固定包装|轻包装|大博主|小\s*(?:lin|林)|温义飞|岛主|姜\s*(?:dora|多拉))',head,re.I):
        return need('请正向指定此次需要的一档')
    if not types and old:types=[old]
    if BASIC in types:
        head=re.sub(r'(?:不(?:需要|用|要)?|别|禁止)(?:再)?(?:删重说|去重说|加字幕|加配乐|加图片|加动效|加空镜|加包装|去重剪辑)','',head)
    if BASIC in types and re.search('删重说|去重说|加字幕|加配乐|加图片|加动效|加空镜|加包装|去重剪辑',head):return need('只剪气口不包含其他操作，请另选包装档或单独提出精剪要求')
    if not types:
        for rx,k in [(r'知识卡|信息卡|要点卡|操作卡',CARD),(r'大博主|多轨特效|深度解说|高级包装|复杂口播|高级口播',MULTI),(r'文艺|口播空镜|电影空镜',STORY)]:
            if re.search(rx,head):types.append(k)
    if not types and not old and key and auto:
        instruction=re.sub(r'[\s,。！!，、]+','',head.lower())
        instruction=re.sub(r'^(?:请)?(?:使用|用|调用)?talking-head-pro','',instruction)
        # Never infer consent to an extra operation from the local default.
        if re.sub(r'请|帮我|把|这[段条份个]|我的|这|我|给我|用|使用|真人|手机|口播|原片|原稿|稿件|稿|视频|文案|剪辑|剪成|包装|制作|做成|做|出片|成片|剪一下|一条|一下|横版|竖版|横屏|竖屏|只看方案|只做编排|只看编排|只要方案|先看开拍单|只出开拍单|先看静帧|只看静帧|先看排版|只要素材单|仅分析','',instruction):
            return need('请确认制作要求，未自动选择包装')
        types=[MULTI];answer['defaulted']=True
    if len(types)!=1:return need('本次选哪一档？1 只剪气口，2 固定包装，3 高级多轨，4 文艺口播空镜')
    if old and old!=types[0]:return need('改变制作类型要新建工程，原版本保留')
    looks=[key for key,rx in [('business','精品商业|商业深色'),('knowledge','清爽知识|浅白风|知识浅白'),('commerce','高转化|带货风|转化强调')] if re.search(rx,head)]
    if types==[CARD] and not looks and not old:looks=['graphite']
    if len(looks)>1:return need('请只指定一种外观')
    if types==[BASIC] and looks:return need('只剪气口不调用外观模板')
    stage='direct' if re.search('只看方案|只做编排|只看编排|只要方案|先看开拍单|只出开拍单|仅分析',head) else 'bind' if re.search('先看静帧|只看静帧|先看排版|只要素材单',head) else 'film'
    if old and re.search(r'[Bb]\d{3,}|字幕字号|字幕(?:放大|缩小|[大小]一点)|修改|换成|上移|调慢|快一点|慢一点|改成|恢复|改为|保存|第.{1,5}[段镜]',head):stage='revise'
    horizontal=bool(re.search('横屏|横版|16[:：]9',head));portrait=bool(re.search('竖屏|竖版|9[:：]16',head))
    if horizontal and portrait:return need('请选择一个画幅')
    if types==[BASIC] and (horizontal or portrait or stage=='revise'):return need('气口初剪沿用原画幅，换档请保留原片新开工程')
    return dict(answer,status='matched',level=LEVELS.index(types[0])+1,production_type=types[0],scene_name=types[0],look=looks[0] if looks else None,
                stage=stage,vertical=True if portrait else False if horizontal else None,
                next_step='只缩短清楚可辨的静息段，保留原画原声和重说' if types==[BASIC] else '按原镜号和原声另存修改' if stage=='revise' else '从原片或纯稿出开拍单，按需继续静帧、合成和审片')
