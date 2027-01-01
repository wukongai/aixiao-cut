"""Edit the existing A score. Recut two existing beats before the resolution.
Light parallel compression, transient accents and two breaks follow the six camera cuts."""
from pathlib import Path
import numpy as np
import subprocess as sp
from footage import fingerprint
s=48000
def n(t):return round(t*s)
def frame(f,ops):
    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-nostdin','-i',f,'-af',ops,'-ac','2','-ar',str(s),'-f','f32le','-']),np.float32).copy().reshape(-1,2)
def write(f,x):
    sp.run(['ffmpeg','-v','error','-n','-nostdin','-f','f32le','-ar',str(s),'-ac','2','-i','pipe:0','-c:a','pcm_s24le',f],input=np.asarray(x,dtype='<f4').tobytes(),check=True)

SOURCE='1d9ead1124bb39cb1d1fd6701d33b4a7264488aea5d1507596f6c09cd4a342d0'
def pulse(p,folder,duration,shots):
    if fingerprint(p)!=SOURCE:raise ValueError('需要配套的原始鼓点音轨，请恢复配乐文件或改用自带音乐')
    if shots<1 or not 2.5<=duration/shots<=3.001:raise ValueError('节拍与旁白布局不一致')
    x=frame(p,'highpass=f=37,equalizer=f=122:t=q:w=0.85:g=1.6,equalizer=f=360:t=q:w=1.1:g=-1.6,equalizer=f=2650:t=q:w=0.9:g=-2,equalizer=f=8000:t=q:w=1.2:g=0.9')
    if len(x)!=n(18):raise ValueError('配套鼓点长度已变')
    y=x.copy()
    # Extend the final groove by two beats so its hit lands on the end of the last spoken phrase.
    q=n(14);j=n(1);m=n(.024)
    y[q:]=x[q-j:len(x)-j]
    a=np.linspace(0,1,m)[:,None]
    y[q-m:q]=(1-a)*x[q-m:q]+a*x[q-m-j:q-j]
    # Let the bass hit on a visual cut, keep the original space at the sentence break.
    low=frame(p,'highpass=f=49,lowpass=f=165,lowpass=f=158')
    top=frame(p,'highpass=f=650,highpass=f=1200,lowpass=f=8600')
    def accent(src,start,t,d,g,fade=.013,pre=.002):
        z=src[n(start):n(start)+n(d)].copy()
        z[:n(pre)]*=np.linspace(0,1,n(pre))[:,None]
        z[-n(fade):]*=np.linspace(1,0,n(fade))[:,None]**1.5
        y[n(t):n(t)+len(z)]+=z*g
    for t in (1.,2.,3.,5.,6.,7.,9.,10.,11.,12.5,13.,14.,15.,16.):
        accent(low,4,t,.23,.82 if t%3==0 else .43,.086)
    for t in (1.5,3.5,5.5,6.5,7.5,9.5,11.5,13.5,15.5):
        accent(top,.746,t-.004,.11,.57,.055,.001)
    for t in (2.75,5.75,8.75,11.75,14.75):
        accent(top,1.121,t+.121,.071,.62,.035,.001)
    # Briefly pull back just before the cut to the mechanism, then lift into the final skyline.
    env=np.array([[0,1.15],[.14,1.1],[.5,.95],[2.97,1],[3,1.11],[4,1.05],[5.68,1],[5.87,.42],[5.984,.37],[6,1.21],[6.25,1.13],[8.8,1.04],[9,1.12],[11.65,1.05],[11.93,.66],[11.99,.64],[12,1.13],[14.72,1.04],[14.94,.75],[15,1.12],[16.31,.95],[16.69,.9],[17.02,1.14],[17.33,1],[17.68,.85],[17.995,0]])
    y*=np.interp(np.arange(n(18))/s,env[:,0],env[:,1])[:,None]
    y*=.92/max(abs(y.min()),abs(y.max()))

    # Keep the first six bars intact. Continue on the beat, then land on the original tail.
    if shots>6:
        mid=np.tile(y[n(3):n(15)],(1+(shots-7)//4,1))[:n(3*(shots-6))]
        y=np.vstack([y[:n(15)],mid,y[n(15):]])
        for sec in range(15,shots*3-2,12):
            a=n(sec);b=n(.003)
            y[a-b:a]*=np.linspace(1,.15,b)[:,None]
            y[a:a+b]*=np.linspace(.15,1,b)[:,None]
    output=folder/'source-fx.wav'
    write(output,y)
    rate=round(s*3*shots/duration)
    data=frame(output,f'asetrate={rate},aresample=48000,acompressor=threshold=-14dB:ratio=2.1:attack=19:release=112:makeup=1.3,alimiter=limit=.94:level=0:latency=1')
    data=np.pad(data,((0,max(0,n(duration)-len(data))),(0,0)))[:n(duration)]
    master=folder/'sync-bed.wav'
    write(master,data)
    return master,round(360*shots/duration,2)
