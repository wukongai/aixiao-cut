"""二剪只选择转写行和顺序。所有字幕从同一份有时码原话生成。"""
import re,sys
from input_media import dump, read, require, run, Path, sp, json, stamp, digest
from director import SALE, MONEY, SWITCH, OFFER, HEDGE, grams, RISKS, PRODUCT, TRY, VARIANT
from judging import different
RATE=re.compile(r'[$¥￥]|(?:标|原|售价|特|到手|活动|优惠|日常|历史|券后|直播|零售|现)价|拍下|下单|[领折]券|[0-9一二三四五六七八九十百千两]+(?:块钱|元钱|块[零一二三四五六七八九\d]|折|毛钱)|今天.{0,5}买|剩余时间|倒计时|抢购|返现|[0-9]+[.]\d{2}(?!\d)')
PROMISE=re.compile('都能[穿用吃喝戴]|无论.{0,6}都|谁都[能适]|百分之百|保证|包治|必买|永久|绝对|全网最低|闭眼[入买]|人人适合|没有任何')
CHANGE=re.compile('下一[个款件]|换个产品|换一[款双件]|另外一[款个双]|接下来[来讲介绍]|[换上]链接|你们记得.{0,6}带那个')
DETER=re.compile('不适[合宜]|不建议|不推荐|别[买穿用吃喝]|不要[买用吃喝]|不能[穿用吃喝]|不可以|慎[用买吃]|不[能宜]用|只适合|前提是|除外|过敏|不太适合|需要注意|不防水|磨脚|偏[小大硬紧窄厚]|(?:有点|偏|太|很|比较)[硬紧窄辣咸甜]|(?:有点|偏|太|比较)重(?!要)|不耐|有缺点|缺点是|千万别')
FILL=re.compile(r'^(嗯+|啊+|哦+|哎+|对[对嗯呀啊]*|没错|是的|好的?|行|嗯哼)[。，、！]*$')
DEMO=re.compile('试[一下用穿吃喝戴]|拉[开伸扯]|伸展|弹性|一[按拧拉推提]|按下|拆[开掉]|打开|拿[起出]|穿[上进着]|上脚|你看[这那]|看看这|看一下|吃起来|喝起来|尝[尝一]|咬一口|摸起来|用起来|戴上|倒进去|装进去|放进|擦一下|抹上|看得见|[掰折拧摁挤]开')
FEATURE=re.compile('方便|舒服|轻便|弹性|伸展|回弹|[软香甜脆糯酥鲜]([口感甜脆软糯香]|微)|味道|口感|饱满|嚼劲|好[吃喝用穿看]|手感|脚感|透气|不粘|防滑|防水|省力|不勒|厚度|顺滑|结实|质感|清晰|很轻|小巧|不占|耐用|能装|省事|省时|舒服')
REACTION=re.compile('好[吃喝用穿香脆]|真[香好棒]|[太很真特]香|[哇呀].{0,5}好|不错|喜欢这个|过瘾|太好|真[软甜脆]')
INVITE=re.compile('赶紧[试吃喝]|[吃喝来试尝]一[口下]|我来[吃喝尝试]|[吃喝试]呗|你试试|再来一口|尝尝')
UNSAFE=re.compile(r'抽奖|中奖|恭喜|福[袋带]|[领发抢]红包|赠送|送手机|关注主播|下个链接|点击购物车|秒杀|[点加]关注')
_DIGIT = r'[零一二两三四五六七八九十百千万\d]'
_AMOUNT = _DIGIT + r'+(?:[.点]' + _DIGIT + r'+)?'
_BUNDLE = r'(?:每|[一二两三四五六七八九十])(?:件|个|袋|份|双|瓶|盒|斤|套|包|台|支|条|箱)|包(?:安装|送|邮|到|运|上门)'
_UNIT = r'分钟|秒|小时|步|次|天|年|个月|个小时|克|斤|厘米|毫升|公斤|kg|ml|cm|g'
_OFFER = re.compile(
    r'一口价|半价|秒杀|[一二两三四五六七八九\d]折'
    # 无币种的数字报价常紧接赠品、包安装等描述。只豁免明确的时长和规格。
    rf'|只要[:：]?\d+(?:\.\d+)?(?![.\d]|{_UNIT})'
    r'|(?:仅售|特卖价|只卖|仅卖|只需|仅需|只收|售价|只要)[:：]?'
    rf'{_AMOUNT}(?:{_BUNDLE}|(?![.点]|{_DIGIT}|{_UNIT}|个|种|款|件|双|袋|份|瓶|盒|套|包|台|支|条|箱))',
    re.I)

