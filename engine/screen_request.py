"""Request parsing and per-user styles. Does not import a rendering backend."""
import json
import os
import re
from pathlib import Path
from copy import deepcopy

import importlib.util
_route=Path(__file__).resolve().parents[1]/'skills'/'aixiao-cut'/'scripts'/'screen_routes.py'
_spec=importlib.util.spec_from_file_location('aixiao_screen_routes',_route)
_module=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
route,EDIT,AUTO,KINDS,FAMILIES=_module.route,_module.EDIT,_module.AUTO,_module.KINDS,_module.FAMILIES
COLORS={'红':'#e55548','橙':'#ff973d','黄':'#ffda60','青':'#12b5ab','绿':'#0fab82','蓝':'#2875f7','紫':'#8c61fe','粉':'#ed6da9','白':'#ffffff','黑':'#121421'}
def read(p):
    return json.loads(Path(p).read_text(encoding='utf8'))
def save(p,obj):
    with Path(p).open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)

def personal_root():
    return Path(os.getenv('AIXIAO_SCREEN_STYLES','~/.local/share/aixiao-cut/screen-styles')).expanduser()
def location(name,owner):
    if not re.fullmatch(r'[\w一-龥][\w 一-龥-]{0,35}',name) or owner not in KINDS:raise ValueError('个人样式名只用文字、空格、数字和短横线')
    root=personal_root().resolve()
    d=root/owner/name
    if d.resolve()!=d:raise ValueError('个人目录不能经软链接跳转')
    return d
def clean(v):
    result={}
    for k in ['accent','surface','base','ink']:
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',v[k]):raise ValueError('无效色值')
        result[k]=v[k]
    for k,l,r in [('threshold',.36,3),('breath',.07,.4),('zoom',1,5),('transition',.12,1.8)]:
        x=float(v[k])
        if not l<=x<=r:raise ValueError('样式参数超出范围')
        result[k]=x
    if v['family'] not in FAMILIES.values() or v['ratio'] not in ('16:9','9:16'):raise ValueError('未知模板')
    result.update(family=v['family'],ratio=v['ratio'],steps={})
    for k,values in v.get('steps',{}).items():
        if not re.fullmatch('[1-9][0-9]{0,2}',str(k)):raise ValueError('序号错误')
        s={}
        for key,val in values.items():
            if key=='accent' and re.fullmatch('#[0-9a-fA-F]{6}',str(val)):s[key]=val
            if key=='hold' and 0<=float(val)<=8:s[key]=float(val)
            if key=='zoom' and 1<=float(val)<=5:s[key]=float(val)
            if key=='shift' and val in ('左','右','上','下'):s[key]=val
        if s:result['steps'][str(k)]=s
    return result
def store_style(owner,name,style):
    data=clean(style);root=location(name,owner)
    root.mkdir(parents=True,exist_ok=True)
    for i in range(1,10000):
        p=root/f'v{i:04d}.json'
        try:save(p,dict(skill=owner,style=data));return p
        except FileExistsError:pass
    raise ValueError('版本过多')
def style_from(owner,text,previous=None,personal=None,raw=None):
    root=Path(__file__).resolve().parents[1]/'skills'/owner/'templates'
    def template(f):
        t=read(root/(f+'.yaml'))
        return dict(**t['palette'],**t['rhythm'],ratio=t['canvas']['ratio'],family=f,steps={})
    v=deepcopy(previous or template('dark' if owner==AUTO else 'course'))
    if personal:
        versions=sorted(location(personal,owner).glob('v[0-9][0-9][0-9][0-9].json'))
        if not versions or versions[-1].is_symlink():raise ValueError('这个类型下没有可用的同名个人样式')
        doc=read(versions[-1])
        if doc['skill']!=owner:raise ValueError('个人风格不跨制作类型')
        v=clean(doc['style'])
    chord=_module.split_request(text)[0]
    chord=re.sub(r'https?://[^\s，。；]+|[「“【][^」”】]*[」”】]','',chord)
    if personal:chord=chord.replace(personal.lower(),'')
    family=next((f for k,f in FAMILIES.items() if k in chord),None)
    if family:
        t=template(family)
        if previous:
            t.update(steps=deepcopy(v['steps']),threshold=v['threshold'],breath=v['breath'],zoom=v['zoom'],ratio=v['ratio'])
        v=t
    if re.search('横屏|横版|16:9',chord):v['ratio']='16:9'
    if re.search('竖屏|竖版|9:16',chord):v['ratio']='9:16'
    if re.search('紧凑|剪短停顿|少等',chord):v.update(threshold=.58,breath=.12)
    if re.search('舒缓|保留换气|松一点',chord) or ('多留' in chord and not re.search('第.{1,4}步',chord)):v.update(threshold=1.2,breath=.28)
    chord=re.sub(r'[，,](?=\s*(?:只|让|把|再|仅)*第\s*[一二三四五六七八九十\d])','；',chord)
    for part in re.split('[。；;]',chord):
        step=re.search(r'第\s*([一二三四五六七八九十]|\d+)\s*(?:个)?(?:步|镜|处|段)',part)
        k=step and (step[1] if step[1].isdigit() else str(1+'一二三四五六七八九十'.index(step[1])))
        target=v['steps'].setdefault(k,{}) if k else v
        col=re.search(r'#[0-9a-fA-F]{6}|[红橙黄青绿蓝紫粉白黑]色',part)
        if col:
            key='base' if not k and re.search('背景|底色',part) else 'accent'
            target[key]=col[0] if col[0].startswith('#') else COLORS[col[0][0]]
        z=re.search(r'放大(?:到)?\s*(\d(?:\.\d+)?)\s*倍',part)
        if z:target['zoom']=float(z[1])
        elif '再放大' in part or '放大一点' in part or re.search('放大.{0,3}明显|推近一点',part):target['zoom']=min(5,target.get('zoom',v['zoom'])*1.23)
        if k:
            shift=re.search(r'[向往朝]([左右上下])',part)
            if shift:target['shift']=shift[1]
            hold=re.search(r'(?:停留|多留|再停|多停|停)\s*([一二两三四五六七八]|\d+(?:\.\d+)?)\s*秒',part)
            if hold:target['hold']=float(hold[1]) if hold[1][0].isdigit() else 1+'一二三四五六七八'.index(hold[1].replace('两','二'))
            elif '慢一点' in part or '慢点' in part or re.search('(?:停|留).{0,3}久一?点',part):target['hold']=1.1
    if raw:v.update(raw)
    return clean(v)
