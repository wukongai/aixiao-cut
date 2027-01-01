"""Change subjects, timings and evidence, not the shipped style files."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import wave
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from engine.direction import brief, MG, PPT, looks, verify_table
from engine.directed_render import verify, Director, check_stats
from engine.screen_direction import sample, validate, automatic_protection, merge
from engine.screen_timing import cuts
from engine.screen_parts import load


@pytest.fixture
def job(tmp_path,monkeypatch):
    monkeypatch.setenv("AIXIAO_CUT_STYLE_HOME",str(tmp_path/"styles"))
    sound=tmp_path/"sound.wav"
    with wave.open(str(sound),"wb") as w:
        w.setparams((1,2,16000,0,"NONE",""))
        w.writeframes(bytes(64000))
    lines=["先按尺寸分类。","小件靠窗。","易碎品单独放。"]
    parts=[dict(start=i,why="指出分组依据",action="按尺寸聚合，再拉开例外",focus=s)
           for i,s in enumerate(lines)]
    return dict(lines=lines,cuts=[0,.52,1.2,2],scenes=parts),sound


def table():
    return dict(source="测试仪",unit="厘米",series=["高度差"],rows=[["早",-2],["中",0],["晚",1.25]])


def call(job, owner=PPT, head="用 ppt-motion-course 的浅米白学院微课风",edits=()):
    data,audio=job
    return brief(owner,head+"："+"".join(data["lines"]),data,audio,changes=edits)


def test_page_and_preset(job):
    original=call(job)
    edited=call(job,edits=["只把第二页划线改成蓝色"])
    assert original["cut_id"]==edited["cut_id"]
    assert edited["palettes"][1]["line"]=="#2563DB"
    assert original["palettes"][::2]==edited["palettes"][::2]
    restored=call(job,edits=["只把第二页划线改成蓝色","恢复原样"])
    assert original["palettes"]==restored["palettes"]
    looks.save(edited,"简蓝")
    assert not any(k in json.dumps(looks.load("简蓝"),ensure_ascii=False)
                   for k in ["易碎品","action","focus","audio.wav","cut_id","javascript"])
    job[0]["lines"][0]="从根尖向上观察。"
    job[0]["scenes"]= [dict(start=0,why="认识组织",action="沿纵剖面上行",focus="分生区")]
    other=call(job,head="用 ppt-motion-course 的简蓝")
    assert len(other["palettes"])==1 and other["palettes"][0]==original["palettes"][0]
    with pytest.raises(ValueError):
        verify(other,Director(original["cut_id"],"()=>{}"))


def test_slides_need_reason_and_actual_images(job,tmp_path):
    data,sound=job
    data["scenes"][1]["focus"]=""
    with pytest.raises(ValueError):call(job)
    data["scenes"][1].update(focus="新配图",images=[0])
    from PIL import Image
    photo=tmp_path/"img.png"
    Image.new('RGB',(240,360),'#d4a068').save(photo)
    d=brief(PPT,"代码微课："+"".join(data["lines"]),data,sound,[photo])
    with pytest.raises(ValueError,match="照片"):
        check_stats(d,[dict(frames=1,labels=1,artFrames=1,images=[])]*3)
    data["scenes"][1].pop("images")
    with pytest.raises(ValueError,match="书写词"):
        call(job,edits=["只把第三页换成白板手绘风"])


@pytest.mark.parametrize("bad",[
    {"source":""},{"unit":" "},{"series":["甲","甲"]},{"rows":[]},
    {"rows":[["春",None]]},{"rows":[["春",True]]},{"rows":[["春",float("inf")]]},
    {"rows":[["春",1],["春",2]]},{"rows":[["春",2,3]]},{"rows":[["春",10**22]]},
    {"code":"evil"}])
def test_invalid_tables(bad):
    with pytest.raises(ValueError):verify_table({**table(),**bad})


def test_single_signed_and_multiple_zero_series(job):
    data,audio=job
    head="用 MG 做数据可视化动态图表，科技深黑数据风"
    with pytest.raises(ValueError):call(job,MG,head)
    data["data"]=table()
    data["lines"]=["清晨低。","正午归零。","傍晚升高。"]
    data["scenes"]=[dict(start=0,why="比较早中晚",action="标记零点后沿测量值连线")]
    one=call(job,MG,head)
    assert one["scene_type"]=="chart" and one["plan"]["data"]==table()
    tampered=copy.deepcopy(one)
    tampered["scene_type"]="explain"
    with pytest.raises(ValueError):verify(tampered,Director(one["cut_id"],"()=>{}"))
    with pytest.raises(ValueError):call(job,MG,"用 MG 做原理解说科普动画")
    other=copy.deepcopy(job)
    other[0]["data"].update(series=["甲","乙"],rows=[["观测点",0,0]])
    d=call(other,MG,head)
    assert d["cut_id"]!=one["cut_id"]
    with pytest.raises(ValueError):verify(d,Director(one["cut_id"],"()=>{}"))
    stats=[dict(frames=24,labels=24,artFrames=3,facts={"0/0":8,"0/1":7})]
    with pytest.raises(ValueError):check_stats(d,stats)
    stats[0]["facts"]["0/1"]=8
    check_stats(d,stats)


@pytest.mark.parametrize("owner,script,head",[
    (PPT,"run_ppt_course.py","用 ppt-motion-course 的浅米白学院微课风，把下面这段干货做成视频"),
    (MG,"run_mg.py","用 MG 做数据可视化动态图表，商业浅白财经风")])
def test_cli(job,tmp_path,owner,script,head):
    data,a=job
    if owner==MG:
        data["data"]=table()
        data["lines"]=["早。","中。","晚。"]
    plan=tmp_path/"plan.json"
    plan.write_text(json.dumps(data))
    args=[sys.executable,"-B",str(ROOT/"skills"/owner/"scripts"/script),"--intent",head+"："+"".join(data["lines"]),
          "--direct",str(plan),"--audio",str(a),"--out",str(tmp_path/"out")]
    result=json.loads(subprocess.check_output(args,cwd=tmp_path,text=True))
    assert result["status"]=="needs_direction" and result["skill"]==owner


def test_story_bound_and_style_only(job,tmp_path,monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT/"skills/story-book-motion/scripts"))
    import story_data as sd
    from PIL import Image
    lines=list("窗纸风铃")
    images=[]
    for i in range(4):
        f=tmp_path/f"{i+1:02d}.png"
        Image.new('RGB',(300,420),(i*48,77,14)).save(f)
        images.append(f)
    script=ROOT/"skills/story-book-motion/scripts/run_story.py"
    manuscript=tmp_path/"story.txt"
    manuscript.write_text("\n".join(lines))
    cmd=[sys.executable,"-B",str(script),"--story",str(manuscript),"--style","A","--pictures",str(tmp_path)]
    draft=json.loads(subprocess.check_output(cmd,cwd=tmp_path))
    assert "深蓝窗景" not in str(draft["frames"]) and "发型" not in str(draft["frames"])
    tracks={str(i+1):dict(key=r["key"],why="逐图观察",points=[[0,1,.3,.5],[.5,1.5,.7,.2],[1,1.2,.5,.5]])
            for i,r in enumerate(draft["frames"])}
    plan=tmp_path/"tracks.json"
    plan.write_text(json.dumps(tracks))
    revised=json.loads(subprocess.check_output(cmd+["--camera-plan",str(plan)],cwd=tmp_path))
    assert revised["frames"][2]["path"]==tracks["3"]
    base=[sd.scene("A",i) for i in range(4)]
    look=sd.reframe(base,images,lines,tracks)
    assert sd.edit(look,["2.style=B"])[1]["path"]==look[1]["path"]
    assert sd.edit(look,["3.accent=#23648A"])[2]["path"]==look[2]["path"]
    marked=copy.deepcopy(look)
    marked[0]["palette"]["line"]="draft text"
    assert "draft text" not in str(sd.illustration_preset(marked))
    for invalid in (dict(amplitude="bad"),dict(style_code="unauthorized")):
        broken=copy.deepcopy(look)
        broken[0].update(invalid)
        with pytest.raises(ValueError):sd.illustration_preset(broken)
    preset=sd.illustration_preset(look)
    assert all(word not in str(preset) for word in ("path","why","camera","points",tracks["1"]["key"]))
    assert sd.restore_illustration(preset)==base
    old=copy.deepcopy(preset)
    old["schema"]=sd.LEGACY_ILLUSTRATION
    for i,r in enumerate(old["scenes"]):
        r.pop("amplitude")
        r["camera"]=base[i]["camera"]
    assert sd.restore_illustration(old)==base
    with pytest.raises(ValueError):sd.reframe(look,images,list("风铃窗纸"),{})
    with pytest.raises(ValueError):sd.reframe(look,images[::-1],lines,{})
    tracks["2"]["points"][1][0]=1
    with pytest.raises(ValueError):sd.reframe(look,images,lines,tracks)


def test_screen_guard_before_cut(tmp_path):
    import cv2,numpy as np
    p=tmp_path/"test.avi"
    w=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*"MJPG"),16,(320,192))
    assert w.isOpened()
    for i in range(128):
        f=np.full((192,320,3),28,np.uint8)
        if i>=64:f[24:82,130:245]=184
        w.write(f)
    w.release()
    guard=automatic_protection(p,8,[[2,6]],1)
    assert len(guard)==1 and guard[0][0]<4<guard[0][1]
    assert not automatic_protection(p,8,[[.3,1.5]],1)
    assert cuts(8,[[2,6]],.2,guard)[-1][-1]>cuts(8,[[2,6]],.2)[-1][-1]
    assert merge([[3,6],[4,7]],8)==[[3,7]]
    with pytest.raises(ValueError):merge([[3,10]],8)


def test_old_movie_color_edit_does_not_recut():
    from engine.screen_direction import silence_policy
    assert silence_policy({},True)=="classic"
    assert silence_policy({},False)=="activity"
    assert silence_policy({"cut_policy":"classic"},True)=="classic"
    assert silence_policy({"cut_policy":"classic"},True,True)=="activity"
    assert silence_policy({"cut_policy":"activity"},True)=="activity"
    with pytest.raises(ValueError):silence_policy({"cut_policy":"custom"},True)


def test_before_and_after_keep_entire_control():
    from engine.screen_movie import compare_crop
    import numpy as np
    f=np.zeros((720,1200,3),np.uint8)
    for w,h in [(970,261),(880,776)]:
        for l,t,r,b in [[1,1,165,57],[800,39,1187,111],[0,590,670,716],[19,32,1150,694]]:
            matrix=compare_crop((l,t,r,b),f,w,h)
            for corner in ((l,t,1),(r,b,1)):
                x,y=matrix@corner
                assert 0<=x<=w and 0<=y<=h


def test_compare_must_show_a_change_after_cropping():
    from engine.screen_movie import comparison_tiles
    import numpy as np
    frame=np.zeros((840,1366,3),np.uint8)
    other=frame.copy()
    other[658:694,1140:1216]=255
    with pytest.raises(ValueError,match="实际显示"):
        comparison_tiles((frame,other),(6,24,132,87),frame,570,300,(242,242,242))
    a,b=comparison_tiles((frame,other),(1118,640,1260,720),frame,570,300,(242,242,242))
    assert not np.array_equal(a,b)


def test_camera_evidence_and_action_clock():
    d=dict(why="看完整选择再读结果",points=[[0,0,1,0],[.4,1,3,.55],[.7,1,3,.55],[1,0,1,0]])
    step=dict(direction=d,label="检查",say="先核对，再操作。",box=[.2,.3,.4,.51],evidence="motion-only")
    with pytest.raises(ValueError):validate(step)
    step["evidence"]="ocr+speech"
    validate(step)
    assert sample(d["points"],.51)==(1,3,.55)
    d.update(sync=[.22,.6],compare=[.63,.9],notes=[[.1,.3,"先确认范围"]])
    with pytest.raises(ValueError):validate(step)
    validate(step,True,before_capture=True)
    with pytest.raises(ValueError):validate(step,True,{"verified":False})
    lesson=load("auto-screen-demo","lesson")
    assert lesson.narrative(dict(steps=[step]))["steps"][0]["direction"]==d
    validate(step,True,{"verified":True})
    d["sync"]=[.81,.35]
    with pytest.raises(ValueError):validate(step,True,before_capture=True)
    with pytest.raises(ValueError):validate(step,True,{"verified":True})

