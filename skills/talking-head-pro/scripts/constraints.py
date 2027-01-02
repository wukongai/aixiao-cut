"""Reusable counted sets, available slots, allocations and repeated lists over adjacent utterances."""
import re
from relations import N,integer,position,terms
def capture(pattern,t):
    m=re.search(pattern,t)
    if not m:return None
    try:return (integer(m[1]),position(t,m.end()))
    except ValueError:return None
def count_graphs(rows,figs):
    bag=None;slot=None;pair=None;listening=[];window=''
    for j,b in enumerate(rows):
        t=b['text'];key=b['id'];proof=b.get('request')=='证据待核'
        window=(window+t)[-420:]
        if proof:pair=slot=bag=None;listening=[];continue
        def put(kind,**kw):
            if key not in figs:figs[key]=dict(kind=kind,**kw)
        unit=capture(r'(?<!第)('+N+')(?:枚|个|颗)(?:筹码|金币|硬币|代币|糖果|糖豆|棋子|弹珠)',t)
        if unit and 1<unit[0]<=12 and re.search('拿走|一共|总共|袋子|只有',t):
            bag=(j,unit[0],key)
            if re.search('拿走|全部|都给',t) and re.search('没有|没有拿|拿走全部|都给',t):
                put('allocation',total=unit[0],parts=[unit[0],0,0],at=unit[1])
        elif bag and j-bag[0]<=5:
            split=capture('(?:一边|各自|每人|每边|双方各)(?:分|拿|有|得到)?('+N+')(?:个|枚|颗)',t)
            spare=capture('(?:剩下|余下|还剩)(?:了)?('+N+')(?:个|枚|颗)',t)
            if split and spare and (2*split[0]+spare[0])==bag[1]:
                put('allocation',total=bag[1],parts=[split[0],split[0],spare[0]],at=split[1],source=bag[2])
        count=capture('('+N+')(?:支球队|个人|支队伍|位选手|个点|位同学)',t)
        if count and 3<=count[0]<=20 and re.search('两两|每两|互相|每一对|每对',t):pair=(j,count[0],key,0)
        if pair and j-pair[0]<=7:
            size=pair[1];k=pair[3];mark=capture('(?<!第)('+N+')个(?:对手)?',t)
            if mark and mark[0]==size-k-1 and not re.search('吗|多少|如果',t):
                put('matrix',n=size,total=size*(size-1)//2,stage=k+1,at=mark[1],source=pair[2])
                pair=(*pair[:3],k+1)
            if key in figs and figs[key]['kind']=='matrix' and 'stage' not in figs[key]:figs[key]['source']=pair[2]
        draw=capture('('+N+')(?:张纸|个签位|个位置|张卡片)',t)
        if draw and re.search('抽签|抽取|签位|对阵',window[-100:]) and draw[0] in (4,8,16,32):
            slot=(j,draw[0],key);put('slots',n=slot[1],state='setup',at=draw[1])
        elif slot and j-slot[0]<=8:
            n=slot[1];state=None;at=None
            if re.search('放在最上面|第一个位置|放在第一',t):state='seed';at=t.find('放在')+2
            free=capture('剩下('+N+')个位置',t)
            if free and free[0]==n-1:state='free';at=free[1]
            other=capture('('+N+')个位置',t)
            if other and other[0]*2==n and re.search('另一半|另.{1,3}半边|不同半区',t):state='opposite';at=other[1]
            if re.search('紧挨.{0,12}(不合适|不行|去掉|不能)',t):state='exclude';at=t.find('紧挨')+2
            if state:put('slots',n=n,state=state,at=max(0,at),source=slot[2])
        if listening and (j-listening[-1][0]>1 or listening[-1][1]!=b['chapter']):listening=[]
        # Follow numbered parallel clauses over cuts. The render never sees future items.
        anchors=[(integer(m[1]),m[2],position(t,m.end())) for m in re.finditer('第([一二三四五六])(?:回|次|张|个|步)(?:上面|要|只)?(?:写着|看见|放着|看到|关注|是)([^，。？、！]{1,7})(?=[，。？！、])',t)]
        if anchors:
            if anchors[0][0]==1:listening=[]
            if anchors[0][0]==len(listening)+1 and all(a[0]==i+len(listening)+1 for i,a in enumerate(anchors)):
                before=len(listening)
                for _,item,at in anchors:listening.append((j,b['chapter'],key,item,at))
                if len(listening)>=2 and before<5:
                    put('process',items=[p[3] for p in listening],offsets=[0 if p[2]!=key else p[4] for p in listening],source=listening[0][2])
