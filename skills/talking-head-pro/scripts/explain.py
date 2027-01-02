"""Derive complete typed facts from the words spoken. Keep prior values on screen only with an explicit join."""
import re
from director import norm,uid
from relations import integer
DIG=r'[一二两三四五六七八九十百千零〇0-9]+'
AMT=r'(?:'+DIG+'亿'+DIG+'万|'+DIG+r'(?:[点.][零〇一二三四五六七八九0-9]+)?)'
VALUE=re.compile(r'(?:百分之'+AMT+'|'+AMT+r'(?:%|％|(?:亿|万)?(?:美元|港元|欧元|日元|港币|人民币|元|千瓦时|公斤|千米|公里|毫升|升|毫米|厘米|毫秒|瓦|吨|台|套|件|张|辆|瓶|次|枚|份|块)))(?![之分个]|每|/|／|左右|以上|以下)')
SCOPE=r'[？?]|如果|可能|假设|不到|不是|没有|并非|未必|大概|大约|不代表|不能|否认|据说|有人说|(?:作者|原文|原片|有人|来宾|他人)(?:提到|指出|表示|认为)|听说|猜测|更正|不超过|至少|不低|最多|近似|预计|想象|举例|哪一|或许|分别是|区间|上下|约为|将要|不等于|之间|−|-|负|至今'
MOVE=r'转交给|交给|还给|递给|借给|付给|支付给|转给|寄给|发给|传给|分给|送给|提供给|递到|传到|送到|转到|放到|运到|运往'
def value(s):
    compound=re.fullmatch('('+DIG+')亿('+DIG+')万(.+)',s)
    if compound:
        high,low=integer(compound[1]),integer(compound[2])
        if high<1 or not 0<low<10000:raise ValueError('数量范围不明')
        return high+low/10000,'亿'+compound[3]
    m=re.fullmatch(r'(百分之)?('+DIG+r')(?:[点.]([零〇一二三四五六七八九0-9]+))?(.+)?',s)
    if not m:raise ValueError('不完整的数值')
    unit='%' if m[1] else m[4]
    if not unit or (m[1] and m[4]):raise ValueError('单位不明')
    val=integer(m[2])
    if m[3]:val+=integer(m[3])/10**len(m[3])
    return val,unit.replace('％','%')
def facts(s):
    hits=list(VALUE.finditer(s));out=[]
    for m in hits:
        if m.start() and s[m.start()-1] in '第约逾超近多负万亿点.':return []
        try:
            n,u=value(m[0])
        except (KeyError,ValueError):return []
        if n<=0 or not u or '%' in u and n>100:return []
        out.append((m,n,u))
    return out
def block(s):
    return re.search(SCOPE,s) or re.search(r'\d[,，]\d|[不没勿别禁止](?:再)?(?:把|将|交|转|给|送)|不曾|未将|不愿|拒绝|未把|别让|不想|不要|不得|不会|无需|[未没]有',s)
def event(s,raw,pos,role):
    offset=len(norm(s[:pos]))
    return dict(id=uid(raw),operation='diagram',object=raw,label=raw,target='',verb='',state='shown',
        at=offset,reveal=offset,role=role,prior=None,from_state='spoken')
