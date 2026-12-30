"""Use the actual public CLI and compare with each style's rendering branch."""
import json
import subprocess
import sys
import yaml

from engine import SKILLS_ROOT
from engine.registry import resolve_template

PARENT = SKILLS_ROOT/'aixiao-cut/scripts'
CHILD = SKILLS_ROOT/'story-book-motion/scripts'
LINES = '画里的人物动起来了，老师拿起水墨画，说起代码动画，大家听得入了迷。'
CASES = {
    '静态插画运镜': 'A', '静态图片运镜': 'A', '静态图运镜': 'A', '代码动画': 'D',
    '用 story-book-motion 的【静态图片运镜】': 'A', '用 story-book-motion 的【代码动画】': 'D',
    '静态插画运镜，水墨': 'B', '代码动画，黑白心理漫画': 'E',
    '让画面里的人物动起来': 'D',
    '镜头动': 'A', '第03关，镜头动起来': 'A', '画里的人或物自己动': 'D',
    '静态图片运镜+水墨': 'B', '代码动画+黑白心理漫画': 'E',
    '治愈水彩绘本': 'A', '国风新中式水墨': 'B', '黑白极简心理漫画': 'C',
    '水墨代码动画': 'D', '黑白心理漫画代码动画': 'E',
    '国风新中式水墨，让小船自己动起来': 'D',
    '黑白极简心理漫画，要求画面里的人物/道具动起来': 'E',
    '用【国风新中式水墨】做代码动画': 'D',
    '国风新中式水墨，镜头慢慢推进，不要让人物动起来': 'B',
    '黑白心理漫画，只动镜头，不要代码动画': 'C',
    '黑白极简心理漫画，让女孩眨眼': 'E',
    '国风新中式水墨代码动画': 'D',
    '国风新中式水墨 + 代码动画': 'D',
    '国风新中式水墨，画面里的人物不动，只让镜头动起来': 'B',
    '水墨': 'B', '心理漫画': 'C', '水墨寓言': 'B',
    '用《春水》模板':'D','一个句号':'E'
}


def run(path, *args):
    return json.loads(subprocess.check_output([sys.executable, '-B',str(path),*args],text=True))


def test_shared_modes():
    for head,code in CASES.items():
        intent=head+'：'+LINES
        parent=run(PARENT/'route_workbench.py','--json','--intent',intent)
        child=run(CHILD/'run_story.py','--intent',intent)
        engine='hyperframes' if code in 'ABC' else 'canvas'
        assert parent['style_code']==child['style']==code,head
        assert parent['engine']==child['engine']==engine,head
        assert parent['manuscript']==''.join(child['lines'])==LINES
        assert resolve_template(parent['style_name'],skill='story-book-motion').style_code==code
        if code in 'ABC':
            assert len(child['frames'])==4 and 'motion' not in child
        else:
            assert len(child['motion']['briefs'])==4 and 'frames' not in child
            assert child['mode']==('style' if code=='D' else 'character')


def test_two_entry_points_and_no_style_picker():
    def display(request):
        return subprocess.check_output([sys.executable,'-B',str(PARENT/'route_workbench.py'),'--intent',request],text=True).strip()
    assert display('第三关').splitlines()[-1]=='静态插画运镜 / 代码动画'
    assert display('镜头动')=='静态插画运镜'
    assert display('代码动画')=='代码动画'
    for head in ('story-book-motion','第 03 关','静态插画运镜还是代码动画'):
        prompt=head+'：'+LINES
        for r in (run(PARENT/'route_workbench.py','--json','--intent',prompt),run(CHILD/'run_story.py','--intent',prompt)):
            assert r['status']=='needs_input' and r['manuscript']==LINES
            assert [s['scene_name'] for s in r['scene_types']]==['静态插画运镜','代码动画']
            assert 'styles' not in r and not any('styles' in s for s in r['scene_types'])


def test_ambiguous_canvas_does_not_pick_a_story():
    for head in ('水彩，代码动画','治愈水彩绘本，让小猫动起来'):
        result=run(PARENT/'route_workbench.py','--intent',head,'--json')
        child=run(CHILD/'run_story.py','--intent',head)
        for r in [result,child]:
            assert r['status']=='needs_input' and r['engine']=='canvas'
            assert not r.get('style_code') and not r.get('style')


def test_routing_rules_ship_in_both_packages():
    assert (PARENT/'story_routing.py').read_bytes()==(CHILD/'story_routing.py').read_bytes()


def test_contract_and_route_menu_consistent():
    src=CHILD.parent
    contract=yaml.safe_load((src/'skill.contract.yaml').read_text(encoding='utf8'))
    menu=run(CHILD/'run_story.py','--list-styles')['scene_types']
    assert len(menu)==2
    for group in menu:
        spec=contract['interaction']['scene_types'][group['scene_type']]
        assert spec['engine']==group['engine'] and spec['name']==group['scene_name']
        assert spec['styles']==[s['style_name'] for s in group['styles']]
        for item in group['styles']:
            tpl=resolve_template(item['style_name'],skill='story-book-motion')
            assert tpl.id==item['template_id'] and tpl.data['scene_type']==group['scene_type']
            assert ('shots' in tpl.data)==(group['engine']=='hyperframes')
