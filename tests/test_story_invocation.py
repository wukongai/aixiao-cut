"""The public name must survive routing, registry lookup and the actual child preview."""
import json
import subprocess
import sys
import yaml

from engine import SKILLS_ROOT
from engine.registry import discover_templates, resolve_template

ROUTER = SKILLS_ROOT / 'aixiao-cut/scripts/route_workbench.py'
CHILD = SKILLS_ROOT / 'story-book-motion/scripts/run_story.py'
TEXT = '她走到河边，松开系船的绳，风轻轻一吹，小船离开了岸。'


def run(*args):
    return json.loads(subprocess.check_output([sys.executable,'-B',*map(str,args)],text=True))


def test_public_names_end_to_end(tmp_path):
    story=tmp_path/'short.txt'
    story.write_text(TEXT,encoding='utf-8')
    for code,name in zip('ABCDE',('治愈水彩绘本','国风新中式水墨','黑白极简心理漫画','水墨代码动画','黑白心理漫画代码动画')):
        for head in [f'用 story-book-motion 的【{name}】模板，把下面这段内容做成视频',name]:
            intent=head+'：'+TEXT
            result=run(ROUTER,'--json','--intent',intent)
            assert result['matched_skill']=='story-book-motion'
            assert result['style_code']==code and result['manuscript']==TEXT
            assert resolve_template(result['style_name'],skill=result['matched_skill']).style_code==code
            board=run(CHILD,'--style',result['style_name'],'--story',story)
            assert board['style']==code
            assert ''.join(board['lines'])==TEXT
            if code in 'DE':
                assert board['mode']==({'D':'style','E':'character'}[code])
                assert not board['policy']['reuse_shots'] and not board['ready']
            else:
                assert [f['style'] for f in board['frames']]==[name]*4


def test_camp_interaction_standard():
    # Check every production stage as it is added, without treating support tools as stages.
    owners={}
    recording_owners=set()
    templates=discover_templates()
    with_templates={s.skill for s in templates}
    for root in sorted(SKILLS_ROOT.iterdir()):
        if not (root/'SKILL.md').is_file():continue
        assert (root/'skill.contract.yaml').is_file()
        name=root.name
        contract=yaml.safe_load((root/'skill.contract.yaml').read_text(encoding='utf-8'))
        if name=='text-motion-card':continue
        if contract.get('stage_number')==2:
            assert name in {'ppt-motion-course','image-flip-course','whiteboard-explainer'}
            assert name in with_templates and name==contract['name']
            # The three independent lesson entry points are checked in test_course_invocation.py.
            continue
        if contract.get('role') in {'orchestrator','auditor-and-distiller'} and name not in with_templates:
            continue
        assert name in with_templates and contract['name']==name
        stage=contract['stage_number']
        assert isinstance(stage,int) and 3<=stage<=14
        if stage==5:
            assert name in {'screen-demo-edit','auto-screen-demo'} and name not in recording_owners
            recording_owners.add(name)
        else:
            assert stage not in owners
            owners[stage]=name
        policy=contract['interaction']
        assert policy['required']==['scene_type','content']
        assert 'style_name' in policy['optional']
        groups=policy['scene_types']
        assert groups
        if stage==3:
            assert list(groups)==['static_camera','code_animation']
        if stage==4:
            assert list(groups)==['chart','explain']
        if stage==5:
            assert list(groups)==(['edit'] if name=='screen-demo-edit' else ['capture'])
        if stage>=4:
            assert policy['routing']==['scene_type','style_name','content']
            titles=[g['name'] for g in groups.values()]
            assert all(titles) and len(set(titles))==len(groups)
            actual=[spec for spec in templates if spec.skill==name]
            assert {spec.data['scene_type'] for spec in actual}==set(groups)
            for key,group in groups.items():
                styles=group['styles']
                assert styles and len(styles)==len(set(styles))
                assert set(styles)=={s.display_name for s in actual if s.data['scene_type']==key}
                head=f"用 {name} 做{group['name']}"
                for requested in [None,*styles]:
                    msg=head+(f'，选{requested}' if requested else '')+'：'+TEXT
                    res=run(ROUTER,'--json','--intent',msg)
                    assert res['matched_skill']==name and res['scene_type']==key
                    assert res['style_name'] in styles and res['manuscript']==TEXT
                    if requested:assert res['style_name']==requested
                for foreign in {s.display_name for s in actual}-set(styles):
                    res=run(ROUTER,'--json','--intent',head+'，选'+foreign+'：'+TEXT)
                    assert res['status']=='needs_input'
        assert {'preview','audio','captions','aspect','safe_area','output_dir'} <= set(policy['automatic'])
        assert {'color','scene_speed','voice','personal_style'} <= set(policy['local_edits'])
        docs=(root/'SKILL.md').read_text(encoding='utf-8')
        public=set()
        for tpl in templates:
            if tpl.skill!=name:continue
            title=tpl.display_name
            assert title and not any(x in title for x in '《》') and title in docs and title not in public
            public.add(title)
            # A v1.0 shorthand is a compatibility check, not a required input for future stages.
            if stage>4:continue
            msg=f'用 {name} 的【{title}】，把下面这段内容做成视频：{TEXT}'
            result=run(ROUTER,'--json','--intent',msg)
            assert (result['matched_skill'],result['style_code'],result['style_name'])==(name,tpl.style_code,title)
            assert result['manuscript']==TEXT
    assert recording_owners=={'screen-demo-edit','auto-screen-demo'}
    assert owners[3]=='story-book-motion' and owners[4]=='mg-data-explainer'


def test_catalog_in_sync_and_old_names():
    actual = json.loads((ROUTER.parent/'story-styles.json').read_text(encoding='utf-8'))
    expected = {spec.style_code: {k:spec.data[k] for k in ('id','display_name','family','scene_type','aliases','scene_default') if k in spec.data}
                for spec in discover_templates() if spec.skill=='story-book-motion'}
    assert actual==expected
    for name,code in [('【水墨代码动画】模板','D'),('黑白心理漫画代码动画','E'),('《春水》','D'),('一个句号','E')]:
        assert resolve_template(name,skill='story-book-motion').style_code==code
    assert resolve_template('水墨',skill='story-book-motion').style_code=='B'
    for name in ['代码动画','']:
        try:resolve_template(name,skill='story-book-motion')
        except ValueError:continue
        raise AssertionError(name)
