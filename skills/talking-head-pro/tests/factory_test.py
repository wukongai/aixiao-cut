"""Exercise handoff on new synthetic sentences, with no private dependencies or network."""
import json,sys,tempfile,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from factory_sync import direct,decode,intake,project_back,steer
from source import save,read,sha
import visual,director,budget,voice_direction,rhythm,sequence,assembly,identity
class Integration(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.home=Path(self.folder.name);self.out=self.home/'output';self.out.mkdir()
        self.source=self.home/'source.json'
        self.b=dict(schema_version='video-brief/v1',brief_id='text001',title='修书',source='raw',
            script=[dict(id='a',text='为什么要先检查书脊？'),dict(id='b',text='先把封面拆开，再把书页取出。')],
            storyboard=[dict(shot=6,script_ids=['a'],intent='提问'),dict(shot=8,script_ids=['b'],intent='操作')])
    def tearDown(self):self.folder.cleanup()
    def test_original(self):
        save(self.source,self.b)
        t=intake(self.home,self.source,'direct').read_text()
        guide=direct(t,self.out,None,visual.MULTI,True)
        self.assertEqual(guide['authority'],'video-director')
        self.assertEqual(direct(t,self.out,None,visual.MULTI,True),guide)
        d=director.decide(t,guide);seq=rhythm.arrange(d,sequence.sequence(d,[]),[])
        steer(seq,guide)
        self.assertEqual([r['guide']['shot'] for r in seq['shots']],[6,8])
        with self.assertRaises(ValueError):direct(t+'换稿',self.out,None,visual.MULTI,True)
    def test_no_replace(self):
        self.b['assets_ref']={'audio':'relative.wav'};save(self.source,self.b)
        with self.assertRaises(ValueError):intake(self.home,self.source,'film')
    def test_ambiguous(self):
        self.b['storyboard'][1]['script_ids']=['a'];save(self.source,self.b)
        with self.assertRaises(ValueError):decode(self.source)
    def test_sound(self):
        (self.home/'p').mkdir()
        raw='先打开瓶盖，注意气泡。'
        r=dict(name='p',text=raw,start=0)
        beat=dict(energy=4,stress_words=['气泡'],text_excerpt=raw,pace='brisk',dramatic_function='turn')
        plan=self.home/'p/reading-plan.json'
        save(plan,dict(segments=[dict(raw_text=raw,director=dict(beats=[beat]))]))
        chars=[i*300 for i in range(10)];score=voice_direction.score(self.home,[r],chars)
        row=dict(start=0,stop=2400,first_frame=0,end_frame=60)
        seq=dict(reading_plan=score,power=[0]*50+[.81]*10)
        p=voice_direction.conduct(seq,row,{'drive':.5})
        self.assertGreater(p['drive'],.5);self.assertEqual(p['stress_frame'],53)
        self.assertGreaterEqual(p['stress_frame']*40,chars[director.norm(raw).index('气泡')])
        r['plan_hash']='0'*64
        with self.assertRaises(ValueError):voice_direction.score(self.home,[r],chars)
    def test_dynamic(self):
        d=dict(method=visual.MULTI,shots=[
            dict(graphic='share',id='a',show=[500,1200,2180],chapter=1,start=0,stop=2480,first_frame=0,end_frame=62),
            dict(graphic='trend',id='b',show=[4880],chapter=1,start=2480,stop=7200,first_frame=62,end_frame=180)])
        orig=copy.deepcopy(d);budget.prepare(d)
        a,b=d['shots'];self.assertGreater(a['lend'],0)
        self.assertGreaterEqual(a['reading']['available'],a['reading']['required'])
        moved=budget.align(copy.deepcopy(d['shots']))
        self.assertEqual(a['stop'],2480);self.assertLess(moved[0]['stop'],4880)
        self.assertEqual(moved[1]['show'],b['show'])
        orig['shots'][1]['chapter']=2;budget.prepare(orig)
        self.assertFalse(orig['shots'][0].get('lend'))
    def test_list(self):
        rows=[dict(text=t,chapter=1,id=str(i)) for i,t in enumerate(['木质材料，金属材料，','复合材料，金属材料。'])]
        script=visual.plan(rows,visual.MULTI)
        first=script[0]['events'];last=script[-1]['events']
        self.assertEqual(last[-1]['slot'],first[1]['slot'])
        self.assertEqual(script[-1]['handoff'],'0')
        self.assertEqual(len(first[0]['visible']),1)
        self.assertEqual(len(last[-1]['visible']),3)
    def test_no_spurious_event(self):
        self.assertEqual(visual.extract('为什么打开以后会变亮？'),[])
    def test_composition_gate(self):
        import structures
        def route(text):
            doc=director.decide(text)
            seq=rhythm.arrange(doc,sequence.sequence(doc,[]),[])
            visual.assign(seq,visual.plan(doc['beats'],visual.MULTI),dict(kind=visual.MULTI),[])
            return seq['shots']
        for tail in ('余下的40%留给包装','剩下的30%没有分给包装','其余30%留给物流'):
            rows=route('制作占45%，物流占25%，'+tail+'。')
            self.assertTrue(all(r['graphic']=='talk' for r in rows))
            self.assertTrue(structures.route(rows)['summary'])
        text='一批展品的预算要先划成三份。场地占百分之三十，物流占百分之二十，剩下的百分之五十留给保险。'
        rows=route(text)
        self.assertTrue(all(r['graphic']=='share' for r in rows))
        cursor=0;hits=[]
        for r in rows:
            hits.extend(cursor+k for k in rhythm.trigger_values(r) if k is not None)
            cursor+=len(director.norm(r['text']))
        self.assertEqual(hits,[len(director.norm(text[:text.index(w)+len(w)]))-1 for w in ('百分之三十','百分之二十','保险')])
    def test_board_relay(self):
        import parallel_items
        rows=[dict(id=str(i),text=t,chapter=1,graphic='kinetic',start=4000*i,stop=4000*(i+1),
                   first_frame=100*i,end_frame=100*(i+1)) for i,t in enumerate(('今天先看几种材料。木质材料，','金属材料，复合材料，木质材料。'))]
        for row,g in zip(rows,visual.plan(rows,visual.MULTI)):
            row['intent']=g
            for i,e in enumerate(g['events']):e.update(reveal_ms=(3800 if row['id']=='0' else 4600+i*1100))
            row['show']=[e['reveal_ms'] for e in g['events']]
        self.assertEqual(parallel_items.debut(rows[0]),91)
        self.assertIsNone(parallel_items.debut(rows[1]))
        self.assertTrue(rows[1]['intent']['events'][-1]['revisit'])
        self.assertTrue(parallel_items.persistent(*rows))
        job=dict(method=visual.MULTI,shots=rows)
        budget.prepare(job)
        self.assertEqual(rows[0]['reading']['short'],0)
        wrong=copy.deepcopy(rows);wrong[1]['intent']['events'][-1]['slot']=1
        self.assertFalse(parallel_items.persistent(*wrong))
        rows[1]['intent']['events'][0]['visible'][0]='另一项'
        budget.prepare(job)
        self.assertNotIn('retained_by',rows[0]['reading'])
        self.assertGreater(rows[0]['reading']['short'],0)
    def test_followup_uses_actual_fade(self):
        a=dict(id='x',chapter=1,graphic='share',show=[210,1480,2900],start=0,stop=3200,first_frame=0,end_frame=80)
        b=dict(id='y',chapter=1,graphic='talk',text='你比较看好哪一项？',ask=True,show=[],start=3200,stop=5360,first_frame=80,end_frame=134)
        d=dict(method=visual.MULTI,shots=[a,b],frames=134)
        budget.prepare(d)
        self.assertEqual(a['reading']['hold_until'],4880)
        self.assertEqual(a['reading']['short'],0)
        self.assertEqual((a['stop'],b['start'],a['show'][-1]),(3200,3200,2900))
        d['preferences']=dict(pace=.8)
        budget.prepare(d)
        self.assertEqual(a['reading']['pace'],.8)
        self.assertGreater(a['reading']['short'],0)
        for question in ('你要用哪种工具剪短片？','你买的是哪一种车型？','哪个城市最安静？','下个月去哪个国家？','键盘和鼠标你选哪一个？'):
            self.assertFalse(budget.readback(a,{**b,'text':question}))
        self.assertTrue(budget.readback({**a,'text':'总份额中，试吃占三成。'},{**b,'text':'你会先试哪一种？'}))
        self.assertFalse(budget.readback({**a,'text':'这是资金的分配。'},{**b,'text':'你会先试哪一种？'}))
        for change in [dict(chapter=2),dict(text='另外一个问题，你会选哪一项？'),dict(text='其中哪一项超过三十？'),dict(asset='evidence'),dict(tab=True),dict(guide={'shot':7}),dict(intent={'events':[{}]}),dict(show=[3400]),dict(text='那有多大？')]:
            self.assertFalse(budget.readback(a,{**b,**change}))
    def test_residual(self):
        import structures
        for text in ('金属占35%，面料占45%，余下20%用于衬垫。','金属占百分之三十五，面料占百分之四十五。\n其余百分之二十分配给衬垫。'):
            records=structures.share(text)['readings']
            self.assertEqual([z['value'] for z in records],[35,45,20])
            self.assertEqual(records[-1]['at'],len(director.norm(text))-1)
        for text in ('蓝色占15%，剩下80%留给红色。','去年蓝色占15%，今年余下85%留给红色。','金属占40%，其余60%不用来填充。','果汁占三十，剩下70%用来装水。','水占80%，剩下20%用于水。','水占80%，剩下20%用于盐，油占10%。','水占40%，余下60%用于油或者盐。'):
            self.assertIsNone(structures.share(text))
    def test_visual_proof(self):
        import verify_media as qc
        import numpy as np,cv2
        from parallel_items import slot_box
        blank=np.zeros((400,800,3),np.uint8);box=(0,0,800,400)
        e=dict(count=5,slot=3);x,y,w,h=slot_box(e)
        cv2.rectangle(blank,(int(800*(x-w/2)),int(400*(y-h/2))),(int(800*(x+w/2)),int(400*(y+h/2))),(220,220,220),3)
        self.assertFalse(any(val for _,val in qc.slot_samples(blank,box,5)))
        cv2.putText(blank,'CODE',(int(x*800)-56,int(y*400)+11),cv2.FONT_HERSHEY_SIMPLEX,1,(240,240,240),3)
        self.assertEqual([idx for idx,val in qc.slot_samples(blank,box,5) if val],[3])
        self.assertTrue(qc.slot_transition([(10,False),(150,True),(230,True)],120))
        self.assertFalse(qc.slot_transition([(10,True),(150,True),(230,True)],120))
        self.assertFalse(qc.slot_transition([(10,False),(150,True),(230,False)],120))
    def test_scope(self):
        import qualification,series_scope,structures
        record='村口有三座水塔。第一天六毫米，第二天没有记录，第三天十五毫米。'
        self.assertFalse(qualification.holds([dict(text=record)]))
        self.assertEqual(series_scope.series(record)['missing_ticks'],[2])
        other='第一天产量十件，第二天销量二十件，第三天产量八十件。'
        self.assertIsNone(structures.trend(other))
        self.assertIsNone(series_scope.series(other))
        self.assertTrue(qualification.holds([dict(text=other)]))
        rows=[dict(id=str(i),chapter=1,text=t) for i,t in enumerate(['不能操作：拆开盒子。','先把盒子放入托架。'])]
        b=visual.plan(rows,visual.MULTI)
        self.assertEqual(b[0]['events'],[])
        self.assertEqual(b[1]['events'][0]['from_state'],'whole')
        self.assertIsNone(b[1]['events'][0]['prior'])
        for t in ('如果把笔芯抽出，再装入笔筒，会怎么样？','留着备用，别删除磁盘。'):
            self.assertTrue(qualification.holds([dict(text=t)]))
        with self.assertRaises(ValueError):identity.parse('不要把人物放在左上')
        self.assertEqual(len(visual.extract('先把样张放进扫描仪。')),1)
        correction=[dict(text=t) for t in ('第一天十台，第二天五台，第三天七台。','我刚才说错了，第二天不是五台，是十五台。')]
        self.assertEqual(set(qualification.holds(correction)),{0,1})
    def test_focus(self):
        from factory_sync import focus_phrase
        r=dict(text='要告诉他们退款流程怎么走，那第二个的话，就是，')
        key=focus_phrase(r,dict(title='退款流程改动'))
        self.assertIn('退款',key)
        self.assertIn(key,r['text'])
        self.assertIsNone(focus_phrase(dict(text='那接下来的话，第一个，'),dict(title='物流节点')))
    def test_part_state(self):
        rows=[dict(text=t,chapter=1,id=str(i)) for i,t in enumerate(['先把面板拆开，再把芯片插入槽口。','然后把面板合上，最后取出芯片。'])]
        for j,(r,goal) in enumerate(zip(rows,visual.plan(rows,visual.MULTI))):
            r.update(intent=goal,graphic='kinetic',reading={'pace':1})
            for k,e in enumerate(goal['events']):e.update(begin_ms=2000*j+1000*k,reveal_ms=2000*j+1000*k+200)
        d=dict(shots=rows)
        self.assertEqual(assembly.state(d,rows[0],800)['gap'],1)
        self.assertEqual(assembly.state(d,rows[0],1800)['part'],1)
        self.assertEqual(assembly.state(d,rows[1],2800)['gap'],0)
        self.assertEqual(assembly.state(d,rows[1],3800)['part'],0)
if __name__=='__main__':unittest.main()