def offer(t):
    """同一组不带货币单位的价签和口头报价。保留时长、步骤和规格。"""
    return bool(_OFFER.search(re.sub(r'\s+', '', t)))

def stale(t):
    implied=re.search(r'(?:今晚|今天|这场|现在|直播间|平时|原来|券后|到手|活动|卖价)(?:给(?:到|大家)?|卖|买|只要|只卖|不到|才|就|拍|只需|是)*[零一二三四五六七八九十百千两万\d]{2,}(?![零一二三四五六七八九十百千两万\d]|分钟|秒|点钟|个小时|个月|年)',t)
    return bool(implied or offer(t) or RATE.search(t) or SALE.search(t) or MONEY.search(t) or SWITCH.search(t) or UNSAFE.search(t))
def rows_text(rows,a,b):
    return ''.join(q['s'] for q in rows[a-1:b])
def restriction(t):
    # 仅把含有购买条件、例外或使用边界的原话作为保护组，避免把“我只能说”当作限制。
    if re.search(r'慎[选购穿戴喝]|不宜|忌[食用]|(?:别|不要|勿|切忌)给.{1,10}?[吃喝穿戴用试]',t):
        return True
    return bool(DETER.search(t) or re.search(r'仅(?:限|供|适合|支持)|除非|前提|[只仅]能(?!说)|除外|只适|不支持|禁用|慎用|不得|不能(?!说)|不可(?!思议)|不允许|不适用|别用|不防|注意.{0,5}(?:使用|别|不能|不要)',t))

def indices(pairs):
    return {i for a,b in pairs for i in range(a,b+1)}
def group(ids):
    out=[]
    for i in sorted(set(ids)):
        if out and i==out[-1][1]+1:out[-1][1]=i
        else:out.append([i,i])
    return out

def shortlist(pool,rows,want):
    options=[]
    for n,it in enumerate(pool,1):
        kind='commerce' if it['kind']=='商品' else 'story'
        a,b=it['parts'][0];body=rows_text(rows,a,b)
        if want not in ('auto',kind) or UNSAFE.search(body) or SWITCH.search(body):continue
        if kind=='commerce' and not (DEMO.search(body) and (FEATURE.search(body) or PRODUCT.search(body))):continue
        if kind=='story' and (stale(body) or re.search('砸中|抽[个一]奖|抽中|直播间送|中奖了|^适合.*人群|都能穿|推荐购买',body)):continue
        options.append(dict(it,category=kind,candidate=n))
    return options

