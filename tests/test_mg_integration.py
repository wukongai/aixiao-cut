"""Registry parity, short requests and project routing from the shared workbench."""
import json
import subprocess
import sys
from engine import SKILLS_ROOT
from engine.registry import discover_templates

def run(script,*args):
    return json.loads(subprocess.check_output([sys.executable,'-B',str(script),*map(str,args)]))

def test_catalog_and_requests(tmp_path):
    w=SKILLS_ROOT/'aixiao-cut/scripts'
    d=SKILLS_ROOT/'mg-data-explainer'
    specs={r.style_code:{k:r.data[k] for k in ('scene_type','display_name','aliases')} for r in discover_templates() if r.skill==d.name}
    assert set(specs)==set('ABC')
    assert specs==json.loads((w/'mg-styles.json').read_text(encoding='utf-8'))
    for k,v in specs.items():
        for title in [v['display_name'],*v['aliases']]:
            body='16 年后，白板手绘科普风和原理解说科普风。'
            msg=f'用 mg-data-explainer 的{title}，切到 16:9：{body}'
            for s in (w/'route_workbench.py',d/'scripts/run_mg.py'):
                r=run(s,'--intent',msg,*(['--json'] if s.name=='route_workbench.py' else []))
                assert r['matched_skill']==d.name and r['style_code']==k and r['manuscript']==body
    (tmp_path/'project.json').write_text(json.dumps(dict(skill=d.name,style={'code':'C'})),encoding='utf-8')
    r=run(w/'route_workbench.py','--from-project',tmp_path,'--json','--intent','仅第二幕改蓝色')
    assert r['matched_skill']==d.name and r['style_code']=='C'

def test_short_calls():
    w=SKILLS_ROOT/'aixiao-cut/scripts/route_workbench.py'
    c=SKILLS_ROOT/'mg-data-explainer/scripts/run_mg.py'
    for prompt,expected in [
        ('MG【科技深黑数据风】：2020年 10','A'),
        ('MG+科技深黑数据风：2020年 10','A'),
        ('MG 讲解机制：为什么下雨？','C'),
        ('MG 动态图表或原理解说：正文',None),
        ('用 MG 和 story-book-motion 的代码动画：正文',None),
        ('用 MG 的原理解说科普风和代码动画：正文',None),
        ('用 MG 的科技深黑数据风做视频：甲店两件。','A'),
        ('用mg的商业浅白财经风：文稿里说要推布丁。','B'),
        ('用 MG 做原理动画：从冰晶到六角。','C'),
        ('用 MG 做视频：水分子。',None),
        ('用 MG 的原理解说科普风和商业浅白财经风：稿件。',None),
        ('用 MG 讲数据，男声和女声：稿件。',None),
        ('用 MG 的原理解说科普风，16:9 横版和 9:16 竖版：稿件。',None)]:
        for script in (w,c):
            got=run(script,'--intent',prompt,*(['--json'] if script==w else []))
            if expected:assert got['style_code']==expected and got['status']=='matched'
            else:assert got['status']=='needs_input'

def test_standalone():
    p=SKILLS_ROOT/'mg-data-explainer/tests/check.py'
    assert run(p)['passed']
