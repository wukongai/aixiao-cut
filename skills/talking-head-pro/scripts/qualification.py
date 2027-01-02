"""Conservative assertion scope. A question, an instruction, and a retraction are not equivalent."""
import re
from director import norm
from relations import N

FORBID=re.compile(r'不(?:要|得|可|允许|应该|能)(?:再)?(?:进行|做|执行|操作|尝试|点击|采用|选择)?|切勿|千万别|禁止|严禁|请勿|(?<!分)别(?!(?:人|名|的|处|扭|忘|提|外))|不要照做')
QUESTION=re.compile(r'是否|是不是|能不能|要不要|可不可以|能否|会不会|如果|假(?:如|设)|有人问|难道|万一|未必|(?:要|会|可以|能).{0,20}(?:吗|么)[?？]')
REVERSE=re.compile(r'(?:数字|数据|口径|说|念|记|报|算|写|读|刚才|前面|我)(?:有|搞|写|说|算|看|念|记|读|报)?错(?:误|了)?|更正|纠正一下|口误|改口|应(?:该|当)?为|正确的(?:数字|结果|值)是|(?:不|并非|而非)是?'+N+'[^。！？]{0,9}?(?:而是|是|应该|应为|改成)'+N)
DENIED=re.compile(r'(?:并没|没有|没|从未|并未|不会|不该)(?:有)?(?:这么|这样|那样|那么)(?:干|做|操作|执行|处理)|(?:那|这)(?:样|种做法)?是错的')
def holds(rows):
    from structures import UN
    from series_scope import PERIOD,metric_conflict,VAL,BREAKS
    result={};ranges=[];paragraph='';seq=[]
    for i,r in enumerate(rows):
        raw=r['text'];s=norm(raw)
        ranges.append((len(paragraph),len(paragraph)+len(raw)))
        paragraph+=raw
        values=set(re.findall(r'('+N+r')('+UN+r'|[%％])',re.sub(PERIOD,' ',raw)))
        periods={''.join(x) for x in re.findall(PERIOD,s)}
        seq.append((values,periods))
        samples=[re.match(VAL,re.sub('^'+BREAKS,'',body)) for body in re.split(PERIOD,raw)[3::3]]
        if len(periods)>1 and len({v[2] for v in samples if v})>1:
            result[i]='时点的数值单位不一致，先核实比较口径'
        if len(periods)>1 and metric_conflict(raw):
            result[i]='时点的指标不一致，不能用同一条趋势线'
        if DENIED.search(s):
            for j in (i-1,i):
                if j>=0:result[j]='说话人撤回了动作，保留语气并核实'
        if REVERSE.search(s) or i and REVERSE.search(norm(rows[i-1]['text'])[-14:]+s[:18]) and not REVERSE.search(norm(rows[i-1]['text'])):
            result[i]='原话包含修正，核对有效版本再作图'
            for j in range(i-1,max(-1,i-8),-1):
                prior,marks=seq[j]
                if not prior and not marks:continue
                if prior&values or periods&marks or not values or j==i-1:
                    result[j]='先前数值可能已被更正，禁止沿用旧图'
                    if prior&values or periods&marks:break
    # Keep a list after a negative imperative within its sentence, including a colon or a wrap.
    for m in re.finditer(r'[^。！？!?；;]+[。！？!?；;]*',paragraph):
        text=m[0]
        for pattern,reason in ((FORBID,'禁止或劝阻语境，不能展示为正向步骤'),(QUESTION,'问题或假设，待确认动作是否成立')):
            match=pattern.search(text)
            if not match:continue
            lo=m.start()+match.start()
            for j,(a,b) in enumerate(ranges):
                if b>lo and a<m.end():result.setdefault(j,reason)
    return result

def guard(rows,book):
    flags=holds(rows)
    for i,why in flags.items():
        g=book[i]
        g.update(hold=why,needs_review=True,events=[],mode='speaker',subject='讲述者',aim='核实原句成立的条件',gain=why,handoff=None,exit='等待核实')
    for i,g in enumerate(book):
        if g.get('handoff') and i-1 in flags:g['handoff']=None
        if i and i in flags:book[i-1]['next']='保留原语气'
    return book
