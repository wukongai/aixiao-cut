"""Relations found across business, everyday life, culture and science. Literal numeric constraints only."""
import re
from relations import N,integer,position,UNITS,uncertain,clipped
from director import norm
from source import fingerprint
UN=UNITS+'|毫米|微米|纳米|厘米|升|毫克|伏特|安培|瓦特|赫兹|摄氏度|平方米|立方米|千瓦时|度|杯|块|棵|只|本|份|箱|张|束|页|颗|盏|袋|朵|组|款|部|双|盒|把|桶|根|盆|条|个|台'
UN='|'.join(sorted(set(UN.split('|')),key=lambda t:(-len(t),t)))
def safe_num(s):
    try:return integer(s)
    except ValueError:return None
def different_bases(t):
    if t.count('占')<2:return False
    who=re.findall(r'(?:^|[，。；、：])(?:其中|还有|另外|而)?([\u4e00-\u9fffA-Za-z0-9]{1,7}?)(?:占比|占了|占)',t)
    # Parallel samples (e.g. two shops' shares of online orders) cannot form one pie.
    repeated=('男生','女生','男性','女性','学生','顾客','订单','销售额','用户','患者','产量','销量','家庭','员工','收入','成本','参赛者','客户','居民')
    groups=[p[-2:] for p in who if len(p)>=4]
    return len(groups)!=len(set(groups)) or bool(re.search('分别在|各自|各占各|两种口径|不同分母|去年|今年|上月|本月|上年|本年|同比|环比|占[^，。；、]{1,8}的百分之',t)) or any(sum(x.endswith(s) and x!=s for x in who)>=2 for s in repeated)
REMAINDER=r'(?:剩下|余下|剩余|其余)(?:的)?(?:百分之('+N+r')|([0-9]{1,3})[%％])(?:留给|分给|用于|用来|交给|分配给|归到|是)([\u4e00-\u9fffA-Za-z]{1,7})'
def share(t):
    t=re.sub(r'\s+','，',t.strip())
    if different_bases(t):return
    if uncertain(t) or re.search(r'分别以|不同总体|口径不同|不能|不应|大约|可能|并非|不足|约为|假如|如果|至少|至多|不要|未必',t):return
    fields=[]
    for entry in re.finditer(r'(?:^|[，。；、：])(?:其中|还有|剩下的|另外|而)?([\u4e00-\u9fffA-Za-z]{1,7}?)(?:占比|占了|占)(?:百分之('+N+r')|([0-9]{1,3})[%％])',t):
        if re.match(r'[.点多余上下到至～\-万亿0-9]|左右|以上|以下',t[entry.end():]):return
        name=entry[1];value=safe_num(entry[2] or entry[3])
        if value is None or value>100 or re.search('不|约|仅|比上|不足|接近|同比|环比|增长|超过|不到',name):return
        fields.append(dict(name=name,value=value,at=position(t,entry.end())))
    if len(re.findall('占',t))!=len(fields):return
    rest=list(re.finditer(r'(?:^|[，。；、：])'+REMAINDER+r'(?=$|[，。；、：！？!?])',t))
    if rest:
        if len(rest)!=1 or not fields:return
        m=rest[0];name=m[3];value=safe_num(m[1] or m[2])
        if value is None or not 0<value<100 or fields[-1]['at']>=position(t,m.start(3)):return
        if re.search(r'不|并非|还没|或者|各自|以及|还是|除外|左右|以上|以下|约|分别|没有|未定|其他总体',name):return
        fields.append(dict(name=name,value=value,at=position(t,m.end(3))))
    if len(re.findall(r'百分之|[%％]',t))!=len(fields):return
    if not (2<=len(fields)<=5 and len(set(a['name'] for a in fields))==len(fields)):return
    if sum(a['value'] for a in fields)!=100:return
    return dict(kind='share',readings=fields,unit='%')
def trend(t):
    if uncertain(t):return
    from series_scope import metric_conflict
    if metric_conflict(t):return
    fields=[]
    for x in re.finditer('(?:第)?('+N+')(年|月|天|小时|季度)(?:的)?(?:产量|销量|读数|结果|温度|数量|人数)?(?:为|有|是|达到|记录|共|卖出|收了|产出|收到|用了)?('+N+'?)('+UN+')',t):
        if clipped(t,x.end()):return
        tick=safe_num(x[1]);v=safe_num(x[3])
        if tick is None or v is None:return
        fields.append(dict(name=('第' if x[0].startswith('第') else '')+x[1]+x[2],tick=tick,period=x[2],value=v,unit=x[4],at=position(t,x.end())))
    if not (3<=len(fields)<=6 and len(set((p['unit'],p['period']) for p in fields))==1):return
    if any(a['tick']>=b['tick'] for a,b in zip(fields,fields[1:])):return
    return dict(kind='trend',readings=fields,unit=fields[0]['unit'])
