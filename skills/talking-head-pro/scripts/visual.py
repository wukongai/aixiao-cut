"""Build a typed, source-anchored visual argument before selecting layouts.
Only event labels and objects derived from the current utterance are displayed.
"""
import re
from collections import Counter
from director import norm,uid
from source import fingerprint
from production import CARD,STORY,MULTI

# Physical operations, not a dictionary of subjects. Other transitive verbs use POS.
OPS={
 'separate':'切开 切成 剖开 拆开 分离 分开 裂开 散开 分割 拆解 分成 撕开 剪开 分解 分拆 切割 拆分',
 'join':'闭合 合拢 合并 组合 拼成 拼合 组装 合起 拼接 汇合 拼回 合成 重组 装回 合上',
 'insert':'塞进 放进 装进 放入 插入 压入 嵌入 装入 倒入 收进 加入 插进',
 'remove':'抽出 取出 移除 拆掉 拉出 拔出 取下 删除 拆除 拆下 删掉 拿出 取走',
 'carry':'移到 移动 滑到 传递 传给 转给 发给 递给 交给 传送 移入 运到 流入 上传 送到 推到 拖到 搬到 发送 分享 导入 导出',
 'clone':'复制 备份 复印',
 'inspect':'放大 展开 检查 查看 观察 检索 查找 搜索 选中 定位 扫描',
 'change':'改成 改为 修改 变成 转成 转为 转换 解析 更新 调整 切换 换成 设置 转化 还原 替换 打开 关闭 压缩 加密 保存 激活 解锁',
 'cause':'带动 引起 引发 导致 触发 推动 拉动 产生 形成 使得',
}
WORDS={s:k for k,v in OPS.items() for s in v.split()}
VERBS=re.compile('|'.join(sorted(WORDS,key=len,reverse=True)))
DENY=re.compile('(?:没[有能]?|并非|不[是必会用要能再得可]?|禁止|别|无需|未[能曾]?|避免|拒绝|取消|无法|不能够|尚未|不要再|不用再)(?:把|将)?[^，。；！？、,.;!?]{0,11}$')
ORDER=re.compile('(?:第[一二三四五六七八九十0-9]+[步项种个点]|接下来|首先|然后|最后|下一步|接着|随后|先把|再把|先将|再将|再来)')
def parts(text):
    import jieba.posseg as seg
    return [(w,t) for w,t in seg.cut(text) if norm(w)]
def trim(text):
    return re.sub('^(?:一下|一下子|了|好|掉|为|到|去|的|成|这[个份张种]|一[个份张种]|自己|你的|它的|我们|这个|上面的|里面的|那个|一下这个|直接|所有的)+','',norm(text))
def noun(text):
    text=trim(re.split('然后|之后|以后|以前|再把|就会|的时候|就可以|的话|同时|并且|并将|并把|第二|第三|给|让|到|变为|设置为|改为',text)[0])
    text=re.sub('^(?:里面的|上面的|对应的|这时候的|一个|一种|一段|一条|这条|一块|一张|一份|我们要|需要|自动的)+','',text)
    if re.fullmatch('以后|之前|接着|之后|后来|然后|已经|还是|看到|那里|完整|对应|这个|同一个|里面|那种|对应|其中|时候|一下|自己|这些|那些|它们|完全|以便|常用|大家|就是|它的|之后|分别|格式的|接下来|他们|你们',text):return ''
    if len(text)<=3 and len(text)>=2 and not re.search('的话|了|过|是|之后|然后|的|会|你|我们|这样|因为|所以|吗|呢|怎样|什么|到|那里|这一',text):return text
    if not text or re.fullmatch('它|它们|这个|你|他|我|什么|一下|自己|一种|这样|大家|吗|呢|是',text):return ''
    chunks=[]
    for w,tag in parts(text):
        if chunks and (tag in ('p','c','r','x','u','ul','d','uj','v','y') or w in ('在','再','就','并','和','到','然后','之前','随后','时','中','里','后','前','上','的')):break
        if not chunks and (tag in ('p','d','c','r','u','ul','x') or w in ('自己','你的','自动')):continue
        if len(''.join(chunks)+w)>10:break
        chunks.append(w)
    name=''.join(chunks)
    return name if name and name in text and name not in ('一个','两个','所有','其中','第一个','第二个','一下','现在','然后','很多','什么','如果','操作','进行') else ''
