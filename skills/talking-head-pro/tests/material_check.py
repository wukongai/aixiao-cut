"""Synthetic test signals for file, clock and coverage checks. No third-party assets."""
from pathlib import Path
import sys, subprocess as sp, tempfile, unittest, wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import material_review as m, original as o
from source import save, read, fingerprint, sha
from taste import materials

class Material(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.clock=self.root/'output/timed'
        self.clock.mkdir(parents=True);self.a=self.root/'assets';self.a.mkdir()
        self.f=self.a/'signal.mp4'
        self.f.write_bytes(b'fixture')
        self.entry=dict(id='night',file=self.f.name,kind='video',keywords=['穹顶'],title='观测站的穹顶开启',
            source='test',rights='test only',approved=True,sha256=sha(self.f),ms=1000)
        self.shot=dict(id='r',text='请看这里，刚才看到的开口为什么会随星星移动？',p=1,chapter=1,start=0,stop=1000)
        self.data=dict(method=o.MULTI,shots=[self.shot],input='new',director='d',frames=25,ms=1000,
                       vertical=False,captions=[dict(text=self.shot['text'])])
        self.use=dict(cue='r',id='night',at_ms=280,source_ms=120,sha256=self.entry['sha256'])
        self.choice=dict(cues=['r'],why='实物的转动与观察方向',need='motion',uses=[self.use])
    def bind(self):
        items=[self.entry];self.data['catalog']=fingerprint(items)
        save(self.clock.parent/'media.json',dict(items=items))
    def result(self,*choices):
        return m.assess(self.data,dict(materials=list(choices)),self.clock)[0]
    def test_unmatched(self):
        self.bind()
        self.assertFalse(materials([self.shot],[self.entry],[dict(cue='r')])[0]['options'])
        self.assertEqual(m.prepare(self.root,self.data)['inventory'],1)
        self.assertEqual('night',read(self.root/'取材复核.json')['inventory'][0]['id'])
        self.assertEqual(self.result(self.choice)['status'],'review')
    def test_zero_candidates(self):
        self.data['catalog']=fingerprint([])
        save(self.clock.parent/'media.json',dict(items=[]))
        self.assertEqual(m.prepare(self.root,self.data)['attention'],1)
        report=self.result()
        self.assertEqual(report['status'],'preview')
        self.assertEqual(report['issues'][-1]['cue'],'r')
        self.assertTrue(report['revisit'])
    def test_free(self):
        self.shot.update(text='每次折半，剩下的部分总会比零多一点。')
        self.data['missing']=[dict(cue='r',purpose='场景')]
        self.data['shots'].append(dict(self.shot,id='s',text='再折一次也是如此。'))
        for reason in ('同一块纸反复对折，折痕接力。','真人手上的纸已演示完整，保留原声和表演。'):
            a=self.result(dict(cues=['r','s'],need='free',why=reason))
            self.assertFalse(a['issues']);self.assertTrue(a['review_required'])
    def test_missing(self):
        self.assertEqual(self.result(dict(cues=['r'],need='gap',why='没有实物'))['status'],'preview')
        for q in (dict(self.choice,cues=['old']),dict(self.choice,uses=[]),dict(self.choice,why='')):
            self.assertTrue(self.result(q)['issues'])
    def test_generated(self):
        self.entry['generated']=True;self.bind()
        self.assertTrue(self.result(self.choice)['issues'])
    def test_mixed_declared_sources(self):
        from sequence import synthetic
        for key,value in (('source','ImageGen 生成图'),('origin','generated'),('rights','仅作合成示意'),('role','imagegen')):
            with self.subTest(key=key):
                entry=dict(self.entry,**{key:value})
                for need in ('real','motion','proof'):
                    with self.assertRaisesRegex(ValueError,'示意'):
                        m.take(entry,self.use,self.shot,need,self.root)
        self.assertFalse(synthetic(dict(self.entry,role='场景示意')))
        self.assertTrue(synthetic(dict(self.entry,role='场景示意'),proof=True))
    def test_proof(self):
        self.shot.update(request='证据待核')
        self.entry.update(verified=True,locator='第2页',claim_hash=fingerprint(self.shot['text']))
        self.bind()
        self.assertTrue(self.result(dict(cues=['r'],need='free',why='撤图'))['issues'])
        self.assertTrue(self.result(self.choice)['issues'])
        self.choice['need']='proof'
        self.assertFalse(self.result(self.choice)['issues'])
        overlay=dict(cues=['r'],need='free',why='从原件推入局部标注')
        real=dict(self.choice,need='real')
        self.assertFalse(self.result(overlay,self.choice,real)['issues'])
        self.assertFalse(self.result(real,self.choice,overlay)['issues'])
        self.assertTrue(self.result(real,overlay)['issues'])
        self.shot.update(text='另一份公告显示方向发生过两次变化。')
        self.assertTrue(self.result(self.choice)['issues'])
    def test_changed(self):
        self.bind()
        self.f.write_bytes(b'different')
        self.assertTrue(self.result(self.choice)['issues'])
    def test_wrong_index(self):
        self.bind();self.data['catalog']='wrong'
        self.assertTrue(self.result(self.choice)['issues'])
    def test_unauthorized(self):
        self.entry['approved']=False;self.bind()
        self.assertEqual(m.prepare(self.root,self.data)['inventory'],0)
        self.assertTrue(self.result(self.choice)['issues'])
    def test_range(self):
        self.bind()
        for x in [dict(at_ms=1000),dict(at_ms=-5),dict(source_ms=1001),dict(source_ms=True),
                  dict(id='unseen'),dict(sha256='different'),dict(cue='unknown')]:
            self.assertTrue(self.result(dict(self.choice,uses=[dict(self.use,**x)]))['issues'])
    def test_traversal(self):
        self.entry.update(file='../outside.mp4');(self.root/'outside.mp4').write_bytes(self.f.read_bytes())
        self.bind()
        self.assertTrue(self.result(self.choice)['issues'])
    def test_motion(self):
        self.entry.update(kind='still',file='sample.jpg');(self.a/'sample.jpg').write_bytes(self.f.read_bytes())
        self.use.pop('source_ms');self.bind()
        self.assertTrue(self.result(self.choice)['issues'])
        self.assertFalse(self.result(dict(self.choice,need='real'))['issues'])
    def test_decode_error(self):
        self.use.update(source_ms=0)
        self.bind();report,paths=m.assess(self.data,dict(materials=[self.choice]),self.clock)
        from unittest.mock import patch
        with patch.object(m,'still',side_effect=ValueError('cannot decode')):
            m.pairs(self.root/'film.mp4',report,paths)
        self.assertEqual(report['status'],'preview')
    def test_final_film(self):
        video=self.a/'pulse.mp4'
        sp.run(['ffmpeg','-v','error','-nostdin','-n','-f','lavfi','-i','testsrc2=s=160x90:d=1:r=25',
                '-c:v','libx264',str(video)],check=True)
        image=self.a/'signal.png'
        sp.run(['ffmpeg','-v','error','-nostdin','-n','-i',str(video),'-frames:v','1',str(image)],check=True)
        self.entry.update(file=video.name,sha256=sha(video))
        self.use.update(sha256=sha(video),source_ms=999)
        pic=dict(self.entry,id='grid',file=image.name,kind='still',sha256=sha(image))
        second=dict(self.choice,need='real',uses=[dict(cue='r',at_ms=460,id='grid',sha256=sha(image))])
        items=[self.entry,pic];self.data['catalog']=fingerprint(items)
        save(self.clock.parent/'media.json',dict(items=items))
        with wave.open(str(self.clock/'voice.wav'),'wb') as f:
            f.setparams((1,2,48000,0,'NONE','none'));f.writeframes(bytes(96000))
        self.data.update(voice_sha=sha(self.clock/'voice.wav'))
        save(self.clock/'timeline.json',self.data)
        art=self.root/'art.json'
        save(art,dict(clock=o.clockbook(self.clock)[1],method='信号链测试',credit='自制信号',unfinished='未作人工审美',
             origin='mixed',pixels=sha(video),foley=None,materials=[self.choice,second]))
        out=self.root/'check'
        o.finish(self.clock,video,art,out)
        review=read(out/'review.json')
        self.assertTrue(review['review_required'])
        report=review['material_review']
        self.assertEqual(report['issues'],[])
        self.assertEqual(len(report['points']),2)
        self.assertEqual(report['points'][0]['source_pts_ms'],960)
        self.assertEqual(m.source_time(video,113,{video:[0,32500,108000,245000]}),108)
        for point in report['points']:
            for key in ('source_frame','film_frame'):
                self.assertGreater((out/point[key]).stat().st_size,200)
if __name__=='__main__':unittest.main()
