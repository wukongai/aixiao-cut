"""One file-level handoff between editorial, source preparation, performance and review."""
from html import escape
from pathlib import Path
import collections,json,re
from director import norm
from production import MULTI,STORY,CARD
from source import read,save,sha,fingerprint
from longfilm import freeze
from speech_clock import positions

def get(p,default):
    return read(p) if p.is_file() else default
def clock(out):
    e=get(out/'cuts.json',{})
    if not e:return [],{}
    keys=[];origins={}
    for line in e['lines']:
        a,b=positions(line);keys.extend(a);origins[line['id']]=b
    return keys+[e['duration']],origins
def design(row,g,kind,stock,req):
    if g.get('hold'):return '保留人物表演',g['hold']
    if row.get('request')=='证据待核' or any(r.get('purpose') in ('证据','证据待核') for r in req):
        return '原件与定位','只用可核实的原件，缺项保留讲述'
    if kind==STORY:return ('检索实拍','保留讲者声音，核对地点、情绪和动作') if stock or row['terms'] else ('回人物','在情绪落点留白')
    if kind==CARD:return ('磨砂卡','稳定人物，按操作与结果分次出现') if g['events'] or row.get('labels') else ('主讲','保留原画')
    if g.get('relation'):return '关系推演',g['gain']
    if g['mode']=='action':return '动作演示',g['gain']
    if row.get('numbers'):return '核对数据','核实范围、单位与缺失值，再判断是否需要图表'
    if stock or req:return '情境候选','先查本人素材，再核对授权实拍'
    return ('开场提问' if row.get('ask') else '主讲'),g['gain']

def build(root,stage):
    out=root/'output';d=read(out/'decisions.json');book=read(out/'visual.json')
    if fingerprint(d)!=read(out/'receipt.json')['decision_sha256']:raise ValueError('导演稿已改变')
    prod=read(root/'production.json');kind=prod['kind']
    bound=stage!='direct';timed=stage in ('timed','film')
    seq=read(out/('timed/timeline.json' if timed else 'edit.json')) if bound else {}
    if bound and seq['input']!=d['script_hash']:raise ValueError('编排和当前原稿不一致')
    jobs={r['id']:r for r in seq.get('shots',[])}
    ids=[b['id'] for b in d['beats']]
    if ids!=[g['cue'] for g in book] or (bound and ids!=list(jobs)):raise ValueError('语义段缺失或顺序改变')
    notes=get(out/'coverage.json',{}) if bound else {}
    plans=read(out/'scout.json');turns=collections.defaultdict(list)
    for obj in plans['search']:
        for cue,labels in obj['hits']:turns[cue].append(dict(category=obj['topic'],keywords=labels))
    assets={x['id']:x for x in get(out/'media.json',{}).get('items',[])} if bound else {}
    chars,confidence=clock(out);mapping=collections.defaultdict(list)
    for span in seq.get('stage',{}).get('spans',[]):
        mapping[span['cue']].append({k:span.get(k) for k in ['mode','side','layout','first','end','transition','lead','art_row','reason']})
    rows=[];requests=[];effects=collections.Counter()
    for i,(b,g) in enumerate(zip(d['beats'],book)):
        cue=b['id'];r=jobs.get(cue,{});g=r.get('intent') or g
        req=[v for v in d['requests'] if v['cue']==cue]
        terms=list(dict.fromkeys(b['terms']+[x for obj in turns[cue] for x in obj['keywords']]))[:6]
        category,basis=design(b,g,kind,turns[cue],req)
        op=r.get('graphic');asset=assets.get(r.get('asset'),{})
        if op:effects[op]+=1
        source={k:asset[k] for k in ('id','kind','source','rights','locator','role','sha256','generated') if k in asset}
        if op:category={'kinetic':'动作演示','talk':'人物背字' if r.get('backword') else '主讲','keyline':'原话强调','card':'要点卡','cutaway':'授权场景','document':'资料原件','share':'占比揭晓','trend':'数据趋势','network':'关系传递','process':'流程','balance':'收支变化','value':'重点数值','quote':'引语'}.get(op,op)
        if r.get('why'):basis=r['why'][0]
        fact=bool(b.get('request')=='证据待核' or any(x.get('purpose') in ('证据','证据待核') for x in req))
        task='核实原件' if fact else '授权实景' if kind==STORY else '取材或绘制示意'
        if not source and (fact or (kind==STORY and terms) or req and op in (None,'talk','keyline')):
            requests.append(dict(cue=cue,purpose=task,keywords=terms,spoken=b['text'],references=turns[cue],
                allow_illustration=not fact and kind!=STORY,asset_must_be_verified=fact,
                reason='疑问或否定，需核实语境' if g.get('hold') else basis))
        times=([r['start'],r['stop']] if timed else [chars[b['offset']],chars[b['end']]] if chars else None)
        eq='表演时钟' if timed else '字词或句段估算' if times else '待表演'
        points=[]
        for v in g['events']:
            points.append({k:v[k] for k in ['id','verb','operation','object','target','label','from_state','state','prior','begin_ms','reveal_ms'] if k in v})
        labels=r.get('words',[]) or [p['label'] for p in points]
        first=(b['offset']==0)
        rows.append(dict(cue=cue,chapter=b['chapter'],phase='开场' if first else '收束' if i+1==len(book) else '章节' if b['chapter']!=book[i-1]['chapter'] else '展开',
            spoken=b['text'],range=[b['offset'],b['end']],ms=times,clock=eq,aim=g['aim'],subject=g['subject'],gain=g['gain'],
            action=category,graphic=op,details=points,labels=labels,why=basis,source=source,approval=bool(g.get('hold') or g.get('needs_review') or fact),
            presenter=r.get('host',b.get('host')),spans=mapping[cue],dependencies=r.get('depends',b.get('depends',[])),handoff=g.get('handoff'),next=g.get('next'),
            audio=r.get('feeling'),reveal=r.get('show'),reading=r.get('reading')))
    need=get(out/'capture.json',{});cuts=get(out/'cuts.json',{})
    from editorial import check
    return dict(editorial_review=check(rows,kind) if bound else [],schema='talking-head-rundown/v1',stage=stage,production=prod,script=d['script_hash'],input=read(root/'input.json')['sha256'],
        clock_sources=confidence,review_asr=cuts.get('review',[]),boundaries=need.get('boundary_review',[]),pauses=need.get('check_pauses',[]),cuts=cuts.get('cuts',[]),
        speech='原片' if chars else '纯稿或既有编导包',bind_gaps=notes.get('summary',{}),effects=dict(effects),materials=requests,rows=rows,
        proof='预演待视听' if stage=='film' else '规划，尚未核实成片')

