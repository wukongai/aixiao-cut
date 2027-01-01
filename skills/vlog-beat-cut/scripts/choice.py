"""Only carry presentation settings into a new project, with append-only presets."""
from pathlib import Path
from copy import deepcopy
import json, re
from vlog_route import TYPES,NAME

SAVE=r'(?:保存|记下|存为|存成|固化).{0,26}(?:风格|模板)|以后照这个出'
COLOR={'蓝':'#4D98FF','橙':'#FF712E','红':'#FF5353','黄':'#FFE069','绿':'#69DF98','紫':'#D194FF','白':'#FFFFFF','粉':'#FF8AAD','青':'#34DCC8'}
DEFAULT='我的专属风格'
NUMS=['零','一','二','三','四','五','六','七','八','九','十','十一','十二','十三','十四','十五','十六']
def standard(base):
    return dict(base=base,pace=0,shots={},room=0.,music=0,accent='',warm=0)


def safe_name(name):
    if not isinstance(name,str) or not re.fullmatch(r'[\u3400-\u9fffA-Za-z0-9 _-]{1,26}',name) or not name.strip():
        raise ValueError('请用简短的中文、数字或英文给个人风格命名。')
    return name.strip()


def validate(s):
    if not isinstance(s,dict) or set(s)-{'pack','visual'}!=set(standard('A')) or s['base'] not in TYPES:raise ValueError('风格版本不匹配。')
    if 'pack' in s and (s['base']!='C' or s['pack']!='studio'):raise ValueError('高级包装仅用于开箱种草。')
    if 'visual' in s and (s.get('pack')!='studio' or s['visual'] not in TYPES):raise ValueError('开箱视觉模板无效。')
    if s['pace'] not in (-1,0,1) or not 0<=s['room']<=1 or not -18<=s['music']<=3 or not -35<=s['warm']<=35:raise ValueError('个人风格参数超出边界。')
    if not isinstance(s['shots'],dict):raise ValueError('请检查分镜风格。')
    for ix,meta in s['shots'].items():
        if not re.fullmatch(r'[1-9]\d?',ix) or not isinstance(meta,dict) or set(meta)-{'warm','accent','look'}:
            raise ValueError('分镜仅保留样式。')
        if meta.get('look','A') not in TYPES or not -35<=meta.get('warm',0)<=35:raise ValueError('局部样式无效。')
    for meta in [s,*s['shots'].values()]:
        if not re.fullmatch(r'(?:#[0-9a-fA-F]{6})?',meta.get('accent','')):raise ValueError('点缀色无效。')
    return s


def preset(path,name,prefs=None):
    if path.is_symlink():raise ValueError('个人风格目录不能是链接。')
    p=path/safe_name(name)
    if p.is_symlink():raise ValueError('模板目录不能是链接。')
    files=sorted(p.glob('v[0-9][0-9][0-9][0-9].json'))
    if prefs is None:
        if not files or files[-1].is_symlink() or files[-1].stat().st_size>16000:raise ValueError('请选择已有个人风格。')
        saved=json.loads(files[-1].read_text('utf-8'))
        if saved.get('skill')!=NAME:raise ValueError('个人模板不属于实拍快剪。')
        return validate(saved['style'])
    p.mkdir(parents=True,exist_ok=True)
    num=int(files[-1].stem[1:])+1 if files else 1
    if num>9999:raise ValueError('请换一个模板名称。')
    target=p/f'v{num:04d}.json'
    payload=json.dumps(dict(skill=NAME,version=num,style=validate(prefs)),indent=2,allow_nan=False)
    if len(payload.encode('utf-8'))>16000:raise ValueError('个人风格设置过多，请减少单镜设置。')
    with target.open('x',encoding='utf-8') as f:f.write(payload)
    return target


