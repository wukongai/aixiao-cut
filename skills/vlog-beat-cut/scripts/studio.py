"""Studio finishing runs inside the same preview, project, encoder and QC contract."""
import subprocess as sp
import numpy as np
from cutlist import FPS
from scout import FF
from studio_graphics import mark,poster,transitions,brand
from studio_optics import read_take,frame_views


def render(file,meta,s,i,folder,art,last,director=None):
    frames=read_take(file,meta,s,folder)
    still='freeze_of' in s
    images=poster(frames,s,art,clean=director is not None) if still else frame_views(frames,s)
    if director:frames.setflags(write=False)
    target=folder/f'{i}.mp4'
    cmd=[*FF,'-f','rawvideo','-pix_fmt','bgr24','-s','1080x1920','-r',str(FPS),'-i','-','-an',
         '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
         '-c:v','libx264','-preset','veryfast','-crf','15','-threads','3','-profile:v','high',
         '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-g','48','-n',str(target)]
    with sp.Popen(cmd,stdin=sp.PIPE) as enc:
        try:
            for j,pic in enumerate(images):
                if director:
                    pic,alpha=pic if still else (pic,None)
                    pic=director.frame(i,j,pic,frames[0 if still else j],alpha)
                    brand(pic,art,j,s['frames'])
                elif not still:
                    mark(pic,art,j,s['frames'])
                    transitions(pic,s,i,last,j,art[2])
                enc.stdin.write(pic.tobytes())
            enc.stdin.close()
            if enc.wait(timeout=60):raise ValueError('高级包装编码失败，检查 FFmpeg。')
        finally:
            if enc.poll() is None:enc.kill()
    return target


def foley(bed,shots,sr):
    """Deterministic paper, latch and slide transients tied to actual events."""
    rng=np.random.default_rng(274)
    def layer(at,x,gain,pan=0):
        a=max(0,round(at*sr));b=min(len(bed),a+len(x))
        if a>=b:return
        sig=x[:b-a]*gain/max(.0001,np.max(np.abs(x)))
        bed[a:b]+=sig[:,None]*np.array([1-pan,1+pan])
    def air(t,d,g):
        x=np.linspace(0,1,int(sr*d))
        noise=rng.normal(size=len(x))
        wave=np.convolve(noise,np.ones(15)/15,'same')-np.convolve(noise,np.ones(68)/68,'same')
        layer(t,wave*np.sin(np.pi*x)**3,g,.12)
    def click(t,g):
        x=np.arange(int(sr*.081))/sr
        sig=np.exp(-x*300)*rng.normal(size=len(x))+.47*np.sin(x*3560)*np.exp(-x*90)
        layer(t,sig,g)
    end=shots[-1]['at']/FPS
    duck=round(.30*sr)
    bed[round(end*sr)-duck:round(end*sr)]*=np.linspace(1,.33,duck)[:,None]
    for i,s in enumerate(shots):
        t=s['at']/FPS
        if 'freeze_of' in s:
            air(t-.425,.64,.18)
            x=np.arange(int(sr*.27))/sr
            layer(t,np.sin(2*np.pi*(56*x+1.5*(1-np.exp(-63*x))))*np.exp(-18*x),.38)
            click(t+.035,.25);click(t+.098,.16)
            s['cue']='lock'
        elif i==0 or s['phase'] in ('封条','拆封'):
            x=np.arange(int(sr*.46))/sr
            layer(t+.01,rng.normal(size=len(x))*np.sin(x*np.pi/.46)**.8*(.23+np.sin(158*x)**6),.16,-.10)
            s['cue']='paper'
        elif s['close'] or s['phase'] in ('解锁','正面','细节'):
            click(t+.035,.19);click(t+.094,.08)
            s['cue']='click'
        else:
            air(t-.19,.39,.12)
            s['cue']='swish'

