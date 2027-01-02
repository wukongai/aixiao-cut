"""Read plain speech only. Build content decisions and append-only chapter history without minutes,
stock identifiers, shot prompts or a preauthored show. All locators are spoken-character offsets."""
import re,math,hashlib,json,sys,argparse,collections,itertools
from pathlib import Path
from source import save,fingerprint,read
C=collections.Counter
def norm(x):return ''.join(re.findall(r'[\u3400-\u9fffA-Za-z0-9]',x))
def uid(s):return 'e'+hashlib.sha256(s.encode()).hexdigest()[:10]
def matches(p,s):return bool(re.search(p,s))
def spans(t,limit=18):
    """Split into captionable phrases. Do not throw away conjunctions or question marks."""
    out=[]
    for z in re.findall(r'[^，。；：！？、,.;?!…]+[，。；：！？、,.;?!…]*',t):
        z=z.strip()
        if not norm(z):continue
        while len(norm(z))>limit:
            m=len(z)//math.ceil(len(norm(z))/limit)
            loc=min(range(max(4,m-4),min(len(z)-2,limit)+1),key=lambda i:abs(m-i)-2.4*(z[i] in '但又和就要还你他她只才这每有我想跟再每在到才')+3*(z[i] in '了一的们呢嘛到吗'))
            out.append(z[:loc]);z=z[loc:]
        if out and len(norm(out[-1]+z))<=limit and not matches('[。？！!?]$',out[-1]) and (len(norm(out[-1]))<7 or len(norm(z))<=5):
            out[-1]+=z
        else:out.append(z)
    return out
def group(t):
    # Keep an uncertain statement from swallowing an adjacent demonstrated action.
    # Split the *sentence* before grouping caption fragments, never at a comma in a condition.
    from qualification import QUESTION,FORBID,DENIED
    runs=[];state=None
    for s in re.findall(r'[^。！？!?；;]+[。！？!?；;]*',t):
        uncertain=any(rx.search(s) for rx in (QUESTION,FORBID,DENIED))
        if not runs or uncertain!=state:runs.append([])
        runs[-1].append(s);state=uncertain
    if len(runs)>1:return [g for part in runs for g in caption_groups(''.join(part))]
    return caption_groups(t)
def caption_groups(t):
    gr=[]
    for p in spans(t):
        structural=bool(gr) and matches('[。？！!?]$',gr[-1][-1]) and (matches('、|[0-9]+(?:秒|元|米|克)',gr[-1][-1]) or matches('^(?:先把|第一步|左边|一边|为什么|一[把块张只扇])',p))
        if not structural and gr and len(norm(''.join(gr[-1])+p))<=41 and (len(norm(''.join(gr[-1])))<22 or (not matches('[。？！!?]$',gr[-1][-1]) and len(norm(''.join(gr[-1])))<29)):
            gr[-1].append(p)
        else:gr.append([p])
    if len(gr)>1 and len(norm(''.join(gr[-1])))<8 and len(norm(''.join(gr[-2])))<=34:
        g=gr.pop();gr[-1].extend(g)
    return gr
def paras(src):
    # A transcript line break is not a chapter or a change of measurement scope.
    src=re.sub(r'(?<=[\u4e00-\u9fff0-9，,、；;])\s*\n\s*(?=(?:第)?[一二三四五六七八九十0-9]+(?:天|月|周|小时|年|季度|日)|没[有记]|未[记测]|缺[测失])','',src)
    ps=[]
    for row in src.splitlines():
        if not norm(row):continue
        for sent in re.findall(r'[^。！？!?]+[。！？!?]*',row):
            if not norm(sent):continue
            if not ps or ps[-1]['new'] or ps[-1]['size']>=105:ps.append(dict(text='',size=0,new=False))
            ps[-1]['text']+=sent.strip()
            ps[-1]['size']+=len(norm(sent))
        if ps:ps[-1]['new']=True
    return ps
