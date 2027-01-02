"""A local review console with actual decoded frames, evidence, dependencies and playback."""
from pathlib import Path
import os,json,collections,urllib.parse
from source import read,sha
NAMES=dict(ledger='比分与名次',schedule='并行排期',series='对象登场',restore='跨章回看',matrix='去重连线',groups='分组',slots='排除位置',allocation='实物分配',pitch='战术推演',scale='比例尺',bracket='淘汰树',clockline='时间点',cutaway='情境素材',talk='主讲',keyline='强调句',value='关键量',process='步骤',quote='引语',document='原件',trend='时间序列',network='多方流向',balance='收支验算',share='构成',bars='对比',compute='计算',parallax='视差')
MODES=dict(full='人物全屏',wide='人物大图',small='人物小窗',off='人物离画')
SIDE=dict(left='左',right='右',none='全幅',center='中',lower='下',upper='上')
ROOM=dict(camera='原画',studio='演播室',footage='插入画面',pitch='战术板',draft='推演区',paper='蓝色图板',night='深色演播室',location='实景背景')
def build(master,out):
    master=Path(master).resolve();out=Path(out).resolve();data=read(master/'timed/timeline.json');audit=read(out/'review.json')
    if sha(master/'film.mp4')!=audit['source']:raise ValueError('需重新抽检')
    stock={a['id']:a for a in read(master/'media.json')['items']};notes={x['id']:x['review'] for x in read(master/'coverage.json')['cues']} if (master/'coverage.json').exists() else {}
    measures={r['id']:r for r in audit['printed']};sound=read(master/'mix/mix.json')
    points={x['cue'] for x in sound['intervals']};missing={v['cue'] for v in data['missing']}
    rows=[]
    for r in data['shots']:
        k=r['id'];a=measures[k];ss=[s for s in data['stage']['spans'] if s['cue']==k]
        if a['sha256']!=sha(out/(k+'.jpg')):raise ValueError('关键帧已变更')
        s=next(s for s in ss if s['first']<=a['frame']<s['end']);key=r.get('asset') or s['backdrop']
        item=stock.get(key) or {};plan=r['performance'];q=r['graphic']
        cut=' → '.join(MODES[o['mode']]+' · '+SIDE[o['side']]+({'high':'上','low':'下','mid':'中'}.get(o.get('anchor'),'') if o['side'] in ('left','right') and o['mode']=='small' else '') for o in ss)
        tags=notes.get(k,[])[:]
        if r.get('omitted_backword'):tags.append('略去过短背字「'+r['omitted_backword']['text']+'」')
        if q=='card':tags.append('磨砂卡')
        if s.get('focus'):tags.append('主画面为'+s['focus'])
        if k in data.get('depth',{}).get('files',{}):
            mask=data['depth']['files'][k]
            tags.append('原画背字 '+str(round(mask['first']/25,2))+'–'+str(round(mask['end']/25,2))+' 秒')
        if k in data.get('depth',{}).get('issues',{}):tags.append('分割未通过')
        quality=data['stage'].get('composition',{})
        if k in quality.get('review_stationary',[]):tags.append('检查连续小窗')
        if k in quality.get('review_short',[]):tags.append('检查短切')
        if k in missing:tags.append('回到人物')
        if k in audit['skipped']:tags.append('素材太短')
        if any(v['cue']==k for v in audit['rapid_captions']):tags.append('字幕偏快')
        if read(master/'film.receipt.json')['preview']:tags.append('转写待校对')
        if r.get('echo'):tags.append('前后呼应')
        if (r.get('figure') or {}).get('chain'):tags.append('跨句累积')
        if r.get('figure',{} ) and r['figure'].get('hypothesis'):tags.append('假设分支')
        if item.get('generated'):tags.append('程序制作')
        if k in points:tags.append('配乐进入')
        hits=[round(t/1000,2) for t in r.get('show',[]) if t is not None]
        link=item.get('page') or ''
        rows.append(dict(id=k,ch=r['chapter'],topic=r['chapter_word'],kind=NAMES.get(q,q),mood=r['feeling'],cut=cut,
                scene=ROOM[s['room']],why=list(dict.fromkeys([r['why'][0],s['reason']])),tags=tags,
                voice=r['text'],rate=plan['cps'],level=plan['drive'],hits=hits,
                material=item.get('title') or item.get('source') or '',page=link if link.startswith('https://mixkit.co/') else '',
                first=a['first']/25,end=a['end']/25,at=a['sec'],deps=list(dict.fromkeys([x for x in r['depends'] if x in measures and x!=k]))))
    clip=urllib.parse.quote(os.path.relpath(master/'film.mp4',out))
    report=json.dumps(dict(rows=rows,duration=data['frames']/25,src=clip,preview=read(master/'film.receipt.json')['preview'],portrait=data.get('vertical')),ensure_ascii=False).replace('<','\\u003c')
    with (out/'审片台.html').open('x',encoding='utf8') as h:h.write(PAGE.replace('/*DATA*/',report))
