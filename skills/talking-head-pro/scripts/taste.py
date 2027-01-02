"""Private visual references. Files here never enter the licensed media inventory."""
import argparse, collections, json, re, subprocess as sp, math
from pathlib import Path
from source import sha,save,read,fingerprint
from longfilm import freeze
from production import MULTI

# These are questions about meaning and evidence, never renderer names or topic templates.
LENSES=('identity','causality','comparison','sequence','demonstration','space','evidence','speaker')
STATE=('reference','candidate','preferred','avoid','retired','regression')
KEYS={'name','state','supports','exclude','focus','motion','appearance','reason','credit','project','revision'}
def check(card):
    if set(card)!=KEYS or card['state'] not in STATE:raise ValueError('请核对风格卡版本和字段')
    for k in KEYS-{'supports','exclude'}:
        if not isinstance(card[k],str) or not 0<len(card[k].strip())<=520:raise ValueError('缺少风格方法或使用边界 '+k)
    if not re.fullmatch(r'[\u3400-\u9fffA-Za-z0-9_-]{1,48}',card['name']):raise ValueError('库名不符合约定')
    for k in ('supports','exclude'):
        if not isinstance(card[k],list) or not set(card[k])<=set(LENSES):raise ValueError('检查方法适用性')
    if not card['supports'] or set(card['supports'])&set(card['exclude']):raise ValueError('适用范围不明确')
    return card
def capture(shelf,spec,movie,approved=False):
    obj=read(spec);card=check(obj['card'])
    if card['state'] in ('preferred','avoid','retired') and not approved:raise ValueError('个人喜恶和退役操作需要明确同意')
    if set(obj)!={'card','density','sparse','host','start','stop'}:raise ValueError('只接收本次画面取样点和方法')
    if movie.is_symlink() or movie.suffix.lower()!='.mp4' or not movie.is_file():raise ValueError('只接受本地普通 MP4')
    f=str(movie.resolve())
    dur=float(sp.check_output(['ffprobe','-v','error','-protocol_whitelist','file','-f','mov','-show_entries','format=duration','-of','csv=p=0',f]))
    if any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=dur for k,x in obj.items() if k!='card'):raise ValueError('参考点越界')
    if any(obj[k]>=dur for k in ('density','sparse','host')) or not 1<=obj['stop']-obj['start']<=24:raise ValueError('请选片内静帧和 1 到 24 秒动态参考')
    if shelf.is_symlink():raise ValueError('库不能是软链接')
    root=shelf.resolve();folder='gallery' if card['state'] in ('avoid','regression') else 'styles'
    target=root/folder/card['name']
    if (root/folder).is_symlink() or not target.resolve().is_relative_to(root):raise ValueError('风格包越界')
    target.mkdir(parents=True,exist_ok=False)
    index={}
    for tag in ['density','sparse','host','motion']:
        point=obj[tag if tag!='motion' else 'start'];fn=tag+('.jpg' if tag!='motion' else '.mp4')
        args=['-frames:v','1','-q:v','2'] if tag!='motion' else ['-t',str(obj['stop']-obj['start']),'-c:v','libx264','-threads','3','-crf','19','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart']
        sp.run(['ffmpeg','-loglevel','error','-xerror','-nostdin','-n','-ss',str(point),'-protocol_whitelist','file','-f','mov','-i',f,'-map','0:v:0','-map_metadata','-1','-an','-vf','scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2']+args+[str(target/fn)],check=True)
        if not (target/fn).is_file() or (target/fn).stat().st_size<128:raise ValueError('未生成有效参考')
        index[fn]=sha(target/fn)
    save(target/'edition.json',dict(card=card,frames=index,origin=sha(movie),version=1))
def collection(shelf):
    if not shelf:return []
    base=Path(shelf).expanduser().resolve(strict=True);entries=[]
    for group in ['styles','gallery']:
        parent=base/group
        if parent.is_symlink():raise ValueError('审美目录越界')
        if not parent.is_dir():continue
        for p in sorted(parent.glob('*/edition.json')):
            if p.is_symlink() or p.parent.is_symlink() or not p.resolve().is_relative_to(base):raise ValueError('风格卡越界')
            x=read(p);c=check(x['card'])
            if (x.get('version')!=1 or c['name']!=p.parent.name or (group=='gallery')!=(c['state'] in ('avoid','regression')) or
                set(x['frames'])!={'density.jpg','sparse.jpg','host.jpg','motion.mp4'}):raise ValueError('参考文件与状态不一致')
            for f,h in x['frames'].items():
                v=p.parent/f
                if v.is_symlink() or not v.is_file() or sha(v)!=h:raise ValueError('参考画面已变，需要新版本')
            entries.append(dict(card=c,folder=str(p.parent.relative_to(base)),key=fingerprint(x)))
    if len({v['card']['name'] for v in entries})!=len(entries):raise ValueError('参考名重复，请为不同版本另取名')
    return entries
