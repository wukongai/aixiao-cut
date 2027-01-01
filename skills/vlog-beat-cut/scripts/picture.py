"""The three looks share framing, conservative optical stabilization and SDR export."""
import json,math,subprocess as sp
from pathlib import Path
import numpy as np,cv2
from scout import FF,SAFE,travel,track_changes
from cutlist import FPS
from lettering import W,H,stamp
from vlog_route import TYPES


def cube(transfer,folder):
    # Convert BT.2020 HLG/PQ to a BT.709 display master before the creative look.
    if not transfer:return ''
    path=folder/(transfer+'.cube')
    if not path.exists():
        axis=np.linspace(0,1,33)
        b,g,r=np.meshgrid(axis,axis,axis,indexing='ij')
        rgb=np.stack([r,g,b],axis=-1).reshape(-1,3)
        if transfer=='arib-std-b67':
            linear=np.where(rgb<=.5,rgb**2/3,(np.exp((rgb-.55991073)/.17883277)+.28466892)/12)
            linear=linear**1.17*8.4
        else:
            x=rgb**(1/78.84375)
            linear=(np.maximum(0,x-.8359375)/(18.8515625-18.6875*x))**(1/.1593017578125)*100
        rec=linear@np.array([[1.66049,-.12455,-.01815],[-.58764,1.1329,-.1006],[-.07285,-.00835,1.11875]])
        rec=np.maximum(0,rec)
        signal=(rec/(1+rec))**(1/2.23)
        np.savetxt(path,signal,header='LUT_3D_SIZE 33',comments='',fmt='%.6f')
    return ',format=gbrp,lut3d=file='+path.name+':interp=tetrahedral'


def region(meta,shot):
    w,h=meta['w'],meta['h']
    cw=min(w,h*W/H);ch=cw*H/W
    code=shot['style']
    close=shot['close']
    base={'A':1.36,'B':1.15,'C':1.32}[code] if close else (1.075 if code=='C' else 1.)
    base=min(base,max(1,cw/(W*.78)))
    cw=int(cw/base/2)*2;ch=int(ch/base/2)*2
    if shot.get('panel_width'):cw,ch=shot['panel_width'],h//2*2
    x,y=shot['focus']
    x=int(min(w-cw,max(0,x*w-cw/2))/2)*2
    y=int(min(h-ch,max(0,y*h-ch/2))/2)*2
    return [x,y,cw,ch]


def getframes(file,meta,s,folder,probe=False):
    x,y,cw,ch=s['crop']
    w,h,fmt=(216,384,'gray') if probe else (W,H,'rgb24')
    transfer=meta['hdr'] if not probe else ''
    space=':in_color_matrix=bt2020' if transfer else ''
    scale_h=2*round(w*ch/cw/2) if s.get('panel_width') else h
    panel=f',pad={w}:{h}:0:(oh-ih)/2:black' if scale_h!=h else ''
    vf=(f'fps={FPS},crop={cw}:{ch}:{x}:{y},scale={w}:{scale_h}:flags=lanczos{space}{panel}'
        +cube(transfer,folder)+',format='+fmt)
    return [*FF,*SAFE,'-ss',str(s['start']),'-i',str(file),'-map','0:v:0','-an',
        '-vf',vf,'-frames:v',str(s['frames']),'-f','rawvideo','-']


def smooth(file,meta,shot,folder):
    n=shot['frames'];result=np.zeros((n,3),float)
    if shot['tracked']<.48 or shot['shake']<.42:
        return result,('特征不足，保留原运动' if shot['tracked']<.48 else '稳段直用')
    raw=sp.check_output(getframes(file,meta,shot,folder,True),cwd=folder,stderr=sp.PIPE,timeout=90)
    x=np.frombuffer(raw,np.uint8).reshape(-1,384,216)
    if len(x)!=n:raise ValueError('有效帧不足，请换片。')
    flow=np.array([[0,0,0,1],*(travel(a,b) for a,b in zip(x,x[1:]))])
    _,valid=track_changes(flow)
    if valid.mean()<.7:return result,'遮挡或主体运动，保留原运动'
    steps=flow[:,:3].copy()
    steps[~valid]=0
    path=steps.cumsum(0)
    kernel=np.exp(-.5*(np.arange(-6,7)/2.5)**2);kernel/=kernel.sum()
    lo=np.stack([np.convolve(np.pad(v,(6,6),mode='edge'),kernel,'valid') for v in path.T],axis=-1)
    delta=(lo-path)*.86
    # OpenCV uses counter-clockwise angle in image coordinates.
    delta[:,:2]*=W
    delta[:,2]*=-180/math.pi
    if np.max(abs(delta[:,:2]))>25 or np.max(abs(delta[:,2]))>1.05:
        return result,'大幅运动，保留原速度'
    return delta,'轻稳像'


