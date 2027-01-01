"""Public trigger, source provenance and offline failure checks. No real downloads."""
from pathlib import Path
from types import SimpleNamespace
import json,subprocess,sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
CHILD=ROOT/'skills'/'vlog-beat-cut'/'scripts'
HUB=ROOT/'skills'/'aixiao-cut'/'scripts'/'route_workbench.py'
sys.path.insert(0,str(CHILD))
import intake,stock,assembly
from vlog_route import route
from choice import standard

def invoke(script,intent,*args):
    return json.loads(subprocess.check_output([sys.executable,'-B',script,'--intent',intent,*args],text=True,timeout=30))

@pytest.mark.parametrize('msg,code',[
    ('用 vlog-beat-cut 没素材，找女生的手开箱手机，剪成好物种草弹窗风','C'),
    ('没素材，帮我搜城市夜景剪一条卡点短视频','A'),
    ('没有素材，帮我找女生开箱手机的实拍，剪个视频','C'),
    ('用 vlog-beat-cut 的日系胶片治愈风帮我搜海边清晨的实拍','B')])
def test_both_routes(msg,code):
    for route_result in (invoke(HUB,msg,'--json'),invoke(CHILD/'run.py',msg,'--route-only')):
        assert route_result['matched_skill']=='vlog-beat-cut' and route_result['style_code']==code
    p=invoke(CHILD/'run.py',msg,'--prepare')
    assert p['base']==code and p['mode']=='topic' and p['required']==(12 if code=='A' else 8)
    assert p['queries'] and all(q.startswith('site:pexels.com/video/') for q in p['queries'])

@pytest.mark.parametrize('n,needed',[(0,12),(1,4),(3,2),(4,1),(5,0),(6,0),(8,0),(10,0)])
def test_local_first(monkeypatch,tmp_path,n,needed):
    def audit(files,style):
        return [dict(name=f.name,sha=stock.digest(f)) for f in files],[]
    monkeypatch.setattr(intake,'assess',audit)
    for i in range(n):(tmp_path/f'private-{i}.mp4').write_bytes(bytes([i+1]))
    p=intake.discover(route('用 vlog-beat-cut 自动搜城市夜景，标题用【private】'),tmp_path,standard('A'))
    assert p['required']==needed and bool(p['queries'])==bool(needed)
    assert 'private' not in str(p['queries'])
    assert len(p['local'])==min(n,8)
    if n>8:
        args=SimpleNamespace(media=tmp_path,apply=True,pool=[],out=tmp_path/'copies')
        assert assembly.prepare(args,p)['local']==8
        assert (args.out/'01.mp4').read_bytes()==bytes([1])
        assert (args.out/'origins.json').exists()

def test_explicit_own_and_no_search(tmp_path):
    for intent in ['我的文件夹里有三段，缺的补海边','只用我的素材剪海边','别上网，想看夜景']:
        r=invoke(CHILD/'run.py','用 vlog-beat-cut '+intent,'--prepare')
        assert r['status']=='needs_input' and not r.get('queries')
    p=invoke(CHILD/'run.py','用 vlog-beat-cut 只用我的素材剪海边','--media',tmp_path,'--prepare')
    assert p['status']=='needs_input' and '原片目录' in p['reason'] and 'queries' not in p
    blocked=invoke(CHILD/'run.py','用 vlog-beat-cut 别联网，剪海边','--media',tmp_path,'--prepare')
    assert blocked['status']=='needs_input' and '不联网' in blocked['reason'] and 'queries' not in blocked

def test_rejected_and_duplicate(monkeypatch,tmp_path):
    import scout,cutlist  # Bind the real cutter before patching the intake-only probe.
    for i in range(5):(tmp_path/f'{i}.mp4').touch()
    def sample(f):
        if f.stem=='1':raise subprocess.CalledProcessError(1,['probe'])
        return dict(sha='one' if f.stem in ('2','3') else f.stem,seconds=5)
    monkeypatch.setattr(scout,'scan',sample)
    monkeypatch.setattr(scout,'options',lambda row,n:row['sha']!='4')
    p=intake.discover(route('用 vlog-beat-cut 剪夜景'),tmp_path,standard('A'))
    assert len(p['rejected'])==3 and p['required']==3 and len(p['local'])==2

