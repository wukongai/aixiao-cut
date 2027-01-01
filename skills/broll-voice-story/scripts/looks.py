"""Versioned personal style recipes. No copy, media paths, URLs, or speech in the allowlist."""
from __future__ import annotations
import copy,json,re,os
from pathlib import Path
from broll_route import TEMPLATES,KIT

COLORS={'蓝':'#77C5FF','橙':'#FFAC61','黄':'#FFD04C','金':'#FFD674','青':'#74E3D4','红':'#FF7069','白':'#FFFCF5','绿':'#92E3B1','粉':'#FFACCB'}
KNOBS={'accent','warmth','motion','scale'}
def checked(style):
    code=style['style_code']
    if code not in TEMPLATES:raise ValueError('个人样式的类型无法识别')
    out=copy.deepcopy(TEMPLATES[code])
    for key in ('accent','warmth'):out['palette'][key]=style['palette'][key]
    for key in ('speed','lufs','mute','music'):out['audio'][key]=style['audio'].get(key,out['audio'].get(key,False))
    for knob in ('speaker','tone'):
        v=style['audio'].get(knob)
        if v in {a['audio'][knob] for a in TEMPLATES.values()}:out['audio'][knob]=v
    if out['audio']['music'] not in [v['audio']['music'] for v in TEMPLATES.values()]:
        raise ValueError('个人模板不能携带外部音乐路径')
    out['motion']=style['motion']
    out['scale']=style.get('scale',1.)
    def validate(override):
        if not set(override)<=KNOBS:raise ValueError('未知局部样式项')
        if 'accent' in override and not re.fullmatch(r'#[a-fA-F0-9]{6}',override['accent']):raise ValueError('重点色无效')
        for f,l,r in [('warmth',-1,1),('motion',.4,2.),('scale',.78,1.22)]:
            if f in override and not l<=override[f]<=r:raise ValueError('样式参数越界')
    validate(dict(accent=out['palette']['accent'],warmth=out['palette']['warmth'],motion=out['motion'],scale=out['scale']))
    if not .7<=out['audio']['speed']<=1.45 or not -46<=out['audio']['lufs']<=-21 or type(out['audio']['mute'])!=bool:
        raise ValueError('声音参数无效')
    out['overrides']={}
    for i,knobs in style.get('overrides',{}).items():
        if not str(i).isdigit() or not 0<int(i)<10000:raise ValueError('镜头号无效')
        validate(knobs)
        out['overrides'][str(i)]=dict(knobs)
    return out

def home():
    folder=Path(os.getenv('AIXIAO_CUT_STYLE_HOME') or Path.home()/'.local/share/aixiao-cut/styles')/'broll-voice-story'
    if folder.resolve().is_relative_to(KIT):raise ValueError('个人样式须保存在套件之外')
    return folder

def save_style(name,style):
    if not re.fullmatch(r'[\w\u4e00-\u9fff-]{1,32}',name) or any(name in [v['display_name'],*v['aliases']] for v in TEMPLATES.values()):
        raise ValueError('请用一个不与内置风格重名的简短名称')
    p=home()/name
    if p.is_symlink():raise ValueError('个人模板目录无效')
    p.mkdir(parents=True,exist_ok=True)
    item=checked(style)
    rec=dict(style_code=item['style_code'],palette={k:item['palette'][k] for k in ('accent','warmth')},
             audio={k:item['audio'][k] for k in ('lufs','speed','mute','music','speaker','tone')},scale=item['scale'],
             overrides=item['overrides'],motion=item['motion'])
    dst=p/('%06d.json'%(1+max([int(f.stem) for f in p.glob('*.json') if f.stem.isdigit()]+[0])))
    with dst.open('x',encoding='utf-8') as f:json.dump(rec,f,ensure_ascii=False,indent=2)
    return dst

def preset(name):
    if not name or not re.fullmatch(r'[\w\u4e00-\u9fff-]{1,32}',name):raise ValueError('个人风格名无效')
    folder=home()/name
    files=sorted(f for f in folder.glob('*.json') if f.stem.isdigit() and not f.is_symlink())
    if not files or folder.is_symlink():raise ValueError('找不到指定个人风格')
    return checked(json.loads(files[-1].read_text('utf8')))

def local_name(head):
    if not home().is_dir():return
    names=[p.name for p in home().iterdir() if p.is_dir() and not p.is_symlink() and p.name in head]
    if names:
        key=max(names,key=len)
        if any(x not in key for x in names):raise ValueError('命中多个个人风格，请指定一个')
        return key

