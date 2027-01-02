"""Content-led edit pass. Speech rhythm is measured only after the narration has been bound."""
import collections,re,math,statistics,copy
from source import fingerprint
from director import norm
from relations import design,headline,position,uncertain,terms
from blocking import enter
from scout import subjects
from structures import different_bases
def emotion(t,index,count):
    if index==0:return '悬念','先让讲述者把问题说给观众'
    if index>=count-2:return '收束','把最后一句交还给讲述者'
    checks=[
     ('共情','爸爸|妈妈|家人|想念|回家的|旅馆|合影|舍不得|还愿意|陪伴|遗憾|可惜|记忆|有点难过|心里|从很远','个人经历留出听话的时间'),
     ('紧张','最后一分钟|还剩|倒计时|最后一刻|来不及|赶不上|突然|倒数|哨响|着急|麻烦|只差|救命|最害怕|最紧张|冲向|意外|时间不够|差一点|剩下一个|紧张','时间压力和突发动作，缩短反应间隔'),
     ('转折','其实|居然|然而|但是|偏偏|却|反而|等等|问题出在|没想到|不一定|奇怪|完全不同|根本|换个|有意思|得回家|万万|翻盘','前后判断有变化，重音后换重心'),
     ('释放','终于|欢呼|庆祝|高兴|开心|奖杯|拿到|笑了|跑过去|解决了|太好了','让结果和现场气氛多停留'),
     ('悬念','为什么|有没有|猜|吗[？。]|怎么办|怎么|呢[？]|究竟|到底|？','问句优先保留目光接触'),
     ('推演','假如|如果|假设|条件|一共|需要|数量|加起来|减掉|除以|推算|因为|规则|安排|具体|至少','在语音锚点逐步展示因果或数字')]
    return next(((a,c) for a,b,c in checks if re.search(b,t)),('叙述','连贯讲述，保持当前话题和视线'))
def themes(doc):
    common=collections.Counter(w for r in doc['beats'] for w in set(r['terms']))
    used=set();result=[]
    for chap in doc['chapters']:
        rows=[r for r in doc['beats'] if r['chapter']==chap['id']]
        c=collections.Counter(w for r in rows for w in set(r['terms']) if 2<=len(w)<=7 and not re.fullmatch('这边|东西|问题|大家|两个|队伍|所有人|办法|那个|基本|收拾|球队|什么|情况|方面|人数|事情|名额|发现|其他人|地方|时间|下来|起来',w))
        candidates=[x for x in c if x not in used and not re.search('队$|^今天|^现在|^自己|^(?:比赛|上午|下午|那天|明天|当天|小时|分钟|办公室|回来|位置|战平|动作|战胜)$',x) and c[x]>1]
        if not candidates:candidates=list(c)
        best=max(sorted(candidates),key=lambda x:(c[x]+1)*((len(doc['beats'])+1)/(1+common[x]))**.42+min(4,len(x))**2*.83+int(x in rows[0]['text'])*3,default='')
        best=best or headline(rows[0]) or '继续'
        result.append(best);used.add(best)
    return result
def semantic(doc):
    g=design(doc);people=[[x['id'],*emotion(x['text'],i,len(doc['beats']))] for i,x in enumerate(doc['beats'])]
    return dict(**g,emotion=people,themes=themes(doc))
def choose_stock(t,items,when,last,counts):
    t=subjects(t)
    best=[]
    for x in items:
        if x.get('verified') or not x.get('approved') or x.get('role')=='场景背景':continue
        k=x['id'];age=when-last.get(k,-60)
        if age<7 or counts[k]>=5:continue
        from editorial import fit
        score=fit(t,x)
        if not score:continue
        quality,label=score
        value=quality+4*int('topic' not in x)+min(age/9,3)-counts[k]*1.9
        best.append((value,k,label))
    return max(best,default=(None,None,None))[1:]
def replace(r,op,words,host):
    r.update(graphic=op,words=words,host=host,asset=None,match=None,asset_in=0,tiles=[])
