"""Bind meaning to a checked library after the editorial decisions are locked."""
import re,argparse,copy,math,collections
from pathlib import Path
from source import read,save,fingerprint,sha,probe
from director import norm
from continuity import verify
def library(path):
    if not path:return []
    path=Path(path);root=path.resolve().parent;seen=set();entries=read(path);files={}
    for item in entries:
        f=(root/item['file']).resolve(strict=True)
        if not f.is_relative_to(root) or item['id'] in seen:raise ValueError('重复或越界的素材')
        seen.add(item['id'])
        if f not in files:files[f]=probe(f)
        if item.get('approved') is not True or not item.get('source') or not item.get('rights') or item['sha256']!=files[f]['sha256']:raise ValueError('未授权或已更改 '+str(f.name))
        if files[f]['streams']!=['video']:raise ValueError('需要去声的素材')
        if item.get('grid'):
            k,n,m=item['grid']
            if min(n,m)<1 or not (0<=k<n*m) or item['kind']!='still':raise ValueError('图集区域非法')
        if item['kind']=='video' and files[f]['ms']!=item['ms']:raise ValueError('片段时长改变')
    return entries
def checked_sum(t,n):
    if len(n)!=3:return False
    line=next((v for v in re.split('[。！？]',t) if all(k in v for k in n)),None)
    if not line or re.search('假设|假如|也许|如果|可能|不到|最多|至少|约|大概|多于|超过|负|-',line):return False
    op=re.search('往回推|减去|相减|减掉|加上|合起来',line)
    if not op:return False
    sign=1 if op[0] in ('加上','合起来') else -1
    from decimal import Decimal
    vals=[re.fullmatch(r'(\d+(?:\.\d+)?)(克|公斤|元|秒|毫秒|公里|吨|分钟|毫升|毫米|厘米|千米|米)',x) for x in n]
    if all(vals):
        if len({x[2] for x in vals})!=1:return False
        a,b,c=[Decimal(x[1]) for x in vals]
        return a+sign*b==c
    def number(s):
        if s.isascii() and s.isdigit():return int(s)
        digits='零一二三四五六七八九';s=s.replace('两','二')
        if len(s)==1 and s in digits:return digits.index(s)
        if re.fullmatch('[一二三四五六七八九]?十[一二三四五六七八九]?',s):
            hi,lo=s.split('十');return 10*digits.index(hi or '一')+digits.index(lo or '零')
        raise ValueError()
    def minute(s):
        x,y=s.removesuffix('分').split('点');h=number(x);m=number(y)
        if h>=24 or m>=60:raise ValueError()
        return 60*h+m
    try:return n[1].endswith('分钟') and minute(n[0])+sign*number(n[1][:-2])==minute(n[2])
    except ValueError:return False
def graphic(r):
    t=r['text'];m=r['intent'];words=r['labels'];n=r['numbers']
    if r.get('restore'):return 'restore',r['restore']['terms']
    if m=='recall' and r.get('recurrence'):return 'return',[r['recurrence']['label']]
    if m in ('metric','times'):
        if len(n)>1 and re.search('往回推|减去|相减|减掉|加上|合起来|乘以|除以',t):
            return ('compute' if checked_sum(t,n) else 'instants'),n[:3]
        if len(n)>1:
            units=[re.fullmatch(r'\d+(?:\.\d+)?(%|克|公斤|元|秒|毫秒|倍|公里|吨|度|毫升|人次|毫米|厘米|千米|米)',k) for k in n]
            if all(units) and len(set(u[1] for u in units))==1 and not re.search('约|近|不到|超过|最多|至少|可能|多于|不足|负|-|到|范围|～|—|如果|假设|假如',t):return 'bars',n[:3]
            return 'instants',n[:3]
        if n:return 'value',n[:1]
    if m=='list' and len(words)>1:return 'series',r.get('series_terms',words[:4])
    if m=='chapter':return 'chapter',[]
    if re.search('近.{0,16}远|远.{0,16}近',t) and re.search('眼睛|视觉|距离|移动|远处|近处|视角',t):
        terms=sorted(['近','远'],key=t.index)
        return 'parallax',terms
    if m in ('pair','path') or re.search('左边.{0,24}右边|先把.{1,12}再',t):
        z=t.strip('，。！？')
        if m=='pair' or ('左边' in t and '右边' in t):
            for pat in (r'(左边[^。；]{1,20})[。；，](右边[^。；]{1,20})',r'(一边.{1,14})[。；，](一边.{1,14})',r'([^，。]{2,13})[，。](另一[^，。]{2,12})',r'([^，。]{1,10}在[^，。]{1,6})，([^，。]{1,10}在[^，。]{1,6})'):
                hit=re.search(pat,z)
                if hit:return 'contrast',list(hit.groups())
        for pat in [r'从([^。，]{1,9}?)(?:开|走|搬|送|移|转|流|传)?到(?:达)?([^，。]{1,10})',r'先([^，。]{2,12})，?再([^，。]{2,12})']:
            found=re.search(pat,z)
            if found and not re.search('从头|找到|看到|想到|不到|从不|从未|从来|没有|不曾',z):
                if pat.startswith('从') and not re.search('从[^，。]{1,12}(?:开|走|搬|送|移|转|流|传|跑|飞|运|驶)到|到达|出发|路线|流向|途经|路径',z):continue
                return 'travel',list(found.groups())
    if m=='quote' and re.search(r'(?:说|问|写着|回答|表示)[，：]',t):
        x=re.split(r'(?:说|问|写着|回答|表示)[，：]',t)[-1].strip('，。：“”')
        if 3<=len(x)<=23 and '。' not in x:return 'quote',[x]
    return 'talk',[]
