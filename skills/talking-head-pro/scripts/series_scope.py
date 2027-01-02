"""Localise absence to the measurement it qualifies, regardless of line wrapping."""
import re
from director import norm
from relations import N,position
from structures import UN,safe_num
PERIOD=r'(?:第)?('+N+r')(季度|小时|天|月|年|周|日)'
BREAKS=r'[，、；：。!?！？,;:\s]*'
VAL=r'(?:[\u4e00-\u9fff]{0,5}?)?('+N+r')('+UN+r')'
ABSENT=r'(?:没有记录|没记录|没有数据|未记录|未测量|无读数|没测|无数据|缺失|缺测|漏记|空缺|未采集|没采集|未统计)'
def metric_conflict(text):
    values=set()
    for s in re.split(PERIOD,text)[3::3]:
        body=re.sub('^'+BREAKS,'',s)
        m=re.match(VAL,body)
        if not m:continue
        v=re.sub(r'^(?:当时|又|也|就|还|共计|总共|其中|数值|记录了?|读数|测得|测到|看到|一共|有|为|是)+|(?:为|是|达到|共有|记录了?|有|了|共)+$','',body[:m.start(1)])
        if v:values.add(v)
    return len(values)>1

def series(text):
    points=list(re.finditer(PERIOD,text))
    if not 3<=len(points)<=9:return
    measured=[];missing=[];period=None;last=-1;metrics=set()
    for i,p in enumerate(points):
        body=text[p.end():points[i+1].start() if i+1<len(points) else len(text)]
        tick=safe_num(p[1])
        if tick is None or tick<=last or period and p[2]!=period:return
        last=tick;period=p[2]
        body=re.sub('^'+BREAKS,'',body)
        if re.match(r'(?:(?:数据|当时|仪器|读数|这次|当天|中间|则|又|却|也|的){0,2})'+ABSENT,body):
            if re.search(N+'(?:'+UN+')',body):return
            missing.append(tick);continue
        v=re.match(VAL,body)
        if not v or re.search('未|不|约|没|超|低于|多于|至少|不足|差|减|增加|负|到过|近|点|零下|小于|为止',v[0]) or re.search('[0-9.]|[点至到每万亿/／]',body[v.end():v.end()+1]):return
        label=re.sub(r'^(?:当时|又|也|就|还|共计|总共|其中|数值|记录了?|读数|测得|测到|看到|一共|有|为|是)+|(?:为|是|达到|共有|记录了?|有|了|共)+$','',body[:v.start(1)])
        if label:metrics.add(label)
        if len(metrics)>1:return
        val=safe_num(v[1])
        if val is None:return
        offset=len(norm(text[:p.end()]))+len(norm(v[0]))-1
        measured.append(dict(name=p[0],tick=tick,period=period,value=val,unit=v[2],at=offset))
    if len(measured)<2 or len(measured)>6 or len({q['unit'] for q in measured})!=1:return
    if len(measured)<3 and not missing:return
    return dict(kind='trend',readings=measured,unit=measured[0]['unit'],missing_ticks=missing,scope='假设' if re.search('假设|假如|设想|如果|比如',text) else '原稿')
def clusters(rows,figures):
    from source import fingerprint
    occupied=set()
    for i,row in enumerate(rows):
        if i in occupied or not re.search(PERIOD,row['text']):continue
        for j in range(min(len(rows),i+6),i,-1):
            group=rows[i:j]
            if any(r['chapter']!=row['chapter'] or r.get('request')=='证据待核' or not re.search(PERIOD,r['text']) for r in group):continue
            t=''.join(r['text'] for r in group);chart=series(t)
            if not chart:continue
            if len(group)==1 and not chart['missing_ticks'] and figures.get(row['id'],{}).get('kind')=='trend':break
            ids=[r['id'] for r in group]
            for k,r in enumerate(group):
                begin=r['offset']-row['offset'];stop=r['end']-row['offset']
                hits=[z['at']-begin if begin<=z['at']<stop else None for z in chart['readings']]
                held=sum(z['at']<begin for z in chart['readings'])
                fig=dict(chart,chain=ids[:k+1],held=held,cues=hits)
                fig['formula_hash']=fingerprint([norm(t),fig])
                figures[r['id']]=fig;occupied.add(i+k)
            break