NOISE=set('什么 时候 一件 一下 一点 这样 一个 两个 那些 以前 大家 问题 这件 现在 地方 自己 哪儿 一个 里面 以前 很多 今天 事情 答案 想法 时候 东西 名字 结果 意思 办法 区别 手里 一定 时间 明天 那天 那里 那会儿 刚才 旁边 上面 下面 中间 左边 右边 上去 方向 假设 第一步 实际 原因 昨天 别人 人家 一个 有人 一起 一趟 一天 东西 名字 后来 这个 这里 那个 那些 我们 现在 需要 真的 情况 对方 怎么 办法 大概 眼前 原来 第一 看到 大家 终于 可能 要是 还有 一直 想想 知道 问题 关系 下来 起来 记得 回来 过去 重要 使用 第一 第二 第三'.split())
def inventory(ps):
    import jieba.posseg as seg
    entities=C()
    for p in ps:
        p['terms']=list(dict.fromkeys(w for w,tag in seg.cut(p['text']) if (tag.startswith('n') or tag in ('i','vn','nz','eng')) and 2<=len(w)<=10 and w not in NOISE and norm(w)==w))
        for group in re.findall(r'(?:先记住|记住|包括|分别是|分为|有)([^，。！？]{1,10}、[^，。！？]{1,10}、[^，。！？]{1,10})',p['text']):
            p['terms']+= [v for v in group.split('、') if v not in p['terms'] and 2<=len(v)<=8]
        entities.update(p['terms'])
    return entities
def divide(ps,counts):
    # Partition over paragraph boundaries. Balance spoken length against topic changes and pivots.
    n=len(ps);prefix=[0]+list(itertools.accumulate(p['size'] for p in ps))
    parts=min(n,max(1,round(prefix[-1]/765)))
    aim=prefix[-1]/parts
    costs=[0]*(n+1)
    for j in range(1,n):
        a=set(itertools.chain.from_iterable(p['terms'] for p in ps[max(j-5,0):j]))
        b=set(itertools.chain.from_iterable(p['terms'] for p in ps[j:j+4]))
        sim=len(a&b)/max(1,math.sqrt(len(a)*len(b)))
        lead=ps[j]['text'][:26]
        opening=matches(r'^(先|最后|再说|说到|回到|接下来|我们再|好，|至于|现在|关于|再看|换一|还有|但是|让我们|下一个|剩下|第.{1,3}[件个点章节步]|那么)',lead)
        costs[j]=2*sim-1.0*opening-.48*('？' in lead)-.5*('？' in ps[j-1]['text'][-4:])+.32*matches('^(他|她|它|可|而|于是|因为)',lead)
    best={(0,0):(0,[])}
    for k in range(1,parts+1):
        for j in range(k,n+1):
            options=[]
            for i in range(j-1,k-2,-1):
                r=(prefix[j]-prefix[i])/aim
                if r>1.88 and i<j-1:break
                if (k-1,i) in best and r>.22:
                    score,starts=best[k-1,i];options.append((score+costs[i]+6.2*(1-r)**2,starts+[i]))
            if options:best[k,j]=min(options)
    return best.get((parts,n),(0,[0]))[1]+[n]
def choose_title(s,n=14):
    pieces=[t.strip(' ，。！？“”') for t in re.split('[，。！？、：；]',s) if norm(t)]
    ok=[v for v in pieces if 3<=len(v)<=n and not matches('^(其实|可是|因为|然后|我说|所以|听到|现在|不过|你看|如果|那么|以前|这个|就是|这是|也许|比如|那就|于是|还有|这回|只可惜)',v)]
    q=[v for v in ok if matches(r'谁|为什么|究竟|怎么|到底|哪|什么|吗$',v) and matches(r'[？?]',s)]
    if q:return q[-1]+'？'
    return max(ok,key=len,default='')
def begins(t,entities):
    return [k for k in entities if k in t]
