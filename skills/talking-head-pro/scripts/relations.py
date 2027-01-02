"""Infer typed relationships from spoken clauses. No cue IDs, chapter names or episode data."""
import re,itertools,collections,copy
from source import fingerprint
from director import norm
DIG='零〇一二三四五六七八九十百千两0-9'
N='['+DIG+']{1,6}'
UNITS='公斤|千克|分钟|小时|公里|毫升|厘米|人次|毫秒|千米|万元|千瓦时|千瓦|台|场|次|吨|瓶|辆|米|元|克|秒|件|枚|张|套|人|分'
def uncertain(t):
    # A spoken decimal is not a time of day. Only explicit clock minutes can override this.
    return any(not t[m.end():].startswith('分') or t[m.end():].startswith(('分钟','分之')) for m in re.finditer(N+'点'+N,t))
def clipped(t,end):
    return t[end:].startswith(('每','/','／','瓦','时','克','升','秒','米','元','度','万','亿','个百分点','百分比','百分点'))
def integer(s):
    if not s:raise ValueError('缺读数')
    if s.isascii() and s.isdigit():return int(s)
    digits='零一二三四五六七八九'
    s=s.replace('两','二').replace('〇','零')
    if all(c in digits for c in s):return int(''.join(str(digits.index(c)) for c in s))
    total=0;v=0;last=10000
    for c in s:
        if c in digits:v=digits.index(c);continue
        m={'十':10,'百':100,'千':1000}.get(c)
        if not m or m>=last:raise ValueError('数值不明')
        total+=(v or 1)*m;last=m;v=0
    return total+v
def terms(s):
    if uncertain(s):return []
    res=[]
    for x in re.finditer('('+N+'?)('+UNITS+')',s):
        if clipped(s,x.end()):return []
        if x.end()<len(s) and s[x.end():x.end()+1] in ('之','钟','里','之','队','个','家'):continue
        if re.search('第|负|至少|不超过|约|几十|少于|多于|减|[-.0-9]',s[max(0,x.start()-3):x.start()]):continue
        try:value=integer(x[1])
        except ValueError:continue
        res.append(dict(value=value,unit=x[2],start=x.start(),end=x.end(),label=x[0]))
    return res
def position(t,idx):
    return max(0,len(norm(t[:idx]))-1)
def headline(b):
    t=b['text'];parts=[x for x in re.split('[，。？！、；]',t) if 3<=len(x)<=12]
    good=[x for x in parts if not re.match('(?:咱们|然后|比如|因为|那你|其实|你看|这里|你说|你们|这个时候|所以|可是|如果|那就|这一次|那当然|另外|现在|这时候|这一点|只要|这么|时候|只好|要是|还有|假如|到了|天哪|那边|一个|从这|这个|这回|没有|等到|你把|那边|多少|要不要)',x)]
    return max(good,key=lambda z:len(z)+6*bool(re.search('为什么|究竟|怎么|多少|区别|改变|机会|结果|重要|看见|关键|决定|开始|只剩',z)),default='')
def table(entities,results,rules):
    rows={k:dict(name=k,gp=0,points=0,gf=0,ga=0,diff=0) for k in entities}
    for a,b,i,j in results.values():
        for x,g,h in [(a,i,j),(b,j,i)]:
            obj=rows[x];obj['gp']+=1;obj['points']+=rules['win'] if g>h else rules['draw'] if g==h else rules['lose']
            obj['gf']+=g;obj['ga']+=h;obj['diff']+=g-h
    key=lambda v:(v['points'],v['diff'],v['gf'])
    order=sorted(rows.values(),key=key,reverse=True)
    for i,v in enumerate(order):
        v['rank']=1+sum(key(x)>key(v) for x in order)
        v['tie']=sum(key(x)==key(v) for x in order)>1
    return order
def parse_score(t):
    pattern=r'([A-Za-z\u4e00-\u9fff]{1,7}队)('+N+')比('+N+')(战平|战胜|击败|不敌|负于|打平|追平|击退)([A-Za-z\u4e00-\u9fff]{1,5}队)'
    for m in re.finditer(pattern,t):
        first=re.sub(r'^(?:(?:如果|假如|假设|倘若|同时|最后|要是|当时|再让|另外|换成|则是|改成|以及|真实的|这次|让|由|而|但|和))+','',m[1])
        try:i,j=map(integer,(m[2],m[3]))
        except ValueError:continue
        if first==m[5] or len(first)>6:continue
        verb=m[4]
        if ('平' in verb and i!=j) or (verb in ('战胜','击败','击退') and i<=j) or (verb in ('不敌','负于') and i>=j):raise ValueError('比分与表述冲突 '+m[0])
        yield dict(a=first,b=m[5],x=i,y=j,at=position(t,m.end()),raw=m[0])
