"""Render a saved plan. Only original synchronized host footage is used. No generative performer."""
from pathlib import Path
import argparse, json, subprocess as sp, math, wave, tempfile, random, struct, contextlib
from PIL import Image, ImageDraw
from paint import Paint,font
from source import probe,sha,read,save
from plan import load_job
from plates import Passes,spec,outstanding
def sec(x):return '%.6f'%(x/1000)
def run(args):
    sp.run(['ffmpeg','-v','error','-n',*map(str,args)],check=True)
def media_path(root,asset):
    if root is None:raise ValueError('需给 --assets 指向素材清单所在目录')
    base=Path(root).resolve();p=(base/asset['file']).resolve()
    if not p.is_relative_to(base) or sha(p)!=asset['sha256']:raise ValueError('素材已变或路径越界')
    return p
def clip_filters(keep,rate,video):
    typ='v' if video else 'a'
    pre='' if video else 'a'
    if len(keep)>1:
        fan=f'[0:{typ}:0]{pre}split={len(keep)}'+''.join(f'[s{i}]' for i in range(len(keep)))+';'
        src=lambda i:f'[s{i}]'
    else:fan='';src=lambda i:f'[0:{typ}:0]'
    terms=[f'{src(i)}{pre}trim=start={sec(a)}:end={sec(b)},{pre}setpts=PTS-STARTPTS[x{i}]' for i,(a,b,_,_) in enumerate(keep)]
    args=''.join(f'[x{i}]' for i in range(len(keep)))+f'concat=n={len(keep)}:v={int(video)}:a={int(not video)}'
    return fan+';'.join(terms)+';'+args+(f',fps={rate}' if video else '')