def transfer(s):
    if block(s):return
    clauses=list(re.finditer(r'[^。；，、：！,;:!\n]+',s));found=[]
    for j,m in enumerate(clauses):
        a=re.fullmatch(r'(.{0,10}?)(?:又|再|然后|接着|先)?(?:把|将)(.{1,7}?)('+MOVE+r')(.{2,8})',m[0])
        if not a:continue
        subject=a[1];pos=m.start()
        if not subject and j and re.match(r'(?:又|再|随后|接着)',m[0]):
            from visual import parts
            last=clauses[j-1];words=list(parts(last[0]))
            if not words or not words[0][1].startswith('n') or not any(k.startswith('v') for _,k in words[1:]):continue
            subject=words[0][0];pos=last.start()
        subject=re.split('则是|就是|原来是|于是|然后|接着|最后|先由|由',subject)[-1]
        if not 2<=len(subject)<=8 or subject==a[4] or re.search('可以|要求|让|要|需|建议|想|准备|已经|正在|应该|能|不|再|未|谁|请|吗|如果|假如|之前|之后|打算|希望|以及|或者|没有|是否|怎么|还没|试图',m[0]):continue
        from visual import parts
        if any(re.fullmatch('(?:你|我|他|她|它|咱|大伙|对方|别人|自己|这里|那里|大家|双方|彼此)(?:们)?',arg) for arg in (subject,a[2],a[4].lstrip('了'))):continue
        recipient=a[4].removeprefix('了')
        tokens=list(parts(recipient))
        if len(tokens)>1 and tokens[-1][1].startswith('v'):recipient=recipient[:-len(tokens[-1][0])]
        if len(recipient)<2 or not any(pos.startswith('n') or pos=='eng' for _,pos in parts(recipient)):continue
        if re.search('的话|的时候|以后|之后|手里|前后|之前|来看|去做|就|并且|但是|接受|用于',a[4]):continue
        found.append([event(s,subject,s.index(subject,pos),'发出'),event(s,a[2],m.start()+a.start(2),a[3]),event(s,recipient,m.start()+a.start(4)+int(a[4].startswith('了')),'接收')])
    if len(found)==1:return found[0]
def pair(s):
    if block(s) or re.search('不|没|并非|未|以为',s):return
    for rx,roles in [
       (r'(?:一个是|一方是|一种是|一件是)([^。，；、]{2,10})[，、；。]?(?:另一个是|另一方是|另一种是|另一件是)([^，。；、]{2,11})(?=[，。；]|$)',('其一','其二')),
       (r'(?:他|她|它|身份|角色)(?:原来)?是([^。，；、]{2,7})[，；。].{0,16}?(?:又|也|就)?成了([^，。；、]{2,8})(?=[，。；]|$)',('原有','又有')),
       (r'(?:从|由)([^。，；、]{2,8}?)(?:转向|变成|转换成|转化为|改成|切换到|变为)([^，。；、]{2,8})(?=[，。；]|$)',('起点','变化后'))]:
        m=re.search(rx,s)
        if m and m[1]!=m[2] and all(not re.search('但是|或者|需要|成为|没有|以及|其他|我们|然后',q) for q in m.groups()):
            if roles[0]=='原有' and '又成了' not in m[0]:continue
            return [event(s,m[i],m.start(i),roles[i-1]) for i in (1,2)]
