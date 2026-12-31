"""Shared cut decisions for footage, voice and text, in seconds."""
def cuts(duration,quiet,keep=.2,protected=()):
    omit=[]
    for a,b in quiet:
        a+=keep;b-=keep
        if b<=a+.09:continue
        spans=[(a,b)]
        for l,r in protected:
            spans=[p for u,v in spans for p in ((u,min(v,l)),(max(u,r),v)) if p[1]-p[0]>.11]
        omit+=spans
    t=0.;total=0.;out=[]
    for l,r in omit+[(duration,duration)]:
        if l>t:
            out.append([t,l,total,total+l-t])
            total+=l-t
        t=max(t,min(duration,r))
    if not out or total<.55:raise ValueError('没有可保留的有效画面')
    return out

def map_time(t,edl,inverse=False):
    for x in edl:
        a,b,c,d=x[2:]+x[:2] if inverse else x
        if t<=b:return c+max(0,t-a)
    return edl[-1][1 if inverse else 3]

def retime(lines,edl):
    result=[]
    for start,end,txt in lines:
        a,b=map_time(start,edl),map_time(end,edl)
        if b-a<.045:continue
        result.append([round(a,3),round(b,3),txt])
    if not result:raise ValueError('没有可读字幕')
    return result
