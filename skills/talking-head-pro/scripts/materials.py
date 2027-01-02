"""Asset requests and local fulfillment are separate. No remote URL is accepted as a file."""
from pathlib import Path
from source import read,probe,sha
import math
USES={'DOC':'evidence','CHAIN':'context','PRODUCT':'product'}
MEDIA={'evidence':{'document','source'},'context':{'stock','original','illustration'},'product':{'product','original'},'diagram':{'diagram','illustration'}}
def requests(story):
    tasks=[]
    for c in story:
        use=c.get('use') or USES.get(c['rule'])
        if not use:continue
        if use not in MEDIA:raise ValueError('未知素材用途 '+use)
        tasks.append(dict(id=c['id'],use=use,subject=c.get('subject',c['title']),
           query=c.get('query',c['title']+{'product':' 产品细节 实拍','context':' 现场 footage','diagram':' 原理示意','evidence':' 原始文件 统计表 site:gov.cn'}[use]),
           desired=c.get('asset'),ms=c['end']-c['start'],alt='回主讲，缺证据不编造' if use=='evidence' else '撤下该素材，回主讲或有依据的示意图',
           brief=c.get('brief',c['action']),focus=c.get('focus')))
    return tasks
def resolve(tasks,library):
    catalog=read(library) if library else []
    lookup={r['id']:r for r in catalog}
    if len(lookup)!=len(catalog):raise ValueError('素材 ID 重复')
    bindings={};pending=[];cache={}
    for req in tasks:
        key=req['id'];why=[]
        for item in sorted(catalog,key=lambda it:(not it.get('own'),it['id'])):
            if req['desired'] and item['id']!=req['desired']:continue
            if req['subject'] not in item['subjects']:continue
            def fail(msg):why.append([item['id'],msg])
            if not item.get('verified') or not item.get('rights') or not item.get('source') or item['kind'] not in MEDIA[req['use']]:
                fail('未完成画面、来源、用途或可用权核对');continue
            if req['use'] in ('evidence','product') and (item.get('generated') or not item.get('locator')):
                fail('生成内容或缺原始位置');continue
            p=Path(item['file'])
            root=Path(library).resolve().parent
            p=(root/p).resolve()
            if not p.is_relative_to(root) or not p.is_file():
                fail('素材未入库');continue
            try:
                if p not in cache:cache[p]=probe(p)
                meta=cache[p]
            except Exception:
                fail('媒体探测失败');continue
            if 'video' not in meta['streams'] or (item.get('sha256') and item['sha256']!=meta['sha256']):
                fail('素材无画面或文件已变');continue
            start=item.get('in',0);stop=item.get('out',meta['ms'])
            if meta['ms'] and not (0<=start<stop<=meta['ms'] and stop-start>=req['ms']):
                fail('选段超界或动作时长不足');continue
            if not meta['ms'] and p.suffix.lower() not in ('.png','.jpeg','.jpg','.webp'):
                fail('未知时长');continue
            focus=req.get('focus') or item.get('focus')
            if focus:
                x,y,w,h=focus
                if not(0<=x<x+w<=1 and 0<=y<y+h<=1):raise ValueError('证据框超界')
            bindings[key]=dict(asset=item['id'],file=str(item['file']),sha256=meta['sha256'],source=item['source'],
                kind=item['kind'],rights=item['rights'],locator=item.get('locator',''),start=start,end=start+req['ms'],
                image=not meta['ms'],use=req['use'],focus=focus,mark='场景示意' if req['use'] in ('context','diagram') else '资料来源')
            break
        if key not in bindings:pending.append(dict(request=req,reasons=why or [['','没有符合用途的文件']]))
    return bindings,pending
