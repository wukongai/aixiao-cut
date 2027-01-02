"""Independent input fixtures; run with a Jieba-enabled Python, no network, credentials or GPU."""
from pathlib import Path
import sys,copy,json,math,collections
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import director,rhythm,structures,relations,scout,craft,staging,sequence,source
from capacity_story import schedule
passed=[]
def test(label,x):
    if not x:raise AssertionError(label)
    passed.append(label)
def expect(label,f):
    try:f()
    except (ValueError,RuntimeError):passed.append(label)
    else:raise AssertionError(label)
def draft(t):
    d=director.decide(t)
    return rhythm.arrange(d,sequence.sequence(d,[]),[])
for text,kind in [
 ('橡木占百分之五十，樱桃木占百分之三十，枫木占百分之二十。','share'),
 ('门票占30%，餐食占45%，交通占25%。','share'),
 ('第一天收到十箱，第二天收到八箱，第四天收到十五箱。','trend'),
 ('2020年产量20吨，2021年产量40吨，2023年产量10吨。','trend'),
 ('今天一共有八十张，拿走二十张，卖出十张，剩下五十张。','balance'),
 ('原有六十页，用掉二十页，剩下四十页。','balance'),
 ('设计师把原稿交给画师，画师把插图发给编辑。','network'),
 ('雨水流向小溪，小溪流向江河，江河流向大海。','network'),
 ('先把书翻开，再把纸摊平，然后检查页码。','process'),
 ('从早上九点到十点半。','clockline'),
 ('从十五公斤增加到二十五公斤。','scale')]:
    d=draft(text)
    test('识别 '+text,d['shots'][0]['graphic']==kind)
    test('可重复 '+text,draft(text)==d)
    test('独立 '+text,not d['shots'][0]['sports'])
for t in ('洗衣占30%，烘干占50%。','房租占百分之四十，房租占百分之六十。','播种占百分之八十，修剪占百分之六十。','运输不占30%，培育占70%。','一支球队，今天一场没输，一场也没赢。','第一天五箱，第二天四袋，第三天三箱。','第二天三本，第一天一本，第三天五本。','原有二十个，卖出十个，剩下八个。','原有二十个，拿走十个，剩下十箱。','原有百个，卖出三百个，剩下八十个。','开头没有用掉。原有二十元，用掉十元，剩下十元。','甲把纸交给乙，丙把书交给丁。','箱子没有送到商店，商店送到仓库。'):
    test('不推算 '+t,not any(k['kind'] in ('balance','network','trend','share','scale') for k in rhythm.semantic(director.decide(t))['figures'].values()))
for text,tag,shape in [('我在工作室用陶土拉坯，准备做一件陶器。','pottery','vessel'),('在花店挑选鲜花，最后插进花瓶里。','flowers','vessel'),('下完一盘国际象棋之后走进图书馆。','library','pawn'),('在体育场颁奖，得了一座奖杯。','stadium','trophy')]:
    d=director.decide(text);test('分类 '+tag,tag in [s['topic'] for s in scout.topics(d)]);test('物件 '+tag,craft.requests(d)==[shape])
test('非体育',not {'stadium','soccer'}&set(x['topic'] for x in scout.topics(director.decide('这是两支队伍的一场音乐比赛。'))))
test('不以鲜花冒充品种','玫瑰' not in scout.labels('flowers','yellow sunflowers'))
test('旧场景与新片不混用',rhythm.choose_stock('老式公共汽车', [dict(id='1',approved=True,topic='bus',keywords=['公共汽车'],title='inside a modern bus')],2,{},collections.Counter())[0] is None)
expect('禁止任意 URL',lambda:scout.tagpage('https://example.com'))
base='赢一场得三分，打平各得一分，输了就没有分。积分前一名出线。先比净胜球，再比进球数。'
scores=['白队零比零战平橙队。','橙队二比零战胜灰队。','灰队一比零战胜白队。','假设白队三比零战胜橙队。','假如灰队零比零战平白队。']
raw=lambda a:[{'id':str(j),'text':v} for j,v in enumerate(a)]
figs,notes=relations.model_league(raw([base]+scores))
test('识别新队名',len(figs)==5 and not notes)
test('两个假设回到共同基线',figs['4']['base_hash']==figs['5']['base_hash'])
test('假设一改变榜首',figs['4']['events'][0]['after'][0]['name']=='白队')
test('假设二不继承假设一',figs['5']['events'][0]['after'][0]['name']=='橙队')
test('规则缺失禁止排序',not relations.model_league(raw(scores))[0])
expect('比分动词矛盾',lambda:list(relations.parse_score('白队二比一战平橙队。')))
test('轮次',[4,2,1]==draft('这是淘汰赛。四场，两场，一场。')['shots'][0]['figure']['nodes'])
test('两人配对',draft('九支球队，每两支球队各踢一次，一共三十六场。')['shots'][0]['figure']['total']==36)
test('资源约束',schedule([5,3,2],3,600,10,15)['finish']==670)
expect('无工位',lambda:schedule([4],0,0,10))
test('非足球筹码转换',draft('赢的人拿走五枚金币，输的人没有。\n一边拿两枚，剩下一枚。')['shots'][1]['figure']['parts']==[2,2,1])
for t,mood in [('时间只剩最后一分钟！','紧张'),('妈妈从很远赶了过来。','共情'),('终于解决了。','释放'),('为什么要多做一步？','悬念'),('假如需要四个托盘。','推演'),('然而问题在后面。','转折')]:
    test(mood,rhythm.emotion(t,2,7)[0]==mood)
