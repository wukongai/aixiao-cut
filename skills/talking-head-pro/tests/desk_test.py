"""Fresh cross-topic tests. No connection to a video factory or local user media."""
import io,json,copy,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from brief_route import route
from production import CARD,MULTI,STORY
from source import edit,read,sha
from director import decide
from visual import plan
from speech_clock import positions,retries
from argument import match
from meaning import validate
from desk import resolve
import identity

class Door(unittest.TestCase):
    def test_names(self):
        for t in (MULTI,CARD,STORY):
            req='用 talking-head-pro，制作类型选'+t+'，做一条 9:16 的口播'
            self.assertEqual(route(req+'：正文中提到另两类'+MULTI+CARD)['production_type'],t)
            self.assertTrue(route(req+'：正文')['vertical'])
    def test_conflict(self):
        for s in ('用 talking-head-pro',CARD+MULTI,'用 '+STORY+' 直接发布','用 '+CARD+' 浅白风和带货风'):
            self.assertEqual(route(s)['status'],'needs_input')
    def test_scope(self):
        self.assertFalse(route('做个图文课件：'+MULTI))
        self.assertFalse(route('只审片，真人口播包装'))
        self.assertEqual(route(STORY+'，先看开拍单')['stage'],'direct')
    def test_file(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'a.mov').touch()
            self.assertEqual(resolve(p).name,'a.mov')
            (p/'b.mp4').touch()
            with self.assertRaises(ValueError):resolve(p)
    def test_resume(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'production.json').write_text(json.dumps(dict(kind=MULTI)));(p/'input.json').write_text('{}')
            self.assertEqual(route('把 B0003 字幕放大',p)['stage'],'revise')
            self.assertGreater(identity.parse('字幕放大')['size'],identity.parse('字幕缩小')['size'])
            self.assertEqual(route(MULTI+'，转化强调')['look'],'commerce')
    def test_independent(self):
        from longfilm import execute
        from project import stage
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'talk.txt';src.write_text('为什么水中的月亮会跟着我们走？')
            (root/'library.json').write_text('[]')
            f=root/'profile.json';f.write_text(json.dumps(dict(library='library.json',video_factory='no-such-director')))
            self.assertNotIn('video_factory',stage(f,root/'assets',False,False))
            execute(src,f,root/'out',root/'work',adaptive=True)
            self.assertEqual(read(root/'out/receipt.json')['inputs'],['text'])
            self.assertFalse((root/'out/factory-direction.json').exists())
    def test_qualified_neighbour(self):
        from qualification import holds
        for br in ('','\n'):
            d=decide('假如只剩一张纸，应该怎么做？'+br+'把标签放进纸袋。接下来，如果你的工具没电了，你会怎么办？')
            held=holds(d['beats'])
            self.assertTrue(any('放进' in r['text'] and i not in held for i,r in enumerate(d['beats'])))
            self.assertTrue(all(i in held for i,r in enumerate(d['beats']) if '假如' in r['text'] or '如果' in r['text']))
    def test_scene_constraints(self):
        from editorial import fit
        for text,title,conflict,keyword in [('深夜的街灯','street at night','street by daylight','街灯'),
            ('屋内的地毯','carpet indoors','carpet outside','地毯'),('港口的全景','panorama aerial','macro detail','港口')]:
            self.assertTrue(fit(text,dict(topic='test',title=title,keywords=[keyword])))
            self.assertIsNone(fit(text,dict(topic='test',title=conflict,keywords=[keyword])))
    def test_competing_settings(self):
        from editorial import fit
        for text,title,wrong,word in [('白天去听讲座，夜里看电影。','lecture by daylight','lecture at night','讲座'),
                                      ('室内拍木雕，户外画素描。','sculpture inside indoors','sculpture outdoors','木雕')]:
            self.assertTrue(fit(text,dict(topic='test',title=title,keywords=[word])))
            self.assertIsNone(fit(text,dict(topic='test',title=wrong,keywords=[word])))
    def test_source_mismatch(self):
        from editorial import fit
        rejected=dict(topic='weather',title='ripples on a lake',keywords=['下雨','雨滴'])
        self.assertIsNone(fit('下雨时坐在窗边。雨滴沿着玻璃滑落。',rejected))
    def test_parallel(self):
        from argument import parallel
        for t in ('铅笔适合起稿，毛笔适合描边。','舞台属于演员，镜头属于观众。'):
            self.assertEqual(parallel(t)[0],'contrast')
            self.assertEqual(plan(decide(t)['beats'],MULTI)[0]['relation'],'contrast')
        self.assertIsNone(parallel('这些零件适合拆卸，其他零件不适合拆卸。'))
    def test_pair(self):
        d=decide('春天的树干粗糙，树叶却很柔软。')
        row=dict(aim='分清触觉',gain='对照手感',events={'contrast':['树干粗糙','树叶却很柔软']},cue=d['beats'][0]['id'])
        def run():return validate(d,dict(input=d['script_hash'],rows=[row]))
        g=plan(d['beats'],MULTI,run())[0]
        self.assertEqual(g['relation'],'contrast');self.assertEqual(g['reader'],'host')
        row['events']['contrast'].reverse()
        with self.assertRaises(ValueError):run()
        row['events']['contrast']=['树干粗糙','硬纸']
        with self.assertRaises(ValueError):run()
    def test_plain_hold(self):
        import budget
        a=dict(id='A',chapter=1,start=0,stop=3000,end_frame=75,graphic='card',show=[2740],words=['打好绳结'],intent={})
        b=dict(id='B',chapter=1,start=3000,stop=6000,end_frame=150,graphic='talk',show=[],words=[],intent={},closing=True,focus_time=3000,feeling='收束')
        d=dict(method=CARD,frames=150,shots=[a,b]);budget.prepare(d)
        self.assertGreater(a['lend'],0);self.assertEqual(a['reading']['short'],0);self.assertEqual(a['stop'],3000)
        b['ask']=True;budget.prepare(d);self.assertFalse(a.get('lend'))
    def test_clause(self):
        from reader import accepted
        v=dict(operation='carry',verb='移到',object='布景',target='远处')
        self.assertTrue(accepted('先把布景移到远处。',v))
        for sep in '，。\n；,!?':
            self.assertFalse(accepted('先把布景移到前方'+sep+'远处保留原貌。',v))
        self.assertFalse(accepted('把布景移到远处的远处。',v))
    def test_appearance(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'prefs.json';prefs=identity.parse('浅白，黑体，字幕字号64，字幕留底22%，空镜占比35%，右侧，轻音效')
            identity.store(prefs,p);updated=identity.parse('字幕上移',identity.load(p))
            self.assertGreater(updated['bottom'],prefs['bottom']);self.assertEqual(identity.load(p),prefs)
            self.assertEqual(identity.load(p)['fx'],'轻')
    def test_clock(self):
        sample=dict(text='灯亮',start=0,end=1700,src=[1000,2700],words=[dict(text='灯',start=1070,end=1230),dict(text='亮',start=1480,end=1730)])
        self.assertEqual(positions(sample),([70,480],'word'))
        sample['words'][1]['end']=173
        self.assertEqual(positions(sample),([0,850],'estimate'))
    def test_take(self):
        def trial(name):return [dict(id=str(i),start=i*2000,end=i*2000+1000,unverified=True,text=t,words=[dict(p=.965)]) for i,t in enumerate(['我觉得'+name,name,'我觉得'+name])]
        s=trial('两种手法都非常自然')
        self.assertEqual(set(retries(s)),{'0','1'})
        self.assertFalse(retries(trial('可以不检查这份样本')))
        self.assertFalse(retries(trial('这样只需要100秒')))
        s[0]['protect']=True;self.assertFalse(retries(s))
    def test_argument(self):
        for txt in ['以前只能现场排队，现在可以线上预约。','以前只能现场排队\n现在可以线上预约']:
            self.assertEqual(match(txt),('switch',['只能现场排队','可以线上预约']))
        self.assertIsNone(match('如果以前只能现场排队，现在可以线上预约吗？'))
        self.assertIsNone(match('有人说因为窗户太高，所以风就大。'))
    def test_reading(self):
        d=decide('装订师傅把书页压平。')
        step=dict(operation='change',verb='压平',object='书页',target='')
        payload=dict(input=d['script_hash'],rows=[dict(cue=d['beats'][0]['id'],aim='弄清书页形态',gain='看纸张状态改变',events=[step])])
        self.assertEqual(plan(d['beats'],MULTI,validate(d,payload))[0]['events'][0]['verb'],'压平')
        for field,value in [('verb','删除'),('object','虚构部件'),('time',200)]:
            x=copy.deepcopy(payload);x['rows'][0]['events'][0][field]=value
            with self.assertRaises(ValueError):validate(d,x)
        with self.assertRaises(ValueError):validate(decide('换篇稿子。'),payload)
    def test_negative(self):
        d=decide('不要把信封塞进缝隙。')
        step=dict(operation='insert',verb='塞进',object='信封',target='缝隙')
        payload=dict(input=d['script_hash'],rows=[dict(cue=d['beats'][0]['id'],aim='测试',gain='验证',events=[step])])
        with self.assertRaises(ValueError):validate(d,payload)
    def test_graphics(self):
        import numpy as np
        from argument import render
        from transformation import paint
        for shape in [(505,848,3),(694,1250,3)]:
            cfg=dict(reading=dict(pace=1.),start=0,intent=dict(relation='cause',events=[
              dict(object='缺少光线',label='缺少光线',role='原因',begin_ms=90),dict(object='植物长得缓慢',label='植物长得缓慢',role='结果',begin_ms=870)]))
            colors=((211,201,102),(254,250,244),(184,170,142),(45,34,21))
            before=np.full(shape,colors[-1],np.uint8);after=before.copy()
            render(before,cfg,430,*colors);render(after,cfg,1520,*colors)
            self.assertGreater(np.mean(before!=after),.025)
            ev=dict(begin_ms=290,reveal_ms=990,object='纸浆',verb='转化为',target='可重复利用的纸张')
            paint(before,cfg,110,ev,*colors);paint(after,cfg,1680,ev,*colors)
            self.assertGreater(np.mean(before!=after),.025)
class Levels(unittest.TestCase):
    def test_routes(self):
        for n,s in enumerate(('只剪气口','姜多拉风格','温义飞模式','岛主醒醒模式'),1):
            for req in ('用 talking-head-pro，'+s,'用 talking-head-pro 按第'+str(n)+'档剪辑：第四档。'):
                self.assertEqual(route(req)['level'],n)
        self.assertEqual(route('用 talking-head-pro 类型1')['level'],2)
        self.assertEqual(route('用 talking-head-pro 第2档')['look'],'graphite')
        self.assertEqual(route('用 talking-head-pro 第1档，删重说')['status'],'needs_input')
        self.assertEqual(route('用 talking-head-pro 第2档和第三档')['status'],'needs_input')
        self.assertEqual(route('用 talking-head-pro 第三档 第1镜放大')['level'],3)
    def test_scope(self):
        self.assertEqual(route('用 talking-head-pro，把小林的访谈剪成第二档')['level'],2)
        self.assertEqual(route('只剪气口，不要加字幕')['level'],1)
        self.assertEqual(route('只剪气口，不删重说')['level'],1)
        from explain import transfer,order
        self.assertIsNone(transfer('她们把种子交给他们。'))
        self.assertEqual(transfer('组长把样本交给了同事。')[-1]['label'],'同事')
        self.assertEqual(transfer('医生把标本交给护士保管。')[-1]['label'],'护士')
        for v in ('四十张','五十台'):
            rows=[dict(id=str(i),chapter=1,text=q) for i,q in enumerate(('甲组收到三十张，乙组收到二十张。','两项合计'+v+'。'))]
            book=[{},{}];order(rows,book)
            self.assertTrue(book[1].get('hold'))
    def test_silence(self):
        from aircut import analyse
        x=[-64]*80+[-13]*55+[-61]*46+[-16]*45+[-66]*50
        cuts,_=analyse(x,len(x)*20)
        self.assertEqual(len(cuts),1)
        self.assertTrue(2700<cuts[0][0]<cuts[0][1]<3620)
        self.assertFalse(analyse([-26]*300,6000)[0])
        from relisten import agree
        self.assertTrue(agree('黄色文件夹里放的是书签','黄色文件夹里放','黄色文件夹里放的是书签'))
        self.assertFalse(agree('我们没有把它交给楼下的门卫','我们没有把它交','我们没有把它交给楼下的门卫'))
    def test_shelf(self):
        from project import stage
        from source import save
        with tempfile.TemporaryDirectory() as x:
            base=Path(x);lib=base/'library';lib.mkdir();m=base/'shelf/motion';m.mkdir(parents=True)
            save(base/'profile.json',dict(library='library/approved.json'))
            art=m/'c.mp4';art.write_bytes(b'sample')
            item=dict(id='demo',approved=True,rights='own',source='local',kind='video',file=art.name,sha256=sha(art),keywords=['旋转'])
            save(m/'approved.json',[item])
            stage(base/'profile.json',base/'a',False,True,m.parent)
            self.assertTrue(read(base/'a/approved.json')[0]['generated'])
            art.write_bytes(b'changed')
            with self.assertRaises(ValueError):stage(base/'profile.json',base/'b',False,True,m.parent)
    def test_actor_pack(self):
        from illustration import check_actor,phrases
        from source import save
        with tempfile.TemporaryDirectory() as x:
            root=Path(x);art=root/'actor.png';art.write_bytes(b'sample')
            save(root/'actor.json',dict(approved=True,source='owner',rights='owned',speech='system-preview',mouth=[.4,.3,.12],sha256=sha(art)))
            self.assertTrue(check_actor(root))
            art.write_bytes(b'changed')
            with self.assertRaises(ValueError):check_actor(root)
        self.assertEqual(len(phrases('晚安。\n早上好！')),2)
        with self.assertRaises(ValueError):phrases('[[x]]')
    def test_reading_pause(self):
        from illustration import breathe
        from unittest.mock import patch
        import numpy as np
        chars=[0,160,400];track=np.arange(19200,dtype=np.int16)
        receipts=[dict(start=0,stop=120,offset=0),dict(start=160,stop=340,offset=1)]
        with self.assertRaises(ValueError):breathe({'recording':True},chars,track,receipts)
        with patch('clockbook.bind',return_value={'shots':[dict(end=1,reading={'short':320},text='好。')]}),patch('budget.prepare'):
            out=breathe({'illustration':{'voice':'system'}},chars,track,receipts)
            self.assertEqual(chars,[0,560,800])
            self.assertTrue(np.array_equal(out[560*48:],track[160*48:]))
            self.assertTrue(np.array_equal(out[:160*48],track[:160*48]))
            self.assertEqual(receipts[-1]['start'],560)
    def test_reason(self):
        from explain import transfer,order,value,pair
        self.assertEqual([a['label'] for a in transfer('制作人把样稿寄给编辑。')],['制作人','样稿','编辑'])
        self.assertIsNone(transfer('不要把样稿寄给编辑。'))
        self.assertIsNone(transfer('如果制作人把样稿寄给编辑呢？'))
        self.assertEqual(value('百分之七点四五'),(7.45,'%'))
        self.assertEqual(value('四亿三千万台'),(4.3,'亿台'))
        self.assertEqual(pair('一件是效率，另一件是准确性。')[1]['label'],'准确性')
        rows=[dict(id=str(i),chapter=2,text=s) for i,s in enumerate(('北京工厂生产六万台，宁波工厂生产四万台。','两边加起来，正好是十万台。'))]
        book=[{},{}];order(rows,book)
        self.assertEqual(book[1]['diagram']['kind'],'sum')
        for other in ['十万件','十二万台','大约十万台']:
            rows[1]['text']='两边加起来是'+other
            book=[{},{}];order(rows,book)
            self.assertNotEqual(book[1].get('diagram',{}).get('kind'),'sum')
if __name__=='__main__':unittest.main()