def tone(shot,pos):
    grade=TYPES[shot['style']]['palette']['grade']
    channel=np.arange(256,dtype='f')/255
    lift=grade['lift']+np.clip((110-shot['exposure'])/960,-.023,.032)
    values=channel+np.sin(channel*np.pi)*lift
    film=np.interp(values,[0,.06,.18,.36,.56,.75,.92,1],[.024,.057,.168,.375,.602,.784,.909,.959])
    film=(film-.48)*grade['contrast']+.48
    # Restore contrast conservatively for bright phone HDR.
    if shot.get('transfer') and shot['exposure']>140:
        amount=min(1.,(shot['exposure']-140)/23)
        film=film+amount*np.interp(channel,[0,.22,.46,.68,.9,1],[0,-.060,-.117,-.078,.011,.022])
    heat=(grade['warm']+shot['warm'])/255
    if shot.get('transfer') and shot['exposure']>140:heat-=.025
    if shot['style']=='A':
        rgb=[film*1.042-.013*(1-channel)+heat*np.sin(channel*2.6),film*1.01+.014*(1-channel),film*.95+.043*(1-channel)-heat*np.sin(channel*2.6)]
    elif shot['style']=='C':
        rgb=[film*1.01+heat*np.sin(channel*2.6),film*1.008+.002,film*1.006+.003-heat*np.sin(channel*2.6)]
    else:
        rgb=[film*1.022+(.016+heat)*np.sin(channel*2.55),film*.998+.0025,film*.954+.012-(.018+heat)*np.sin(channel*2.7)]
    lut=np.clip(np.stack(rgb,axis=1)*255+.5,0,255).astype('uint8').reshape(256,1,3)
    sat=grade['saturation']
    mat=(np.array([[.2126,.7152,.0722]]*3)*(1-sat)+np.eye(3)*sat).astype('f')
    ys,xs=np.ogrid[-1:1:H*1j,-1:1:W*1j]
    fall=np.maximum(.90,1-.040*(xs**2+ys**2)**1.41)
    if shot.get('action_cut'):
        if not shot.get('panel_width'):
            # Reserve contrast for a short caption, never dim the center of the product.
            if shot.get('ink'):
                band=ys-(shot['ink'][1]+shot['ink'][3])/H+1
                fall*=1-.49*np.exp(-band**2*9-(xs+1.)**2*.36)
        elif shot['style']=='C':
            fall*=.96
    elif pos==0:fall*=1-.46*np.exp(-((ys+.137)**2*11+xs**2*.34))
    vign=cv2.merge([fall.astype('float32')]*3)
    def apply(im):
        img=cv2.LUT(cv2.transform(im,mat),lut)
        return cv2.multiply(img,vign,dtype=cv2.CV_8U)
    return apply


def transform(im,shot,k,pos,delta,room):
    n=shot['frames'];t=k/max(n-1,1);dx,dy,angle=delta
    if shot.get('action_cut') and shot['style']=='C':
        ease=t*t*(3-2*t)
        zoom=1.+(.058 if not shot['close'] else .028)*(ease if pos%2==0 else 1-ease)
    elif shot['style']=='A':
        zoom=1.0+.053*t+.088*math.exp(-k*.43)+(.115 if pos%3==2 else .048)*t**12
    elif shot['style']=='B':
        zoom=1.0+(.078 if pos==0 else .022)*t
    else:zoom=1.+(.095 if pos or shot['close'] else .064)*(1-(1-t)**2)
    matrix=cv2.getRotationMatrix2D((W*.5,H*.5),angle,zoom+room)
    matrix[0,2]+=dx;matrix[1,2]+=dy
    return cv2.warpAffine(im,matrix,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101)


def render(file,meta,shot,pos,folder,art,director=None):
    shot['crop']=region(meta,shot)
    shot['transfer']=meta['hdr']
    correction,shot['stability']=smooth(file,meta,shot,folder)
    room=float(max(np.max(abs(correction[:,:2]))*2.15/W+math.radians(np.max(abs(correction[:,2])))*1.9,0))
    shot['stabilizer_margin']=round(room,4)
    g=tone(shot,pos)
    target=folder/f'{pos}.mp4'
    enc=[*FF,'-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r',str(FPS),'-i','-','-an',
        '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast',
        '-crf','15','-threads','3','-profile:v','high','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-g','48',str(target)]
    with sp.Popen(getframes(file,meta,shot,folder),cwd=folder,stdout=sp.PIPE,bufsize=6*W*H) as src, sp.Popen(enc,stdin=sp.PIPE) as dest:
        try:
            for j in range(shot['frames']):
                b=src.stdout.read(W*H*3)
                if len(b)!=W*H*3:raise ValueError('无法解码完整稳段，请检查 '+file.name)
                im=np.frombuffer(b,np.uint8).reshape(H,W,3)
                rgb=g(transform(im,shot,j,pos,correction[j],room))
                if director:
                    bgr=director.frame(pos,j,cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
                    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                stamp(rgb,art,j,shot['frames'])
                dest.stdin.write(rgb.tobytes())
            dest.stdin.close()
            if src.wait(timeout=60) or dest.wait(timeout=60):raise ValueError('编码失败，检查可写空间和 FFmpeg。')
        finally:
            for process in (src,dest):
                if process.poll() is None:process.kill()
    return target


if __name__=='__main__':
    assert region(dict(w=1920,h=1080),dict(style='B',close=False,focus=[.5,.5]))[0]>0
    print(json.dumps({'ok':True}))