class Reader:
    def __init__(self,p,w,h,fps,keep=None,offset=0):
        self.w=w;self.h=h
        cmd=['ffmpeg','-v','error','-ss',sec(offset),'-i',str(p)]
        filt=clip_filters(keep,fps,True) if keep else f'[0:v:0]fps={fps}'
        filt+=f',scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,tpad=stop_mode=clone:stop_duration=0.09[o]'
        self.proc=sp.Popen(cmd+['-filter_complex',filt,'-map','[o]','-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE,stderr=sp.PIPE)
    def get(self):
        n=self.w*self.h*3;b=self.proc.stdout.read(n)
        if len(b)!=n:raise ValueError('选段帧不足 '+self.proc.stderr.read(180).decode(errors='replace'))
        return Image.frombytes('RGB',(self.w,self.h),b)
    def close(self):
        if self.proc.poll() is None:self.proc.terminate()
        self.proc.stdout.close();self.proc.wait(timeout=8);self.proc.stderr.close()
def make_audio(edl,media,tracks,out,bed,fx):
    filt=clip_filters(edl['keep'],25,False)+',aresample=48000[voice]'
    params=['-i',media];streams=['[voice]']
    if bed:
        m=probe(bed)
        if m['ms']<edl['duration'] or 'audio' not in m['streams']:raise ValueError('配乐不足或无声音轨')
        params+=['-i',bed]
        levels='0.04'
        for c in reversed(tracks):
            gain=10**(c['layers']['music']['level_db']/20)
            levels=f"if(between(t,{sec(c['start'])},{sec(c['end'])}),{gain:.6f},{levels})"
        filt+=f";[1:a]volume='{levels}':eval=frame,afade=t=out:st={max(0,edl['duration']/1000-.55)}:d=0.55[bed]"
        streams+=['[bed]']
    if fx:
        # A brief filtered noise click, with silence between cues. No music is synthesized.
        taps=sorted(set(t['layers']['fx'] for t in tracks if t['layers']['fx'] is not None))
        if taps:
            rnd=random.Random(7)
            with wave.open(str(out.with_suffix('.clicks.wav')),'wb') as w:
                w.setparams((1,2,16000,0,'NONE',''));cursor=0
                for t in taps:
                    if t*16<cursor:continue
                    for _ in range((t*16-cursor)//16000):w.writeframesraw(bytes(32000))
                    w.writeframesraw(bytes(2*((t*16-cursor)%16000)))
                    sig=0
                    for i in range(850):
                        sig=.73*sig+rnd.uniform(-1,1)*850
                        w.writeframesraw(struct.pack('<h',round(sig*math.exp(-i/205))))
                    cursor=t*16+850
            params+=['-i',out.with_suffix('.clicks.wav')]
            filt+=f';[{len(streams)}:a]aresample=48000[clicks]';streams+=['[clicks]']
    filt+=';'+''.join(streams)+f'amix=inputs={len(streams)}:duration=first:normalize=0,alimiter=limit=0.96:latency=1[mix]'
    run([*params,'-filter_complex',filt,'-map','[mix]','-c:a','pcm_s16le',out])
def render(a):
    doc=load_job(a.plan);ed=doc['edit'];tracks=doc['tracks']
    size=tuple(map(int,a.size.split('x')));w,h=size
    if min(w,h)<240 or w%2 or h%2 or max(w,h)>3840:raise ValueError('画幅不支持')
    groups=spec(a.plates,doc,size,a.fps) if a.plates else {}
    review=outstanding(doc,groups)
    dest=Path(a.out);dest.mkdir(exist_ok=False,parents=True)
    media=Path(a.media).resolve() if a.media else None
    record=doc['raw'].get('media')
    if media and (not record or probe(media)['sha256']!=record['sha256']):raise ValueError('音视频与精剪来源不匹配，请从原片重新建工程')
    people=media and 'video' in record['streams']
    mask_info=probe(a.mask) if a.mask else None
    if a.mask:
        if not people or 'video' not in mask_info['streams'] or abs(mask_info['ms']-record['ms'])>40:raise ValueError('蒙版需与原片同长')
        review=[[k,msg] for k,msg in review if msg!='缺独立人物蒙版，已改侧字，背字未验收']
    if not a.preview and (review or not media or 'video' not in record['streams']):raise ValueError('制作缺口或缺有声原片，只能显式 --preview')
    fps=a.fps;total=math.ceil(ed['duration']*fps/1000)
    pen=Paint(w,h);stats={};supplied=[];receipts=[]
    overlays=Passes(groups,size,fps)
    with tempfile.TemporaryDirectory() as d, contextlib.ExitStack() as cleanup:
        cleanup.callback(overlays.close)
        d=Path(d)
        if media:make_audio(ed,media,tracks,d/'mix.wav',a.music,not a.no_fx)
        def create(*args):
            q=Reader(*args);cleanup.callback(q.close);return q
        host=create(media,w,h,fps,ed['keep']) if people else None
        mask=create(a.mask,w,h,fps,ed['keep']) if a.mask else None
        proc=sp.Popen(['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s',a.size,'-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','17','-preset','veryfast','-pix_fmt','yuv420p',str(d/'v.mp4')],stdin=sp.PIPE)
        idx=-1;aux=None;still=None
        try:
            for fi in range(total):
                now=fi*1000/fps
                while idx+1<len(tracks) and now>=tracks[idx+1]['start']:
                    idx+=1
                    if aux:aux.close()
                    aux=still=None;entry=tracks[idx]['layers']['evidence']
                    if entry:
                        p=media_path(a.assets,entry)
                        if entry['image']:
                            with Image.open(p) as im:still=im.convert('RGB')
                        else:
                            # Preserve the selected shot's aspect ratio rather than center-cropping evidence.
                            info=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(p)]))['streams'][0]
                            k=min(w/info['width'],h/info['height'])
                            aux=create(p,2*math.ceil(k*info['width']/2),2*math.ceil(k*info['height']/2),fps,None,entry['start'])
                        receipts.append(dict(cue=tracks[idx]['id'],asset=entry['asset'],in_ms=entry['start'],frame=fi,sha256=entry['sha256']))
                actor=host.get() if host else None
                mat=mask.get() if mask else None
                if idx<0 or now>=tracks[idx]['end']:
                    pic=actor if actor else Image.new('RGB',size,'#0b1b2a')
                else:
                    c=tracks[idx];key=c['id']
                    frame=aux.get() if aux else still
                    pic=pen.frame(now,c,doc['states'][idx],actor,frame,mat,overlays.active(key,fi))
                    stats[key]=stats.get(key,0)+1
                    if key not in supplied and now>=min(c['end']-1000/fps,c['layers']['graphic']['trigger']+460):
                        pic.save(dest/(key+'.jpg'),quality=89);supplied.append(key)
                if a.preview:
                    draw=ImageDraw.Draw(pic);m=round(min(w,h)*.033)
                    draw.rounded_rectangle((m,m,m*6,m*2.45),radius=4,fill='#17313D')
                    draw.text((m*3.5,m*1.72),'制作预演',font=font(m*.75),anchor='mm',fill='#C5EAEB')
                proc.stdin.write(pic.tobytes())
        finally:
            proc.stdin.close();code=proc.wait()
        if code:raise ValueError('视频编码失败')
        missing=set(t['id'] for t in tracks)-set(stats)
        if missing:raise ValueError('镜头短于一帧 '+','.join(sorted(missing)))
        plate_checks=overlays.report()
        if pen.warnings and not a.preview:raise ValueError('安全区未通过 '+str(pen.warnings))
        video=dest/('preview.mp4' if a.preview else 'film.mp4')
        args=['-i',d/'v.mp4']
        if media:args+=['-i',d/'mix.wav','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','192k']
        run([*args,'-c:v','copy','-movflags','+faststart',video])
        run(['-xerror','-i',video,'-f','null','-'])
        info=probe(video)
        if abs(info['ms']-ed['duration'])>1000/fps+10:raise ValueError('时长漂移')
        qa=dict(frames=total,media=info,host=bool(people),music=bool(a.music and media),fx=bool(media and not a.no_fx and any(t['layers']['fx']!=None for t in tracks)),hits=stats,receipts=receipts,
                editorial=review,safe_area=sorted(pen.warnings),preview=a.preview,manual_review_required=True)
        qa['plates']=plate_checks
        qa['mask']=dict(sha256=mask_info['sha256'],shots=[t['id'] for t in tracks if t['layers']['graphic'].get('behind')]) if mask_info else None
        save(dest/'qa.json',qa)
        print(json.dumps({'frames':total,'evidence':len(receipts),'warnings':len(pen.warnings),'pending':len(review),'video':video.name}))
if __name__=='__main__':
    import sys
    if len(sys.argv)==1:
        from plan import compile_plan
        obj=compile_plan(json.load(sys.stdin),{})
        painter=Paint(540,960)
        pic=painter.frame(obj['tracks'][-1]['end']-1,obj['tracks'][-1],obj['states'][-1])
        print(json.dumps(dict(colors=len(pic.getcolors(540*960)),aspect='9:16',mode=pic.mode)))
        sys.exit()
    p=argparse.ArgumentParser()
    for q in ('plan','out'):p.add_argument('--'+q,required=True)
    for q in ('media','assets','music','mask','plates'):p.add_argument('--'+q)
    p.add_argument('--size',default='1080x1920');p.add_argument('--fps',type=int,choices=[10,15,24,25,30],default=25)
    p.add_argument('--preview',action='store_true');p.add_argument('--no-fx',action='store_true')
    render(p.parse_args())
