"""Public stock adapter. Use only on approved Mixkit Free video pages. Inspection is separate."""
import argparse,subprocess as sp,json,re,sys
from pathlib import Path
from source import read,save,probe
def get(url,limit):
    return sp.check_output(['curl','-q','-fsS','--max-time','50','--max-filesize',str(limit),'--proto','=https',url])
def approved_page(req):
    prefix='https://mixkit.co/free-stock-video/'
    if not req['url'].startswith(prefix):raise ValueError('只支持指定的公开素材页')
    r=re.fullmatch(r'[a-z0-9-]+-([0-9]+)/',req['url'][len(prefix):])
    if not r or r[1]!=req['id']:raise ValueError('只支持指定的公开素材页')
    return r[1]
def fetch(rows,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    results=[]
    for req in rows:
        p=req['url']
        k=approved_page(req)
        item=dict(id=k,page=p,keywords=req['keywords'],verified=False)
        results.append(item)
        try:
            page=get(p,1300000).decode('utf8')
            src=f'https://assets.mixkit.co/videos/{k}/{k}-720.mp4'
            if not ('Mixkit Stock Video Free License' in page and 'Mixkit Restricted License' not in page and src in page):
                raise ValueError('缺免费使用标识或下载链接')
            path=out/(k+'.mp4')
            with path.open('xb') as fd:fd.write(get(src,95000000))
            info=probe(path)
            if not info['ms'] or info['streams']!=['video']:raise ValueError('仅接收无声视频')
            item.update(info,file=path.name,source='Mixkit · '+k,rights='Mixkit Stock Video Free License',license='https://mixkit.co/license/modal/videoFree/')
            sp.run(['ffmpeg','-v','error','-n','-i',str(path),'-vf',f"fps=12000/{info['ms']},scale=224:126,tile=4x3",'-frames:v','1',str(out/(k+'.jpg'))],check=True)
        except Exception as e:item['error']=str(e)[:180]
    save(out/'stock.json',results)
    print([(r['id'],r.get('ms'),r.get('error','')) for r in results])
    if any('error' in r for r in results):sys.exit(2)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--list',required=True);p.add_argument('--out',required=True);p.add_argument('--fetch',action='store_true')
    a=p.parse_args();rows=read(a.list)
    for x in rows:approved_page(x)
    if a.fetch:fetch(rows,a.out)
    else:print(json.dumps([x['url'] for x in rows]))
