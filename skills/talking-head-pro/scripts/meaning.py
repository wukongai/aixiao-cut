"""Optional host reading after first read. Only quoted relations, no supplied clocks, scene geometry or resource paths."""
from pathlib import Path
import re
from source import read,fingerprint
from director import norm
from qualification import holds

def validate(d,payload):
    from reader import accepted
    if not isinstance(payload,dict) or set(payload)!={'input','rows'} or payload['input']!=d['script_hash'] or not isinstance(payload['rows'],list):raise ValueError('理解结果应绑定本次口播')
    held=holds(d['beats'])
    pairs={b['id']:b['text'] for i,b in enumerate(d['beats']) if i not in held and b.get('request')!='证据待核'}
    found={}
    for q in payload['rows']:
        if not isinstance(q,dict) or set(q)!={'cue','aim','gain','events'}:raise ValueError('只接收观众理解目标、信息增量和原话动作')
        k=q['cue']
        if k not in pairs or k in found:raise ValueError('编号重复、未知或仅可核实的句子')
        if not all(isinstance(q[v],str) and 1<=len(q[v])<=42 for v in ('aim','gain')):raise ValueError('需要简明的理解目标和增量')
        ev=q['events']
        if isinstance(ev,dict) and set(ev)=={'contrast'}:
            two=ev['contrast'];t=pairs[k]
            if not isinstance(two,list) or len(two)!=2 or not all(isinstance(s,str) and norm(s)==s and 2<=len(s)<=11 and t.count(s)==1 and norm(t).count(s)==1 for s in two):
                raise ValueError('并置要求同段两个唯一的原话短语')
            left,right=two
            if t.index(left)+len(left)>t.index(right) or re.search(r'[?？%％\d]|没有|并非|不|未|如果|可能|更正|假设|听说|禁止|切勿',t):
                raise ValueError('只并列原文中顺序已确定的肯定陈述')
            found[k]=dict(aim=q['aim'],gain=q['gain'],events=[],pair=['contrast',two],authority='host')
            continue
        if not isinstance(ev,list) or not 1<=len(ev)<=4:raise ValueError('每段只接收一到四个有原话依据的动作')
        steps=[]
        for v in ev:
            if not isinstance(v,dict) or set(v)!={'object','target','verb','operation'}:raise ValueError('需要来源明确的动作')
            step=accepted(pairs[k],v)
            if step and v['target'] and pairs[k].index(v['target'])<pairs[k].index(v['verb']):raise ValueError('目标需在动词后出现')
            if not step or (steps and step['at']<=steps[-1]['at']):raise ValueError('动作顺序、肯定范围或对象未能对回原句')
            steps.append(step)
        found[k]=dict(aim=q['aim'],gain=q['gain'],events=steps,authority='host')
    if not found:raise ValueError('未提供可核对的理解结果')
    return found

def overlay(out,d,assist):
    where=Path(out)/'reading.json'
    if not where.is_file():return assist
    if where.is_symlink():raise ValueError('拒绝引用外部解释文件')
    return {**assist,**validate(d,read(where))}