def extract(text):
    found=[]
    for part in re.finditer(r'[^，。；：！？、,.;:!?\n]+',text):
        s=part[0]
        # A compound denoting a device, tool or agent is not a second action.
        verbs=[m for m in VERBS.finditer(s) if not (m.start()>0 and re.match('(?:件|仪|器|机(?!器)|盘|仪器|设备|助手|装置|工具|员工|员|功能|模块|程序|软件|系统|面板|服务|按钮|窗口|工具栏)',s[m.end():]) and (re.search('入|至|进|开|到|上|把|将|用|的',s[:m.start()][-1:]) or m[0] in ('扫描','检测','打印','复制','修改','传送','分享','放大')))]
        if not verbs and (ORDER.match(s) or re.match('^(先|再|把|将)',s)):
            for w,t in parts(s):
                if t=='v' and len(w)>=2 and w not in ('需要','应该','可以','进行','开始','知道','觉得','能够','认为','选择','注意','使用','完成','准备','可能','希望'):
                    verbs=[re.search(re.escape(w),s)];break
        for j,v in enumerate(verbs):
            pre=s[:v.start()];post=s[v.end():verbs[j+1].start() if j+1<len(verbs) else len(s)]
            # Cross-boundary substrings may look like an action. Preserve a complete preceding verb.
            if len(v[0])>1 and pre:
                pos=0;overlap=False
                for word,tag in parts(s):
                    end=pos+len(norm(word))
                    if pos<len(norm(pre))<end<len(norm(pre))+len(v[0]) and tag.startswith('v'):overlap=True
                    pos=end
                if overlap:continue
            if DENY.search(pre) or re.search('(?:为什么|为何|能不能|是否|如果|假如|假设|还没|试图|差一点|本来想|并不|要不要)',pre):continue
            source=re.search(r'(?:把|将|对)([^把将对，]{1,14})$',pre)
            before=noun(source[1]) if source else ''
            after=noun(post);op=WORDS.get(v[0],'change')
            if before and op=='inspect' and after in ('清楚','完整','出来','明白','仔细'):after=''
            if not before and op in ('change','cause','separate','join','insert','carry') and re.search('为|成|导致|触发|变|引起|移到|流入|放进|装入|切开|拆开',v[0]):
                before=noun(re.sub('^(?:首先|然后|再|让|先|就|所以|需要|也要|使|把|将|最后|接着|当)+','',pre))
            if not before and op in ('insert','remove','join','separate','carry','change','inspect') and re.search('(?:把它|将它|它|其|再|接着|然后)$',pre):
                if found and (not after or op in ('insert','carry','join')):before=found[-1]['object']
            if not before and not after and not (op in ('join','separate','remove','inspect') and pre):continue
            if op in ('separate','join') and not before and not after and pre:
                before=noun(re.sub('(?:同时|渐渐|随之|开始|自动|就|也|又|会|再|慢慢|突然)+$','',pre))
            obj=before or after
            label=v[0]+(before if before and not after else after)
            if not obj or len(label)>12 or (len(obj)==1 and obj in '人到也好更我们都个与会次能就下'):
                continue
            a=len(norm(text[:part.start()+v.start()]))
            b=a+len(v[0])+len(norm(post[:post.index(after)+len(after)])) if after and after in post else a+len(v[0])
            item=dict(verb=v[0],operation=op,object=obj,target=after if before and after!=before else '',
                      label=label,at=a,reveal=b-1,clause=norm(s))
            if not found or (item['verb'],obj)!=(found[-1]['verb'],found[-1]['object']):found.append(item)
    return found
def options(t):
    # A symmetric spoken pair; never infer an unsaid winner or number.
    rx=r'(?:第[一二三四12][个种项类]|另一个|一种是|一个是|另一种是|一边是|另一边是|一方是|另一方面是)(?:的话)?(?:是|叫做|叫|就是)?[，, ]*([A-Za-z0-9\u4e00-\u9fff]{2,14})'
    out=[]
    for m in re.finditer(rx,t):
        value=noun(m[1])
        if not value or value in ('分别','分别处理','方式','方法') or value not in m[1] or DENY.search(t[:m.start()]):continue
        off=len(norm(t[:m.start(1)]))+m[1].index(value)
        out.append(dict(operation='compare',verb='对照',object=value,label=value,target='',at=off,reveal=off+len(value)-1,clause=m[0]))
    return out
