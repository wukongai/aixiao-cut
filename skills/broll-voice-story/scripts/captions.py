"""Text is immutable. Captions are grouped into breath-sized units and timed against the actual voice."""
from __future__ import annotations
import re
import numpy as np
from soundtrack import energy,HZ

def norm(s):
    return ''.join(re.findall(r'[\w\u4e00-\u9fff]',s)).casefold()
def boundary(phrase,aim,lo,hi):
    # Keep indexed nouns, common two-character verbs and quantifiers on the same line.
    from footage import LIB
    vocab={t for r in LIB for t in r['tags'].split() if len(t)>=2}
    vocab.update("有没有 真正 拉开 从来 不是 每天 苦活 变成 还在 时候 高手 早就 写进 省下 第一次 一段 一会儿 一道 两行 有几只 慢慢 我刚想 我把 收进 我一张 低着头 追上来 那天".split())
    def cost(i):
        left,right=phrase[:i],phrase[i:]
        penalty=0
        if right.startswith(('的','了','着','地','过','得','们','把','、')):penalty+=4
        if left.endswith(('很','更','最','把','在','一','两','、')):penalty+=3
        for w in vocab:
            if right.startswith(w):penalty-=1.6
            if left.endswith(w):penalty-=1.1
            if any(left.endswith(w[:j]) and right.startswith(w[j:]) for j in range(1,len(w))):penalty+=9
        if left in ('变成','成为','如果','即使','哪怕'):penalty-=8
        if right.startswith(('变成','成为','但是','却','而是','从','才能','去','就','已经','还在','需要','因为','所以')):penalty-=3.5
        if left.endswith('、'):penalty-=7
        return abs(i-aim)+penalty
    return min(range(lo,hi+1),key=cost)
def divide(phrase,n):
    chunks=[]
    while len(phrase)>n:
        aim=min(n-2,round(len(phrase)/max(2,(len(phrase)+n-1)//n)))
        k=boundary(phrase,aim,max(4,min(n-2,len(phrase)-n)),min(len(phrase)-4,n))
        chunks.append(phrase[:k].rstrip('、'))
        phrase=phrase[k:].lstrip('、')
    return chunks+[phrase]
def keyword(a,b):
    from footage import LIB
    tokens={w for r in LIB for w in r['tags'].split() if 2<=len(w)<=4 and w in a+b}
    if tokens:return max(sorted(tokens),key=lambda t:(int(t in b),len(t),(a+b).rfind(t)))
    t=(b or a).rstrip('的时候了的里去')
    return t[-2:] if len(t)>=2 else ''
def wording(text,board):
    chunks=board.get('captions')
    if chunks:
        items=[(i[0],i[1],i[2]) for i in chunks if isinstance(i,list) and len(i)==3]
        if len(items)!=len(chunks):raise ValueError('请核对字幕分组')
    else:
        items=[]
        phrases=[p.strip() for p in re.split(r'[，。？！；：,!?;:\n]+',text) if norm(p)]
        while phrases:
            phrase=phrases.pop(0)
            if phrases and (len(phrase)<=3 or (len(phrase)==4 and len(phrases[0])>=7)) and len(phrase)+len(phrases[0])<=13:
                a,b=phrase,phrases.pop(0)
                items.append((a,b,keyword(a,b)))
                continue
            for seg in divide(phrase,14):
                if len(seg)>9 or (len(seg)>7 and seg.startswith(('变成','成为','如果','即使','哪怕'))):
                    k=boundary(seg,len(seg)/2, max(2,len(seg)-8),min(8,len(seg)-3))
                    a,b=seg[:k].rstrip('、'),seg[k:].lstrip('、')
                else:a,b=seg,''
                hot=keyword(a,b)
                items.append((a,b,hot))
    if not norm(text) or norm(''.join(a+b for a,b,_ in items))!=norm(text):raise ValueError('字幕与原文不一致')
    if any(not norm(a+b) or max(len(a),len(b))>14 or (kw and kw not in a+b) for a,b,kw in items):
        raise ValueError('单行过长或关键词不在原文，请重分句')
    return items
def timing(items,x,marks,speed,total,*,end=None):
    t=len(x)/HZ; e=energy(x)
    if marks:
        a=list(marks)
        if len(a)!=len(items) or a[0]<0 or a[0]>.6 or a[-1]>=t:raise ValueError('语音锚点与新稿不一致')
        src='anchors'
    else:
        # Prefer quiet crossings close to expected syllable positions. Flag for host review.
        sizes=np.array([len(norm(a+b))for a,b,_ in items])
        estimates=t*np.cumsum(sizes)/sizes.sum()
        a=[0.]
        for z in estimates[:-1]:
            lo=max(int((a[-1]+.34)*100),int((z-.46)*100));hi=min(len(e)-5,int((z+.46)*100))
            if hi<=lo:raise ValueError('配音过短或分句过密')
            idx=np.arange(lo,hi)
            costs=np.convolve(e,np.ones(7)/7,'same')[idx]/e.max()+.057*(idx/100-z)**2
            a.append(float(idx[np.argmin(costs)])/100-.032)
        src='estimated'
    a.append(t)
    cuts=[max(0,min(total,round(k*30/speed)))for k in a]
    # End points in SRT and the compositor are exclusive. An explicit final hold
    # may extend all the way to the last visible frame. Keep legacy auto-fade.
    if end is not None and not 0<end<=total:raise ValueError('字幕尾点超出当前时间轴')
    cuts[-1]=end if end is not None else min(cuts[-1],total-1)
    if any(r-l<6 for l,r in zip(cuts,cuts[1:])):raise ValueError('字幕间隔太短，请复核时间锚点')
    return cuts,src
def srt_text(items,cuts,ends=None):
    def stamp(frame):
        h,ds=divmod(round(frame*1000/30),3600000)
        m,ds=divmod(ds,60000);s,ms=divmod(ds,1000)
        return f'{h:02d}:{m:02d}:{s:02d},{ms:03d}'
    return ''.join(f'{i+1}\n{stamp(cuts[i])} --> {stamp(ends[i] if ends else cuts[i+1])}\n'+
                   '\n'.join(v for v in (a,b) if v)+'\n\n'for i,(a,b,_) in enumerate(items))
def intent(items,marks,edges,board):
    hints=board.get('visuals')
    if hints:
        if any(not isinstance(h,str) or not h.strip() for h in hints):raise ValueError('镜头描述不能为空')
        return [hints[min(len(hints)-1,int((i+.5)*len(hints)/(len(edges)-1)))] for i in range(len(edges)-1)]
    res=[]
    for l,r in zip(edges,edges[1:]):
        hits=[(min(r,b)-max(l,a),s+t) for (s,t,_),a,b in zip(items,marks,marks[1:]) if min(r,b)>max(l,a)]
        res.append(chr(9).join(u for _,u in sorted(hits,reverse=True)) or ''.join(items[-1][:2]))
    return res

if __name__=="__main__":
    t=wording("天边泛白，太阳慢慢升起。",{})
    assert len(t)==2
    assert "00:01:01,000" in srt_text(t,[0,900,1830])
    print('{"ok":true}')
