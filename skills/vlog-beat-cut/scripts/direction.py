"""Host-authored motion. Nothing in a clip, project or style is executable."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
import json
import numpy as np
from vlog_route import TYPES
from cutlist import FPS
from lettering import H,W


def brief(info,mode):
    """Lock material and geometry, leaving color, titles and sound editable."""
    rows=[]
    for i,s in enumerate(info['timeline'],1):
        m=info['media'][s['file']]
        keys=('at','start','frames','source_start','freeze_of','anchor','source_box',
              'outline','focus','close','action','phase')
        item={k:s[k] for k in keys if k in s}
        rows.append(dict(item,number=i,source=m['sha']))
    key=dict(takes=rows,fps=FPS,width=W,height=H,studio='studio' in info)
    ident=sha256(json.dumps(key,sort_keys=True,allow_nan=False).encode()).hexdigest()
    for s,row in zip(info['timeline'],rows):
        style=TYPES[s['style']]
        colors=style['studio'] if 'studio' in info and s['style']=='C' else style['palette']
        row.update(file=info['media'][s['file']]['name'],ink=s.get('ink'),
                   visual=style['display_name'],accent=s.get('accent') or colors['accent'],
                   ink_color=colors.get('ink','#101316'),white=colors.get('white','#FAFAF7'))
    return dict(key,mode=mode,cut_id=ident)


def mode_for(req,prev):
    mode=req['motion_mode']
    if mode=='inherit':
        mode=(prev or {}).get('motion',{}).get('mode','classic')
    if mode not in ('classic','author'):raise ValueError('工程动效信息无效。')
    if req.get('only_shot') and prev and mode!=prev.get('motion',{}).get('mode','classic'):
        raise ValueError('切换整片动效方式会影响其他镜头。请保留原工程，另开一版。')
    return mode


class Director:
    """Trusted host calls this library directly. It never imports project code."""
    def __init__(self,cut_id,decisions,draw,source):
        self.cut_id=cut_id
        self.decisions=decisions
        self.draw=draw
        self.source=source

    def bind(self,plan,previous=None,change=False,only=None):
        if plan['mode']!='author' or self.cut_id!=plan['cut_id']:
            raise ValueError('动效与本批实拍或时序不符，请按本次看样重新创作。')
        if not callable(self.draw) or not isinstance(self.source,str) or not 8<len(self.source.encode())<=256000:
            raise ValueError('需要本次宿主审阅过的绘制函数和项目源码。')
        valid=lambda x:isinstance(x,str) and 0<len(x.strip())<=240
        if len(self.decisions)!=len(plan['takes']):raise ValueError('需要逐镜说明动作依据或留白理由。')
        self.cues=[]
        for take,decision in zip(plan['takes'],self.decisions):
            cue,idea,animate=decision
            if not valid(cue) or not valid(idea) or type(animate)!=bool:
                raise ValueError('请逐镜提供画面线索、创作意图、是否绘制。')
            self.cues.append(dict(number=take['number'],cue=cue,idea=idea,animate=animate))
        self.plan=plan
        self.measures=[dict(frames=0,changed=0,hash=sha256()) for _ in self.cues]
        self.previous=previous or {}
        self.requires_change=change
        self.only=only
        if not any(c['animate'] for c in self.cues) and self.previous.get('mode')!='author':
            raise ValueError('本次尚无创作镜头，要求沿用内置动效时请走原版。')
        self.digest=sha256(self.source.encode()).hexdigest()
        if self.previous.get('mode')=='author':
            if not change and self.previous.get('cut_id')==self.cut_id and self.previous.get('source_sha')!=self.digest:
                raise ValueError('只改样式请沿用本工程已核对的绘制程序。要改动效请明确范围。')
            if only and (self.previous.get('cut_id')!=self.cut_id or
                         len(self.previous.get('shots',[]))!=len(self.cues)):
                raise ValueError('单镜修改须沿用原时间线。')
        return self

    def frame(self,i,j,plate,raw=None,subject=None):
        row=self.plan['takes'][i]
        cue=self.cues[i]
        m=self.measures[i]
        n=row['frames']
        if j!=m['frames'] or j>=n:raise ValueError('动效时序与切点不符。')
        if cue['animate']:
            ctx=SimpleNamespace(**deepcopy(row),frame=j,t=j/max(1,n-1),fps=FPS,
                                seconds=(row['at']+j)/FPS,raw=raw,subject=subject)
            try:
                result=self.draw(ctx,plate.copy())
            except Exception as exc:
                raise ValueError(f'第 {i+1} 镜创作出错，请检查本片绘制函数。{type(exc).__name__}') from exc
            if not isinstance(result,np.ndarray) or result.dtype!=np.uint8 or result.shape!=(H,W,3):
                raise ValueError('动效须返回原尺寸 BGR 8 位画面。')
            if not np.array_equal(result,plate):m['changed']+=1
            plate=np.require(result,requirements=['C','W'])
        m['hash'].update(memoryview(np.ascontiguousarray(plate)))
        m['frames']+=1
        return plate

    def receipt(self):
        rows=[]
        for i,(c,m,row) in enumerate(zip(self.cues,self.measures,self.plan['takes']),1):
            if m['frames']!=row['frames'] or (c['animate'] and not m['changed']):
                raise ValueError(f'第 {i} 镜缺帧或创作未生效，请核对。')
            digest=m['hash'].hexdigest()
            if self.previous.get('mode')=='author' and self.only and self.only!=i:
                if digest!=self.previous['shots'][i-1]['plate_sha']:
                    raise ValueError('未指定镜头发生变化，已停止导出。')
            rows.append(dict(c,changed=m['changed'],frames=m['frames'],plate_sha=digest))
        if self.requires_change and self.previous.get('mode')=='author':
            prior=self.previous['shots']
            if all(r['plate_sha']==p['plate_sha'] for r,p in zip(rows,prior)) and len(rows)==len(prior):
                raise ValueError('画面和原动效相同，请按素材重新设计。')
        return dict(mode='author',cut_id=self.cut_id,source_sha=self.digest,shots=rows)

