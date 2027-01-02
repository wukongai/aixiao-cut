"""Deterministic behavior checks. All inputs are local invented examples and temporary files."""
import sys, tempfile, json, copy, traceback, subprocess as sp
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from plan import compile_plan,change,dump,load_job,pref,apply_note,STYLES,style_id
from source import read,save,edit,stamp,sub
from materials import resolve
from narrative import LANG
from PIL import Image
passed=[]
def expect(name,ok):
    if not ok:raise AssertionError(name)
    passed.append(name)
def refuses(name,fn):
    try:fn()
    except (ValueError,FileExistsError,KeyError):passed.append(name);return
    raise AssertionError(name)
def lines(text):
    return dict(duration=len(text)*2600,lines=[dict(id='Q'+str(i),text=txt,start=2600*i,end=2600*i+2000) for i,txt in enumerate(text)])
raw=lines(['假设起初有90件','发出12件','先解释包装','退回4件','回到刚才的表','如果只发8件','回看结论'])
d=dict(cues={
 'Q0':dict(rule='PART',op='open',key='stock',scene='a',value=90,unit='件',claim='hypothesis'),
 'Q1':dict(rule='PART',op='subtract',key='sold',scene='a',value=12,anchor='12件'),
 'Q2':dict(rule='BREAK',chapter='next'),
 'Q3':dict(rule='PART',op='add',key='returned',scene='a',value=4),
 'Q4':dict(rule='RECALL',scene='a',ref='Q3',highlight='sold'),
 'Q5':dict(rule='PART',scene='b',op='fork',ref='Q3',claim='hypothesis',key='sold',value=-8),
 'Q6':dict(rule='RECALL',scene='a',ref='Q3')})
a=compile_plan(raw,d)
expect('跨章暂停与回看',[s['after'].get('total') for s in a['states']]==[90,78,None,82,82,86,82])
expect('分支独立',a['states'][3]['after']==a['states'][6]['after']!=a['states'][5]['after'])
expect('稳定标尺',len({str(x['scale']) for x in a['states'] if x['scale']})==1)
expect('脚本无手势',all(c['layers']['host']['gestures']=='source_only' for c in a['tracks']))
expect('短句保护',len(a['edit']['lines'])==7)
expect('自动单单位换稿',compile_plan(lines(['预算100元','扣除运输39元','增加补贴8元']),{})['states'][-1]['after']['total']==69)
expect('否定不自动扣减','total' not in compile_plan(lines(['不扣除39元']),{})['states'][0]['after'])
expect('无事实不补趋势',compile_plan(lines(['同比变化很大']),{})['states'][0]['after']['items']==[])
expect('19种语法',len(LANG)==19)
expect('三套入口',len(STYLES)==3 and all(style_id(t['display_name'])==k for k,t in STYLES.items()))
for key in STYLES:
    b=compile_plan(raw,d,None,{'family':key})
    expect(key+' 换风格不改精剪与场景',a['edit']==b['edit'] and a['states']==b['states'])
direct=copy.deepcopy(d)
apply_note(direct,raw['lines'],'“发出12件”改墨绿')
b=compile_plan(raw,direct)
expect('只改单句图形',change(a,b)['changed']==[['Q1','graphic']])
apply_note(direct,raw['lines'],'Q1 恢复')
expect('恢复原轨',a['tracks']==compile_plan(raw,direct)['tracks'])
refuses('歧义句拒改',lambda:apply_note({},raw['lines'],'“件”改墨绿'))
refuses('禁止私有样式夹带素材',lambda:pref({'file':'old.mov'}))
refuses('旧稿误绑',lambda:compile_plan(lines(['新主题']),a['direction']))
def bad(k,**patch):
    q=copy.deepcopy(d);q['cues'][k].update(patch);return compile_plan(raw,q)
refuses('不同单位不可加',lambda:bad('Q1',unit='吨'))
refuses('重音数值不符',lambda:bad('Q1',value=15))
refuses('不引用未来',lambda:bad('Q4',ref='Q5'))
refuses('假设不可写原对象',lambda:bad('Q5',scene='a'))
refuses('实体名不存在',lambda:bad('Q4',highlight='missing'))
refuses('资料来源缺失',lambda:bad('Q1',claim='verified'))
refuses('切点越界',lambda:bad('Q1',at=2100))
refuses('禁止悄悄改句子',lambda:bad('Q1',quote='25件'))
refuses('同名实体',lambda:bad('Q3',key='sold'))
r=lines(['今天收到这批货物','今天收到这批货物','总数是140件','总数是135件'])
r['silence']=[[4580,5260]]
e=edit(r,{})
expect('删同文留变数',len(e['lines'])==3 and len(e['cuts'])==2 and any('差异' in row[1] for row in e['review']))
expect('双向映射',all(x[1]-x[0]==x[3]-x[2] for x in e['keep']) and e['duration']==r['duration']-2320)
expect('保护语气停顿',not edit(r,{'edits':{'Q0':{'keep':True},'Q1':{'pause':True}}})['cuts'])
r['lines'][0]['unverified']=True
expect('未确认重说保留',len(edit(r,{})['lines'])==4)
expect('缺证据显式留项',compile_plan(lines(['根据年报']),{})['pending'])
with tempfile.TemporaryDirectory() as t:
    root=Path(t);out=root/'draft';dump(a,out)
    expect('跨进程状态可读',load_job(out)==a)
    refuses('旧目录不覆盖',lambda:dump(a,out))
    (out/'story.json').write_text('{}')
    refuses('工程漂移',lambda:load_job(out))
    f=root/'example.png';Image.new('RGB',(100,125),'#29485d').save(f)
    req=[dict(id='A',desired=None,subject='样品',use='product',ms=800,focus=None)]
    source=dict(id='x',file=f.name,kind='product',subjects=['样品'],verified=True,source='测试',rights='自制',locator='001')
    def bind(items,n):
        p=root/(n+'.json');save(p,items);return resolve(req,p)
    expect('生成产品图不能充作实测',not bind([dict(source,generated=True)],'one')[0])
    expect('授权自有优先',bind([source,dict(source,id='y',own=True)],'two')[0]['A']['asset']=='y')
    expect('文件越界阻断',not bind([dict(source,file='../missing.png')],'three')[0])
    expect('未核验不可用',not bind([dict(source,verified=False)],'four')[0])
    refuses('定位框越界',lambda:bind([dict(source,focus=[.4,0,.7,.5])],'five'))
