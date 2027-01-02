"""Persistent scene versions, typed reducers, causality and time-independent entity keys."""
from decimal import Decimal
from source import fingerprint
from copy import deepcopy
import math
def num(x):
    if type(x) not in (int,float) or not math.isfinite(x):raise ValueError('数值必须为有限数字')
    return x
def plus(a,b):
    return float(Decimal(str(a))+Decimal(str(b)))
def state_graph(beats):
    snapshots={};last={};out=[];review=[];ranges={}
    for c in beats:
        k=c['id'];s=c['scene'];rule=c['rule'];action=c.get('op','restore' if rule=='RECALL' else 'hold')
        if not isinstance(s,str) or not s:raise ValueError('场景 ID 为空')
        ref=c.get('ref',last.get(s))
        if ref and ref not in snapshots:raise ValueError('只允许引用已经出现的场景版本 '+str(ref))
        if action in ('fork','restore','replace') and not ref:
            if c['inferred'] and action=='restore':
                review.append([k,'需要定位回看的对象']);action='hold'
            else:raise ValueError('回看、分支或替换缺少已有版本 '+k)
        if action=='fork' and (not c.get('ref') or s in last or c['claim']!='hypothesis'):raise ValueError('假设需要新场景、原版本及假设标识')
        if action in ('open','metric','add','subtract','fork','replace') and c.get('anchor'):
            import re
            tokens=re.findall(r'[0-9]+(?:[.][0-9]+)?',c['anchor'])
            if len(tokens)==1 and abs(num(c['value']))!=float(tokens[0]):raise ValueError('数值与锚词不一致 '+k)
        if ref and snapshots[ref]['scene']!=s and action not in ('fork','restore'):raise ValueError('不同场景需明确建立分支 '+k)
        if ref and action=='restore' and s!=snapshots[ref]['scene'] and 'scene' in c:
            if s==k:s=snapshots[ref]['scene']
            else:raise ValueError('回看必须保持原对象')
        base=deepcopy(snapshots[ref]['after']) if ref else dict(root=s,kind='title',unit='',items=[],links=[],hypothesis=False)
        st=deepcopy(base)
        if c.get('unit') and st['unit'] and st['unit']!=c['unit']:raise ValueError('单位或口径冲突 '+k)
        if not st['unit']:st['unit']=c.get('unit','')
        if c['claim']=='hypothesis':st['hypothesis']=True
        label=c.get('label',c['title']);ident=c.get('key',k);foc=c.get('highlight')
        def ensure(t):
            if st['kind'] not in ('title',t):raise ValueError('跨图形语义冲突 '+s)
            st['kind']=t
        def add(id,name,val=None):
            if any(z['id']==id for z in st['items']):raise ValueError('实体重复 '+str(id))
            st['items'].append(dict(id=id,label=name,v=val))
        if action in ('open','add','subtract','replace','fork','metric'):
            if not st['unit']:raise ValueError('数值缺少单位 '+k)
            v=num(c['value'])
            if action in ('fork','replace'):
                matches=[i for i in st['items'] if i['id']==ident]
                if not matches:raise ValueError('替换的分项不存在 '+str(ident))
                matches[0]['v']=v
            elif action=='metric':
                ensure('series' if rule=='TREND' else 'bars')
                add(ident,label,v)
            else:
                ensure('balance')
                if (action=='open')!= (len(st['items'])==0):raise ValueError('需且仅需一笔期初 '+s)
                if action=='subtract' and v<0:raise ValueError('减项请传正数，避免重复取反')
                add(ident,label,-v if action=='subtract' else v)
            foc=ident
        elif action=='edge':
            ensure('route' if rule=='MAP' else 'network')
            a=c['from'];b=c['to']
            if not a or not b or a==b:raise ValueError('箭头缺少方向 '+k)
            for x in [a,b]:
                if not any(i['id']==x for i in st['items']):add(x,x)
            st['links'].append(dict(src=a,dst=b,text=c.get('label',''),id=k))
            foc=b
        elif action=='list':
            ensure('layers' if rule=='ASSEMBLY' else 'steps')
            for idx,item in enumerate(c.get('items',[label])):
                add(ident if idx==0 else ident+'-'+str(idx),item);foc=st['items'][-1]['id']
        elif action not in ('hold','restore'):raise ValueError('未知动作 '+action)
        if foc and foc not in {x['id'] for x in st['items']}:raise ValueError('焦点找不到 '+foc)
        if st['kind']=='balance':
            val=0
            for x in st['items']:val=plus(val,x['v']);x['balance']=val
            st['total']=val
        if st['kind'] in ('series','bars','balance'):
            nums=[x['v'] for x in st['items']]+[x['balance'] for x in st['items'] if 'balance'in x]
            l,h=ranges.get(st['root'],(0,0));ranges[st['root']]=[min([l]+nums),max([h]+nums)]
        if action=='hold' and st['kind']=='title' and rule in ('FLOW','TREND','COMPARE','PART','TABLE','ASSEMBLY','MECH','BOARD','MAP','ANALOGY','ROLE'):
            review.append([k,'尚无结构化数据，保留讲述，不能计为完成图解'])
        if len(st['items'])>6:review.append([k,'内容超过单屏容量，拆成子场景或指定滚动窗口'])
        v=dict(id=k,scene=s,op=action,depends=[ref] if ref else [],before=base,after=st,focus=foc,version=fingerprint(st))
        snapshots[k]=v;out.append(v)
        if action!='restore' or s not in last:last[s]=k
    for v in out:
        v['scale']=ranges.get(v['after']['root'])
    return out,review
