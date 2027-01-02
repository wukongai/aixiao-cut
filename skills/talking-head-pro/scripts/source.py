"""Immutable speech and timecode adapters. All edit decisions are in integer milliseconds."""
from pathlib import Path
import hashlib, json, math, re, subprocess as sp, tempfile

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,x):
    with Path(p).open('x',encoding='utf-8') as f:
        json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False)
def fingerprint(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()
def probe(p):
    p=Path(p).resolve(strict=True)
    if p.suffix.lower() in ('.jpg','.jpeg','.webp','.png'):
        from PIL import Image
        with Image.open(p) as im:
            if getattr(im,'n_frames',1)>1:raise ValueError('动图请先按选段转换为视频')
            im.verify()
        return dict(ms=0,streams=['video'],sha256=sha(p))
    obj=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type,width,height','-of','json',str(p)]))
    return {'ms':round(float(obj['format'].get('duration',0))*1000),'streams':[s['codec_type'] for s in obj['streams']],'sha256':sha(p)}
def ms(s):
    a,b,c,d=map(int,re.split(r'[:,.]',s))
    return 3600000*a+60000*b+c*1000+d
def stamp(t):
    return '%02d:%02d:%02d,%03d'%(t//3600000,t//60000%60,t//1000%60,t%1000)
def sub(s):
    out=[]
    for chunk in re.split(r'\n\s*\n',s.strip()):
        lines=chunk.strip().splitlines()
        k=next(i for i,x in enumerate(lines) if '-->' in x)
        a,b=map(ms,lines[k].split(' --> '))
        out.append(dict(id='S%03d'%(1+len(out)),start=a,end=b,text=' '.join(lines[k+1:])))
    return out
def speech(j):
    result=[]
    for item in j['transcription']:
        words=[dict(text=w['text'],start=w['offsets']['from'],end=w['offsets']['to'],p=round(w.get('p',1),3))
               for w in item.get('tokens',[]) if not w['text'].startswith('[_') and w['text'].strip()]
        if not item['text'].strip():continue
        result.append(dict(id='S%03d'%(1+len(result)),start=item['offsets']['from'],end=item['offsets']['to'],
            text=item['text'].strip(),words=words,unverified=True))
    return result
def asr(path,model):
    with tempfile.TemporaryDirectory() as d:
        w=Path(d)/'voice.wav'
        sp.run(['ffmpeg','-v','error','-n','-i',str(Path(path).resolve()),'-map','0:a:0','-af','aresample=16000:first_pts=0','-ac','1','-ar','16000',str(w)],check=True)
        sp.run(['whisper-cli','-ng','-np','-l','zh','-ojf','-m',str(Path(model).resolve(strict=True)),'-f',str(w),'-of',str(w)],check=True,stdout=sp.DEVNULL)
        return read(str(w)+'.json')
def silence(media):
    p=sp.run(['ffmpeg','-hide_banner','-i',str(Path(media).resolve()),'-map','0:a:0','-af','silencedetect=n=-38dB:d=0.5','-f','null','-'],capture_output=True,check=True,text=True)
    ends=re.findall(r'silence_(?:start|end):\s+([0-9.]+)',p.stderr)
    pts=[round(float(s)*1000) for s in ends]
    return list(zip(pts[::2],pts[1::2]))
def ingest(p,media=None,model=None):
    if p:
        obj={'lines':sub(Path(p).read_text(encoding='utf-8-sig'))} if Path(p).suffix.lower()=='.srt' else read(p)
    elif media and model:obj=asr(media,model)
    else:raise ValueError('需要带时间的语句或有声原片与本地识别模型')
    if 'transcription' in obj:obj={'lines':speech(obj),'asr':True}
    if not obj.get('lines'):raise ValueError('没有可用语句')
    if media:
        m=probe(media)
        if 'audio' not in m['streams'] or m['ms']<=0:raise ValueError('原片无可用音轨')
        obj.update(media=m,duration=m['ms'],silence=silence(media))
    else:obj.setdefault('duration',obj['lines'][-1]['end'])
    return obj
def plain(s):return re.sub(r'[^\w%.-]','',s).lower()
def edit(raw,direct):
    rows=[];cuts=[];flags=[];last=0;ids=set()
    cfg=direct.get('edits',{})
    for src in raw['lines']:
        a,b,k=src['start'],src['end'],src['id']
        if not (isinstance(a,int) and isinstance(b,int) and last<=a<b<=raw['duration'] and k not in ids and re.fullmatch('[A-Za-z0-9_-]+',k) and src['text'].strip()):
            raise ValueError('语句重复、时间越界或重叠 '+str(k))
        last=b;ids.add(k)
        opt=cfg.get(k,{})
        text=opt.get('correct',src['text'])
        if not text.strip():raise ValueError('空校对稿 '+k)
        if src.get('unverified') and not opt.get('verified'):flags.append([k,'转写待核，专名、数字和否定词先校对'])
        rows.append({**src,'text':text,'original':src['text'],'protect':bool(opt.get('keep') or src.get('protect'))})
    if set(cfg)-ids:raise ValueError('剪辑指令指向不存在的句子')
    from speech_clock import retries
    preserve_only=all(opt=={'pause':True} for opt in cfg.values())
    attempts=retries(rows) if raw.get('asr') and preserve_only and direct.get('dedupe',True) else {}
    for i,row in enumerate(rows):
        k=row['id'];a,b=row['start'],row['end'];opt=cfg.get(k,{})
        nxt=rows[i+1] if i+1<len(rows) else None
        repeat=nxt and plain(row['text'])==plain(nxt['text']) and len(plain(row['text']))>=6 and nxt['start']-b<1500
        if nxt and not repeat and len(row['text'])>4 and re.sub(r'[\d.]+','#',plain(row['text']))==re.sub(r'[\d.]+','#',plain(nxt['text'])):
            flags.append([k,'重说的数字有差异，两句均保留'])
        if k in attempts:
            last_id,begin=attempts[k]
            if not i or rows[i-1]['id'] not in attempts:
                proved=next(x.get('confirmed_restart') for x in rows if x['id']==last_id)
                cuts.append([a,max(b,begin-(16 if proved else 160)),'复听发现未完重说，保留最后一遍，需听校' if proved else '两次完整重说之间有同一尾句，保留末次，需听校',k])
                flags.append([k,'自动去重至 '+last_id+'，核听语气与接缝'])
            continue
        if opt.get('drop') and (not opt.get('reason') or row['protect']):raise ValueError('删句需理由，不能删除保护句 '+k)
        if opt.get('drop') or (repeat and not row['protect'] and not row.get('unverified') and not nxt.get('protect') and direct.get('dedupe',True)):
            cuts.append([a,b,'已核准删句 '+opt['reason'] if opt.get('drop') else '同文紧邻重说，保留后一遍',k])
        if nxt and nxt['start']-b>500 and not row['protect'] and not nxt['protect'] and not opt.get('pause'):
            for lo,hi in raw.get('silence',[]):
                l=max(b,lo);r=min(nxt['start'],hi)
                if r-l>500:cuts.append([l+120,r-160,'静音与词间空隙交集，保留尾音和吸气',k])
    keep=[];ptr=out=0
    for a,b,*_ in cuts+[[raw['duration'],raw['duration']]]:
        if a>ptr:
            keep.append([ptr,a,out,out+a-ptr]);out+=a-ptr
        ptr=b
    retained=[]
    for r in rows:
        for a,b,c,d in keep:
            if a<=r['start'] and b>=r['end']:
                retained.append({**r,'src':[r['start'],r['end']],'start':r['start']-a+c,'end':r['end']-a+c})
                break
    if not retained:raise ValueError('精剪后没有可用人声')
    return dict(keep=keep,cuts=cuts,duration=out,lines=retained,review=flags)
def land(row,cue):
    a,b=row['start'],row['end']
    if 'at' in cue:
        t=a+cue['at']-row['src'][0]
        if not a<=t<b:raise ValueError('重音不在原句 '+row['id'])
        return t,'人工校准'
    tag=plain(cue.get('anchor',''))
    if not tag:return a,'句首'
    text=plain(row['text'])
    if text.count(tag)!=1:raise ValueError('锚词缺失或不唯一 '+row['id']+' '+tag)
    words=row.get('words',[])
    if words and ''.join(plain(w['text']) for w in words)==text:
        pos=text.index(tag)
        for w in words:
            pos-=len(plain(w['text']))
            if pos<0:
                t=a+w['start']-row['src'][0]
                if a<=t<b:return t,'词级识别'
                break
    return a+round((b-a)*text.index(tag)/len(text)),'比例估计，待听校'
