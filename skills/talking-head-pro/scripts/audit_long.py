"""Read the actual encoded master in presentation order. Never substitute a storyboard."""
import argparse,json,subprocess as sp,math,collections,re
from pathlib import Path
from source import sha,read,save,fingerprint,stamp
from blocking import Blocking,material_at,readable

def representative(r):
    anchor=max([k for k in r.get('show',[])+[r.get('material_start'),r.get('focus_time')] if k is not None] or [r['start']])
    ms=min(r['stop']-85,max(anchor+355,r['start']+.65*(r['stop']-r['start'])))
    return min(r['end_frame']-1,max(r['first_frame'],int(ms//40)))

def highlights(rows):
    selected={0,len(rows)-1}
    adaptive=('performance' in rows[0])
    for op in ('cutaway','series','chapter','bars','contrast','parallax','compute','travel','return','pitch','allocation','slots','bracket','share','balance','trend','network','process'):
        j=next((i for i,r in enumerate(rows) if r['graphic']==op and 45<=r['end_frame']-r['first_frame']<=290),None)
        if j is not None:selected.add(j)
    restored=[i for i,r in enumerate(rows) if r['graphic']=='restore']
    if adaptive:
        if restored:selected.add(restored[-1])
        for group in [
            [i for i,r in enumerate(rows) if r['graphic']=='ledger' and r['figure']['events'] and not r['figure']['hypothesis']],
            [i for i,r in enumerate(rows) if r['graphic']=='ledger' and r['figure']['events'] and r['figure']['hypothesis']],
            [i for i,r in enumerate(rows) if r['graphic']=='matrix' and not r['figure'].get('stage')],
            [i for i,r in enumerate(rows) if r['graphic']=='scale'],
            [i for i,r in enumerate(rows) if r['graphic']=='schedule' and r.get('asset')],
            [i for i,r in enumerate(rows) if r.get('echo',{}).get('variant')]]:
            if not group:continue
            i=group[-1];selected.add(i)
            if rows[i]['graphic']=='schedule' and i and rows[i-1]['graphic']=='schedule':selected.add(i-1)
            if rows[i].get('echo') and i and rows[i]['echo']['cue']==rows[i-1]['id']:selected.add(i-1)
    else:selected.update(restored[-3:])
    if len(rows)>1:selected.add(1)
    windows=[]
    for j in sorted(selected):
        r=rows[j];a=r['first_frame'];b=r['end_frame']
        if windows and windows[-1]['end']==a:
            windows[-1]['end']=b;windows[-1]['cues'].append(r['id'])
        else:windows.append(dict(start=a,end=b,cues=[r['id']]))
    return windows

def reel(path,rows,out,actor='digital'):
    # Review only. Preserve full cues, never stretch narration or burn in additional text.
    windows=highlights(rows);clips=[];filters=[];order=[];total=0
    for j,span in enumerate(windows):
        n=span['end']-span['start'];s=n/25
        clips+=['-threads','1','-ss','%.3f'%(span['start']/25),'-t','%.3f'%s,'-i',str(path)]
        filters+=[f'[{j}:v]trim=end_frame={n},setpts=PTS-STARTPTS[v{j}]',
                  f'[{j}:a]atrim=end_sample={n*1920},asetpts=PTS-STARTPTS,afade=in:st=0:d=0.012,afade=out:st={max(0,s-.035):.3f}:d=0.035[a{j}]']
        order.append(f'[v{j}][a{j}]');span['at']=total;total+=n
    filters+=[''.join(order)+f'concat=n={len(windows)}:v=1:a=1[video][audio]']
    clip=out/'inspection.mp4'
    sp.run(['ffmpeg','-v','error','-n',*clips,'-filter_complex',';'.join(filters),'-map','[video]','-map','[audio]','-map_chapters','-1','-map_metadata','-1','-metadata','comment=审片摘录，片段不连续。'+{'recording':'口播原声剪辑','human':'真人出镜，合成旁白','illustration':'动漫试演，旁白使用 macOS Tingting 系统试声'}.get(actor,'数字人演示'),'-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','224k','-movflags','+faststart',str(clip)],check=True)
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(clip),'-f','null','-'],check=True)
    actual=int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',str(clip)]))
    if abs(actual-total)>1:raise ValueError('摘录帧数不符')
    save(out/'inspection.json',dict(file=clip.name,frames=actual,windows=windows,source=sha(path),sha256=sha(clip)))
def audit(master,out,preview=False):
    import cv2
    master=Path(master);out=Path(out);path=master/'film.mp4';info=read(master/'film.receipt.json')
    d=read(master/'timed/timeline.json');recipe=read(master/'renders.json')
    if sha(path)!=info['sha256'] or not info['verified_decode'] or sha(master/'timed/timeline.json')!=recipe['job']:raise ValueError('成片、时间轴或图像回执已变化')
    rows=readable(d['shots']);frames=d['frames'];adaptive='stage' in d
    if adaptive:
        from staging import Playback
        clock=Playback(d)
    else:clock=Blocking(rows)
    out.mkdir(exist_ok=False,parents=True)
    cv2.setNumThreads(1);movie=cv2.VideoCapture(str(path))
    if not movie.isOpened() or movie.get(cv2.CAP_PROP_FPS)!=25:raise ValueError('无法解码 25 帧成片')
    check={representative(r):r for r in rows};marks=[];nominal=collections.Counter();layouts=collections.Counter();places=collections.Counter();positions=collections.Counter()
    if adaptive:
        check={}
        for j,r in enumerate(rows):
            spans=[s for s in clock.spans if s['row']==j and not s['lead']]
            if not spans:spans=[s for s in clock.spans if s['row']==j]
            s=spans[-1];a=s['first'];b=s['end']
            check[min(b-1,max(a,representative(r)))]=r
    if len(check)!=len(rows):raise ValueError('镜头重合')
    if adaptive:
        for s in clock.spans:
            size=s['end']-s['first'];nominal[s['mode']]+=size
            layouts[s['layout']]+=size;places[s['room']]+=size;positions[s['side']]+=size
    else:
        for a,b,mode,tight,ch in clock.spans:nominal[mode]+=b-a
    if sum(nominal.values())!=frames:raise ValueError('总镜头时长不符')
    for i in range(frames):
        if not movie.grab():raise ValueError('缺失帧 '+str(i))
        if i not in check:continue
        ok,im=movie.retrieve();r=check[i];key=r['id']
        if not re.fullmatch('B[0-9]+',key) or not ok or im.shape!=((1920,1080,3) if d.get('vertical') else (1080,1920,3)):raise ValueError('无效镜头或尺寸')
        small=cv2.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv2.INTER_AREA)
        f=out/(key+'.jpg')
        if not cv2.imwrite(str(f),small,[cv2.IMWRITE_JPEG_QUALITY,93]):raise ValueError('抽帧失败')
        marks.append(dict(id=key,frame=i,sec=i/25,time=stamp(i*40),host=clock.mode(i),first=r['first_frame'],end=r['end_frame'],hold=r.get('extra_frames',0),sha256=sha(f)))
    if movie.grab():raise ValueError('多余帧')
    movie.release()
    rapid=[dict(cue=c['cue'],start=c['start'],text=c['text'],ms=c['stop']-c['start']) for c in d['captions'] if c['stop']-c['start']<600 or len(re.sub(r'\W','',c['text']))*110>c['stop']-c['start']]
    used=collections.Counter();suppressed=[]
    for j,r in enumerate(rows):
        if r.get('asset'):
            if adaptive:
                if r['id'] in d['stage']['suppressed']:suppressed.append(r['id'])
                else:used[r['asset']]+=1
            elif clock.cuts[j]>=r['end_frame'] or not material_at(r,(r['end_frame']-1)*40):suppressed.append(r['id'])
            else:used[r['asset']]+=1
        for item in r.get('tiles',[]):
            if item:used[item]+=1
    extra={}
    if adaptive:
        extra=dict(layout_frames=layouts,scene_frames=places,side_frames=positions,emotions=collections.Counter(r['feeling'] for r in rows),virtual_sets=sorted(set(s['backdrop'] for s in clock.spans if s['backdrop'])))
    save(out/'review.json',dict(source=info['sha256'],frames=frames,mode_frames=nominal,mode_spans=clock.spans,transition_frames=len(clock.moves) if not adaptive else None,printed=marks,rapid_captions=rapid,assets=used,skipped=suppressed,**extra))
    print('verified frames',frames,'shots',len(marks),'host',dict(nominal),'rapid',len(rapid),'assets',len(used),'skipped',len(suppressed),flush=True)
    if preview:reel(path,d['shots'],out,recipe.get('actor'))
    if adaptive:
        from review_page import build
        build(master,out)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--master',required=True);p.add_argument('--out',required=True);p.add_argument('--preview',action='store_true')
    audit(**vars(p.parse_args()))