def rules_for(script):
    win=re.search(r'(?:赢|胜)(?:一场|球)?(?:积|得|拿)('+N+')分',script)
    draw=re.search(r'(?:打平|平局|和局)(?:各|各自|双方)?(?:拿|得|积)('+N+')分',script)
    lose=re.search(r'(?:输|负)(?:了|一场)?(?:就|得|拿|积)?(没有|没|不得|不计|'+N+')分',script)
    adv=re.search('前('+N+')名(?:出线|晋级|通过)',script)
    if not(win and draw and lose and adv):return None
    if not re.search('先比净胜球.{0,45}(?:进球|谁进的球)',script):return None
    if re.search(r'(?:优先|先看|先比)(相互|胜负关系|交手)|扣掉\\d+分',script):return None
    return dict(win=integer(win[1]),draw=integer(draw[1]),lose=0 if lose[1] in ('没有','没','不得','不计') else integer(lose[1]),cut=integer(adv[1]))
def model_league(rows):
    """Alternate histories start from the immutable results, regardless of preceding speculation."""
    script=''.join(b['text'] for b in rows);rules=rules_for(script)
    games=[list(parse_score(b['text'])) for b in rows]
    names=list(dict.fromkeys(x for gs in games for g in gs for x in [g['a'],g['b']]))
    if not names:return {},[]
    if len(names)>6 or not rules or not 1<=rules['cut']<len(names):return {},[dict(reason='计分或并列规则不完整，禁用名次推算',teams=names)]
    base={};figures={};notices=[];last=None;completed=len(names)*(len(names)-1)//2
    for j,(b,gs) in enumerate(zip(rows,games)):
        t=b['text']
        if not gs:
            if last and j-last[0]<=3 and not re.search('假如|假设|如果|要是|觉得|可能|据说',t) and (len(re.findall('净胜球|进球数|积分|得分|分数|小组第',t))>=2 or len(re.findall(N+'分[，。]',t))>=2):
                state=last[1];m=next((x for x in ('进球数','净胜球','积分') if x in t),'积分')
                figures[b['id']]=dict(kind='ledger',events=[],previous=state['events'][-1]['after'],hypothesis=state['hypothesis'],rules=rules,focus=m,source=state['cue'],cue=b['id'])
            continue
        speculative=bool(re.search('假如|假设|如果|倘若|要是|改成|设想',t))
        work=base.copy();events=[];valid=True;new=set()
        for g in gs:
            a,b2=g['a'],g['b'];k=tuple(sorted((a,b2)))
            prior=table(names,work,rules)
            if k in new or (k in work and not speculative) or (k not in work and speculative):
                notices.append(dict(cue=b['id'],reason='场次范围不明，不覆盖赛果'));valid=False;break
            work[k]=(a,b2,g['x'],g['y']);new.add(k)
            events.append(dict(**g,after=table(names,work,rules),complete=len(work)==completed,before=prior))
        if not valid:continue
        out=dict(kind='ledger',events=events,previous=events[0]['before'],hypothesis=speculative,rules=rules,focus='积分',cue=b['id'],base_hash=fingerprint(sorted(base.values())),source=None)
        if not speculative:base=work
        figures[b['id']]=out;last=(j,out)
    return figures,notices
def bracket(t,vals):
    if not 3<=len(vals)<=7 or any(x['unit']!='场' for x in vals):return
    v=[x['value'] for x in vals]
    count=len(v)-1 if sum(v[:-1])==v[-1] else len(v)
    v=v[:count]
    if v[-1]!=1 or v[0]>16 or len(v)<3 or any(a!=2*b for a,b in zip(v,v[1:])):return
    return dict(kind='bracket',nodes=v,offsets=[position(t,x['end']) for x in vals[:count]])
def reading(t,v):
    return dict(value=v['value'],unit=v['unit'],label=v['label'],at=position(t,v['end']))
