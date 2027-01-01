"""Deterministic offline tests with a disposable library, never a user project."""
import json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from choice import decide,preset,standard,validate
from vlog_route import route,TYPES,NAME
from copy import deepcopy


def main():
    for code,t in TYPES.items():
        r=route('用 vlog-beat-cut 的'+t['display_name']+'，片头标题用【录屏和空镜解说】。')
        assert r['style_code']==code and r['manuscript']=='录屏和空镜解说'
    assert route('把实拍剪成卡点Vlog')['matched_skill']==NAME
    assert route('用 vlog-beat-cut 的高燃和日系剪辑')['status']=='needs_input'
    assert route('用 vlog-beat-cut 的日系胶片治愈风，发布到抖音')['status']=='out_of_scope'
    assert not route('用 broll-voice-story 按旁白配实拍')
    with tempfile.TemporaryDirectory() as folder:
        lib=Path(folder)
        base={'title':'原来','style':standard('B')}
        p={**deepcopy(base),'initial':base,'timeline':[{},{}]}
        modified=decide(route('用 vlog-beat-cut 只把第二镜调暖'),p,lib)
        assert modified['style']['shots']=={'2':{'warm':15}}
        p.update(modified)
        assert decide(route('用 vlog-beat-cut 恢复原样'),p,lib)==base
        for i in range(2):
            assert preset(lib,'日记',p['style']).name==f'v{i+1:04d}.json'
        assert '原来' not in (lib/'日记/v0001.json').read_text()
        q=decide(route('用 vlog-beat-cut 的【日记】剪实拍，片头标题用【海风】'),None,lib)
        assert q['title']=='海风' and q['style']==modified['style']
        for key,data in [('../其它',q['style']),('我的',dict(q['style'],title='old'))]:
            try:preset(lib,key,data)
            except ValueError:pass
            else:raise AssertionError('unsafe preset')
    print(json.dumps({'passed':True,'cases_checked':15}))


if __name__=='__main__':main()
