"""Fifth lesson. No online service, credentials, browser UI or real user profile."""
import json
from pathlib import Path
import subprocess
import shutil
import sys
import pytest

from engine.registry import resolve_template
from engine.screen_cli import run
from engine.screen_request import AUTO,EDIT,route,style_from,read,save,store_style
from engine.screen_timing import cuts,retime,map_time,split,srt_read,srt_write
from engine.screen_parts import load

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('intent,owner',[
    ('我现在要去做录屏操作，嗯，我已经有了录屏了，你帮我把它剪好。',EDIT),
    ('我想录一个操作教程，需要准备什么？',AUTO),
    ('我现在要做一个权限设置操作，我希望要做录屏，你需要准备什么？',AUTO),
    ('不用再录屏，我已经录好了帮我剪',EDIT),
    ('请把这段录屏的停顿都去掉',EDIT),
    ('已有录屏，重新录一遍',AUTO),
    ('帮我录屏后剪好',AUTO),
    ('给我录一个怎么调整表格宽度的教程',AUTO),
    ('我有一段录屏，帮我加字幕',EDIT),
    ('用 auto-screen-demo，打开这个网页自动操作录屏并配音成片：导出这张表。',AUTO),
    ('用 screen-demo-edit 的极简浅白风，把我文件夹里的录屏精剪并包装成教程视频。',EDIT)
])
def test_select(intent,owner):
    assert route(intent)['matched_skill']==owner

def test_prompt_only_for_gap():
    assert '录好' in run(EDIT,['--intent','我有一段录屏，帮我加字幕'])['question']
    assert '什么操作' in run(AUTO,['--intent','我想录一个操作教程，需要准备什么？'])['question']
    task=run(AUTO,['--intent','请自动录屏演示导出表格'])
    assert task['status']=='prepare_capture' and task['question'] is None
    assert route('录屏')['status']=='needs_input'
    assert route('录屏，修改video-factory')['status']=='out_of_scope'
    assert route('我有录屏需要精剪，竖屏横屏都要')['status']=='needs_input'
    assert route('两种模式 screen-demo-edit auto-screen-demo')['status']=='needs_input'
    assert route('用 story-book-motion 的代码动画：我有录屏') is None

@pytest.mark.parametrize('skill',[AUTO,EDIT])
def test_register_and_select(skill):
    for family,key,style in [('paper','A','极简浅白风'),('dark','B','科技深色风'),('course','C','16:9 横版课程风')]:
        assert resolve_template(key,skill=skill).id==skill+'-'+family
        assert style_from(skill,style)['family']==family
    assert style_from(skill,'横屏')['ratio']=='16:9'
    assert style_from(skill,'竖屏')['ratio']=='9:16'

def test_optional_file_choices(tmp_path):
    args=['--source',str(tmp_path),'--intent','我有录屏，帮我剪']
    assert run(EDIT,args)['choices']==[]
    (tmp_path/'demo.mp4').touch()
    assert run(EDIT,args)['prepared']
    (tmp_path/'second.MOV').touch()
    assert run(EDIT,args)['choices']==['demo.mp4','second.MOV']

@pytest.mark.parametrize('skill',[AUTO,EDIT])
def test_save_and_restore(tmp_path,monkeypatch,skill):
    home=tmp_path/'styles'
    monkeypatch.setenv('AIXIAO_SCREEN_STYLES',str(home))
    old=style_from(skill,'')
    edit=style_from(skill,'只把第二步改成蓝色，再多停2秒',old)
    assert old['steps']=={} and {**edit,'steps':{}}==old
    assert edit['steps']=={'2':{'accent':'#2875f7','hold':2.0}}
    single=style_from(skill,'第二步往左移',edit)
    assert single['steps']['2']['shift']=='左' and single['steps']['2']['hold']==2
    save(tmp_path/'project.json',dict(skill=skill,style=edit,files={'source':'source.mp4'},plan={'title':'示例'},original={'style':old}))
    assert route('恢复原样',tmp_path)['matched_skill']==skill
    args=['--from-project',str(tmp_path),'--intent']
    r=run(skill,args+['保存成我的专属风格，以后照这个出'])
    assert r['status']=='saved'
    assert read(r['file'])==dict(skill=skill,style=edit)
    assert run(skill,args+['恢复原样'])['style']==old
    assert style_from(skill,'',personal=r['name'])==edit
    assert store_style(skill,r['name'],single).name=='v0002.json'
    assert style_from(skill,'',personal=r['name'])==single
    assert read(r['file'])['style']==edit
    with pytest.raises(ValueError):store_style(skill,'../escape',edit)
    with pytest.raises(ValueError):style_from(EDIT if skill==AUTO else AUTO,'',personal=r['name'])
    assert style_from(skill,'')==old

