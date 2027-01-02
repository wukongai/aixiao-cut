"""One narrative authority. Exchange local data with Video Factory, never run paths from a brief."""
import json,re,subprocess,sys
from pathlib import Path
from director import norm
from source import read,sha,fingerprint,save

def worker(home,request):
    home=Path(home).resolve(strict=True);py=home/'.venv/bin/python';src=home/'src'
    if not (src/'video_factory/studio/automatic.py').is_file() or not py.is_file():
        raise ValueError('未找到配置的原 Video Factory 制作台或 Python 环境')
    proc=subprocess.run([str(py),'-I','-B',str(Path(__file__).with_name('factory_host.py')),str(src)],
        input=json.dumps(request,ensure_ascii=False),text=True,capture_output=True,timeout=3600)
    if proc.returncode:
        reason=proc.stderr.strip().splitlines()
        raise ValueError('原工厂未完成，保留输入，不另换导演。'+(reason[-1][:160] if reason else str(proc.returncode)))
    return json.loads(proc.stdout)

def decode(path):
    raw=Path(path).read_text('utf-8-sig')
    if len(raw)>2000000:raise ValueError('编导包过大')
    if Path(path).suffix.lower()=='.json':b=json.loads(raw)
    else:
        import yaml
        b=yaml.safe_load(raw)
    if not isinstance(b,dict) or b.get('schema_version')!='video-brief/v1' or not b.get('brief_id') or not b.get('title'):raise ValueError('需要 video-brief/v1')
    lines=b.get('script',[])
    if not lines or any(not isinstance(r.get('text'),str) or not norm(r['text']) or not r.get('id') for r in lines):raise ValueError('原话缺失')
    ids=[str(r['id']) for r in lines]
    if len(ids)!=len(set(ids)):raise ValueError('原稿编号重复')
    board=b.get('storyboard',[])
    if board:
        order=[str(i) for s in board for i in s['script_ids']]
        if order!=ids or any(not s['script_ids'] for s in board) or len({int(s['shot']) for s in board})!=len(board):raise ValueError('已有分镜需按原话顺序完整覆盖，不自动猜测跳读或回放')
    return b

def intake(project,src,stage):
    b=decode(src);a=b.get('assets_ref',{}) or {}
    if not isinstance(a,dict):raise ValueError('原素材引用格式错误')
    if stage not in ('direct','bind') and any(v for k,v in a.items() if k!='voice_template'):
        raise ValueError('已有指定音轨或素材，需核实并绑定到授权工程，不能暗换为生成素材')
    gate=src.with_name('director-manifest.json')
    if gate.is_file() and read(gate).get('gate2_passed') is not True and stage not in ('direct','bind'):
        raise ValueError('原工厂编导仍待确认，保留在编排预览')
    from longfilm import freeze
    freeze(project/'upstream.json',dict(sha256=sha(src),brief=b))
    script=project/'manuscript.txt';text='\n'.join(r['text'] for r in b['script'])+'\n'
    if not script.exists():
        with script.open('x',encoding='utf8') as f:f.write(text)
    if script.read_text()!=text:raise ValueError('导入稿件已变化')
    return script

def role(label):
    for pattern,r in [('提问|开场|钩子|悬念','提问'),('步骤|拆解','步骤'),('操作|演示','操作'),('对比|对照|比较','对比'),('结论|总结','结论'),('收尾|收束|片尾','收尾')]:
        if re.search(pattern,label):return r
    return '解释'

