"""Tests run entirely in a disposable directory with locally generated non-musical media."""
import tempfile,sys,unittest,subprocess as sp,json,wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import original as o
class Cases(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=p=Path(t.name)
        with wave.open(str(p/'voice.wav'),'wb') as a:
            a.setparams((1,2,48000,0,'NONE','none'));a.writeframes(bytes(96000))
        self.data=dict(input='n',director='d',method=o.MULTI,vertical=False,captions=[{'text':'弦振动了'}],frames=25,ms=1000,
                  shots=[dict(id='a',chapter=1,p=1,text='先拨弦',start=0,stop=510),
                         dict(id='b',chapter=2,p=2,text='弦振动了',start=510,stop=1000,depends=['a'])],
                  voice_sha=o.sha(p/'voice.wav'))
    def locked(self):
        o.save(self.p/'timeline.json',self.data)
        return o.clockbook(self.p)[1]
    def movie(self,n=25,size='192x108'):
        p=self.p/'silent.mp4'
        sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','testsrc2=s='+size+':r=25','-frames:v',str(n),'-c:v','libx264',str(p)],check=True)
        return p
    def test_memory(self):
        b=o.brief(self.data)
        self.assertEqual(['a'],b['groups'][1]['recall'])
        self.assertNotIn('layout',b['groups'][0]['thread'][0])
    def test_separation(self):
        self.data['method']='轻结构化信息卡'
        with self.assertRaises(ValueError):o.brief(self.data)
    def test_audio_changed(self):
        self.data['voice_sha']='old'
        with self.assertRaises(ValueError):self.locked()
    def test_direction(self):
        with self.assertRaises(ValueError):o.fits(self.movie(size='108x192'),self.locked())
    def test_stale_pixels(self):
        with self.assertRaises(ValueError):o.confirm({'clock':self.locked(),'pixels':'old'},o.clockbook(self.p)[1],self.movie(),None)
    def test_interior_drift(self):
        p=self.p/'drift.mp4'
        sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','testsrc2=s=192x108:r=25:d=1',
                '-vf',r'settb=1/1000,setpts=if(lt(N\,12)\,70*N\,840+10*(N-12))',
                '-fps_mode','passthrough','-enc_time_base','1/1000','-c:v','libx264','-bf','0',str(p)],check=True)
        with self.assertRaisesRegex(ValueError,'逐帧'):o.fits(p,self.locked())
    def test_short(self):
        with self.assertRaises(ValueError):o.fits(self.movie(24),self.locked())
    def test_missing_source(self):
        self.data['missing']=[{'purpose':'证据'}];self.locked()
        with self.assertRaisesRegex(ValueError,'证据'):o.finish(self.p,self.p/'x',self.p/'y',self.p/'z')
    def test_rejoin(self):
        p=self.p;lock=self.locked();v=self.movie()
        o.save(p/'art.json',dict(clock=lock,pixels=o.sha(v),foley=None,method='检查弦的振动',credit='自制测试信号',unfinished='只查同步',origin='host-original'))
        o.finish(p,v,p/'art.json',p/'new')
        self.assertTrue(o.read(p/'new/review.json')['review_required'])
        with self.assertRaises(FileExistsError):o.finish(p,v,p/'art.json',p/'new')
if __name__=='__main__':unittest.main()