def order(rows,book):
    chain=None
    for i,(r,g) in enumerate(zip(rows,book)):
        s=r['text'];prev=chain;chain=None
        if g.get('hold') or g.get('reader')=='host' or r.get('request') in ('证据','证据待核'):continue
        if block(s):
            if re.search('[？?]',s) and not re.search(r'第一步|步骤|怎么做|具体操作',s) and g.get('mode')=='action' and len(g['events'])==1:
                g.update(mode='speaker',events=[],handoff=None,subject='讲述者',aim='提出问题',gain='保留悬念和原声')
            continue
        if g.get('relation') and g.get('relation') not in ('contrast','switch'):continue
        if re.search(r'(?:她们|他们|它们|我们|你们|双方|彼此)(?:又|再)?把.+(?:'+MOVE+r')(?:她们|他们|它们|我们|你们|双方|彼此)',s):
            g.update(hold='双方指代不明，先核对具体对象',events=[],handoff=None,needs_review=True,mode='speaker')
            continue
        summing=re.search(r'两(?:项|边|者|笔|方|数|个).{0,3}(?:加起来|合计|合起来)|两项之和',s)
        if summing and i and rows[i-1]['chapter']==r['chapter']:
            prior=facts(rows[i-1]['text']);now=facts(s)
            if len(prior)==2 and len(now)==1 and (len({k[2] for k in prior+now})!=1 or now[0][2]=='%' or abs(sum(v[1] for v in prior)-now[0][1])>=1e-8):
                g.update(hold='原话合计与前两项单位或数值不符，待核对',events=[],handoff=None,needs_review=True,mode='speaker')
                continue
        info={};events=transfer(s);kind='route'
        if not events:
            events=pair(s);kind='pair'
        if not events:
            if g.get('events') and not g.get('relation'):continue
            hits=facts(s)
            if not 1<=len(hits)<=2 or len({h[2] for h in hits})!=1:continue
            unit=hits[0][2]
            if len(hits)==2:
                prefixes=[re.split(r'[，。；,:：]',s[:m.start()])[-1] for m,_,_ in hits]
                from visual import parts
                predicates=[w for w,pos in parts(prefixes[0]) if pos.startswith('v') and len(w)>=2 and all(p.endswith(w) for p in prefixes)]
                if not predicates:continue
            if unit=='%' and len(hits)==2 or len(hits)==1 and unit not in ('%','％') and not re.search(r'亿|万|一共|合计|总共|总计|加起来|共计|合起来|总量|总数',hits[0][0][0]+s):continue
            if any(w in s for w in ('增长','下降','减少','增加','涨幅','上升','比例','下滑','每隔','每个时段')):continue
            kind='readout';events=[];values=[];captions=[];start=0
            for k,(m,n,u) in enumerate(hits):
                pre=s[start:m.start()];start=m.end();role=''
                years=re.findall(DIG+'年',pre)
                if years:role=years[-1]
                elif re.search('第'+DIG+'(?:笔|批|次|组|期|份|轮)',pre):role=re.findall('第'+DIG+'(?:笔|批|次|组|期|份|轮)',pre)[-1]
                elif len(hits)==2:
                    lead=re.split(r'[，。；,:：]',pre)[-1]
                    role=re.sub(r'(?:也|又|分别)?'+re.escape(predicates[-1])+'$','',lead)
                    if not 2<=len(role)<=8:role=''
                events.append(event(s,m[0],m.start(),role or ('读数' if len(hits)==1 else '第'+('一' if k==0 else '二')+'项')))
                values.append(n);captions.append(role)
            if len(events)==1 and prev and prev.get('unit')==unit and r['chapter']==prev['chapter']:
                if len(prev['values'])==2 and summing and abs(sum(prev['values'])-values[0])<1e-8 and unit!='%':
                    kind='sum';info.update(base=prev['values'],from_cue=prev['cue'])
                elif unit=='%' and re.match(r'^[，,]?(是|为|则是|则为)百分之',s) and prev.get('next_year'):
                    events[0]['role']=prev['next_year'];kind='parallel'
                    info.update(base=prev['values'],from_cue=prev['cue'],first=prev['first'])
            years=re.findall(DIG+'年',s[start:])
            chain=dict(unit=unit,chapter=r['chapter'],cue=r['id'],values=values,next_year=years[-1] if len(years)==1 and captions[0] else None,first=events[0]['role'])
            info.update(values=values,unit=unit)
        info.update(kind=kind)
        intent={'route':'追踪对象从谁手里交到谁手里','pair':'用完整称谓并列展示两项','readout':'数值始终与原始单位放在一起','sum':'保留前一段两项，核对单位和加法后合并','parallel':'将两个时间与各自读数对齐'}[kind]
        if kind=='route' and i and book[i-1].get('diagram',{}).get('kind')=='route' and rows[i-1]['chapter']==r['chapter']:
            last=book[i-1]['events']
            inverted=events[0]['label']==last[-1]['label'] or events[-1]['label']==last[0]['label']
            same=events[0]['label']==last[0]['label'] or events[-1]['label']==last[-1]['label']
            flip=not book[i-1]['diagram'].get('reverse',False)
            if same or inverted or re.match('后面|反过来|另一个方向|相反',s):
                info.update(from_cue=rows[i-1]['id'],reverse=flip if inverted or not same else not flip)
        g.update(events=events,mode='action',subject=events[0]['label'],diagram=info,relation=kind,
            aim=intent,gain=intent,handoff=info.get('from_cue'),exit='确定的前项才可带入下一句')
