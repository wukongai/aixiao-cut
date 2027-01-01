"""Portable Codex regressions. No browser, GPU, microphone, private assets or account."""
from pathlib import Path
import json
import pytest
from engine.screen_cli import run
from engine.screen_request import AUTO,EDIT,route,style_from,save,read,store_style
from engine.screen_parts import load

auto=load(AUTO,'lesson')
edit=load(EDIT,'evidence')
goal='用 auto-screen-demo 的科技深色风，打开 https://example.org/editor/ ，演示把「阅读计划」设为一级标题，在下一段写「周末读三页」并加粗「三页」，最后核对右侧预览，录成带讲解的竖屏教程。'

@pytest.mark.parametrize('text,owner',[
    ('用 screen-demo-edit 的 16:9 横版课程风，把文件夹里的录屏剪成操作教程。',EDIT),
    ('帮我精剪文件夹里的录屏',EDIT),('录好屏了，帮我去掉停顿',EDIT),
    ('用 auto-screen-demo 的科技深色风，打开 https://example.org/ 自动录屏',AUTO),
    ('我想录一个操作教程，需要准备什么？',AUTO)])
def test_spoken_requests(text,owner):
    assert route(text)['matched_skill']==owner

def test_preview_route_does_not_record(tmp_path):
    res=run(AUTO,['--intent',goal])
    assert res['prepared'] and res['actions']==['fill','type','check']
    assert run(AUTO,['--intent',goal,'--render','--out',str(tmp_path/'x')])['status']=='prepare_capture'
    assert not (tmp_path/'x').exists()
    assert run(AUTO,['--intent','用 auto-screen-demo 录桌面客户端里的安全开关'])['status']=='needs_desktop'
    assert run(AUTO,['--intent','用 auto-screen-demo，演示网页信息筛选'])['prepared'] is False

def test_markdown_uses_actual_input():
    q=auto.infer(goal)
    assert q['offline'] and not q['assets']
    assert q['steps'][0]['value']=='# 阅读计划'
    assert q['steps'][1]['value']=='\n\n周末读**三页**'
    assert q['steps'][-1]['expect']==dict(heading='阅读计划',body='周末读三页',bold='三页')
    assert all(s['say'] for s in auto.narrative(q)['steps'])
    assert auto.infer(goal.replace('周末读三页','周末看书')) is None
    assert auto.infer(goal.replace('三页」并','三页三页」并')) is None
    assert auto.infer(goal.replace('最后','再导出文件，最后')) is None

def test_numbered_steps_and_safety():
    prompt='打开 https://example.org/editor/ ，按步骤录屏：1. 在编辑区输入「课程」 2. 继续输入「笔记」 3. 核对预览显示「课程笔记」'
    q=auto.infer(prompt)
    assert q['steps'][1]['expect']=={'value':'课程笔记'}
    assert q['steps'][2]['expect']=={'exact':'课程笔记'}
    assert auto.infer(prompt.split('3.')[0]) is None
    for unsafe in [goal+'并删除文件',goal.replace('org/','org/?token=abc'),prompt.replace('在编辑区输入「课程」','点击「发送」')]:
        with pytest.raises(ValueError):auto.infer(unsafe)

def test_natural_refinement_and_template(tmp_path,monkeypatch):
    monkeypatch.setenv('AIXIAO_SCREEN_STYLES',str(tmp_path))
    original=style_from(AUTO,'科技深色风')
    new=style_from(AUTO,'只让第二步多停两秒，放大更明显一点，第三步换蓝色',original)
    assert new['steps']['2']['hold']==2 and new['steps']['2']['zoom']>original['zoom']
    assert new['steps']['3']=={'accent':'#2875f7'}
    assert original['steps']=={} and {**new,'steps':{}}==original
    first=store_style(AUTO,'演示课',new)
    saved=read(first)
    assert set(saved)=={'skill','style'}
    assert run(AUTO,['--intent','用 auto-screen-demo 的「演示课」，打开网页做演示'])['style']==new
    assert style_from(AUTO,'只把第二步停留久一点',original)['steps']['2']['hold']>0
    assert style_from(AUTO,'演示输入「换成红色」',original)==original

def test_focus_requires_unique_evidence():
    edl=[[1,4,0,3]]
    sample=[('阅读计划',.2,.25,.34,.35)]
    rows=[[0,2,'点开阅读计划']]
    out=edit.locate([(1,[sample])],rows,edl,1.)
    assert len(out)==1 and out[0]['label']=='阅读计划' and out[0]['start']==1
    assert not edit.locate([(1,[sample,sample])],rows,edl,1.)
    assert not edit.locate([(1,[sample])],[[0,2,'没有这个控件']],edl,1.)
    assert not edit.locate([(5,[sample])],rows,edl,1.)

def test_word_order_in_condensed_audio():
    rows=edit.align([[0,30,'先打开文档，沿链接进去，看这里']],[[0,2,0,2],[7,9,2,4],[10,11,4,5]])
    assert [r[-1] for r in rows]==['先打开文档','沿链接进去','看这里']
    assert 0<=rows[0][0]<rows[-1][1]<=5

def test_unauthorized_or_wrong_window(monkeypatch):
    guest=load(AUTO,'guest_window')
    monkeypatch.setattr(guest,'command',lambda args:'0')
    with pytest.raises(ValueError):guest.Recorder('app.training','lesson')
    monkeypatch.setattr(guest,'command',lambda args:'1')
    monkeypatch.setattr(guest,'front',lambda:dict(bundle='other',windows=[[1,'lesson',{}]]))
    with pytest.raises(ValueError):guest.Recorder('app.training','lesson')

