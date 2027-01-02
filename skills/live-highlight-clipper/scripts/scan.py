"""整场取证。只缓存原声转写、画面和初选，不缓存编辑决策或成片。"""
from input_media import *
from concurrent.futures import ThreadPoolExecutor
from speech_pass import transcribe
from director import direct
from finishing import finish

def engine():
    code=Path(__file__).resolve().parent
    names=['alignment.py','director.py','finishing.py','input_media.py','inspect.swift',
           'judging.py','speech_pass.py','studio.py','scan.py']
    return {n:digest(code/n) for n in names}

def scan(src,dest):
    meta=info(src)
    require(meta['seconds']>=10,'素材不足十秒')
    dest.mkdir(parents=True,exist_ok=False)
    e=dest/'过程';e.mkdir()
    head=dict(input=src.name,sha256=digest(src),media=meta,scripts=engine(),external_cuts=False,external_subtitles=False)
    dump(dest/'输入.json',head)
    print('整场扫描',meta,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(transcribe,src,e,meta['seconds'])
        b=pool.submit(vision,src,e,meta)
        rows,v=a.result(),b.result()
    cover=read(e/'覆盖.json')
    require(not cover['uncovered_seconds'] and abs(cover['seconds']-meta['seconds'])<1.5,'转写未覆盖整场')
    require(v['engine']=='vision','本机视觉识别失败，不能核查历史价格')
    direct(rows,v,meta,e,src)
    ranked=read(e/'候选排序.json') if (e/'候选排序.json').exists() else []
    raw=[{k:y for k,y in x.items() if k!='selected'} for x in ranked]
    picked=finish(raw,rows,src,e)
    dump(e/'候选.json',picked)
    files=['转写.json','画面.json','覆盖.json','候选.json']
    dump(dest/'完整性.json',dict(source=head['sha256'],files={n:digest(e/n) for n in files}))
    print('整场候选已生成',len(picked),flush=True)

def load_scan(src,dest):
    e=dest/'过程'; head=read(dest/'输入.json'); lock=read(dest/'完整性.json')
    require(head['sha256']==lock['source']==digest(src) and head['media']==info(src),'原片改变，需重新扫描')
    require(head['scripts']==engine(),'分析器版本已变，请重新扫描')
    for n in ['转写.json','画面.json','覆盖.json','候选.json']:
        require(digest(e/n)==lock['files'][n],'候选或转写有改动，需重新扫描')
    return head,read(e/'转写.json'),read(e/'画面.json'),read(e/'候选.json')
if __name__=='__main__':
    import sys
    scan(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
