"""Four-scene story data, directory-safe media ingestion, immutable edits."""
from __future__ import annotations
import copy
import hashlib
import json
import math
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
EXT = {'.png','.jpeg','.jpg','.webp'}
KEYS = ('ink','accent','shade','size','speed','style','pace')


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path, object_):
    Path(path).write_text(json.dumps(object_,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def require(condition,message):
    if not condition:
        raise ValueError(message)


def palette(code):
    require(code in ('A','B','C'),'画风只能是 A、B 或 C')
    files=list((ROOT/'templates').glob('style-'+code.lower()+'-*.yaml'))
    require(len(files)==1,'模板缺失或重名')
    style=load(files[0])
    require(style['style_code']==code and len(style['shots'])==4,'模板结构错误')
    return style


def story(path):
    p=Path(path)
    if p.suffix.lower()=='.json':
        raw=load(p)
    elif p.suffix.lower()=='.docx':
        with zipfile.ZipFile(p) as doc:
            name='word/document.xml'
            require(doc.getinfo(name).file_size<8_000_000,'文档太长，先选取四句旁白')
            xml=ElementTree.fromstring(doc.read(name))
        w='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        raw={'lines':[''.join(t.text or '' for t in para.iter(w+'t')) for para in xml.iter(w+'p')]}
    else:
        raw={'lines':p.read_text(encoding='utf-8-sig').splitlines()}
    require(isinstance(raw,dict) and isinstance(raw.get('lines'),list),'请提供四句旁白')
    raw['lines']=[x.strip() for x in raw['lines'] if isinstance(x,str) and x.strip()]
    require(len(raw['lines'])==4 and all(len(x)<=180 for x in raw['lines']),'请将原稿整理为四段非空旁白，每段至多 180 字')
    if 'visuals' in raw:
        require(len(raw['visuals'])==4 and all(isinstance(v,str) for v in raw['visuals']),'四幕各需一句画面描述')
    return raw


def numbered(folder,ext):
    folder=Path(folder)
    require(folder.is_dir(),'素材目录不存在')
    out=[]
    for i in range(1,5):
        paths=[p for p in folder.iterdir() if p.stem==f'{i:02}' and p.suffix.lower() in ext and p.is_file() and not p.is_symlink()]
        require(len(paths)<=1,'序号重复 '+str(i))
        out.append(paths[0] if paths else None)
    return out


def camera_key(line,pic):
    stamp=hashlib.sha256(line.encode("utf8"))
    with pic.open("rb") as f:
        for block in iter(lambda:f.read(65536),b""):
            stamp.update(block)
    return stamp.hexdigest()


def check_path(track):
    require(isinstance(track,dict) and set(track)=={"key","why","points"} and
            isinstance(track["key"],str) and re.fullmatch("[0-9a-f]{64}",track["key"]) and
            isinstance(track["why"],str) and track["why"].strip(),"请说明本图焦点和镜头意图")
    keys=track["points"]
    require(isinstance(keys,list) and 2<=len(keys)<=128,"每幕至少两个运镜点")
    last=-1
    for point in keys:
        require(isinstance(point,list) and len(point)==4 and
                all(type(v) in (float,int) and math.isfinite(v) for v in point),"运镜点需要四项有限数")
        t,z,x,y=point
        require(last<t<=1 and 1<=z<=1.8 and 0<=x<=1 and 0<=y<=1,"时间、放大或裁切位置越界")
        last=t
    require(keys[0][0]==0 and last==1,"路径须覆盖整幕")


def reframe(looks,images,lines,tracks):
    require(isinstance(tracks,dict) and set(tracks)<=set("1234"),"请按幕号提供路径")
    out=copy.deepcopy(looks)
    for i,(look,pic,line) in enumerate(zip(out,images,lines),1):
        if str(i) in tracks:
            look["path"]=tracks[str(i)]
        if "path" in look:
            check_path(look["path"])
            require(pic and camera_key(line,pic)==look["path"]["key"],
                    f"第 {i} 幕配图或文案已变，请重新看图编排")
    return out


def visual_plan(data,looks,images):
    frames=[]
    for i,(line,look,pic) in enumerate(zip(data['lines'],looks,images)):
        prompt='竖幅 9:16，独幅无字无标识。'+look['art']+'传达这个瞬间：'+data.get('visuals',data['lines'])[i]
        if i: prompt+=' 延续故事中重复主体的外观和空间关系，动作与景别按本幕内容设计。'
        else: prompt+=' 按内容确定主体、环境和光线，供后续画面参考。'
        frames.append(dict(scene=i+1,voice=line,style=look['display_name'],image=pic.name if pic else None,prompt=prompt,
                           key=camera_key(line,pic) if pic else None, path=look.get("path")))
    return {'frames':frames,'missing_images':[n+1 for n,p in enumerate(images) if not p]}


def validate_looks(looks):
    require(len(looks)==4,'需要四幕画面参数')
    for look in looks:
        require(all(re.fullmatch(r'#[0-9a-fA-F]{6}',look['palette'][k]) for k in KEYS[:3]),'色值请用 #RRGGBB')
        require(re.fullmatch(r'(?:600|bold) (?:4[2-9]|[5-7]\d|80)px [\w\s",\-]+',look['typography']['font']),'字体声明无效')
        require(look['typography']['baseline']==1391 and look['typography']['spacing'] in [3,4],'字幕位置不符')
        require(type(look.get('pace',1)) in (float,int) and .5<=look.get('pace',1)<=2,'运镜速度越界')
        require(look.get('style_code') in ('A','B','C'),'静态画风不合法')
        if look.get('amplitude') is not None:
            require(type(look['amplitude']) in (int,float) and 0<=look['amplitude']<=2,"运镜幅度无效")
        if 'path' in look:check_path(look['path'])
        q=look['camera']
        require(len(q)==6 and all(1<=x<=1.8 for x in q[:2]) and all(0<=x<=1 for x in q[2:]),'运镜参数越界')


def scene(style,index):
    d=palette(style)
    d['camera']=d.pop('shots')[index]
    return d


def edit(looks,settings):
    updated=copy.deepcopy(looks)
    for tok in settings:
        match=re.fullmatch(r'(?:(1|2|3|4)\.)?([a-z]+)=(.+)',tok)
        require(match and match[2] in KEYS,'使用 [幕号.]accent/ink/shade/size/speed/style=值')
        scope,key,value=match.groups()
        for i in ([int(scope)-1] if scope else range(4)):
            t=updated[i]
            if key=='style':
                updated[i]=scene(value,i)
                for prop in ("path","pace"):
                    if prop in t: updated[i][prop]=t[prop]
            elif key in KEYS[:3]:
                t['palette'][key]=value
            elif key=='size':
                require(42<=int(value)<=80,'字号范围为 42 到 80')
                ty=t['typography']
                ty['font']=re.sub(r'\d+px',str(int(value))+'px',ty['font'])
            elif key=='pace':
                t['pace']=float(value)
            elif key=='speed':
                factor=float(value)
                require(0<=factor<=2,'运镜倍率须在 0 到 2 之间')
                if 'path' in t:
                    require(factor>=.5,'多点运镜请用 pace 调整快慢')
                    t['pace']=factor
                    continue
                t['amplitude']=factor
                cam=scene(t['style_code'],i)['camera']
                t['camera']=cam
                for j in [0,2,4]:
                    lo,hi=(1,1.8) if j==0 else (0,1)
                    cam[j+1]=max(lo,min(hi,cam[j]+(cam[j+1]-cam[j])*factor))
    validate_looks(updated)
    return updated


def norm(text):
    return ''.join(c for c in text if not c.isspace() and not unicodedata.category(c).startswith('P'))


def timeline(data,duration):
    cuts=data['cuts']
    require(len(cuts)==5 and cuts[0]==0 and all(math.isfinite(v) for v in cuts)
            and all(b-a>.55 for a,b in zip(cuts,cuts[1:])),'四幕时间轴不合法')
    require(abs(cuts[-1]-duration)<.055 and 3<=duration<=360,'音频长度与时间轴不符')
    ordered=['']*4
    prev=0
    for a,b,text,hi in data['cues']:
        require(prev<=a<b<=cuts[-1] and b-a>=.2 and isinstance(text,str) and text.strip() and isinstance(hi,str) and hi in text,'字幕时间重叠、超长或强调词不在原句')
        idx=next((i for i in range(4) if cuts[i]<=a<b<=cuts[i+1]),None)
        require(idx is not None,'单段字幕不能跨越分镜')
        ordered[idx]+=text
        prev=b
    require([norm(x) for x in data['lines']]==[norm(x) for x in ordered] and all(map(norm,ordered)),'字幕与原稿或分镜不一致')
    return data


def split_line(line):
    parts=[]
    for chunk in re.split(r'(?<=[，。！？；、：,!?;])',line):
        chunk=chunk.strip().strip('，。；,;')
        if not chunk: continue
        # Keep punctuation with the preceding phrase. Balance the final two lines.
        n=math.ceil(len(chunk)/10)
        for j in range(n):
            s=chunk[round(j*len(chunk)/n):round((j+1)*len(chunk)/n)]
            if parts and len(parts[-1])+len(s)<=10: parts[-1]+=s
            else: parts.append(s)
    require(parts and all(norm(p) for p in parts),'请将旁白分成有文字的短句')
    return parts


def segment(data,durations,pad=.35,tail=1.05,*,phrasing=False,pauses=None):
    cuts=[0.];cues=[]
    for i,(line,length) in enumerate(zip(data['lines'],durations)):
        start=cuts[-1]+(pauses[i-1]/2 if pauses and i else pad)
        parts=split_line(line)
        if phrasing:
            # Preserve punctuation in short lines. Keep complete phrases for longer narration.
            plain=line.rstrip('。；，,;')
            if len(plain)<=10:
                parts=[plain]
            else:
                parts=[p for chunk in re.split(r'[，。；,;]',line) if norm(chunk)
                       for p in split_line(chunk)]
        count=sum(map(len,parts))
        s=0
        for phrase in parts:
            a=start+length*s/count
            s+=len(phrase)
            b=start+length*s/count
            cues.append([round(a,4),round(b-.016,4),phrase,''])
        rest=(tail if i==3 else pad)
        if pauses: rest=pauses[i]+.32 if i==3 else pauses[i]/2
        cuts.append(round(start+length+rest,5))
    cuts[-1]=math.ceil(cuts[-1]*30)/30
    return dict(data,cuts=cuts,cues=cues)


LEGACY_ILLUSTRATION = 'story-book-motion/illustration-v1'
ILLUSTRATION_PRESET = 'story-book-motion/illustration-v2'


def illustration_preset(looks):
    """Store only the four visual treatments, never the manuscript, assets or cast."""
    validate_looks(looks)
    return dict(schema=ILLUSTRATION_PRESET, scenes=[
        dict(style=row['style_code'], amplitude=row.get('amplitude'),
             palette={k:row['palette'][k] for k in ('ink','accent','shade')},pace=row.get('pace',1),
             size=int(re.search(r'(\d+)px',row['typography']['font'])[1])) for row in looks])


def restore_illustration(spec):
    require(isinstance(spec,dict) and set(spec)=={'schema','scenes'}
            and spec['schema'] in (ILLUSTRATION_PRESET,LEGACY_ILLUSTRATION) and isinstance(spec['scenes'],list)
            and len(spec['scenes'])==4,'插画预设需要四幕')
    looks=[]
    legacy=spec["schema"]==LEGACY_ILLUSTRATION
    for i,row in enumerate(spec['scenes']):
        require(isinstance(row,dict) and set(row)=={'style','camera' if legacy else 'amplitude','palette','size','pace'}
                and isinstance(row['palette'],dict) and set(row['palette'])=={'ink','accent','shade'}
                and (not legacy or isinstance(row['camera'],list) and all(type(v) in (int,float) for v in row['camera']))
                and type(row['pace']) in (int,float) and .5<=row['pace']<=2
                and type(row['size'])==int and 42<=row['size']<=80,'插画参数无效')
        base=scene(row['style'],i)
        if legacy:
            base['camera']=row['camera']
        elif row['amplitude'] is not None:
            value=row['amplitude']
            require(type(value) in (int,float) and 0<=value<=2,"运镜幅度无效")
            base=edit([scene(row['style'],k) for k in range(4)],[f'{i+1}.speed={value}'])[i]
        base.update(palette=row['palette'])
        if row['pace']!=1: base['pace']=row['pace']
        base['typography']['font']=re.sub(r'\d+px',str(row['size'])+'px',base['typography']['font'])
        looks.append(base)
    validate_looks(looks)
    return looks