def plan(rows,kind,assist=None):
    from qualification import holds
    held=holds(rows);previous=None;objects={};result=[];memory=[];assemblies=[]
    for i,r in enumerate(rows):
        text=r['text'];actions=extract(text)
        extra=(assist or {}).get(r['id'],{})
        if extra:
            actions=sorted({v['at']:v for v in actions+extra['events']}.values(),key=lambda v:v['at'])
        pairs=options(text)
        if len(pairs)>1 and len(set(x['object'] for x in pairs))>1:actions=pairs
        if not previous or previous['chapter']!=r['chapter']:memory=[];assemblies=[]
        if re.search(r'(?:能不能|是不是|可不可以|怎么|如何|为什么|需要吗|呢[，,。！？?]|吗[，,。！？?])',text) and not re.search(r'接下来|第一步|先把|然后再|具体做法|实际上',text):
            actions=[];extra={}
        actions=[a for a in actions if a['object'] not in ('件','次','一下','东西','个人','位置上','操作','处理') and not (a['verb'] in ('叫做','称作','叫作','叫','所谓') or a['object'] in WORDS and not a['target'])]
        actions=[a for a in actions if not (a['operation']=='change' and not a['target'] and re.search(r'^(?:存成|到|成为|然后|成|为|一下|到达|得到)',a['object']))]
        if any(a['operation']=='compare' for a in actions) and len(actions)<2:actions=[]
        if extra.get('authority')=='host':actions=[e.copy() for e in extra['events']]
        if i in held:actions=[];extra={};memory=[];assemblies=[]
        events=[];linked=False
        for ev in actions:
            name=ev['object']
            if name in ('它','其','它们','这一半','另一半') and memory:name=ev['object']=memory[-1]
            if ev['operation'] in ('separate','join'):
                if re.fullmatch('(?:两|双|各|这两|那两|左右两)(?:边|侧|端|个部件|块|部分|半|片)',name):
                    if len(set(assemblies))!=1:continue
                    ev['label']=name+ev['verb'];name=ev['object']=assemblies[-1]
                else:assemblies.append(name)
            ident=uid(name);old=objects.get(ident)
            if old and old['cue']!=r['id'] and name in memory:linked=True
            ev.update(id=ident,from_state=old and old['state'] or 'whole',prior=old and old['cue'])
            dest={'separate':'apart','join':'whole','insert':'inside','remove':'outside','clone':'pair','carry':'delivered','inspect':'focus'}.get(ev['operation'],'changed')
            ev['state']=dest
            objects[ident]=dict(name=name,cue=r['id'],state=dest)
            if ev['target']:objects[uid(ev['target'])]=dict(name=ev['target'],cue=r['id'],state=dest)
            memory=(memory+[name]+([ev['target']] if ev['target'] else []))[-6:]
            events.append(ev)
        if not events and not re.search('这|它|接下来|再|仍',text):memory=[]
        core=next((e for e in events if e['operation'] in ('separate','join','carry','cause','compare','insert','remove')),events[0] if events else None)
        subject=core['object'] if core else next(iter(r.get('terms',[])),'讲述者')
        relation=bool(core and (len(events)>1 or linked or ORDER.search(text) or core['operation'] in ('insert','remove','separate','join','cause','inspect','clone') or core['target'] or re.search('再|需要|之后|然后|一个|分别|如何|把|将|要|先|你|让',text)))
        if extra.get('authority')=='host' and events:relation=True
        mode='live' if kind==STORY else 'instruction' if kind==CARD and core else 'action' if relation else 'speaker'
        entry=previous['cue'] if linked and previous else None
        current=dict(cue=r['id'],chapter=r['chapter'],subject=subject,events=events,mode=mode,
            aim=('怎样完成'+core['label'] if core else '听清原话中的判断与语气'),
            gain=('追踪'+subject+'的前后状态' if relation else '保留表情和停顿'),
            handoff=entry,exit='延用对象位置' if linked else '让出焦点',needs_review=bool(re.search('如果|可能|原件|截图|现场|假设|来源|原文',text)))
        if extra:current.update(reader=extra.get('authority','local'),aim=extra.get('aim') or current['aim'],gain=extra.get('gain') or current['gain'])
        if previous:previous['next']='延续同一对象' if linked else '转到'+subject
        result.append(current);previous=current
    if previous:previous['next']='收束'
    if kind==MULTI:
        from parallel_items import assign as collect
        collect(rows,result)
    from qualification import guard
    guard(rows,result)
    if kind==MULTI:
        from argument import propose
        propose(rows,result,assist)
        from explain import order
        order(rows,result)
    return result
