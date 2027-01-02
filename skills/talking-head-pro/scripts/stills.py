"""Sample the real compositor at one settled state per shot without encoding a movie."""
import sys
from pathlib import Path
from source import read,sha,save,fingerprint
def pick(seq):
    track=seq['stage']['spans']
    for row in seq['shots']:
        spans=[s for s in track if s['cue']==row['id']]
        target=max(spans,key=lambda s:(not s['lead'],s['end']-s['first']))
        a=target['first'];b=target['end']
        ready=(row.get('reading') or {}).get('complete',0)
        f=max((a+b)//2,(ready+79)//40)
        yield row['id'],min(b-1,f)
def samples(root):
    import cv2,chapter_render
    from sequence import library
    root=Path(root);out=root/'output';timed=out/'timed';job=timed/'timeline.json'
    d=read(job);idx=root/'assets'/read(out/'media.json')['index']
    if idx.resolve().parent!=(root/'assets').resolve() or fingerprint(library(idx))!=d['catalog']:raise ValueError('试画使用的素材与编排不符')
    if not d.get('recording'):raise ValueError('缺真实出镜表演，不能交真人定帧')
    if sha(timed/'camera.mp4')!=read(timed/'binding.json')['camera']:raise ValueError('原片底轨已改变')
    dest=root/'stills';dest.mkdir(exist_ok=True)
    key=dest/'index.json'
    if key.is_file():
        data=read(key)
        if data['timeline']!=sha(job) or any(sha(root/r['file'])!=r['sha'] for r in data['frames']):raise ValueError('静帧或时间轴已变更')
        return
    chapter_render.init(job,idx,timed,None)
    records=[]
    for cue,f in pick(d):
        pix=chapter_render.film.frame(f)
        h,w=pix.shape[:2];ratio=810/max(h,w)
        im=cv2.resize(pix,(round(w*ratio),round(h*ratio)),interpolation=cv2.INTER_AREA)
        path=dest/(cue+'.jpg')
        ok,blob=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,91])
        if not ok:raise ValueError('无法编码试画')
        if path.exists():
            if path.read_bytes()!=blob.tobytes():raise ValueError('试画目录中有不同版本')
        else:
            with path.open('xb') as target:target.write(blob)
        records.append(dict(cue=cue,frame=f,file=str(path.relative_to(root)),sha=sha(path)))
    save(key,dict(timeline=sha(job),frames=records))
if __name__=='__main__':samples(sys.argv[1])
