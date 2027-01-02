"""Only exposed statements may enter a return shot. Keep alternative accounts and units separate."""
from collections import Counter
from pathlib import Path
import json, re,copy,argparse
from source import fingerprint,read,save
def match(expr,s):return bool(re.search(expr,s))
def terms_of(t):return {a for a in t if len(a)>=2}
def recognized_group(r):
    s=r['text'];labs=list(dict.fromkeys(r['terms']))
    if len(labs)<2:return False
    if match('分别是|分为|包括|依次是|一种是.{2,18}另一种是|一是.{2,16}二是',s):return True
    if len(labs)<3:return False
    parallel=len(re.findall(r'(?:^|[，。 、：]|还有)一[张扇只双个盒条根座间种台部辆项位枚件块本]',s))
    return bool(s.count('、')>=2 or parallel>=3 or (match('记住|接下来|先把|下面|首先|分成',s) and match('[二两三四五六23456][样项种件类步组]',s)))
def refine(d):
    beats=d['beats'];byid={x['id']:x for x in beats}
    for a in beats:a.pop('restore',None)
    groups=[];promised=0
    for i,r in enumerate(beats):
        if not recognized_group(r):continue
        ts=[t for t in r['terms'] if t in d['history'] or r['text'].count('、')>=2]
        enum=next((x for x in re.split('[，。！？；]',r['text']) if x.count('、')>=2),None)
        if enum:
            values=re.sub('^.*?(?:记住|包括|依次是|分别是|分为)','',enum).split('、')
            last=re.split('(?:以及|还有|和|与|及)',values[-1])
            if len(last)>1 and all(any(v in unit for v in ts) for unit in last):
                values=values[:-1]+last
            ts=[max((v for v in ts if v in item),key=len,default='') for item in values]
            ts=[v for v in ts if v]
        if len(ts)<2 or (len(ts)<3 and not match('分别是|分为|包括|依次是|一是.{2,16}二是',r['text'])):continue
        strength=2*int(len(ts)>=3)+3*int(match('三样|几[件样]|接下来|先把|记住|以下|分别|分为|包括',r['text']))+sum(t in ''.join(b['text'] for b in beats[-10:]) for t in ts)
        g=dict(terms=ts[:4],cue=r['id'],ch=r['chapter'],id='G%02d'%(len(groups)+1),weight=strength)
        groups.append(g);r['series_id']=g['id'];r['series_terms']=g['terms']
    # A recall is an editorial decision. A word match alone only updates the ledger.
    focus=None;until=-1;window_ch=None;lastuse={};revisits=[];review=[]
    for i,r in enumerate(beats):
        t=r['text'];c=r['chapter'];labels=r['terms'];headline=r['headline'];original=r['intent']
        upcoming=''.join(v['text'] for v in beats[i:i+3] if v['chapter']==c)
        explicit=match('还记得|刚才|开头|一开始|最初|重新|提到过|之前|上次|回到|再看|说回|刚说|前面|第一[次个]|原先|当初',t)
        def setmode(k,m,why):r.update(intent=k,host=m,why=[why])
        if i>until or window_ch!=c:focus=None
        eligible=[g for g in groups if g['ch']<c and any(t1 in t for t1 in g['terms'])]
        def score(g):return sum(v in upcoming for v in g['terms'])*5+g['weight']-g['ch']*.08
        best=max(eligible,key=score,default=None)
        if best and (explicit or sum(v in upcoming for v in best['terms'])>=2) and (not focus or score(best)>score(focus)):
            focus=best;until=i+3;window_ch=c
        ref=r.get('recurrence')
        if ref and not focus:
            # A reused noun is a candidate only. Prefer two independent nouns shared in the same
            # statement, or a direct reference followed by the word it explicitly names.
            w=ref['label']
            def shared(old):
                return {v for v in set(old['terms']).intersection(labels) if v!=w and w not in v and v not in w}
            prior=[a for a in beats[:i] if a['chapter']<c and w in a['terms']]
            old=max(prior,key=lambda a:(len(shared(a)),a['offset']),default=None)
            direct=match(r'(?:记得|回到|前面提到|刚才说的|重新看|再看|说回)[^，。！？]{0,7}'+re.escape(w),t)
            if old and (shared(old) or direct):
                ref['source']=old['id'];ref['from_ch']=old['chapter']
                ref['context']=sorted(shared(old));ref['direct']=direct
            else:
                review.append(dict(target=r['id'],word=w,source=ref['source'],reason='同词缺少共同语境，留在索引'))
                ref=None
        if focus and any(v in t for v in focus['terms']) and i<=until:
            r['restore']=copy.deepcopy(focus)
            r['highlights']=[v for v in focus['terms'] if v in t]
        if (i<2 or i==len(beats)-1) and not (r.get('series_id') or len(r['numbers'])>=2 or match('左边.{0,22}右边|先.{1,13}再',t)):continue
        if original=='chapter':continue
        if original=='path' and (match('找到|看到|从头到尾|从来没有|从未|从小|从前|一句话',t) or not match('从.{1,15}(?:送到|走到|流到|搬到|转到|移到|到达|到)|先.{1,16}再|到达|流向|途经|交给|传到|穿过|出发|转给|传递|经由',t)):
            original='context'
            setmode('context','small','原话只有叙事顺序，避免推断对象之间的关系')
        if 'restore' in r:
            setmode('recall','small','回到同一组已出现的对象，按原序逐项回应')
            revisits.append(r['id'])
        elif r.get('series_id') and len(labels)>=2:
            setmode('list','wide','分组保存，再次提到时恢复位置')
        elif len(r['numbers'])>=2:
            setmode('times','small','读数分列。相对次序按原话，不把相对时间当年份')
        elif r['ask'] and (not explicit or not ref):
            setmode('ask','full','让讲述者提问，暂不揭晓')
        elif ref and not focus and (explicit or (c-ref['from_ch']>=1 and i-lastuse.get(ref['entity'],-30)>19 and r['claim']=='原稿陈述' and len(revisits)<c*2)):
            setmode('recall','wide','跨节重遇，显式回看或长间隔后比较原话')
            lastuse[ref['entity']]=i;revisits.append(r['id'])
        elif r['numbers'] and r['claim']=='原稿陈述':
            setmode('metric','wide','原位揭示量值，不重新解释')
        elif original in ('list','recall') or match('左边.{0,21}右边|一边.{1,20}一边|两种|分别|对照|相比|相反|对比|区别|两条|一个人.{0,14}另一个',t):
            if len(labels)>1 and match('一边|两[次条种组个]|右边|相反|对比|左边|另一|不同|之间|相比',t):setmode('pair','wide','两项对照，保留原话')
            elif len(labels)>1 and match('从.{1,15}到|先.{1,15}再|交给|经过|出发|过了|到达|拐个弯|转到|换成',t):setmode('path','small','按提及顺序连接，不推断地理位置')
            elif r['claim']=='待核实':setmode('host','full','未确认的可能性保留语气')
            elif len(labels)>0:setmode('context','small','普通再提只找语义素材，不做强制回扣')
            else:setmode('host','full','回到原话')
        if r['intent']=='quote' and not match('说[，：]|问[，：]|写着|写的|一句|原话|回答|表示|告诉',t):
            setmode('context','wide','回忆可用环境素材，避免误引人物')
        if r['intent']=='ask' and not r['ask']:setmode('host','full','判断句回到人物')
        if r['intent']=='context' and i>0 and beats[i-1]['intent']=='context' and beats[i-1]['host']=='small':r['host']='off'
    d['groups']=groups;d['rendered_callbacks']=revisits;d['ambiguous']=review
    # Global questions and their possible responses remain quotes, never external facts.
    for q in d['questions']:
        if q.get('reply') and (byid[q['reply']]['claim']!='原稿陈述' or not set(q['terms'])&set(byid[q['reply']]['terms'])):
            q.pop('reply',None);q.pop('reply_ch',None);q['disposition']='保留开放状态'
    req=[]
    for i,r in enumerate(beats):
        who=r['terms'];s=r['text']
        if r.get('request')=='证据待核' or match('据报道|数据来源|新闻|根据.{0,12}(?:报告|财报|公告|年报|季报|原文|公报|研报)|(?:财报|年报|公报|统计数据|季报|监管文件|报告|研究|调查)(?:称|指出|显示|披露|表明|记载)|权威统计|法院认定|官方披露|公告显示|法规规定|法律规定|现场视频|现场录像|原始文件|原版截图|据.{1,8}(?:统计|公布|披露)',s):
            r['request']='证据待核'
        elif who and (r['intent'] in ('context','quote','recall','pair','path','list','chapter','metric') or r.get('request')):r['request']='场景示意'
        if r.get('request'):
            req.append(dict(cue=r['id'],purpose=r['request'],subjects=who,excerpt=s,kind='原件' if r['request']=='证据待核' else '实拍或原创示意',missing='保留讲述者与缺项，不作证据'))
    d['requests']=req
    d['numeric_ledger']=[]
    for b in beats:
        for number in b['numbers']:
            d['numeric_ledger'].append(dict(key=b['id'],chapter=b['chapter'],value=number,phrase=b['text'],status=b['claim']))
    stable={}
    for ch in d['chapters']:
        active=[b for b in beats if b['chapter']==ch['id']]
        ch['open_questions']=[q['id'] for q in d['questions'] if q['chapter']<ch['id'] and q.get('reply_ch',9999)>=ch['id']]
        # Only past appearances, no future membership in chapter input.
        ch['carry']=[v['label'] for v in ch['prior']]
        ch['labels']=[v for v in ch['keywords'] if v in active[0]['text']]
        ch['topic']=next(iter(ch['labels']),next(iter(active[0]['terms']),str(ch['id'])))
        ch['entry_digest']=fingerprint(stable)
        ch['visible_callbacks']=[v['id'] for v in active if v['intent']=='recall']
        for b in active:
            for word in b['terms']:
                if word not in d['history']:continue
                event=dict(cue=b['id'],chapter=b['chapter'],status=b['claim'],phrase=b['text'])
                stable.setdefault(word,[]).append(event)
            b['depends']=list(dict.fromkeys([b['id']]+([b['restore']['cue']] if b.get('restore') else [])+([b['recurrence']['source']] if b['intent']=='recall' and b.get('recurrence') else [])))
            b['signature']=fingerprint({k:b.get(k) for k in ('intent','host','text','numbers','depends','labels','highlights')})
        ch['exit_digest']=fingerprint(stable)
        ch['exit_state']={k:dict(first=a[0]['cue'],last=a[-1]['cue'],mentions=len(a),stance=a[-1]['status']) for k,a in stable.items()}
    verify(d)
    return d
