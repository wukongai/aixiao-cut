"""Keep visual promises inspectable without prescribing shots or choosing a renderer."""
from pathlib import Path
import bisect, json, re, subprocess
from source import fingerprint, read, sha

# These are cues to reread neighbouring words, never a classification of the topic.
POINTING = re.compile(r'(?:(?:刚才|刚刚|前面|上面|刚|这里|眼前|画面|图中|图上|屏幕).{0,9}(?:看|见|展示|显示)|'
                      r'看(?:这|那|左|右)|如图|图里|画面中|屏幕上|[这那](?:张|段|幅|份|位|组|类|个)|'
                      r'([这那](?:些|个|种|两)).{0,5}\1)')

def proof(row):
    return '证据' in str(row.get('request','')) or row.get('graphic')=='document'

def prompts(data):
    rows=data['shots']
    missing={x.get('cue') for x in data.get('missing',[])}
    out=[]
    for i,row in enumerate(rows):
        reasons=[]
        if proof(row):reasons.append('核对支持这句话的原件')
        if POINTING.search(re.sub(r'\W+','',row['text'])):reasons.append('联系上下文，观众应当看见什么')
        if row['id'] in missing:reasons.append('初选缺项')
        elif row.get('asset') or row.get('request'):reasons.append('检查初选是否必要、准确')
        if reasons:
            out.append(dict(cue=row['id'],why=reasons,near=[x['id'] for x in rows[max(0,i-1):i+2]]))
    return out

def prepare(root,data):
    """No tag filter. A model can inspect any approved entry, independent of the draft."""
    from longfilm import freeze
    stock=read(root/'output/media.json')['items']
    if fingerprint(stock)!=data['catalog']:raise ValueError('素材索引与本片不一致')
    keys=('id','title','description','keywords','kind','ms','role','generated','verified','source','rights')
    pool=[{k:item[k] for k in keys if k in item} for item in stock
          if item.get('approved') is True and item.get('source') and item.get('rights')]
    hints=prompts(data)
    freeze(root/'取材复核.json',dict(source=data['input'],catalog=data['catalog'],attention=hints,inventory=pool,
        guide='先通读和看素材。线索可合并或纠正，主动补找漏项。素材全表见 output/media.json。决定何时让人、实物、动作或关系承担表达。'))
    return dict(sourcing='取材复核.json',attention=len(hints),inventory=len(pool))

def checked_file(root,item):
    name=Path(item['file'])
    base=root/'assets'
    p=base/name
    if (name.is_absolute() or not name.parts or any(x.startswith('.') for x in name.parts)
        or base.is_symlink() or p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(base.resolve())
        or p.suffix.lower() not in ('.jpg','.jpeg','.png','.webp','.mp4','.mov','.webm','.mkv')
        or sha(p)!=item.get('sha256')):
        raise ValueError('取材文件越界或已变更')
    return p

def take(item,claim,row,need,root):
    from sequence import original, synthetic
    if (item.get('approved') is not True or not item.get('source') or not item.get('rights')
        or item.get('kind') not in ('video','still') or claim.get('sha256')!=item.get('sha256')):
        raise ValueError('未绑定本次授权来源')
    if synthetic(item):raise ValueError('生成或绘制的示意不能记作实拍或原件')
    if need=='proof' and not original(item,row['text']):raise ValueError('原件没有对应这句原话')
    if need=='motion' and item['kind']!='video':raise ValueError('照片无法核对动作过程')
    at=claim['at_ms']
    if type(at)!=int or not row['start']<=at<row['stop']:raise ValueError('请标明对应原句内的成片复看点')
    src=claim.get('source_ms',0)
    if type(src)!=int or not 0<=src<(item['ms'] if item['kind']=='video' else 1):raise ValueError('来源取样点越界')
    if item['kind']=='video' and 'source_ms' not in claim:raise ValueError('请定位视频原帧')
    path=checked_file(root,item)
    return path,dict(cue=row['id'],need=need,id=item['id'],kind=item['kind'],source=item['source'],
        rights=item['rights'],locator=item.get('locator'),sha256=item['sha256'],at_ms=at,source_ms=src)

