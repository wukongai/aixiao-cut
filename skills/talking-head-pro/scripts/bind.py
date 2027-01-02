"""Bind an authored show with the approved stock list and the timing verdict for this take."""
from pathlib import Path
import argparse
from source import read,save,probe,fingerprint
from score import scoped
def bind(path,lines,out,review):
    path=Path(path).resolve();root=path.parent
    d=read(path);d['lines']=lines
    raw=read(scoped(root,lines))
    media=probe(scoped(root,d['voice']['file']))
    if media['sha256']!=raw['media']['sha256']:raise ValueError('旁白与文字不同源')
    for key in ['voice','music']:
        if key in d:
            m=d[key]
            h=probe(scoped(root,m['file']))['sha256']
            if m.get('sha256',h)!=h:raise ValueError('声音文件已变')
            m['sha256']=h
    if 'stock' in d:
        book=scoped(root,d.pop('stock'));library=read(book)
        lookup={r['id']:r for r in library};d.setdefault('assets',{})
        for key,approval in d.pop('approved_stock').items():
            v=lookup[key]
            if v.get('error') or not approval.strip():raise ValueError('未核验的选段 '+key)
            d['assets'][key]={**v,'verified':True,'kind':'stock','file':str((book.parent/v['file']).relative_to(root)),'locator':approval}
    if review:
        verdict=read(scoped(root,review))
        if not verdict['reason'] or not verdict['approved'] or verdict['digest']!=fingerprint(raw):raise ValueError('听校记录不对应本次对齐稿')
        d['speech_review']=fingerprint([media['sha256'],[[v['start'],v['end'],v['text']] for v in raw['lines']]])
    d['transcript_id']=fingerprint([[v['id'],v['text'],v['start'],v['end']] for v in raw['lines']])
    if Path(out).resolve().parent!=root:raise ValueError('已绑定节目另存至制作单同目录')
    save(out,d)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ['spec','lines','out']:p.add_argument('--'+k,required=True)
    p.add_argument('--review')
    a=p.parse_args();bind(a.spec,a.lines,a.out,a.review)
