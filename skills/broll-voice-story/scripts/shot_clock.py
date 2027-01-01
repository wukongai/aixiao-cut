"""The model owns the edit. Bind its source decisions to the current take."""
import math

def frame(sec, speed):
    if type(sec) not in (int,float) or not math.isfinite(sec) or sec < 0:
        raise ValueError('时间点应为原声中非负的秒数')
    return round(sec * 30 / speed)

def bind(board, sha):
    if 'sequence' not in board and 'ends' not in board:
        return
    if not sha or board.get('voice_sha256') != sha:
        raise ValueError('请用这次配音重新核对分镜和字幕，不能沿用另一条录音的时间点')

def stops(board, cuts, speed):
    if 'ends' not in board:
        return None
    ends = board['ends']
    if not isinstance(ends,list) or len(ends) != len(cuts)-1:
        raise ValueError('请逐句核对字幕的消失时间')
    out = [frame(t,speed) for t in ends]
    if any(not a+5 <= e <= b for a,e,b in zip(cuts,out,cuts[1:])):
        raise ValueError('字幕消失时间应在本句内，不能覆盖下一句')
    return out

def layout(board, cuts, total, speed, capacity):
    seq = board.get('sequence')
    if 'sequence' not in board:
        # Without model decisions, cut on speech changes, never on a periodic clock.
        cap = min(capacity,len(board.get('visuals') or cuts),160)
        starts = [0]
        for t in cuts[1:-1]:
            if t-starts[-1] >= 18 and total-t >= 18:
                starts.append(t)
        if 0 < cap < len(starts):
            # Remove the least separated join, retaining long holds and pauses.
            while len(starts)>cap:
                i=min(range(1,len(starts)),key=lambda i:(starts+[total])[i+1]-starts[i-1])
                starts.pop(i)
        return starts+[total]
    if not isinstance(seq,list) or not 1<=len(seq)<=160 or not all(isinstance(r,dict) for r in seq):
        raise ValueError('分镜需有 1 至 160 个镜头')
    edges = [frame(r.get('at'),speed) for r in seq]+[total]
    if edges[0] or any(b-a<2 for a,b in zip(edges,edges[1:])):
        raise ValueError('从零开始，切点须递增且落在当前配音内')
    return edges

def select(seq, rows, edges):
    chosen=[];seen=set()
    for i, cue in enumerate(seq):
        refs = [r for r in rows if r['id']==cue.get('id')]
        if len(refs)!=1 or refs[0]['id'] in seen:
            raise ValueError('每个镜头需对应当前素材清单中不同的文件')
        why=cue.get('why')
        if not isinstance(why,str) or not why.strip():
            raise ValueError('请说明该镜头在本句中的作用')
        fade=cue.get('dissolve',0)
        if type(fade)!=int or not 0<=fade<=24 or fade%2 or (not i and fade):
            raise ValueError('首镜直接起画，其他叠化为 0 至 24 的偶数帧')
        mods={k:cue[k] for k in ('start','x','zoom','drift','push','velocity') if k in cue}
        if set(cue)-mods.keys()-{'id','at','dissolve','why'}:
            raise ValueError('分镜只接受当前素材 ID、构图、切点和理由，不接受路径或代码')
        if any(type(x) not in (float,int) or not math.isfinite(x) for x in mods.values()):
            raise ValueError('无效的取景参数')
        chosen.append(dict(refs[0],hint=why,dissolve=fade,**mods))
        seen.add(refs[0]['id'])
    windows(chosen, edges)
    return chosen

def windows(shots, edges):
    fades=[r['dissolve'] for r in shots]+[0]
    if len(fades)!=len(edges):
        raise ValueError('镜头和时间段数量不符')
    ret=[]
    for a,b,u,v in zip(edges,edges[1:],fades,fades[1:]):
        if b-a < (u+v)//2:
            raise ValueError('相邻叠化发生重叠，请缩短过渡或重排切点')
        ret.append((a-u//2,b-a+(u+v)//2,u,v))
    return ret

if __name__=='__main__':
    import json
    seq=[dict(id=str(i),at=t,why='动作',dissolve=4 if i else 0) for i,t in enumerate([0,.8,5])]
    edges=layout(dict(sequence=seq),[0,180],180,1,3)
    assert edges==[0,24,150,180]
    assert windows(select(seq,[dict(id=str(i)) for i in range(3)],edges),edges)[1]==(22,130,4,4)
    assert stops({'ends':[.5,5]},[0,24,180],1)==[15,150]
    try:
        bind({'sequence':seq,'voice_sha256':'first'},'second')
    except ValueError:
        print(json.dumps({'passed':True,'isolated':True}))
    else:
        raise AssertionError('stale narration')
