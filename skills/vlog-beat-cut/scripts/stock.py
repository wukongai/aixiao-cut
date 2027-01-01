"""Bridge to the host's native search tool. Never execute a result or follow a supplied URL."""
import argparse, json, os, re, subprocess as sp, tempfile, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from intake import plan_id
from scout import digest, SAFE, FF

PROVIDER='https://www.pexels.com/'
LICENSE=PROVIDER+'license/'
PAGE=re.compile(re.escape(PROVIDER)+r'(?:[a-z]{2}(?:-[a-z]{2})?/)?video/([a-zA-Z0-9-]*?)([0-9]{5,11})/?')
EXCLUDE=re.compile(r'(?:^|-)(?:animation|animated|3d-render|ai-generated|generated|cgi|motion-graphics|cartoon|illustration|digital-art)(?:-|$)')

def check(ok,reason):
    if not ok:raise ValueError(reason)

def read(f):
    check(f.is_file() and not f.is_symlink() and f.stat().st_size<=1000000,'备料文件无效或已移动。')
    return json.loads(f.read_text('utf8'))

def save(f,data):
    with f.open('x',encoding='utf8') as out:json.dump(data,out,ensure_ascii=False,indent=2,allow_nan=False)

def request(f,stage=False):
    p=read(f)
    check(p['key']==plan_id({k:v for k,v in p.items() if k!='key'}),'备料请求已变化，请重新检查。')
    if stage:
        cap=12 if p.get('pack')=='studio' and p['base']=='C' else 8
        minimum=1 if p.get('review_actions') and p['base']=='C' else 5
        check(p['status']=='local_ready' and not p['required'] and
              minimum<=len(p['local'])==p['target']<=cap,'仅可整理已够用的原片。')
        return p
    check(not p['local_only'] and p['status']=='needs_search' and p['required']>0 and p['queries'],'本次不允许搜片或已不需要补片。')
    return p

def results(plan,source):
    check(source['key']==plan['key'] and len(source['results'])==len(plan['queries']),'请使用本次检索结果。')
    index={}
    for words,row in zip(plan['queries'],source['results']):
        check(isinstance(row,list) and len(row)<=100,'原始结果应按检索词分组。')
        for n,url in enumerate(row):
            m=PAGE.fullmatch(url) if isinstance(url,str) else None
            if not m or EXCLUDE.search(m[1]):continue
            key=m[2]
            item=index.setdefault(key,dict(id=key,url=url,license=LICENSE,queries=[],score=0))
            if words not in item['queries']:
                item['queries'].append(words)
                matches=set(re.findall('[a-z]{3,}',words.lower())) & set(m[1].lower().split('-'))
                item['score']+=round((1+len(matches))/(n+1)**.5,3)
    return sorted(index.values(),key=lambda x:-x['score'])

def probe(f):
    cmd=['ffprobe','-v','error',*SAFE,'-select_streams','v:0','-show_entries','stream=width,height,duration:format=duration','-of','json',f]
    d=json.loads(sp.check_output(cmd,timeout=20,stderr=sp.PIPE))
    s=d['streams'][0]; w,h=s['width'],s['height']
    sec=float(s.get('duration') or d['format']['duration'])
    check(720<=min(w,h) and w*h<=34000000 and 2.4<=sec<=180,'分辨率或时长不合要求')
    return dict(width=w,height=h,seconds=round(sec,4))

def download(k,tmp):
    # Follow only this provider's HTTPS redirects. Never log a temporary URL.
    check(re.fullmatch('[0-9]{5,11}',k),'无效来源编号。')
    url=PROVIDER+'download/video/'+k+'/'
    for _ in range(5):
        parts=urlsplit(url)
        check(parts.scheme=='https' and parts.netloc in ('www.pexels.com','videos.pexels.com')
              and not re.search(r'[\s\\\x00-\x1f\x7f]',url),'外部跳转不在允许范围。')
        step=sp.run(['curl','-q','-fsS','--retry','2','--retry-delay','2','--proto','=https',
            '--max-filesize','196000000','--connect-timeout','12','--max-time','105',
            '-o',tmp,'-w','%{http_code}\\n%{redirect_url}','--url',url],
            check=True,capture_output=True,timeout=223,text=True)
        code,_,redirect=step.stdout.partition('\n')
        if code=='200':return
        check(code in ('301','302','303','307','308') and redirect,'素材暂不可用。')
        url=redirect
    raise ValueError('跳转次数过多。')