def assess(data,art,clock):
    """Legacy receipts still produce a review copy. No declaration signs off a film."""
    rows={r['id']:r for r in data['shots']}
    required={x['cue'] for x in prompts(data)}
    issues=[];samples=[];discussed=set();choices=[]
    def flag(k,msg):
        row=rows.get(k,{})
        issues.append(dict(cue=k,start_ms=row.get('start'),end_ms=row.get('stop'),reason=msg))
    decisions=art.get('materials')
    if not isinstance(decisions,list) or not decisions:
        flag(None,'缺本次取材判断，旧回执仅供复审')
        decisions=[]
    root=clock.parent.parent
    catalog=None;proven=set()
    for choice in decisions:
        ids=choice.get('cues') if isinstance(choice,dict) else None
        if not isinstance(ids,list) or not ids or any(not isinstance(k,str) or k not in rows for k in ids):
            flag(None,'取材判断未绑定本次原句');continue
        need=choice.get('need')
        why=choice.get('why')
        uses=choice.get('uses',[])
        if (not isinstance(why,str) or not why.strip() or need not in ('proof','real','motion','free','gap')
            or not isinstance(uses,list) or (need in ('free','gap') and uses)):
            flag(ids[0],'请区分实际取材、主动创作和待补项，写明观众能看到什么');continue
        discussed.update(ids)
        choices.append(dict(cues=ids,need=need,why=why))
        for k in ids:
            if need=='gap':flag(k,why)
        if need in ('free','gap'):continue
        located=set()
        for use in uses:
            k=use.get('cue') if isinstance(use,dict) else None
            if not isinstance(k,str) or k not in ids:flag(ids[0],'取样点与本组原句不符');continue
            try:
                if catalog is None:
                    index=clock.parent/'media.json'
                    if index.is_symlink() or not index.is_file():raise ValueError('缺本次素材索引')
                    items=read(index)['items']
                    if fingerprint(items)!=data.get('catalog'):raise ValueError('素材索引已变更')
                    catalog={x['id']:x for x in items}
                item=catalog[use['id']]
                samples.append(take(item,use,rows[k],need,root))
                located.add(k)
                if need=='proof':proven.add(k)
            except (OSError,ValueError,KeyError,TypeError) as e:
                flag(k,str(e) if type(e) is ValueError else '来源或时点无法复核')
        for k in ids:
            if k not in located:flag(k,'缺对应原句的取材凭据')
    unresolved=required-discussed
    for k in rows:
        if proof(rows[k]) and k not in proven:flag(k,'原话要求原件，不能改作场景或自由表达')
        elif k in unresolved:flag(k,'待核原句与实际画面，也可说明主动转用表演或图解的理由')
    report=dict(choices=choices,issues=issues,points=[x for _,x in samples],
        status='preview' if issues else 'review',review_required=True,
        revisit=[] if samples else ['没有登记可对照的照片或实拍。重看每处具体指代、环境与动作。若全靠表演或抽象表达更清楚，保留该选择并说明实际效果。'],
        check='逐项看来源和成片，再播放前后动作。样帧只能定位，不能证明采用、授权、身份或艺术质量。')
    return report,samples

def source_time(path,ms,cache):
    # Packet presentation times, rather than average fps, also handle reordered frames.
    if ms==0:return 0
    if path not in cache:
        fmt='matroska' if path.suffix.lower() in ('.mkv','.webm') else 'mov'
        raw=subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file','-f',fmt,
            '-select_streams','v:0','-show_entries','packet=pts_time:format=start_time','-of','json',str(path)])
        doc=json.loads(raw)
        origin=round(float(doc.get('format',{}).get('start_time',0))*1e6)
        cache[path]=sorted(round(float(p['pts_time'])*1e6)-origin for p in doc.get('packets',[]) if 'pts_time' in p)
    ts=cache[path]
    i=bisect.bisect_right(ts,ms*1000)-1
    if i<0:raise ValueError('取样早于画面起点')
    return max(0,ts[i])/1000

def still(path,ms,dest):
    ext=path.suffix.lower()
    fmt={'.webm':'matroska','.mkv':'matroska','.jpg':'image2pipe','.jpeg':'image2pipe',
         '.png':'image2pipe','.webp':'image2pipe'}.get(ext,'mov')
    seek=['-ss',f'{ms/1000:.6f}'] if ms else []
    subprocess.run(['ffmpeg','-v','error','-nostdin','-n','-protocol_whitelist','file','-f',fmt,*seek,
        '-i',str(path.resolve()),'-an','-frames:v','1','-vf','scale=480:-2','-q:v','3',str(dest.resolve())],check=True)
    if not dest.is_file() or not dest.stat().st_size:raise ValueError('未得到有效画面')

def pairs(master,report,samples):
    if not samples:return
    folder=master.parent/'material-stills'
    folder.mkdir(exist_ok=False);cache={}
    for i,(path,point) in enumerate(samples):
        try:
            a=folder/f'{i:04}-source.jpg';b=folder/f'{i:04}-film.jpg'
            point['source_pts_ms']=source_time(path,point['source_ms'],cache)
            still(path,point['source_pts_ms'],a)
            still(master,40*(point['at_ms']//40),b)
            point.update(source_frame=str(a.relative_to(master.parent)),film_frame=str(b.relative_to(master.parent)))
        except (ValueError,OverflowError,OSError,subprocess.CalledProcessError):
            report['status']='preview'
            report['issues'].append(dict(cue=point['cue'],start_ms=point['at_ms'],reason='未取得对照画面，需复查原件或取样点'))
