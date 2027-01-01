"""Offline contract checks. No network, private recordings, or profile state."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
from engine.registry import discover_templates

ROOT=Path(__file__).resolve().parents[1]
SKILL='broll-voice-story'
CHILD=ROOT/'skills'/SKILL
TOOLS=CHILD/'scripts'
MASTER=ROOT/'skills'/'aixiao-cut'/'scripts'/'route_workbench.py'

def cli(script,*args,rc=0):
    result=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],capture_output=True,text=True,timeout=30)
    assert result.returncode==rc,(result.stdout,result.stderr)
    return json.loads(result.stdout)

def route(s,*args):
    return cli(MASTER,'--json','--intent',s,*args)

@pytest.mark.parametrize('key,name',[('A','青橙电影商业风'),('B','黑金认知观点风'),('C','温暖治愈散文风')])
def test_style_once(key,name):
    items=[x for x in discover_templates() if x.skill==SKILL]
    assert len(items)==3 and len({x.data['audio']['music'] for x in items})==3
    item=next(x for x in items if x.style_code==key)
    assert item.display_name==name
    assert (ROOT/'skills'/'text-motion-card'/'templates'/'music'/item.data['audio']['music']).is_file()
    text='他想做一条开箱视频，后来又录屏，讲了如何推布丁。'
    s=f'用 {SKILL} 做空镜混剪解说，选{name}，9:16 竖屏：【{text}】'
    result=route(s)
    assert (result['matched_skill'], result['style_code'],result['manuscript'])==(SKILL,key,text)

@pytest.mark.parametrize('cmd',[
    '按我实拍的开箱素材动作剪，选青橙电影商业风：拆开盒子。',
    '按鼓点剪旅行 Vlog，温暖治愈散文风：街边的行人。',
    '第六关帮我把开箱视频按动作剪辑：撕开盒子',
    '代码动画，故事里他在做空镜解说。',
    'MG+数据可视化动态图表+科技深黑数据风+他想做空镜解说。',
    '水墨+她在制作空镜混剪解说。',
    '空镜混剪解说，推布丁：我的文案',
    '空镜混剪解说，审核素材：我的文案'
])
def test_non_broll(cmd):
    assert route(cmd).get('matched_skill')!=SKILL

def test_new_shots_and_gaps(tmp_path):
    new=cli(TOOLS/'run.py','--request','空镜混剪解说，直接创作空镜：海面泛起一道波纹。')
    assert new['status']=='needs_generated_video' and '波纹' in new['prompts'][0]
    result=cli(TOOLS/'run.py','--request','空镜混剪解说：太阳升起。','--user-only','--media',tmp_path,rc=2)
    assert result['status']=='blocked' and not list(tmp_path.iterdir())

def test_project_ownership(tmp_path):
    (tmp_path/'project.json').write_text(json.dumps(dict(skill=SKILL,style={'style_code':'B'})))
    old=['--from-project',tmp_path]
    assert route('改为录制实操',*old)['matched_skill']=='auto-screen-demo'
    assert route('改为已有录屏精剪',*old)['matched_skill']=='screen-demo-edit'
    assert route('改成实拍 Vlog，按动作剪辑',*old).get('matched_skill')!=SKILL
    assert route('换稿：全新内容。',*old)['manuscript']=='全新内容。'
    for s in ('只把第二个镜头调暖','配乐轻一点','保存成我的专属风格，以后照这个出'):
        assert route(s,*old)['style_code']=='B'
    (tmp_path/'project.json').write_text(json.dumps(dict(skill=SKILL,style=None)))
    assert route('配乐轻一点',*old)['status']=='needs_input'

def test_personal_and_selection():
    assert cli(CHILD/'tests'/'check.py')['passed']