def network(t):
    paths=[];vertices=[]
    for m in re.finditer(r'(?:^|[，。；：、])(?:再|然后|接着|最后|同时|接下来)?([a-zA-Z\u4e00-\u9fff]{1,7}?)(?:再)?(?:把([^，。；]{1,6}?)|)(交给|传给|发给|送到|送给|流向|寄给|运到|转给|拨给|提供给|转到)([a-zA-Z\u4e00-\u9fff]{1,7})(?=$|[，。；：、])',t):
        a,z=m[1],m[4];caption=m[2] or m[3]
        if a==z or re.search('没|不能|不再|并非|不是|没有|先从|如果|并未',m[0]):return
        if any(len(v)>6 for v in (a,z,caption)):return
        vertices.extend([a,z]);paths.append(dict(a=a,b=z,label=caption,at=position(t,m.start(3))))
    vertices=list(dict.fromkeys(vertices))
    if not 2<=len(paths)<=5 or len(vertices)>5:return
    count=set()
    for k,v in enumerate(paths):
        if k and v['a'] not in count and v['b'] not in count:return
        count.update((v['a'],v['b']))
    return dict(kind='network',nodes=vertices,edges=paths,offsets=[e['at'] for e in paths])
def balance(t):
    if uncertain(t):return
    total=re.search('(?:共有|原来有|原本有|手里有|一共|总共|一共有|准备了|总额是|总预算是|原有)('+N+'?)('+UN+')',t)
    if not total or clipped(t,total.end()):return
    unit=total[2];amount=safe_num(total[1])
    if not amount or amount>999999:return
    changes=[dict(name='原有',value=amount,remain=amount,at=position(t,total.end()))];rest=amount
    subtract='(?:减去|扣掉|用掉|拿走|送走|借出|花掉|卖出|发出|拿出|用去|扣除|花了|用掉了|花去)'
    for step in re.finditer('('+subtract+')('+N+')'+unit,t):
        if clipped(t,step.end()):return
        if step.start()<total.end():continue
        v=safe_num(step[2])
        if v is None or rest<v:return
        rest-=v;changes.append(dict(name=step[1],value=v,remain=rest,at=position(t,step.end())))
    final=re.search('(?:剩下|还剩|余下|剩余)(?:了|下)?('+N+')'+unit,t)
    if not 2<=len(changes)<=5 or not final or clipped(t,final.end()):return
    if safe_num(final[1])!=rest:return
    return dict(kind='balance',unit=unit,readings=changes,final=position(t,final.end()),offsets=[z['at'] for z in changes]+[position(t,final.end())])
def extend(rows,figs):
    for b in rows:
        k=b['id'];t=b['text']
        if b.get('request')=='证据待核' or re.search('大约|不到|低于|并非|不占|没有|负数|减少了|以上|至少|至多|不到|可能|不一定|左右|多于|大概|估计|约为|超过|负|[0-9][.]|既不|没到|不超过|几乎|分别增加|小于',t):continue
        if k in figs and figs[k]['kind'] not in ('scale','process'):continue
        found=share(t) or trend(t) or balance(t) or network(t)
        if found:
            found['scope']='假设' if re.search('假如|假设|如果|设想|比如',t) else '原稿'
            found['formula_hash']=fingerprint([norm(t),found])
            figs[k]=found
    continuity(rows,figs)
    from series_scope import clusters
    clusters(rows,figs)
def continuity(rows,figs):
    """Keep one coordinate system across adjacent, explicit clauses, only after checking the whole."""
    import copy
    opening='(?:共有|原来有|原本有|手里有|一共|总共|一共有|准备了|总额是|总预算是|原有)'
    debit='(?:减去|扣掉|用掉|拿走|送走|借出|花掉|卖出|发出|拿出|用去|扣除|花了|用掉了|花去)'
    close='(?:剩下|还剩|余下|剩余)(?:了|下)?'
    account='(?:'+opening+'|'+debit+'|'+close+')'+N+'(?:'+UN+')'
    part='(?:其中|还有|另外|而)?[A-Za-z\u4e00-\u9fff]{1,7}?(?:占比|占了|占)(?:百分之'+N+'|[0-9]{1,3}[%％])|'+REMAINDER
    link=r'(?:再|然后|接着|最后|同时|接下来)?[A-Za-z\u4e00-\u9fff]{1,7}?(?:再)?(?:把[^，。；]{1,6}?)?(?:交给|传给|发给|送到|送给|流向|寄给|运到|转给|拨给|提供给|转到)[A-Za-z\u4e00-\u9fff]{1,7}'
    for parse,pattern in [(share,part),(balance,account),(network,link)]:
        start=0
        while start<len(rows):
            block=[];clauses=[];prefix=0
            for row in rows[start:start+6]:
                t=row['text']
                if row.get('chapter')!=rows[start].get('chapter') or row.get('request')=='证据待核':break
                prev=figs.get(row['id'],{})
                if prev.get('chain') or prev.get('kind') not in (None,parse.__name__,'scale','process'):break
                parts=[x for x in re.split('[，。；、]',t) if x]
                if not parts or uncertain(t) or re.search('大约|可能|如果|假设|不是|不再|未|不足|没有|或者|相反|大概|依然|超过|负|不到|低于|高于|约为|[？！]',t):break
                if parse==share and not block:
                    first=next((k for k,x in enumerate(parts) if re.fullmatch(pattern,x)),0)
                    intro=''.join(parts[:first])
                    if first and not re.search('占|[%％]|百分之|不同|各自|同比|环比|去年|今年|非|不|错',intro):
                        parts=parts[first:];prefix=len(norm(intro))
                if not all(re.fullmatch(pattern,x) for x in parts):break
                block.append(row);clauses.extend(parts)
            start+=max(1,len(block))
            if len(block)<2:continue
            t='，'.join(clauses)+'。';data=parse(t)
            if not data:continue
            if parse==balance and (not re.fullmatch(opening+N+data['unit'],clauses[0]) or not re.fullmatch(close+N+data['unit'],clauses[-1]) or not all(re.fullmatch(debit+N+data['unit'],a) for a in clauses[1:-1])):continue
            anchors=data.get('offsets') or [z['at'] for z in data['readings']]
            if len(anchors)!=len(clauses):continue
            if prefix:anchors=[k+prefix for k in anchors]
            chain=[v['id'] for v in block];digest=fingerprint([chain,norm(t),data]);left=0
            for r in block:
                stop=left+len(norm(r['text']))
                values=[k-left if left<=k<stop else None for k in anchors]
                spec=copy.deepcopy(data)
                spec.update(scope='原稿',chain=chain,formula_hash=digest,visible=sum(k<stop for k in anchors),held=sum(k<left for k in anchors),cues=values)
                figs[r['id']]=spec;left=stop

