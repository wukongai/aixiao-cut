"""Pure offline regressions. Requires jieba, no speech engine, no movie assets."""
from pathlib import Path
import sys,json,copy,tempfile,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from director import decide,norm,split_num
from continuity import verify,diff
from source import fingerprint,save
from chapter_voice import partition,interrupted,signed_audio
from blocking import Blocking,staging,material_at,readable
from audit_long import representative,highlights
from voice_assembly import plan as coverage
from sequence import sequence,graphic,library,original,checked_sum
results=[]
def check(k,v):
 if not v:raise AssertionError(k)
 results.append(k)
def reject(k,fn):
 try:fn()
 except (ValueError,KeyError,FileNotFoundError):results.append(k);return
 raise AssertionError(k)
def plan(t):
 d=decide(t);v=sequence(d,[])
 assert norm(''.join(''.join(b['captions']) for b in v['shots']))==norm(t)
 return d,v
opening='在房间里做一次声音实验，怎么找到最响的地方？\n先记住钢琴、木板、窗帘。关上窗户再试。\n'
middle=['先把椅子移到墙边，再把椅子移回中央。你听见了什么？窗户关着的时候，录音和我们在屋里听到的有差别。','另一件事是声音的来源。木板靠在墙上时，手指轻轻敲一下，声音很长。移开它，录下同一支曲子。','再看音乐教室，架子上摆着节拍器。钢琴和大提琴分别在乐团里负责不同的声部。把灯调暗一点。','最后，试一试窗帘。白天的阳光在地面留下几道线，位置和声音有没有关系？走近窗户，听一听鸟叫。']
t=opening+'\n'.join(middle*16)+'\n回到开头的那三样东西。窗帘拉起来了，木板还靠在墙角，钢琴的声音小了吗？\n请告诉我你听见了什么。'
d,v=plan(t)
check('多章',len(d['chapters'])>=3)
check('相同输入相同决策',fingerprint(d)==fingerprint(decide(t)))
check('原稿不变',d['script_hash']==hashlib.sha256(t.encode()).hexdigest())
check('分批不掉字',norm(''.join(partition(t)))==norm(t))
check('每批上限',max(len(norm(x)) for x in partition(t))<=198)
reject('拒绝无效批长',lambda:partition(t,-1))
def line(a,b,op,host,**more):
 return dict(start=a*40,stop=b*40,first_frame=a,end_frame=b,chapter=1,graphic=op,host=host,**more)
rows=[line(0,120,'quote','wide',show=[3400]),line(120,202,'series','small',show=[4880]),line(202,252,'talk','full'),line(252,302,'chapter','off',show=[10100])]
camera=Blocking(rows)
check('引述前不空屏',camera.mode(55)=='full' and camera.mode(85)=='wide')
check('落在发音之前',camera.cuts[0]*40<=3400-400)
check('景别路径有中间位置',0<camera.frame(120)[3]<1 and camera.frame(160)[3]==1)
check('回到人物',camera.frame(219)==(.802,960.,7.,0.))
check('章标题不出镜',camera.frame(260) is None)
check('零碎插图退回人物',staging(line(0,50,'cutaway','small',asset='A',material_start=1850))==(50,'full'))
check('锚点过晚不闪切',staging(line(0,50,'quote','wide',show=[770]))==(0,'wide'))
reject('章节间不能漏帧',lambda:Blocking([rows[0],rows[2]]))
lineup=[dict(r,id='B%04d'%j) for j,r in enumerate(rows)]
check('抽样不跨剪点',all(r['first_frame']<=representative(r)<r['end_frame'] for r in lineup))
check('摘录合并相邻片段',highlights(lineup)[0]['cues']==['B0000','B0001'])
late=[line(0,80,'series','small',show=[600,2860]),line(80,160,'talk','full')]
extended=readable(late)
check('句末图解延续至下一句',extended[0]['extra_frames']==25 and extended[1]['first_frame']==105)
check('不改原声',late[1]['first_frame']==80 and extended[0]['show']==late[0]['show'])
check('不跨章借时间',readable([late[0],dict(late[1],chapter=2)])[0]==late[0])
check('不覆盖下一幅图解',readable([late[0],dict(late[1],graphic='compute')])[0]==late[0])
check('章际摘要相接',verify(d))
check('前章不存在未来实体',not d['chapters'][0]['prior'])
check('倒序重提仍保留位置',any(x['graphic']=='restore' and x['words']==['钢琴','木板','窗帘'] for x in v['shots'][-5:]))
check('回看均引用过去',all(int(x['depends'][0][1:])>int(k[1:]) for x in d['beats'] for k in x['depends'][1:]))
check('镜头连续',all(x['end']==y['offset'] for x,y in zip(d['beats'],d['beats'][1:])))
check('无手势参数',all('hand' not in r and 'gesture' not in r for r in v['shots']))
check('复跑可复用',len(diff(d,d)['reusable_visuals'])==len(d['beats']))
d2=decide(t.replace('关上窗户再试','推开窗户再试',1))
change=diff(d,d2)
check('局部文字变化',change['retime'] and change['changed'] and change['reusable_visuals'])
check('依赖同步变化',bool(change['dependent']))
bad=copy.deepcopy(d);bad['beats'][0]['depends'].append(d['beats'][-1]['id']);reject('禁止未来依赖',lambda:verify(bad))
bad=copy.deepcopy(d);bad['chapters'][1]['entry_digest']='bad';reject('摘要漂移拦截',lambda:verify(bad))
reject('拒绝空稿',lambda:decide(''))
a,y=plan('为什么绳子这么长？上面有红色的结。\n第一段是38米，第二段是49米。它们平放在地板上。\n现在我们回到起点。')
check('量值对照',any(z['graphic']=='bars' for z in y['shots']))
check('顺序量值',split_num('第二年五月和六月三十日')==['第二年五月','六月三十日'])
check('百分比原话',split_num('涨了百分之三十')==['百分之三十'])
s=dict(text='花了23元，走了8公里',numbers=['23元','8公里'],labels=[],intent='times')
check('混合单位禁等比柱',graphic(s)[0]!='bars')
s.update(text='如果增加到23克，原来是17克',numbers=['23克','17克'])
check('假设范围不用同一标尺',graphic(s)[0]!='bars')
for left,right in [('25厘米','2米'),('145毫秒','2秒'),('8公斤','70克'),('40美元','70元')]:
 s.update(text=left+'，'+right,numbers=[left,right])
 check('完整单位 '+left+right,graphic(s)[0]!='bars')