def synthetic(x,proof=False):
    if any(x.get(k) for k in ('generated','illustration','synthetic','is_generated','is_illustration')):return True
    meta=' '.join(str(x.get(k,'')) for k in ('source','rights','role','purpose','origin','kind','type'))
    # A licensed camera shot can illustrate a context. It cannot prove a specific claim.
    if proof and re.search('示意|演示',meta):return True
    return bool(re.search('动效|插画|合成|生成|虚构|动画|imagegen|generated|synthetic|illustration|mockup|animation',meta,re.I))
def original(x,t):
    if synthetic(x,proof=True):return False
    return bool(x.get('verified') is True and x.get('approved') is True and x.get('source') and x.get('rights') and x.get('locator') and x.get('claim_hash')==fingerprint(t))
def sequence(d,items):
    verify(d); shots=[];last={};use=collections.Counter();miss=[];byid={};bytag={};lastpic=None
    for i,b in enumerate(d['beats']):
        r=copy.deepcopy(b);t=r['text'];m=r['intent'];host=r['host'];proof=r.get('request')=='证据待核'
        op,words=graphic(r);score=[];chosen=None;tag=None;tiles=[]
        def candidates(sentence,recall=False):
            for x in items:
                k=x['id'];mch=[a for a in x['keywords'] if a in sentence and len(a.strip())>=2]
                if not mch:continue
                if proof and not original(x,t):continue
                if not proof and x.get('verified'):continue
                label=max(mch,key=lambda a:(len(a),-sentence.index(a)))
                age=i-last.get(k,-100)
                if age<3 and not recall:continue
                val=len(label)*3+min(4,len(mch)-1)*2+int(x['kind']=='video')*2.1+2*(label in r['terms'])-max(0,(15-age)*.32)-1.15*use[k]
                if recall and bytag.get(label)==k:val+=14
                if label==sentence:val+=5
                yield (val,k,label)
        if proof:
            # One verified source must be legible in the actual picture, including numeric claims.
            best=max(candidates(t,True),default=None)
            if best:
                _,chosen,tag=best
                source=next(x for x in items if x['id']==chosen)
                r['document']=dict(source=source['source'],locator=source['locator'],kind=op)
                if op not in ('bars','instants','compute','quote'):words=[]
                use[chosen]+=1;last[chosen]=i
                op='document';host='off'
        elif op in ('series','restore'):
            rows=r.get('restore')
            if rows:
                old=byid[rows['cue']]
                if old['graphic']=='series' and old['words']==words:tiles=old['tiles'][:]
            if not tiles:
                for w in words:
                    best=max(candidates(w,True),default=None)
                    tiles.append(best[1] if best else None)
            for k,w in zip(tiles,words):
                if k:bytag[w]=k;last[k]=i;use[k]+=1
        elif (r.get('request') or m in ('chapter','context','path','pair','quote') or (i==1 and m=='host')) and i>0 and i+1<len(d['beats']):
            score=list(candidates(t,op=='return'))
            if score and op not in ('instants','compute','bars','quote'):
                _,chosen,tag=max(score)
                last[chosen]=i;use[chosen]+=1;bytag.setdefault(tag,chosen)
        if op in ('travel','parallax') and chosen:
            use[chosen]-=1;chosen=tag=None
        if proof and not chosen:
            op='talk';host='full';words=[];tiles=[]
            miss.append(dict(cue=r['id'],reason='须核对同句原件',purpose='证据',phrase=t))
        elif op=='talk':
            if chosen:
                op='cutaway'
                if host=='full':host='small'
            else:
                if r.get('request'):miss.append(dict(cue=r['id'],reason='没有合适或未冷却的画面',purpose='场景',phrase=t))
                host='full'
                if m!='ask' and len(shots)>=2 and all(x['host']=='full' for x in shots[-2:]) and r['headline']:
                    host='wide';words=[r['headline']];op='keyline'
        elif op in ('contrast','instants','compute','travel','series','restore','bars','parallax'):host='small'
        elif op=='chapter':host='off'
        elif op in ('return','quote','value'):host='wide'
        if i in (0,len(d['beats'])-1) and op=='talk':host='full'
        if op=='return':
            prev=byid[r['recurrence']['source']]
            r['origin']=dict(chapter=prev['chapter'],phrase=prev['text'],word=words[0])
        if op=='chapter':
            anchor=d['chapters'][r['chapter']-1]['topic']
            words=[anchor] if anchor in t else []
        r.update(graphic=op,words=words,host=host,asset=chosen,match=tag,tiles=tiles,
                 asset_in=round((use[chosen]-1)*2137) if chosen else 0)
        if op=='talk' and host=='full' and i not in (0,len(d['beats'])-1) and shots and shots[-1]['host']=='full':
            r['tight']=not shots[-1].get('tight')
        r['layer_hash']=fingerprint([r['signature'],op,words,host,chosen,tiles,r.get('origin'),r.get('tight'),r['asset_in']])
        shots.append(r);byid[r['id']]=r
    return dict(input=d['script_hash'],director=fingerprint(d),catalog=fingerprint(items),shots=shots,missing=miss,used=dict(use),graphics=dict(collections.Counter(x['graphic'] for x in shots)),framing=dict(collections.Counter(x['host'] for x in shots)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--director',required=True);p.add_argument('--library');p.add_argument('--out',required=True)
    p.add_argument('--check',action='store_true')
    a=p.parse_args();result=sequence(read(a.director),library(a.library))
    if a.check:
        if read(a.out)!=result:raise ValueError('已绑定的编排或素材被更改')
    else:save(a.out,result)
    print(result['graphics'],result['framing'],len(result['missing']),result['used'])
