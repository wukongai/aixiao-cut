"""User-approved tastes separate from project feedback and identity-bearing shots."""
import argparse,subprocess as sp,re
from pathlib import Path
from source import read,save,sha,fingerprint
import identity

def learn(root,cue,out,reason,verdict,note='',base=None,approve=False):
    if not approve:raise ValueError('仅在用户点名保存偏好时建立记录')
    if verdict not in ('喜欢','避开') or not reason.strip() or len(reason)>180:raise ValueError('记录好恶和一句具体原因')
    file=root/'output/timed/timeline.json';video=root/'output/film.mp4'
    qa=read(root/'review/quality.json')
    if sha(video)!=qa['movie'] or sha(file)!=qa['timeline']:raise ValueError('只学习已对位的版本')
    d=read(file)
    row=next((r for r in d['shots'] if r['id']==cue),None)
    if not row:raise ValueError('没有这个镜头')
    from stills import pick
    frame=dict(pick(d))[cue]
    prefs=identity.load(base) if base else {}
    if verdict=='喜欢':
        prefs.update(identity.options(d,row))
        palette=d.get('production',{}).get('palette',{})
        if palette.get('accent'):prefs.setdefault('accent',palette['accent'])
        if row['graphic']=='card':prefs.setdefault('card','磨砂')
    if note:prefs=identity.parse(note,prefs)
    if prefs:identity.checked(prefs)
    out.mkdir(parents=True,exist_ok=False)
    # Personal reference never travels in the reusable appearance file.
    pic=out/'对照.jpg'
    sp.run(['ffmpeg','-v','error','-n','-ss',str(frame/25),'-i',str(video),'-frames:v','1','-vf','scale=-2:480',str(pic)],check=True)
    if not pic.is_file() or pic.stat().st_size<500:raise ValueError('缺少对照帧')
    save(out/'本期意见.json',dict(movie=qa['movie'],cue=cue,frame=frame,reference=sha(pic),verdict=verdict,why=reason))
    if prefs:identity.store(prefs,out/'外观.json')
    spans=[s for s in d['stage']['spans'] if s['cue']==cue and not s['lead']]
    result=dict(taste=verdict,style=bool(prefs),type=d['method'],motion=list(dict.fromkeys(
        e['operation'] for e in (row.get('intent') or {}).get('events',[]))),
        framing=list(dict.fromkeys(s['mode'] for s in spans)),
        continuity=bool((row.get('intent') or {}).get('handoff')))
    save(out/'方法.json',result)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('--cue',required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--verdict',choices=['喜欢','避开'],required=True);p.add_argument('--reason',required=True)
    p.add_argument('--approved',action='store_true',dest='approve');p.add_argument('--note',default='');p.add_argument('--base')
    print(learn(**vars(p.parse_args())))
