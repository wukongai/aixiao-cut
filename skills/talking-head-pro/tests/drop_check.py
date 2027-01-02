"""No profile, personal default, explicit overrides and real unequal media tails."""
import json,sys,tempfile,unittest,subprocess as sp
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from brief_route import installed_route,NAME
from episode import render_source
from source import probe

class Local(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        fake=patch.object(Path,'home',return_value=self.root);fake.start();self.addCleanup(fake.stop)
        self.pref=self.root/'.config/aixiao-cut/talking-head-default.json'
        self.pref.parent.mkdir(parents=True)
    def test_default_is_personal(self):
        self.assertEqual(installed_route(NAME)['status'],'needs_input')
        for content in ['{','{}','{"level":2}','{"level":3,"script":"x"}']:
            self.pref.write_text(content)
            self.assertEqual(installed_route(NAME)['status'],'needs_input')
        self.pref.write_text('{"level":3}')
        self.assertTrue(installed_route(NAME)['defaulted'])
        for txt in ['只剪气口','灰色模板','岛主醒醒','直接发布']:
            plan=installed_route('用 talking-head-pro：'+txt)
            self.assertEqual((plan['level'],plan['manuscript']),(3,txt))
        self.assertEqual(installed_route('用 talking-head-pro 只看方案')['stage'],'direct')
        self.assertEqual(installed_route('把这段口播稿做成视频')['level'],3)
        self.assertEqual(installed_route('口播原片 竖版')['vertical'],True)
    def test_precedence(self):
        self.pref.write_text('{"level":3}')
        for n in range(1,5):self.assertEqual(installed_route(NAME+' 第%d档'%n)['level'],n)
        for txt in ['第1档和第4档','类型4','只加字幕','直接发布','不做视频','安装','不要多轨','第5档','第12档','不用第二档','别做第四档','不要高级包装','第十一档','档位12','不要用小Lin说']:
            self.assertEqual(installed_route(NAME+' '+txt)['status'],'needs_input')
        self.assertIsNone(installed_route('只审片，口播原片'))
        self.assertIsNone(installed_route('写一篇口播稿'))
        (self.root/'production.json').write_text(json.dumps({'kind':'文艺口播空镜'}))
        (self.root/'input.json').write_text('{}')
        self.assertEqual(installed_route('修改第二镜',self.root)['level'],4)
    def test_no_stream_duration(self):
        for k,ad in enumerate([1.76,1.0]):
            dest=self.root/str(k);dest.mkdir()
            movie=dest/'variable.mkv'
            sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i','color=size=160x240:r=25:d=2',
                    '-f','lavfi','-i',f'anullsrc=r=48000:cl=mono:d={ad}',
                    '-c:v','libx264','-c:a','pcm_s16le',str(movie)],check=True)
            e={'keep':[[0,2000,0,2000]],'duration':2000}
            if k:
                with self.assertRaises(ValueError):render_source(movie,e,dest)
            else:
                n,v=render_source(movie,e,dest)
                self.assertEqual(n,50)
                self.assertLessEqual(abs(v['tails']['audio_tail_ms']-240),2)
    def test_form_is_not_a_prerequisite_for_original_art(self):
        from desk import creative_gate
        for level,lib in ((2,False),(4,False),(3,True),(3,False)):
            flag='未兑现制作类型 · 实测'
            if level==3 and not lib:self.assertEqual(creative_gate([flag],[],level,lib,False),[flag])
            else:
                with self.assertRaises(ValueError):creative_gate([flag],[],level,lib,False)
            with self.assertRaises(ValueError):creative_gate([flag],[{'purpose':'证据'}],level,lib,True)
            self.assertEqual(creative_gate([],[],level,lib,False),[])
    def test_media(self):
        for k,(vd,ad,delay) in enumerate([(1.0,1.0,0.28),(1.32,1,0),(1.2,1.2,0),(1,2,0)]):
            dest=self.root/str(k);dest.mkdir()
            movie=dest/'input.mp4'
            sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i',f'color=size=160x240:r=30:d={vd}',
                    '-itsoffset',str(delay),'-f','lavfi','-i',f'anullsrc=r=48000:cl=mono:d={ad}',
                    '-c:v','libx264','-c:a','aac',str(movie)],check=True)
            t=probe(movie)['ms'];e={'keep':[[0,280,0,280],[380,t,280,t-100]],'duration':t-100}
            if k==3:
                with self.assertRaises(ValueError):render_source(movie,e,dest)
                continue
            n,v=render_source(movie,e,dest)
            self.assertEqual(n,(t-100+39)//40)
            self.assertEqual(int(v['nb_frames']),n)
            self.assertEqual(probe(dest/'voice.wav')['ms'],40*n)
            if k<2:self.assertGreater(v['tails'][('video','audio')[k]+'_tail_ms'],180)

if __name__=='__main__':unittest.main()
