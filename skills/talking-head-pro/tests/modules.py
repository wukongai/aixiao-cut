"""Deterministic, offline module checks using fresh, unrelated examples."""
from pathlib import Path
import copy,sys,tempfile,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from capacity import solve
from score import stagebook,validate,moment,REGISTRY
from program import canvas,TOOLS
from propose import propose
from plan import compile_plan
from sync_text import align
from source import save
from studio import step
from module import unit
cases=[]
def check(k,v):
    assert v,k
    cases.append(k)
def bad(k,fn):
    try:fn()
    except (ValueError,KeyError,FileNotFoundError):cases.append(k);return
    raise AssertionError(k)
raw={'lines':[dict(id='A',text='来了八十张订单',start=0,end=3000),dict(id='B',text='每天最多处理二十件',start=3000,end=5200)],'duration':5200}
model={'unit':'件','period':'一天','assumption':'steady','demand':80,'stations':[dict(id=k,name=k,waiting=k,cap=v) for k,v in zip('abc',[50,20,45])],'cases':[dict(id='s0',label='原始'),{'id':'s1','label':'提速','from':'s0','set':{'b':70}},{'id':'s2','label':'再调','from':'s0','set':{'a':60}}]}
r=solve(model)
check('串行守恒',[s['wait'] for s in r['s0']['stages']]==[30,30,0] and r['s0']['output']==20)
check('瓶颈转移',r['s1']['output']==45 and r['s1']['gain']==25)
check('调整非瓶颈无增量',r['s2']['gain']==0 and r['s0']['caps']['a']==50)
check('未知采样场景不补数据',not propose([{'id':'X','text':'稍等'}])['requests'])
check('有取材任务',any(x['use']=='context' for x in propose([{'id':'X','text':'走进车间'}])['requests']))
bad('口播与计算冲突',lambda:solve({**model,'cases':[dict(id='x',label='x',expect={'output':90})]}))
bad('口径混用',lambda:solve({**model,'stations':[{**model['stations'][0],'unit':'盒'},*model['stations'][1:]]}))
bad('非稳态不可用',lambda:solve({**model,'assumption':'unknown'}))
bad('负数容量',lambda:solve({**model,'demand':-1}))
bad('分支引用未来',lambda:solve({**model,'cases':list(reversed(model['cases']))}))
check('层次独立注册',len(REGISTRY)==14 and set(REGISTRY)==set(TOOLS))
bad('分母不对',lambda:validate(dict(module='share',total=60,values=[15,20],labels=['a','b'])))
bad('等待物不能四舍五入',lambda:validate({'module':'queue','step':9,'case':r['s0']}))
bad('图标单位不能为零',lambda:validate({'module':'queue','step':0,'case':r['s0']}))
bad('不存在的节点',lambda:validate({'module':'network','nodes':[],'edges':[{'a':'x','b':'y'}]}))
bad('选项越界',lambda:validate({'module':'board','items':['A'],'reject':[1]}))
bad('证据定位越界',lambda:validate({'module':'focus','target':[0,0,1,1.1]}))
bad('人像不得绑定多个来源',lambda:validate({'module':'host','clips':[{},{}]}))
trend=dict(module='series',x=['甲','乙','丙'],unit='台',series=[{'label':'A','y':[0,3,4]}],events=[dict(at=1200,band=[1,2])])
validate(trend);check('按时选择区间',step({**trend,'in':0},1200)['band']==[1,2] and 'band' not in step({**trend,'in':0},1199))
bad('缺值不补零',lambda:validate({**trend,'series':[dict(y=[1,None,3])]}))
bad('纵轴量纲冲突',lambda:validate({**trend,'series':[dict(y=[1,2,3],unit='人')]}))
bad('窗口倒序',lambda:validate({**trend,'window':[2,0]}))
bad('未知事件拒绝',lambda:validate({**trend,'events':[{'at':0,'run':'no'}]}))
rec={'transcription':[dict(text='五十张',offsets={'from':0,'to':1200}),dict(text='下一张',offsets={'from':1200,'to':2200})]}
q,flags=align(['五十张','漏掉的词','下一张'],rec,2200)
check('漏句能发现',any(r[0]=='S002' for r in flags['checks']))
testtime={'_words':{'a':[{'text':'九十','start':1200,'shift':200},{'text':'台','start':1700,'shift':200}]}}
check('按精剪后词时间揭晓',moment('a@台',testtime)==1500)
bad('重音不存在',lambda:moment('a@八十',testtime))
bad('歧义重音',lambda:moment('a@十',{'_words':{'a':[{'text':'十十','start':1200,'shift':0}]}}))
job=compile_plan(raw,{'cues':{'A':{'rule':'TYPE'},'B':{'rule':'TYPE'}}})
opts=dict(title='试验',model=model,locks=[['A','订单']],proof=[['B','$cases.s0.output']],scenes=[dict(id='one',start='start',end='end',chapter='容量',layers=[dict(module='metric',value='$cases.s0.output',unit='件')])])
check('图形绑定计算结果',stagebook(opts,job,'.')['visuals'][0]['layers'][0]['value']==20)
bad('八十不能匹配十',lambda:stagebook({**opts,'proof':[['A',10]]},job,'.'))
bad('换稿前不可复用原话',lambda:stagebook({**opts,'locks':[['B','上一份讲稿']]},job,'.'))
bad('镜头不能有时间缺口',lambda:stagebook({**opts,'scenes':[{**opts['scenes'][0],'start':1}]},job,'.'))
bad('外部脚本不可执行',lambda:stagebook({**opts,'scenes':[{**opts['scenes'][0],'layers':[dict(module='exec')]}]},job,'.'))
from stock import approved_page
from program import revise_title,makebook
show={'scenes':[dict(id='x',layers=[dict(module='headline',text='原文'),dict(module='metric',value=2,unit='位')])]}
new,patch=revise_title(show,'把标题“原文”改为“换一行”')
check('只改命中标题',patch['scene']=='x' and new['scenes'][0]['layers'][0]['text']=='换一行' and show['scenes'][0]['layers'][0]['text']=='原文' and show['scenes'][0]['layers'][1]==new['scenes'][0]['layers'][1])
bad('同名标题不可猜',lambda:revise_title({'scenes':show['scenes']*2},'把标题“原文”改为“换一行”'))
bad('标题不能注入参数',lambda:revise_title(show,'把标题“原文”改为“$cases.s0.output”'))
bad('不能附带其他操作',lambda:revise_title(show,'把标题“原文”改为“另一行”并发布'))
bad('拒绝放映同场景的未改层',lambda:revise_title(show,'把标题“原文”改为“新文”','x:metric1'))
check('标题层可独立核对',revise_title(show,'把标题“原文”改为“新文”','x:headline0')[1]['after']=='新文')
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp);save(home/'lines.json',raw)
    program,_=makebook({**opts,'lines':'lines.json'},home/'show.json',home)
    check('无声脚本可编排但不可交片',any('缺同源音轨' in x[1] for x in program['editorial']))
sample={'id':'1','url':'https://mixkit.co/free-stock-video/test-1/'}
check('先核对素材编号',approved_page(sample)=='1')
bad('近似域名不接收',lambda:approved_page({**sample,'url':sample['url'].replace('mixkit.co','mixkitXco')}))
bad('拒绝页面与素材错配',lambda:approved_page({**sample,'id':'2'}))
print(json.dumps({'passed':len(cases),'cases':cases},ensure_ascii=False))