multi=lines(['从码头出来，送到仓库，然后呢？'])
multi['duration']=multi['lines'][0]['end']=7000
notes={'cues':{'Q0':{'shots':[dict(id='p',rule='HOOK'),dict(id='e',src_at=1050,rule='FLOW',op='edge',scene='trip',**{'from':'码头','to':'仓库'}),dict(id='r',src_at=4900,rule='TYPE')]}}}
p=compile_plan(multi,notes)
expect('一句三个镜头',len(p['tracks'])==3 and {t['sentence'] for t in p['tracks']}=={'Q0'})
expect('字幕不因切镜拆句',len(p['edit']['lines'])==1 and p['edit']['keep']==[[0,7000,0,7000]])
n=copy.deepcopy(notes);n['overrides']={'e':{'accent':'#286655'}}
expect('只改中间镜头',change(p,compile_plan(multi,n))['changed']==[['e','graphic']])
badnote=copy.deepcopy(notes);badnote['cues']['Q0']['shots'][1]['src_at']=5300
refuses('逆序镜头被拦截',lambda:compile_plan(multi,badnote))
stamp_rows=lines(['假设原有150张','发放35张','随后退还10张','说说周末活动','再回刚才的表','如果只发放30张，结果会怎样？'])
new=compile_plan(stamp_rows,{})
expect('换成票务无导演稿',[v['after'].get('total') for v in new['states']]==[150,115,125,None,125,130])
l=lines(['图书馆今早有 360 本书，','借走 80 本，','后来还回 25 本。','先说周末高峰','再回刚才的表算余量。','如果只借走 60 本，结果会怎样？'])
q=compile_plan(l,{})
expect('借还的条件修改',[v['after'].get('total') for v in q['states']]==[360,280,305,None,305,325])
from paint import Paint
pen=Paint(540,960)
changed=compile_plan(l,{'overrides':{'Q2':{'accent':'#16856C'}}})
def pixels(q,ms):return pen.frame(ms,q['tracks'][2],q['states'][2]).tobytes()
t=q['tracks'][2]['layers']['graphic']['trigger']
expect('归还前无颜色泄漏',pixels(q,t-50)==pixels(changed,t-50))
expect('归还后目标已改变',pixels(q,t+470)!=pixels(changed,t+470))
expect('弱条件不建伪分支',not any(x['op']=='fork' for x in compile_plan(lines(['预算100元','发放20元','发放10元','如果只发放5元，结果呢？']),{})['states']))
from plates import outstanding,packets
tx=lines(['先看拆分示意','再回全屏'])
cx={'rule':'TYPE','info':'external','claim':'illustration','brief':'先移开外壳，再显出第二层'}
def bespoke(cd):
    return compile_plan(tx,{'cues':{'Q0':cd,'Q1':{'rule':'TYPE','info':'behind'}}})
e=bespoke(cx)
expect('独立动画可替换画法',e['tracks'][0]['layers']['graphic']['external']==cx['brief'])
expect('缺动画明示',['Q0','待配独立动画'] in outstanding(e,{}))
expect('只有标注不能充当主动画',['Q0','待配独立动画'] in outstanding(e,{'Q0':[{'role':'annotation'}]}))
recheck=outstanding(e,{'Q0':[{'role':'diagram'}]})
expect('完成外接仅清本项',not any(k=='Q0' for k,_ in recheck) and any(k=='Q1' for k,_ in recheck))
expect('背字只在选中镜头生效',[bool(t['layers']['graphic'].get('behind')) for t in e['tracks']]==[False,True])
refuses('不能将动画当新闻',lambda:bespoke({**cx,'claim':'verified','source':'自制'}))
def slots(x):return {k:t['slot'] for k,t in packets(x,(768,432),25)['shots'].items()}
e2=bespoke({**cx,'brief':'改为上下两层依次退出'})
expect('换画法仅重做关联镜头',[k for k in slots(e) if slots(e)[k]!=slots(e2)[k]]==['Q0'])
e3=copy.deepcopy(e)
for t in e3['tracks']:
    t['start']+=1300;t['end']+=1300;t['layers']['graphic']['trigger']+=1300
expect('平移全段可复用镜头',slots(e)==slots(e3))
print(json.dumps(dict(passed=len(passed),cases=passed),ensure_ascii=False))
