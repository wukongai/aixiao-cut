"""一句话入口。已有扫描只经显式选择且原片、版本、分析结果均匹配才允许复用。"""
import argparse,html,json,re,sys,time,shutil,subprocess,os,itertools
from datetime import datetime
from pathlib import Path
from input_media import require,digest,info,read,dump,stamp,model_root
from scan import scan,load_scan
from editing import shortlist,compile_plan,stale,different
from packaging_stage import package,check,locate,select

ORDINAL=re.compile(r'第\s*([0-9]+|[零一二两三四五六七八九十百千]+)\s*(?:条|个|段|支|号)')
def choices(text):
    digits='零一二三四五六七八九'
    def number(x):
        if x.isdecimal():return int(x)
        x=x.replace('两','二')
        if len(x)==1 and x in digits:return digits.index(x)
        require(re.fullmatch('[一二三四五六七八九]?十[一二三四五六七八九]?',x),'候选编号请用数字')
        a,b=x.split('十')
        return 10*(digits.index(a) if a else 1)+(digits.index(b) if b else 0)
    return [number(x) for x in ORDINAL.findall(text)]

def request(text):
    text=text.strip()
    require(not re.search('发到|发抖音|自动发布|合成主播|克隆|伪造|假下单|剪掉限制|去掉限制|改口型',text),'仅剪原声，不代发或修改事实')
    shop=bool(re.search('带货|商品|卖货|好物|成交',text))
    story=bool(re.search('故事|金句|观点|访谈|语录',text))
    require(not (shop and story),'请选一种类型，或直接说高光让程序混合选片')
    kind='commerce' if shop else 'story' if story else 'auto'
    m=re.search(r'([0-9]+|[零一二两三四五六七八九十百千]+)\s*(?:条|个|段|支)',ORDINAL.sub('',text))
    require(not m or m[1].isdecimal() or len(m[1])==1 and m[1] not in '百千','一次请选 1 至 10 条')
    num='零一二三四五六七八九十'
    count=(int(m[1]) if m[1].isdecimal() else num.index(m[1].replace('两','二'))) if m else (4 if kind=='auto' else 2)
    require(1<=count<=10,'一次请选 1 至 10 条')
    stage='finish'
    # 先去掉被否定的停点，后面的肯定请求仍然生效。
    text=re.sub(r'(?:不需要|不要|不用|无需|不必|别|不想)\s*(?:先|只)?(?:给我|让我)?'
                r'(?:看|给|确认|列出?|停在|出|选)?\s*(?:候选切点|候选片段|候选|切点|时间码|净片|净剪|二剪|等我选)','',text)
    if re.search(r'(?:先看|先给|只看|只要|停在|先列|列出|只出|只列|先确认|先选).{0,12}(?:候选|切点|时间码)|确认切点|等我选',text):stage='candidates'
    elif re.search(r'(?:只|先|停在|到).{0,7}(?:净片|净剪|二剪)|不要包装|不包装',text):stage='clean'
    return kind,count,stage

def source(path):
    p=path.expanduser()
    if p.is_dir():
        files=sorted(q for q in p.iterdir() if q.is_file() and not q.is_symlink() and not q.name.startswith('.') and q.suffix.lower() in ('.mp4','.mov','.mkv','.webm','.m4v','.flv','.avi','.ts'))
        require(len(files)==1,'请提供一个有声视频，目录有多条时只需指明文件')
        p=files[0]
    require(p.is_file(),'未找到本地原片')
    return p.resolve()

