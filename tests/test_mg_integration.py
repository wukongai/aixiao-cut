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
    assert set(specs)==set('ABCD')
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

def test_hierarchy_and_compatibility(tmp_path):
    w=SKILLS_ROOT/'aixiao-cut/scripts'
    c=SKILLS_ROOT/'mg-data-explainer/scripts'
    assert (w/'mg_request.py').read_bytes()==(c/'mg_request.py').read_bytes()
    catalog=run(c/'run_mg.py','--list-types')
    assert set(catalog)=={'chart','explain'}
    for mode,opts in catalog.items():
        for code,style in opts['styles'].items():
            for msg in ['用 MG 做'+opts['name']+'，选'+style,'MG + '+opts['name']+' + '+style,
                        '用 mg-data-explainer 的【'+opts['name']+'】，选【'+style+'】']:
                body='这里说商业浅白财经风，换成原理解说科普动画，再推布丁。'
                for f in (w/'route_workbench.py',c/'run_mg.py'):
                    x=run(f,'--intent',msg+'：【'+body+'】',*(['--json'] if f.parent==w else []))
                    assert x['status']=='matched' and x['style_code']==code and x['scene_type']==mode
                    assert x['manuscript']==body
    for f in (w/'route_workbench.py',c/'run_mg.py'):
        for style in ('冰蓝科普风','商业浅白财经风'):
            assert run(f,'--intent','MG+数据可视化动态图表+'+style,*(['--json'] if f.parent==w else []))['status']=='needs_input'
        for head in ('用 MG 做动态图表，选暖金科普风','用 MG 做原理动画，选商业浅白财经风',
                     '用 MG 做数据图表和科普动画','用 MG 做原理解说科普动画，选未知风格',
                     '用 MG 做图表，选冰蓝科普风','用 MG 做科普，选科技深黑数据风',
                     '用 MG 做图表还是原理','用 MG 做数据图表，选择【不存在风】'):
            assert run(f,'--intent',head+'：新稿',*(['--json'] if f.parent==w else []))['status']=='needs_input'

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