def scope(item,rows,v):
    """扩展仅限反复可见的同一商品标识。无标识只允许原候选，切换即止。"""
    a,b=item['parts'][0];t0=rows[a-1]['a'];t1=rows[b-1]['b']
    cue=grams(item['topic'])
    records=[]
    for f in sorted(v['frames'],key=lambda f:f['t']):
        if not t0-65<f['t']<t1+65:continue
        lines=[re.sub(r'\s','',x['text']) for x in f['lines'] if x['box'][1]<.46]
        found={x for x in lines if len(x)>=3 and cue&grams(x) and not stale(re.sub(r'\d+(?:\.\d+)?(?:kg|ml|g|cm|升|克|斤|毫升)', '', x, flags=re.I))}
        model_lines={x for x in lines if re.search(r'(?:[0-9]+(?:[.]\d+)?(?:kg|ml|cm|升|克|斤)|[一二三四五六七八九十\d]+件组合|[红蓝白黄黑绿灰紫]色款|[男女]款|[高低]配版|[大小中]号款)',x,re.I)}
        records.append((f['t'],found,any(RATE.search(x) or offer(x) for x in lines),model_lines))
    spans={}
    for t,names,_,_ in records:
        for name in names:spans.setdefault(name,[]).append(t)
    valid=[(key,ts) for key,ts in spans.items() if len(ts)>1 and any(t0<=t<=t1 for t in ts)]
    if not valid:return a,b,None
    name,times=max(valid,key=lambda p:(len(p[1]),len(p[0])))
    anchor=min((t for t in times if t0<=t<=t1),key=lambda t:abs(t-(t0+t1)/2))
    require(not any(t0<=t<=t1 and labels and name not in labels for t,labels,_,_ in records),'候选内检测到商品切换')
    links=[anchor]
    for s in [-1,1]:
        last=anchor
        for t,labels,price,models in sorted(records,key=lambda z:z[0],reverse=s<0):
            if (t-anchor)*s<=0:continue
            if (price or labels or models) and name not in labels:break
            if name in labels:
                if abs(t-last)>45:break
                last=t;links.append(t)
    if len(links)<2:return a,b,None
    i,j=a,b
    left=max([min(links)-5]+[t for t,n,p,m in records if t<min(links) and (p or n or m) and name not in n])
    right=min([max(links)+5]+[t for t,n,p,m in records if t>max(links) and (p or n or m) and name not in n])
    while i>1 and rows[i-2]['a']>=left and not CHANGE.search(rows[i-2]['s']):i-=1
    while j<len(rows) and rows[j]['b']<=right and not CHANGE.search(rows[j]['s']):j+=1
    return i,j,dict(label=name,times=sorted(links))

def make_story(item,rows):
    a,b=item['parts'][0]
    require(not stale(rows_text(rows,a,b)),'原话含促销或换题')
    # 首尾经过语义挑选。保留反问及回复，剪掉孤立重复和长停顿，不跨段拼接因果。
    ids=[]
    for i in range(a,b+1):
        x=rows[i-1]
        if a<i<b and (x['s']==rows[i-2]['s'] and len(x['s'])<=4 or
            FILL.fullmatch(x['s']) and x['b']-x['a']<.55 and b-a>4):continue
        ids.append(i)
    parts=[]
    for i in ids:
        if parts and i==parts[-1][1]+1 and rows[i-1]['headgap']<1.0:parts[-1][1]=i
        else:parts.append([i,i])
    require(all(i in ids for i in range(a,b+1) if HEDGE.search(rows[i-1]['s'])),'限定语缺失')
    return parts

def demonstration_context(item,rows,v,bad):
    """问答或实物比较的卖点常在动作前。只在一个已复听的短事件内保留连续证据。"""
    a,b=item['parts'][0]
    clip=rows[a-1:b]
    txt=lambda i:rows[i-1]['s']
    active=[f for f in v['frames'] if clip[0]['a']<=f['t']<=clip[-1]['b']]
    if (not any(f.get('faces')==[] for f in active) or clip[-1]['b']-clip[0]['a']>28
        or any(r['headgap']>1.55 for r in clip[1:])):return
    # 起问、明确答复、可见操作构成同一证据。保留口感、材质等先于演示出现的回答。
    body=rows_text(rows,a,b)
    if not (grams(item['topic']) & grams(body)):return
    if (not VARIANT.search(body) and re.search(r'[？?]|吗$|哪[个种款]|怎么选',txt(a)) and
        re.search('是的|对[，。]|都是|不一样|区别|不同|不[会是]|可以|只能|适合',body[len(txt(a)):]) and
        re.search('你看这|给大家看|试[吃穿用]|打开|摸起来|拿出来|拉开|切开|按一下',body)
        and (FEATURE.search(body) or PRODUCT.search(body)) and not bad.intersection(range(a,b+1))):
        return a,b
    # 从同款名称和可见差异开始，去掉前一款的指代、链接编号。规格偏好和建议保留为一组。
    for start in range(a,b):
        if not (grams(item['topic']) & grams(txt(start))):continue
        if not re.search(r'更|比较|一点|一些|不一[样致]|区别',txt(start)):continue
        if re.match('但是|但|然后|还有|因为|前面|刚才',txt(start)):continue
        part=rows_text(rows,start,b)
        if VARIANT.search(part) or bad.intersection(range(start,b+1)) or re.search('另一|旁边|换一|换个|前[一面]|[一二三四五六七八九十0-9]+号',part):continue
        if (DEMO.search(part) and PRODUCT.search(part) and
            re.search('吃起来|喝起来|摸起来|用起来|穿起来|试[吃穿用]|打开|拉伸|按下|装进|戴上',part) and
            re.search('喜欢|适合|在意|偏好|[怎这]么选|如果你',part) and
            not re.search('还是|但是|然后|因为|如果|所以|还是要|比如说',txt(b)[-3:])):
            return start,b

