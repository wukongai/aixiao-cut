"""Exercise the actual one-line entry points and their separation."""
import json
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image
from engine import SKILLS_ROOT, WORKBENCH_ROOT
from engine.course_routes import PPT, BOARD, FLIP, select_course
from engine.registry import resolve_template


def invoke(name, *args, failure=False):
    cmd = {PPT:'run_ppt_course',BOARD:'run_whiteboard_explainer',FLIP:'run_image_flip_course',
           'aixiao-cut':'route_workbench'}[name]
    p = subprocess.run([sys.executable,'-B',str(SKILLS_ROOT/name/'scripts'/(cmd+'.py')),
                        '--json',*map(str,args)],capture_output=True,text=True)
    assert p.returncode==(2 if failure else 0),p.stderr+p.stdout
    return json.loads(p.stdout)


@pytest.mark.parametrize('name,word,code',[(PPT,'浅米白学院微课风','A'),(PPT,'PPT 动效课件','A'),
                                          (FLIP,'图片翻页课件','F'),(FLIP,'热点新闻图文快讯风','C'),
                                          (BOARD,'白板手绘科普风','W'),(BOARD,'讲到哪画到哪','W')])
def test_independent_entry(tmp_path,name,word,code):
    body='先定目标。水墨代码动画如何发布到抖音。'
    for head in [word,'用 '+name+' 的【'+word+'】，把下面内容做成视频','用 ppt-motion-course 的'+word]:
        r=invoke('aixiao-cut','--intent',head+'：'+body)
        assert (r['matched_skill'],r['style_code'],r['manuscript'])==(name,code,body)
        assert resolve_template(r['style_name'],skill=name).style_code==code
    extra=[]
    if code=='F':
        for i in [1,2]:
            Image.new('RGB',(60*i,80),'white').save(tmp_path/(str(i)+'.png'))
        extra=['--assets-dir',tmp_path]
    out=tmp_path/'result'
    result=invoke(name,'--intent',word+'：'+body,'--out',out,*extra)
    assert result['passed']
    if code=='C':
        assert json.loads((out/'brief.json').read_text(encoding='utf8'))['skill']==FLIP
    if code!='C':
        project=json.loads((out/'project.json').read_text(encoding='utf8'))
        assert ''.join(c['text'] for c in project.get('base',project)['cues'])==body
    if name!=PPT:
        assert result['template_id']==resolve_template(r['style_name'],skill=name).id


def test_local_edit_guard_and_restore(tmp_path):
    a,b,c=[tmp_path/i for i in 'abc']
    invoke(PPT,'--intent','代码微课：介绍。重点。结论。','--out',a)
    invoke(PPT,'--intent','只把第三页换成白板手绘风，前两页保持原样','--from-project',a,'--out',b)
    assert json.loads((b/'project.json').read_text(encoding='utf8'))['edits']=={'3':{'style':'B'}}
    invoke(PPT,'--intent','恢复原样','--from-project',b,'--out',c)
    assert not json.loads((c/'project.json').read_text(encoding='utf8'))['edits']
    invoke(PPT,'--from-project',a,'--edit','只把第二页划线改成蓝色，前两页保持原样','--out',tmp_path/'bad',failure=True)


def test_conflicts_and_missing(tmp_path):
    assert (WORKBENCH_ROOT/'engine/course_routes.py').read_bytes()==(SKILLS_ROOT/'aixiao-cut/scripts/course_routes.py').read_bytes()
    assert select_course('第 02 关')['status']=='needs_input'
    assert select_course('图片翻页课件或白板手绘科普风')['status']=='needs_input'
    assert invoke('aixiao-cut','--intent','用白板手绘科普风推布丁：画太阳。')['status']=='out_of_scope'
    assert '缺少' in invoke(FLIP,'--text','文案','--out',tmp_path/'missing',failure=True)['errors'][0]
    assert not invoke(BOARD,'--intent','白板手绘科普风','--out',tmp_path/'empty',failure=True)['passed']


def test_split_boundaries_and_compound_commands():
    for phrase in ["先做 PPT 动效课件，再做白板讲解","代码微课+白板","图片翻页+白板"]:
        assert select_course(phrase)["status"]=="needs_input"
    for phrase in ["只修改第三页为白板手绘","还原第三页","只把最后一页换成白板手绘风"]:
        assert select_course(phrase)["edit"]==phrase
    for head,body in [("代码动画","白板讲解让她想起了小时候。"),("静态插画运镜","她给爸爸做了图片翻页课件。"),("水墨","她叮嘱老师恢复原样。")]:
        result=invoke("aixiao-cut","--intent",head+"+"+body)
        assert result["matched_skill"]=="story-book-motion" and result["manuscript"]==body
    assert invoke("aixiao-cut","--intent","开营介绍：如何发布到抖音。")["matched_skill"]==PPT
    assert select_course("用白板手绘风做9:16视频：第一行。")["aspect"]=="9:16"


def test_legacy_rejects_nonempty_output_and_implicit_network(tmp_path,monkeypatch):
    from engine import classic_slides,course_audio
    file=tmp_path/"OUTLINE.md"
    file.write_text("keep",encoding="utf8")
    with pytest.raises(ValueError,match="空目录"):
        classic_slides._classic_pipeline(raw_text="重点",template={},out_dir=tmp_path)
    assert file.read_text(encoding="utf8")=="keep"
    def stopped(online):
        assert not online
        raise RuntimeError("offline only")
    monkeypatch.setattr(course_audio,"stock_voice",stopped)
    with pytest.raises(RuntimeError,match="offline only"):
        classic_slides._align_voiceover_and_timeline(brief=None,out_dir=tmp_path,voice_file=None,scanned_audios=[])