PAIR=r'左边.{0,18}右边|一边.{1,20}一边|一方面|另一种|反过来|两种|各自|分别|对照|相比|一张.{0,21}一张|相反|对比|区别|两个办法|两条|两组|一个人.{0,12}另一个'
CALL=r'还记得|再回到|一开始|刚才|开头|最初|再来看|重新|前面(提|讲|说)|之前|说回|当初|先前|回到|前面那|一开场|第一个问题|原先|放回'
DOUBT=r'不确定|不一定|不见得|不能|没有找到|没办法|找不到|未必|可惜|只能说明|暂时|哪怕|说早了|不对|漏洞|也许|可能|未必|以为|假设|没(有)?弄清|不知道|如果|没法|假如|记不清|猜|未能|难说'
TURN=r'不过|偏偏|可惜|可是|等等|不对|但|居然|却|反而|反过来|根本|错了|没想到|麻烦|突然|真正|其实|问题出在|矛盾|结果|只可惜|意外'
ANSWER=r'答案|发现|确认|解释|知道了|所以|结论|明白|证明|终于|原来|意味着|这就|确实|事实|原因|就叫|正好|只有一个|解决|关键|到这里|说白了|后来才知道'
QUOTE=r'(?:她|他|我|[一-鿿]{2,3})[说问道][，：]|写着|上面写|一句|表示|回答|原话|告诉我|提到|记得|回忆|记忆'
ACTION=r'动手|试一下|先把|拿起|放到|按住|移到|抬起|第一步|第二步|把.{1,10}放在|拉到|打开|沿着|向左|向右|举起|往[东西南北前后左右]|拿出|转过|往回|推开|再把|先.{0,16}再|关上|撕开|按下|递给|伸手|接过|通过|倒进|变成'
SEQ=r'最后.{1,10}又|第一.{0,14}第二|先.{1,14}再|从.{1,12}到|通过.{2,12}到|经由|转给|交给|传到|出发|经过|流向|到达|传递|穿过|转向'
METRIC=re.compile(r'(?:[〇零一二两三四五六七八九十百千万亿0-9]+[点时][〇零一二三四五六七八九十0-9]+(?:分|秒)?(?![〇零一二三四五六七八九十0-9元吨倍度克%米])|百分之[〇零一二两三四五六七八九十百千万亿0-9]+(?:点[〇零一二三四五六七八九0-9]+)?|[〇零一二两三四五六七八九十百千万亿0-9]+(?:[.点][〇零一二三四五六七八九0-9]+)?(?:年(?:[一二三四五六七八九十0-9]+月(?:[一二三四五六七八九十0-9]+[日号])?)?|月[一二三四五六七八九十0-9]+[日号]|公斤|分钟|小时|个月|公里|千米|秒钟|秒|毫升|日|岁|毫米|厘米|米|天|克|毫秒|%|万|元|小时|倍|吨|人次|名|度|分米|公顷))')
def split_num(t):
    vals=[]
    for m in METRIC.finditer(t):
        x=m.group()
        if m.start() and t[m.start()-1]=='第':x='第'+x
        if (len(x)>=3 or re.search('[0-9]',x)) and x not in ['一分钟','一个月','一小时','一年前','一个人']:vals.append(x)
    return list(dict.fromkeys(vals))
def phrase_terms(s,terms):
    return sorted((a for a in terms if a in s),key=lambda a:(s.index(a),-len(a)))
def analyze(text,guide=None):
    ps=[dict(text=s['text'],size=len(norm(s['text'])),new=True) for s in guide['scenes']] if guide else paras(text)
    if not ps or len(norm(text))<5:raise ValueError('至少需要一段可朗读的正文')
    counts=inventory(ps);bounds=divide(ps,counts)
    chapters=[];cues=[];n=0
    for c,(begin,end) in enumerate(zip(bounds,bounds[1:]),1):
        cur=ps[begin:end];words=C(itertools.chain.from_iterable(v['terms'] for v in cur))
        score=lambda k:words[k]/(counts[k]+1)**.55
        keywords=sorted(words,key=score,reverse=True)
        known=[t for p in cur[:2] for t in p['terms']]
        anchor=next((t for t in keywords if t in known),choose_title(cur[0]['text'],10) or ('段落 '+str(c)))
        ch=dict(id=c,topic=anchor,start=n,keywords=keywords[:8],cue=len(cues),first_paragraph=begin+1)
        chapters.append(ch)
        for pi in range(begin,end):
            p=ps[pi]
            for g in group(p['text']):
                z=''.join(g)
                ts=phrase_terms(z,p['terms'])
                row=dict(id='B%04d'%(len(cues)+1),chapter=c,p=pi+1,text=z,captions=g,terms=ts,offset=n)
                n+=len(norm(z));row['end']=n
                cues.append(row)
        ch['end']=n
    if ''.join(norm(r['text']) for r in cues)!=norm(text):raise ValueError('分句有漏字或重复')
    return chapters,cues,counts