def make_commerce(item,rows,v):
    a,b=item['parts'][0];lo,hi,sku=scope(item,rows,v)
    s=lambda i:rows[i-1]['s']
    bad={i for i in range(lo,hi+1) if stale(s(i)) or PROMISE.search(s(i)) or CHANGE.search(s(i)) or RISKS.search(s(i))}
    anchors=[i for i in range(a,b+1) if DETECTION(s(i)) and i not in bad]
    require(anchors,'没有同款动作')
    # 取动作最集中的一组，优先动作后的真实体验。
    key=max(anchors,key=lambda i:sum(bool(FEATURE.search(s(j))) for j in range(i,min(i+4,b+1)))+2*bool(re.search('你看|起来|试一|打开|拉开|拿起',s(i))))
    start=key
    while start>a and re.match('^(但是|可是|而且|所以|就能|才有|其实)',s(start)) and start-1 not in bad:start-=1
    end=key
    for i in range(key+1,b+1):
        if i in bad or rows[i-1]['headgap']>1.5:break
        if FEATURE.search(s(i)) or INVITE.search(s(i)) or REACTION.search(s(i)) or DEMO.search(s(i)):
            if i-end>3:break
            end=i
        if INVITE.search(s(i)):break
    full=demonstration_context(item,rows,v,bad)
    if full:start,end=full
    # 即使没有特写而退回常规动作剪法，也不得将别款的限制、试用或推荐带回。
    # 只允许完整比较从明确命名的本款重新起句，且前一款没有需保护的限制。
    if VARIANT.search(rows_text(rows,lo,hi)):
        require(full and start>a and not VARIANT.search(rows_text(rows,start,hi)),'候选内存在分款，不能混剪')
        require(not any(restriction(s(i)) for i in range(lo,hi+1) if i<start or i>end),'比较对象有单独限制，不得混剪')
        lo,hi,sku=start,end,None
        bad.intersection_update(range(lo,hi+1))
    while end>start and FILL.fullmatch(s(end)):end-=1
    # 只截取能独立听懂的口感、动作或效果，拒绝空泛承诺。
    require(FEATURE.search(rows_text(rows,start,end)) or PRODUCT.search(rows_text(rows,start,end)),'动作缺少结果或感受')
    protected=[];leading=[];tail=[];extras=[]
    for i in range(lo,hi+1):
        if not restriction(s(i)):continue
        if i in bad:raise ValueError('限制和促销混在同一句，跳过')
        x=y=i
        if i>lo and (len(s(i))<=4 or re.search('(的|如果|的话|这类人|朋友们|人群)$',s(i-1))) and not FILL.fullmatch(s(i-1)):x-=1
        if i<hi and (re.search('不要买|别买|不建议|不推荐|不适[合宜]',s(i)) and re.match('^(这|因为|它|只|要|是)',s(i+1)) or re.search('除非|前提是$|仅限$|只能$|不能$|不适合$',s(i))):y+=1
        require(not (set(range(x,y+1))&bad),'限制条件与报价不可分')
        protected.extend(range(x,y+1))
    if full and start>a:
        require(not any(i<start for i in protected),'比较对象有单独限制，不得混剪')
    for x,y in group(protected):
        if y<start:leading.append([x,y])
        elif x>end:tail.append([x,y])
        else:start,end=min(x,start),max(y,end)
    # 找一段原声利益点，避免把“不分人群”的承诺剪进来。
    if not leading and not full:
        for i in range(a,b+1):
            if i in bad or start<=i<=end or i in protected:continue
            if re.search('方便|舒服|好穿|好用|省力|实用|轻便|省时|轻松|省事|简单',s(i)) and not re.match('^(但是|所以|然后|不过|还有|因为)',s(i)):
                leading.append([i,i]);break
    if sku:
        for i in range(b+1,hi+1):
            if i in bad or not INVITE.search(s(i)):continue
            if any(INVITE.search(s(q)) for q in range(i+1,min(hi,i+3)+1)):continue
            j=i
            while j<hi and j-i<5 and j+1 not in bad and rows[j]['headgap']<1.4 and not CHANGE.search(s(j+1)):j+=1
            if REACTION.search(rows_text(rows,i,j)) and rows[j-1]['b']-rows[i-1]['a']<9 and not (set(range(i,j+1))&set(protected)):
                extras=[[i,j]];break
    parts=leading+[[start,end]]+tail+extras
    used=indices(parts)
    require(len(used)==sum(y-x+1 for x,y in parts) and not used&bad,'重叠或触及促销')
    require(set(protected)<=used and not stale(''.join(s(i) for x,y in parts for i in range(x,y+1))),'原声限制或价格复核不通过')
    total=sum(rows[y-1]['b']-rows[x-1]['a'] for x,y in parts)
    require(5<=total<=40,'可用原声不足或超过单条预算')
    proof=rows_text(rows,start,end)
    return dict(product=sku['label'] if sku else item['topic'],audience='在意'+item['topic']+'实际使用感受的观众',
        buying_reason=proof,product_evidence='同款原场连续演示，见原声行号和画面时间码',
        structure_id='product-decision' if leading and set(protected)&indices(leading) else 'demo-showcase-ip',
        windows=[[lo,hi]],must_keep=group(protected),exclude=group(bad),
        cuts=[dict(rows=[x,y],why='保留适用条件及上下文' if set(range(x,y+1))&set(protected) else
            ('原声动作与效果' if x==start else '同款使用体验或现场反应'),
            proof=f'{stamp(rows[x-1]["a"])} 至 {stamp(rows[y-1]["b"])} 同场原画原声') for x,y in parts],
        pending=[]),sku

