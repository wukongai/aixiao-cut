"""Conform live footage to the vertical canvas. Per-lens correction precedes the selected look."""
from __future__ import annotations
from pathlib import Path
import subprocess as sp
import numpy as np
from footage import check,inspect
def grade(kind, code, warmth, hlg, dest):
    n=36
    b,g,r=np.mgrid[0:n,0:n,0:n]/(n-1)
    z=np.stack([r,g,b],-1)
    exp,contrast,sat={
      'night':(1.14,1.11,.88),'hand':(1.12,1.08,1.),
      'time':(.99,1.23,1.),'edl':(.98,1.23,.88),
      'code':(1.2,1.12,1.),'dawn':(1.0,1.10,1.05),
      'city':(1.18,1.06,1.),'edl-alt':(1.1,1.04,.8),'desk':(3.56,1.07,1.14),'factory':(.98,1.21,.96)}.get(kind,(1.,1.07,1.))
    if hlg:
        # HLG opto-electronic transfer and BT.2020 primaries to a restrained SDR output.
        v=np.where(z<=.5,z*z/3.,(np.exp((z-.55991073)/.17883277)+.28466892)/12.)
        v=v@np.array([[1.66049,-.58764,-.07285],[-.12455,1.1329,-.00835],[-.01815,-.10058,1.11873]]).T
        v=np.maximum(0,v)
        z=(v*2.1/(1+v*1.25))**.465
    # Protect amber highlights. Steer the blue and green highlights to petrol.
    blue=np.clip((z[:,:, :,2]-z[:,:,:,0])*2,0,1)
    green=np.clip((z[:,:,:,1]-z[:,:,:,0])*2,0,1)
    if kind=='code':
        z[:,:,:,2]+=green*.32
        z[:,:,:,1]-=green*.13
        z[:,:,:,0]+=green*.038
    if kind=='night':
        z[:,:,:,1]+=blue*.116
        z[:,:,:,2]-=blue*.036
        z[:,:,:,0]-=blue*.065
    y=(z@np.array([.2126,.7152,.0722]))[...,None]
    base=np.clip(y*exp,0,1)
    lum=base**contrast/(base**contrast+(1-base)**contrast+1e-9)
    v=lum+(z-y)*sat
    # Teal in the blacks, warm lights, soft shoulder, open shadows.
    cool=np.array([-.039,.028,.042])
    warm=np.array([.073,.010,-.061])
    if kind=='time':warm*=.55
    v+=cool*(np.maximum(0,1-lum*1.62)**1.28)*np.minimum(lum*9,1)
    v+=warm*np.clip((lum-.29)/.5,0,1)*np.clip((1-lum)*4,0,1)
    if code=='B':
        brightness=np.clip((v@np.array([.2126,.7152,.0722]))[...,None],0,1)
        shadow=np.array([.002,.012,.027])
        gold=np.array([1.23,.92,.54])
        amber=shadow+gold*brightness**1.28
        v=v*.31+.67*amber
        v+=.13*np.clip((brightness-.61)/.39,0,1)**2
    elif code=='C':
        v=np.maximum(0,v)**.932
        w=(v@np.array([.2126,.7152,.0722]))[...,None]
        v=(.82*v+.18*w)*np.array([1.036,.983,.905])+np.array([.047,.026,.009])
        v+=np.maximum(0,1-w)*np.array([.011,.005,.02])
    v+=warmth*np.array([.075,.014,-.082])*(.3+.7*np.sin(np.pi*lum))
    v=v*.967+np.array([.009,.02,.028])
    v=np.where(v>.84,.84+.16*np.tanh((v-.84)/.16),v)
    v=np.maximum(v,[.006,.022,.034])
    np.savetxt(dest,v.reshape(-1,3),fmt='%.6f',header='LUT_3D_SIZE '+str(n),comments='')

def conform(row,count,index,style,temp):
    local=style['overrides'].get(str(index+1),{})
    cube=f'grade{index}.cube'
    grade(row['lens'],style['style_code'],local.get('warmth',style['palette']['warmth']),row['hlg'],temp/cube)
    path=Path(row['path']).resolve()
    start=row['start']
    span=count/30.
    if row['duration']-start<.8*span:start=max(0,row['duration']-span-.12)
    speed=min(row['velocity']*local.get('motion',style['motion']),(row['duration']-start-.055)/span)
    if speed<.46:raise ValueError('片段太短，请换长素材')
    row.update(actual_start=round(start,4),actual_speed=round(speed,5))
    mat='bt2020' if row['hlg'] else 'bt709'
    cx=row['x'];drift=row['drift']
    w=round(540*row['zoom'])*2;h=round(960*row['zoom'])*2
    # Compare landscape and tall vertical footage after rotation; never stretch to fit.
    filters=[f'setpts=(PTS-STARTPTS)/{speed}','fps=fps=30:round=near','tpad=stop_mode=clone:stop_duration=0.16',f'trim=end_frame={count}',
             f"crop=w='trunc(min(iw,ih*9/16)/2)*2':h='trunc(min(ih,iw*16/9)/2)*2':x='max(0,min(iw-ow,iw*({cx}+({drift})*(n/{count-1}-.5))-ow/2))':y='(ih-oh)/2'",
             f'scale={w}:{h}:in_color_matrix={mat}:out_range=full:flags=lanczos','format=gbrp',
             "crop=1080:1920:(iw-ow)/2:'(ih-oh)*0.45'",
             'lut3d=file='+cube+':interp=tetrahedral','setsar=1',
             'scale=in_range=full:out_range=tv:out_color_matrix=bt709','format=yuv420p']
    out=temp/f'conform{index}.mp4'
    args=['ffmpeg','-nostdin','-n','-loglevel','error','-filter_threads','3','-threads','3',
        '-ss',str(start),'-t',str(speed*(span+.053)),'-an','-protocol_whitelist','file','-i',str(path),'-vf',','.join(filters),
        '-an','-threads','3','-c:v','libx264','-crf','14','-preset','veryfast','-colorspace','bt709',
        '-color_primaries','bt709','-color_trc','bt709','-g','30',str(out)]
    sp.run(args,check=True,timeout=190,cwd=temp,stdout=sp.DEVNULL)
    if int(inspect(out)['nb_frames'])!=count:raise ValueError('可用镜头长度不足，停止出片')
    return out

if __name__=="__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'test.cube'
        grade('neutral','C',0,False,path)
        table=np.loadtxt(path,skiprows=1)
        assert table.shape==(36**3,3) and np.isfinite(table).all()
    print('{"ok":true}')
