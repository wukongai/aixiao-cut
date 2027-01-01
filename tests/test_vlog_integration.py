"""Public CLI, template registry, existing routes and safe failure cases."""
from pathlib import Path
import subprocess as sp
import sys,json
import pytest
from engine.registry import discover_templates

BASE=Path(__file__).resolve().parents[1]
CHILD=BASE/'skills/vlog-beat-cut'
HUB=BASE/'skills/aixiao-cut/scripts/route_workbench.py'
RUN=CHILD/'scripts/run.py'

def execute(tool,msg,*args):
    r=sp.run([sys.executable,'-B',tool,'--intent',msg,*args],capture_output=True,text=True,timeout=32)
    assert r.returncode in (0,2),r.stderr
    return json.loads(r.stdout)


@pytest.mark.parametrize('code,title',[('A','高燃强鼓点卡点风'),('B','日系胶片治愈风'),('C','好物种草弹窗风')])
def test_three(code,title):
    items=[i for i in discover_templates() if i.skill=='vlog-beat-cut']
    assert len(items)==3 and len({i.data['audio']['music'] for i in items})==3
    tpl=next(i for i in items if i.style_code==code)
    assert title==tpl.display_name and (CHILD/'assets'/tpl.data['audio']['music']).is_file()
    s=f'用 vlog-beat-cut 的{title}，把我文件夹里的手机实拍剪成卡点短视频，片头标题用【从录屏到日系胶片治愈风：空镜解说】。'
    r=execute(HUB,s,'--json')
    assert r==execute(RUN,s,'--route-only')
    assert r['matched_skill']==tpl.skill and r['style_code']==code and r['scene_type']=='footage'
    assert r['manuscript']=='从录屏到日系胶片治愈风：空镜解说'


@pytest.mark.parametrize('text',[
 '按文稿做空镜混剪解说：旅行 Vlog 怎么做？',
 '用 auto-screen-demo 录屏教我剪实拍卡点短片',
 '用 mg-data-explainer 做数据可视化图表：实拍 Vlog。',
 '用 story-book-motion 制作代码动画：有人在拍实拍卡点视频。',
 '帮我蒸馏审片这条卡点 Vlog',
 '发布到抖音，剪实拍卡点快剪',
 '用 vlog-beat-cut 做空镜解说',
 '用 vlog-beat-cut 做日系胶片治愈风和高燃强鼓点卡点风'])
def test_stays_in_scope(text):
    assert execute(HUB,text,'--json').get('matched_skill')!='vlog-beat-cut'


def test_existing_project_switch_and_quotes(tmp_path):
    (tmp_path/'project.json').write_text(json.dumps(dict(skill='vlog-beat-cut',style={'base':'B'})))
    def owner(s):return execute(HUB,s,'--json','--from-project',tmp_path)
    assert owner('用代码微课：我的周末')['matched_skill']=='ppt-motion-course'
    assert owner('用图片翻页课件：我的周末')['matched_skill']=='image-flip-course'
    assert owner('改为录制实操')['matched_skill']=='auto-screen-demo'
    assert owner('用vlog-beat-cut和ppt-motion-course叠加')['status']=='needs_input'
    assert owner('片头标题用【如何制作“录屏”】')['manuscript']=='如何制作“录屏”'
    assert owner('只把第二镜调暖')['style_code']=='B'


def test_blockers(tmp_path):
    cmd='用 vlog-beat-cut 剪手持实拍，标题用【树下】'
    bare='用 vlog-beat-cut 的日系胶片治愈风'
    assert '标题' in execute(RUN,bare,'--media',tmp_path)['reason']
    out=tmp_path/'existing';out.mkdir()
    assert '5–8' in execute(RUN,cmd,'--media',tmp_path)['reason']
    for j in range(5):(tmp_path/f'{j}.mp4').write_bytes(bytes(11))
    assert '同名' in execute(RUN,cmd,'--media',tmp_path,'--out',out)['reason']
    assert '授权' in execute(RUN,cmd,'--media',tmp_path,'--apply')['reason']
    assert '无法解码' in execute(RUN,cmd,'--media',tmp_path)['reason']
    assert not list(out.iterdir())


def test_real_timing_and_tracking():
    sys.path.insert(0,str(CHILD/'scripts'))
    from scout import track_changes
    from cutlist import editlist
    try:
        info=[dict(name=str(i),features=[[40,120,22,4,.55,.5,48 if j<12 else 0,1,.2] for j in range(70)],seconds=7) for i in range(6)]
        style={'shots':{'12':{'warm':15}},'pace':0,'base':'B'}
        s=editlist(info,style,{})
        assert all(60<=r['frames']<=72 and r['warm']==0 and r['start']>=1 for r in s)
        assert sum(q['frames'] for q in s)==384
        assert track_changes([[.01,.02,0,1]]*9)[0].max()==0
        assert max(track_changes([[.01,.02,0,1],[-.02,0,0,1]])[0])>10
        with pytest.raises(ValueError):editlist(info,{**style,'base':'C'},{})
    finally:sys.path.pop(0)