def DETECTION(t):
    return DEMO.search(t) or TRY.search(t) and FEATURE.search(t)

def compile_plan(item,rows,v,head,folder):
    if item['category']=='story':
        pairs=make_story(item,rows)
        return pairs,dict(structure='故事与观点',retain='现场铺垫、转折和收尾',cuts=pairs)
    plan,sku=make_commerce(item,rows,v)
    lo,hi=plan['windows'][0]
    (folder/'过程').mkdir()
    dump(folder/'输入.json',head)
    dump(folder/'过程/转写.json',rows[lo-1:hi])
    # 随包内置同一份编译器，学员无需另装文案 Skill。
    compiler=Path(__file__).with_name('conversion_recut.py')
    args=[sys.executable,'-B',compiler,'--run',folder]
    result=json.loads(run(args+['--inspect'],capture_output=True).stdout)
    plan['source_id']=result['source_id']
    dump(folder/'自动选段.json',plan)
    args+=['--plan',folder/'自动选段.json']
    checked=json.loads(run(args+['--check'],capture_output=True).stdout)
    run(args+['--apply','--output-dir',folder/'成交剪辑单'],capture_output=True)
    doc=read(folder/'成交剪辑单/recut.json')
    require(checked==doc and doc['declared_sha256']==head['sha256'],'二剪来源校验失败')
    return [x['rows'] for x in doc['edits']],dict(engine='cwf-conversion-short-video/recut',compiler=digest(compiler),
         sku=sku,structure=doc['structure_id'],must_keep=doc['must_keep'],cuts=doc['edits'])