def music_choice(head,code):
    # Only inspect the instruction. A cue word inside the narration cannot change the mix.
    pieces=[p for p in re.split(r'[，。；,;]',head) if re.search(r'配乐|音乐|BGM|伴奏|钢琴曲',p,re.I)]
    ids=set()
    for p in pieces:
        for k,word in [('A','低频|沉稳脉冲|悬念'),('B','明快|紧凑|快节奏|轻快'),('C','钢琴|舒缓|轻柔')]:
            if re.search(word,p):
                ids.add('A' if code=='A' and k=='B' and '紧凑' in p else k)
        if '默认' in p:ids.add(code)
    if len(ids)>1:raise ValueError('请指定一种配乐情绪')
    return TEMPLATES[ids.pop()]['audio']['music'] if ids else None

def tweak(style,head):
    s=checked(style)
    page=re.search(r'第\s*([0-9]+|[一二三四五六七八九十])\s*(?:个|段)?\s*(?:镜头|镜|幕|段)',head)
    target={}
    if page:
        raw=page[1];k=int(raw) if raw.isdigit() else '零一二三四五六七八九十'.index(raw)
        if '恢复' in head:
            s['overrides'].pop(str(k),None)
            return s
        target=s['overrides'].setdefault(str(k),{})
    elif '恢复原样' in head:return checked(TEMPLATES[s['style_code']])
    color=re.search(r'#[a-fA-F0-9]{6}|(?:改成|换成|调成|变成|改为|改|换)([蓝橙黄金青红白绿粉])(?=色|$|[，。、])',head)
    if color:
        target['accent']=COLORS[color[1]] if color[1] else color[0]
    if re.search('暖一点|调暖|偏暖|暖一些|暖色',head):target['warmth']=.64
    if re.search('冷一点|调冷|偏冷|冷一些|冷色',head):target['warmth']=-.64
    if re.search('字幕.{0,3}(?:放大|大一|加大)',head):target['scale']=1.1
    if re.search('字幕.{0,3}(?:缩小|小一)',head):target['scale']=.91
    if re.search('镜头.{0,5}慢|动作.{0,3}慢|慢放|运镜慢',head):target['motion']=.72
    if re.search('镜头.{0,5}快|动作.{0,3}快|加速运镜',head):target['motion']=1.32
    if page and not target:raise ValueError('请指定该镜头要调整的色调、动速或字幕')
    if not page:
        for key,value in target.items():
            if key in ('accent','warmth'):s['palette'][key]=value
            else:s[key]=value
    a=s['audio']
    for part in re.split(r'[，。；,;]',head):
        if re.search('女声|男声',part):a['speaker']='Serena' if '女声' in part else 'Ryan'
        if re.search(r'人声|旁白|配音|讲得|语气|声音',part):
            bright=re.search('轻快|有力|有劲|活泼',part)
            gentle=re.search('温柔|柔和|放松|轻柔|舒缓',part)
            if bright or gentle:a['tone']=TEMPLATES['A' if bright else 'C']['audio']['tone']
    if re.search(r'(语速|旁白|声音|讲得|说得|配音).{0,3}(放慢|慢|减慢)',head):a['speed']=max(.7,a['speed']*.92)
    if re.search(r'(语速|旁白|声音|讲得|说得|配音)[^，。；,;轻明]{0,3}(加快|快|加速)',head):a['speed']=min(1.45,a['speed']*1.08)
    choice=music_choice(head,s['style_code'])
    if choice:a['music']=choice;a['mute']=False
    if re.search(r'配乐|音乐|BGM|伴奏',head,re.I):
        if re.search('轻一点|低一|小一点|调小|压低|调低',head):a['lufs']=max(-46,a['lufs']-3)
        if re.search('大一点|调大|调高',head):a['lufs']=min(-21,a['lufs']+2)
        if re.search(r'(不要|去掉|取消|关掉|不加)(?:背景)?(?:音乐|配乐|伴奏|BGM)|(?:音乐|配乐|伴奏|BGM)(?:去掉|关掉|取消)',head,re.I):a['mute']=True
        elif re.search('恢复|加回|打开',head):a['mute']=False
    return checked(s)

if __name__=="__main__":
    a=tweak(TEMPLATES['C'],'只把第三个镜头调暖')
    assert a['overrides']=={'3':{'warmth':.64}} and a['palette']['warmth']==0
    print('{"ok":true}')