def decide(text,guide=None):
    chapters,cues,counts=analyze(text,guide)
    last={};history=[];groups=[];threads=[];requests=[];chapters_seen={};unresolved=[]
    trace=collections.defaultdict(list)
    links=[];used=set();episode={} ;sequence=0;prior=''
    for pos,r in enumerate(cues):
        s=r['text'];ts=r['terms'];ch=r['chapter'];opening=pos==chapters[ch-1]['cue']
        lead=pos<=1;end=pos==len(cues)-1
        if opening:
            for k,v in last.items():v['phase']='suspended'
            chapters_seen[ch]=dict(prior=[dict(id=v['id'],label=k,from_ch=v['chapter'],last=v['last'],phase=v['phase']) for k,v in last.items()],open_questions=[t['id'] for t in threads if not t.get('reply')])
        question=matches(r'？|\?|为什么|有没有|究竟|(?:^|，)到底|怎么办|怎么会|猜猜',s)
        call=matches(CALL,s);turn=matches(TURN,s);answer=matches(ANSWER,s)
        uncertain=matches(DOUBT,s);testimony=matches(QUOTE,s)
        status='待核实' if uncertain else '提问' if question else '转述' if testimony else '原稿陈述'
        meaningful=[v for v in ts if counts[v]>=2]
        recent=[v for v in meaningful if v in last and last[v]['chapter']<ch]
        recent.sort(key=lambda v:(-int(v in used),-len(trace[v]),-counts[v]))
        hit=None
        if recent:
            v=recent[0];prev=last[v]
            if prev['chapter']<ch and (call or v in used or ch-prev['chapter']>=2 or answer or opening):
                hit=dict(entity=uid(v),label=v,first=prev['first'],source=prev['last'],from_ch=prev['chapter'],to_ch=ch,target=r['id'],trigger='显式回看' if call else '跨章再现')
                links.append(hit)
        for k in meaningful:
            a=last.get(k);op='introduce' if not a else ('return' if a['chapter']<ch else 'continue')
            obj=dict(id=uid(k),first=a['first'] if a else r['id'],last=r['id'],chapter=ch,phase='active')
            trace[k].append(dict(ch=ch,cue=r['id'],op=op,prev=a['last'] if a else None,stance=status,offset=s.index(k)))
            last[k]=obj
        nums=split_num(s)
        listing=(s.count('、')>=2 or len(re.findall(r'[一两二三四五六七八九十\d]+(?:双|个|张|只|扇|条|件|样|种|支|本|辆|根|组|套|块|座|位|把)',s))>=2 or matches('三样|几样|分成|几件|分为|一是|第一件|一个是|第二个|以下',s))
        if listing and len(meaningful)>=2:
            names=meaningful[:4]
            if not any(g['terms']==names for g in groups):
                groups.append(dict(id='G%02d'%(len(groups)+1),terms=names,cue=r['id'],ch=ch));used.update(names)
        relevant=[g for g in groups if g['ch']<ch and set(g['terms'])&set(ts)]
        ret=max(relevant,key=lambda v:len(set(v['terms'])&set(ts)),default=None)
        if ret and (call or len(set(ret['terms'])&set(ts))>=2 or (hit and hit['label'] in ret['terms'])):
            r['restore']=ret
        pair=matches(PAIR,s)
        if question and (not threads or pos-threads[-1]['index']>1):
            threads.append(dict(id=r['id'],index=pos,chapter=ch,terms=ts,text=s))
        if (answer or call or end) and not question and not uncertain:
            candidates=[v for v in threads if not v.get('reply') and v['index']<pos and len(set(v['terms'])&set(ts))]
            if candidates:
                linked=max(candidates,key=lambda z:len(set(z['terms'])&set(ts))+.55*(z['chapter']<ch)-.002*(pos-z['index']))
                linked.update(reply=r['id'],reply_ch=ch,disposition='候选回应，保留原话')
                r['question_ref']=linked['id']
        reason=[]
        def select(kind,person,why):
            reason.append(why);return kind,person
        if lead or end:
            how,cam=select('host','full','开场直视或片尾收束')
        elif opening:
            how,cam=select('chapter','wide','新章首拍，恢复在场关系')
        elif 'restore' in r:
            how,cam=select('recall','small','恢复原次序，只高亮当下提及项')
        elif listing and len(ts)>1:
            how,cam=select('list','wide','并列对象按发音顺序揭晓')
        elif hit and (call or ch-hit['from_ch']>=2 or answer):
            how,cam=select('recall','wide','旧对象重入，左侧保留出处')
        elif len(nums)>=2:
            how,cam=select('times','small','并列读数，保持原话与量纲')
        elif pair and len(ts)>1:
            how,cam=select('pair','wide','并列语义，分列对照')
        elif question or (turn and len(ts)<2):
            how,cam=select('ask','full','转折或提问由讲述者接回')
        elif matches(SEQ,s) and len(ts)>1:
            how,cam=select('path','small','按讲述顺序点亮对象，箭头不代表因果')
        elif nums and not uncertain and not testimony:
            how,cam=select('metric','wide','逐字保留数字与单位')
        elif matches(ACTION,s) and ts:
            how,cam=select('context','off','动作与环境优先实景')
        elif (call and hit) or 'question_ref' in r:
            how,cam=select('recall','wide','回到已提出的问题')
        elif testimony and ts:
            how,cam=select('quote','wide','保留讲述来源，避免把转述当结论')
        elif ts and not uncertain and not answer and not turn:
            how,cam=select('context','small','具象对象先从实拍与示意图库检索')
        else:how,cam=select('host','full','叙述和判断落回讲述者')
        if prior==cam:sequence+=1
        else:sequence=1
        if sequence>=3 and not (lead or opening or end):
            if cam=='full' and ts and not question:how,cam=select('context','small','避免长时间固定机位')
            elif cam in ('small','wide') and how not in ('recall','times','list','path','pair'):how,cam=select('host','full','复杂信息后让画面休息')
            elif cam=='wide':cam='small'
            else:cam='wide'
            sequence=1
        prior=cam
        r.update(intent=how,host=cam,why=reason,claim=status,labels=ts[:5],numbers=nums,headline=choose_title(s),recurrence=hit,ask=question)
        if how in ('context','quote','chapter','host','ask') and ts:
            needs='证据待核' if matches('据报道|数据来源|新闻|根据.{1,8}报告|研究显示|法律规定|权威统计',s) else '场景示意'
            if how=='context' or needs!='场景示意' or matches(ACTION,s):
                req=dict(cue=r['id'],purpose=needs,subjects=ts,kind='video_or_image',action=matches(ACTION,s),excerpt=s,missing='保留讲述者，不代作事实' if needs=='证据待核' else '已知词汇图解或人物')
                requests.append(req);r['request']=needs
    byid={r['id']:r for r in cues}
    for ch in chapters:
        ch.update(chapters_seen[ch['id']])
        ch['carry']=[k for k,v in trace.items() if any(a['ch']<=ch['id'] for a in v) and any(a['ch']>ch['id'] for a in v)]
        ch['recaps']=[v for v in links if v['to_ch']==ch['id']]
    for q in threads:
        if not q.get('reply'):q['disposition']='开放或修辞问句，不自动补答案'
    from continuity import refine
    return refine(dict(version=2,script_hash=hashlib.sha256(text.encode()).hexdigest(),spoken=len(norm(text)),chapters=chapters,beats=cues,history=dict(trace),questions=threads,groups=groups,returns=links,requests=requests))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--script',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();t=Path(a.script).read_text(encoding='utf-8-sig')
    v=decide(t);out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    save(out/'decisions.json',v);save(out/'needs.json',v['requests'])
    save(out/'receipt.json',dict(input_sha256=v['script_hash'],decision_sha256=fingerprint(v),inputs=['text'],paragraphs=len(paras(t)),chapters=len(v['chapters']),beats=len(v['beats']),returns=len(v['returns']),needs=len(v['requests'])))
    print(read(out/'receipt.json'))
if __name__=='__main__':main()