def assign(seq,book,style,items=None):
    from rhythm import replace
    from structures import unresolved_parts
    rows=seq['shots'];kind=style['kind']
    pending=unresolved_parts(rows) if kind==MULTI else set()
    seq['visual_version']=1;seq['method']=kind;seq['preferences']=style.get('preferences',{})
    used=Counter();last={}
    for i,(r,goal) in enumerate(zip(rows,book)):
        if i in pending and not goal.get('hold'):
            goal.update(hold='剩余占比与分类未闭合，核实合计、分母和类别',needs_review=True,mode='speaker',events=[],handoff=None)
        r['narrative_intent']=r.get('intent')
        r['intent']=goal
        events=goal['events'];op=r['graphic']
        safe=op!='document' and r.get('request')!='证据待核'
        if safe and goal.get('hold'):
            replace(r,'talk',[],'full')
            for key in ('echo','backword','restore','highlights'):r.pop(key,None)
            r.update(figure=None,guard_reason=goal['hold'])
            r['why'].insert(0,goal['hold']);safe=False
        if safe and kind==STORY and items:
            from rhythm import choose_stock
            eligible=[x for x in items if not x.get('generated')]
            selected,phrase=choose_stock(r['text'],eligible,i,last,used)
            if selected:
                item=next(z for z in eligible if z['id']==selected)
                replace(r,'cutaway',[],'off')
                r.update(asset=selected,match=phrase,asset_in=item.get('in_ms',0),asset_len=item.get('ms'),asset_kind=item['kind'],empty=item.get('empty'))
                used[selected]+=1;last[selected]=i
                r['why'].insert(0,'在现场词出现时切到匹配情境，保留前后人物讲述')
        if safe and kind==CARD and events and op!='cutaway':
            replace(r,'card',[],'full')
            r['figure']=None;r['words']=[a['label'] for a in events]
            r['why'].insert(0,'按动作与操作对象逐个揭晓，用末次动作说明结果')
        elif safe and kind==MULTI and (op in ('talk','keyline','process','quote','series','return','cutaway') or goal.get('diagram') and (op in ('contrast','value','instants') or op=='scale' and goal['diagram']['kind']=='pair' and not re.search(r'[0-9]',r['text']))) and goal['mode']=='action' and (not r.get('asset') or (op=='process' or r['asset'].startswith('mesh-'))):
            replace(r,'kinetic',[],'small')
            r.pop('backword',None)
            r.update(figure=dict(kind='kinetic',items=[a['label'] for a in events]),words=[a['label'] for a in events])
            r['why'].insert(0,goal['gain'])
            if goal['handoff'] and i and rows[i-1]['graphic']=='kinetic':
                r['depends']=list(dict.fromkeys(r['depends']+[goal['handoff']]))
        elif safe and kind==MULTI and op=='talk' and r.get('ask') and not r.get('closing') and not r.get('backword'):
            key=next((v for v in r.get('terms',[]) if len(v) in (2,4) and re.fullmatch('[一-鿿]+',v) and r['text'].find(v)<=10),None)
            if key:r.update(words=[key],backword=key)
        if r['graphic']=='card' and not events and len(r.get('words',[]))==1 and len(r['words'][0])<=2:
            replace(r,'talk',[],'full')
        g=r['graphic']
        if g not in ('talk','card','kinetic','cutaway'):
            goal.update(aim='核对原话中的'+r['why'][0],gain=r['why'][0])
        if g=='cutaway':goal.update(aim='观察与原句对应的情境',gain=r.get('match') or '已授权素材')
        goal.update(actual=g,host=r['host'],asset=r.get('asset'),reason=r['why'][0])
        r['layer_hash']=fingerprint([r['layer_hash'],goal,style])
    seq['graphics']=dict(Counter(r['graphic'] for r in rows))
    seq['framing']=dict(Counter(r['host'] for r in rows))
    seq['used']=dict(Counter(r['asset'] for r in rows if r.get('asset')))
    return seq
def covers(kind,ops):
    if kind==STORY:return any(g=='cutaway' for g in ops)
    if kind==CARD:return any(g in ('card','plate') for g in ops)
    return any(g not in ('talk','keyline','quote','value','return','card','lead','restore') for g in ops)
def report(seq,base):
    if not covers(seq['method'],[r['graphic'] for r in seq['shots']]):
        base['summary']['未兑现制作类型 · '+seq['method']]=1
    base['status']='preview' if base['summary'] else 'pending_render'
    return base
