"""Build a reusable stock library from the narrative, using only controlled public topic slugs.
No raw phrase, local path, cast image or voice is sent. This adapter cannot provide evidence."""
import json,subprocess as sp,html,re,collections,concurrent.futures as futures,argparse
from pathlib import Path
from source import read,save,sha,fingerprint,probe
from stock import get,approved_page
HERE=Path(__file__).resolve().parent
TOPICS=read(HERE.parent/'references/search-topics.json')
EXTRA=read(HERE.parent/'references/public-tags.json')
VOCAB={**TOPICS,**EXTRA}
PUBLIC='https://mixkit.co/free-stock-video/'
PRECISE={'头球':'header|head','横梁':'goal','门将':'goalkeeper|keeper|goalie','守门员':'goalkeeper|keeper|goalie','射门':'kick|goal|shot','球迷':'crowd|fans|spectator','奖杯':'trophy|cup','看台':'stadium|bleacher|crowd|spectator','点球':'penalty','角球':'corner','禁区':'goal|penalty','球门':'nets?|goal','进球':'goal','积水':'puddle|ground|floor|pavement','欢呼':'cheer|fans?|celebrat','热身':'training|warm|stretch','传球':'pass|play','庆祝':'celebrat|cheer','防守':'defen|tackle|duel','前锋':'player|kick|dribbl|attac','球员':'player|playing','足球队':'team|game','草地':'grass|field|turf','场地':'field|court|stadium','比赛':'game|match|competi','教练席':'coach','队友':'team|playing','罚球':'penalty'}
NEGATIVE_NOUN=re.compile('没有(?=(?:'+ '|'.join(re.escape(k) for k in sorted({k for v in VOCAB.values() for k in v[0].split()}))+'))')
def subjects(t):
    """Keep the positive half of explicit X/Y corrections. Ambiguous questions stay in the script."""
    t=NEGATIVE_NOUN.sub('并非',t)
    return re.sub(r'(?<!是)(?:并不是|不是|并非|绝非|不属于|没有去过|没去过|没有见过|不讨论|不涉及|不谈|不讲|不展示|不拍|别放|别用|无需展示|不再使用)(?:(?!而是|说的是|实际是|换成|改成|要讲|[，。；：？！,;?!]).)*',' ',t)
def topics(doc):
    freq=collections.Counter();pairs={}
    for b in doc['beats']:
        if b.get('request')=='证据待核':continue
        positive=subjects(b['text'])
        for slug,(words,_,_) in VOCAB.items():
            labels=[k for k in words.split() if k in positive]
            if not labels:continue
            pairs.setdefault(slug,[]).append([b['id'],labels]);freq[slug]+=len(labels)
    # An ambiguous tag cannot justify choosing a specific collection.
    vague=set('人物 里面 外面 物品 场景 队伍 球队 球员 看台 比赛 赛场 运动 跑了 奔跑 跑出去 跑起来 观众 座位 现场 草地 队友 活动 选手 场地 时间 人们 工作 机器 结果'.split())
    for key in list(freq):
        if not any(w not in vague for _,words in pairs[key] for w in words):del freq[key]
    return [dict(topic=k,hits=pairs[k],weight=n,quota=min(13,1+int(n**.63))) for k,n in freq.most_common(7)]
def tagpage(slug):
    if slug not in VOCAB or not re.fullmatch('[a-z][a-z0-9-]{0,39}',slug):raise ValueError('无效公开分类')
    return PUBLIC+slug+'/'
def listing(slug):
    body=get(tagpage(slug),1800000).decode()
    urls=re.findall(r'/free-stock-video/([a-z0-9-]+-([0-9]+))/',body)
    return [dict(url=PUBLIC+key+'/',id=n) for key,n in dict.fromkeys(urls)]
def labels(slug,title):
    t=title.lower().replace('-',' ');words,include,exclude=VOCAB[slug]
    if not re.search(include,t) or re.search(exclude,t):return []
    anchors={**PRECISE,'玫瑰':'rose','百合':'lil(y|ies)','菊花':'chrysanthemum|daisy|daisies','花店':'shop|florist','插花':'florist|arrang','花束':'bouquet','纸币':'banknote|cash','硬币':'coin','沙丘':'dune','钱包':'wallet','高压线':'power line|high voltage','地球仪':'globe','书架':'shelf|shelves','电塔':'pylon|tower'}
    return [k for k in words.split() if k not in anchors or re.search(anchors[k],t)]
def describe(q):
    slug,req=q;k=approved_page(req)
    item=dict(id=k,topic=slug,page=req['url'])
    try:
        raw=get(req['url'],1500000).decode('utf8')
        src=f'https://assets.mixkit.co/videos/{k}/{k}-720.mp4'
        if not ('Mixkit Stock Video Free License' in raw and 'Mixkit Restricted License' not in raw and src in raw):
            raise ValueError('未确认 Free License 或文件链接')
        title=html.unescape(re.search(r'<meta property="og:title" content="([^"]+)"',raw)[1]).split(' - Free Stock Video')[0]
        if re.search('child|kid |kids|little boy|little girl|brand|screen|cartoon|animation|toy|miniature|celebrity|flag|young boy|young girl|little child|boy |toddler',title,re.I):raise ValueError('含不需要的对象或媒介')
        targets=labels(slug,title)
        if not targets:raise ValueError('标题语义不符')
        item.update(title=title,keywords=targets,license='https://mixkit.co/license/modal/videoFree/',rights='Mixkit Stock Video Free License',verified=False,kind='video',source='Mixkit · '+k,url=src)
    except Exception as e:item['reject']=str(e)[:120]
    return item
