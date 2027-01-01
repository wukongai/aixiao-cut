"""One timeline for live clips, transitions, dialogue captions and audio."""
from __future__ import annotations
import cv2,numpy as np,subprocess as sp
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from concurrent.futures import ThreadPoolExecutor
from grade import conform
from footage import check,inspect
W,H=1080,1920
cv2.setNumThreads(2)

def font_paths(fonts,code):
    default=['/System/Library/Fonts/PingFang.ttc','/System/Library/Fonts/Hiragino Sans GB.ttc',
      '/System/Library/Fonts/STHeiti Medium.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
      'C:/Windows/Fonts/msyhbd.ttc','C:/Windows/Fonts/simhei.ttf']
    if fonts:
        if Path(fonts).is_file():default.insert(0,str(fonts))
        else:default[:0]=[str(Path(fonts)/f'NotoSansSC-{w}.otf') for w in ('Bold','Medium')]
    files=[Path(p) for p in default if Path(p).is_file()]
    if not files:raise ValueError('请指定已安装的中文字体')
    normal=next((x for x in files if 'Medium' in x.name),files[0])
    if code=='C':
        for p in ['/System/Library/Fonts/Supplemental/Songti.ttc','C:/Windows/Fonts/simsun.ttc',
                  '/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc']:
            if Path(p).exists():return Path(p),Path(p)
    return normal,files[0]

def layer(txt,hot,y,size,face,lead,accent,ink,code,report):
    def rgb(h):return tuple(bytes.fromhex(h[1:]))+(255,)
    left=code=='B'
    size=min(size,int((769 if not left else 748)/max(1,len(txt))))
    font=ImageFont.truetype(str(face),size,index=int(face.name=='Songti.ttc'))
    width=round(font.getlength(txt))
    start=150 if left else round(524-width/2)
    im=Image.new('RGBA',(W,340));d=ImageDraw.Draw(im)
    if left:
        d.rounded_rectangle((114,int(y-size*.43),124,int(y+size*.54)),4,fill=rgb(accent))
    k=txt.find(hot) if hot else -1
    for j,c in enumerate(txt):
        if '\u3400'<=c<='\u9fff' and (not font.getmask(c).getbbox() or bytes(font.getmask(c))==bytes(font.getmask('\u0378'))):
            raise ValueError('中文字体缺少字形 '+c)
        x=start+round(font.getlength(txt[:j]))
        col=rgb(accent if k>=0 and k<=j<k+len(hot) else ink)
        d.text((x,y),c,font=font,anchor='lm',fill=col,stroke_width=2,stroke_fill=(4,11,12,144))
    x1,y1,x2,y2=im.getbbox()
    if x1<80 or x2>918 or y1+1120<288 or y2+1136>1497:raise ValueError('字幕超出手机安全区，请重排 '+txt)
    report.append([x1,y1+1120,x2,y2+1136])
    a=im.getchannel('A')
    for sigma,off,op in [(4,4,.68),(18,5,.84)]:
        lay=Image.new('RGBA',im.size,(2,6,9,0))
        lay.putalpha(a.filter(ImageFilter.GaussianBlur(sigma)).point(lambda x:x*op))
        base=Image.new('RGBA',im.size)
        base.paste(lay,(0,off))
        im=Image.alpha_composite(base,im)
    x1,y1,x2,y2=im.getbbox()
    fg=np.array(im)[y1:y2,x1:x2]
    return lead,1120+y1,x1,fg[:,:,:3].astype(np.float32),fg[:,:,3:4].astype(np.float32)/255

def generate(words,style,mods,faces,report):
    a,b,c=words
    cfg=style['typography'];code=style['style_code']
    col=mods.get('accent',style['palette']['accent'])
    ink=style['palette']['ink'];scale=mods.get('scale',style['scale'])
    def make(t,y,pt,idx,lead):
        return layer(t,c,y,min(104,round(pt*scale)),faces[idx],lead,col,ink,code,report)
    if not b:return [make(a,179,min(90,int(764/len(a))),1,0)]
    return [make(a,112 if code=='B' else 116,cfg['small'],0,0),
            make(b,216,cfg['large'],1,1 if code=='B' else 2)]

def ease(v):
    v=max(0.,min(1.,v))
    return v*v*(3.-2.*v)
# Subtle moving-picture vignette and a soft contrast falloff behind the captions
v,u=np.ogrid[0:H,0:W]
burn=1-.36*np.exp(-((v-1308)/273.)**2)-.078*((u-528)**2/542**2+(v-902)**2/1030**2)**1.25
burn=np.clip(burn,0,1)
burn=np.repeat(burn[:,:,None],3,axis=2).astype('float32')
def compose(src,i,layers,frames,total):
    fr=cv2.multiply(src,burn,dtype=cv2.CV_8U)
    for k,(l,r) in enumerate(zip(frames,frames[1:])):
        if not l<=i<r: continue
        for lead,top,left,fg,mask in layers[k]:
            x=(i-l-lead+1)/4
            alpha=ease(x)*ease((r-i)/(4 if k==len(layers)-1 else 1.3))
            dy=round(16*(1-min(1,max(x,0)))**2)
            if not alpha:continue
            y=top+dy
            reg=fr[y:y+fg.shape[0],left:left+fg.shape[1]]
            reg[:]=np.clip(reg+(fg-reg)*(mask*alpha),0,255).astype('uint8')
    if i<5 or i>=total-8:fr=cv2.convertScaleAbs(fr,alpha=min(.79+.21*ease(i/4.),1-.87*ease((i-total+8)/8.0)))
    return fr