def test_desktop_rejects_missing_evidence(tmp_path,monkeypatch):
    import numpy as np,cv2,base64
    capture=load(AUTO,'desktop')
    frame=base64.b64encode(cv2.imencode('.jpg',np.full((56,80,3),244,np.uint8))[1]).decode()
    session=tmp_path/'window.json'
    save(session,dict(source='macOS-guest-window',frames=[[0,frame],[1,frame]],actions=[dict(before=0,at=.1,end=1,action='view')]))
    plan=dict(window_session=str(session),steps=[dict(rect=[0,0,1,1],verify_text='预期结果')])
    monkeypatch.setattr(capture,'confirm',lambda *args:False)
    with pytest.raises(ValueError):capture.assemble(plan,tmp_path)
    assert not (tmp_path/'capture/take.json').exists()

@pytest.mark.parametrize('text',['不要保存成我的专属风格，只把第二步改蓝色','只把第二步改蓝色：字幕是“保存为模板”。','怎么保存成我的模板？'])
def test_only_explicit_save(text,tmp_path,monkeypatch):
    monkeypatch.setenv('AIXIAO_SCREEN_STYLES',str(tmp_path/'styles'))
    for skill in (AUTO,EDIT):
        home=tmp_path/skill
        home.mkdir()
        save(home/'project.json',dict(skill=skill,style=style_from(skill,'')))
        result=run(skill,['--from-project',str(home),'--intent',text])
        assert result['status']!='saved' and not (tmp_path/'styles').exists()

def test_reject_extra_actions_and_duplicate_labels():
    assert auto.infer(goal+'然后把页面滚到底部。') is None
    assert auto.infer(goal+'并切换到预览模式。') is None
    line=[('阅读计划',.2,.25,.34,.35),('阅读计划',.6,.25,.74,.35)]
    assert edit.locate([(1,[line])],[[0,2,'点开阅读计划']],[[1,4,0,3]],1.)==[]

@pytest.mark.parametrize('command,owner',[
    ('帮我录一个操作演示，录屏剪成横版课程风',AUTO),
    ('用 auto-screen-demo，录制一段操作教程，把录屏剪成横版课程风',AUTO),
    ('已有录屏，不要重录，帮我剪成教程',EDIT),
    ('我有录屏，帮我录制作业的教程，重新录一遍',AUTO)])
def test_record_then_cut(command,owner):
    assert route(command)['matched_skill']==owner

@pytest.mark.parametrize('command,speaker',[('导出成片：标题是“用男声”。',None),('不要换男声，导出成片',None),('只换男声','Ryan')])
def test_speaker_ignores_negation_and_quotes(command,speaker,tmp_path,monkeypatch):
    import engine.screen_sound as sound
    import engine.screen_movie as movie
    from types import SimpleNamespace
    cache={'request':{'speaker':'Serena'}}
    save(tmp_path/'take.json',{})
    save(tmp_path/'project.json',dict(skill=AUTO,files={'take':str(tmp_path),'speech_cache':cache},
                                    style=style_from(AUTO,''),plan={'steps':[{'say':'教大家操作'}]}))
    monkeypatch.setattr(movie,'Take',lambda p:SimpleNamespace(root=tmp_path,kind='desktop-window',steps=[{'index':1}]))
    monkeypatch.setattr(movie,'font',lambda s:None)
    def checkpoint(owner,files,style,target,plan):
        assert files.get('speaker')==speaker
        if not speaker:assert files['speech_cache']==cache
        raise ValueError('checkpoint')
    monkeypatch.setattr(sound,'build_sound',checkpoint)
    with pytest.raises(ValueError,match='checkpoint'):
        run(AUTO,['--from-project',str(tmp_path),'--intent',command,'--out',str(tmp_path/'out'),'--render'])

def test_named_template_does_not_feed_name_to_recorder(tmp_path,monkeypatch):
    monkeypatch.setenv('AIXIAO_SCREEN_STYLES',str(tmp_path))
    saved=style_from(AUTO,'只把第三步改成蓝色')
    store_style(AUTO,'演示课',saved)
    custom=run(AUTO,['--intent',goal.replace('科技深色风','「演示课」')])
    assert custom['prepared'] and custom['actions']==['fill','type','check']
    assert custom['style']==saved
    builtin=run(AUTO,['--intent',goal.replace('科技深色风','「极简浅白风」')])
    assert builtin['prepared'] and builtin['style']['family']=='paper'

def test_style_prefix_never_mutates_underlying_lesson(tmp_path,monkeypatch):
    monkeypatch.setenv('AIXIAO_SCREEN_STYLES',str(tmp_path))
    saved=style_from(AUTO,'只把第二步改成蓝色')
    store_style(AUTO,'演示课',saved)
    for name in ['「演示课」','『演示课』','“演示课”','【演示课】']:
        out=run(AUTO,['--intent',goal.replace('科技深色风',name)])
        assert out['prepared'] and out['style']==saved
    text='用 auto-screen-demo：打开 https://example.org/editor/ ，把「阅读计划」设为一级标题，在下一段写「用模板“演示课”」。'
    out=run(AUTO,['--intent',text])
    assert not out['prepared'] and out['style']==style_from(AUTO,'')
