"""Time exclusively from the performed narration, with checkpoints and explicit recognition gaps."""
from pathlib import Path
import json,re,math,subprocess as sp,wave,argparse,sys,itertools,collections,bisect
from source import read,save,sha,fingerprint,stamp
from director import norm
from sync_text import recognize,normalize
import numpy as np
def token(s):
    return normalize(s).translate(str.maketrans('說鐘國過發裡處學從對風聲買車圖門親實東邊寫將應萬終誰沒媽當頭幫顏歲長記張號橋後發馬畫讓還報開問現線臺請隻邊雖遠過會麼麵認見樣時碼間給拍簡經錯帶點轉總單','说钟国过发里处学从对风声买车图门亲实东边写将应万终谁没妈当头帮颜岁长记张号桥后发马画让还报开问现线台请只边虽远过会么面认见样时码间给拍简经错带点转总单'))
def dynamic(a,b):
    # Costed edit lattice instead of matching an entire repeated sentence to its later echo.
    m=len(a);n=len(b);d=[list(range(n+1))]
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):row.append(min(d[-1][j]+1,row[-1]+1,d[-1][j-1]+(x!=y)))
        d.append(row)
    i=m;j=n;matches={}
    while i and j:
        if d[i][j]==d[i-1][j-1]+(a[i-1]!=b[j-1]):
            if a[i-1]==b[j-1]:matches[i-1]=j-1
            i-=1;j-=1
        elif d[i][j]==d[i-1][j]+1:i-=1
        else:j-=1
    return matches
def align(src,heard,dur):
    clean=norm(src);a='';idx=[]
    for j,c in enumerate(clean):
        text=token(c);a+=text;idx.extend([j]*len(text))
    b='';anchors=[]
    for line in heard['transcription']:
        text=norm(token(line['text']));off=line['offsets']
        if not text:continue
        ts=off['from'];dt=max(0,off['to']-ts)
        if ts>=dur:continue
        b+=text;anchors.extend([ts+dt*k/len(text) for k in range(len(text))])
    q=dynamic(a,b);hits={idx[k]:min(anchors[j],dur-1) for k,j in q.items()}
    gaps=[];l=len(clean)
    if len(hits)<.32*l:raise ValueError('识别与文稿差异过大，请核听')
    for _,parts in itertools.groupby(range(l),lambda k:k in hits):
        g=list(parts)
        if g[0] not in hits and len(g)>=5:
            lo=hits.get(g[0]-1,0);hi=hits.get(g[-1]+1,dur)
            gaps.append(dict(char=g[0],text=clean[g[0]:g[-1]+1],span=[round(lo),round(hi)],short=bool(hi-lo<65*len(g))))
    hits.setdefault(0,0);hits[l]=dur
    x=sorted(hits);y=[hits[k] for k in x]
    z=np.interp(range(l+1),x,y)
    # Minimum step only unties duplicated word times. Never invent locked audio.
    z=np.maximum.accumulate(z-np.arange(l+1)*16)+np.arange(l+1)*16
    z=np.minimum(z,dur-np.arange(l,-1,-1)*16)
    return dict(coverage=round(len(q)/len(a),4),heard=b,ms=dur,chars=z.round().astype(int).tolist(),review=gaps)
def check_part(base,r,model,cache):
    if r.get('rc',0)!=0 or r.get('provider','indextts2-local')!='indextts2-local':raise ValueError('拒绝未通过的声音工厂产物')
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    f=base/r['audio'];tag=sha(f)
    if tag!=r['sha256']:raise ValueError('声音变化，需要重新绑定')
    key=cache/(tag[:24]+'.json')
    if key.exists():z=read(key)
    else:
        rec=recognize(f,model)
        z={'sha256':tag,'transcript':rec['transcription'],'source':r['text']}
        save(key,z)
    if z['source']!=r['text'] or tag!=z['sha256']:raise ValueError('语音绑定不符')
    return align(r['text'],{'transcription':z['transcript']},r['ms'])