def test_foreign_urls_repeat_and_failure(monkeypatch,tmp_path):
    u='https://www.pexels.com/video/pier-100111/'
    plan={'key':'k','queries':['pier']}
    h={'key':'k','results':[[u,u,'https://example.org/video/pier-111000/',u+'?a=2',u.replace('pier','ai-generated')]]}
    items=stock.results(plan,h)
    assert len(items)==1 and items[0]['id']=='100111'
    with pytest.raises(ValueError):stock.results(plan,dict(h,key='foreign'))
    def fail(*a,**kw):raise subprocess.TimeoutExpired('network',1)
    monkeypatch.setattr(stock.sp,'run',fail)
    assert 'error' in stock.collect(items[0],tmp_path,None)
    assert not (tmp_path/'100111.mp4').exists()

def test_mismatch_license_product_and_changes(tmp_path):
    def save(file,obj):file.write_text(json.dumps(obj))
    pool=tmp_path/'pool';pool.mkdir()
    raw=pool/'100111.mp4';raw.write_bytes(b'first')
    row=dict(id='100111',license=stock.LICENSE,sha=stock.digest(raw),seconds=12,url='https://www.pexels.com/video/box-100111/')
    save(pool/'stock.json',dict(key='x',items=[row]))
    args=SimpleNamespace(pool=[pool],selection=tmp_path/'selected.json',media=tmp_path)
    p=dict(required=2,key='x',local=[],base='C')
    part=dict(id=row['id'],start=0,length=3.2,visual='打开外盒')
    sel=dict(key='x',shots=[part,part],rights_reviewed=False,same_product=False)
    for why,extra in [('许可',{}),('商品',dict(rights_reviewed=True)),('重复',dict(same_product=True))]:
        sel.update(extra);save(args.selection,sel)
        with pytest.raises(ValueError,match=why):assembly.reviewed(args,p)
    raw.write_bytes(b'changed')
    with pytest.raises(ValueError,match='变化'):assembly.reviewed(args,p)

def test_archive_rejects_mismatch(tmp_path):
    p=intake.discover(route('用 vlog-beat-cut 剪城市夜景'),None,standard('A'))
    f=tmp_path/'request.json';f.write_text(json.dumps(dict(p,title='changed')))
    with pytest.raises(ValueError,match='变化'):stock.request(f)


@pytest.mark.parametrize('dest',['https://evil.invalid/a.mp4','http://videos.pexels.com/file','https://user@videos.pexels.com/file','https://videos.pexels.com.evil.invalid/a'])
def test_redirect_is_checked_before_request(tmp_path,monkeypatch,dest):
    calls=[]
    def bounce(cmd,**opts):
        calls.append(cmd[-1])
        return SimpleNamespace(stdout='302\n'+dest)
    monkeypatch.setattr(stock.sp,'run',bounce)
    with pytest.raises(ValueError,match='跳转'):stock.download('110000',tmp_path/'clip')
    assert calls==['https://www.pexels.com/download/video/110000/']


