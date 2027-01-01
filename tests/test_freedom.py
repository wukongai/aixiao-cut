"""The design belongs to a film. Check re-use and failure without remote services."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
CUT=ROOT/'skills'/'text-motion-card'/'scripts'
REAL=ROOT/'skills'/'broll-voice-story'/'scripts'


def cli(tmp,*argv,succeeds=True):
    result=sp.run([sys.executable,'-B',str(CUT/'run_text_motion.py'),'--json',*map(str,argv)],
                  text=True,capture_output=True,env=dict(os.environ,AIXIAO_CUT_STYLE_HOME=str(tmp/'library')))
    assert (result.returncode==0)==succeeds,(result.stderr,result.stdout)
    return json.loads(result.stdout)


def new(tmp,folder,lines,*argv):
    cards=[dict(text=line,focus=line[:2],seconds=18/len(lines),why='因果转折',action='根据主题重新布局') for line in lines]
    board=tmp/(folder+'.json')
    board.write_text(json.dumps(cards),encoding='utf8')
    cli(tmp,'--direct',board,'--out',tmp/folder,'--text',''.join(lines),*argv)
    return json.loads((tmp/folder/'project.json').read_text(encoding='utf8'))


def test_reuse_is_visual_not_story(tmp_path):
    p=tmp_path
    x=new(p,'a',['冰面在动。','树梢在颤。'],'--style','B')
    cli(p,'--from-project',p/'a','--edit','只把第二页的重点色改成薄荷绿',
        '--color','1.word:冰面=#cc2233','--out',p/'b')
    y=json.loads((p/'b/project.json').read_text(encoding='utf8'))
    assert x['cut_id']==y['cut_id'] and y['palettes'][1]['accent']=='#50debb'
    for version in [1,2]:
        r=cli(p,'--from-project',p/'b','--save-style','长风')
        saved=Path(r['path']).read_text(encoding='utf8')
        assert json.loads(saved)['version']==version
        assert not any(s in saved for s in ['冰面','树梢','word:','seconds','转折','layout','shot','/','music'])
    z=new(p,'c',['海风迎面。','帆影翻飞。','远山退后。'],'--preset','长风')
    assert z['palettes'][1]['accent']=='#50debb'
    assert z['palettes'][0]==z['palettes'][2]==x['palettes'][0]
    assert z['cut_id']!=x['cut_id'] and '树梢' not in json.dumps(z,ensure_ascii=False)
    k=new(p,'d',['眼前的风景变了。'],'--preset','长风')
    assert k['look']['colors']=={}
    cli(p,'--from-project',p/'b','--reset','--out',p/'e')
    assert json.loads((p/'e/project.json').read_text(encoding='utf8'))['palettes']==x['palettes']
    cli(p,'--from-project',p/'b','--save-style','../a',succeeds=False)


@pytest.mark.parametrize('field,value',[('text','擅改原句'),('focus','原文以外'),('javascript','draw'),('seconds',-2)])
def test_script_must_be_complete_and_inert(tmp_path,field,value):
    row=dict(text='落叶回到树下。',focus='落叶',action='自上而下',why='视线跟随动作',seconds=18)
    row[field]=value
    p=tmp_path/'board.json'
    p.write_text(json.dumps([row]),encoding='utf8')
    cli(tmp_path,'--text','落叶回到树下。','--direct',p,'--out',tmp_path/'unused',succeeds=False)
    assert not (tmp_path/'unused').exists()


def test_original_templates_keep_complete_focus(tmp_path,monkeypatch):
    monkeypatch.syspath_prepend(str(CUT))
    from run_text_motion import build_text_motion_brief,load_local_template
    for code in 'ABC':
        for line,expected in [('判断力，是一次次选择的结果。','判断力'),
                              ('有一种等待，叫等所有人都同意之后才开始。','等待')]:
            item=build_text_motion_brief(line,load_local_template(code))
            assert item.beats[0].highlight==expected


def test_shots_follow_speech_not_palette(monkeypatch):
    monkeypatch.syspath_prepend(str(REAL))
    import shot_clock as clock
    seq=[dict(id='a',why='建立全景',at=0),dict(id='b',why='停顿留白',at=.9,dissolve=8),
         dict(id='c',why='落幅',at=7,dissolve=0)]
    b=dict(sequence=seq,voice_sha256='voice',ends=[.8,6.2,7.9])
    clock.bind(b,'voice')
    with pytest.raises(ValueError):clock.bind(b,'another')
    cuts=[0,32,194,240]
    assert clock.stops(b,cuts,1)==[24,186,237]
    edges=clock.layout(b,cuts,240,1,3)
    assert edges==[0,27,210,240]
    rows=[dict(id=k) for k in 'abc']
    stages=clock.select(seq,rows,edges)
    assert clock.windows(stages,edges)==[(0,31,0,8),(23,187,8,0),(210,30,0,0)]
    assert clock.layout({},cuts,240,1,3)==cuts
    assert clock.layout({},cuts,240,1,1)==[0,240]
    for bad in [dict(id='a'),dict(at=.01),dict(id='elsewhere'),dict(path='/tmp/fake'),dict(dissolve=7)]:
        edited=[seq[0],dict(seq[1],**bad),seq[2]]
        with pytest.raises(ValueError):
            clock.select(edited,rows,clock.layout(dict(sequence=edited),cuts,240,1,3))
    with pytest.raises(ValueError):clock.stops({'ends':[4,5,6]},cuts,1)
    with pytest.raises(ValueError):clock.windows([dict(dissolve=n) for n in [0,24,18]],[0,30,42,70])


def test_pause_has_no_stale_caption_and_shot_clock_is_continuous(monkeypatch):
    monkeypatch.syspath_prepend(str(REAL))
    import captions,film
    import numpy as np
    txt=captions.srt_text([('山风','',''),('水声','','')],[0,140,190],[45,169])
    assert '00:00:01,500' in txt and '00:00:04,667' in txt
    monkeypatch.setattr(film,'conform',lambda r,n,i,*a:i)
    monkeypatch.setattr(film,'readframes',lambda p,n,push:(np.full((3,3),70*p,np.uint8) for _ in range(n)))
    rendered=list(film.montage([dict(push=0,dissolve=d) for d in [0,0,8,14]],[0,28,53,201,229],{},None))
    assert [i for i,_ in rendered]==list(range(229))
    assert rendered[27][1][0,0]==0 and rendered[28][1][0,0]==70
    assert 70<rendered[53][1][0,0]<140



def test_explicit_caption_tail_includes_last_frame(monkeypatch):
    monkeypatch.syspath_prepend(str(REAL))
    from captions import timing,srt_text
    from shot_clock import stops
    from soundtrack import HZ
    import numpy as np
    signal=np.full(HZ*3,.08,dtype=np.float32)
    words=[('声音','',''),('落下','','')]
    cuts,_=timing(words,signal,[0,1.6],1,90,end=90)
    assert cuts==[0,48,90]
    ends=stops({'ends':[1.4,3.]},cuts,1)
    assert ends==[42,90]
    assert '00:00:03,000' in srt_text(words,cuts,ends)
    with pytest.raises(ValueError):
        timing(words,signal,[0,1.6],1,90,end=91)
    assert timing(words,signal,[0,1.6],1,90)[0][-1]==89


@pytest.mark.parametrize('code,seconds',[('A',2.4),('B',19.5),('C',4.1)])
def test_variable_music_duration(tmp_path,code,seconds):
    """Both trimming and extension must work for non-demo page lengths."""
    import wave
    page=dict(text='看见山脊。',focus='山脊',why='视线终点',action='依句意重排',seconds=seconds)
    spec=tmp_path/'plan.json'
    spec.write_text(json.dumps([page]),encoding='utf8')
    destination=tmp_path/'output'
    cli(tmp_path,'--text',page['text'],'--direct',spec,'--style',code,'--out',destination)
    doc=json.loads((destination/'project.json').read_text(encoding='utf8'))
    assert doc['audio_mode']=='bgm_only' and doc['style_code']==code
    with wave.open(doc['audio']['path'],'rb') as audio:
        assert abs(audio.getnframes()/audio.getframerate()-seconds)<.001