def direct(text,out,home,kind,upstream=False):
    from longfilm import freeze
    old=read(out.parent/'upstream.json')['brief'] if upstream else None
    if not old and not home:return None
    cache=out/'factory-direction.json'
    signature=fingerprint([text,kind,old,str(home),sha(out/'cuts.json') if (out/'cuts.json').exists() else None])
    if cache.exists():
        r=read(cache)
        if r['input']!=signature or r['hash']!=fingerprint(r['guide']):raise ValueError('原编导计划或输入已变更')
        return r['guide']
    if old and old.get('storyboard'):
        lines={str(r['id']):r for r in old['script']};scenes=[]
        for row in old['storyboard']:
            ids=list(map(str,row['script_ids']));part=''.join(lines[i]['text'] for i in ids)
            brief=str(row.get('intent') or '');label=role(brief)
            scenes.append(dict(shot=int(row['shot']),ids=ids,text=part,role=label,title='',intent=brief,
                action='重点卡' if label in ('步骤','操作','结论') else '原画' if label in ('收尾','提问') else '延续'))
        guide=dict(authority='video-director',title=old['title'],scenes=scenes,template=old.get('template_hint'))
    elif home:
        cuts=read(out/'cuts.json') if (out/'cuts.json').exists() else {}
        cues=[dict(start=c['start']/1000,end=c['end']/1000,text=c['text']) for c in cuts.get('lines',[])]
        response=worker(home,dict(mode='direct',kind=kind,cues=cues,text=text,length=cuts.get('duration',0)/1000))
        cues=response['cues'];scenes=[]
        for i,s in enumerate(response['scenes'],1):
            part=''.join(x['text'] for x in cues[s['first']-1:s['last']])
            scenes.append(dict(shot=i,ids=[],text=part,role=s['role'],title=s['title'],intent=s['sub'],action=s['action']))
        guide=dict(authority='video-factory.studio',model=response['model'],title=response['title'],template=response['template'],scenes=scenes)
    else:return None
    if norm(''.join(s['text'] for s in scenes if s['text']))!=norm(text):raise ValueError('原厂分镜没有覆盖全部锁稿')
    # Re-slice the *original* to preserve punctuation omitted by native duration estimation.
    ix=0;bounds=[m.start() for m in re.finditer(r'[\u3400-\u9fffA-Za-z0-9]',text)]+[len(text)]
    for s in scenes:
        n=len(norm(s['text']))
        if not n:raise ValueError('空镜头文本')
        s.update(start=ix,end=ix+n,text=text[bounds[ix] if ix else 0:bounds[ix+n]].strip());ix+=n
    freeze(cache,dict(input=signature,hash=fingerprint(guide),guide=guide))
    return guide

def focus_phrase(r,s):
    """Prefer a literal noun phrase that explains the upstream intent. Never print generated claims."""
    from visual import parts
    title=norm(s.get('title',''));raw=r['text']
    if title and title in raw and 3<=len(title)<=11 and not re.search(r'第.{1,3}个|的话|其实|那么|你看|我们|怎么',title):return title
    candidates={}
    for chunk in re.split(r'[，。！？；：,.!?/\s]+',raw):
        units=parts(chunk)
        for i,(word,tag) in enumerate(units):
            if not (tag.startswith('n') or tag in ('vn','eng','i','nz')):continue
            for j in range(i,min(i+5,len(units))):
                w,t=units[j];group=units[i:j+1]
                if not (t.startswith('n') or t in ('vn','eng','i','nz')):continue
                piece=''.join(z for z,_ in group)
                if piece not in chunk or not 2<=len(piece)<=11 or re.search('时候|这个|那个|但是|其实|就是|怎么|一个|的话|东西|问题|大家',piece):continue
                if any(not (v.startswith('n') or v in ('vn','eng','a','d','uj','i','nz') or z=='的') for z,v in group):continue
                anchors=[z for z,v in group if z in title and len(z)>1]
                if not anchors:continue
                score=4*sum(len(z) for z in anchors)-.4*len(piece)+min(3,len(piece))
                candidates[piece]=max(candidates.get(piece,-100),score)
    import difflib
    common=difflib.SequenceMatcher(None,raw,title,autojunk=False).find_longest_match()
    run=raw[common.a:common.a+common.size].strip('的是了到把你我就有和')
    if len(run)>=3 and not re.search('那么|这个|其实|首先|然后|第.{1,3}个|的话|我们|大家|什么',run):
        candidates[run]=max(candidates.get(run,-100),len(run)*4.2)
    return max(candidates,key=candidates.get) if candidates else None

def steer(seq,guide):
    if not guide:return
    from rhythm import replace
    seq['narrative_authority']=guide['authority']
    for r in seq['shots']:
        s=next(v for v in guide['scenes'] if v['start']<=r['offset']<v['end'])
        if r['end']>s['end']:raise ValueError('细分越过了原编导的边界')
        hint={k:s[k] for k in ('shot','ids','role','action','title','intent')}
        r['guide']=hint
        r['why'].append('主编导 · '+s['role']+' / '+s['action'])
        if s['role']=='对比':r['feeling']='转折'
        if s['role'] in ('步骤','操作'):r['feeling']='推演'
        if s['role']=='收尾':r['feeling']='收束'
        if r['graphic'] in ('talk','quote','keyline','return') and not r.get('asset') and not r.get('tab'):
            if s['action'] in ('原画','还原','缓推','聚光'):
                replace(r,'talk',[],'full')
                r.pop('backword',None)
            elif s['action']=='重点卡':
                key=focus_phrase(r,s)
                if key:replace(r,'keyline',[key],'wide')
                elif s.get('title'):
                    replace(r,'talk',[],'full')
                    r['why'].insert(0,'未找到与主编导标题一致的原话重点，回看该句')
                    r['focus_unresolved']=True
        r['layer_hash']=fingerprint([r['layer_hash'],hint,r['graphic'],r['words']])