def test_retime_cues(tmp_path):
    d=cuts(20,[(2,6),(8,11)],.2,[(3,4)])
    assert abs(d[-1][-1]-14.8)<1e-4
    assert abs(map_time(map_time(12,d),d,True)-12)<1e-4
    rows=retime([[0,1,'带讲解'],[4.1,5,'静音'],[12,13,'核对结果']],d)
    assert [x[-1] for x in rows]==['带讲解','核对结果']
    srt_write(tmp_path/'demo.srt',rows)
    assert srt_read(tmp_path/'demo.srt')==rows
    assert split(1,3,'第一步打开软件，第二步打开刚才保存的文件。')[0][0]==1

def test_trace_checks():
    check=load(AUTO,'trace').check
    data=dict(verified=True,frames=[[0,'first.jpg'],[1,'end.jpg']],moves=[[.3,2,3]],width=120,height=100,
              actions=[dict(index=1,before=0,at=.4,end=1,verified=True,rect=[0,0,50,30])])
    assert len(check(data))==1
    for delta in [dict(verified=False),dict(width=0),dict(moves=[]),dict(frames=[[.9,'e.jpg'],[1,'a.jpg']]),dict(frames=[[0,'../e.jpg'],[1,'a.jpg']])]:
        with pytest.raises(ValueError):check({**data,**delta})

@pytest.mark.skipif(shutil.which('node') is None,reason='Node unavailable')
def test_no_browser_for_unsafe_capture(tmp_path):
    def validate(url,step):
        q=tmp_path/'plan.json'
        q.write_text(json.dumps(dict(url=url,steps=[step])),encoding='utf-8')
        return subprocess.run(['node',ROOT/'skills'/AUTO/'scripts'/'capture.cjs','--preview',q],capture_output=True,timeout=10)
    normal='https://example.org/'
    check=dict(action='view',selector='#result',expect={'text':'done'})
    assert validate(normal,check).returncode==0
    for url,s in [('http://example.org/',check),('file:///tmp/page',check),('https://localhost/',check),
                  (normal,dict(action='click',selector='#send',expect={'count':1})),(normal,dict(action='view',selector='#result'))]:
        assert validate(url,s).returncode!=0

def test_avoid_flashing_silent_instruction():
    pytest.importorskip("numpy")
    from engine.screen_sound import speech_only
    rows=[[0,1,'打开面板'],[1.1,4.7,'静默操作'],[5,5.36,'好'],[5.4,7,'看结果']]
    quiet=[(1.0,5.0)]
    edl=cuts(7,quiet)
    captions=retime(speech_only(rows,quiet,edl),edl)
    assert [t for _,_,t in captions]==['打开面板','好','看结果']


def test_mute_source_stops(tmp_path):
    pytest.importorskip("numpy")
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        pytest.skip('Requires FFmpeg')
    from engine.screen_sound import build_sound
    p=tmp_path/'silent.mp4'
    subprocess.run(['ffmpeg','-v','error','-nostdin','-f','lavfi','-i','color=s=160x100:d=1.1','-an','-c:v','mpeg4',p],check=True,timeout=20)
    with pytest.raises(ValueError,match='静音'):
        build_sound(EDIT,dict(source=str(p)),style_from(EDIT,''),tmp_path,{})
    assert not (tmp_path/'video.mp4').exists()
