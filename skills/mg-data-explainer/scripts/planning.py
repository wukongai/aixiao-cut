"""Validate the host's content plan and derive chart metrics from the inputs."""
import re
import math
from decimal import Decimal
from copy import deepcopy
from style import ensure,scene

def lines(text):
    result=[]
    for s in re.findall(r'[^！？。；\n]+[！？。；]?|\n',text):
        s=s.strip()
        while len(s)>19:
            j=max(s.rfind(c,0,19) for c in '，、：； ')
            split=j+1 if j>5 else 16
            result.append(s[:split])
            s=s[split:].strip()
        if s:result.append(s)
    return result

def quick(text,code):
    parts=lines(text)
    pairs=re.findall(r'(\d+(?:\.\d+)?)\s*(分钟|小时|秒|亿元|万元|元|台|吨|人|件|次|公里|毫升|千克|%)',text)
    if len(pairs)==2 and scene(code)=='chart':
        (x,u),(y,v)=pairs
        ensure(u==v,'两项单位不一致，先统一口径')
        chunks=re.split(r'[，。；,!?！？、\n]',text)
        names=[]
        for part in chunks:
            hit=re.fullmatch(r'\s*([^\s\d，。]{1,9}?)(?:一共|共|各|卖出|售出|卖了|售出过|订了|卖|有|剩下|剩|需要|用时|用了|为|是|共计|约|[:：])?\s*\d+(?:\.\d+)?\s*'+re.escape(u)+r'\s*',part)
            if hit:names.append(hit[1])
        ensure(len(names)==2 and len(set(names))==2,'先按原稿确认两个对象名称，再用制作单出图')
        return dict(kind='pair',title='两组数据对比',unit=u,labels=names,values=[float(x),float(y)],lines=parts,source='按提供数据计算')
    if scene(code)=='explain':
        raise ValueError('先由宿主根据内容为原理解说安排动作，不能用静态文字代替')
    raise ValueError('请按原稿提取对象与数值或导入数据表，不能猜测缺失项')

def valid_num(x):
    return type(x) in (int,float) and math.isfinite(x) and 0<=x<=1e16
def strings(items,n=20):
    return isinstance(items,list) and all(isinstance(s,str) and 0<len(s.strip())<=n for s in items)
