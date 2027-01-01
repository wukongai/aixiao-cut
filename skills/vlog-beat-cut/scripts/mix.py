"""The packaged recordings are original instrumentals with measured beat grids."""
import json, subprocess as sp
from pathlib import Path
import numpy as np
from scout import FF,SAFE
from cutlist import FPS
from vlog_route import HOME,TYPES

SR=48000
SPF=SR//FPS

def decoded(source,at,length):
    cmd=[*FF,*SAFE]

    cmd+=['-ss',str(at),'-i',str(source),'-map','0:a:0','-t',str(length/SR+.08),
          '-af','aresample=48000','-ac','2','-f','f32le','-']
    audio=np.frombuffer(sp.check_output(cmd,timeout=48,stderr=sp.PIPE),'<f4').reshape(-1,2)
    if len(audio)<length-2400:raise ValueError('请检查音轨长度，实际可用音频太短。')
    return np.pad(audio[:length],((0,max(0,length-len(audio))),(0,0)))


def envelope(a,fade):
    ramp=np.sin(np.linspace(0,np.pi/2,min(fade,len(a)//2)))[:,None]
    a[:len(ramp)]*=ramp
    a[-len(ramp):]*=ramp[::-1]


def musicbed(settings,frames):
    tpl=TYPES[settings['base']]['audio']
    track=HOME/'assets'/tpl['music']
    # Repeat only an integer number of complete bars if a slow cut outlasts the score.
    n=frames*SPF
    bars={'A':10,'B':8,'C':8}[settings['base']]
    loop=round(bars*4*60*SR/tpl['bpm'])
    data=decoded(track,tpl['offset'],min(n,loop))
    bed=np.tile(data,(int(np.ceil(n/len(data))),1))[:n]
    for j in range(loop,n,loop):
        f=min(j,360,n-j)
        bed[j-f:j]*=np.linspace(1,0,f)[:,None]
        bed[j:j+f]*=np.linspace(0,1,f)[:,None]
    bed[:192]*=np.linspace(0,1,192)[:,None]
    end=round(SR*(.32 if settings['base']=='A' else .56))
    bed[-end:]*=np.sin(np.linspace(np.pi/2,0,end))[:,None]
    return bed


def mux(folder,out,shots,files,infos,prefs,warnings,credit=''):
    frames=sum(k['frames'] for k in shots)
    n=frames*SPF
    bed=musicbed(prefs,frames)
    bed*=min(7,.16/max(1.e-5,float(np.sqrt((bed**2).mean()))))
    bed*=10**(prefs['music']/20)
    if prefs.get('pack')=='studio':
        from studio import foley
        foley(bed,shots,SR)
    mixed=[]
    if prefs['room']:
        for i,s in enumerate(shots):
            f=s['file']
            if 'freeze_of' in s or not infos[f]['audio']:continue
            pos=s['at']*SPF;length=s['frames']*SPF
            amb=decoded(files[f],s['start'],length)
            if np.abs(amb).max()<.001:continue
            envelope(amb,round(SR*.045))
            bed[pos:pos+length]+=prefs['room']*amb
            mixed.append(i+1)
        if not mixed:warnings.append('这批实拍没有可用的同期声，仅保留背景音乐。')
        elif len(mixed)<sum('freeze_of' not in s for s in shots):warnings.append('部分原片静音，仅混入有声镜头。')
    limit=max(1,float(np.max(np.abs(bed)))/.87)
    track=folder/'mix.raw'
    (bed/limit).astype('<f4').tofile(track)
    edit=folder/'list.txt'
    # The duration in a short MP4 container is rounded to milliseconds.
    # Tell concat the cut's frame length so that this error never accumulates.
    edit.write_text(''.join(f"file '{i}.mp4'\nduration {shot['frames']/FPS:.9f}\n"
                            for i,shot in enumerate(shots)),encoding='ascii')
    sp.run([*FF,'-f','concat','-safe','1','-i',str(edit),'-f','f32le','-ar',str(SR),'-ac','2','-i',str(track),
        '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','224k','-map_metadata','-1',
        *(['-metadata','comment='+credit] if credit else []),'-t',str(frames/FPS),'-movflags','+faststart','-n',str(out)],timeout=100,check=True)
    return dict(original_sound=mixed,source_pct=round(prefs['room']*100),music_gain_db=prefs['music'],
                peak=round(float(np.max(abs(bed/limit))),4),samples=n)


def check(out,frames):
    report=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=width,height,codec_name,codec_type,duration,nb_frames','-of','json',str(out)],timeout=10))
    v,a=report['streams']
    if (v['width'],v['height'],v['codec_name'],a['codec_name'],int(v['nb_frames']))!=(1080,1920,'h264','aac',frames):
        raise ValueError('导出分辨率、帧数或音轨不符。')
    if max(abs(float(t['duration'])-frames/FPS) for t in (v,a))>1/FPS:raise ValueError('音画时长不符。')
    sp.run([*FF,'-i',str(out),'-f','null','-'],timeout=125,check=True)
    return report


if __name__=='__main__':
    assert all((HOME/'assets'/t['audio']['music']).is_file() for t in TYPES.values())
    print(json.dumps({'ok':True}))