def index(out,receipt):
    cards=[]
    for clip in receipt['results']:
        file=html.escape(clip['file'],quote=True)
        rows=' · '.join(' – '.join(stamp(t/1000)[:-4] for t in x['source_ms']) for x in clip['edits'])
        cards.append(f'<article><video src="{file}" controls playsinline preload="metadata"></video><h2>{html.escape(clip["topic"])}</h2><p>{clip["style"]}　{clip["duration"]:.2f} 秒</p><p>原片 {rows}</p><a href="{file}">打开 MP4</a></article>')
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>直播精选</title><style>body{font:16px/1.6 system-ui;max-width:1080px;padding:3vw;margin:auto;color:#f6f6f2;background:#151518}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(296px,100%),1fr));gap:32px}h2{margin:14px 0 4px}article{max-width:415px}video{display:block;background:#111;width:100%;aspect-ratio:9/16;border-radius:12px}p{margin:6px 0;color:#c7c7c7}a{color:#ffd878;text-underline-offset:4px}</style>'''
    page+=f'<h1>直播精选　{len(cards)} / {receipt["count"]}</h1><main>'+''.join(cards)+'</main><p><a href="运行.json">查看选段与运行记录</a></p><script>for(let v of document.querySelectorAll("video"))v.onplay=()=>{for(let x of document.querySelectorAll("video"))if(v!=x)x.pause()}</script></html>'
    with (out/'看成片.html').open('x',encoding='utf8') as f:f.write(page)

def main(args):
    kind,count,stop=request(args.request)
    if args.stop_after:stop=args.stop_after
    src=source(args.video)
    out=args.out.expanduser().resolve() if args.out else src.parent/(src.stem+'-切片-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    require(not out.exists(),'输出目录已存在，拒绝覆盖')
    if args.resume and not args.pick:args.pick=choices(args.request)
    if args.pick:require(args.resume and all(x>0 for x in args.pick) and len(set(args.pick))==len(args.pick),'选编号时需要同场候选且编号不重复')
    if args.pick:
        require(len(args.pick)<=10,'一次最多确认 10 个编号')
        count=len(args.pick)
    meta=info(src);start=time.monotonic()
    require(meta['seconds']>=10,'视频过短')
    if stop=='finish':locate()
    out.mkdir(parents=True)
    doc=dict(request=args.request,kind=kind,count=count,stop=stop,results=[],skips=[],status='运行中',resumed=bool(args.resume),source=src.name)
    try:
        prior=args.resume.resolve() if args.resume else out
        cache=prior/'扫描' if not args.resume or (prior/'扫描').exists() else prior
        if not args.resume:scan(src,cache)
        head,rows,v,candidates=load_scan(src,cache)
        doc.update(sha256=head['sha256'],duration=head['media']['seconds'],rows=len(rows),coverage=read(cache/'过程/覆盖.json')['uncovered_seconds'])
        pool=shortlist(candidates,rows,kind)
        if args.pick:
            table={i['candidate']:i for i in pool}
            require(all(n in table for n in args.pick),'编号不存在或与目标类型不符')
            pool=[table[n] for n in args.pick]
        options=[dict(id=x['candidate'],type=x['category'],topic=x['topic'],start=stamp(x['start']),end=stamp(x['end']),opening=x['opening'],ending=x['ending']) for x in pool]
        dump(out/'候选切点.json',options)
        print('匹配到',len(pool),'个候选',flush=True)
        if stop=='candidates':
            if args.resume:
                # 让候选页所在目录始终可以独立续做，不接受来自项目的脚本和重定向路径。
                clone=out/'扫描';(clone/'过程').mkdir(parents=True)
                for f in ('输入.json','完整性.json','过程/候选.json','过程/转写.json','过程/画面.json','过程/覆盖.json'):
                    shutil.copyfile(cache/f,clone/f)
            doc.update(status='等待选片' if options else '没有匹配的候选',candidates=options)
            print(json.dumps(options[:count],ensure_ascii=False))
            return 0 if options else 3
        lib=model_root()/('lib-%d.%d'%sys.version_info[:2])
        if lib.is_dir():sys.path.append(str(lib))
        from clean import clean,read_labels
        selected=[];clips=out/('成片' if stop=='finish' else '净片');clips.mkdir()
        if kind=='auto':
            # 混合请求尽量避免前几条都属同类。
            pool=[q for pair in itertools.zip_longest(*[[x for x in pool if x['category']==t] for t in ('commerce','story')]) for q in pair if q]
        for it in pool:
            if len(selected)>=count:break
            n=it['candidate']
            if any(not different(it,p) for p in selected):
                doc['skips'].append(dict(id=n,reason='与入选片段同主题或过近'));continue
            folder=out/'工程'/f'{n:02d}';folder.mkdir(parents=True)
            print('开始二剪',n,it['topic'],flush=True)
            fixed=[dict(x,s=it['corrections'].get(str(x['i']),x['s'])) for x in rows]
            try:
                visual=v
                if it['category']=='commerce':
                    detail=read_labels(src,it)
                    dump(folder/'画面复核.json',detail)
                    visual=dict(v,frames=v['frames']+detail)
                parts,plan=compile_plan(it,fixed,visual,head,folder)
                dump(folder/'二剪.json',plan)
                movie=clean(src,folder,fixed,parts,head['media'])
                cut=read(movie.with_name('音画.json'))
                require(not any(stale(x) for x in movie.with_suffix('.srt').read_text().splitlines() if '-->' not in x and not x.isdecimal()),'字幕仍有促销信息')
                if stop=='finish':
                    print('自动调用 talking-head-pro',select(it),flush=True)
                    film=package(movie,folder,it)
                    qa=check(film,movie)
                    route=folder/('口播重制' if (folder/'重制原因.json').exists() else '')/'包装路由.json'
                    style=select(it)[-1]
                    qa['packaging']=read(route)
                else:
                    from clean import verify_price
                    verify_price(movie)
                    film=movie;qa=dict(sha256=digest(movie));style='原声净片'
                target=clips/('%02d-%s.mp4'%(len(selected)+1,'带货' if it['category']=='commerce' else '故事金句'))
                name=plan.get('sku') or {}
                result=dict(id=n,topic=name.get('label') or it['topic'],category=it['category'],file=str(target.relative_to(out)),duration=info(film)['seconds'],
                        edits=cut['edits'],style=style,quality=qa,recut=plan,stage=stop)
                dump(target.with_suffix('.json'),result)
                shutil.copyfile(movie.with_suffix('.srt'),target.with_suffix('.srt'))
                shutil.copyfile(film,target)
                selected.append(it);doc['results'].append(result)
                print('导出',target.name,flush=True)
            except (ValueError,RuntimeError,subprocess.CalledProcessError) as err:
                reason=str(err)[:330]
                doc['skips'].append(dict(id=n,reason=reason))
                print('跳过',n,reason,flush=True)
                if isinstance(err,RuntimeError) and any(x in reason for x in ['字形编译失败','ModuleNotFoundError','解释器不可用']):raise
        doc['status']='已完成' if len(selected)==count else ('数量不足' if selected else '无可交付片段')
        if selected:index(out,doc)
        return 0 if count==len(selected) else 3
    except Exception as ex:
        doc.update(status='运行中断',error=str(ex)[:400]);raise
    finally:
        doc['seconds']=round(time.monotonic()-start,2)
        dump(out/'运行.json',doc)
        print(doc['status'],out,flush=True)

def cli():
    p=argparse.ArgumentParser(description='一条指令自动选片、二剪、口播包装。')
    p.add_argument('video',type=Path,help='视频或含一条回放的文件夹')
    p.add_argument('--request',default='用 live-highlight-clipper 挑选整场高光')
    p.add_argument('--out',type=Path)
    p.add_argument('--stop-after',choices=('candidates','clean','finish'))
    p.add_argument('--resume',type=Path,help='同场的候选工程，原片及扫描指纹必须一致')
    p.add_argument('--pick',nargs='+',type=int,help='可选确认的编号，未指定自动选择')
    args=p.parse_args()
    try:return main(args)
    except (OSError,ValueError,ImportError,RuntimeError,subprocess.CalledProcessError) as ex:
        print('未完成：',ex,file=sys.stderr);return 2
if __name__=='__main__':sys.exit(cli())