def readframes(path,n,push):
    dec=sp.Popen(['ffmpeg','-v','error','-nostdin','-threads','2','-i',str(path),'-an','-filter_threads','2','-vf',
        'scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=rgb24','-f','rawvideo','-'],stdout=sp.PIPE)
    try:
        for j in range(n):
            data=dec.stdout.read(W*H*3)
            if len(data)!=W*H*3:raise ValueError('镜头解码不完整')
            fr=np.frombuffer(data,dtype=np.uint8).reshape(H,W,3)
            if push:
                mag=1+push*(1-(1-j/(n-1))**1.52)
                m=cv2.getRotationMatrix2D((670,971),0,mag)
                fr=cv2.warpAffine(fr,m,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
            yield fr
    finally:
        dec.stdout.close()
        if dec.wait()!=0:raise ValueError('输入媒体无法完整解码')

def directed_montage(shots, edges, style, tmp):
    from shot_clock import windows
    spans=windows(shots,edges)
    with ThreadPoolExecutor(max_workers=2) as pool:
        clips=list(pool.map(lambda i:conform(shots[i],spans[i][1],i,style,tmp),range(len(shots))))
    tail=[]
    for shot,clip,(offset,n,enter,leave) in zip(shots,clips,spans):
        next_tail=[]
        for j,im in enumerate(readframes(clip,n,shot['push'])):
            if j>=n-leave:
                next_tail.append(im)
                continue
            if j<enter:
                u=ease((j+.5)/enter)
                im=cv2.addWeighted(tail[j],1-u,im,u,0.)
            yield offset+j,im
        tail=next_tail

def montage(shots,edges,style,tmp):
    if 'dissolve' in shots[0]:
        yield from directed_montage(shots,edges,style,tmp)
        return
    overlap=style['overlap']
    if overlap%2 or overlap<2 or overlap>24:raise ValueError('过渡长度无效')
    counts=[b-a+overlap for a,b in zip(edges,edges[1:])]
    with ThreadPoolExecutor(max_workers=2)as pool:
        paths=list(pool.map(lambda i:conform(shots[i],counts[i],i,style,tmp),range(len(shots))))
    last=[]
    for ix,(clip,n) in enumerate(zip(paths,counts)):
        end=[]
        for j,im in enumerate(readframes(clip,n,shots[ix]['push'])):
            t=edges[ix]+j-overlap//2
            if j>=n-overlap:
                if ix<len(shots)-1:end.append(im)
                elif t<edges[-1]:yield t,im
            elif j<overlap:
                if ix:
                    u=ease((j+.5)/overlap)
                    yield t,cv2.addWeighted(last[j],1-u,im,u,0.)
                elif t>=0:yield t,im
            else:yield t,im
        last=end

def render(shots,edges,words,cuts,style,font,audio,tmp,target,ends=None):
    total=edges[-1];boxes=[];faces=font_paths(font,style['style_code'])
    # Each local caption change starts and ends at its shot boundary.
    timeline=sorted(set(cuts+edges+(ends or [])))
    layers=[]
    for f in timeline[:-1]:
        i=int(np.searchsorted(cuts,f,side='right'))-1
        ix=int(np.searchsorted(edges,f,side='right'))
        o=style['overrides'].get(str(ix),{})
        layers.append(generate(words[i],style,o,faces,boxes) if 0<=i<len(words) and (not ends or f<ends[i]) else [])
    # Coalesce units spanning the same style to avoid re-animating a caption at a cut.
    groups=[];starts=[];last=None
    for i,f in enumerate(timeline[:-1]):
        ix=int(np.searchsorted(edges,f,side='right'))
        o=style['overrides'].get(str(ix),{})
        key=(bool(layers[i]),int(np.searchsorted(cuts,f,side='right')),o.get('accent'),o.get('scale'))
        if key!=last:starts.append(f);groups.append(layers[i])
        last=key
    starts.append(total)
    if not groups[-1]:
        groups.pop();starts.pop()
    enc=sp.Popen(['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920',
        '-framerate','30','-i','pipe:0','-i',str(audio),'-filter_threads','2','-vf',
        'scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','fast','-crf','15',
        '-threads','5','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-g','60',
        '-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(total/30),str(target)],stdin=sp.PIPE)
    n=0
    try:
        for t,im in montage(shots,edges,style,tmp):
            if t!=n:raise ValueError('剪辑时间轴出现缺帧')
            enc.stdin.write(compose(im,t,groups,starts,total).tobytes());n+=1
    finally:
        enc.stdin.close()
        result=enc.wait()
    if result or n!=total:raise ValueError('导出失败，未得到完整视频')
    v=inspect(target);a=inspect(target,'a')
    if int(v['nb_frames'])!=total or abs(a['seconds']-v['seconds'])>.05 or (v['width'],v['height'])!=(W,H):
        raise ValueError('音画时长或输出规格异常')
    check(['ffmpeg','-xerror','-nostdin','-threads','3','-v','error','-i',target,'-f','null','-'])
    return dict(frames=n,duration=v['seconds'],fonts=[f.name for f in faces],caption_bounds=boxes,
                min_right=round(1-max(x[2] for x in boxes)/W,4),min_bottom=round(1-max(x[3] for x in boxes)/H,4),
                min_top=round(min(x[1] for x in boxes)/H,4),full_decode=True)

if __name__=="__main__":
    assert ease(0)==0 and ease(1)==1 and ease(.5)==.5
    assert compose(np.zeros((H,W,3),np.uint8),10,[],[],60).shape==(H,W,3)
    print('{"ok":true}')
