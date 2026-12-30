"""Isolated regression suite. No host voice, downloads or external writes."""
import json
import sys
import shutil
import tempfile
import subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from story_data import ROOT,story,save,segment,timeline
from animation import (adjust,defaults,direction,artwork,restore_v1,validate,write_project,
                       mark_words,read_version,save_original,digest,template)

def reject(f):
    try: f()
    except (ValueError,FileExistsError): return
    raise AssertionError('应拒绝的输入被接受')

def test_advance():
    for code,old,new,key,a,b in [('D','spring','boat','motif','fish','boat'),
                                  ('E','period','bowls','ending','cat','bowls')]:
        draft=story(ROOT/'examples'/(old+'.json'))
        timeline(draft,template(code)['fixed']['time'][-1])
        assert artwork(code,draft)[key]==a
        fresh=story(ROOT/'examples'/(new+'.txt'))
        assert artwork(code,fresh)[key]==a
        restore_v1(code,fresh)
        assert artwork(code,fresh)[key]==b
        timed=segment(fresh,[3,3,3,3],phrasing=True)
        mark_words(timed)
        assert not any(cue[3] for cue in timed['cues'])
        timed['emphasis']=[timed['cues'][0][2][:1]]
        mark_words(timed)
        assert any(cue[3] for cue in timed['cues'])
        timeline(timed,timed['cuts'][-1])
        assert timed['cuts']!=draft['cuts']
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)
            write_project(timed,adjust(defaults(code),['3.size=45']),artwork(code,timed),output)
            js=(output/'index.html').read_text(encoding='utf-8').split('<script>')[1].split('</script>')[0]
            assert '@@' not in js
            if shutil.which('node'):
                subprocess.run(['node','--check'],input=js,text=True,check=True,timeout=10)
                # Exercise measurement independent of current playhead.
                helpers=js[js.index('const {PI'):js.index('function put(')]
                funcs=js[js.index('function sceneIndex'):js.index('function phase(')]
                funcs+=js[js.index('function captionLayout'):js.index('function captions(')]
                sample=dict(cuts=timed['cuts'],scenes=adjust(defaults(code),['3.size=45'])['scenes'],cues=timed['cues'])
                code_js='const config='+json.dumps(sample)+',S="water",CUES=config.cues,style=config.scenes[0];'
                code_js+=helpers+funcs+'console.log(JSON.stringify(CUES.map(c=>captionLayout(c[0]).size)))'
                sizes=json.loads(subprocess.check_output(['node','-e',code_js],text=True,timeout=10))
                assert all((n==45)==(timed['cuts'][2]<=c[0]<timed['cuts'][3]) for n,c in zip(sizes,timed['cues']))
    other=dict(lines=['下雨','清晨','一束光','醒来'])
    assert artwork('D',other)['motif']=='fish'
    assert artwork('E',other)['ending']=='cat'
    assert artwork('E',dict(other,motion={'reply':'晚安'}))['reply']=='晚安'
    reject(lambda:artwork('E',dict(other,motion={'reply':'</script>'})))
    reject(lambda:artwork('D',dict(other,motion={'motif':'../../'})))
    reject(lambda:artwork('D',dict(other,motion={'after':'过长的四个字'})))

def test_preset():
    original=defaults('D')
    changed=adjust(original,direction('第三幕慢一点'))
    assert changed['scenes'][2]['speed']==.75
    assert original['scenes'][2]['speed']==1
    assert all(original['scenes'][i]==changed['scenes'][i] for i in (0,1,3))
    spec=adjust(changed,direction('宣纸粗一点，把点缀色改成湖蓝'))
    assert all(x['paper']=='rough' and x['accent']=='#2385a4' for x in spec['scenes'])
    assert set(spec)=={'schema','style','scenes','voice','mode','cast'}
    for change in ['4.speed=nan','5.accent=#000000','size=111','accent=blue','paper=script','shade=#ffffff']:
        reject(lambda:adjust(original,[change]))
    reject(lambda:validate(dict(spec,speech='somewhere')))
    reject(lambda:validate(dict(spec,voice='--file')))
    reject(lambda:adjust(defaults('E'),['paper=xuan']))
    reject(lambda:direction('第三幕慢一点，替我上传'))

def test_preview_restore():
    cmd=[sys.executable,'-B',str(ROOT/'scripts/run_story.py')]
    example=str(ROOT/'examples/boat.txt')
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        def run(*argv):
            return subprocess.run(cmd+list(argv),capture_output=True,text=True,timeout=10,cwd=d)
        for title,style in [('春水','D'),('一个句号','E')]:
            res=run('--story',example,'--style',title)
            assert not res.returncode and not list(d.iterdir())
            data=json.loads(res.stdout)
            assert data['style']==style and data['missing_images']==[] and data['ready'] is False
            assert data['mode']==('style' if style=='D' else 'character')
        for args in [('--save-preset','../bad'),('--pictures',tmp),('--render','--out',tmp),('--style','Z')]:
            assert run('--story',example,'--style','D',*args).returncode!=0
        assert not list(d.iterdir())
        spec=adjust(defaults('D'),['2.speed=1.2'])
        save(d/'p.json',spec)
        preview=json.loads(run('--story',example,'--preset','p.json').stdout)
        assert preview['looks']==spec and 'motif' not in preview['motion']
        old=run('--story',example,'--preset','p.json','--mode','fixed')
        assert json.loads(old.stdout)['motion']['motif']=='fish'
        data=segment({'lines':['江边</script>','新叶','倒影','出发']},[2]*4)
        write_project(data,spec,artwork('D',data),d)
        assert (d/'index.html').read_text(encoding='utf-8').count('</script>')==1
        save(d/'story.json',data)
        save(d/'animation.json',spec)
        (d/'sound.wav').write_bytes(b'original')
        hashes={name:digest(d/name) for name in ('story.json','animation.json','sound.wav')}
        save(d/'qa-manifest.json',dict(passed=True,engine='canvas',inputs=hashes,premixed=False))
        save_original(d,d)
        assert read_version(d/'original')[1]==spec
        assert json.loads(run('--from-project',tmp,'--reset').stdout)['looks']==spec
        (d/'sound.wav').write_bytes(b'changed')
        reject(lambda:read_version(d))
        assert (d/'original/sound.wav').read_bytes()==b'original'

if __name__=='__main__':
    test_advance();test_preset();test_preview_restore()
    print(json.dumps(dict(passed=True,cases=['golden','holdout','one-clause','preset','restore','safety'])))
