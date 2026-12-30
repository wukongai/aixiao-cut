"""Unseen manuscripts and reusable visual policies, without network or writes to the Skill."""
from pathlib import Path
import copy
import json
import subprocess
import sys
import tempfile
import shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from story_data import save,load,ROOT,segment
from animation import validate,defaults,write_project,LEGACY
from creative import validate_design,CAST

LINES=['铃声响了。','她推开门。','一束光落在地上。','她终于抬起头。']


def manuscript(lead=False):
    frames=[]
    for i,line in enumerate(LINES):
        layers=[dict(type='path',d='M0 0 L105 0 L24 149Z',x=[200,300+i*20],y=811,fill='accent')]
        if lead:layers.append(dict(type='girl',x=520,y=735,look=[-.7,.8],scale=.79))
        frames.append(dict(line=line,shot='新画面'+str(i),layers=layers))
    return dict(frames=frames)


def reject(f):
    try:f()
    except ValueError:return
    raise AssertionError('应当拒绝')


def test_boundaries():
    board=manuscript(True)
    validate_design(board,LINES,'character')
    reject(lambda:validate_design(manuscript(False),LINES,'character'))
    reject(lambda:validate_design(board,LINES[::-1],'character'))
    for bad in [dict(type='html'),dict(type='path',d='</script>'),dict(type='girl',x=2,y=55),
                dict(type='group',layers=[]),dict(type='use',name='../asset'),
                dict(type='oval',w=42,h=120,turn=[[.75,2],[.25,0]])]:
        test=copy.deepcopy(board)
        test['frames'][1]['layers'].append(bad)
        reject(lambda:validate_design(test,LINES,'character'))
    cyc=dict(type='use',name='loop')
    board['frames'][2]['layers'].append(cyc)
    board['symbols']={'loop':[cyc]}
    reject(lambda:validate_design(board,LINES,'character'))
    reject(lambda:validate(dict(defaults('E'),cast='someone-else')))


def test_host():
    cli=[sys.executable,'-B',str(ROOT/'scripts/run_story.py')]
    def call(*args,ok=True):
        proc=subprocess.run(cli+list(args),cwd=wd,capture_output=True,text=True,timeout=15)
        assert (proc.returncode==0)==ok,proc.stderr
        if ok:return json.loads(proc.stdout)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        save(wd/'story.json',dict(lines=LINES))
        for title,mode in [('春水','style'),('一个句号','character')]:
            lead=mode=='character'
            common=['--story','story.json','--style',title]
            brief=call(*common)
            assert not brief['ready'] and brief['mode']==mode and not brief['beats']
            assert not {'motif','ending'}.intersection(brief['motion'])
            call(*common,'--render','--out','bad',ok=False)
            assert not (wd/'bad').exists()
            design=manuscript(lead)
            save(wd/'shots.json',design)
            preview=call(*common,'--design','shots.json')
            assert preview['ready'] and preview['policy']['cast']==(CAST if lead else None)
            assert preview['beats']==[row['shot'] for row in design['frames']]
            assert 'design' not in preview['looks'] and LINES[1] not in json.dumps(preview['looks'],ensure_ascii=False)
            old=call(*common,'--mode','fixed')
            assert old['motion'].get('ending' if lead else 'motif')==('cat' if lead else 'fish')
            call(*common,'--mode','fixed','--design','shots.json',ok=False)
            save(wd/'was-fixed.json',old['looks'])
            reuse=['--story','story.json','--preset','was-fixed.json']
            unlocked=call(*reuse)
            assert not unlocked['ready'] and unlocked['mode']==mode
            assert call(*reuse,'--mode','fixed')['ready']
            current=preview['looks']
            save(wd/'legacy.json',dict(schema=LEGACY,style=current['style'],scenes=current['scenes'],voice='Tingting'))
            assert call('--story','story.json','--preset','legacy.json')['mode']==mode
            data=segment(dict(lines=LINES),[2]*4)
            write_project(data,current,preview['motion'],wd)
            html=(wd/'index.html').read_text(encoding='utf-8')
            assert 'catVideo(' not in html and 'function koi(' not in html
            save(wd/'style.json',current)
            save(wd/'next.json',dict(lines=['猫','鱼','船','碗']))
            next_args=['--story','next.json','--preset','style.json']
            new=call(*next_args)
            assert new['policy']==preview['policy'] and new['beats']==[] and not new['ready']
            assert new['motion']['briefs'][2]==dict(line='船',shot='船',back=[],layers=[])
            call(*next_args,'--design','shots.json',ok=False)
            if shutil.which('node'):
                code=html.split('<script>')[1].split('</script>')[0]
                subprocess.run(['node','--check'],input=code,text=True,check=True,timeout=10)
        assert call('--story','story.json','--style','E','--mode','画风','--design','shots.json')['mode']=='style'
        call('--story','story.json','--style','A','--design','shots.json',ok=False)


if __name__=='__main__':
    test_boundaries();test_host()
    print(json.dumps(dict(passed=True,cases=['creative','cast','locked','migration','fresh-text','invalid-layers'])))
