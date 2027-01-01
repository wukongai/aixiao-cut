"""Convert authorized window captures into the same timeline as the browser. No desktop control."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp

from engine.screen_request import save
from engine.screen_parts import load

def bounds(rect,w,h):
    if len(rect)!=4 or not all(isinstance(n,(int,float)) and 0<=n<=1 for n in rect):
        raise ValueError('窗口内的范围需归一化')
    x,y,r,b=[round(z*(h if i%2 else w)) for i,z in enumerate(rect)]
    if x>=r or y>=b:raise ValueError('选区为空')
    return x,y,r,b

def confirm(image,rect,expected):
    import cv2
    def clean(v):return re.sub(r'\s','',v).lower()
    x,y,r,b=rect
    if not isinstance(expected,str) or len(clean(expected))<2:return False
    data=cv2.imencode('.png',image[y:b,x:r])[1].tobytes()
    languages=['chi_sim','chi_sim+eng'] if re.search('[一-龥]',expected) else ['eng','chi_sim+eng']
    for language,mode in [(languages[0],'6'),(languages[1],'6'),(languages[0],'11')]:
        p=sp.run(['tesseract','stdin','stdout','-l',language,'--psm',mode],
                 input=data,capture_output=True,timeout=16)
        if not p.returncode and clean(expected) in clean(p.stdout.decode('utf8','replace')):return True
    return False

def assemble(plan,dest):
    import cv2,numpy as np
    source=Path(plan['window_session']).expanduser()
    if source.is_symlink() or not source.is_file() or source.stat().st_size>160*1024*1024:
        raise ValueError('请选择本次获准的窗口轨迹')
    data=json.loads(source.read_text(encoding='utf8'))
    steps=plan['steps']
    path=dest/'capture'
    path.mkdir(mode=0o700)
    legacy='fr' in data and 'marks' in data and 'bb' in data
    if legacy:
        frames=data['fr'];marks=data['marks']
        def read(value):
            if not re.fullmatch(r'(?:[\w-]+/)?[\w-]+\.jpg',value):raise ValueError('轨迹引用不安全')
            p=source.parent/Path(value).name
            if p.is_symlink() or p.stat().st_size>8000000:raise ValueError('帧缺失或过大')
            return p.read_bytes()
        events=[dict(before=frames[0][0] if i==0 else s['before'],at=marks[s['mark']],
                     end=steps[i+1]['before'] if i+1<len(steps) else frames[-1][0],action=s['action'])
                for i,s in enumerate(steps)]
    else:
        if data.get('source')!='macOS-guest-window':raise ValueError('请使用经过授权的窗口实录')
        frames=data['frames'];events=data['actions']
        def read(value):return base64.b64decode(value,validate=True)
    if not 1<=len(steps)==len(events)<=36 or not 2<=len(frames)<=8000:
        raise ValueError('动作数量与窗口实录不符')
    track=[];cache={};size=None
    for t,key in frames:
        if key not in cache:
            raw=read(key)
            if not raw.startswith(b'\xff\xd8'):raise ValueError('需要窗口原始 JPEG 帧')
            img=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            if img is None:raise ValueError('实录画面不可用')
            h,w=img.shape[:2]
            if size and size!=(w,h):raise ValueError('窗口尺寸改变，请分段核对')
            size=w,h
            for mask in plan.get('masks',[]):
                l,u,r,b=bounds(mask,w,h);img[u:b,l:r]=[47,46,44]
            if plan.get('masks'):raw=cv2.imencode('.jpg',img,[1,95])[1].tobytes()
            name=hashlib.sha256(raw).hexdigest()[:24]+'.jpg'
            if not (path/name).exists():(path/name).write_bytes(raw)
            cache[key]=name
        track.append([t,cache[key]])
    actions=[]
    for i,(s,event) in enumerate(zip(steps,events),1):
        rect=bounds(s['rect'],w,h)
        action=event['action']
        if action not in ('view','check','select','scroll','type','click') or s.get('action',action)!=action:
            raise ValueError('操作不在演示范围')
        frames_in_step=[f for t,f in track if event['at']<=t<=event['end']]
        if not frames_in_step or not confirm(cv2.imread(str(path/frames_in_step[-1])),rect,s.get('verify_text')):
            raise ValueError(f'第 {i} 步在实录指定区域未核实文字，停止出片')
        actions.append(dict(event,index=i,rect=rect,verified=True))
        s['pointer']=False
    obj=dict(kind='desktop-archive' if legacy else 'desktop-window',width=w,height=h,
             frames=track,actions=actions,verified=True,moves=[])
    load('auto-screen-demo','trace').check(obj)
    save(path/'take.json',obj)
    return str(path)