def validate(raw):
    s=deepcopy(raw);k=s['kind'];words=s['lines'];n=len(words)
    ensure(1<=n<=99 and strings(words,23),'请先按语义分成简短的同步字幕')
    ensure(strings([s['title']],16),'请缩短标题')
    ensure(isinstance(s.get('source',''),str) and len(s.get('source',''))<=42,'请简化出处')
    if 'spoken' in s:ensure(len(s['spoken'])==n and strings(s['spoken'],56),'口播稿和字幕必须逐句对应')
    ensure(all(valid_num(x) and 1<=x<n+1 for x in s.get('beats',{}).values()),'动作应绑定已有字幕')
    if k in ('series','pair'):
        names=s['labels'];m=len(names)
        ensure(strings([s['unit']],12) and strings(names,9) and len(set(names))==m,'请核对单位、对象名和重名')
    if k=='series':
        rows=s['rows']
        ensure(2<=m<=6 and 2<=len(rows)<=160 and s.get('source'),'请输入来源和 2 至 6 组年度数据')
        ensure(all(isinstance(r,list) and len(r)==m+1 and type(r[0]) is int and all(valid_num(v) for v in r) for r in rows),'检查年份、缺失值和负数，缺项不可补零')
        a=rows[0][0];b=rows[-1][0]
        ensure([r[0] for r in rows]==list(range(a,b+1)),'年份有缺失、重复或乱序，请先核实')
        ensure(type(s.get('digits',2)) is int and 0<=s.get('digits',2)<=4,'小数位数不合适')
        totals=[sum(Decimal(str(v)) for v in r[2:]) for r in rows]
        s['totals']=list(map(float,totals))
        crossing=next((i for i in range(1,len(rows)) if Decimal(str(rows[i][1]))>totals[i] and Decimal(str(rows[i-1][1]))<=totals[i-1]),None)
        s['cross']=a+crossing if crossing else None
        s.pop('gapLabel',None)
        if s.get('gapUnit') and crossing:
            d=(totals[crossing-1]-Decimal(str(rows[crossing-1][1])))*Decimal(str(s['gapScale']))
            ensure(d>=0 and strings([s['gapUnit']],7),'请检查量级换算')
            s['gapLabel']=f"还差约 {round(d,int(s.get('gapDigits',0))):,.0f} "+s['gapUnit']
        if s.get('ratio'):ensure(type(s['ratio']) is int and 2<=s['ratio']<=10,'分段数请用 2 到 10 的整数')
        s.setdefault('combine',False)
        if s['combine']:ensure(strings([s.get('group','')],10),'组合项需注明合计名称')
        ensure(0<max(max(r[1:]) for r in rows),'请提供非零序列')
        anchors=s.setdefault('anchors',[[1,a],[max(1.85,n),b]])
        ensure(anchors[0][1]==a and anchors[-1][1]==b and all(
            1<=i<j<n+1 and a<=x<=y<=b for (i,x),(j,y) in zip(anchors,anchors[1:])),
            '请按时间顺序绑定数据首尾和关键年份')
        def nice(v):
            p=10**math.floor(math.log10(v))
            return min(vv*p for vv in [1,1.2,1.5,2,2.5,3,4,5,6,7,8,9,10,12] if vv*p>=v)
        s['ceiling']=nice(max(max(s['totals']),max(r[1] for r in rows)))
        s['max']=max(max(r[1:]) for r in rows)
        if s['combine']:
            join=s.get('beats',{}).get('join')
            ensure(join and join<n and any(i<=join for i,y in anchors),'请指定合并的讲解位置')
            upper=next((math.ceil(y) for i,y in anchors if i>=join),b)
            s['max']=max(.001,max(max(r[1:]) for r in rows if r[0]<=upper))
        s['ticks']=[a+round(j*(b-a)/min(5,b-a)) for j in range(min(5,b-a)+1)]
    elif k=='pair':
        v=s['values']
        ensure(m==len(v)==2 and all(valid_num(x) for x in v) and max(v)>0,'对比需要同一单位的两项数值')
        s['factor']=max(v)/min(v) if min(v)>0 else None
        s['delta']=float(abs(Decimal(str(v[0]))-Decimal(str(v[1]))))
    elif k=='conversion':
        p,q=s['rates']
        ensure(all(valid_num(x) and x>0 for x in [p,q,s['price'],s['quantity']]) and type(s['quantity']) is int and s['quantity']<=12,'汇率和单价应为正，数量限 1 至 12 件')
        ensure(strings([s['unit'],s['base'],s['object']],6),'标明两种计价单位和对象')
        s['total']=s['quantity']*s['price']
        s['outcomes']=[s['total']/r for r in (p,q)]
    elif k=='dissect':
        a,b=s['legs']
        ensure(all(type(x) is int and 0<x<=50 for x in (a,b)) and .22<=a/b<=4.5,'拼图需要两个比例适中的正整数直角边')
        s['area']=a*a+b*b;s['hyp']=math.hypot(a,b)
    elif k=='spatial':
        from spatial import validate_motion
        validate_motion(s)
    elif k=='sequence':
        ensure(len(s['steps'])==n and strings([u['label'] for u in s['steps']],13),'每句安排一个可读的状态')
        for step in s['steps']:
            ensure(step.get('icon') in ['node','chair','coin','gear','wave','light','file','network'],'未知图形，请核对分镜')
            ensure(step.get('action','pass') in ['pass','split','merge','filter','pulse'],'未知动作')
    else:raise ValueError('当前内容请拆成关系、变换或时序后再作图')
    return s
