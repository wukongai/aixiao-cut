from __future__ import annotations
import json
import subprocess
import tempfile
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from story_data import scene,edit,story,timeline,segment,numbered,visual_plan,EXT,ROOT,save
from story_render import enforce,make_project,srt

def reject(f):
    try: f()
    except (ValueError,FileExistsError): return
    raise AssertionError('风险输入被接受')

def test_style():
    sample=story(ROOT/'examples/commute.txt')
    rows=[[scene(style,k) for k in range(4)] for style in 'ABC']
    assert len({x[0]['art'] for x in rows})==3
    assert len({x[0]['palette']['accent'] for x in rows})==3
    a=rows[0]
    assert visual_plan(sample,a,[None]*4)['missing_images']==[1,2,3,4]
    c=edit(a,['3.speed=0.5','3.accent=#2A7060'])
    assert all(a[k]==c[k] for k in [0,1,3])
    x=a[2]['camera'];y=c[2]['camera']
    assert abs(y[1]-x[0]-(x[1]-x[0])/2)<1e-8
    assert c[2]['palette']['accent']=='#2A7060' and a[2]['palette']['accent']=='#ffda8d'
    assert edit(a,['2.style=B'])[1]==rows[1][1]
    assert edit(a,['style=C'])==rows[2]
    for akey in ['5.speed=1','ink=red','0.size=42','3.style=AMB','speed=-1','2.size=190','5.accent=#112233','2.speed=nan']:
        reject(lambda:edit(a,[akey]))

def test_timing():
    demo=story(ROOT/'examples/commute.txt')
    doc=segment(demo,[2.35,2.98,3,2.5])
    total=doc['cuts'][-1]
    assert timeline(doc,total)==doc and len(doc['cuts'])==5
    assert '-->' in srt(doc['cues'])
    reject(lambda:timeline(doc,total+1))
    reject(lambda:timeline(dict(doc,cuts=[0,1,0,3,total]),total))
    reject(lambda:timeline(dict(doc,lines=['错文']*4),total))
    reject(lambda:timeline(dict(doc,cues=doc['cues'][::-1]),total))
    box=dict(str='字',left=90,right=918,top=288,bottom=1497,size=60)
    assert enforce([box])['top']==.15
    for k,v in [('left',-1),('right',919),('top',287),('bottom',1498),('size',38)]:
        reject(lambda:enforce([dict(box,**{k:v})]))

def test_files():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        doc=root/'a.docx'
        xml='<root xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'+''.join('<w:p><w:r><w:t>'+s+'</w:t></w:r></w:p>' for s in '春夏秋冬')+'</root>'
        with zipfile.ZipFile(doc,'w') as z:z.writestr('word/document.xml',xml)
        assert story(doc)['lines']==list('春夏秋冬')
        save(root/'bad.json',{'lines':['一']})
        reject(lambda:story(root/'bad.json'))
        for n in range(4):(root/f'0{n+1}.png').write_bytes(str(n).encode())
        paths=numbered(root,EXT)
        assert all(paths)
        (root/'01.jpg').write_bytes(b'bad')
        reject(lambda:numbered(root,EXT))
        sub=root/'project';sub.mkdir()
        d=segment(dict(lines=['你好</script>','世界','再见','晚安']),[3]*4)
        make_project(d,[scene('A',i) for i in range(4)],paths,sub)
        html=(sub/'index.html').read_text(encoding='utf-8')
        assert html.count('</script>')==1 and '@@' not in html
        assert '为什么越焦虑' not in html

def test_cli():
    command=[sys.executable,'-B',str(ROOT/'scripts/run_story.py'),'--story',str(ROOT/'examples/commute.txt')]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        def invoke(*args):
            return subprocess.run(command+list(args),cwd=d,capture_output=True,text=True,timeout=10)
        preview=invoke('--style','B')
        assert preview.returncode==0 and not list(root.iterdir())
        report=json.loads(preview.stdout)
        assert report['missing_images']==[1,2,3,4] and len(report['frames'])==4
        assert report['frames'][0]['voice']==story(ROOT/'examples/commute.txt')['lines'][0]
        missing=invoke('--out',d,'--render')
        assert missing.returncode and not list(root.iterdir())
        for i in range(1,5): (root/f'0{i}.png').write_text(str(i))
        occupied=invoke('--pictures',d,'--render','--out',d)
        assert occupied.returncode and not (root/'qa-manifest.json').exists() and len(list(root.iterdir()))==4
        assert (root/'01.png').read_text()=='1'


def test_voice_track_end():
    """The PCM count must match every frame boundary after loudness resampling."""
    import shutil
    import wave
    import struct
    from types import SimpleNamespace
    from story_render import audio
    if not (shutil.which('ffmpeg') and shutil.which('ffprobe')):
        return
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        clips=root/'clips'
        clips.mkdir()
        args=SimpleNamespace(mix=None,music=None,speech=clips,tts=None)
        # 30 fps gives 1600 samples per frame. Sweep each phase of the 100 ms audio buffer.
        for extra in (0,1,2):
            out=root/str(extra)
            out.mkdir()
            for i in range(1,5):
                count=48000+(extra*1600 if i==4 else 0)
                with wave.open(str(clips/f'{i:02}.wav'),'wb') as w:
                    w.setparams((1,2,48000,0,'NONE',''))
                    test_pulse=struct.pack('<h',3600)*48+struct.pack('<h',-3600)*48
                    w.writeframes((test_pulse*(count//96+1))[:count*2])
            timed,sound=audio(args,{'lines':['一','二','三','四']},out,voice_only=True)
            with wave.open(str(sound),'rb') as w:
                assert w.getnframes()==round(timed['cuts'][-1]*w.getframerate())


if __name__=='__main__':
    test_style();test_timing();test_files();test_cli();test_voice_track_end()
    print(json.dumps({'passed':True,'cases':['templates','local-edits','safe-area','timing','docx','duplicate','escaping','audio-clock']}))