def project_back(root,home=None,revision=None):
    from longfilm import freeze
    root=Path(root);out=root/'output';base=out if revision is None else Path(revision)
    job=out/'timed/timeline.json' if revision is None else base/'timeline.json'
    seq=read(job);original=read(root/'upstream.json')['brief'] if (root/'upstream.json').is_file() else {}
    upstream=read(out/'factory-direction.json')['guide'] if (out/'factory-direction.json').is_file() else {}
    where=base/'factory';where.mkdir(exist_ok=True)
    lines=[];board=[];edits=[];scenes=[];loss=[];links=[];spans=seq['stage']['spans']
    for i,r in enumerate(seq['shots'],1):
        k=r['id'];g=r['graphic'];intent=r.get('intent',{});hint=r.get('guide',{})
        label=hint.get('role') or ('提问' if r.get('ask') else '收尾' if r.get('closing') else '操作' if g=='kinetic' else '步骤' if g=='card' else '解释')
        track=[a for a in spans if a['cue']==k]
        action=('重点卡' if g not in ('talk','cutaway','document') else '缓推' if track[-1]['zoom'][1]-track[0]['zoom'][0]>.025 else '原画')
        if g not in ('talk','card','keyline') or any(a['mode']!='full' for a in track):loss.append(dict(cue=k,actual=g,projection=action))
        edits.append(dict(role=label,action=action,image=0,card=action=='重点卡',spotlight=False))
        title=r['headline'] or r['text'][:9]
        scenes.append(dict(start=track[0]['first']/25,end=track[-1]['end']/25,title=title[:12],sub=r['text'][:30]))
        lines.append(dict(id=k,text=r['text'],note=label))
        board.append(dict(shot=i,script_ids=[k],intent=intent.get('aim',label)))
        links.append(dict(cue=k,upstream=hint.get('shot'),speech=[r['start'],r['stop']],display=[track[0]['first']*40,track[-1]['end']*40],graphic=g,role=label,action=hint.get('action')))
    meta=dict(schema_version='video-brief/v1',brief_id=original.get('brief_id') or 'talk-'+seq['input'][:12],title=original.get('title') or upstream.get('title') or scenes[0]['title'],source='transcript' if seq.get('recording') else 'raw',script=lines,storyboard=board,assets_ref={},template_hint='talking-head-topic-engine-v2')
    for k in ('track_id','business','source_article'):
        if original.get(k):meta[k]=str(original[k])
    if original.get('script'):
        meta.update(script=[dict(id=str(r['id']),text=r['text'],note=r.get('note')) for r in original['script']],source=original.get('source','raw'),assets_ref=original.get('assets_ref',{}),
                    storyboard=[dict(shot=int(s['shot']),script_ids=list(map(str,s['script_ids'])),intent=s.get('intent')) for s in original.get('storyboard',[])])
        if original.get('template_hint'):meta['template_hint']=original['template_hint']
    captions=[dict(start=x['start']/1000,end=x['stop']/1000,text=x['text']) for x in seq['captions']]
    draft=dict(template='talking-head-topic-engine-v2',scenes=scenes,direction=dict(edits=edits,captions=captions))
    check=worker(home,dict(mode='check',brief=meta,draft=draft)) if home else None
    movie=base/'film.mp4'
    record=dict(brief=fingerprint(meta),projection=fingerprint(draft),authority=upstream.get('authority','talking-head-pro'),checked=check,
        input=seq['input'],voice=seq['voice_sha'],sound=seq.get('reading_plan',{'authority':'camera' if seq.get('recording') else 'waveform'}),
        timeline=sha(job),movie=sha(movie) if movie.exists() else None,links=links,projection_loss=loss,
        warning='旧版可审字幕和限定动作。使用原时间轴回放多轨。未写入原工厂队列，未确认或发布。')
    freeze(where/'video-brief.json',meta);freeze(where/'studio-direction.json',draft);freeze(where/'sync.json',record)
    return record