def questions(row):
    intent=row.get('intent') or {}
    topics=set()
    ops={e.get('operation') for e in intent.get('events',[])}
    kind=row.get('graphic')
    if ops&{'carry','cause','change','join','separate'} or kind in ('network','process','balance'):topics.add('causality')
    if ops&{'separate','join','insert','remove','carry','clone','inspect','change','cause'}:topics.add('demonstration')
    if len(row.get('numbers') or [])>=2 or kind in ('trend','share','ledger','series','matrix'):topics.add('comparison')
    if len(ops)>1 or kind in ('process','clockline','schedule','restore'):topics.add('sequence')
    if row.get('ask') or row.get('host')=='full':topics.add('speaker')
    if row.get('asset') or kind=='document':topics.add('evidence')
    if intent.get('handoff') or set(row.get('depends') or [])-{row['id']}:topics.add('identity')
    if ops&{'carry','insert','remove'} or kind in ('route','map','network'):topics.add('space')
    return topics or {'speaker'}
def plan(edit,entries):
    if edit.get('method')!=MULTI:raise ValueError('仅第三档选择独立场景参考')
    rows=edit['shots'];missing={a['cue'] for a in edit.get('missing',[]) if a.get('cue')}
    groups=[];count=collections.Counter();hints={}
    for r in rows:
        tags=questions(r);hints[r['id']]=tags;count.update([r.get('graphic')])
        if not groups or groups[-1]['p']!=r['p']:groups.append(dict(p=r['p'],rows=[]))
        groups[-1]['rows'].append(r)
    result=[]
    for g in groups:
        ids=[r['id'] for r in g['rows']]
        tags=set.union(*(hints[k] for k in ids))
        samples=[];avoid=[]
        for ref in entries:
            c=ref['card'];state=c['state']
            if state in ('retired','candidate'):continue
            if state in ('avoid','regression'):avoid.append(c['name']);continue
            hit=tags&set(c['supports'])
            if hit and not tags&set(c['exclude']):
                samples.append(dict(name=c['name'],because=sorted(hit),preferred=state=='preferred'))
        samples.sort(key=lambda s:(s['preferred'],len(s['because'])),reverse=True)
        weights=[(len(hints[r['id']]-{'speaker'})*2+int(bool(r.get('numbers')))+int(r['id'] in missing)+
                  len((r.get('intent') or {}).get('events',[]))) for r in g['rows']]
        result.append(dict(paragraph=g['p'],cues=ids,needs=sorted(tags),references=samples[:2],avoid=avoid,
                           difficulty=max(weights)+min(3,len(ids)-1),unresolved=sorted(set(ids)&missing)))
    hardest=max(result,key=lambda g:g['difficulty'])
    return dict(schema='art-study/1',source=edit['input'],groups=result,hardest=hardest['cues'],
        library=entries,preference_count=sum(x['card']['state']=='preferred' for x in entries),
        repeat_watch=[dict(draw=k,uses=n) for k,n in count.items() if k!='talk' and n>1 and n*4>=len(rows)],
        empty=not entries,trial='先看参考与避开画面，用同一句和同一时钟创作两种视觉方案。比较信息增量、辨识、连贯性和阅读。未审美术待复查。')
def materials(rows,stock,needs):
    # Only independent approved assets. Rank alternatives without changing the bound cut.
    from sequence import original
    requests={r['cue']:r for r in needs}
    alternatives=[]
    for row in rows:
        req=requests.get(row['id'],{})
        if not req and not row.get('asset'):continue
        subjects=set(req.get('subjects',[]));pool=[]
        for item in stock:
            if item.get('approved') is not True or not item.get('rights') or not item.get('source'):continue
            if '证据' in str(req.get('purpose','')) and not original(item,row['text']):continue
            hits={t for t in item.get('keywords',[]) if isinstance(t,str) and len(t)>1 and (t in subjects or t in row['text'])}
            if not hits and row.get('asset')!=item['id']:continue
            pool.append(dict(id=item['id'],kind=item['kind'],title=item.get('title'),matched=sorted(hits),
                sha256=item['sha256'],use=item.get('role'),index='output/media.json'))
        alternatives.append(dict(cue=row['id'],bound=row.get('asset'),purpose=req.get('purpose'),
            options=sorted(pool,key=lambda a:-len(a['matched']))[:5],decision='宿主核实主体、否定、语义与授权范围，命中不等于采用'))
    return alternatives
def prepare(project,edit,shelf):
    d=plan(edit,collection(shelf))
    media=project/'output/media.json';needs=project/'output/needs.json'
    d['materials']=materials(edit['shots'],read(media)['items'] if media.is_file() else [],read(needs) if needs.is_file() else [])
    freeze(project/'参考选择.json',d)
    return dict(study='参考选择.json',focus=d['hardest'],references=len(d['library']),preferred=d['preference_count'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('shelf','spec','movie'):p.add_argument('--'+key,required=True,type=Path)
    p.add_argument('--approved',action='store_true')
    capture(**vars(p.parse_args()))
