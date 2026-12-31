"""Real subprocesses and isolated user libraries. Never use a developer's saved styles."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import wave
import pytest
from PIL import Image
from engine import SKILLS_ROOT
from engine.course_routes import select_course
from engine.course_presets import library

PPT=SKILLS_ROOT/"ppt-motion-course"/"scripts"/"run_ppt_course.py"
PREFIX="用 ppt-motion-course 的"
START={"A": "浅米白学院微课风，把下面这段干货做成视频",
       "F": "图片翻页课件，用文件夹里的图片和下面文案做成上图下文的竖屏视频",
       "W": "白板手绘科普风，把下面这段干货做成视频"}
BODY="先定目标。看书学习。检查时间。核对答案。"
NEW="观察种子。晒太阳。画叶子。记录变化。"


def tree(folder):
    return {p.relative_to(folder):hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*")
            if p.is_file() and not any(x.startswith(".") or x=="__pycache__" for x in p.parts)}


@pytest.fixture
def invoke(tmp_path,monkeypatch):
    monkeypatch.setenv("AIXIAO_CUT_STYLE_HOME",str(tmp_path/"looks"))
    for name in ("pictures","other"):
        sub=tmp_path/name
        sub.mkdir()
        for i in [10,2,1]:
            Image.new("RGB",(60*i,70),(20*i,25,220 if name=="pictures" else 0)).save(sub/f"{name}-{i}.png")
    def run(out,sentence,*more,old=None,bad=False):
        cmd=[sys.executable,"-B",str(PPT),"--json","--intent",sentence,*map(str,more)]
        if old:cmd.extend(["--from-project",str(tmp_path/old)])
        if out:cmd.extend(["--out",str(tmp_path/out)])
        p=subprocess.run(cmd,text=True,capture_output=True)
        assert p.returncode==(2 if bad else 0),p.stderr+p.stdout
        result=json.loads(p.stdout)
        assert result["passed"] is not bad
        if bad or not out:
            return result
        return json.loads((tmp_path/out/"project.json").read_text(encoding="utf8"))
    return run


@pytest.mark.parametrize("kind",["A","F","W"])
def test_request_edit_save_reopen_update_reset(kind,invoke,tmp_path):
    original=tree(SKILLS_ROOT)
    extra=["--assets-dir",tmp_path/"pictures"] if kind=="F" else []
    result=invoke("a",PREFIX+START[kind]+"："+BODY,*extra)
    assert result.get("base",result)["aspect"]==("9:16" if kind=="F" else "16:9")
    before=tree(tmp_path/"a")
    base=invoke("b","底色换成米白，重点色改成墨绿，字体换成宋体，笔触粗一点",old="a")
    edit=invoke("c","只把第二页底色改成浅蓝，其他不变",old="b")
    assert set(edit["edits"])==set(base["edits"])
    assert edit["edits"]["2"]==dict(base["edits"]["2"],bg="#E2F0FF")
    for k,v in base["edits"].items():
        if k!="2":
            assert edit["edits"][k]==v
    image=tmp_path/"other/other-2.png"
    pic=invoke("d","只把第二页换成我的截图","--slide-image","2="+str(image),old="c")
    assert pic["edits"]["2"]["image"]
    wav=tmp_path/"private-recording.wav"
    with wave.open(str(wav),"wb") as f:
        f.setparams((1,2,16000,0,"NONE","NONE"))
        f.writeframes(b"\x14\x00"*16000*8)
    own=invoke("e","换成我自己的录音","--voice",wav,old="d")
    assert own.get("base",own)["audio_alignment"]["voice_source"]=="user_audio"
    assert own["edits"]==pic["edits"]
    style=invoke(None,"保存成我的专属风格，以后照这个出",old="e")
    assert style["version"]==1 and style["saved_style"]=="我的专属风格"
    stored=Path(style["path"]).read_bytes()
    assert json.loads(stored)["type"]==kind
    for marker in ("目标","private-recording","png","录音","media",str(tmp_path),"http","image","voice"):
        assert marker not in stored.decode()
    if extra:
        extra[-1]=tmp_path/"other"
    fresh=invoke("f",PREFIX+"我的专属风格，把下面干货做成视频："+NEW,*extra)
    assert "".join(c["text"] for c in fresh.get("base",fresh)["cues"])==NEW
    assert fresh["edits"]==edit["edits"]
    assert "目标" not in json.dumps(fresh,ensure_ascii=False)
    if kind=="F":
        assert all(p["source"].startswith("other") for p in fresh["parts"])
    new=invoke("g","只把第二页的重点色改成橙色",old="f")
    assert invoke(None,"更新我的专属风格",old="g")["version"]==2
    assert Path(style["path"]).read_bytes()==stored
    assert invoke("h",PREFIX+"我的专属风格："+BODY,*extra)["edits"]==new["edits"]
    assert invoke("i",PREFIX+"我的专属风格第1版："+BODY,*extra)["edits"]==edit["edits"]
    assert not invoke("reset","恢复原样",old="e")["edits"]
    again=invoke("j",PREFIX+START[kind]+"："+NEW,*extra)
    assert not again["edits"]
    assert tree(tmp_path/"a")==before
    assert tree(SKILLS_ROOT)==original


def test_presets_distinguish_page_and_global_even_when_only_one_slide(invoke):
    invoke("a",PREFIX+START["A"]+"：学习。")
    invoke("b","只把第一页重点色改成蓝色",old="a")
    invoke(None,"保存成「海盐课堂」",old="b")
    p=invoke("c",PREFIX+"海盐课堂："+NEW)
    assert p["edits"]=={"1":{"accent":"#2563DB"}}
    invoke("d","只把第三页划线改成橙色",old="c")
    invoke(None,"保存为「海盐课堂」",old="d")
    assert invoke("e","用海盐课堂：记录。")["edits"]==p["edits"]
    global_=invoke("f","底色改成暖白",old="a")
    invoke(None,"保存为「暖暖」",old="f")
    assert len(invoke("g","用暖暖："+NEW)["edits"])==4


def test_audio_switch_and_no_instructions_in_body(invoke,tmp_path):
    body="纯配乐快讯。白板手绘科普风。保存成我的专属风格。"
    args=["--assets-dir",tmp_path/"pictures"]
    a=invoke("a",PREFIX+START["F"]+"，配音讲解："+body,*args)
    assert a["audio_mode"]=="narration" and not library().exists()
    b=invoke("b","改成纯配乐快讯",old="a")
    assert a["parts"]==b["parts"] and a["cues"]==b["cues"]
    assert b["audio_mode"]=="bgm_only" and b["audio_alignment"]["voice_source"]=="none"
    invoke(None,"保存成「速报」",old="b")
    assert invoke("c",PREFIX+"速报："+NEW,*args)["audio_mode"]=="bgm_only"
    assert invoke("d",PREFIX+"速报，配音讲解："+NEW,*args)["audio_mode"]=="narration"
    assert select_course(PREFIX+START["F"]+"，配音讲解，纯配乐快讯："+body)["status"]=="needs_input"
    assert select_course("图片翻页图文，纯配乐快讯："+BODY)["style_code"]=="F"
    assert select_course("热点新闻图文快讯风："+BODY)["style_code"]=="C"


def test_protect_originals_and_untrusted_settings(invoke,tmp_path,monkeypatch):
    invoke("a",PREFIX+START["A"]+"："+BODY)
    original=tree(tmp_path/"a")
    for word in ["保存成「../错误」","保存成「浅米白学院微课风」","只把第99页重点色换成黄色",
                 "换成我的录音","只把第二页换成我的截图","只把第二页笔触换成10倍","只把第二页字体换成火星体"]:
        invoke("bad-"+str(len(list(tmp_path.iterdir()))),word,old="a",bad=True)
    invoke("a","第二页改成蓝色",old="a",bad=True)
    invoke("missing",PREFIX+"不存在的模板："+NEW,bad=True)
    path=Path(invoke(None,"保存成「海盐课堂」",old="a")["path"])
    data=json.loads(path.read_text(encoding="utf8"))
    data["look"]["defaults"]={"bg":"url(file:///bad)"}
    path.write_text(json.dumps(data),encoding="utf8")
    invoke("bad",PREFIX+"海盐课堂："+BODY,bad=True)
    assert tree(tmp_path/"a")==original
    monkeypatch.setenv("AIXIAO_CUT_STYLE_HOME",str(SKILLS_ROOT/"templates"))
    invoke(None,"保存成「海盐课堂」",old="a",bad=True)


@pytest.mark.parametrize("kind",["A","F","W"])
def test_attachment_inherits_scope_and_router_follows_project(kind,invoke,tmp_path):
    extra=["--assets-dir",tmp_path/"pictures"] if kind=="F" else []
    invoke("a",PREFIX+START[kind]+"："+BODY,*extra)
    image="2="+str(tmp_path/"other/other-2.png")
    for i,tail in enumerate(("，其他页不变","，底色改成浅蓝，其他页不变")):
        proj=invoke("b"+str(i),"只把第二页换成我的截图"+tail,"--slide-image",image,old="a")
        assert list(proj["edits"])==["2"] and "image" in proj["edits"]["2"]
        if i: assert proj["edits"]["2"]["bg"]=="#E2F0FF"
    phrase=PREFIX+START[kind].split("，")[0]+"，只把第二页的底色改成浅灰"
    assert invoke("typed",phrase,old="a")["edits"]=={"2":{"bg":"#ECEEF0"}}
    router=SKILLS_ROOT/"aixiao-cut/scripts/route_workbench.py"
    cmd=[sys.executable,"-B",router,"--json","--intent","保存成我的专属风格，以后照这个出"]
    assert json.loads(subprocess.check_output(cmd))["status"]=="needs_input"
    expected=dict(A="ppt-motion-course",F="image-flip-course",W="whiteboard-explainer")
    assert json.loads(subprocess.check_output(cmd+["--from-project",tmp_path/"a"]))["matched_skill"]==expected[kind]
    for name in ["用「不存在」模板：新稿。","用海盐课堂第1版：新稿。"]:
        invoke("unknown",name,bad=True)
