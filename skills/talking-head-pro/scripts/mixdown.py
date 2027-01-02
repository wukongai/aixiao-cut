"""Re-time original local bed to the program. Export three synchronized stems and a stereo master."""
import math,random,array,subprocess as sp
from pathlib import Path
from render import clip_filters
from pickup import wav
from score import scoped
def run(*args):sp.run(['ffmpeg','-v','error','-n',*map(str,args)],check=True)
def accents(n,events,file):
    a=array.array('h',[0])*(48*n)
    rng=random.Random(803)
    for start,kind in events:
        if kind not in ('click','turn','drop'):raise ValueError('未知音效')
        span={'click':80,'turn':270,'drop':170}[kind]
        sig=0
        for j in range(min(48*span,len(a)-48*start)):
            i=j+start*48;t=j/48000;u=j/(48*span)
            sig=.8*sig+.2*rng.uniform(-1,1)
            if kind=='turn':x=4200*math.sin(math.pi*u)**2*sig
            elif kind=='drop':x=2600*math.sin(2*math.pi*(125*t-205*t*t))*math.exp(-5*u)
            else:x=(2200*math.sin(2*math.pi*980*t)+1800*sig)*math.exp(-7*u)
            a[i]=max(-24000,min(24000,a[i]+int(x)))
    wav(file,a)
def mix(program,job,base,dest):
    n=program['duration'];m=program['media'];secs=n/1000
    path=lambda k:scoped(base,m[k]['file'])
    voice=dest/'voice.wav';bed=dest/'music.wav';fx=dest/'fx.wav'
    if 'voice' not in m:raise ValueError('完整节目需要人声')
    cuts=job['edit']['keep'];flt=clip_filters(cuts,25,False)+f',aresample=48000,apad,atrim=duration={secs},highpass=f=70,acompressor=threshold=0.12:ratio=2.3:attack=8:release=140:makeup=1.30[v]'
    run('-i',path('voice'),'-filter_complex',flt,'-map','[v]','-ar',48000,'-ac',2,voice)
    accents(n,program['fx'],fx)
    params=['-i',voice,'-i',fx]
    if 'music'in m:
        f=m['music']['ms']/n
        if not .75<=f<=1.28:raise ValueError('配乐长度与旁白差距过大，请另选足长授权音乐')
        vol='0.18';last=-1
        for ms,db in program['music_events']:
            if not last<ms<n or not -80<=db<=-6:raise ValueError('配乐控制点有误')
            target=10**(db/20)
            vol=f'if(lt(t,{ms/1000}),{vol},{target:.5f})'
            last=ms
        audio=f"atempo={f:.7f},aresample=48000,apad,atrim=duration={secs},volume='{vol}':eval=frame,afade=in:d=0.12,afade=out:st={max(0,secs-1.3)}:d=1.3"
        run('-i',path('music'),'-af',audio,'-ar',48000,'-ac',2,bed);params+=['-i',bed]
    k=len(params)//2
    en=''.join('[%d:a]'%j for j in range(k))
    run(*params,'-filter_complex',en+f'amix=inputs={k}:duration=first:normalize=0,alimiter=limit=0.91:latency=1,loudnorm=I=-16:TP=-1.6:LRA=8,aresample=48000,apad,atrim=duration={secs}[m]','-map','[m]','-ac',2,dest/'master.wav')