def collect(item,root,cache):
    k=item['id']
    dest=root/(k+'.mp4')
    try:
        hit=False
        # Only reuse a clip whose provider URL and digest are both in the cache receipt.
        if cache and (cache/'stock.json').is_file():
            prior=read(cache/'stock.json')['items']
            cached=cache/(k+'.mp4')
            hit=any(x.get('id')==k and x.get('url')==item['url'] and x.get('sha') and
                    cached.is_file() and not cached.is_symlink() and x['sha']==digest(cached) for x in prior)
        if hit:shutil.copyfile(cached,dest)
        else:
            with tempfile.TemporaryDirectory(dir=root) as folder:
                tmp=Path(folder)/'incoming.mp4'
                download(k,tmp)
                check(0<tmp.stat().st_size<=196000000,'文件体积超限')
                probe(tmp)
                os.replace(tmp,dest)
        meta=probe(dest)
        # Stills for review only. No candidate audio is mixed into the edit.
        vf='fps='+str(8/meta['seconds'])+',scale=-2:165,tile=4x2:padding=3'
        sp.run([*FF,*SAFE,'-i',dest,'-an','-vf',vf,'-frames:v','1','-q:v','3','-n',root/(k+'.jpg')],
               capture_output=True,check=True,timeout=140)
        check((root/(k+'.jpg')).is_file(),'未生成预览')
        return dict(item,**meta,sha=digest(dest),cache=bool(hit))
    except (OSError,ValueError,KeyError,IndexError,TypeError,sp.SubprocessError) as exc:
        return dict(item,error='获取或解码失败，请换源或重试。'+type(exc).__name__)

def fetch(a,p):
    found=results(p,read(a.hits))
    selected=[x for x in found if not a.choose or x['id'] in a.choose][:12]
    check(selected,'没有可用实拍，换用相近的公开场景词再搜。')
    if a.choose:check(len(set(a.choose))==len(selected),'只能选用本次结果中的有效视频，单轮最多 12 条。')
    if not a.apply:return dict(status='preview',total=len(found),choices=selected)
    root=fresh(a.out)
    with ThreadPoolExecutor(3) as pool:
        items=list(pool.map(lambda i:collect(i,root,a.cache),selected))
    report=dict(key=p['key'],items=items)
    save(root/'stock.json',report)
    ok=[x['id'] for x in items if 'sha' in x]
    return dict(status='review' if ok else 'needs_search',available=ok,failed=[x['id'] for x in items if 'error' in x])

def fresh(path):
    check(path and not path.is_symlink() and not path.exists(),'请使用新的隔离目录。')
    path=path.resolve()
    home=Path(__file__).resolve().parents[1]
    check(path!=home and home not in path.parents,'输出必须放在 Skill 之外。')
    path.mkdir(parents=True,exist_ok=False)
    return path

def main():
    parser=argparse.ArgumentParser(description='实拍候选获取、复核和入选')
    parser.add_argument('--request',type=Path,required=True)
    parser.add_argument('--hits',type=Path)
    parser.add_argument('--choose',nargs='+')
    for opt in ('out','cache','media','selection'):parser.add_argument('--'+opt,type=Path)
    parser.add_argument('--pool',type=Path,action='append',default=[])
    parser.add_argument('--stage-local',action='store_true')
    for opt in ('apply','approved'):parser.add_argument('--'+opt,action='store_true')
    a=parser.parse_args()
    try:
        check(not a.apply or a.approved,'本地制作授权后才能取片或生成文件。')
        p=request(a.request,a.stage_local)
        if a.stage_local:check(not (a.selection or a.pool or a.hits or a.choose),'只整理本地实拍，不能带入外部镜头。')
        if a.selection or a.stage_local:
            from assembly import prepare
            result=prepare(a,p)
        else:
            check(a.hits,'先让宿主使用本次公开关键词检索。')
            result=fetch(a,p)
    except (OSError,KeyError,ValueError,TypeError,IndexError,AttributeError,sp.SubprocessError) as err:
        result=dict(status='needs_input',reason=str(err)[:190] if isinstance(err,ValueError) else '请检查本批来源、文件与可写目录。')
    print(json.dumps(result,ensure_ascii=False))
    return 2 if a.apply and result['status'] in ('needs_input','needs_search') else 0

if __name__=='__main__':raise SystemExit(main())
