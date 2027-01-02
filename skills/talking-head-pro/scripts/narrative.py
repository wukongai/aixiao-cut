"""Program -> chapter -> discourse beat. Scene semantics carry no style, clip or pixel position."""
import re,copy
from pathlib import Path
from source import land,read
LANG=read(Path(__file__).resolve().parents[1]/'references/language.json')['visual']
PATTERNS=[
 ('RECALL','回到刚才|再看前面|还记得|刚才那'),('BREAK','换个角度|先停一下|下一章|接下来再说'),('DOC','公告|文件显示|报道|财报|数据显示|根据|来源于'),
 ('TREND','逐年|趋势|过去.+年|逐月|季度以来'),('TABLE','排名|排行|前[三五十]名|名次'),
 ('PRODUCT','实测|开箱|型号|试用|产品细节'),('ASSEMBLY','零件|组装|封装成|组件|装配'),('ROLE','扮演|充当|角色分别'),
 ('ANALOGY','就像|比作|好比|打个比方'),('MAP','航线|绕过|经过|开往|从.+到.+港|地理位置'),
 ('FLOW','转给|支付给|汇给|借给|流向|流入|转账|贷给'),('PART','扣除|减去|成本|还剩|占比|其中.+%'),
 ('COMPARE','相比|分别是|比.+高|同比|对比|差了'),('MECH','原理|导致|机制|之所以|因为'),('BOARD','第一[个点种步]|第二[个点种步]|[三四五]个方面'),
 ('CHAIN','现场|码头|仓库|生产线|实拍'),('END','所以说|归根结底|总之|答案就是|结论是')]
def infer(text,i,total):
    if i==0 and re.search(r'为什么|怎么|[？?]|竟然',text):return 'HOOK'
    for k,p in PATTERNS:
        if re.search(p,text):return k
    return 'TYPE'
ALLOWED=set('rule title anchor at scene chapter claim purpose op value unit label quote group from to key items ref highlight use subject query asset brief focus source info'.split())
def shots(edl,direct):
    """Multiple independently addressed visual cuts share one subtitle and unbroken utterance."""
    cues=direct.get('cues',{});original={r['id'] for r in edl['lines']}
    if set(cues)-original:raise ValueError('源语句已删除或重命名，需重新绑定')
    used=set(original);rows=[];notes={};aliases={}
    for line in edl['lines']:
        sid=line['id'];cue=cues.get(sid,{})
        if 'shots' not in cue:
            rows.append({**line,'sentence':sid});notes[sid]=cue;continue
        common={k:v for k,v in cue.items() if k!='shots'}
        if not cue['shots']:raise ValueError('没有镜头 '+sid)
        parts=[];aliases[sid]=[]
        for i,source in enumerate(cue['shots']):
            v={**common,**source};key=v.pop('id',None)
            if not key or key in used or not re.fullmatch('[A-Za-z0-9_-]+',key):raise ValueError('镜头 ID 不可为空、重复或包含路径符号')
            used.add(key)
            start=v.pop('src_at',line['src'][0] if not i else None)
            if 'on_word' in v:
                point,alignment=land(line,{'anchor':v.pop('on_word')})
                if alignment!='词级识别':raise ValueError('镜头切点需词级时间或 src_at')
                start=point-line['start']+line['src'][0]
            if type(start)!=int or (not i and start!=line['src'][0]):raise ValueError('首镜应承接句首，后续镜头要有时间')
            aliases[sid].append(key);parts.append((key,start,v))
        for i,(key,start,v) in enumerate(parts):
            end=parts[i+1][1] if i+1<len(parts) else line['src'][1]
            if start>=end or end>line['src'][1]:raise ValueError('镜头越界或交叠 '+key)
            delta=line['start']-line['src'][0]
            rows.append({**line,'id':key,'sentence':sid,'start':start+delta,'end':end+delta,'src':[start,end]})
            if 'anchor' in v and 'at' not in v:
                at,how=land(line,v)
                if how!='词级识别' or not start<=at-delta<end:raise ValueError('子镜头的重音需明确校准 '+key)
                v['at']=at-delta
            notes[key]=v
    opts=copy.deepcopy(direct.get('overrides',{}))
    for parent,children in aliases.items():
        if parent in opts:
            fields=opts.pop(parent)
            for k in children:opts[k]={**fields,**opts.get(k,{})}
    return {**edl,'lines':rows},{**direct,'cues':notes,'overrides':opts}

def segment(edl,direct):
    rows=edl['lines']; cues=direct.get('cues',{}); story=[];ch='opening'
    invalid=set(cues)-{r['id'] for r in rows}
    if invalid:raise ValueError('指令依赖已删或未知语句 '+','.join(sorted(invalid)))
    for i,r in enumerate(rows):
        k=r['id'];note=cues.get(k,{})
        if set(note)-ALLOWED:raise ValueError('未知导演字段 '+str(set(note)-ALLOWED))
        if 'quote' in note and note['quote'] not in r['text']:raise ValueError('原句已变 '+k)
        rule=note.get('rule',infer(r['text'],i,len(rows)))
        if rule not in LANG:raise ValueError('未注册的语法 '+rule)
        ch=note.get('chapter',k if rule=='BREAK' else ch)
        t,method=land(r,note)
        title=note.get('title',note.get('anchor') or re.split(r'[，。；？！]',r['text'])[0][:14] or r['text'][:12])
        beat=dict(id=k,sentence=r.get('sentence',k),text=r['text'],start=r['start'],end=r['end'],chapter=ch,rule=rule,scene=note.get('scene',k),
                  claim=note.get('claim','speech'),title=title,trigger=t,alignment=method,action=LANG[rule]['action'],
                  inferred='rule' not in note,purpose=note.get('purpose',LANG[rule]['trigger']))
        for x in set(note)-set(beat)-{'at'}:beat[x]=copy.deepcopy(note[x])
        if beat['claim'] not in ('speech','hypothesis','verified','opinion','illustration'):raise ValueError('事实类型不明确')
        if beat['claim']=='verified' and not beat.get('source'):raise ValueError('核实的事实需标出可核对出处 '+k)
        story.append(beat)
    chapters=[]
    for c in story:
        if not chapters or chapters[-1]['id']!=c['chapter']:
            chapters.append(dict(id=c['chapter'],question=direct.get('questions',{}).get(c['chapter'],c['purpose']),start=c['start'],ids=[]))
        chapters[-1]['ids'].append(c['id']);chapters[-1]['end']=c['end']
    return {'question':direct.get('question',story[0]['text']),'chapters':chapters,'beats':story}