def test_own_receipt_cannot_be_replaced_by_public_material(tmp_path):
    req=route('用 vlog-beat-cut 只用我的素材剪海边')
    receipt=dict(clips=[dict(kind='stock')])
    receipt['seal']=intake.plan_id(receipt)
    (tmp_path/'origins.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError,match='只用本地'):assembly.provenance(tmp_path,[],None,req)

def test_hands_only_and_one_scene_per_beat():
    from cutlist import editlist
    user=route('用 vlog-beat-cut 的好物种草弹窗风，女生开箱手机，只拍手，不要看到人')
    assert intake.discover(user,None,standard('C'))['hands_only'] is True
    for n in (5,8,12):
        shots=[dict(name=f'{j}.mp4',features=[[40,120,22,4,.55,.5,0,1,.2] for i in range(80)],seconds=8) for j in range(n)]
        result=editlist(shots,standard('A'),{})
        assert [x['file'] for x in result]==list(range(n))
        if n==12:assert sum(x['frames'] for x in result)==360
        if n==8:assert len(editlist(shots,standard('A'),{},legacy=True))==12

def test_disallow_repeated_high_energy_camera(tmp_path):
    pool=tmp_path/'pool';pool.mkdir()
    raw=pool/'100111.mp4';raw.write_bytes(b'preview')
    row=dict(id='100111',license=stock.LICENSE,sha=stock.digest(raw),seconds=12,url='https://www.pexels.com/video/box-100111/')
    (pool/'stock.json').write_text(json.dumps(dict(key='x',items=[row])))
    args=SimpleNamespace(pool=[pool],selection=tmp_path/'selected.json',media=tmp_path)
    p=dict(required=2,key='x',local=[],base='A')
    part=dict(id=row['id'],start=0,length=3.2,visual='过马路')
    args.selection.write_text(json.dumps(dict(key='x',shots=[part,dict(part,start=5)],rights_reviewed=True,same_product=True)))
    with pytest.raises(ValueError,match='机位'):assembly.reviewed(args,p)
    with pytest.raises(ValueError,match='只拍手'):assembly.reviewed(args,dict(p,base='C',hands_only=True))

def test_action_edits_keep_product_and_use_disjoint_beats(tmp_path):
    import composition
    from copy import deepcopy
    data=[dict(name='a',w=1080,h=1920,seconds=8,features=[[40,120,22,4,.1,.1,0,1,.2] for _ in range(80)])]
    def action(i):
        return dict(primary=True,action=['包装正面','揭开盒盖','展示设备'][i],window=[2*i,2*i+2],
                    box=[.3,.2,.8,.7],beats=3,label='可见按键' if i==2 else '',hands_checked=True)
    notes={'a':dict(actions=[action(i) for i in range(3)])}
    def render(n):return composition.action_edit(data,n,standard('C'),True)
    shots=render(notes)
    assert [s['at'] for s in shots]==[0,36,72]
    assert all(s['focus'][0]==.55 for s in shots)
    for change in [dict(action='包装正面'),dict(window=[1,3]),dict(box=[0,0,.02,.2]),
                   dict(primary=False),dict(hands_checked=False),dict(beats=9)]:
        bad=deepcopy(notes)
        bad['a']['actions'][1].update(change)
        with pytest.raises(ValueError):render(bad)
    data[0].update(w=1920,h=1080)
    assert all(s['panel_width']>1000 for s in render(notes))

def test_fuzzy_duplicates_and_camera_scope():
    import composition
    import numpy as np
    rng=np.random.default_rng(100)
    clip=rng.uniform(0,210,(4,40,40)).astype('f')
    assert composition.similar(clip,clip[:,:,::-1]+6)
    assert not composition.similar(clip,clip[::-1])
    with pytest.raises(ValueError,match='机位'):
        composition.unique(['桥北 车流','桥北·车流'],'重复机位')

def test_no_search_one_local_take(monkeypatch,tmp_path):
    monkeypatch.setattr(intake,'assess',lambda files,s:([dict(name='owned.mp4',sha='abc')],[]))
    (tmp_path/'owned.mp4').touch()
    r=route('用 vlog-beat-cut 只用我的原片，开箱，设备为主')
    p=intake.discover(r,tmp_path,standard('C'))
    assert p['review_actions'] and not p['queries'] and not p['required']
    assert p['local_only'] and p['product_first']
    with pytest.raises(ValueError,match='不联网'):
        intake.discover(r,tmp_path,standard('C'),actions_short=True)
    r=route('用 vlog-beat-cut，把这条开箱原片剪得有高级感，产品为主，手只负责操作。')
    with pytest.raises(ValueError,match='关联'):
        intake.discover(r,None,standard('C'))
    p=intake.discover(r,tmp_path,standard('C'))
    assert p['review_actions'] and not p['queries']
    assert intake.discover(r,tmp_path,standard('C'),actions_short=True)['required']==4
    assert not intake.hands_only('只拍手机云台') and intake.hands_only('只拍手和手机')

def test_new_product_requires_visible_evidence():
    from composition import inspect_edit
    with pytest.raises(ValueError,match='产品'):
        inspect_edit([{'name':'clip'}],[dict(file=0)],{},standard('C'),False)
    with pytest.raises(ValueError,match='机位'):
        inspect_edit([{'name':'a'},{'name':'b'}],[dict(file=0),dict(file=1)],
                     {'a':dict(view='同一高架'), 'b':dict(view='同一高架')},standard('A'),False)