def arrange(doc,raw,items):
    sheets=copy.deepcopy(raw);rows=sheets['shots'];ideas=semantic(doc);labels={k:(m,v) for k,m,v in ideas['emotion']}
    sources={x['id']:x for x in items}
    taken=collections.Counter();seen={};last_group={};lastrec=-20;last_back=-6
    words_in_doc=collections.Counter(v for z in rows for v in set(z['terms']))
    for j,r in enumerate(rows):
        k,t=r['id'],r['text'];mood,why=labels[k];op=r['graphic'];fig=ideas['figures'].get(k)
        r.update(feeling=mood,chapter_word=ideas['themes'][r['chapter']-1],opening=j==0,closing=j==len(rows)-1,
                 tab=j>0 and r['chapter']!=rows[j-1]['chapter'],sports=False)  # retained legacy key, no global subject switch
        r['why']=[why]+r['why'];r['figure']=None
        if r.get('request')=='证据待核':
            if op!='document' and not any(x['cue']==k and x['purpose']=='证据' for x in sheets['missing']):raise ValueError('遗漏原件')
            continue
        selected,match=choose_stock(t,items,j,seen,taken)
        if different_bases(t):
            replace(r,'talk',[],'full');r['why'].insert(0,'涉及多个总体，不能拼成一张构成图')
        elif uncertain(t) or (not fig and op in ('bars','compute','instants','value') and len({a['unit'] for a in terms(t)})>1 and '点' not in t):
            replace(r,'talk',[],'full');r['why'].insert(0,'单位不同或小数与时刻有歧义，保留原话')
        elif fig:
            replace(r,fig['kind'],[],'small');r['figure']=fig
            if j and (rows[j-1].get('asset') or '').startswith('mesh-'):
                obj=sources[rows[j-1]['asset']];repeat=next((u for u in obj['keywords'] if u in t),None)
                if repeat:selected,match=obj['id'],repeat
            r['why'].insert(0,{'network':'找到方向明确的连续传递，沿原话逐条连边','balance':'初始量、各次扣减和结余已核算','trend':'同单位、顺序明确的读数按真实间距展开','share':'互异类别且总计为百分之百，逐项点亮','ledger':'读取明确赛果和计分条件，独立重算当前分支，按开口顺序更新名次','matrix':'两两配对且无重复，核对组合数再点亮连线','bracket':'数量逐轮减半，按原话建立淘汰树','groups':'按总量核对分组数，分流时保留对应位置','scale':'同单位数量，共用零点与比例尺','process':'把顺序动作逐个接起来','schedule':'并行工位与等待时间分开计算，检查前后依赖','clockline':'沿实际时刻推进，保留间隔','slots':'先固定一个位置，再区分相邻位置和半区约束','allocation':'总量等于两方所得与未发部分之和'}[fig['kind']])
            if fig.get('source'):r['depends']=list(dict.fromkeys([k,fig['source']]+r['depends']))
            if fig.get('chain'):
                r['depends']=list(dict.fromkeys(fig['chain']+r['depends']))
                r['why'].insert(0,'整组关系已核验，保留已讲过的部分，按本句补上新信息')
            if selected and sources[selected].get('generated') and fig['kind'] in ('process','schedule','balance','scale'):
                r['asset']=selected;r['match']=match;r['host']='off'
        elif op=='series':
            r['tiles']=[None]*len(r['words']);r['host']='small'
        elif op=='restore' and ((j-lastrec>=10 and len(r.get('highlights',[]))>=2) or (j-lastrec>=5 and re.search('回到|说回|还记得|一开始|最初',t))):
            lastrec=j;r['tiles']=[None]*len(r['words'])
        elif op in ('quote','bars','instants','compute','parallax','travel') or (op=='contrast' and all(s in t and re.search('左边|右边|一边|另一',s) for s in r['words'])):
            r.update(asset=None,match=None,asset_in=0)
        elif j and j!=len(rows)-1 and selected and (r['intent'] in ('context','chapter','quote','path','recall','pair') or mood in ('紧张','释放','共情') or sources[selected].get('generated') or not r.get('numbers')):
            replace(r,'cutaway',[],'small');r.update(asset=selected,match=match)
            r['why'].insert(0,'由原话中的“'+match+'”检索，依据主体与左右活动量决定裁切和留白')
        elif op=='value' and not any(re.search('(?:周|星期)'+re.escape(w[0]),t) for w in r['words']):
            r.update(asset=None,match=None,asset_in=0)
        elif op=='return' and r.get('origin') and j-lastrec>8 and re.search('还记得|回到|说回|一开始|最初|重新',t):
            lastrec=j;r.update(asset=None,match=None,asset_in=0)
        else:
            line=headline(r);theme=re.search('一场(?:也)?没[输赢]|什么都没有|分出胜负|谁能留下|第一名|一个都没丢|一分钟都没有|一个都没有|时间不够|最后一个人',t)
            if theme:line=theme[0]
            complete=not re.search('^(?:跟|和|那为什么|你要是|可要是|你是会|假如|虽然|比如|因为|当你|可你|至于|如果)|(?:是|的|说|然后|还有|的时候|为了|这样)$',line)
            push=theme or (complete and mood in ('转折','推演','悬念','释放') and j>0 and len(line)>3 and (op=='keyline' or (j>1 and rows[j-1]['graphic']=='talk' and not rows[j-2]['graphic']=='keyline' and re.search('多少|怎么|为什么|有没有|需要|为啥|办法|到底|愿意|但是|具体|改变|一下|这回|只剩|重要|发现|机会|换回|区别|怎么|？',line+t[-1]))))
            replace(r,'keyline' if push else 'talk',[line] if push else [],'wide' if push else 'full')
            if push:r['headline']=line
        if r['graphic']=='talk' and r['ask'] and j-last_back>=5 and not r['tab'] and not r['closing']:
            badge=next((w for w in r['terms'] if len(w) in (2,4) and (words_in_doc[w]>1 or j==0) and not re.search('队$|里$|对面|日子|队友|虚构|事物|旁边|东西|时候|事情|大家|问题|一个|这边|比赛|时间|地方|今天|公司|这么|那么|自己|刚才|哪里|个人|方面|多少',w) and w in t),None)
            if badge:
                r['backword']=badge;r['words']=[badge];last_back=j
                r['why'].insert(0,'以反复出现的关键词衬托提问，原画没有蒙版时保留完整原片')
        if r.get('asset'):
            key=r['asset'];info=sources[key];r.update(asset_in=info.get('in_ms',0),empty=info.get('empty'),asset_len=info.get('ms'),asset_kind=info['kind'])
            taken[key]+=1;seen[key]=j
        r['layer_hash']=fingerprint([r['signature'],r['graphic'],r['words'],r['asset'],r['match'],r['asset_in'],r['figure'],r['feeling'],r['chapter_word'],r.get('host'),r.get('tiles'),r['why']])
    sheets['graphics']=dict(collections.Counter(r['graphic'] for r in rows));sheets['used']=dict(taken)
    sheets['missing']=[q for q in raw['missing'] if q['purpose']=='证据']
    sheets['missing']+=[dict(cue=r['id'],purpose='场景',phrase=r['text'],reason='缺少充分匹配的场景，回到讲述者') for r in rows if r.get('request')=='场景示意' and r['graphic']=='talk']
    # Link parallel assertions by normalised shared substrings. Preserve both sources for revisions.
    from difflib import SequenceMatcher
    titles=[]
    for r in rows:
        if r['graphic']!='keyline':continue
        t=r['words'][0]
        match=next((old for old in reversed(titles) if (old['words'][0]==t or (min(len(t),len(old['words'][0]))>=4 and SequenceMatcher(None,old['words'][0],t,autojunk=False).ratio()>=.63))),None)
        if match:
            r['echo']=dict(cue=match['id'],line=match['words'][0],variant=t!=match['words'][0])
            r['depends']=list(dict.fromkeys([match['id']]+r['depends']))
            r['why'].insert(0,'复用早先的字形和构图，用不同颜色区分变化')
            r['layer_hash']=fingerprint([r['layer_hash'],r['echo']])
        titles.append(r)
    sheets['adaptive']=dict(version=1,analysis=fingerprint(ideas),checks=ideas['review'],chapters=ideas['themes'],
        sets=[])
    # Use a location as a background only near its own description. Ordinary stock cannot stand in for evidence.
    rooms={}
    for x in items:
        if not x.get('approved') or x.get('verified') or x.get('generated') or x.get('grid'):continue
        if x.get('topic') not in ('city','ocean','ocean-waves','mountain','desert','garden','factory','market','wind-farm','airport','data-center','galaxy','library','warehouse') and x.get('role')!='场景背景':continue
        kw=[w for w in x['keywords'] if len(w)>=2]
        if not kw:continue
        for r in rows:
            if r.get('request')=='证据待核' or r['graphic'] not in ('talk','keyline','quote','value') or r['opening'] or r['closing'] or r['feeling'] in ('共情','收束'):continue
            from editorial import fit
            if fit(r['text'],x):rooms.setdefault(r['id'],[]).append(x['id'])
    if rooms:sheets['adaptive']['backgrounds']=rooms
    sheets['framing']=dict(collections.Counter(r['host'] for r in rows))
    return sheets