PAGE="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>口播导演 · 逐镜复核</title><style>
*{box-sizing:border-box}body{background:#0f1619;color:#edf4ec;max-width:1470px;margin:auto;padding:25px 3%;font:16px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}header,.bar,nav,#links{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header{justify-content:space-between}h1{margin:0;font-size:24px}#count,small,.p{color:#9cb0af}nav{margin:20px 0}button,select,input{border:1px solid #3c5154;background:#1b282e;color:inherit;border-radius:7px;padding:9px 12px;font:inherit;font-size:14px;cursor:pointer}
button:hover,.on{border-color:#91edd0;color:#a8f8de}main{display:grid;grid-template-columns:minmax(0,2fr) minmax(345px,1fr);gap:24px}video{width:100%;display:block;aspect-ratio:16/9;background:#050b0d;border-radius:11px;object-fit:contain}.portrait video{aspect-ratio:9/16;max-height:60vh}.bar{margin:12px 0}#go{background:#abf7d5;color:#102828;font-weight:bold}#pos{font-variant-numeric:tabular-nums;margin-left:auto}#tags{font-size:15px;color:#8ce0c9;margin-top:20px}
h2{margin:11px 0 13px;font-size:23px;line-height:1.6}#why,#matches,#timing{margin:7px 0;color:#c2d0cc}#matches{font-size:14px}a{color:#9af2d8}aside{border:1px solid #29383b;background:#162125;border-radius:14px;padding:12px}#cards{max-height:76vh;overflow:auto;margin-top:12px;scrollbar-color:#7b978f #233236}#cards button{margin:5px 0;width:100%;display:flex;text-align:left;gap:12px;padding:8px;align-items:center}#cards img{width:32%;aspect-ratio:16/9;object-fit:contain;background:#0d1518}#cards span{flex:1;overflow-wrap:anywhere}#cards b{display:block;font-size:13px;color:#96c9bb;font-weight:500}
#search{width:100%;cursor:text}.p{font-size:13px;margin:8px 0}#links{margin:10px 0}#links:empty{display:none}nav button{font-variant-numeric:tabular-nums}select{max-width:100%}#filters{display:flex;flex-wrap:wrap;gap:5px}section,aside{min-width:0}
@media(max-width:860px){main{grid-template-columns:100%;gap:13px}body{padding:12px 4%}h1{font-size:20px}h2{font-size:18px}nav{flex-wrap:nowrap;overflow:auto;padding:4px 0;margin:8px 0}nav button{white-space:nowrap}#cards{max-height:51vh}.bar{gap:5px}.bar button{padding:7px 8px}#pos{font-size:13px}#cards img{width:33%}#why{font-size:15px}}</style>
<header><h1>逐镜复核</h1><div id=count></div></header><nav></nav><main><section><video id=film controls playsinline preload=metadata></video><div class=bar><button id=go>从这句播放</button><button id=snap>看关键帧</button><button id=prev>上句</button><button id=next>下句</button><span id=pos></span></div><div id=tags></div><h2 id=line></h2><div id=why></div><div id=timing></div><div id=links></div><div id=matches></div></section><aside>
<div id=filters><select id=pick></select><select id=feel></select><label for=search>搜索原话、素材或编号</label><input id=search aria-label="搜索原话、场景、素材或编号"></div><div class=p id=total></div><div id=cards></div></aside></main>
<script>
const d=/*DATA*/,rows=d.rows,$=s=>document.getElementById(s),v=$('film'),n=rows.length
let at=0,limit=null;
function make(tag,t){let z=document.createElement(tag);z.textContent=t;return z}
function button(t,fn){let b=make('button',t);b.onclick=fn;return b}
function time(a){return String(Math.floor(a/60)).padStart(2,'0')+'分'+String(Math.floor(a%60)).padStart(2,'0')+'秒'}
v.src=d.src;if(d.portrait)document.body.classList.add('portrait')
$('count').textContent=(d.preview?'待复核预演 · ':'')+time(d.duration)+' · '+rows[n-1].ch+' 章 · '+n+' 个语段'
for(let [i,r] of rows.entries())if(!i||r.ch!==rows[i-1].ch)document.querySelector('nav').append(button(String(r.ch).padStart(2,'0')+'  '+r.topic,()=>show(i)))
function show(i,seek=true){
 at=Math.max(0,Math.min(n-1,i));let r=rows[at]
 if(seek){v.pause();limit=null;v.currentTime=r.at}
 $('pos').textContent=time(r.first)+' – '+time(r.end)
 $('tags').textContent=[r.id,'第 '+r.ch+' 章',r.kind,r.mood,r.scene,...r.tags].join('  /  ')
 $('line').textContent=r.voice;$('why').textContent=r.why.join('。')
 $('timing').textContent=r.cut+' · '+r.rate+' 字/秒 · 节奏强度 '+r.level+(r.hits.length?' · 揭晓 '+r.hits.map(time).join('、'):'')
 $('matches').textContent=r.material?'使用素材  '+r.material:''
 if(r.page){let a=make('a','  查看原页');a.href=r.page;a.target='_blank';a.rel='noreferrer';$('matches').append(a)}
 $('links').replaceChildren(...r.deps.map(z=>button('回看 '+z,()=>show(rows.findIndex(b=>b.id===z)))))
 for(let b of document.querySelectorAll('#cards button'))b.classList.toggle('on',b.dataset.id===r.id)
 for(let [j,b] of Array.from(document.querySelectorAll('nav button')).entries())b.classList.toggle('on',j===r.ch-1)
}
function list(){
 let q=$('search').value.toLowerCase().trim(),pick=$('pick').value,m=$('feel').value;let sel=$('cards');sel.replaceChildren()
 rows.forEach((r,i)=>{if((pick&&pick!==r.kind&&!r.tags.includes(pick))||(m&&m!==r.mood)||!JSON.stringify(r).toLowerCase().includes(q))return
 let a=button('',()=>show(i)),img=make('img','');img.src=r.id+'.jpg';img.loading='lazy';img.alt=r.id
 let span=make('span','');span.append(make('b',time(r.first)+' · '+r.kind+' · '+r.mood),r.voice.slice(0,23)+(r.voice.length>23?'…':''))
 a.append(img,span);a.dataset.id=r.id;a.classList.toggle('on',at===i);sel.append(a)})
 $('total').textContent='筛出 '+sel.children.length+' 个语段。缩略图取自编码后的成片。'
}
for(let [k,name,options] of [['pick','全部效果',rows.flatMap(r=>[r.kind,...r.tags])],['feel','全部情绪',rows.map(r=>r.mood)]]){
 let opt=make('option',name);opt.value='';$(k).append(opt,...[...new Set(options)].map(z=>make('option',z)));$(k).onchange=list}
$('search').oninput=list;$('prev').onclick=()=>show(at-1);$('next').onclick=()=>show(at+1);$('snap').onclick=()=>show(at)
$('go').onclick=()=>{let r=rows[at];v.currentTime=r.first;limit=r.end;v.play().catch(e=>{if(e.name!=='AbortError'){$('why').textContent='播放失败，请检查相邻目录里的成片文件';limit=null}})}
v.ontimeupdate=()=>{if(limit&&v.currentTime>=limit-.038){v.pause();limit=null;return}
 if(!v.paused&&!limit){let i=rows.findLastIndex(r=>r.first<=v.currentTime);if(i>=0&&i!==at)show(i,false)}}
v.onloadedmetadata=()=>show(at);list();show(0)
</script></html>"""