def raw(path,tempo):
    cmd=['ffmpeg','-v','error','-xerror','-i',str(path),'-ar','48000','-ac','1']
    if abs(tempo-1)>.0001:cmd+=['-af','atempo=%.8f'%tempo]
    a=np.frombuffer(sp.check_output(cmd+['-f','s16le','-']),dtype='<i2').copy()
    ramp=np.linspace(0,1,min(360,len(a)//2))
    a[:len(ramp)]=(a[:len(ramp)]*ramp).astype('int16');a[-len(ramp):]=(a[-len(ramp):]*ramp[::-1]).astype('int16')
    return a
def write_wave(f,data):
    with f.open('xb') as stream:
        with wave.open(stream,'wb') as w:
            w.setparams((1,2,48000,0,'NONE',''));w.writeframes(data.astype('<i2').tobytes())
def measure(base,cache,model,only=False):
    base=Path(base);cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    if only:rs=[read(f) for f in sorted(base.glob('*.ok.json'))]
    else:rs=read(base/'voice.json')['parts']
    result=[]
    for r in rs:
        a=check_part(base,r,model,cache)
        print(r['name'],r['ms'],a['coverage'],[x['text'] for x in a['review']],flush=True)
        result.append(dict(**r,measure=a))
    return result
def bind(seq,chars):
    captions=[];idx=0
    for b in seq['shots']:
        if b['offset']!=idx:raise ValueError('稿件跳行')
        start=chars[idx] if idx else 0
        b['start']=start;b['stop']=chars[b['end']]
        b['first_frame']=round(start/40);b['end_frame']=round(b['stop']/40)
        if b['first_frame']>=b['end_frame']:raise ValueError('镜头无时长')
        def at(k):
            p=norm(b['text']).find(norm(k))
            if p<0:return None
            return chars[idx+p]
        events=b.get('intent',{}).get('events',[])
        if events and b['graphic'] in ('card','kinetic'):
            for e in events:
                e['begin_ms']=chars[min(b['end']-1,idx+e['at'])]
                e['reveal_ms']=chars[min(b['end']-1,idx+e['reveal'])]
            b['show']=[e['reveal_ms'] for e in events]
        else:b['show']=[at(k) for k in b['words']]
        if b['graphic']!='restore' and None in b['show']:raise ValueError('未说出口的标签 '+b['id'])
        b['material_start']=at(b['match']) if b.get('match') else None
        if b['graphic']=='document':
            b['material_start']=start
            if b['end_frame']-b['first_frame']<45:
                seq['missing'].append(dict(cue=b['id'],purpose='证据',phrase=b['text'],reason='原件可读停留不足 1.8 秒'))
        b['focus_time']=at(b['headline']) if b.get('headline') else None
        if b['graphic']=='restore':b['show']=[at(k) if k in b.get('highlights',[]) else None for k in b['words']]
        b['caption_idx']=len(captions)
        for phrase in b['captions']:
            pos=idx;idx+=len(norm(phrase));end=chars[idx]
            captions.append(dict(cue=b['id'],text=phrase,start=chars[pos] if pos else 0,stop=end,offset=pos))
        if idx!=b['end']:raise ValueError('字幕覆盖不符')
    if idx+1!=len(chars):raise ValueError('末段未覆盖')
    # Join very short neighbouring subtitle fragments or share boundary time within the cue.
    merged=[]
    for cap in captions:
        if merged and merged[-1]['cue']==cap['cue'] and min(cap['stop']-cap['start'],merged[-1]['stop']-merged[-1]['start'])<720 and len(merged[-1]['text']+cap['text'])<=22:
            merged[-1]['text']+=cap['text'];merged[-1]['stop']=cap['stop']
        else:merged.append(cap.copy())
    for b in seq['shots']:
        t0=b['start'];t1=b['stop'];cs=[c for c in merged if c['cue']==b['id']];b['caption_idx']=merged.index(cs[0])
        for j,c in enumerate(cs[1:],1):
            span=min(635,int((t1-t0)/len(cs)))
            cut=max(cs[j-1]['start']+span,min(t1-span*(len(cs)-j),c['start']))
            cs[j-1]['stop']=c['start']=cut
    if seq.get('adaptive'):
        from rhythm import time_figures
        time_figures(seq['shots'],chars)
        from staging import protect_questions,omit_flash
        omit_flash(seq['shots'])
        protect_questions(seq,merged)
    seq['captions']=merged;seq['ms']=chars[-1];seq['frames']=chars[-1]//40
    return seq
def clock(seq,base,cache,model,out,target=None):
    source_hash=sha(seq)
    seq=read(seq);base=Path(base);out=Path(out)
    voice=read(base/'voice.json')
    if voice.get('normalized',voice['input_sha256'])!=seq['input']:raise ValueError('不同稿件')
    rows=measure(base,cache,model)
    if ''.join(norm(r['text']) for r in rows)!=''.join(norm(b['text']) for b in seq['shots']):raise ValueError('口播不完整')
    total=sum(r['ms'] for r in rows)
    rate=total/(target*1000) if target else 1
    if not .88<=rate<=1.16:raise ValueError('节奏调整幅度过大')
    pieces=[np.zeros(12000,np.int16)];count=12000;chars=[];receipts=[]
    for r in rows:
        a=r['measure'];pcm=raw(base/r['audio'],rate)
        times=[round((count+t*len(pcm)/a['ms'])/48) for t in a['chars'][:-1]]
        receipts.append(dict(part=r['name'],sha256=r['sha256'],start=count//48,stop=(count+len(pcm))//48,offset=r['start'],coverage=a['coverage'],review=a['review'],heard=a['heard'],script=r['text']))
        chars+=times;pieces.append(pcm);count+=len(pcm)
        silence=np.zeros(8640,np.int16);pieces.append(silence);count+=len(silence)
    count+=31680;count=math.ceil(count/1920)*1920;pieces.append(np.zeros(count-sum(map(len,pieces)),np.int16))
    track=np.concatenate(pieces);frames=count//1920;chars.append(frames*40)
    return finish_clock(seq,source_hash,out,track,chars,receipts,rate,base,rows)
def finish_clock(seq,source_hash,out,track,chars,receipts,rate,base=None,rows=None):
    frames=len(track)//1920
    if not frames or len(track)%1920 or frames*40!=chars[-1]:raise ValueError('时钟没有对齐到画格')
    seq=bind(seq,chars)
    if seq.get('adaptive'):
        seq['sequence_hash']=source_hash
        if base and seq.get('visual_version'):
            from voice_direction import score
            seq['reading_plan']=score(base,rows,chars)
    sample=track.reshape(-1,1920).astype('float32')
    rms=np.sqrt(np.mean(sample**2,axis=1))
    power=np.clip((rms-90)/max(1,np.percentile(rms,84)-90),0,1)**.68
    out.mkdir(parents=True,exist_ok=False)
    write_wave(out/'voice.wav',track)
    seq['voice_sha']=sha(out/'voice.wav');seq['power']=np.round(power,3).tolist()
    if seq.get('adaptive'):
        from rhythm import finish
        finish(seq)
    save(out/'alignment.json',dict(tempo=rate,chars=chars,parts=receipts));save(out/'timeline.json',seq)
    with (out/'captions.srt').open('x',encoding='utf8') as w:
        for i,c in enumerate(seq['captions'],1):w.write(str(i)+'\n'+stamp(c['start'])+' --> '+stamp(c['stop'])+'\n'+c['text']+'\n\n')
    print('frames',frames,'duration',frames/25,'tempo',rate,'subs',len(seq['captions']))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('base','cache','model'):p.add_argument('--'+k,required=True)
    p.add_argument('--seq');p.add_argument('--out');p.add_argument('--target',type=float);p.add_argument('--check',action='store_true')
    a=p.parse_args()
    if a.check:measure(a.base,a.cache,a.model,True)
    else:clock(a.seq,a.base,a.cache,a.model,a.out,a.target)