def order(items,need):
    remaining=items[:];used=collections.Counter()
    while remaining:
        def merit(x):
            words=x['keywords']
            return sum((1+min(4,need[w]))*(2 if w in PRECISE else 1)/(1+used[w]) for w in words)
        best=max(remaining,key=merit);remaining.remove(best);used.update(best['keywords'])
        yield best
def obtain(row,root,py):
    output=dict(row);f=root/('stock-'+row['id']+'.mp4')
    try:
        if f.exists() and not f.is_symlink():
            if not f.with_suffix('.receipt.json').is_file():raise ValueError('未签收下载不复用')
            old=read(f.with_suffix('.receipt.json'))
            if sha(f)!=old['sha256'] or old['page']!=row['page'] or old['topic']!=row['topic']:raise ValueError('缓存变化')
            return old
        k=approved_page(dict(url=row['page'],id=row['id']))
        if row['url']!=f'https://assets.mixkit.co/videos/{k}/{k}-720.mp4':raise ValueError('媒体地址不符')
        blob=get(row['url'],88000000)
        with f.open('xb') as w:w.write(blob)
        info=probe(f)
        if info['streams']!=['video'] or info['ms']<2650:raise ValueError('只用无声且足时长的视频')
        data=json.loads(sp.check_output([str(py),'-B',str(HERE/'stock_frame.py'),str(f)]))
        if not data.pop('ok'):raise ValueError('画幅、清晰度或运动不足')
        output.update(**data,**info,file=f.name,approved=True,role='场景示意')
        save(f.with_suffix('.receipt.json'),output)
    except Exception as e:output['reject']=str(e)[:140]
    return output
def produce(doc,root,py,online=False):
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    plan=topics(doc)
    tag=dict(input=doc['script_hash'],ontology=fingerprint(TOPICS),topics=plan)
    ext={r['topic']:EXTRA[r['topic']] for r in plan if r['topic'] in EXTRA}
    if ext:tag['additions']=fingerprint(ext)
    manifest=root/'collection.json';target=root/'approved.json'
    if manifest.exists():
        got=read(manifest)
        if got['plan']!=tag or fingerprint(read(target))!=got['catalog']:raise ValueError('稿件、取材或话题已变动，请使用新图库')
        return read(target)
    if target.exists():raise ValueError('已有素材表，请使用独立目录，原有资料按 local.json 提供')
    entries=read(root/'local.json') if (root/'local.json').exists() else []
    for item in entries:
        if not item.get('approved') or not item.get('rights') or not item.get('source'):raise ValueError('本机补充素材尚未核验')
    issues=[];seen={r['id'] for r in entries};catalog=[]
    if online:
        for step in plan:
            slug=step['topic'];goal=min(step['quota'],32-len(catalog))
            if goal<=0:break
            reqs=[]
            try:
                for q in listing(slug):
                    if q['id'] in seen:continue
                    if not labels(slug,q['url'].split('/')[-2]):continue
                    reqs.append((slug,q))
                    if len(reqs)>=min(25,goal*3+3):break
            except Exception as e:issues.append(dict(topic=slug,reject=str(e)[:130]));continue
            print('public topic',slug,'pages',len(reqs),flush=True)
            with futures.ThreadPoolExecutor(3) as pool:details=list(pool.map(describe,reqs))
            issues.extend(z for z in details if z.get('reject'))
            need=collections.Counter(w for _,words in step['hits'] for w in words)
            found=0
            from editorial import fit
            by_id={r['id']:r['text'] for r in doc['beats']}
            candidates=[z for z in details if not z.get('reject') and any(fit(by_id[k],z) for k,_ in step['hits'])]
            if not candidates:issues.append(dict(topic=slug,reject='无能支持原句情境的候选'))
            for info in order(candidates,need):
                item=obtain(info,root,py)
                if item.get('reject'):issues.append(item);continue
                seen.add(item['id']);catalog.append(item);found+=1
                print('ok',slug,item['id'],item['title'],item['in_ms'],flush=True)
                if found>=goal:break
    full=entries+catalog
    save(target,full);save(manifest,dict(plan=tag,catalog=fingerprint(full),online=online,downloaded=len(catalog),rejected=issues))
    return full
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--director',required=True);p.add_argument('--library',required=True);p.add_argument('--python',required=True);p.add_argument('--fetch',action='store_true')
    args=p.parse_args();d=read(args.director)
    if not args.fetch:print([(x['topic'],x['weight'],x['quota']) for x in topics(d)])
    else:print('available',len(produce(d,args.library,args.python,True)))
