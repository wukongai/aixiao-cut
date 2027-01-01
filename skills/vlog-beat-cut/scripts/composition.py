"""Visible subject, separate actions and duplicate checks on the actual edit windows."""
import math
import re
import subprocess as sp
import numpy as np
from scout import FF, SAFE, options

def unique(values,message):
    seen=set()
    for text in values:
        key=re.sub(r'[\W_]+','',text.casefold()) if isinstance(text,str) else ''
        if len(key)<2 or len(key)>70 or key in seen:raise ValueError(message)
        seen.add(key)

def product(note,hands=False):
    """Coordinates come from the host's review of the visible product, never hand motion."""
    if note.get('primary') is not True:
        raise ValueError('请看样确认产品是主体。手占满画面、遮挡设备或只见人物时，须换时段或补拍。')
    if hands and note.get('hands_checked') is not True:
        raise ValueError('只拍手需核对每镜全程，产品居中，无人脸、半身或倒影。')
    b=note.get('box')
    if not isinstance(b,list) or len(b)!=4 or not all(type(v) in (float,int) and 0<=v<=1 for v in b):
        raise ValueError('请标记产品可见范围，不把手和背景算进产品。')
    l,t,r,d=b
    if r<=l or d<=t or (d-t)*(r-l)<.035:raise ValueError('产品太小或被遮挡，请改用清晰设备特写。')
    return [(l+r)/2,(t+d)/2]

def frame_product(s,meta,note,hands=False):
    from picture import region
    s['focus']=product(note,hands)
    l,t,r,d=note['box']
    if s['style']=='C' and meta['w']>meta['h'] and s.get('action_cut'):
        # A landscape close-up must not lose either end of the device to a portrait cut.
        desired=(r-l)*meta['w']*(1.17 if s['close'] else 1.39)
        s['panel_width']=min(meta['w'],2*math.ceil(max(desired,meta['h']*1.46)/2))
    x,y,w,h=region(meta,s)
    a,b,c,e=(l*meta['w']-x)/w,(t*meta['h']-y)/h,(r*meta['w']-x)/w,(d*meta['h']-y)/h
    coverage=max(0,min(c,1)-max(0,a))*max(0,min(e,1)-max(0,b))
    if coverage<.10 or coverage < .82*(c-a)*(e-b):
        raise ValueError('竖裁后设备过小或出框，请重选动作，优先保留产品。')
    if s.get('panel_width'):
        ratio=(h/w)*(9/16)
        b,e=[.5+ratio*(z-.5) for z in (b,e)]
    s['product_box']=[max(0,a),max(0,b),min(1,c),min(1,e)]
    s['action']=note.get('action','')
    if hands:s['hands_only']=True

def inspect_edit(data,shots,notes,prefs,hands):
    """All new product edits require visual evidence, including first and last shot."""
    rows=[notes.get(data[s['file']]['name'],{}) for s in shots]
    if prefs['base']=='C':
        for s,note in zip(shots,rows):frame_product(s,data[s['file']],note,hands)
        unique([n.get('action') for n in rows],'同款产品每镜要有不同的动作或细节，不能用同一个动作凑时长。')
    unique([n['view'] for n in rows if 'view' in n],'重复机位或画面，换一处场景。')

def action_edit(data,notes,prefs,hands):
    """For a few uninterrupted takes, cut different actions at whole beats, in source order."""
    from cutlist import FPS
    from vlog_route import TYPES
    if prefs['base']!='C':raise ValueError('连续开箱按产品动作选段。换其他节奏请按独立原片重新选镜。')
    bpm=TYPES['C']['audio']['bpm']
    shots=[];at=0
    for i,m in enumerate(data):
        spans=notes.get(m['name'],{}).get('actions')
        if not isinstance(spans,list) or not spans or len(shots)+len(spans)>12:
            raise ValueError('逐段标注不重复的产品动作，每片最多 12 镜。')
        last=0
        for note in spans:
            if not isinstance(note,dict) or set(note)-{'action','box','primary','hands_checked','label','window','beats','moment','detail'}:
                raise ValueError('请检查开箱动作标注。')
            a,b=note['window']
            length=note.get('beats',4)
            if (not all(type(x) in (int,float) and math.isfinite(x) for x in [a,b])
                or not last<=a<b<=m['seconds']+.001 or type(length)!=int or length not in (2,3,4,5,6)):
                raise ValueError('开箱动作需依次出现、区间不重叠并在原片内，每镜 2–6 拍。')
            last=b
            n=round(FPS*60/bpm*max(2,length+prefs['pace']))
            moment=note.get('moment',(a+b)/2)
            if not a<=moment<=b:raise ValueError('关键动作落在取材区间外。')
            picks=options(m,n/FPS,hint=moment)
            pick=next((p for p in picks if p['start']>=a-.001 and p['start']+n/FPS<=b+.001 and
                       p['start']<=moment<=p['start']+n/FPS),None)
            if not pick:raise ValueError('动作区间内没有足够长的清晰稳段，请缩短拍数或重选。'+m['name']+str((a,b)))
            style=prefs['shots'].get(str(len(shots)+1),{})
            label=note.get('label','')
            if not isinstance(label,str) or len(label)>12 or (label and not label.isprintable()):
                raise ValueError('开箱标签需为不超过十二字的可核实短语。')
            s=dict(pick,file=i,at=at,frames=n,action_cut=True,close=note.get('detail') is True,
                   style=style.get('look','C'),warm=style.get('warm',prefs.get('warm',0)),
                   label=label,accent=style.get('accent',prefs.get('accent','')))
            frame_product(s,m,note,hands)
            shots.append(s)
            at+=n
    if len(shots)<3 or not any(s['label'] for s in shots[1:]):
        raise ValueError('请提供至少三处不同的开箱动作和可见卖点，不够时补拍或按授权找片。')
    unique([s['action'] for s in shots],'开箱动作重复或不明确。')
    return shots

def signature(file,shot):
    from cutlist import FPS
    seconds=shot['frames']/FPS
    vf=f'fps={4/seconds:.8f},scale=40:40:flags=area,format=gray'
    cmd=[*FF,*SAFE,'-ss',str(shot['start']),'-i',str(file),'-an','-vf',vf,'-frames:v','4','-f','rawvideo','-']
    b=sp.check_output(cmd,stderr=sp.PIPE,timeout=40)
    if len(b)!=6400:raise ValueError('选段缺帧，无法核对重复镜头。')
    return np.frombuffer(b,np.uint8).astype('f').reshape(4,40,40)

def similar(a,b):
    # Only reject close multi-frame matches. An object returning in a new action is OK.
    import cv2
    for x,y in ((a,b),(b,a)):
        for edge in (0,3,5):
            u=x if not edge else np.stack([cv2.resize(frame[edge:-edge,edge:-edge],(40,40)) for frame in x])
            for v in (y,y[:,:,::-1]):
                delta=u-v
                err=np.mean(abs(delta-np.mean(delta,axis=(1,2),keepdims=True)),axis=(1,2))
                if np.count_nonzero(err<4.5)>=3:return True
    return False

def distinct(files,shots,origins,base):
    if base=='A' and origins:
        ids=[x.get('original_sha',x['sha']) for x in origins['clips']]
        if len(ids)!=len(set(ids)):raise ValueError('高燃剪辑不能反复使用同一机位。')
    seen=[]
    for i,s in enumerate(shots):
        img=signature(files[s['file']],s)
        for j,prev in enumerate(seen):
            if similar(prev,img):
                raise ValueError(f'第 {j+1}、{i+1} 镜画面高度重复，请替换其中一镜或另选不同动作。')
        seen.append(img)
