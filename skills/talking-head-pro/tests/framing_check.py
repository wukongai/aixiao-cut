"""Composition invariants and counterfactuals. Use the render environment; never call a model."""
from pathlib import Path
import sys,copy,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import framing,sight,staging,portrait,alternate,broadcast,chapter_render
checks=[]
def ok(name,passed):
    assert passed,name
    checks.append(name)
frame=np.full((360,640,3),120,np.uint8)
frame[:,:270:2]=25;frame[:,1:270:2]=230
probe=sight.sample([frame]);flipped=sight.sample([frame[:,::-1].copy()])
ok('同物件移到另一边',probe['x']<.40 and flipped['x']>.60)
r=dict(id='x',text='看看这只杯子。',opening=False,closing=False,tab=False,feeling='叙述',ask=False,graphic='cutaway',asset_kind='still',asset='ref',words=[],performance=dict(drive=.48))
a=framing.reserved(r,probe,[],4);b=framing.reserved(r,flipped,[],4)
ok('素材变动优先换位',a[2]=='right' and b[2]=='left')
ok('说明左侧不遮左侧',framing.reserved(dict(r,text='左侧这只杯子。'),probe,[],4)[2]=='right')
ok('时长不足交出整屏',framing.reserved(r,probe,[],1)[1]=='off')
ok('快速运动交出整屏',framing.reserved(r,dict(probe,motion=42.),[],5)[1]=='off')
ok('情绪改变镜头',framing.reserved(dict(r,feeling='共情'),probe,[],4)[1]=='wide')
ok('不要在拥挤区画小窗',framing.reserved(r,dict(probe,zones={k:1.3 for k in probe['zones']}),[],4)[1]!='small')
def span(**kw):
    return dict(dict(row=0,cue='x',first=0,end=100,mode='small',layout='round',side='right',room='paper',zoom=[.32,.32],reason='演示',transition='cut',lead=False),**kw)
def place(rows,spans,v=False,live=False):
    return framing.refine(dict(adaptive={},vertical=v,recording=live),rows,copy.deepcopy(spans))
