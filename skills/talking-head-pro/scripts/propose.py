"""Suggest whole-program visual intentions independently of style. Never derives facts from a match."""
from pathlib import Path
import re, argparse,json
from source import read,save
SPEC=[
    ('交代主体和现场',['footage'],r'店里|吧台|咖啡店|营业厅|市场里|仓库|检票口|车站|机场|舞台|工地|配送|车间|生产线|餐厅|实拍|收银|厨房|展馆|打印机','context'),
    ('把原话留给观众',['headline'],r'为什么|怎么回事|到底|你猜|想想|谁在|怎么办|问题来了|多带来|结论|下次|后来呢|是不是|能.*几|呢$|仔细看',''),
    ('查证原件后标出字段',['footage','focus'],r'数据显示|根据|财报|年报|原文|条款|公告|发布的|报道|清单显示','evidence'),
    ('保留同一指标的变化',['series','rail'],r'趋势|比去年|每一年|逐年|年度|历年|过去.{1,6}年|季度|连续.{1,3}月|走势|同比|环比','data'),
    ('先交代分母',['share'],r'占比|占了|比例|分之一|其中.*[%％]|总共.*其中','data'),
    ('分别呈现对照双方',['compare','footage'],r'左边|右边|上一轮|相比|对比|翻倍|一边.+一边|多卖|多做|增加了|增加到|提高到|减少了|比原来','context'),
    ('决定哪些选项还有效',['board'],r'排除|撤掉|取消|换个办法|另一个选择|第[一二三四五六七八九]个|如果改|另一种|如果只|反过来',''),
    ('找出依次发生的动作',['ribbon','network'],r'先.{1,16}再|第一步|下一步|转给|流向|支付|交接|先接|再加|传到|经由|经过|反馈|送到|工序','diagram'),
    ('定位等待物并核数量',['queue','line'],r'排队|堵在|卡在|等着|没做完|没发出|积压|等候|堆在|堵住|堆积|等待','diagram'),
    ('校准产能口径',['line','metric'],r'上限|最多|每分钟|每小时|只能做|产能|产量|瓶颈|一台|能做|每台|处理速度|件订单|个订单','data'),
    ('持续记住所在位置',['rail'],r'接下来|再看|回到|最后一步|第.{1,3}章|再回|刚才|下一个|现在',''),
    ('动作和物件拆成素材请求',['footage'],r'拉花|打奶|萃取|接咖啡|加奶|拆开|开箱|装配|运走|装车|过安检|加油|装袋|装盒|打包|下单|盖章|扫码|点餐','context')]
NUM=re.compile(r'([零一二两三四五六七八九十百千万亿0-9.]+)(分钟|小时|公斤|千克|公里|个月|个|度|台|箱|笔|件|杯|瓶|张|份|年|吨|元|人|%|％)')
def propose(rows):
    tasks=[];results=[];last=[]
    for i,row in enumerate(rows):
        text=row['text'];intent=[];tools=[];uses=[];values=NUM.findall(text)
        for label,kind,trigger,what in SPEC:
            if re.search(trigger,text):
                intent.append(label);tools.extend(kind)
                if what:uses.append(what)
        if values:
            tools.append('metric');intent.append('逐项核对数字和单位')
        if i==0 or i+1==len(rows):
            tools.insert(0,'headline');intent.insert(0,'反常点' if i==0 else '回到最初问题')
        if tools:last=list(dict.fromkeys(tools))
        else:
            last=['headline'] if not last else last
            intent=['承接上一状态，原声优先']
        for use in dict.fromkeys(uses):
            v={'id':row['id'],'use':use,'text':text,'status':'待核对'}
            if use=='context':v.update(query=text+' 特写 动作 实拍',fallback='不提供证据，只作情境示意')
            if use=='evidence':v.update(query=text+' 官方原件',fallback='缺原件保留缺项')
            if use in ('diagram','data'):v.update(brief='核对时段、主体与单位，不能从关键词补齐数字')
            tasks.append(v)
        results.append(dict(id=row['id'],text=text,candidates=last,reason=intent,spoken_values=values))
    return dict(mode='导演初判，非自动核实',beats=results,requests=tasks)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--lines',required=True);p.add_argument('--out',required=True)
    a=p.parse_args();save(a.out,propose(read(a.lines)['lines']))
