import sys,unittest,tempfile,subprocess as sp
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from taste import check,plan,capture,collection,materials
from source import save
from production import MULTI
card=dict(name='参考',state='reference',supports=['demonstration','space'],exclude=['evidence'],focus='保留主物',
  motion='从整体回到部件',appearance='自然光',reason='帮助理解动作',credit='本地原创',project='本地试验',revision='1')
job=dict(method=MULTI,input='test',missing=[],shots=[dict(id='a',p=1,intent={'events':[{'operation':'carry'}]}),dict(id='b',p=2,graphic='document',intent={'events':[{'operation':'carry'}]})])
class Taste(unittest.TestCase):
 def test_priority(self):
    refs=[{'card':dict(card,state=x,name=x)} for x in ['reference','candidate','preferred','avoid','retired','regression']]
    d=plan(job,refs)
    self.assertEqual(['preferred','reference'],[x['name'] for x in d['groups'][0]['references']])
    self.assertEqual(['avoid','regression'],d['groups'][1]['avoid'])
    self.assertFalse(d['groups'][1]['references'])
    self.assertEqual(1,d['preference_count'])
 def test_empty(self):self.assertTrue(plan(job,[])['empty'])
 def test_snapshot(self):
    with tempfile.TemporaryDirectory() as f:
     p=Path(f);spec=p/'s.json';v=p/'m.mp4';db=p/'refs'
     norm=dict(density=.2,sparse=.5,host=.8,start=0,stop=1)
     save(p/'personal.json',dict(norm,card=dict(card,state='preferred')))
     with self.assertRaisesRegex(ValueError,'同意'):capture(db,p/'personal.json',v)
     sp.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=d=1:s=144x108','-c:v','libx264',str(v)],check=True)
     save(spec,dict(norm,card=card));capture(db,spec,v)
     self.assertEqual(1,len(collection(db)))
     with self.assertRaises(FileExistsError):capture(db,spec,v)
     from project import stage
     save(p/'cfg.json',{'library':'local.json'});save(p/'local.json',[])
     jpg=db/'styles/参考/density.jpg'
     import hashlib,shutil
     shutil.copyfile(jpg,db/'alias.jpg')
     for i,path in enumerate(['styles/参考/density.jpg','alias.jpg']):
        idx=db/('approved.json' if i==0 else 'images/approved.json')
        if i==1:
            idx.parent.mkdir()
            shutil.copyfile(jpg,idx.parent/'alias.jpg')
        save(idx,[dict(id='bad',kind='still',approved=True,rights='unused',source='local',
           file=path,sha256=hashlib.sha256(jpg.read_bytes()).hexdigest(),keywords=['测试'])])
        with self.assertRaisesRegex(ValueError,'审美参考'):stage(p/'cfg.json',p/('out'+str(i)),False,True,db)
        if i==0:idx.rename(db/'old.json')
     save(p/'only.json',{'library':'refs/approved.json'})
     save(db/'approved.json',[dict(id='copy',kind='still',approved=True,rights='unused',source='local',
       file='alias.jpg',sha256=hashlib.sha256(jpg.read_bytes()).hexdigest())])
     with self.assertRaisesRegex(ValueError,'审美参考'):stage(p/'only.json',p/'out3',False,True)
     with open(db/'styles/参考/density.jpg','ab') as w:w.write(b'drift')
     with self.assertRaisesRegex(ValueError,'参考画面'):collection(db)
 def test_art_survives_builtin(self):
    shot=[dict(id='abc',text='观察镜面',graphic='kinetic')]
    item=dict(id='sample',kind='still',keywords=['镜面'],approved=True,source='local',rights='study',sha256='abc',generated=True)
    for mode,ct in [('场景示意',1),('证据',0),('证据待核',0)]:
        d=materials(shot,[item],[dict(cue='abc',purpose=mode)])
        self.assertEqual(len(d[0]['options']),ct)
        self.assertIsNone(d[0]['bound'])
    from source import fingerprint
    proof=dict(item,generated=False,locator='p1',claim_hash=fingerprint('观察镜面'))
    for verified,amount in [(True,1),('false',0),(False,0)]:
        r=materials(shot,[dict(proof,verified=verified)],[dict(cue='abc',purpose='证据待核')])
        self.assertEqual(len(r[0]['options']),amount)
 def test_traversal(self):
    with self.assertRaises(ValueError):check(dict(card,name='../x'))
 def test_conflict(self):
    with self.assertRaises(ValueError):check(dict(card,exclude=['space']))
if __name__=='__main__':unittest.main()