def trigger_values(r):
    f=r.get('figure') or {}
    if f.get('chain'):return f['cues']
    if f.get('kind')=='balance':return f['offsets']
    if f.get('events'):return [a['at'] for a in f['events']]
    for key in ['markers','times','readings']:
        if f.get(key):return [a['at'] for a in f[key]]
    if 'offsets' in f:return f['offsets']
    if 'at' in f:return [f['at']]
    return []
def time_figures(rows,chars):
    for r in rows:
        values=trigger_values(r)
        r['triggers']=[None if k is None else chars[min(r['end']-1,r['offset']+k)] for k in values]
        if values:r['show']=r['triggers'][:]
def intensity(r,power):
    span=max(.04,(r['stop']-r['start'])/1000)
    cps=(r['end']-r['offset'])/span
    levels=power[r['first_frame']:r['end_frame']]
    loud=sum(levels)/max(1,len(levels))
    pause=sum(v<.1 for v in levels)/max(1,len(levels))
    mood=r['feeling'];bias={'悬念':.56,'紧张':.78,'转折':.64,'释放':.61,'共情':.27,'推演':.39,'叙述':.43,'收束':.20}[mood]
    value=min(.93,max(.13,bias+.048*(cps-5)+.41*(loud-.55)-.23*(pause-.17)))
    return dict(drive=round(value,3),cps=round(cps,2),voiced=round(1-pause,2),level=round(loud,3))
def finish(seq):
    """The staged timeline is a separate artifact so holding a picture never retimes speech."""
    from staging import compose
    rows=seq['shots']
    from voice_direction import conduct
    for row in rows:row['performance']=conduct(seq,row,intensity(row,seq['power']))
    if seq.get('visual_version'):
        from budget import prepare
        prepare(seq)
    seq['stage']=compose(seq)
    return seq