def decide(route,project,library):
    head=route['command'];title=route['manuscript']
    motion=route.get('motion_change') or route.get('motion_mode')=='classic'
    if project:title=title or project['title']
    if not title:raise ValueError('缺少标题，请给一句片头标题。')
    single=re.search(r'第\s*([一二三四五六七八九十零\d]+)\s*(?:个)?(?:镜头|镜|段|幕|个画面)',head)
    if re.search(SAVE,head) and not re.search('保存的|已保存',head):
        if not project:raise ValueError('请选择已完成的实拍快剪工程再保存个人风格。')
        name=re.search(r'[「“《【]([^」”》】]+)[」”》】]',head)
        plain=re.search(r'(?:名叫|取名|命名为|模板叫|风格叫|保存为)\s*([\u4e00-\u9fffA-Za-z0-9_-]{1,26})',head)
        key=name[1] if name else plain[1] if plain and plain[1] not in ('我的专属风格','个人风格','我的专属模板') else DEFAULT
        return dict(save=safe_name(key),style=validate(project['style']))
    code=route['style_code']
    if project and '恢复原样' in head and not single:return deepcopy(project['initial'])
    # The product action grid owns rhythm and sourcing. An IP change does not re-cut it.
    retain=bool(project and project['style'].get('pack')=='studio' and route.get('packaging')!='standard')
    product=retain or route.get('packaging')=='studio'
    base='C' if product else code
    fresh=not project or (route['explicit_style'] and not single and project['style']['base']!=base)
    if code=='personal':prefs=preset(library,route['style_name'])
    elif fresh:prefs=standard(base)
    else:prefs=deepcopy(project['style'])
    before=deepcopy(prefs)
    if route.get('packaging') and single and route.get('packaging')!=prefs.get('pack','standard'):
        raise ValueError('高级包装按整片启用，单镜可以调整配色。')
    if route.get('packaging')=='studio':prefs['pack']='studio'
    if route.get('packaging')=='standard':
        prefs.pop('pack',None)
        prefs.pop('visual',None)
    if product and not single and route['explicit_style'] and code in TYPES:
        if code=='C':prefs.pop('visual',None)
        else:prefs['visual']=code
    if project and project['style'].get('pack') and not prefs.get('pack') and project.get('action_edit'):
        raise ValueError('高级包装已按产品动作重排。切换到普通剪辑时请宿主沿用原片另建工程，并按普通风格重新看样。')
    if single:
        n=NUMS.index(single[1]) if single[1] in NUMS else int(single[1])
        if n<1 or n>(len(project['timeline']) if project else 16):raise ValueError('当前成片没有这个镜头。')
        if re.search(r'节奏|环境|原声|配乐|BGM|音量|加快|慢一点|快一点',head,re.I):
            raise ValueError('本版单镜支持调色与样式，节奏及混音按整片处理，请确认范围。')
        route['only_shot']=n
        if '恢复原样' in head:
            saved=project['initial']['style']['shots'].get(str(n)) if project else None
            if saved:prefs['shots'][str(n)]=deepcopy(saved)
            else:prefs['shots'].pop(str(n),None)
        else:
            scope=prefs['shots'].setdefault(str(n),{})
            if route['explicit_style']:scope['look']=code
    else:scope=prefs
    match=re.search(r'#[a-fA-F0-9]{6}|([蓝橙红黄绿紫白粉青])色',head)
    if match:scope['accent']=COLOR.get(match[1],match[0])
    if re.search(r'暖一点|暖一些|调暖|偏暖|暖色',head):scope['warm']=min(35,scope.get('warm',0)+15)
    if re.search(r'冷一点|冷一些|调冷|偏冷|冷色',head):scope['warm']=max(-35,scope.get('warm',0)-15)
    if re.search('保留|留下|加点|混入',head) and re.search('原声|同期声|环境[音声]|现场声',head):
        percent=re.search(r'(\d+(?:\.\d+)?)\s*[%％]',head)
        prefs['room']=float(percent[1])/100 if percent else .25
    if re.search('静音原声|不要原声|去掉环境|纯配乐',head):prefs['room']=0.
    if re.search(r'(?:音乐|BGM|配乐).{0,6}(?:压低|降低|小一点|调小|低一点)',head,re.I):prefs['music']=max(-18,prefs['music']-4)
    if re.search(r'快一点|快一些|加快|更紧凑',head):prefs['pace']=-1
    if re.search(r'慢一点|慢一些|放慢|更舒缓',head):prefs['pace']=1
    if single and motion and '恢复原样' not in head and not prefs['shots'].get(str(n)):prefs['shots'].pop(str(n),None)
    if single and not motion and not prefs['shots'].get(str(n)) and '恢复原样' not in head:raise ValueError('请说要修改这镜的哪种颜色或画风。')
    if project and not fresh and not motion and title==project['title'] and before==prefs and not re.search(r'恢复原样|再出一版|重新导出|重做',head):
        raise ValueError('未识别到可应用的改动，请指明颜色、风格、节奏或声音。')
    return dict(style=validate(prefs),title=title)


if __name__=='__main__':
    assert validate(standard('B'))['base']=='B'
    print(json.dumps({'ok':True}))
