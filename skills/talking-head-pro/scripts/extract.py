"""Conservative single-unit quantity grammar. Inference is reviewed before release."""
import re
VALUE=re.compile(r'(?<![\d.])([+-]?\d+(?:\.\d+)?)\s*(亿元|万元|小时|分钟|公斤|千克|毫升|美元|名额|工位|席位|元|件|台|次|个|人|吨|米|秒|天|托|本|张|辆|箱|份|席|支|瓶|套|块|包|棵|只|间|把|桶|袋|条|位)')
MINUS='扣除|扣掉|减去|支出|用掉|消耗|卖出|借走|借出|领走|发出|发走|售出|转出|报废|出库|预留|封闭|运走|离开|退场|发放|取走|花掉'
PLUS='增加|加上|入库|补进|购入|还回|归还|退回|补充|添置|新增|退还|回收|补回|收到|转入|入场|补货|归队|入场'
OPEN='起始|期初|起初|开始|原有|本来|预算|收入|开局|初始库存|最初|总计|一共有|共有|现有|总量|原先|现存|库存'
MOVE=re.compile('(?:先|又|再|然后|接着|后来|最后|随后|其中|临时|现在|已经|还|总共|首先|只|一共)*('+MINUS+'|'+PLUS+')(?:了|掉了|了共)?([^，。！、]{0,8})')
def derive(rows):
    result={};ledger=None;last=None;past={}
    for r in rows:
        k=r['id'];txt=r['text'].strip(' ，。！；')
        if re.search('另一|换个|下一家|重新计算|新一轮',txt):ledger=None;last=None
        found=list(VALUE.finditer(txt))
        if not found and last and re.search('回到刚才|再回刚才|再看前面|回看原|回到那张|调回刚才',txt):
            result[k]=dict(scene=ledger[0],op='restore',ref=last,rule='RECALL',title='回看原表',quote=txt)
            continue
        if len(found)!=1 or re.search('可能|至少|≥|大约|约有|不到|近似|超过|接近|最多|不是|并非|不能|没有|尚未|不再|未扣|不扣|不减|不加|增长率|至多|大概',txt):continue
        m=found[0];unit=m[2];val=float(m[1]);head=txt[:m.start()].strip('，： ')
        conditional=bool(re.match('如果|假设|假如|若是|要是|倘若',head))
        head=re.sub(r'^(?:如果|假设|假如|若是|要是|倘若|设定)','',head)
        tail=txt[m.end():].strip()
        if re.search(r'\d',head) or val<0:continue
        if conditional:tail=re.sub(r'[，,]?(?:结果|那|会|还|最后|能|可以|会有|余量|剩下|余额).*[?？]$','',tail)
        if not re.fullmatch(r'(?:书|货|产品|商品|空位|车|设备|空托位|座位|名额|纸)?',tail):continue
        initial=re.fullmatch('('+OPEN+')(?:为|是|共|有)?(.*)',head)
        start=re.fullmatch(r'[^，。；]{1,10}?(?:今早|早上|一开始|起初|开门时|目前|原来|原本|原先|现在|最初|共有|总共|初始|原|现)有?',head)
        move=MOVE.fullmatch(head)
        if initial or start:
            ledger=('balance-'+k,unit);past={}
            label=(initial[2] or initial[1]) if initial else '期初';op='open'
        elif move and ledger and ledger[1]==unit:
            verb=move[1];label=move[2].strip('的 ') or verb
            op='add' if re.fullmatch(PLUS,verb) else 'subtract'
            if conditional:
                matches=past.get((verb,label),[])
                if len(matches)!=1:continue
                result[k]=dict(scene='branch-'+k,op='fork',ref=last,key=matches[0],rule='PART',
                               title='改变一项条件',value=val if op=='add' else -val,unit=unit,
                               anchor=m[0],quote=txt,claim='hypothesis')
                continue
            past.setdefault((verb,label),[]).append(k)
        else:continue
        result[k]=dict(scene=ledger[0],op=op,rule='PART',title='逐项计算',key=k,label=label,
            value=val,unit=unit,anchor=m[0],quote=txt,claim='hypothesis' if conditional else 'speech')
        last=k
    return result
