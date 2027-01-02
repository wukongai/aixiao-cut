"""Bind independently rendered pixels to this production. Never import episode code."""
from pathlib import Path
import argparse, collections, json, subprocess as sp, math
from source import read, save, sha, fingerprint
from production import MULTI

def brief(data):
    if data.get('method')!=MULTI:raise ValueError('按片创作只服务第三档')
    shots=data['shots'];times='frames' in data
    groups=[];seen={};counts=collections.Counter()
    for s in shots:
        key=s['id']; counts[s.get('graphic')]+=1
        if not groups or groups[-1]['paragraph']!=s['p']:
            groups.append(dict(paragraph=s['p'],chapter=s['chapter'],thread=[],recall=[]))
        g=groups[-1]
        for cue in s.get('depends',[]):
            if cue in seen and seen[cue]!=s['p'] and cue not in g['recall']:g['recall'].append(cue)
        seen[key]=s['p']
        row={k:s.get(k) for k in ('id','text','why','intent','feeling','claim','ask','numbers','asset')}
        if times:row.update({k:s.get(k) for k in ('start','stop','triggers','reading')})
        g['thread'].append(row)
    return dict(schema='episode-art/1',method=MULTI,source=data['input'],director=data['director'],
                vertical=data['vertical'],style=data.get('preferences'),provisional_use=dict(counts),
                source_gaps=data.get('missing',[]),groups=groups,
                next='宿主从实际素材和原句决定视觉行为，按片渲染独立画面，按原声时钟回接。内置版供对照。',
                status='clock-ready' if times else 'direction-only')
def clockbook(folder):
    p=folder/'timeline.json';d=read(p);v=folder/'voice.wav'
    if d.get('method')!=MULTI or not d.get('captions') or not d.get('shots') or d.get('frames',0)<1:
        raise ValueError('缺少第三档有声时间轴或字幕')
    if not v.is_file() or sha(v)!=d.get('voice_sha'):raise ValueError('口播音轨与时间轴不符')
    if abs(d['ms']-d['frames']*40)>40:raise ValueError('时钟帧率不符')
    return d,dict(timeline=sha(p),source=d['input'],director=d['director'],voice=sha(v),
                  captions=fingerprint(d['captions']),frames=d['frames'],fps=25,vertical=d['vertical'])
def local(path,suffix):
    if not path.is_file() or path.is_symlink() or path.suffix.lower()!=suffix:raise ValueError('需要本地普通文件 '+suffix)
    return str(path.resolve())
def info(p,suffix):
    name=local(p,suffix)
    args=['ffprobe','-v','error','-protocol_whitelist','file','-f','mov' if suffix=='.mp4' else 'wav',
          '-show_entries','stream=codec_type,codec_name,width,height,duration,start_time,avg_frame_rate,nb_frames:stream_side_data=rotation','-of','json',name]
    return json.loads(sp.check_output(args))['streams']
def fits(video,lock):
    streams=info(video,'.mp4')
    if len(streams)!=1 or streams[0].get('codec_type')!='video':raise ValueError('请交只有画面的单轨 MP4，声音单独回接')
    s=streams[0];w,h=s['width'],s['height']
    if (w<h)!=lock['vertical'] or w==h or any(i.get('rotation',0) for i in s.get('side_data_list',[])):raise ValueError('成片方向与工程不一致')
    if (s['codec_name']!='h264' or s.get('avg_frame_rate')!='25/1' or int(s.get('nb_frames',0))!=lock['frames']
        or abs(float(s.get('duration',0))*25-lock['frames'])>.01 or abs(float(s.get('start_time',0)))>.001):
        raise ValueError('需从第 0 帧开始，H.264、25 帧每秒、足帧')
    # An average of 25 fps can still conceal substantial local voice drift.
    raw=sp.check_output(['ffprobe','-v','error','-protocol_whitelist','file','-f','mov','-select_streams','v:0',
                         '-show_entries','packet=pts_time','-of','json',local(video,'.mp4')])
    pts=sorted(float(p['pts_time']) for p in json.loads(raw)['packets'])
    if len(pts)!=lock['frames'] or any(not math.isfinite(t) or abs(t-i/25)>.0005 for i,t in enumerate(pts)):
        raise ValueError('逐帧时间点偏离口播时钟')
    return w,h
def confirm(meta,lock,video,fx):
    if meta.get('clock')!=lock or meta.get('pixels')!=sha(video) or meta.get('foley')!=(sha(fx) if fx else None):
        raise ValueError('画面、音效或时间轴发生变化，请重验本次渲染')
    if not all(isinstance(meta.get(k),str) and meta[k].strip() for k in ('method','credit','unfinished')):
        raise ValueError('缺提炼方法、素材授权来源或尚待复查项')
    if meta.get('origin') not in ('host-original','library','mixed'):raise ValueError('请区分宿主定制、库内输出和混合方式')