def unresolved_parts(rows):
    """A failed composition must never silently become an ordinary magnitude chart."""
    pending=set()
    for i,r in enumerate(rows):
        if not re.search(r'(?:剩下|余下|剩余|其余)(?:的)?(?:百分之|[0-9.]+[%％])',r['text']):continue
        if (r.get('figure') or {}).get('kind')=='share' and r.get('graphic')=='share':continue
        pending.add(i)
        for k in range(i-1,max(i-6,-1),-1):
            p=rows[k]
            if p['chapter']!=r['chapter'] or not re.search('占(?:比|了)?(?:百分之|[0-9.]+[%％])',p['text']):break
            if (p.get('figure') or {}).get('kind')=='share':break
            pending.add(k)
    return pending
def route(raw):
    """Expose checked intents separately from automatic and manual rendering operations."""
    from collections import Counter
    outcome=[]
    for r in raw:
        op=r['graphic'];t=r['text'];needs=[]
        if r.get('guard_reason'):needs.append(r['guard_reason'])
        if r.get('focus_unresolved'):needs.append('重点短语没有可靠原文锚点')
        if uncertain(t):needs.append('小数或时刻需要消歧')
        if different_bases(t):needs.append('百分比可能来自不同总体')
        for regex,cap in [('地理位置|经纬度|跨国|航线|行政区|地形图|(?:城市|国家|世界|中国|省份|本地|地理|路线|街道|卫星)地图|地图上.{0,9}(?:位置|标出|经线|北方|南方|区域|距离)','真实地图与地理叠加'),('剖开|拆解|剖面|内部构造|爆炸图','物件或内部结构'),('现场视频|现场画面|新闻联播|文件显示|公告显示|截图|财报|原始数据','可定位原件'),('热力图|桑基图|回归分析|双坐标|同比|环比','高级统计图'),('采访|对谈|画外音|一问一答|对着镜头','人物对戏'),('供给|产能|出杯|工位|排队','产能推演'),('身后.{0,6}(?:大字|浮现|弹出)|后面的大字|背后出现','前景遮挡')]:
            if re.search(regex,t) and not re.search(r'(?:无需|不要|并非|并不需要|不必|不是|没有)[^，。；]{0,7}(?:'+regex+r')',t):needs.append(cap)
        if r.get('request')=='证据待核' and op!='document':needs.append('原始证据')
        if op=='trend' and any(v['tick']-u['tick']!=1 for u,v in zip(r['figure']['readings'],r['figure']['readings'][1:])):needs.append('时点不连续，未插值')
        if op=='document':needs=[c for c in needs if c!='可定位原件']
        if op in ('talk','keyline') and re.search('占比|占百分之|%|减去|剩余|扣掉|逐年|同比|由此可见|导致|经过|流向|步骤|工序|递增|下降',t):needs.append('语义或数据未闭合')
        outcome.append(dict(id=r['id'],spoken=t,rendered=op,inputs=r['depends'],review=needs,
            basis=r['why'][0],origin='原始材料' if op=='document' else '三维自制' if (r.get('asset') or '').startswith('mesh-') else '情境素材' if r.get('asset') else '图形推演' if r.get('figure') else '口播编排'))
    return dict(summary=dict(Counter(k for r in outcome for k in r['review'])),cues=outcome)