s=draft('请你先看这张图。为什么这回还会赶不上？');r=s['shots'][0]
r.update(first_frame=0,end_frame=114,start=0,stop=4560,show=[],focus_time=None,material_start=None)
loud=rhythm.intensity(r,[.8]*114);slow=rhythm.intensity(r,[0]*66+[.3]*48)
test('声音影响节奏',loud['drive']>slow['drive'])
def staged(level):
    x=copy.deepcopy(s);x['shots']=x['shots'][:1];x.update(frames=114,power=level)
    return rhythm.finish(x)['stage']['spans']
test('只改变表演即可改变推镜或镜头数',staged([.8]*114)!=staged([0]*66+[.3]*48))
test('已核实重说',len(source.edit(dict(duration=5000,lines=[dict(id='a',start=0,end=2100,text='现在我们看第一条线'),dict(id='b',start=2300,end=4500,text='现在我们看第一条线')]),{})['cuts'])==1)
test('无证据保留请求',draft('根据公司财报显示，这次的销售额是三百万元。')['missing'])
test('不能用合成图冒充原件',not sequence.original({'generated':True,'approved':True,'verified':True},'声明'))
for line in ('水量从三点五升增加到四点五升。','红茶占百分之三十点五，牛奶占百分之七十点五。','耗电量从三十千瓦时变成四十千瓦。','从三点二吨增加到四点五吨。','耗电从三千瓦时提升到五千瓦。'):
    q=draft(line)['shots'][0];test('拒绝不完整读数 '+line,q['graphic'] not in ('value','instants','share','bars','scale','compute','clockline') and not q.get('figure'))
test('不能补足百分比',structures.share('红茶占百分之三十点五，牛奶占百分之七十点五。') is None)
test('前缀单位保留',[(n['value'],n['unit']) for n in relations.terms('三十千瓦时变成四十千瓦')]==[(30,'千瓦时'),(40,'千瓦')])
test('精确时刻',relations.timing('九点十分到十点半')['times'][0]['value']==550)
test('相同单位',draft('耗电从三十千瓦时增加到四十千瓦时。')['shots'][0]['graphic']=='scale')
import longfilm,tempfile
for t in ['上午九点到十点半。瓷器交给仓库，仓库送到商店。','为什么天会变暗？光从云朵后面照过来。']:
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);p=root/'稿.txt';p.write_text(t)
        import contextlib,io
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2):longfilm.execute(p,None,root/'策划',root/'中间件',adaptive=True)
        test('重复读取初判 '+t,source.read(root/'策划/design.json')==rhythm.semantic(director.decide(t)))
        expect('变稿不可沿用',lambda:longfilm.freeze(root/'策划/design.json',{'edit':True}))
for op,t in [('balance','原有九十张。\n卖出三十张。\n送走十张。\n剩下五十张。'),('network','工厂把玩具送到仓库。\n仓库把玩具交给商店。\n商店把玩具交给顾客。'),('share','书籍占百分之五十。\n唱片占百分之三十。\n杂志占百分之二十。')]:
    shots=draft(t)['shots']
    test(op+' 跨句组合',all(r['graphic']==op and len(r['figure']['chain'])==len(shots) for r in shots))
    test(op+' 更新依赖',all(set(r['depends'])>=set(r['figure']['chain']) for r in shots))
    test(op+' 保持状态',all(r['figure']['held']==i for i,r in enumerate(shots)))
    rhythm.time_figures(shots,list(range(shots[-1]['end']+1)))
    test(op+' 只触发本句',all(len([x for x in r['triggers'] if x is not None])==1 and r['offset']<=r['triggers'][i]<r['end'] for i,r in enumerate(shots)))
for t in ('茶叶占百分之六十。\n糖占百分之五十。','厂商送到门店。\n沙发送到客厅。','原有六十页。\n用掉二十页。\n剩下二十页。','原有六十张。\n用掉二十张。\n剩下四十个。','茶叶占百分之六十。\n然后呢？\n糖占百分之四十。'):
    test('禁止错误接续 '+t,all(not (x.get('figure') or {}).get('chain') for x in draft(t)['shots']))
d=director.decide('你知道这是哪里吗？\n木刻坊就在前面的老街上。\n这条路通向另一条街道。\n下次见。')
x=dict(id='back',kind='still',role='场景背景',approved=True,keywords=['木刻坊'])
b=rhythm.arrange(d,sequence.sequence(d,[]),[x])
test('通用布景按句提取',b['adaptive']['backgrounds']=={'B0002':['back']})
test('原件不作布景','backgrounds' not in rhythm.arrange(d,sequence.sequence(d,[]),[dict(x,verified=True)])['adaptive'])
alt='这不是足球比赛，而是篮球比赛。'
test('修正分类',[x['topic'] for x in scout.topics(director.decide(alt))]==['basketball'])
test('纠正题材',not draft(alt)['shots'][0]['sports'])
test('不制造反例道具',craft.requests(director.decide('这不是奖杯而是花瓶。'))==['vessel'])
test('不用被否认的素材',not rhythm.choose_stock('这不是火车，而是汽车。',[dict(id='X',approved=True,title='train',keywords=['火车'])],1,{},collections.Counter())[0])
for t in ['甲校男生占百分之四十，乙校男生占百分之六十。','去年占百分之四十，今年占百分之六十。','东区用户占百分之五十，西区用户占百分之五十。']:
    q=draft(t)['shots'];test('多总体不拼图 '+t,q[0]['graphic']=='talk' and '百分比可能来自不同总体' in structures.route(q)['summary'])
test('多目标否定',not scout.topics(director.decide('这里没有足球也没有球场。')))
test('并列否定',not scout.topics(director.decide('这里不谈足球、奖杯和球场。')))
test('地区统计口径待核',not structures.share('甲城游客占30%，乙城游客占70%。'))
print(json.dumps(dict(passed=len(passed),tests=passed),ensure_ascii=False,indent=2))
