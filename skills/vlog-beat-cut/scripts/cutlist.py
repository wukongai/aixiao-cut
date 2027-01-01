"""Beat budgets, original shot order, detail pickups and frame-accurate audio."""
import json, math, re
from pathlib import Path
import numpy as np
from scout import options
from vlog_route import TYPES

FPS=24

def note_map(notes,data):
    if not isinstance(notes,dict) or set(notes)-{x['name'] for x in data}:
        raise ValueError('请只标注当前实拍目录里的片段。')
    for row in data:
        entry=notes.get(row['name'],{})
        if isinstance(entry,dict) and set(entry)=={'actions'}:continue
        if not isinstance(entry,dict) or set(entry)-{'focus','label','moment','action','box','primary','hands_checked','view'}: raise ValueError('请检查素材标注。')
        if 'label' in entry and (not isinstance(entry['label'],str) or not 1<=len(entry['label'])<=12 or not entry['label'].isprintable()):raise ValueError('标签限一到十二个可显示字符。')
        if 'focus' in entry and (not isinstance(entry['focus'],list) or len(entry['focus'])!=2 or not all(0<=v<=1 for v in entry['focus'])): raise ValueError('主体坐标超出画面。')
        if not 0<=entry.get('moment',0)<=row['seconds']:raise ValueError('素材动作位置无效。')
    return notes





def frames(style,index,total,pace):
    music=style['audio']
    pattern=style['rhythm']['pattern']
    unit=FPS*60/music['bpm']
    if pace: pattern=[max(2,b+pace) for b in pattern]
    # Use absolute endpoints. Rounding each interval separately accumulates drift.
    b=sum(pattern[i%len(pattern)] for i in range(index))
    def end(beat):
        offset=music.get('measured_offsets_seconds',{}).get(str(beat),0.)
        return round(beat*unit+offset*FPS)
    return min(end(b+pattern[index%len(pattern)])-end(b),int(4.5*FPS))


def editlist(data,prefs,notes,legacy=False):
    style=TYPES[prefs['base']]
    count=len(data); pace=prefs['pace']
    code=prefs['base']
    # Only old projects restore the historical insert map. In a fresh cut the
    # footage budget is binding: shorter rolls end earlier, never double back.
    target={'A':12,'B':count,'C':8}[code] if legacy else count
    seconds=0; chosen=[]; occupied=[[] for _ in data]
    def add(num,n,pick,detail):
        nonlocal seconds
        info=data[num]
        note=notes.get(info['name'],{})
        dur=n/FPS
        occupied[num].append((pick['start'],pick['start']+dur))
        scene=prefs['shots'].get(str(len(chosen)+1),{})
        focus=note.get('focus',pick['focus'])
        label_text=note.get('label','')
        chosen.append({**pick,'file':num,'focus':focus,'frames':n,'at':seconds,'close':detail,
                'style':scene.get('look',code),'warm':scene.get('warm',prefs.get('warm',0)),'label':label_text,
                'accent':scene.get('accent',prefs.get('accent',''))})
        seconds+=n
    def candidate(num,k):
        info=data[num];n=frames(style,k,target,pace)
        valid=options(info,n/FPS,occupied[num],notes.get(info['name'],{}).get('moment'))
        return (n,valid[0]) if valid else (0,None)
    # Keep the first visual and last resolution. Additional inserts come from
    # unused, non-overlapping intervals. Stable action outranks filenames.
    for num in range(count-1):
        n,p=candidate(num,len(chosen))
        if not n:raise ValueError('找不到足够长的清晰稳段，建议替换或缩短单镜。'+data[num]['name'])
        add(num,n,p,False)
    for _ in range(target-count):
        candidates=[]
        for num in range(count-1):
            if num==chosen[-1]['file']:continue
            n,p=candidate(num,len(chosen))
            if n and len(occupied[num])<3:
                merit=p['score']+.16*p['detail']-.67*len(occupied[num])-.18*(num==0)
                if len(chosen)>1 and chosen[-2]['file']==num:merit-=.25
                candidates.append((merit,num,n,p))
        if not candidates:break
        _,num,n,p=max(candidates)
        add(num,n,p,True)
    n,p=candidate(count-1,len(chosen))
    if not n: raise ValueError('最后一段没有足够长的可用镜头。请换片或加快节奏。')
    add(count-1,n,p,False)
    # For repeated footage, place actions in source time order, even for inserts.
    for i in range(count):
        group=[s for s in chosen if s['file']==i]
        if len(group)>1 and any(b['start']<a['start'] for a,b in zip(group,group[1:])):
            ranked=sorted(group,key=lambda s:s['start'])
            # Re-score new intervals at their own beat lengths. No shared frames.
            spans=[];ordered=[]
            for scene,old in zip(group,ranked):
                length=scene['frames']/FPS
                aim=old['start']+old['frames']/(2*FPS)
                choices=options(data[i],length,spans,aim)
                choices=[x for x in choices if not spans or x['start']>spans[-1][1]]
                if not choices:break
                pick=choices[0]
                pick['focus']=notes.get(data[i]['name'],{}).get('focus',pick['focus'])
                spans.append((pick['start'],pick['start']+length))
                ordered.append(pick)
            if len(ordered)==len(group):
                for s,d in zip(group,ordered):s.update(d)
    for k,s in enumerate(chosen):
        if s['style']=='C' and k and (s['close'] or k<len(chosen)-1) and not s['label']:
            raise ValueError('种草标签需要先看过素材。请宿主核对画面补一条可见特征，或请用户提供真实卖点。缺少 '+data[s['file']]['name'])
    return chosen


if __name__=='__main__':
    assert [frames(TYPES[k],0,6,0) for k in 'ABC']==[30,64,48]
    print(json.dumps({'ok':True}))