def html(board,frames=None):
    def h(s):return escape(str(s),quote=True)
    style="""*{box-sizing:border-box}body{margin:0;background:#f3f4ef;color:#19302c;font:16px/1.6 -apple-system,'PingFang SC',sans-serif}main{margin:auto;max-width:1100px;padding:30px 4%}h1{font-size:31px;line-height:1.3}h2{font-size:19px;margin:5px 0}p{margin:4px 0}small,.secondary{color:#526864;font-size:14px}strong,a{color:#006653}.mark{color:#935215}section{margin:18px 0;background:white;border-radius:14px;padding:19px;border:1px solid #d8dfd9;break-inside:avoid}.head{border-bottom:1px solid #e2e8e4;padding-bottom:10px;margin-bottom:12px}.sub{display:grid;grid-template-columns:1fr 1fr;gap:14px}.badge{font-size:13px;letter-spacing:.06em;color:#216a59}img{max-width:100%;max-height:350px;display:block;margin:auto;border-radius:8px}.tag{padding:4px 10px;border-radius:20px;background:#e3f0e7;margin-right:7px;display:inline-block;font-size:14px}video{max-height:65vh;max-width:100%}button{cursor:pointer;border:0;background:#17483f;color:white;border-radius:15px;padding:6px 12px}summary{cursor:pointer}body{overflow-wrap:anywhere}@media(max-width:650px){.sub{grid-template-columns:1fr}h1{font-size:25px}section{padding:13px}}"""
    stage=board['stage'];status={'direct':'导演初判','bind':'素材绑定','timed':'表演对时','film':'首版复核'}[stage]
    chunks=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>口播剪辑单</title><style>'+style+'</style><main>',
      '<strong>08　/　TALKING HEAD　·　'+status+'</strong><h1>'+h(board['production']['kind'])+' · 逐句剪辑单</h1>',
      '<p>'+h(board['speech'])+'　·　%d 段　·　%d 个素材需求　·　%d 处剪点　·　%d 条待听校</p>'%(len(board['rows']),len(board['materials']),len(board['cuts']),len(board['review_asr'])),
      '<p class="mark">'+h(board['proof'])+'　'+h(' / '.join(board['bind_gaps']))+'</p>']
    if stage=='film':chunks+=['<video controls playsinline preload="metadata" src="output/film.mp4"></video><p><a href="review/quality.md">查看逐秒机检</a>　<a href="review/审片台.html">一倍速审片台</a></p>']
    if board.get('editorial_review'):
        chunks+=['<section><strong>导演复核</strong>'+''.join('<p>'+h(v['cue']+'　'+v['reason'])+'</p>' for v in board['editorial_review'])+'</section>']
    if board['materials']:
        chunks+=['<details><summary>素材缺项与建议</summary>'+''.join('<p>'+h(q['cue']+' · '+q['purpose']+'　'+' / '.join(q['keywords']))+'</p>' for q in board['materials'])+'</details>']
    if board['cuts'] or board['boundaries'] or board['pauses']:
        chunks+=['<details><summary>删留与边界复核</summary><p>'+h(board['cuts']+board['boundaries']+board['pauses'])+'</p></details>']
    for row in board['rows']:
        k=row['cue'];times=row['ms'];tm='%.2f – %.2f 秒'%(times[0]/1000,times[1]/1000) if times else '待配音'
        track=row['spans'];seat={'off':'让位','full':'全屏','wide':'半身','small':'小窗'}
        labels=''.join('<span class="tag">'+h(x)+'</span>' for x in row['labels'] if x)
        chair=' → '.join(dict.fromkeys(seat.get(z['mode'],'人物') for z in track)) if track else seat.get(row['presenter'],'待调度')
        start='<button data-time="%.3f">%s</button>'%(times[0]/1000,tm) if stage=='film' else tm
        img='<a href="'+h(frames[k])+'"><img loading="lazy" src="'+h(frames[k])+'"></a>' if frames and k in frames else ''
        more=row['reading'] or {}
        chunks+=['<section><div class="head"><span class="badge">'+h(k)+'　/　第 '+str(row['chapter'])+' 章　·　'+h(row['phase'])+'　'+start+'</span><h2>'+h(row['spoken'])+'</h2></div>',
                '<div class="sub"><div><strong>'+h(row['action']+'　·　'+chair)+'</strong><p>'+labels+'</p><p>'+h(row['why'])+'</p><small>'+h(row['aim'])+'　'+h(row['gain'])+'</small></div><div>'+img]
        if not img:chunks+=['<p>主角　'+h(row['subject'])+'</p><p>'+h(row['next'] or '收束')+'</p><small>'+h(row['source'].get('source') or row['clock'])+'</small>']
        if more:chunks+=['<small>完整可见 %.2f 秒起　建议保留 %.2f 秒</small>'%(more['complete']/1000,more['required']/1000)]
        chunks+=['</div></div></section>']
    chunks.append('</main><script>for (const b of document.querySelectorAll("button")) b.onclick=()=>{const v=document.querySelector("video");v.currentTime=Number(b.dataset.time);v.scrollIntoView({block:"center"});v.play()}</script></html>')
    return ''.join(chunks)
def publish(root,stage,frames=None):
    board=build(root,stage)
    label={'direct':'01-开拍单','bind':'02-剪辑单','timed':'03-关键帧','film':'04-审片'}[stage]
    freeze(root/(label+'.json'),board)
    if stage=='direct':
        freeze(root/'取材任务.json',dict(schema='talking-head-material/v1',input=board['input'],needs=board['materials']))
    target=root/(label+'.html')
    content=html(board,frames)
    if target.exists():
        if target.read_text()!=content:raise ValueError('已有剪辑单内容不一致，请保留原版后另开目录')
    else:
        with target.open('x',encoding='utf8') as f:f.write(content)
    print(status_line(stage,target,board),flush=True)
    return board
def status_line(stage,target,b):
    return json.dumps(dict(stage=stage,view=str(target),rows=len(b['rows']),gaps=b['bind_gaps'],editorial=len(b.get('editorial_review',[])),requests=len(b['materials'])),ensure_ascii=False)
