"""整轨识别，先按静音分批解码，再把所有字还原到全局时间线。"""
from input_media import *
from alignment import local_asr
from concurrent.futures import ThreadPoolExecutor
import threading
def transcribe(src,out,seconds):
    require(local_asr(),'需本机 SenseVoice 和词表')
    np,rec,_=local_asr()
    data=run(['ffmpeg','-v','error','-xerror','-nostdin','-i',src,'-map','0:a:0','-vn',
        '-af','aresample=16000:async=1:first_pts=0','-ac',1,'-ar',16000,'-f','s16le','-'],stdout=sp.PIPE).stdout
    x=np.frombuffer(data,dtype=np.int16)
    length=len(x)/16000
    require(abs(length-seconds)<1.5,'整轨解码长度不符，不从残片选点')
    rms=np.concatenate([np.sqrt((x[k:min(k+1600000,len(x)//160*160)].reshape(-1,160).astype('float32')**2).mean(axis=1))
                         for k in range(0,len(x)//160*160,1600000)])
    smooth=np.convolve(rms,np.ones(14)/14,mode='same')
    zones=[];a=0
    while a<len(x):
        b=len(x)
        if b-a>16000*31:
            i=a//160+2080
            b=(i+int(np.argmin(smooth[i:i+760])))*160
        zones.append((a,b));a=b
    print('整条音轨',round(length,3),'秒，连续识别',len(zones),'批',flush=True)
    workers=threading.local()
    def decode(pair):
        if not hasattr(workers,'recog'):
            import sherpa_onnx as so
            workers.recog=so.OfflineRecognizer.from_sense_voice(model=str(model_root()/'model.int8.onnx'),
                tokens=str(model_root()/'tokens.txt'),language='zh',num_threads=3,use_itn=True)
        rec=workers.recog
        a,b=pair;start=max(0,a-6400);stop=min(len(x),b+6400)
        s=rec.create_stream();s.accept_waveform(16000,x[start:stop].astype('float32')/32768.)
        rec.decode_stream(s);r=s.result
        toks=[]
        for key,t in zip(r.tokens,r.timestamps):
            token=key.strip().strip('▁').strip()
            time=round(start/16000+t,3)
            if not token or time<a/16000 or time>=b/16000 or token.startswith('<'):continue
            toks.append((token,time))
        return toks
    tokens=[];report=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for j,words in enumerate(pool.map(decode,zones)):
            a,b=zones[j];tokens.extend(words)
            report.append(dict(start=a/16000,end=b/16000,tokens=len(words)))
            if (j+1)%30==0 or j+1==len(zones):print('整场语音',j+1,'/',len(zones),stamp(b/16000),flush=True)
    require(report[0]['start']==0 and report[-1]['end']==length and all(
        u['end']==w['start'] for u,w in zip(report,report[1:])),'语音有缺口')
    dump(out/'覆盖.json',dict(samples=len(x),seconds=length,sample_rate=16000,uncovered_seconds=0,windows=report))
    dump(out/'逐词.json',tokens)
    rows=units(tokens,rms,length)
    require(rows,'无可用语音')
    dump(out/'转写.json',rows)
    print('识别',len(rows),'组原话',flush=True)
    return rows

def units(tokens,rms,length):
    words=[];rows=[]
    def flush(punct):
        if not words:return
        t=''.join(i[0] for i in words)
        display=t+('？' if punct in ('？','?') else '')
        rows.append(dict(i=len(rows)+1,s=display,first=words[0][1],last=words[-1][1],
                         punct=punct,stop=punct in ('。','！','？','!','?','；')))
        words.clear()
    for token,t in tokens:
        if token in '。，、；：？！,!?:;':flush(token);continue
        if not re.search(r'[A-Za-z0-9\u3400-\u9fff%￥¥.]',token):continue
        if words and (t-words[-1][1]>.56 or (len(words)>16 and token in ('你','我','就','那','这','咱','然','但','再','因'))):flush('')
        words.append((token,t))
    flush('')
    def valley(left,right,aim):
        start=max(2,round(left*100));end=min(len(rms)-2,round(right*100))
        if end<=start:return round((left+right)/2,3)
        def energy(k):
            return (sum(rms[k-2:k+2])+60)*(1+abs(k-aim*100)*.036)
        return min(range(start,end+1),key=energy)/100
    for i,r in enumerate(rows):
        prev=rows[i-1]['last'] if i else -.6
        nxt=rows[i+1]['first'] if i+1<len(rows) else length+.6
        p,q=r['first'],r['last']
        r.update(a=round(max(0,p-min(.105,(p-prev)*.5)),3),
                 b=round(min(length,q+min(.145,(nxt-q)*.5)),3),
                 headgap=round(p-prev,3),gap=round(nxt-q,3),
                 left=max(0,valley(max(prev+.105,p-.35),p-.095,p-.22)),
                 right=min(length,valley(q+min(.225,(nxt-q)*.60),min(nxt-.088,q+.6),q+.40)))
    return rows
