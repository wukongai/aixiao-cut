"""Keep local style snapshots completely separate from manuscripts and built-ins."""
from pathlib import Path
import json
import re
from copy import deepcopy

NAME='mg-data-explainer'
ROOT=Path(__file__).resolve().parents[1]
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,data):
    with Path(path).open('x',encoding='utf-8') as out:
        json.dump(data,out,ensure_ascii=False,indent=2,allow_nan=False)
def ensure(ok,why):
    if not ok:raise ValueError(why)
T={d['style_code']:d for d in map(read,sorted((ROOT/'templates').glob('*.yaml')))}
def default(code):
    t=T[code]
    return dict(code=code,ratio=t['canvas']['ratio'],palette=deepcopy(t['palette']),
                font=t['typography']['font'],voice='auto',speed=1.,local={})
BASE=ROOT.parents[1] if ROOT.parent.name=='skills' else ROOT
LIBRARY=Path.home()/'.local/share/aixiao-cut/mg-styles'
def external(path):
    return not path.resolve().is_relative_to(BASE)
def root():
    p=LIBRARY.expanduser()
    ensure(p.is_absolute() and external(p) and not p.is_symlink(),'请用套件外的个人样式目录')
    return p.resolve()
def folder(name):
    ensure(isinstance(name,str) and re.fullmatch(r'[\w\u4e00-\u9fff-]{1,32}',name) and name not in ('内置','默认','个人','模板','专属','我的'),'个人风格名请使用中英文、数字或短横线')
    p=root()/name
    ensure(not p.is_symlink() and external(p),'个人风格须独立于内置模板')
    return p
def versions(name):
    return sorted(f for f in folder(name).glob('v[0-9][0-9][0-9][0-9][0-9][0-9].json') if f.is_file() and not f.is_symlink())
def color(v):
    ensure(isinstance(v,str) and re.fullmatch(r'#[0-9A-Fa-f]{6}',v),'颜色应为六位色值')
    return v
def style_only(s):
    t=default(s['code'])
    t['palette']={k:([color(x) for x in v[:5]] if k=='colors' else color(v)) for k in t['palette'] for v in [s['palette'][k]]}
    ensure(len(t['palette']['colors'])==5,'辅色缺失')
    ensure(s['ratio'] in ('16:9','9:16'),'画幅不支持')
    ensure(s['voice'] in ('Vivian','Serena','Uncle_fu','Dylan','Aiden','auto'),'音色不支持，请用可用音色或提供音频')
    ensure(re.fullmatch(r'[\w -]{1,45}',s['font']),'字体名无效')
    t.update(ratio=s['ratio'],voice=s['voice'],font=s['font'])
    def rate(n):
        ensure(.55<=float(n)<=1.65,'动效速度超出范围')
        return float(n)
    t['speed']=rate(s['speed'])
    for n,props in s.get('local',{}).items():
        ensure(re.fullmatch('[1-9][0-9]{0,2}',n),'幕次无效')
        t['local'][n]={k:rate(v) if k=='speed' else color(v) for k,v in props.items()
                        if k in ('accent','bg','ink','gold','speed')}
    return t
def save(name,s):
    t=style_only(s)
    ensure(not any(name in [d['display_name'],*d['aliases']] for d in T.values()),'个人模板请另起名')
    dest=folder(name)
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    prior=versions(name)
    version=1 if not prior else int(prior[-1].stem[1:])+1
    path=dest/f'v{version:06d}.json'
    write(path,{'schema':1,'style':t})
    return path
def recall(name,version=None):
    lst=versions(name)
    ensure(lst,'没有找到该个人模板，请核对名字')
    f=lst[-1] if not version else folder(name)/f'v{int(version):06d}.json'
    ensure(f in lst,'没有找到该个人版本')
    return style_only(read(f)['style'])