for text,expected in [('12元加上5米，就是17元',False),('12元加上5元，就是17元',True),('12元加上5元，就是18元',False),('五点四十往回推十二分钟，是五点二十八分',True),('假如12元加上5元，就是17元',False)]:
 check('验算'+text,checked_sum(text,split_num(text))==expected)
legal,res=plan('请仔细看下面这段说明。你觉得有道理吗？\n法律规定，展厅不得挪动展柜。\n我还没有查到对应原文。')
check('既有证据请求不可降级',any(b['purpose']=='证据' for b in res['missing']))
ref=dict(verified=True,approved=True,source='现场记录',rights='已授权',locator='p.2',claim_hash=fingerprint('暂定'))
check('原件需匹配原话',original(ref,'暂定') and not original(ref,'确定'))
for k in ['generated','illustration','synthetic']:
 check('证据拦截 '+k,not original(dict(ref,**{k:True}),'暂定'))
for kind,claim in [('bars','研究显示，去年的粮食产量是67吨，前年的粮食产量是32吨。'),('compute','研究显示，收成12吨加上8吨，是20吨。'),('instants','研究显示，成本是67元，产量是32吨。')]:
 story=decide('先看一份记录。这里有两年收成。\n'+claim+'\n请比较这两项结果。')
 src=dict(ref,id='report',keywords=['研究显示'],kind='still',claim_hash=fingerprint(claim))
 result=sequence(story,[src]);shot=result['shots'][1]
 check('原件保留图解 '+kind,not result['missing'] and shot['graphic']=='document' and shot['document']['kind']==kind and shot['asset']=='report')
 row=dict(shot,start=512,first_frame=13,stop=4910,end_frame=123)
 check('原件首尾入画 '+kind,material_at(row,520) and material_at(row,4880) and not material_at(row,4920))
 check('仅图解不计素材 '+kind,not material_at(dict(row,graphic=kind),800))
reject('拒绝异常回码残留',lambda:signed_audio('.',dict(rc=3,provider='indextts2-local'),'aixiao-light-v1'))
reject('拒绝错误提供方',lambda:signed_audio('.',dict(rc=0,provider='other'),'aixiao-light-v1'))
a,x=plan('本市引入了新的旅游路线。你能找到入口吗？\n据报道，大桥下个月通车。有关部门表示还在讨论。\n原文尚未找到。')
fake=dict(id='a',kind='still',keywords=['大桥'],verified=False)
check('缺证据会列明',any(q['purpose']=='证据' for q in x['missing']))
check('生成画面不能代原件',all(not r['asset'] for r in sequence(a,[fake])['shots'] if r.get('request')=='证据待核'))
with tempfile.TemporaryDirectory() as work:
 root=Path(work);p=root/'t.json';save(p,[{'id':'b','file':'../outside.mp4'}])
 reject('素材不能越界',lambda:library(p))
 entry=root/'test.json';save(entry,[dict(id='fixture',file='missing.png',sha256='different')])
 reject('已登记素材丢失',lambda:library(entry))
msg="indextts2-local 合成失败:\ncommand: uv run --project /fixture python synth_indextts_longform.py\nstdout:\n>> starting inference...\ntorch.Size([1, 20])\n/fixture/multiprocessing/resource_tracker.py:22: UserWarning: resource_tracker: There appear to be 1 leaked semaphore objects to clean up at shutdown\n  warnings.warn('resource_tracker: There appear to be %d '\n\nstderr:\n"
def record(error):return json.dumps(dict(ok=False,error=error),indent=2,ensure_ascii=False)
check('特定工厂中断',interrupted(record(msg)))
for why in ['磁盘空间不足','Address already in use','No space left on device','returncode=0','配置失败','4015']:
 check('停止 '+why,not interrupted(record(msg.replace('starting inference',why+' starting inference'))))
check('未知错误退出',not interrupted(record(msg+'unknown error')))
check('普通警告不视为崩溃',not interrupted('合成失败 leaked semaphore'))
back=coverage('先听前文。再看手表。最后看结论。',[{'text':'再看手表。'}],158)
check('子段恢复的原文顺序',[z['action'] for z in back]==['record','keep','record'])
check('子段间无空白',all(l['end']==r['start'] for l,r in zip(back,back[1:])))
reject('重说不自动选',lambda:coverage('同一段。同一段。',[{'text':'同一段'}],158))
reject('不能覆盖前段',lambda:coverage('开门后再向前走。',[{'text':'开门后'},{'text':'后再'}],158))
print(json.dumps(dict(passed=len(results),tests=results),ensure_ascii=False))
