"""第三档宿主回接。仅接收导演工程和输出目录，不接收产品、镜头、关键时间或标题。"""
from pathlib import Path
import sys,subprocess as sp,functools,math,re,json,hashlib
import numpy as np,cv2 as cv
sys.path.insert(0,sys.argv[4])
from material_review import POINTING
from original import clockbook
from source import read,sha
cv.setNumThreads(3)
root=Path(sys.argv[2]);dest=Path(sys.argv[3]);dest.mkdir()
clock=root/'output/timed'
doc,lock=clockbook(clock)
assert lock['vertical'] and lock['fps']==25 and doc['production']['look'] in ('commerce','business','knowledge')
assert sha(clock/'camera.mp4')==read(clock/'binding.json')['camera']
assert sha(clock/'voice.wav')==lock['voice']
study=read(root/'取材复核.json')
visual=read(Path(sys.argv[5]))['shots']
commerce=doc['production']['look']=='commerce'
attention={h['cue'] for h in study['attention']}
T=read(clock/'alignment.json')['chars']
shots={s['id']:s for s in doc['shots']}
palette=doc['production']['palette']
frames=lock['frames'];W,H=1080,1920;AA=cv.LINE_AA
bg,iv,soft,gold,alt=[tuple(bytes.fromhex(palette[tag][1:])[::-1]) for tag in ['bg','ink','muted','accent','second']]
def simple(s):return re.sub(r'\W','',s)
def frame(ms):return round(ms*25/1000)
def sat(v):return min(1,max(v,0))
def smooth(v):v=sat(v);return v*v*(3-2*v)
def ease(v):return 1-(1-sat(v))**3
def timed_lines():
    # 只使用原话和原片的逐字时间。在自然语气间断行。否定劝阻整组出现。
    groups=[]
    for r in doc['captions']:
        cue=r['cue'];shot=shots[cue]
        z=r['offset'];parts=[]
        for p in re.findall(r'[\w]+[^\w]*',r['text']):
            q=simple(p)
            if q:parts.append((q,z));z+=len(q)
        if not parts:continue
        def block(phrases,end):
            q=''.join(x[0] for x in phrases)
            if len(q)>10 and len(phrases)>1 and not shot['intent'].get('needs_review'):
                # 遇到重复应答或指代词组，优先让句子在完整的语气边界换行。
                def cost(j):
                    s=''.join(v[0] for v in phrases[:j])
                    rest=''.join(v[0] for v in phrases[j:])
                    if min(T[phrases[j][1]]-T[phrases[0][1]],end-T[phrases[j][1]])<550:return 100
                    return abs(len(s)-len(q)/2)-(5 if POINTING.search(rest[:3]) else 0)+(8 if phrases[j-1][0]==phrases[j][0] else 0)
                j=min(range(1,len(phrases)),key=cost)
                if min(T[phrases[j][1]]-T[phrases[0][1]],end-T[phrases[j][1]])>=550:
                    block(phrases[:j],T[phrases[j][1]]);block(phrases[j:],end);return
            if len(phrases)==1:
                if len(q)<=11:lines=[q]
                else:
                    mid=min(range(max(3,len(q)//2-3),min(len(q)-2,len(q)//2+4)),key=lambda i:abs(i-len(q)/2)+10*bool(re.match('[A-Za-z0-9]+$',q[i-1:i+1]))+8*bool(q[i-1] in '不没是给已第喜有想这么'))
                    lines=[q[:mid],q[mid:]]
            else:
                best=min(range(1,len(phrases)),key=lambda j:abs(phrases[j][1]-phrases[0][1]-len(q)*.46))
                split=phrases[best][1]-phrases[0][1]
                lines=['，'.join(x[0] for x in phrases[:best]),'，'.join(x[0] for x in phrases[best:])]
            groups.append(dict(cue=cue,start=frame(T[phrases[0][1]]),stop=frame(end),lines=lines))
        block(parts,r['stop'])
    assert ''.join(simple(''.join(x['lines'])) for x in groups)==''.join(simple(r['text']) for r in doc['captions'])
    return groups
groups=timed_lines()
spans=doc['stage']['spans']
# 指代提示来自内置取材复核，放大区以该提示和导演重点原句的交集启动。无命中不造镜头。
events=[]
for span in spans:
    r=shots[span['cue']]
    marker=POINTING.search(simple(r['text']))
    if commerce and marker and r['id'] in attention and not r['intent'].get('needs_review'):
        start=frame(T[r['offset']+marker.start()])
        anchor=frame(r['focus_time'])
        stop=min(span['end'],start+4*25,max(start+25,anchor+25))
        match=next((q for q in visual if q['start']<=start<q['end'] and not q['faces'] and not q['price']),None)
        if match:stop=min(stop,match['end'])
        if match and stop>start+12:events.append(dict(cue=r['id'],start=start,stop=stop,signal=marker.group(0)))
cap=cv.VideoCapture(str(clock/'camera.mp4'))
pics=[]
for i in range(frames):
    ok,p=cap.read();assert ok
    pics.append(cv.cvtColor(cv.resize(p,(180,320),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY))
cap.release()
h,w=pics[0].shape[:2]
def centre(k,ref):
    # 跟踪实拍里运动和纹理同时集中的区域。无人工框、无商品识别词。
    m,n=180,320
    def gray(i):return pics[i]
    a,b=gray(max(k-2,ref)),gray(k)
    motion=cv.absdiff(a,b).astype(np.float32)
    edges=cv.Canny(b,45,120).astype(np.float32)
    y,x=np.mgrid[0:n,0:m]
    prior=np.exp(-.5*(((y/n-.40)/.125)**2+((x/m-.5)/.235)**2))
    mass=prior*(np.minimum(motion,42)+.16*edges+1.5)
    cx=(mass*x).sum()/mass.sum();cy=(mass*y).sum()/mass.sum()
    # 加权离散度同时覆盖施力端和受力端，快速动作不取单个峰值。
    rms=math.sqrt((mass*((x-cx)**2+(y-cy)**2)).sum()/mass.sum())
    return np.array([cx/m,cy/n,np.clip(.88*rms/m,.14,.188)])
for e in events:
    pts=np.array([centre(k,e['start']) for k in range(e['start'],e['stop'])])
    e['track']=[np.round(pts[max(0,k-5):k+6].mean(0),5).tolist() for k in range(len(pts))]
@functools.lru_cache(140)
def glyph(text,size,weight):
    s=sp.check_output([sys.argv[1],text,'PingFangSC-Semibold',str(size),str(weight/1000)])
    part=cv.imdecode(np.frombuffer(s,np.uint8),0)
    x,y,ww,hh=cv.boundingRect(part)
    return cv.resize(part[y:y+hh,x:x+ww],(round(ww/3),round(hh/3)),interpolation=cv.INTER_AREA)
def paste(canvas,fill,mask,x,y):
    x=int(x);y=int(y);a,b=mask.shape
    assert x>=0 and y>=0 and x+b<=W and y+a<=H
    dst=canvas[y:y+a,x:x+b];m=mask[:,:,None].astype(np.float32)/255
    dst[:]=dst*(1-m)+np.asarray(fill,dtype=np.float32)*m
def label(im,s,x,y,sz,colour,maxw,weight=26):
    mask=glyph(s,sz,weight)
    if mask.shape[1]>maxw:mask=glyph(s,max(14,int(sz*maxw/mask.shape[1])-1),weight)
    x=round(x-mask.shape[1]/2);y=round(y-mask.shape[0]/2)
    paste(im,(12,11,10),cv.dilate(mask,np.ones((4,4),np.uint8)),x+1,y+5)
    paste(im,colour,mask,x,y)
    return mask.shape[1]
def gear(im,x,y,l,r,c,th):
    for i in [-1,1]:
        for j in [-1,1]:
            a,b=x+i*l,y+j*l
            cv.polylines(im,[np.array([(a-i*r,b),(a,b),(a,b-j*r)],np.int32)],False,c,th,AA)
def lens(im,k,e):
    cx,cy,spread=e['track'][k-e['start']]
    x,y=round(W*cx),round(H*cy)
    t=ease((k-e['start']+1)/6)
    side=round(W*spread)
    dstx=277;dsty=1379;r=209
    mid=(x,y+side+9)
    crop=cv.getRectSubPix(im,(side*2,)*2,(float(x),float(y)))
    gear(im,x,y,side,38,gold,5)
    cv.line(im,mid,(x,dsty-r-105),iv,3,AA)
    cv.line(im,(x,dsty-r-105),(dstx,dsty-r-23),iv,3,AA)
    cv.circle(im,mid,9,gold,-1,AA)
    zoom=cv.resize(crop,(r*2,r*2),interpolation=cv.INTER_CUBIC)
    m=np.zeros((2*r,2*r),np.uint8);cv.circle(m,(r,r),r-2,255,-1,AA)
    paste(im,zoom,m,dstx-r,dsty-r)
    cv.circle(im,(dstx,dsty),r,iv,4,AA)
    cv.ellipse(im,(dstx,dsty),(r+13,r+13),-90,0,360*(k-e['start']+1)/(e['stop']-e['start']),gold,7,AA)
gradient=np.clip((np.arange(H,dtype=np.float32)-.48*H)/(.23*H),0,1)
gradient=gradient*gradient*(3-2*gradient)
gradient*=np.clip((.90*H-np.arange(H,dtype=np.float32))/(.06*H),0,1)*.92
gradient=gradient[:,None,None]
def render(k):
    shot=next(x for x in spans if x['first']<=k<x['end']);intent=shots[shot['cue']]
    u=smooth((k-shot['first'])/max(shot['end']-shot['first'],1))
    vari=shot['zoom'][0]*(1-u)+shot['zoom'][1]*u
    # 保留纵向全画面，机位的轻推拉只有上方实拍可见，原始声明区固定。
    ok,source=cap.read();assert ok
    full=cv.resize(source,(W,H),interpolation=cv.INTER_CUBIC)
    z=max(.92,vari)
    if shot['layout']=='close':z=1-.52*(1-vari)
    else:z=1-.20*(1-vari)
    base=cv.warpAffine(full,np.float32([[z,0,(1-z)*W*.5],[0,z,(1-z)*H*.37]]),(W,H),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
    base[1610:]=full[1610:]
    base[930:]=base[930:]*(1-gradient[930:])+np.asarray(bg,np.float32)*gradient[930:]
    event=next((x for x in events if x['start']<=k<x['stop']),None)
    if event:lens(base,k,event)
    row=next((x for x in reversed(groups) if x['start']<=k),groups[0])
    lines=list(row['lines'])
    # 特写旁长句沿语气、转折和词界分行，避免缩小成一排。
    if len(lines)==1 and len(lines[0])>(5 if event else 9):
        q=lines[0]
        def split_cost(j):
            terms=intent.get('terms',[])
            cross=any(w and w in q and w not in q[:j] and w not in q[j:] for w in terms)
            return (abs(j-len(q)/2)+4*cross+7*bool(q[j-1] in '很不没才最有第是还太想已')-
                    2*bool(re.match('哎|但|可是|所以|后来|然后|其实|因为|却|我就',q[j:])))
        pivot=min(range(max(2,len(q)//2-2),min(len(q)-1,len(q)//2+3)),key=split_cost)
        lines=[q[:pivot],q[pivot:]]
    when=frame(intent['focus_time'])
    scores=[(4 if intent['headline'] and simple(intent['headline']) in simple(s) else 0)+sum(1 for q in intent['terms'] if q in s)+.3*i for i,s in enumerate(lines)]
    hi=scores.index(max(scores))
    x=755 if event else 517
    maxw=425 if event else 893
    top=1286 if event else 1272
    accent=gold
    if len(lines)==1:
        label(base,lines[0],x,1385,116,accent,maxw,33)
    else:
        for i,s in enumerate(lines):
            age=k-row['start'];yy=top+i*161+round((1-ease((age+1)/5))*13)
            big=(i==hi)
            label(base,s,x,yy,(126 if event else 145) if big else 88,accent if big else iv,maxw,37 if big else 20)
    # 按导演重点原词和口播时间强调。不可拿虚构标题补内容。
    if not event:
        key=next((v for v in intent['terms'] if 2<=len(v)<=7 and v in ''.join(lines)
                  and not re.search(r'^(这个|基本|其实|就是|因为|如果|但是|然后|什么|那个|没有|已经|真的|时候|这里|怎么|一个|这样|里面|还是)',v)
                  and not re.search(r'[一二三四五六七八九十]'+re.escape(v),''.join(lines))),None)
        if key and row['stop']-row['start']>=22:
            pos=smooth((k-row['start'])/8)
            ww=label(base,key,523,1110-round(12*pos),54,iv,700,18)
            for side in (-1,1):
                px=523+side*(ww//2+26)
                cv.line(base,(px,1104),(px+side*round(65*pos),1104),gold,4,AA)
    # 细线只跟随说话节奏；字形不做缩放插值。
    w0=min(194,round(maxw*.40))
    pos=ease((k-row['start']+1)/10)
    x1=x-w0//2; y=1582
    cv.line(base,(x1,y),(x1+int(w0*pos),y),gold,6,AA)
    return base
cap=cv.VideoCapture(str(clock/'camera.mp4'))
r=dest/'pixels.mp4'
pr=sp.Popen(['ffmpeg','-nostdin','-n','-v','error','-f','rawvideo','-pixel_format','bgr24','-video_size','1080x1920','-framerate','25','-i','pipe:0','-an','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-crf','14','-preset','veryfast','-threads','5','-movflags','+faststart',str(r)],stdin=sp.PIPE)
for k in range(frames):pr.stdin.write(render(k).tobytes())
cap.release();pr.stdin.close();assert pr.wait()==0
decisions=dict(script=sha(Path(__file__)),clock=lock,roles=spans,foreground=events,typesetting=groups)
art=dict(clock=lock,pixels=sha(r),foley=None,origin='host-original',method='第三档独立渲染，读取锁定主轨与逐字时钟、镜位、重点和指代提醒。按读句布局重点字，命中指代时根据原片运动与边缘位置补同帧局部。无预填分镜。',credit='仅本地工程已绑定的原片主轨和原声，未用图库外片。',unfinished='回接后需复查原意与商品指代，仅作本地交付。',materials=[dict(cues=[i],need='free',why=('使用绑定主片的同步局部实拍，按内置指代提醒定位，对动作与画面进行复查。' if any(e['cue']==i for e in events) else '保留主片原声表演与物品状态，按导演原话展示重点及判断，未另用图解或素材替代实拍。')) for i in shots])
for name,data in [('宿主图层记录.json',decisions),('回执.json',art)]:
    with (dest/name).open('x') as f:json.dump(data,f,ensure_ascii=False,indent=2)
print(frames,[(e['start'],e['stop'],e['signal']) for e in events],groups,flush=True)
