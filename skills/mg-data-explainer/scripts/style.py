"""Keep local style snapshots completely separate from manuscripts and built-ins."""
from pathlib import Path
import json
import re
from copy import deepcopy
from mg_request import MODES,select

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
    return dict(code=code,scene_type=t['scene_type'],ratio=t['canvas']['ratio'],palette=deepcopy(t['palette']),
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
    ensure(s.get('scene_type',scene(s['code']))==scene(s['code']),'画风与类型不匹配')
    t['scene_type']=scene(s['code'])
    if s['code']=='C' and ('scene_type' not in s or s.get('original_tone') is True):
        t['original_tone']=True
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
    ensure(not any(name in (title,*aliases) for title,_,aliases in MODES.values()),'个人风格名请避开类型名')
    dest=folder(name)
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    prior=versions(name)
    if prior:ensure(recall(name)['scene_type']==t['scene_type'],'同名个人风格属于其他类型，请换个名字')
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
def scene(code):
    return T[code]['scene_type']

def named_style(head):
    if not root().is_dir():return None
    for item in sorted(root().iterdir(),key=lambda q:-len(q.name)):
        if item.is_symlink() or not item.is_dir():continue
        if re.search(r'(?:的|用|风格|模板|套用|选择|选)\s*[「“『【]?'+re.escape(item.name)+r'(?=[」”』】，, ]|做成|制作|$)',head):
            return item.name
    return None

def route(text,previous=None):
    return select(text,T,previous,resolve=lambda name:recall(name)['code'],find_personal=named_style)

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
