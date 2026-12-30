"""Local rendering & measurement. No implicit dependency downloads."""
from __future__ import annotations
import array
import hashlib
import json
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path

from story_data import require,segment,timeline,ROOT,numbered,save


def digest(path):
    sha=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024**2),b''): sha.update(block)
    return sha.hexdigest()


def run(args,timeout=240,log=None):
    r=subprocess.run(list(map(str,args)),stdin=subprocess.DEVNULL,capture_output=True,timeout=timeout)
    if log: Path(log).write_bytes(r.stdout+r.stderr)
    if r.returncode:
        raise RuntimeError(Path(args[0]).name+' 失败 '+(r.stderr or r.stdout)[-650:].decode(errors='replace'))
    return r.stdout


def probe(path):
    return json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path]))


def sound_length(path):
    info=probe(path)
    require(any(a['codec_type']=='audio' for a in info['streams']),'文件里没有音频')
    return float(info['format']['duration'])


def ff(*args):
    return run(['ffmpeg','-nostdin','-n','-v','error',*args])


def decode_voice(src,rate=48000):
    raw=ff('-i',src,'-vn','-ar',rate,'-ac',1,'-f','s16le','pipe:1')
    require(rate*.5*2<len(raw)<=rate*75*2,'旁白时长异常')
    require(max(map(abs,array.array('h',raw)))>120,'旁白为空或接近静音')
    return raw


