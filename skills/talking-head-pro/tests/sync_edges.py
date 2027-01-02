"""Measure CPU-only audio/video cuts against alternating tones and colours at off-frame boundaries."""
from pathlib import Path
import sys,tempfile,subprocess as sp,json,wave
import numpy as np,cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from episode import render_source
cv2.setNumThreads(1)
with tempfile.TemporaryDirectory() as td:
    root=Path(td);clip=root/'clock.mp4'
    sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i',r'nullsrc=size=128x96:rate=30000/1001:duration=21,geq=lum=if(mod(floor(T)\,2)\,200\,35):cb=128:cr=128',
        '-f','lavfi','-i',r'aevalsrc=sin(2*PI*440*t)*if(mod(floor(t)\,2)\,0.85\,0.05):s=48000:d=21','-c:v','libx264','-threads','1','-c:a','aac',str(clip)],check=True)
    edl=[];cursor=0
    for i in range(20):
        n=413+((i%4)*11);a=i*1000+108+(i%3)*7
        edl.append([a,a+n,cursor,cursor+n]);cursor+=n
    frames,_=render_source(clip,dict(keep=edl,duration=cursor),root)
    with wave.open(str(root/'voice.wav')) as f:pcm=np.frombuffer(f.readframes(f.getnframes()),np.int16)
    film=cv2.VideoCapture(str(root/'camera.mp4'));light=[]
    while True:
        ok,frame=film.read()
        if not ok:break
        light.append(frame[48,64,0]>120)
    film.release()
    assert frames==len(light)==len(pcm)//1920
    edges=(np.where(np.diff(light))[0]+1)*40
    target=np.array([r[2] for r in edl[1:]])
    assert len(edges)==len(target) and np.abs(edges-target).max()<=20
    energy=np.abs(pcm.astype(np.float64)/32768)
    for j,k in enumerate(target):
        assert (energy[(k-18)*48:(k-2)*48].mean()>.19)==bool(j%2)
        assert (energy[(k+2)*48:(k+18)*48].mean()>.19)!=bool(j%2)
    print(json.dumps(dict(passed=len(edges),source_fps='30000/1001',frames=frames,edges=edges.tolist(),target=target.tolist(),max_frame_error_ms=int(np.abs(edges-target).max()))))