def inspect(path,d):
    # Decode actual output in frame order. Facts and intent still need human viewing.
    import numpy as np
    cmd=['ffmpeg','-v','error','-xerror','-nostdin','-f','mov','-i',str(path.resolve()),'-map','0:v',
         '-vf','scale=144:96,format=gray','-fps_mode','passthrough','-f','rawvideo','-']
    n=0;prev=None;rest=0;notice=[]
    def mark(a,b,reason):
        ids=[q['id'] for q in d['shots'] if q['start']<b*40 and q['stop']>a*40]
        notice.append(dict(start_ms=a*40,end_ms=b*40,check=reason,cues=ids))
    with sp.Popen(cmd,stdout=sp.PIPE) as proc:
        while True:
            raw=proc.stdout.read(144*96)
            if not raw:break
            x=np.frombuffer(raw,np.uint8).reshape(96,144)[8:78,7:137].astype('i2')
            if prev is not None:
                v=abs(x-prev)
                if (v>6).mean()>.018 or v.mean()>1.25:
                    if n-rest>=75:mark(rest,n,'主体近静止，检查是否有意留白或阅读')
                    rest=n
                if v.mean()>46:mark(max(0,n-1),n+1,'强画面变化，查看是否为预期切点')
            prev=x;n+=1
        if proc.wait() or n!=d['frames']:raise ValueError('解码失败或实际帧数不符')
        if n-rest>=75:mark(rest,n,'片尾阅读与主体停留')
    return notice
def finish(clock,pixels,art,out,fx=None):
    d,lock=clockbook(clock)
    if any('证据' in str(x.get('purpose','')) for x in d.get('missing',[])):raise ValueError('证据未齐，请补原件后重新绑定')
    meta=read(art);confirm(meta,lock,pixels,fx)
    from material_review import assess, pairs
    sourcing,points=assess(d,meta,clock)
    w,h=fits(pixels,lock);voice=clock/'voice.wav'
    def wavecheck(p):
        q=info(p,'.wav')
        if len(q)!=1 or not q[0]['codec_name'].startswith('pcm_') or abs(float(q[0]['duration'])*25-lock['frames'])>1:
            raise ValueError('音轨须为与本片等长的 PCM WAV')
    wavecheck(voice)
    if fx:wavecheck(fx)
    out.mkdir(parents=True,exist_ok=False)
    master=out/'film.mp4'
    cmd=['ffmpeg','-v','error','-nostdin','-n','-xerror','-f','mov','-i',str(pixels.resolve()),'-f','wav','-i',str(voice.resolve())]
    if fx:cmd+=['-f','wav','-i',str(fx.resolve()),'-filter_complex','[1:a]aformat=channel_layouts=stereo[main];[main][2:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=false:latency=1[mix]']
    sp.run(cmd+['-map','0:v','-map','[mix]' if fx else '1:a','-c:v','copy','-c:a','aac','-ar','48000','-b:a','224k','-movflags','+faststart',str(master.resolve())],check=True)
    events=inspect(master,d); streams=info(master,'.mp4')
    if sorted(s['codec_type'] for s in streams)!=['audio','video'] or any(abs(float(s['duration'])*25-lock['frames'])>1.1 for s in streams):raise ValueError('输出音画时长异常')
    if clockbook(clock)[1]!=lock:raise ValueError('渲染中时间轴变更')
    confirm(meta,lock,pixels,fx)
    pending=clock.parent.parent/'创作待核.json'
    gaps=[]
    if pending.is_file() and not pending.is_symlink() and pending.stat().st_size<1048576:
        state=read(pending)
        if state.get('clock')==lock:gaps=state.get('provisional',[])
    pairs(master,sourcing,points)
    save(out/'review.json',dict(material_review=sourcing,preview_only=bool(sourcing['issues']),master=sha(master),clock=lock,size=[w,h],origin=meta['origin'],art=meta,
         provisional=gaps,composition_review='核对原句、动作、素材和实际帧，未经复核不计类型通过',
         source_gaps=d.get('missing',[]),events=events,review_required=True,status='预演 · 取材待补' if sourcing['issues'] else '待原速视听',
         checks=['主体与事实方向','阅读时间与字幕同步','安全区与遮挡','人物及原声','参考片的动作是否真实发生']))
def main():
    p=argparse.ArgumentParser();p.add_argument('--clock',type=Path,required=True)
    for k in ('out','pixels','art','fx'):p.add_argument('--'+k,type=Path,required=k=='out')
    a=p.parse_args()
    if not any((a.pixels,a.art,a.fx)):
        d,lock=clockbook(a.clock);save(a.out,dict(clock=lock,brief=brief(d)))
    elif not (a.pixels and a.art):p.error('需同时指定画面与创作回执')
    else:finish(a.clock,a.pixels,a.art,a.out,a.fx)
if __name__=='__main__':main()