def verify(d):
    seen=set();keys={r['id']:r for r in d['beats']}
    for r in d['beats']:
        if r['id'] in seen:raise ValueError('重复片段')
        if not set(r['depends'][1:])<=seen:raise ValueError('依赖指向未来')
        if 'restore' in r:
            src=keys[r['restore']['cue']]
            if src['chapter']>=r['chapter'] or any(v not in src['text'] for v in r['restore']['terms']):raise ValueError('未出现的对象不能回放')
        seen.add(r['id'])
    for i,c in enumerate(d['chapters']):
        if i and c['entry_digest']!=d['chapters'][i-1]['exit_digest']:raise ValueError('章间状态断开')
    return True
def diff(a,b):
    verify(a);verify(b)
    x,y=({z['id']:z for z in v['beats']} for v in [a,b])
    fresh=set(y)-set(x)
    changed={i for i in x.keys()&y.keys() if x[i]['signature']!=y[i]['signature']}
    affected=set(fresh|changed)
    for r in b['beats']:
        if set(r['depends'])&affected:affected.add(r['id'])
    return dict(added=sorted(fresh),deleted=sorted(set(x)-set(y)),changed=sorted(changed),dependent=sorted(affected-changed-fresh),reusable_visuals=sorted(set(y)-affected),retime=a['script_hash']!=b['script_hash'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('before','after','out'):p.add_argument('--'+key,required=True)
    v=p.parse_args();save(v.out,diff(read(v.before),read(v.after)))