def clamped_time(s):
    # Spoken hours are intentionally displayed on the same twelve-hour dial.
    m=re.fullmatch('('+N+')点(半|整|'+N+'分?)?',s)
    if not m:return
    v=integer(m[1]);mn=m[2];y=30 if mn=='半' else 0 if mn in (None,'整') else integer(mn.rstrip('分'))
    if v>=24 or y>=60:return
    return v*60+y
def timing(t):
    if uncertain(t):return
    times=[]
    for hit in re.finditer('('+N+'点(?:半|整|'+N+'分?)?)',t):
        try:v=clamped_time(hit[0])
        except ValueError:continue
        if v is None or hit[0]=='一点' and not re.search('下午|上午|凌晨|晚上|早上',t):continue
        if times and times[-1]['value']==v:continue
        times.append(dict(value=v,at=position(t,hit.end()),word=hit[0]))
    if not 2<=len(times)<=5 or any(a['value']>=b['value'] for a,b in zip(times,times[1:])):return
    return dict(kind='clockline',times=times)
def design(d):
    rows=[dict(b,text='',request='证据待核') if uncertain(b['text']) else b for b in d['beats']]
    figs,notes=model_league(rows)
    notes.extend(dict(cue=b['id'],reason='小数与时刻需要区分，保留原话') for b in d['beats'] if uncertain(b['text']))
    past='';nplayers=None
    for b in rows:
        key=b['id'];t=b['text'];context=past[-250:]+t;past+=t
        for m in re.finditer('('+N+')支球队',t):
            val=integer(m[1])
            if 3<=val<=32:nplayers=val
        if b.get('request')=='证据待核':figs.pop(key,None);continue
        if key in figs:continue
        vals=terms(t)
        if nplayers and re.search('两支球队|两两|每两|每对|各踢一次|每支都要踢|除以二',context):
            k=nplayers*(nplayers-1)//2
            found=next((m for m in vals if m['unit']=='场' and m['value']==k and k<=190),None)
            if found:figs[key]=dict(kind='matrix',n=nplayers,total=k,at=position(t,found['end']));continue
        if re.search('淘汰|赢.{0,8}留下',context):
            tree=bracket(t,vals)
            if tree:figs[key]=tree;continue
        axis=timing(t)
        if axis:figs[key]=axis;continue
        if re.search('(?<![零一二三四五六七八九十])(?:零|一|二|三|四|五|六|七|八|九|十|\\d+)分之|(?:\\d+\\.\\d+|零下|百分之|负数|每分钟)',t):continue
        if re.search('球队|运动队|小组|队伍',context):
            g=re.search('('+N+')个小组.{0,6}每组(?:有)?('+N+')支',t)
            if g and nplayers and integer(g[1])*integer(g[2])==nplayers and 1<integer(g[1])<=6:
                figs[key]=dict(kind='groups',groups=integer(g[1]),each=integer(g[2]),at=position(t,g.end()));continue
        if len(vals)<2 and re.search('第一步|首先|先把|从|先将|先用|先加|先放',t) and re.search('接着|再|然后|最后|依次',t):
            items=[x for x in re.split('[，。；]',t) if 2<=len(x)<=10 and re.search('^(?:先|再|接着|然后|最后|从)',x)]
            if 2<=len(items)<=4:
                figs[key]=dict(kind='process',items=items,offsets=[position(t,t.index(x)+1) for x in items]);continue
        if len(vals)>=2 and len({v['unit'] for v in vals})==1 and vals[0]['unit'] not in ('分','人','张') and max(v['value'] for v in vals)>1 and not re.search('没[有输赢]|也没|不曾|两场都|至少|不到|既没|可能|假设|假如|如果|要是|之[一二三四]',t):
            # Require a comparison, a total or an enumerated count. Never turn ordinal mentions into magnitudes.
            if re.search('比|从|到|加|一共|方案|需要|变成|分别|相差|总|合计|原来|现在|一下|两次',t) and not re.search('半个|多于|几|负|\\d[.~-]|最多|不满|加起来.*不',t):
                vals=vals[:4];figs[key]=dict(kind='scale',readings=[reading(t,v) for v in vals]);continue
    from capacity_story import extend
    extend(rows,figs)
    from constraints import count_graphs
    count_graphs(rows,figs)
    import structures
    structures.extend(rows,figs)
    return dict(schema=1,input=d['script_hash'],figures=figs,review=notes)