def split(text):
    text=text.strip()
    # A style bound directly to the entry name is part of the instruction.
    prefix=re.match(r'^((?:请)?(?:使用|调用|用)?\s*mg(?:-data-explainer)?\s*(?:的)?\s*)([+＋【])',text,re.I)
    if prefix:
        tail=text[prefix.end():].lstrip()
        names=[name for item in T.values() for name in [item['display_name'],*item['aliases']]]
        if any(tail.startswith(name) for name in names):
            if prefix[2]=='【' and '】' in tail:tail=tail.replace('】','',1)
            text=prefix[1]+' '+tail
    # Skip only the separator inside a ratio. A following colon may precede a number.
    for m in re.finditer(r'(?<!\d)(?:16[:：]9|9[:：]16)(?!\d)|[:：\n+＋【]',text):
        ch=m.group()
        if len(ch)>1:continue
        head=text[:m.start()].strip()
        if ch=='【':
            if not head or head in ('用','使用') or head.endswith(('的','用','模板','风格','专属','个人','另存为','存成','保存为','保存成')):continue
            if re.search(r'(另存|保存|存成|恢复)',head):continue
        body=text[m.end():].strip()
        if body.startswith('【') and body.endswith('】'):body=body[1:-1]
        elif ch=='【' and body.endswith('】'):body=body[:-1]
        return head,body
    return text,''

def mg_alias(head):
    # Unit strings like 10 mg and substrings of image filenames are not commands.
    return bool(re.search(r'(?:(?:用|调用|制作|生成|做|切到|换成|第\s*0?4\s*关)\s*|^\s*)mg(?![a-z0-9_-])',head,re.I))

def mode_missing(head):
    return not re.search('数据|图表|排名|柱状图|对比|数值|原理|科普|讲解机制',head)

def route(text,previous=None):
    head,body=split(text)
    codes=[k for k,v in T.items() if any(x in head for x in [v['display_name'],*v['aliases']])]
    explicit=NAME in head.lower() or mg_alias(head)
    if explicit and re.search(r'story-book-motion|text-motion-card|ppt-motion-course|whiteboard-explainer|image-flip-course|video-case-auditor',head,re.I):
        return dict(status='needs_input',matched_skill=None,reason='请确认本次需要哪种制作方式')
    if not explicit and not previous and re.search('ppt-motion-course|story-book-motion|text-motion-card|whiteboard-explainer|image-flip-course|审片|实操录屏',head,re.I):return None
    if not explicit and not codes and not previous and not re.search(r'第\s*(?:04|4|四)\s*关|动态图表|数据可视化|排名竞速|柱状图动画|原理解说|科普动画',head):return None
    result=dict(stage='第 04 关',matched_skill=NAME,status='matched',manuscript=body,
                next_step='按文案和已提供的数表或因果关系分镜，先给可核对的预览。')
    if re.search('发布到|推布丁|付费|改大纲|搜公域|抓抖音|修改video-factory',head,re.I):return dict(status='out_of_scope',matched_skill=None,reason='请独立确认发布或外部操作')
    if re.search(r'白板手绘|PPT\s*动效|图片翻页|纯文字动效|实操录屏|故事绘本|代码动画|静态插画|静态图片运镜|治愈水彩绘本|心理漫画',head,re.I):
        return dict(status='needs_input',matched_skill=None,reason='请先确定制作方式，白板手绘科普风由 whiteboard-explainer 负责')
    if re.search('动态图表|数据图表|数据可视化|科技深黑|商业浅白|柱状图|排名竞速',head) and re.search('原理|讲解机制|科普动画',head):
        return dict(status='needs_input',matched_skill=None,reason='请先选择动态图表或原理解说。')
    if re.search('横屏|横版|16[:：]9',head) and re.search('竖屏|竖版|9[:：]16',head):
        return dict(status='needs_input',matched_skill=None,reason='请确认本次的画幅')
    if re.search('女声|女老师',head) and re.search('男声|男老师',head):
        return dict(status='needs_input',matched_skill=None,reason='请确认本次的声音')
    if len(codes)>1:return dict(result,status='needs_input',reason='请选择这次要用的一种画风')
    personal=None
    if body and not codes:
        m=re.search(r'(?:个人(?:风格|模板)|专属(?:风格|模板))\s*[「“『【]?([\w-]+?)(?:[」”』】，, ]|做成|把|制作|$)',head)
        if m:personal=m.group(1)
        elif root().is_dir():
            personal=next((q.name for q in sorted(root().iterdir(),key=lambda x:-len(x.name))
                           if q.is_dir() and q.name in head and not q.is_symlink()),None)
    if not codes and not personal and body and not previous and re.search('我的|专属|个人|【[^】]+】|的[^，,。！ ]{1,30}(?:风格|风|模板)',head):
        return dict(result,status='needs_input',reason='请核对个人风格或模板名')
    if personal:
        try:codes=[recall(personal)['code']]
        except ValueError as err:return dict(result,status='needs_input',reason=str(err))
    if not codes and not previous and mode_missing(head):
        return dict(result,status='needs_input',reason='要做动态图表，还是原理解说？')
    code=codes[0] if codes else previous or ('C' if re.search('原理|科普|讲解机制',head) else 'A')
    result.update(style_name=T[code]['display_name'],style_code=code,scene_type=T[code]['scene_type'],personal=personal,command=head)
    if not body and not previous:return dict(result,status='needs_input',reason='缺少文案或已选工程')
    return result

