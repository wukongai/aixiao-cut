"""Behavioural checks. No browser, user assets or network needed here."""
from copy import deepcopy
from pathlib import Path
import sys
import wave
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.direction import brief, BOARD, PPT, FLIP, MG, looks, art_style
from engine.directed_render import Director, verify, glyphs, check_stats


@pytest.fixture
def job(tmp_path,monkeypatch):
    monkeypatch.setenv("AIXIAO_CUT_STYLE_HOME",str(tmp_path/"presets"))
    audio=tmp_path/"read.wav"
    with wave.open(str(audio),"wb") as w:
        w.setparams((1,2,16000,0,"NONE",""))
        w.writeframes(b"\x11\x03"*32000)
    plan=dict(lines=["背光。","折射。","散射。","干涉。"],cuts=[0,.47,.91,1.45,2],
              scenes=[dict(start=0,why="比较光斑",action="光线从介质内射出，形成两束",write="光"),
                      dict(start=3,why="出现暗纹",action="缓慢移动挡片，保持暗纹清晰",write="明暗")])
    return plan,audio


def request(job, owner=BOARD, text="用白板手绘科普做竖屏视频",changes=(),images=()):
    d,a=job
    return brief(owner,text+"："+"".join(d["lines"]),d,a,images,changes)


def test_no_icon_or_fixed_shot_count(job):
    d,a=job
    d["scenes"].pop()
    x=request(job)
    assert x==request(job,PPT) and x["framesize"]==[1080,1920]
    assert glyphs(x)["光"] and len(x["plan"]["scenes"])==1
    assert request(job,text="白板手绘科普")["framesize"]==[1920,1080]


def test_preset_no_story_and_restore(job):
    x=request(job)
    blue=request(job,changes=["只把第二页重点色改成蓝色"])
    assert x["cut_id"]==blue["cut_id"] and x["palettes"][0]==blue["palettes"][0]
    assert x["palettes"][1]!=blue["palettes"][1]
    for ver in [1,2]:
        file=looks.save(blue,"新讲堂")
        assert file["version"]==ver
    s=Path(file["path"]).read_text()
    assert all(k not in s for k in ["挡片","read.wav","action","cut_id","director","images","背光"])
    plan,a=job
    plan['lines'][0]='露珠。'
    alt=request(job,PPT,'用 ppt-motion-course 的新讲堂')
    assert alt['palettes']==blue['palettes'] and alt['cut_id']!=blue['cut_id']
    plan['scenes'].pop()
    assert request(job,PPT,'用 ppt-motion-course 的新讲堂')['palettes']==x['palettes'][:1]
    assert x["look"]==dict(defaults={},pages={})


def test_signal_and_program_are_separate(job):
    a=request(job)
    p=Director(a['cut_id'],"({g,t})=>{g.fillRect(t,1,5,5)}")
    q=Director(a['cut_id'],"({g,t})=>{g.rotate(t)}")
    assert verify(a,p)!=verify(a,q)
    for bad in ["payload",{"javascript":"alert(1)"},None]:
        with pytest.raises(ValueError):verify(a,bad)
    d=deepcopy(a)
    d['plan']['lines'][0]="改稿。"
    with pytest.raises(ValueError): verify(d,p)
    job[1].write_bytes(b'changed')
    with pytest.raises(ValueError): verify(a,p)


@pytest.mark.parametrize('field',["javascript","code","include","src","program"])
def test_unknown_fields_cannot_carry_executable_data(job,field):
    job[0]['scenes'][0][field]='bad'
    with pytest.raises(ValueError):request(job)


def test_chart_cannot_be_reinterpreted_as_science(job):
    with pytest.raises(ValueError):request(job,MG,"用 MG 做数据可视化动态图表，商业浅白财经风")
    assert request(job,MG,"用 MG 做原理解说科普动画，冰蓝科普风")["style_code"]=="D"
    assert request(job,MG,"用 MG 做原理解说科普动画，暖金科普风")["style_code"]=="C"


def test_no_story_routing_and_style_only(job,tmp_path,monkeypatch):
    root=Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root/"skills/mg-data-explainer/scripts"))
    import style
    monkeypatch.setattr(style,"LIBRARY",tmp_path/"looks")
    job[0]['lines'][0]='把这组数据做成动态图表。'
    x=request(job,MG,"用 MG 做原理解说科普动画，冰蓝科普风",["只把第二幕重点色改成橙色"])
    saved=style.save('新视野',x['style'])
    assert '动态图表' not in saved.read_text()
    job[0]['lines'][0]='玻璃珠滚下。'
    y=request(job,MG,'用 MG 做原理解说科普动画，套用个人风格“新视野”')
    assert x['palettes']==y['palettes'] and y['cut_id']!=x['cut_id']


def test_real_image_focus_and_unequal_dwell(job,tmp_path):
    from PIL import Image
    images=[]
    for c in ('yellow','red'):
        images.append(tmp_path/(c+'.png'))
        Image.new("RGB",(80,133),c).save(images[-1])
    s=job[0]['scenes']
    for j in [0,1]:s[j].update(images=[1-j],focus="中心高光")
    d=request(job,FLIP,'用图片翻页课件',images=images)
    assert d==request(job,PPT,"用 ppt-motion-course 的图片翻页课件",images=images)
    assert d["plan"]["scenes"][1]["start"]==3
    with pytest.raises(ValueError):request(job,FLIP,"用图片翻页课件",images=images[:1]*2)
    with pytest.raises(ValueError):check_stats(d,[dict(frames=15,labels=15,images=[])]*2)
    s[0].pop('focus')
    with pytest.raises(ValueError):request(job,FLIP,"图片翻页课件",images=images)


def test_wrong_voice_or_timing_rejected(job):
    plan,a=job
    with pytest.raises(ValueError):brief(BOARD,"白板手绘科普：无关文稿",plan,a)
    for t in [1.9,float('inf'),float('nan'),.01]:
        plan["cuts"][-1]=t
        with pytest.raises(ValueError):request(job)

