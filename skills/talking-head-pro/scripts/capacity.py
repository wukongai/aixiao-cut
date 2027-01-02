"""Time-bucket flow, stable operation, no starting stock or transit time. Independent of artwork."""
import math,copy
from source import save,read
from pathlib import Path

def qty(x):
    if type(x) is not int or x<0:raise ValueError('按完整件计数，数量必须非负整数')
    return x
def solve(spec):
    if not spec.get('unit') or not spec.get('period'):raise ValueError('缺单位或时段')
    if set(spec)-{'unit','period','demand','stations','cases','assumption'}:raise ValueError('未知模型字段')
    if spec.get('assumption')!='steady':raise ValueError('需明确稳态时段，期初无积压，不含工位间延时')
    d=qty(spec['demand']);points=spec['stations']
    if len(points)<2 or len({x['id'] for x in points})!=len(points):raise ValueError('工位过少或重复')
    for x in points:
        if 'unit' in x and x['unit']!=spec['unit']:raise ValueError('工位单位不统一')
        if not x['name'] or not x['waiting']:raise ValueError('缺工位名或等待物')
    initial={x['id']:qty(x['cap']) for x in points}
    cases={};scope=max(d,max(initial.values()))
    for c in spec['cases']:
        key=c['id'];parent=c.get('from')
        if key in cases or (parent and parent not in cases):raise ValueError('方案重名或前序方案不存在')
        caps=dict(cases[parent]['caps'] if parent else initial)
        if set(c.get('set',{}))-set(caps):raise ValueError('不存在的工位')
        caps.update({k:qty(v) for k,v in c.get('set',{}).items()})
        scope=max(scope,max(caps.values()))
        incoming=d;stations=[]
        for p in points:
            out=min(incoming,caps[p['id']])
            stations.append(dict(id=p['id'],name=p['name'],capacity=caps[p['id']],inflow=incoming,actual=out,wait=incoming-out,spare=caps[p['id']]-out,waiting=p['waiting']))
            incoming=out
        if sum(s['wait'] for s in stations)+incoming!=d:raise AssertionError('数量不守恒')
        gain=incoming-cases[parent]['output'] if parent else 0
        for field,val in [('output',incoming),('gain',gain),('queue',d-incoming)]:
            if field in c.get('expect',{}) and c['expect'][field]!=val:raise ValueError('口播预期与计算冲突 '+key+' '+field)
        cases[key]=dict(id=key,label=c['label'],parent=parent,caps=caps,demand=d,stages=stations,output=incoming,gain=gain,queue=d-incoming,unit=spec['unit'],period=spec['period'])
    if not cases:raise ValueError('方案为空')
    for c in cases.values():c['max']=max(1,scope)
    return cases
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();save(a.out,solve(read(a.data)))