def audio(args,board,work,*,locked=False,voice_only=False):
    """A complete, timed mix is reused losslessly. Fresh stories use four voice clips."""
    mix=work/'sound.wav'
    if args.mix:
        require('cuts' in board and 'cues' in board,'成品混音必须带已核对的四幕时间轴和字幕')
        if args.mix.suffix.lower()=='.wav':
            shutil.copyfile(args.mix,mix)
        else: ff('-i',args.mix,'-vn','-ar',48000,'-ac',2,'-c:a','pcm_s16le',mix)
        require(not args.music,'成品混音不能叠加第二条配乐')
    else:
        require((voice_only and not args.music) or (args.music and args.music.is_file()),'请提供授权配乐 --music，或使用带时间轴的 --mix')
        clips=numbered(args.speech,{'.wav','.m4a','.mp3','.aiff','.flac'}) if args.speech else []
        if args.speech: require(all(clips),'缺少独立旁白 01 到 04')
        else: require(args.tts and shutil.which('say'),'需要本地 say 或提供 --speech 四条录音')
        rate=48000
        performance=getattr(args,'performance',None)
        chunks=[]
        for i,line in enumerate(board['lines']):
            if clips: src=clips[i]
            else:
                src=work/f'voice-{i+1}.aiff'
                run(['say','-v',args.tts,'-r','205','-o',src,'--',line])
            raw=decode_voice(src,rate)
            if locked:
                a,b=board['cuts'][i:i+2]
                cues=[c for c in board['cues'] if a<=c[0]<c[1]<=b]
                window=cues[-1][1]-cues[0][0]+.016
                ratio=len(raw)/(rate*2*window)
                require((.82<=ratio<=1.2 if performance else .55<=ratio<=1.85),f'第 {i+1} 幕配音长度不适合原节奏，请缩短或重录')
                raw=ff('-i',src,'-vn','-af',f'atempo={ratio},apad,atrim=duration={window}',
                       '-ar',rate,'-ac',1,'-f','s16le','pipe:1')
            chunks.append(raw)
        if not locked:
            from performance import PAUSES
            pauses=[PAUSES[s['pause']] for s in performance['scenes']] if performance else None
            board=segment(board,[len(c)/(rate*2) for c in chunks],phrasing=voice_only,pauses=pauses)
        end=board['cuts'][-1]
        silence=bytearray(round(rate*end)*2)
        for i,c in enumerate(chunks):
            start=next(c[0] for c in board['cues'] if c[0]>=board['cuts'][i])
            pos=round(rate*start)*2
            silence[pos:pos+len(c)]=c
        dry=work/'narration.wav'
        with wave.open(str(dry),'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(silence)
        fx=('[0:a]loudnorm=I=-16:TP=-2:LRA=8,aresample=48000,apad[v];'
            '[1:a]volume=0.115,afade=t=in:d=0.65,afade=t=out:st='+str(end-1.15)+':d=1.1[m];'
            '[v][m]amix=inputs=2:normalize=0,alimiter=limit=0.88:latency=1,aresample=48000,asetpts=N/SR/TB,apad,atrim=end_sample='+str(round(end*rate))+'[out]')
        inputs=['-i',dry]
        if args.music:
            inputs+=['-stream_loop','-1','-i',args.music]
        else:
            fx='[0:a]loudnorm=I=-16:TP=-2:LRA=8,aresample=48000,asetpts=N/SR/TB,apad,atrim=end_sample='+str(round(end*rate))+'[out]'
        ff(*inputs,'-filter_complex',fx,
           '-map','[out]','-t',end,'-ar',rate,'-ac',2,'-c:a','pcm_s16le',mix)
    duration=sound_length(mix)
    require(duration<361,'音频太长')
    pcm=ff('-i',mix,'-ac',1,'-ar',8000,'-f','s16le','pipe:1')
    require(max(map(abs,array.array('h',pcm)))>120,'混音静音')
    return timeline(board,duration),mix


def make_project(board,looks,images,project):
    shots=[]
    for i,p in enumerate(images):
        file=project/(str(i+1).zfill(2)+p.suffix.lower())
        shutil.copyfile(p,file)
        shots.append(file)
    require(len(set(map(digest,shots)))==4,'四幕请提供四张不同图片')
    cuts=board['cuts']
    xf=[0]+[min(looks[i]['transition'][i-1],(cuts[i]-cuts[i-1])*.32,
         (cuts[i+1]-cuts[i])*.32) for i in range(1,4)]+[0]
    scene={'looks':looks,'shots':[d['camera'] for d in looks],'cues':board['cues'],'cuts':cuts,'xf':xf}
    tpl=(ROOT/'templates/golden/story.html').read_text(encoding='utf-8')
    tags=''.join('<img src="'+p.name+'">' for p in shots)
    payload=json.dumps(scene,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    page=tpl.replace('@@SECONDS@@',str(cuts[-1])).replace('@@ART@@',tags).replace('@@SCENE@@',payload)
    (project/'index.html').write_text(page,encoding='utf-8')
    return shots


def enforce(bounds):
    for b in bounds:
        require(b['top']>=288 and b['bottom']<=1497.6 and b['left']>=0 and b['right']<=918 and b['size']>=42,
                '字幕越界，请拆句或调整字号 '+b['str'])
    require(bool(bounds),'未检测到字幕')
    return {'top':round(min(b['top'] for b in bounds)/1920,5),
            'bottom':round(1-max(b['bottom'] for b in bounds)/1920,5),
            'right':round(1-max(b['right'] for b in bounds)/1080,5)}


def check_art(project):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as w:
        browser=w.chromium.launch(headless=True)
        try:
            p=browser.new_page(viewport={'width':1080,'height':1920})
            p.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
            p.goto((project/'index.html').as_uri())
            p.evaluate('window.readyArt')
            require(p.evaluate('imgs.every(im=>im.naturalWidth>0 && im.naturalHeight>0)'),'图片解码失败')
            boxes=p.evaluate('window.reviewBounds()')
            margins=enforce(boxes)
            dev=p.context.new_cdp_session(p)
            dev.send('DOM.enable');dev.send('CSS.enable')
            root=dev.send('DOM.getDocument')['root']['nodeId']
            fonts=set()
            for font in sorted({b['font'] for b in boxes}):
                sample=''.join(b['str'] for b in boxes if b['font']==font)
                p.evaluate("([font,text])=>{const el=document.getElementById('probe')||document.createElement('span');el.id='probe';el.style.font=font;el.textContent=text;document.body.append(el);el.getBoundingClientRect()}",[font,sample])
                node=dev.send('DOM.querySelector',{'nodeId':root,'selector':'#probe'})['nodeId']
                faces=dev.send('CSS.getPlatformFontsForNode',{'nodeId':node})['fonts']
                require(faces and all('lastresort' not in (f['familyName']+f.get('postScriptName','')).lower().replace(' ','') for f in faces),'中文字体缺失，请安装中文字体')
                fonts.update(f['familyName'] for f in faces)
        finally: browser.close()
    return dict(bounds=boxes,safe_margins=margins,fonts=sorted(fonts))


def render(project,mix,board,work,exe,workers):
    path=shutil.which(exe)
    require(path,'请指定已安装的 HyperFrames 可执行文件')
    raw=work/'silent.mp4'
    run([path,'render',project,'--output',raw,'--fps','30','--workers',workers,
         '--quality','standard','--crf','15','--quiet','--no-browser-gpu'],1800,work/'render.log')
    return finish(raw,mix,board,work)


def finish(raw,mix,board,work):
    final=work/'story.mp4'
    ff('-i',raw,'-i',mix,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac',
       '-b:a','192k','-movflags','+faststart','-map_metadata','-1',final)
    streams=probe(final)['streams']
    v=next(s for s in streams if s['codec_type']=='video')
    a=next(s for s in streams if s['codec_type']=='audio')
    require((v['width'],v['height'],v['codec_name'],v['r_frame_rate'],a['codec_name'])==(1080,1920,'h264','30/1','aac'),'编码规格错误')
    require(abs(float(v['duration'])-float(a['duration']))<.055 and
            abs(float(v['duration'])-board['cuts'][-1])<.055,'音画时长偏差')
    ff('-xerror','-i',final,'-f','null','-')
    return dict(file=final.name,sha256=digest(final),frames=int(v['nb_frames']),
                seconds=float(v['duration']),audio_seconds=float(a['duration']),
                format='1080x1920 H.264 30fps AAC',watermark='manual_review')


def srt(cues):
    def stamp(t):
        minutes,r=divmod(round(t*1000),60000)
        return f'{minutes//60:02}:{minutes%60:02}:{r//1000:02},{r%1000:03}'
    return ''.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{line}\n\n' for i,(a,b,line,_) in enumerate(cues))

def stream_canvas(project,mix,board,work):
    """Render each requested instant once. No GPU, network or huge frame folder."""
    import base64
    from playwright.sync_api import sync_playwright
    raw=work/'silent.mp4'
    count=round(board['cuts'][-1]*30)
    seen=[set() for _ in range(4)]
    with sync_playwright() as driver, (work/'render.log').open('wb') as log:
        browser=driver.chromium.launch(headless=True)
        try:
            page=browser.new_page(viewport={'width':1080,'height':1920})
            page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
            page.goto((project/'index.html').as_uri())
            page.evaluate('window.readyArt')
            command=['ffmpeg','-hide_banner','-n','-loglevel','error','-f','image2pipe',
                     '-framerate','30','-vcodec','png','-i','pipe:0','-an','-c:v','libx264',
                     '-threads','4','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',str(raw)]
            proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=log,stderr=log)
            try:
                for i in range(count):
                    stamp=i/30
                    encoded=page.evaluate("""t=>{window.__timelines.story.seek(t)
                         return document.querySelector("canvas").toDataURL("image/png").split(",")[1]}""",stamp)
                    frame=base64.b64decode(encoded,validate=True)
                    slot=next(j for j in range(4) if stamp<board['cuts'][j+1])
                    seen[slot].add(hashlib.sha256(frame).digest())
                    proc.stdin.write(frame)
                proc.stdin.close()
                require(proc.wait(timeout=180)==0,'视频编码失败，请检查 render.log')
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                proc.stdin.close()
        finally:
            browser.close()
    unique=list(map(len,seen))
    require(min(unique)>=3,'发现静止分镜，检查动作时间轴')
    info=finish(raw,mix,board,work)
    require(info['frames']==count,'输出帧数异常')
    return dict(info,unique_frames_by_scene=unique)
