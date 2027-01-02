import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from visual import *
import series_scope,identity,budget,director,rhythm
class Story(unittest.TestCase):
    def test_action(self):
        for s in ['先分享文档给客户，接着修改权限，最后复制链接。','给同事分享文档。修改权限。复制链接。']:
            self.assertEqual([e['label'] for e in extract(s)],['分享文档','修改权限','复制链接'])
        self.assertFalse(extract('不能复制原件，不要修改上限，并没有拆除围栏。'))
    def test_trend(self):
        base='第一天销量十件，第二天销量二十件，第三天没有记录，第四天销量三十件。'
        for text in (base,base.replace('第三','\n第三'),base.replace('，','。'),base.replace('，','\n'),base.replace('没有记录','未测量'),base.replace('，','')):
            doc=director.decide(text);figures=rhythm.semantic(doc)['figures']
            x=next(v for v in figures.values() if v['kind']=='trend')
            self.assertEqual([(m['tick'],m['value']) for m in x['readings']],[(1,10),(2,20),(4,30)])
        self.assertIsNone(series_scope.series(base.replace('二十件','二十米')))
        self.assertIsNone(series_scope.series(base.replace('二十件','不是二十件')))
    def test_safe(self):
        self.assertFalse(covers(STORY,['talk']));self.assertFalse(covers(MULTI,['talk','keyline']))
        self.assertFalse(covers(CARD,['talk']));self.assertTrue(covers(CARD,['card']))
        self.assertGreater(budget.calc(dict(graphic='share',show=[0,600,1200]),{})['complete'],1800)
    def test_handoff(self):
        doc=[dict(id=str(i),chapter=1,text=s) for i,s in enumerate(['先把圆环拆开。','再把圆环组装起来。'])]
        b=plan(doc,MULTI)
        self.assertEqual(b[1]['handoff'],'0')
        self.assertEqual(b[1]['events'][0]['from_state'],'apart')
    def test_style(self):
        with tempfile.TemporaryDirectory() as root:
            p=identity.parse('宋体，字号60，冷色，字幕距底24%，实色卡片，人物左侧，动效慢一点，空镜比例40%，关闭音效')
            self.assertEqual(len(p),9)
            f=Path(root)/'p.json';identity.store(p,f)
            self.assertEqual(identity.load(f),p)
            with self.assertRaises(FileExistsError):identity.store(p,f)
            with self.assertRaises(ValueError):identity.checked({'movie':'artifact'})
            self.assertLessEqual(identity.layout({'vertical':True},p)['floor'],1460)
if __name__=='__main__':unittest.main()
