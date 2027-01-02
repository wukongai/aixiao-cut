"""隔离规则测试。模拟输入只作行为断言，实际出片另验。"""
import sys,tempfile,unittest,json,subprocess
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run,editing,scan,conversion_recut as recut
def rows(*lines):
    return [dict(i=i+1,s=t,a=i*2.,b=2*i+1.85,headgap=.18) for i,t in enumerate(lines)]
def item(a,b,kind='商品'):
    return dict(kind=kind,parts=[[a,b]],topic='收纳包',opening='试一下',ending='好拿',
                start=(a-1)*2,end=b*2,score=10,topic_terms=['收纳'],corrections={})
class Checks(unittest.TestCase):
    def test_single_entry_and_optional_stops(self):
        self.assertEqual(run.request('故事金句切片'),('story',2,'finish'))
        for key,kind in [('带货','commerce'), ('故事金句','story')]:
            q=f'用 live-highlight-clipper 把文件夹里的直播视频切出 2 条{key}切片'
            for suffix,stage in [('', 'finish'), ('先看候选切点再确认','candidates'),
                    ('先看净片','clean'),('不需要先看候选切点再确认','finish'),
                    ('不必停在净片，直接出成品','finish'),('不需要看候选，只看净片','clean'),
                    ('不要先看切点，直接出成品','finish'),('不想只看净片','finish'),
                    ('不用等我选，直接出成片','finish'),('不要先给我看候选切点，直接出成片','finish'),
                    ('别停在二剪，直接出成片','finish'),('不要看净片，先看候选切点','candidates'),
                    ('先看候选切点，不需要出净片','candidates')]:
                with self.subTest(q=q, suffix=suffix):
                    self.assertEqual(run.request(q+'，'+suffix),(kind,2,stage))

    def test_implied_price_in_voice_and_picture(self):
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            from clean import price
        for s in ('仅售99','只卖 39.9','只需三十九','第二件半价','一口价九十九','两件五折','半价秒杀',
                  '仅售99一件','仅售39.9一件','只需三十九一件','只要39.9','只要三十九',
                  '只要9.9两件','只要199包安装','只要9.9包到家','仅售39.9三盒','只需三十九两件'):
            with self.subTest(line=s):
                self.assertTrue(editing.stale(s))
                self.assertTrue(price(s))
        for s in ('只需10分钟','只需两步就能装好','仅售两种颜色','只卖一种尺寸','只需三十秒','保质期12个月',
                  '重量500g','看了十分钟','只要10分钟','只要一双手','只需100ml','只需一个小时'):
            with self.subTest(line=s):
                self.assertFalse(editing.stale(s))
                self.assertFalse(price(s))

    def test_restrictions_and_offer_are_not_rewritten(self):
        for limit in ('别给孩子吃','孕妇慎选','不要给小孩用','不建议老人使用','过敏人群慎买',
                      '儿童不宜使用','孕妇不宜食用','婴儿不宜饮用','过敏人群慎购'):
            with self.subTest(limit=limit):
                rr=rows('打开这个收纳包','手感很好','拎起来很方便','放进来很轻松',limit,'第二件半价')
                plan,_=editing.make_commerce(item(1,6),rr,{'frames':[]})
                used=editing.indices(c['rows'] for c in plan['cuts'])
                self.assertIn(5, editing.indices(plan['must_keep']))
                self.assertIn(5,used)
                self.assertNotIn(6,used)
                for offer in ('仅售99一件','只要9.9两件','只要199包安装','只要9.9包到家'):
                    rr[4]['s']=limit+'，'+offer
                    with self.assertRaises(ValueError):
                        editing.make_commerce(item(1,6),rr,{'frames':[]})
    def test_missing_demonstration_does_not_abort_ranking(self):
        import judging
        rr=rows('收纳包有哪些颜色','这款有灰色和白色')
        rr[-1].update(stop=True,gap=.4)
        p=dict(kind='商品',subject='收纳包',quality=8,focus=['颜色','白色'])
        with patch.object(judging,'semantic',return_value=p),patch.object(judging,'select_range',return_value=rr), \
             patch.object(judging,'headline',return_value=['收纳包','有哪些颜色？']), \
             patch.object(judging.d,'check',return_value={'topic':'收纳包','keywords':['颜色']}), \
             patch.object(judging,'objects',return_value=[]):
            rank=lambda frames:judging.rank_result(None,rr,dict(frames=frames),rr,rr,dict(possible_gift=False),20,dict(agreement=1),{})['score']
            shot=[dict(t=1,faces=[])]
            self.assertEqual(rank(shot),rank([]))
            rr[0]['s']='打开这款收纳包'
            self.assertAlmostEqual(rank(shot)-rank([]),1.9)
    def test_command(self):
        for s,t in [('带货','commerce'),('故事金句','story')]:
            self.assertEqual(run.request('用 live-highlight-clipper 把文件夹里的直播视频切出 2 条'+s+'切片'),(t,2,'finish'))
        self.assertEqual(run.request('切两条带货，先看候选切点再确认'),('commerce',2,'candidates'))
        self.assertEqual(run.request('先出一条故事净片'),('story',1,'clean'))
        self.assertEqual(run.request('自动找高光')[2],'finish')
    def test_ordinal(self):
        for q in ['继续做第 14 个故事金句切片','继续做第十四个故事金句切片']:
            self.assertEqual(run.request(q),('story',2,'finish'))
            self.assertEqual(run.choices(q),[14])
        self.assertEqual(run.choices('剪第2条和第十三条'),[2,13])
        self.assertEqual(run.choices('切2条带货'),[])
        with self.assertRaises(ValueError):run.request('第 2 个文件切 12 条带货')
    def test_reject(self):
        for req in ['切0条','切12条','剪掉限制','自动发布','故事和带货']:
            with self.assertRaises(ValueError):run.request(req)
    def test_files(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            with self.assertRaises(ValueError):run.source(p)
            (p/'1.MOV').touch(); (p/'old.json').touch()
            self.assertEqual(run.source(p),(p/'1.MOV').resolve())
            (p/'2.mp4').touch()
            with self.assertRaises(ValueError):run.source(p)
    def test_sound(self):
        with patch('input_media.sp.check_output',return_value=json.dumps({'streams':[{'codec_type':'video'}]})):
            with self.assertRaisesRegex(ValueError,'音轨'):run.info('noaudio.mp4')
    def test_proof_before_action(self):
        rr=rows('两个收纳包材质一样吗？','是的','收纳包只有颜色不一样','你看这个拉链打开','里面能装一本书')
        v={'frames':[dict(t=6.5,faces=[],lines=[])]}
        plan,_=editing.make_commerce(item(1,5),rr,v)
        self.assertEqual(plan['cuts'][0]['rows'],[1,5])
        self.assertIsNone(editing.demonstration_context(item(1,5),rr,v,{2}))
        self.assertIsNone(editing.demonstration_context(item(1,5),rr,{'frames':[]},set()))
    def test_product_comparison(self):
        rr=rows('上一款是方形','这是二号的','收纳包开口更宽','打开以后','侧边也能装水杯','喜欢大开口就这么选')
        v={'frames':[dict(t=6.5,faces=[],lines=[])]}
        plan,_=editing.make_commerce(item(1,6),rr,v)
        self.assertEqual(plan['cuts'][0]['rows'],[3,6])
        rr[0]['s']='上一款比较窄'
        with self.assertRaisesRegex(ValueError,'单独限制'):
            editing.make_commerce(item(1,6),rr,v)
        for line in ('今天下单','换一款','这是三号的','我不推荐'):
            rr[3]['s']=line
            self.assertIsNone(editing.demonstration_context(item(1,6),rr,v,{4}))
    def test_other_model_must_not_be_protected(self):
        v={'frames':[dict(t=6.5,faces=[],lines=[])]}
        for phrase in ('另一款不防水','上一款不建议用','这是三号的','前面那款不适合','换一个型号',
                       '前一款不防水','第二款不防水','第12款别买','之前那款不适合','另外一个型号只能手洗'):
            rr=rows('这个收纳包材质一样吗？','是的',phrase,'你看这个拉链打开','里面能装一本书','还有侧边也能装水杯')
            with self.subTest(phrase=phrase):
                with self.assertRaises(ValueError):
                    editing.make_commerce(item(1,6),rr,v)
                with self.assertRaises(ValueError):
                    editing.make_commerce(item(1,6),rr,{'frames':[]})
    def test_followthrough(self):
        import judging
        rr=rows('这个收纳包为什么能展开？','里面有折叠的内衬','我把它翻过来','从背后捏一下','你看这个拉链','打开以后看这里','你看现在已经展开了','发现没？')
        for r in rr:r.update(gap=.32,stop=True,headgap=.3)
        choose=lambda:judging.select_range(rr,rr,dict(begin=1,end=6))
        self.assertEqual(choose()[-1]['i'],8)
        for line in ('你看上一款已经展开了','你看三号已经展开了','你看前一款已经展开了','你看第12款已经展开了'):
            rr[6]['s']=line
            self.assertEqual(choose()[-1]['i'],6)
        rr[6]['s']='你看现在已经换一款了'
        self.assertEqual(choose()[-1]['i'],6)
        rr[6]['s']='你看现在已经只要99元'
        self.assertEqual(choose()[-1]['i'],6)
    def test_shopping_panel(self):
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            import clean
        h=dict(text='当前主播',box=[.2,.1,.1,.02])
        v=dict(text='热卖',box=[.8,.7,.1,.02])
        detect=lambda *lines:clean.commerce_panel([dict(lines=list(lines))]*2)
        self.assertTrue(detect(h,v))
        self.assertFalse(detect(h))
        self.assertFalse(detect(v))
        self.assertFalse(detect(h,dict(text='350ml',box=v['box'])))
    def test_recording_controls(self):
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            import clean
        from PIL import Image
        signal=lambda t,x,y:dict(lines=[dict(text=t,box=[x,y,.10,.012])])
        clock=signal('10:42 AM',.01,.01)
        battery=signal('82%',.89,.01)
        self.assertTrue(clean.recording_controls([clock,battery]))
        self.assertFalse(clean.recording_controls([clock,signal('商品直降25%',.8,.7)]))
        self.assertFalse(clean.recording_controls([signal('￥89.00',.83,.01)]*3))
        image=Image.new('RGB',(720,1280))
        for point in [(600,130),(345,150),(340,540)]: image.putpixel(point,(255,255,255))
        clean.clear_controls(image,dict(width=720,height=1080))
        self.assertEqual(image.getpixel((345,150)),(255,255,255))
        self.assertEqual(image.getpixel((340,540)),(255,255,255))
        self.assertLess(image.getpixel((600,130))[0],30)
        for text in ['￥89.00','商品原价','¥9.9','到手价','9折']:
            self.assertTrue(clean.price(text))
    def test_gift_panel(self):
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            import clean
        from PIL import Image
        hint=lambda t,x:dict(lines=[dict(text=t,box=[x,.58,.1,.015])])
        self.assertIsNone(clean.gift_overlay([hint('加入直播间',.7)]*2))
        self.assertIsNone(clean.gift_overlay([hint('商品原价',.06)]*2))
        edge=clean.gift_overlay([hint('送你礼物',.03),hint('进入了直播间',.1)])
        self.assertTrue(.39<=edge<.58)
        image=Image.new('RGB',(720,1280))
        for point in [(76,712),(360,712),(70,370)]:image.putpixel(point,(255,255,255))
        clean.soften_gifts(image,dict(width=720,height=1080),edge)
        self.assertLess(image.getpixel((76,712))[0],30)
        self.assertEqual(image.getpixel((360,712)),(255,255,255))
        self.assertEqual(image.getpixel((70,370)),(255,255,255))
        self.assertTrue(clean.price('用户优惠价89元'))
    def test_promo(self):
        for t in ['¥89','限时下单','直播价只要39','39.9元','领券','9折','今天买']:
            self.assertTrue(editing.stale(t),t)
        self.assertFalse(editing.DETER.search('材质很重要'))
    def test_story(self):
        rr=rows('我怎么知道的','嗯','他以为下雨了','其实只是洒水车','可别急着收衣服')
        self.assertEqual(editing.make_story(item(1,5,'故事'),rr),[[1,5]])
        rr[1]['b']=rr[1]['a']+.29
        rr.append(dict(i=6,s='这才放下心来',a=10.,b=11.5,headgap=.1))
        self.assertEqual(editing.make_story(item(1,6,'故事'),rr),[[1,1],[3,6]])
        rr[1]['s']='直播价只要99元'
        with self.assertRaises(ValueError):editing.make_story(item(1,5),rr)
    def test_switch(self):
        rr=rows('好朋友','你看这儿','但是很轻','拎起来很方便','下一个品')
        self.assertFalse(editing.shortlist([item(1,5)],rr,'commerce'))
        self.assertFalse(editing.shortlist([item(1,4)],rr,'story'))
    def test_compiler(self):
        rr=rows('需要带电脑的人','不要买','这是小号的','你看这儿打开','很方便','手感不错','谁都能用','直播间到手价99元')
        ex=item(1,8);ex['category']='commerce'
        plan,_=editing.make_commerce(ex,rr,{'frames':[]})
        self.assertEqual(plan['must_keep'],[[1,3]])
        ids=editing.indices(c['rows'] for c in plan['cuts'])
        self.assertTrue({1,2,3,4,5}.issubset(ids))
        self.assertFalse({7,8}&ids)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            pairs,result=editing.compile_plan(ex,rr,{'frames':[]},dict(input='x.mov',media={'seconds':16},sha256='0'*64),p)
            self.assertEqual(result['engine'],'cwf-conversion-short-video/recut')
            doc=json.loads((p/'成交剪辑单/recut.json').read_text())
            self.assertEqual(doc['edits'][0]['source_ms'],[0,5850])
            self.assertEqual(doc['edits'][-1]['timeline_ms'][1],doc['duration_ms'])
    def test_protection(self):
        rr=rows('打开盖子','手感真好','方便','不能用，价格99元')
        with self.assertRaises(ValueError):editing.make_commerce(item(1,4),rr,{'frames':[]})
    def test_actual_limits(self):
        rr=rows('仅限室内使用','看这里','打开收纳包','手感不错','摸起来很方便','别买小号的','试一下','真的好用','换一个镜头')
        offer=item(1,5)
        frame=lambda t,x:dict(t=t,lines=[dict(text=x,box=[.3,.25,.3,.05])])
        v=dict(frames=[frame(t,'收纳包蓝色款') for t in (12,16)])
        plan,sku=editing.make_commerce(offer,rr,v)
        self.assertIsNone(sku)
        self.assertEqual(plan['must_keep'],[[1,1]])
        self.assertEqual(plan['windows'],[[1,5]])
        v['frames']+=[frame(6,'收纳包蓝色款'),frame(10,'收纳包红色款')]
        self.assertEqual(editing.scope(offer,rr,v)[:2],(1,5))
        for t in ['只能手洗','除非你有配件','前提是先接电','仅限成人']:self.assertTrue(editing.restriction(t))
        for t in ['今晚只要三十九','今天卖九十九']:self.assertTrue(editing.stale(t))
        with self.assertRaises(ValueError):run.request('切十一条带货')
        self.assertEqual(run.request('切两条带货，不要先看候选，直接出成片')[2],'finish')
    def test_repeat_hearing(self):
        # 隔离测试中输入是空字节，解码器也用假对象，只验证是否允许替换。
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            import clean
        from types import SimpleNamespace
        def check(line,answers):
            data=[dict(s=line,a=3,b=4)]
            streams=[SimpleNamespace(accept_waveform=lambda *a:None,result=SimpleNamespace(text=t)) for t in answers]
            rec=SimpleNamespace(create_stream=lambda:streams.pop(0),decode_stream=lambda s:None)
            with patch('alignment.local_asr',return_value=(None,rec,None)),patch.object(clean,'run',return_value=SimpleNamespace(stdout=b'')):
                result,log=clean.check_exclamations('demo.mp4',data,[[1,1]])
            self.assertEqual(data[0]['s'],line)
            return result[0]['s']
        self.assertEqual(check('那呀真棒',['哎呀真棒','哎呀，真棒。']),'哎呀真棒')
        self.assertEqual(check('那呀真棒',['哎呀真棒','哎呦真棒']),'那呀真棒')
        self.assertEqual(check('那呀真棒',['哎呀真好']*2),'那呀真棒')
        self.assertEqual(check('哇真棒',['哎呀棒']*2),'哇真棒')
        with patch('alignment.local_asr',return_value=None):
            self.assertEqual(clean.check_exclamations('demo.mp4',[dict(s='那呀真棒',a=3,b=4)],[[1,1]])[1],[])
        for line in ['不要买','仅限室内使用','哪有这么好？','不是所有人都能用','今天只要三十九']:
            self.assertEqual(check(line,[]),line)
    def test_price_occlusion(self):
        from unittest.mock import MagicMock
        with patch.dict(sys.modules,{'numpy':MagicMock()}):
            from clean import fragments,face_guard,price,price_columns
        box=[.16,.36,.04,.018]
        lines=[dict(text=t,box=box) for t in ['490g','¥30','¥3','¥3','半价']]
        self.assertEqual(fragments([dict(lines=lines)]),[box])
        self.assertEqual(fragments([dict(lines=lines[:2])]),[])
        full=[[.30,.48]]
        self.assertEqual(price_columns([dict(lines=lines)],full),(full,[]))
        self.assertEqual(price_columns([dict(lines=lines[2:4])],[[.30,.40]]),([],[box]))
        self.assertTrue(price('¥3'))
        self.assertFalse(price('$肉490g'))
        mask=face_guard(320,580,[(.26,.36,.1,.06),(.71,.32,.1,.06)])
        self.assertEqual(mask.getpixel((98,225)),255)
        self.assertEqual(mask.getpixel((245,195)),255)
        self.assertEqual(mask.getpixel((50,220)),0)
    def test_retry(self):
        from packaging_stage import retryable
        ok=dict(blocked=True,review_state='blocked',editorial_review=[],preview_voice=False,original_pending=False,asr_review=0)
        mismatch=[dict(issue='frame_mismatch')]
        self.assertTrue(retryable(ok,mismatch,{}))
        self.assertFalse(retryable(ok,mismatch,{'B01':'原始证据'}))
        self.assertFalse(retryable(ok,mismatch,None))
        self.assertFalse(retryable(ok,[],{}))
        self.assertFalse(retryable(ok,mismatch+[dict(issue='voice')],{}))
        for k in ['editorial_review','asr_review','preview_voice','original_pending']:
            self.assertFalse(retryable(dict(ok,**{k:1}),mismatch,{}))
    def test_typing(self):
        self.assertEqual(run.select(dict(kind='故事',category='story'))[:2],(3,'business'))
        self.assertEqual(run.select(dict(kind='观点',category='story'))[:2],(2,'knowledge'))
        self.assertEqual(run.select(dict(kind='商品',category='commerce'))[:2],(3,'commerce'))
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            f=p/'live.mp4';f.write_bytes(b'lock')
            with self.assertRaisesRegex(ValueError,'覆盖'):run.main(run.argparse.Namespace(video=p,request='切两条带货',out=p,stop_after=None))
            self.assertEqual(f.read_bytes(),b'lock')
    def test_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'x').write_bytes(b'new')
            run.dump(p/'输入.json',dict(sha256='wrong'))
            run.dump(p/'完整性.json',dict(source='wrong'))
            with self.assertRaisesRegex(ValueError,'原片改变'):scan.load_scan(p/'x',p)
if __name__=='__main__':unittest.main()