COLORS={'湖蓝':'#118bbe','天蓝':'#36a5e2','深蓝':'#154080','蓝':'#2177ed','红':'#e14b38','浅蓝':'#87cdf9','暗红':'#ae3030','橙':'#f57532','深绿':'#146657','绿':'#0ba774','金':'#e8a531','紫':'#8956de','粉':'#e65a91','黄':'#ffcd38','浅灰':'#e4e9ee','深灰':'#27313c','浅米白':'#f9f4e6','米白':'#f6f0e2','白':'#ffffff','黑':'#080d18','藏青':'#101e38','墨绿':'#085046','青':'#00afbf'}
def adjust(style,cmd,count):
    s=deepcopy(style)
    cmd=re.sub(r'「[^」]*」|“[^”]*”|『[^』]*』|【[^】]*】','',cmd)
    for tpl in T.values():
        for value in [tpl['display_name'],*tpl['aliases']]:cmd=cmd.replace(value,'')
    for q in re.split('[，,。；]|同时|然后',cmd):
        if re.search('(?:不改|不要改|保持原|不变|不动|别改)',q):continue
        m=re.search(r'第([一二三四五六七八九十]{1,3}|\d+)(?:个)?(?:幕|句|个镜头|镜头|页)',q)
        if m:
            num=m[1]
            if num.isdigit():n=str(int(num))
            elif '十' in num:
                a,b=num.split('十',1)
                n=str('〇一二三四五六七八九'.index(a or '一')*10+'〇一二三四五六七八九'.index(b or '〇'))
            else:n=str('〇一二三四五六七八九'.index(num))
            ensure(1<=int(n)<=count,'当前文案没有这一幕')
            dst=s['local'].setdefault(n,{})
        else:dst=s['palette']
        if re.search('横版|横屏|16[:：]9',q):s['ratio']='16:9'
        if re.search('竖版|竖屏|9[:：]16',q):s['ratio']='9:16'
        if re.search('女声|女老师|女生',q):s['voice']='Serena'
        if re.search('男声|男老师|男生',q):s['voice']='Uncle_fu'
        if re.search('活泼|年轻女声',q):s['voice']='Vivian'
        if re.search('换(?:个|一种|一个|成)?(?:更)?(?:自然的?|不同的?)?(?:配音|声音|讲解声|音色)',q) and not re.search('男|女',q):
            s['voice']='Dylan' if s['voice'] in ('Vivian','Serena') else 'Vivian'
        if '慢' in q or '快' in q:
            target=dst if m else s
            target['speed']=.75 if '慢' in q else 1.25
        found=re.search(r'#[0-9a-fA-F]{6}|(?:'+'|'.join(sorted(COLORS,key=len,reverse=True))+r')(?:色|底|$|一点|一些)',q)
        if found:
            value=found[0].rstrip('色底')
            key='bg' if re.search('底色|背景|底$',q) else 'gold' if '辅色' in q else 'ink' if re.search('文字|字色',q) else 'accent'
            dst[key]=COLORS.get(value,value)
            if key=='bg' and not m:
                rgb=bytes.fromhex(dst[key][1:])
                base=T['B' if sum(rgb)>405 else 'A']['palette']
                for k in ('ink','muted'):dst[k]=base[k]
    return style_only(s)
