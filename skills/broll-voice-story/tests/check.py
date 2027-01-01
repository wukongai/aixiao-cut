"""Standalone checks use only public metadata and a disposable style directory."""
import sys,json,os,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from broll_route import SKILL,route,TEMPLATES,replace_recording,only_local_footage,needs_new_voice
from looks import tweak,preset,save_style
from footage import LIB,arrange
assert set(TEMPLATES)==set('ABC')
for key,style in TEMPLATES.items():
    text='昨天讲了录屏，今天写一条开箱 Vlog。'
    r=route('用 broll-voice-story 的'+style['display_name']+'，做空镜混剪视频：【'+text+'】')
    assert r['style_code']==key and r['manuscript']==text and r['matched_skill']==SKILL
assert route('帮我录个操作演示') is None
assert route('剪成实拍卡点 Vlog') is None
assert route('用 broll-voice-story 做空镜混剪解说')['status']=='needs_input'
assert route('空镜解说用青橙电影商业风和黑金认知观点风：下雨。')['status']=='needs_input'
assert route('空镜解说，直接生成空镜：太阳升起。')['source']=='generated'
assert route('用空镜解说，帮我选配乐：一颗种子。')['style_code']=='A'
with tempfile.TemporaryDirectory() as td:
    os.environ['AIXIAO_CUT_STYLE_HOME']=td
    style=tweak(TEMPLATES['A'],'只把第二个镜头的重点色改成蓝色')
    assert style['overrides']=={'2':{'accent':'#77C5FF'}}
    style.update(manuscript='禁止复制',media='private',voice='private')
    file=save_style('晨海',style)
    assert 'private' not in file.read_text() and '禁止复制' not in file.read_text()
    assert save_style('晨海',style)!=file and preset('晨海')['overrides']==style['overrides']
    assert tweak(style,'恢复原样')['overrides']=={}
    assert tweak(style,'背景音乐调低')['audio']['lufs']<style['audio']['lufs']
    musical=tweak(style,'只把配乐换成轻柔钢琴')
    assert musical['audio']['music']=='warm_piano.wav' and musical['palette']==style['palette']
    save_style('轻柔',musical)
    assert preset('轻柔')['audio']['music']=='warm_piano.wav'
    assert tweak(musical,'不要配乐')['audio']['mute']
    assert not tweak(tweak(musical,'不要配乐'),'恢复配乐')['audio']['mute']
    assert 'overrides' not in TEMPLATES['A']
    for bad in ('../上层','黑金认知观点风'):
        try:save_style(bad,style)
        except ValueError:pass
        else:raise AssertionError('invalid name accepted')
assert len({r['id'] for r in LIB})==len(LIB)
try:arrange(['完全缺素材'],[],TEMPLATES['A'])
except ValueError:pass
else:raise AssertionError('missing shot accepted')
one='用 broll-voice-story 的青橙电影商业风，用我文件夹里的配音 MP3 做成一条空镜混剪视频。'
result=route(one)
assert result['status']=='matched' and result['style_code']=='A' and result['recording'] and not result['manuscript']
assert route('帮我按我的录音做空镜解说，选温暖治愈散文风')['style_code']=='C'
assert route('用我文件夹里的配音 MP3 录制操作教程') is None
assert not route('空镜解说，没录音：在咖啡馆。')['recording']
assert route('用 broll-voice-story 做空镜混剪解说',has_attachment=True)['status']=='matched'
assert replace_recording('换成新的配音 MP3')
assert replace_recording('换成新录音')
assert not replace_recording('只把配乐换成钢琴，旁白不动')
assert not replace_recording('换成黑金认知观点风，保留录音')
assert not only_local_footage('只用我的录音做空镜混剪解说')
assert only_local_footage('只用我文件夹里的实拍片段做空镜混剪解说')
assert only_local_footage('不要补素材')
assert needs_new_voice('换一段旁白')
assert not needs_new_voice('只把配乐换成钢琴，旁白不动')
assert not needs_new_voice('换成黑金认知观点风，保留录音')
print(json.dumps({'passed':True,'cases_checked':39}))