flat=span(mode='full',side='center',layout='center',room='studio',zoom=[.784,.799])
s=place([r,r],[flat,dict(flat,first=100,end=200,row=1)],live=True)
ok('原片全屏无位移',all(x['offset']==0 and x['room']=='camera' for x in s))
ok('同景连续推拉不归零',s[1]['zoom'][0]==s[0]['zoom'][1])
foot=span(room='footage',side='left',layout='floating')
v=place([r,dict(r,feeling='收束')],[foot,dict(foot,row=1,first=100,end=220)],v=True)
ok('竖屏观察和收束不同构图',[x['layout'] for x in v]==['beside','upper'])
ok('竖屏保留主体空区',v[0]['side']=='left' and v[1]['side']=='upper')
u=dict(r,asset=None,graphic='network',figure={'chain':['A','B']})
ok('连贯推演不跳轴',framing.graph(u,'network',[span(layout='inset')],[u])=='inset')
ok('密集关系交给图解',framing.graph(dict(u,figure=dict(nodes=list('abcde'))),'',[],[u])=='diagram')
ok('回扣保留首次位置',framing.choose_side(dict(r,echo={'cue':'P'}),[span(cue='P',side='left'),span(cue='q',side='right')])=='left')
ok('长时间同位应复看',framing.inspect([dict(span(end=400),anchor='low',focus='素材')])['review_stationary']==['x'])
ok('同输入稳定',a==framing.reserved(r,probe,[],4))
import production,depth
from source import edit
pro=production.select(production.MULTI,None)
card=production.select(production.CARD,'knowledge')
story=production.select(production.STORY,None)
ok('先选类型再选颜色',card['kind']==production.CARD and card['look']=='knowledge')
raw=dict(duration=3500,silence=[[1300,2250]],lines=[dict(id='A',start=0,end=1170,text='等一会儿'),dict(id='B',start=2300,end=3500,text='他回来了')])
ok('情绪停顿受保护',not edit(raw,production.protect(story,raw))['cuts'] and bool(edit(raw,production.protect(card,raw))['cuts']))
u=dict(r,graphic='process',id='1',text='先洗净，再晾干。',chapter=1,request='',words=[],asset=None,figure=dict(items=['先洗净','再晾干']),why=[],layer_hash='x',terms=[],first_frame=0,end_frame=70)
seq=dict(shots=[u],adaptive={},frames=70)
copyseq=copy.deepcopy(seq);production.apply(copyseq,card)
ok('卡片保留顺序',copyseq['shots'][0]['words']==['先洗净','再晾干'] and copyseq['shots'][0]['graphic']=='card')
ok('主讲位置稳定',production.stage(copyseq,copyseq['shots'])['spans'][0]['layout']=='glass')
storyseq=copy.deepcopy(seq);production.apply(storyseq,story)
ok('空镜不强插数据图',storyseq['shots'][0]['graphic']=='talk')
production.apply(seq,pro);ok('原多轨结构不改变',seq['shots'][0]['graphic']=='process')
title=dict(u,graphic='talk',backword='重点',show=[520])
ok('仅原词后分割',depth.request(dict(shots=[title]))[0]['first']==13)
ok('不短促闪现',not depth.request(dict(shots=[dict(title,end_frame=18)])))
ok('卡片不自动抠像',not depth.request(dict(shots=[title],production=card)))
try:depth.convert(b'@\\0',1)
except Exception:checks.append('损坏遮罩拦截')
else:raise AssertionError('损坏遮罩拦截')
from types import SimpleNamespace
for vert in [False,True]:
    h,w=(1920,1080) if vert else (1080,1920)
    base=np.full((h,w,3),50,np.uint8)
    show=SimpleNamespace(job=dict(vertical=vert,production=card,frames=100,depth=dict(files={'k':dict(first=0,end=60)})),
        P=SimpleNamespace(set=base,get=lambda *_:frame),camera=SimpleNamespace(image=lambda *_:base,get=lambda *_:base),
        caps=[dict(text='先看讲述者，再看原件。')],times=[0],minfont=100,mask_id='k',masks=np.zeros((60,48,48),np.uint8))
    show.masks[:,8:,20:28]=255
    sig='竖屏' if vert else '横屏'
    words=['看看这个数字是怎么来的','第一步先把所有材料摊开','然后按不同的用途来分类']
    for layout,n in [('glass',1),('glass',3),('plate',0)]:
        row=dict(r,words=words[:n],show=[80]*n,start=0,match='例子')
        photo=alternate.frame(show,span(layout=layout),row,30)
        lane=photo[1140:1545,140:] if vert else photo[616:889,1180:1640]
        ok(sig+layout+str(n)+'右侧文案与字幕',photo.shape==base.shape and lane.max()>180 and show.minfont>=40 and show.minfont<100)
    back=base.copy()
    ok(sig+'双侧背字',depth.behind(show,back,dict(id='k',backword='左右对照'),25) and back[:,:w//3].max()>180 and back[:,2*w//3:].max()>180)
    try:portrait.text(base,'边界',w if vert else w/2,h/2 if vert else h,62)
    except ValueError:checks.append(sig+'真实越界拦截')
    else:raise AssertionError('没有拦截越界')
def trial(tweak=None,change=None,kind=pro):
    labels=['原本这一步需要两天。','接着呢？','换条路径只要一天。']
    trial_rows=[dict(id='N'+str(i),chapter=1,caption_idx=i,text=t,graphic=g,start=lo,stop=hi,show=hit,ask=i==1)
        for i,(t,g,lo,hi,hit) in enumerate(zip(labels,['schedule','talk','schedule'],[0,3100,3300],[3100,3300,5900],[[1050],[],[4580]]))]
    for k,patch in (tweak or {}).items():trial_rows[k].update(patch)
    caps=[dict(cue=r['id'],text=r['text'],start=r['start'],stop=r['stop']) for r in trial_rows]
    if change:caps[-1].update(change)
    snapshot=copy.deepcopy(trial_rows)
    staging.protect_questions(dict(production=kind,shots=trial_rows),caps)
    assert [{k:v for k,v in r.items() if k!='display_until'} for r in trial_rows]==snapshot
    return trial_rows,caps
qs,caps=trial()
ok('延长问题显示且不改原声和揭晓',caps[1]['stop']==caps[2]['start']==3920 and qs[1]['stop']==3300 and qs[2]['show']==[4580])
for label,k,fields in [('下一章',2,dict(chapter=2)),('下一句需立即揭晓',2,dict(show=[3310])),
    ('上句带素材',0,dict(asset='object')),('本句带背字',1,dict(backword='再看')),('手势指定方向',1,dict(text='左边呢？')),
    ('下句需取证',2,dict(request='证据待核')),('不相关图解',2,dict(graphic='matrix')),('原件',0,dict(graphic='document')),
    ('不推测隐藏时间',2,dict(show=[None])),('非疑问',1,dict(ask=False)),('跨句回看',2,dict(echo={'cue':'N0'}))]:
    ok(label+'不借时间','display_until' not in trial({k:fields})[0][1])
ok('下一句够读才能借','display_until' not in trial(change=dict(stop=3999))[0][1])
ok('不改变空镜拍点','display_until' not in trial(kind=story)[0][1])
ss=[dict(span(),row=i,first=a,end=b,anchor='high',focus='信息图',backdrop=None,pulse=a) for i,(a,b) in enumerate([(0,78),(78,82),(82,147)])]
ss[1].update(mode='full',anchor='center',layout='center',side='center')
staging.keep_board(qs,ss)
ok('主讲继续无五帧闪切',ss[1]['row']==1 and ss[1]['art_row']==0 and ss[1]['mode']==ss[0]['mode'] and ss[1]['anchor']=='high')
ok('图解仍在整帧边界连续',ss[1]['end']==ss[2]['first']==98 and ss[2]['pulse']>=98 and ss[2]['end']==147)
from blocking import readable
titles=[dict(graphic='talk',backword='关键',words=['关键'],show=[cut],end_frame=100) for cut in (2850,3510)]
staging.omit_flash(titles)
ok('可读的背字保留',titles[0]['backword']=='关键')
ok('迟到的背字退回原画',titles[1]['omitted_backword']['at']==3510 and not titles[1]['show'] and 'backword' not in titles[1])
result=[dict(name='样本',rank=2)]
score=dict(id='N0',chapter=1,graphic='ledger',show=[3300,3750],first_frame=0,end_frame=100,start=0,stop=4000,
           figure=dict(hypothesis=True,events=[dict(after=result)]))
reply=dict(id='N1',chapter=1,graphic='talk',ask=True,show=[],focus_time=4000,start=4000,stop=8000,first_frame=100,end_frame=200)
nextpage=dict(reply,graphic='ledger',figure=dict(previous=result,source='N0',hypothesis=True,events=[]))
for x in [reply,nextpage]:
    held=readable([score,x])
    ok(x['graphic']+'承接最终状态',held[0]['end_frame']==held[1]['first_frame']==122 and held[0]['extra_frames']==22)
ok('不改实测口播时刻',score['stop']==4000 and reply['start']==4000 and not score.get('extra_frames'))
for title,x in [('跨章',dict(nextpage,chapter=2)),('新假设',dict(nextpage,figure=dict(nextpage['figure'],hypothesis=False))),
                ('结果不同',dict(nextpage,figure=dict(nextpage['figure'],previous=[]))),('新事件',dict(nextpage,show=[4010])),
                ('短回答',dict(reply,end_frame=132)),('需要材料',dict(reply,asset='x')),('真实原件',dict(reply,graphic='document'))]:
    ok(title+'不占用下一句',readable([score,x])[0]['end_frame']==100)
plain=dict(reply,focus_time=None,host='wide')
for label,kw in [('背字',dict(backword='新词',words=['新词'],show=[4020])),('证据',dict(request='证据待核')),('新素材',dict(asset='v')),
    ('无明确锚点的陈述',dict(ask=False)),('片尾',dict(closing=True)),('转章',dict(tab=True)),('回看',dict(echo=dict(cue='N0'))),
    ('近处金句',dict(graphic='keyline',show=[4040])),('未知内容点',dict(graphic='keyline',show=[]))]:
    ok('无焦点时不借用'+label,readable([score,dict(plain,**kw)])[0]['end_frame']==100)
ok('纯陈述只借到明确重点之前',readable([score,dict(plain,ask=False,focus_time=4600)])[0]['end_frame']==111)
ok('无素材的反问可在原图上说',readable([score,plain])[0]['end_frame']==122)
ok('其他图也不盖住背字',readable([dict(score,graphic='network'),dict(plain,backword='新词',show=[4020])])[0]['end_frame']==100)
print(json.dumps(dict(passed=len(checks),tests=checks),ensure_ascii=False,indent=2))
