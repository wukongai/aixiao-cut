"""Calculate synchronous rounds and limited parallel resources. All times in minutes."""
import re,math
from relations import integer,position,N,clamped_time,timing
def schedule(rounds,lanes,start,length,gap=0):
    if not rounds or not 1<=lanes<=8 or not 1<=length<=240 or not 0<=gap<=180 or any(n<=0 or n>64 for n in rounds):raise ValueError('资源或周期不合法')
    events=[];t=start
    for r,count in enumerate(rounds):
        if r and gap:
            events.append(dict(stage=r,kind='wait',lane=-1,start=t,end=t+gap));t+=gap
        for n in range(count):
            a=t+n//lanes*length
            events.append(dict(stage=r,kind='work',lane=n%lanes,start=a,end=a+length))
        t+=math.ceil(count/lanes)*length
    return dict(lanes=lanes,start=start,finish=t,length=length,gap=gap,events=events,rounds=rounds)
def progress(s):
    return [(m,clamped_time(m[0])) for m in re.finditer(N+'点(?:整|半)?',s)]
def extend(rows,figs):
    units=None;rounds=None;length=None;lanes=None;start=None;gap=0;prev=[];activated=None;clock=0;last=None;until=0
    for j,r in enumerate(rows):
        t=r['text'];key=r['id'];context=''.join(prev[-2:])+t;prev.append(t)
        if r.get('request')=='证据待核':continue
        m=re.search('剩下的?('+N+')支球队.{0,12}淘汰',t)
        if m:
            units=integer(m[1])
            if units in (4,8,16,32):rounds=[units//2**i for i in range(1,units.bit_length())]
        size=re.search('('+N+')(?:块|个|条|台)(?:球场|场地|生产线|机器|窗口|车道|工位|设备)',t)
        if size and 1<integer(size[1])<=4:lanes=integer(size[1])
        length_match=re.search('每(?:一)?(?:场|轮|件|批|班|次|个任务).{0,24}?(半个?小时|'+N+'分钟)',context)
        if length_match:length=30 if '半' in length_match[1] else integer(length_match[1].removesuffix('分钟'))
        if length and re.search('至少.{0,12}(?:休息|隔).{0,9}(?:半个?小时|'+N+'分钟)',t):
            x=re.search('半个?小时|('+N+')分钟',t);gap=30 if '半' in x[0] else integer(x[1])
        if not (rounds and length and lanes):continue
        if not start and re.search('第一.{0,4}场地|同时开工|第一.{0,4}工位',t) and re.search('下午|上午',t):
            times=progress(t)
            if times and times[0][1] is not None:
                clock=720 if '下午' in t and times[0][1]<720 else 0
                start=times[0][1]+clock;activated=j;until=start
        if not start or j-activated>32 or re.search('提前|错开|如果|改规则|提早|加场|取消',t):continue
        flow=schedule(rounds,lanes,start,length,gap)
        times=[(m,v+clock) for m,v in progress(t) if v is not None and start<=v+clock<=flow['finish']]
        if not times or key in figs and figs[key]['kind'] not in ('scale','clockline'):continue
        if len(times)<2 and not (re.search('结束|冠军|正好|空了|空出来',t) and j-activated<25):continue
        if any(i[1]>k[1] for i,k in zip(times,times[1:])):continue
        valid={e['start'] for e in flow['events']}|{e['end'] for e in flow['events']}
        if not all(v in valid for _,v in times):continue
        if gap and (not last or not last['gap']):until=start
        phase=max(until,times[0][1])
        figs[key]=dict(kind='schedule',plan=flow,previous=until,markers=[dict(at=position(t,m.end()),value=v) for m,v in times],base=activated)
        until=max(phase,times[-1][1]);last=flow
