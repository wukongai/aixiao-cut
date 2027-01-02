"""按原场毫秒同步净剪。针对每个镜头重新取证，遮掉整组历史价格，不复用商品位置。"""
from pathlib import Path
import re,json,math,tempfile,sys,subprocess as sp
from input_media import require,dump,read,run,stamp,digest
from editing import offer
from PIL import Image,ImageStat,ImageChops,ImageFilter,ImageOps,ImageDraw
import numpy as np

OLD=re.compile(r'[$￥¥]|(?:销|售|零售|商品|标|优惠|划线|日常|到手|直播间|活动|券后|直降|专柜|原|底|特)价|[0-9]\s*[折元]|[\d.]+\s*折|[0-9]{2,}\.\d{2}(?!\s*(?:kg|g|ml|cm))|限时|已售|到手|包邮|抢购|整点秒杀|满减|库存|优惠券|倒计时',re.I)
METRIC=re.compile(r'(在线|观看|观众|人气|在线人数|人看|点赞数|正在看|实时|浏览量|[0-9]\.\d+万)')
def tick(t):return str(round(t/1000,4))
def vision(files,script='prices.swift'):
    proc=run(['swift','-module-cache-path',Path(tempfile.gettempdir())/'clipper-swift-modules',
              Path(__file__).with_name(script),files],capture_output=True,text=True,timeout=360)
    if script!='prices.swift':return
    result=[json.loads(line) for line in proc.stdout.splitlines()]
    require(len(result)==len(list(files.glob('*.jpg'))) and all('lines' in r for r in result),'价格识别不完整')
    return result

def price(t):
    t=re.sub(r'[\s,，]','',t)
    # OCR 可能把紧挨净含量的汉字识别成币种符号。紧跟计量单位的整串单独归为规格。
    unit=r'(?:kg|g|ml|cm|毫米|克|毫升|斤)'
    if re.fullmatch(r'[￥¥$羊Yy]?[^\d元价折]{0,8}\d+(?:\.\d+)?'+unit,t,re.I):return False
    return bool(OLD.search(t) or offer(t) or re.match(r'^[YyVvҰ羊][0-9]{2,}',t))
def bounds(lines):
    ii=[x['box'] for x in lines if price(x['text'])]
    if not ii:return []
    # 同行的划线价、折扣和小字一起处理。按相邻行合并，防止上下价签覆盖中间主体。
    bands=[]
    for x,y,w,h in sorted(ii,key=lambda z:z[1]):
        if bands and y<=bands[-1][1]+.055:bands[-1][1]=max(bands[-1][1],y+h)
        else:bands.append([y,y+h])
    out=[]
    for y,z in bands:
        a,b=max(0,y-.014),min(1,z+.023)
        # 不将相邻的品名、规格或保质期切成半行。
        above=[t+h for l in lines for x,t,w,h in [l['box']] if t<y and a<t+h<=y+.001 and not price(l['text'])]
        if above:a=min(y-.002,max(above)+.002)
        out.append([a,b])
    return out
def timeline(rows,pairs):
    at=0;edits=[];subs=[]
    for lo,hi in pairs:
        a=round(rows[lo-1]['a']*1000);b=round(rows[hi-1]['b']*1000)
        # 只在本句相邻静音区留边。与下一段有间隔时才保留短尾音。
        left=round(rows[lo-2]['b']*1000) if lo>1 else 0
        right=round(rows[hi]['a']*1000) if hi<len(rows) else b
        a-=min(45,max(0,(a-left)//2));b+=min(100,max(0,(right-b)//2))
        fresh=at+b-a
        edits.append(dict(rows=[lo,hi],source_ms=[a,b],timeline_ms=[at,fresh],frames=[round(at/40),round(fresh/40)]))
        # 语气词并入邻句，但不改原话。长句交由导演按字时钟分行。
        batch=[]
        def flush():
            subs.append([at+round(1000*batch[0]['a'])-a,at+round(1000*batch[-1]['b'])-a,
                         '，'.join(x['s'].rstrip('，。') for x in batch)])
            batch.clear()
        for x in rows[lo-1:hi]:
            if batch and (sum(len(y['s']) for y in batch)+len(x['s'])>15 or
                          batch[-1]['s'].endswith(('？','?','！')) or x['headgap']>=.6):flush()
            batch.append(x)
        if batch:flush()
        at=fresh
    n=edits[-1]['frames'][1]
    # 在停顿短暂延长上句阅读时间，保留完整气口，避免下游再次裁掉静音导致时钟改变。
    for prev,nxt in zip(subs,subs[1:]):
        prev[1]=max(prev[1],nxt[0]-360)
    subs[-1][1]=min(n*40,subs[-1][1])
    for i,(a,b,t) in enumerate(subs):
        require(0<=a<b<=n*40 and t and (not i or subs[i-1][1]<=a),'字幕时钟异常')
    return edits,subs,n
def prices_for_shot(records):
    lines=[l for q in records for l in q['lines']]
    masks=bounds(lines)
    faces=[face for q in records for face in q['faces']]
    protect=any(y+h*1.8>a and y-h*.55<b for a,b in masks for _,y,_,h in faces)
    # 报价行与出镜人重叠时保留人物像素，最后在成片二次识别，仍有报价则拒交。
    return masks,protect
def fragments(records):
    # 被实物挡住的多行价格有时只读到同一列的首位数字。只清理窄列，避免扩大整条横带。
    cells=[]
    for q in records:
        for l in q['lines']:
            x,y,w,h=l['box']
            if w>.1 or h>.05 or not re.fullmatch(r'[¥￥$]\s*\d',l['text'].strip()):continue
            if any(abs(a-x)<.015 and abs(b-y)<.024 for a,b,_,_ in cells):continue
            cells.append([x,y,w,h])
    return cells

def price_columns(records,bands):
    # 整行已经覆盖的零碎数字无需扩张，防止把本来已经消去的价格带回。
    extra=[cell for cell in fragments(records) if not any(a<=cell[1] and cell[1]+2.6*cell[3]<=b for a,b in bands)]
    if not extra:return bands,[]
    other=[l for q in records for l in q['lines'] if not any(
        abs(l['box'][0]-x)<.015 and abs(l['box'][1]-y)<.024 and l['box'][2]<=w+.015
        and re.fullmatch(r'[¥￥$]\s*\d',l['text'].strip()) for x,y,w,h in extra)]
    # 单列的小标签不拉宽到整行，尤其不能抹掉遮在价目表前面的实物。
    return bounds(other),extra

def face_guard(w,h,faces):
    face=Image.new('L',(w,h),0)
    draw=ImageDraw.Draw(face)
    for x,y,a,b in faces:
        draw.ellipse(((x-.28*a)*w,(y-.58*b)*h,(x+1.28*a)*w,(y+1.25*b)*h),fill=255)
    return face.filter(ImageFilter.GaussianBlur(2))

def commerce_panel(records):
    """录屏的浮动购买卡可能只在某几帧识别出报价。用直播界面和卡片双重证据锁住下缘。"""
    header=offers=0
    for rec in records:
        top=[q['text'] for q in rec['lines'] if q['box'][1]<.32]
        right=[q['text'] for q in rec['lines'] if q['box'][0]>.69 and q['box'][1]>.65]
        header+=bool(re.search('主播预告|当前主播|小时榜|带货总榜|人气第|关注主播',' '.join(top)))
        offers+=any(price(t) or re.search('运费[险險]|热卖|讲解中|立即抢|去购买|热销',t) for t in right)
    return header>=2 and offers>=2

def recording_controls(records):
    """用未补黑边的原始识别框查找时钟和电量，不凭固定节目或商品名判断。"""
    signals=0
    for r in records:
        for l in r['lines']:
            x,y,w,h=l['box']
            if y>.04 or h>.034:continue
            if (x<.29 and re.search(r'\d{1,2}[:：]\d\d',l['text'])) or (
                x>.68 and re.search(r'\d\s*[%％]',l['text'])):
                signals+=1
                break
    return signals>=2

def clear_controls(img,meta):
    # 只处理有状态栏和购物浮窗双重证据的竖屏录屏。保留居中的直播间标识和主体。
    w,h=img.size
    active=min(h,round(w*meta['height']/meta['width']))
    y=(h-active)//2
    bottom=y+round(active*.10)
    strip=img.crop((0,0,w,bottom))
    mask=Image.new('L',strip.size,0)
    brush=ImageDraw.Draw(mask)
    brush.rectangle((0,0,w,y+round(active*.024)),fill=255)
    for x1,x2 in [(0,.27),(.745,1)]:
        brush.rectangle((round(w*x1),0,round(w*x2),y+round(active*.084)),fill=255)
    # 先降采样再柔化。各镜头使用相同范围，不因识别结果抖动。
    matte=strip.resize((12,6),Image.Resampling.BOX).resize(strip.size,Image.Resampling.BICUBIC)
    img.paste(matte,(0,0),mask.filter(ImageFilter.GaussianBlur(4)))

def gift_overlay(labels):
    # 与聊天、商品同屏的礼物提示会滚动轮换。只使用位置和类别确定整段范围，不保存用户名称。
    rows=[]
    for r in labels:
        marks=[l['box'] for l in r['lines'] if l['box'][0]<.23 and .38<l['box'][1]<.78 and
               l['box'][3]<.038 and re.search('加入了?直播间|进入了?直播间|送[出你给]|赠送|用户\\d',l['text'])]
        if marks:rows.append(min(y for x,y,w,h in marks))
    if len(rows)<2:return
    return max(.39,sorted(rows)[len(rows)//2]-.105)

def soften_gifts(img,meta,edge):
    w,h=img.size
    active=min(h,round(w*meta['height']/meta['width']))
    a=int((h-active)/2+active*edge)
    b=int(h*.68)
    if a>=b:return
    rect=(0,a,round(w*.41),b)
    cut=img.crop(rect)
    matte=cut.resize((6,5),Image.Resampling.BOX).resize(cut.size,Image.Resampling.BICUBIC)
    mask=Image.new('L',cut.size,0)
    ImageDraw.Draw(mask).rectangle((0,12,round(w*.343),cut.height),fill=255)
    img.paste(matte,rect,mask.filter(ImageFilter.GaussianBlur(13)))

def sanitize(folder,n,meta,labels=()):
    sample=folder/'samples';sample.mkdir()
    shots=[];prev=None
    def jpg(i):return folder/f'{i+1:05d}.jpg'
    for i in range(n):
        with Image.open(jpg(i)) as img:thumb=img.resize((24,34)).convert('RGB')
        if prev is None or sum(ImageStat.Stat(ImageChops.difference(thumb,prev)).mean)/3>29:shots.append([])
        shots[-1].append(i);prev=thumb
    sel=sorted({x for sh in shots for x in sh[::5]+[sh[-1]]})
    for i in sel:
        with Image.open(jpg(i)) as pic:
            pic.thumbnail((860,1300));pic.save(sample/jpg(i).name,quality=93)
    observed=dict(zip(sel,vision(sample)))
    panel=commerce_panel(observed.values())
    controls=panel and meta['height']>meta['width'] and recording_controls(labels)
    gifts=gift_overlay(labels) if panel and meta['height']>meta['width'] else None
    active=min(1,720*meta['height']/(1280*meta['width']))
    def covered(line):
        x,y,w,h=line['box']
        top=(1-active)/2
        return controls and y>=top-.012 and y+h<=top+active*(.024 if .27<x+w and x<.745 else .084)
    report=[];masks=folder/'people'
    for sh in shots:
        records=[observed[k] for k in sh if k in observed]
        if panel:
            # 整条遮住闪现卡片，避免把窄价签当成整屏横幅或因弹窗消失产生闪烁。
            records=[dict(q,lines=[l for l in q['lines'] if l['box'][1]<.67 and not covered(l)]) for q in records]
        bands,protect=prices_for_shot(records)
        bands,cells=price_columns(records,bands) if protect else (bands,[])
        metric=[l['box'] for q in records for l in q['lines'] if (METRIC.search(l['text']) or re.fullmatch(r'\d{1,3}[,，]\d{3}',l['text'])) and .65<l['box'][1]<.88 and l['box'][0]>.63]
        if protect:
            masks.mkdir(exist_ok=True)
            for i in sh:
                with Image.open(jpg(i)) as pic:
                    pic.thumbnail((384,640));pic.save(masks/jpg(i).name)
        report.append(dict(start=sh[0],end=sh[-1]+1,price=bands,protect=protect,metric=metric[:1],commerce_panel=panel,
                     samples=len(records),faces=max(len(q['faces']) for q in records),fragments=cells,recording_controls=controls,gift_edge=gifts))
    if masks.exists():vision(masks,'subject.swift')
    for seg in report:
        if not (panel or seg['price'] or seg['metric'] or seg['fragments']):continue
        for k in range(seg['start'],seg['end']):
            img=Image.open(jpg(k)).convert('RGB');w,h=img.size
            mask=None
            if seg['protect']:
                with Image.open(masks/jpg(k).with_suffix('.pgm').name) as pg:mask=pg.resize((w,h)).filter(ImageFilter.GaussianBlur(1.7))
                if seg['fragments']:
                    picks=[q for j,q in observed.items() if seg['start']<=j<seg['end'] and abs(j-k)<=5]
                    guard=face_guard(w,h,[rect for q in picks for rect in q['faces']])
            for a,b in seg['price']:
                y=max(0,int(a*h));z=min(h,math.ceil(b*h))
                # 以左右背景颜色延伸，不在商品和人脸上贴带文字的色块。
                strip=img.crop((0,y,w,z));edge=max(w//18,1)
                color=np.array(strip)
                left=np.median(color[:,:edge],axis=1);right=np.median(color[:,-edge:],axis=1)
                v=np.linspace(0,1,w)[None,:,None]
                fill=Image.fromarray((left[:,None,:]*(1-v)+right[:,None,:]*v).astype('uint8')).filter(ImageFilter.GaussianBlur(6))
                if mask:fill=Image.composite(strip,fill,mask.crop((0,y,w,z)))
                img.paste(fill,(0,y))
            for x,y,b,d in seg['fragments']:
                rect=(max(0,int(w*(x-.034))),max(0,int(h*(y-1.3*d))),min(w,int(w*(x+b+.005))),min(h,int(h*(y+3.75*d))))
                # 遮挡的价格列向下还可能露出另一行报价。用同一高度的外侧背景延伸。
                l,top,r,bottom=rect
                edge=(0,top,w//22,bottom) if x<.5 else (w-w//22,top,w,bottom)
                base=img.crop(edge).resize((r-l,bottom-top)).filter(ImageFilter.GaussianBlur(4))
                img.paste(Image.composite(img.crop(rect),base,guard.crop(rect)),(l,top))
            for x,y,b,d in seg['metric']:
                rect=(max(0,int(w*(x-.04))),max(0,int(h*(y-.024))),min(w,int(w*(x+b+.04))),min(h,int(h*(y+d+.042))))
                img.paste(img.crop((rect[0],max(0,rect[1]-6),rect[2],rect[1])).resize((rect[2]-rect[0],rect[3]-rect[1])).filter(ImageFilter.GaussianBlur(6)),rect)
            if controls:clear_controls(img,meta)
            if gifts is not None:soften_gifts(img,meta,gifts)
            if panel:
                # 保留顶部来源和中部演示。下沿渐隐到字幕底色，不补造商品像素。
                y=int(h*.56);z=int(h*.67)
                mask=Image.linear_gradient('L').resize((w,z-y))
                target=Image.new('RGB',(w,h-y),(18,20,24))
                target.paste(img.crop((0,y,w,z)),(0,0),ImageOps.invert(mask))
                img.paste(target,(0,y))
            img.save(jpg(k),quality=97,subsampling=0)
    return report

def check_exclamations(src,rows,pairs):
    """短促感叹在长段里易被误听。只允许两个独立窗口均听成感叹、且后文原样匹配时修正语气词。"""
    out=list(rows);changes=[]
    for lo,hi in pairs:
        for i in range(lo-1,hi):
            r=rows[i];text=r['s']
            if r['b']-r['a']>1.65 or not re.fullmatch(r'[哪那啊哎唉呀诶哇][呀哟呦哎有哦啊](好家伙|我的天[啊哪呐]?|妈呀|太棒了|真棒|真好|天哪|不得了|厉害了)[！。]?',text):continue
            from alignment import local_asr
            model=local_asr()
            if not model:continue
            _,rec,_=model
            answers=[]
            for pad in (.04,.24):
                a=max(0,r['a']-pad)
                wave=run(['ffmpeg','-v','error','-ss',a,'-i',src,'-vn','-t',r['b']+pad-a,
                          '-ac',1,'-ar',16000,'-f','s16le','-'],stdout=sp.PIPE).stdout
                speech=rec.create_stream();speech.accept_waveform(16000,np.frombuffer(wave,dtype='<i2').astype('float32')/32768.)
                rec.decode_stream(speech)
                answers.append(re.sub(r'[，。！、\s]','',speech.result.text))
            old=text.rstrip('！。')
            if answers[0]!=answers[1] or answers[0]==old or len(old)!=len(answers[0]):continue
            if not re.fullmatch(r'(哎呦|哎哟|哎呀|哇哦|哎哎|哎啊|唉呀|啊呀)'+re.escape(old[2:]),answers[0]):continue
            out[i]=dict(r,s=answers[0]+text[len(old):])
            changes.append(dict(row=i+1,before=text,after=out[i]['s'],windows=answers))
    return out,changes

def clean(src,folder,rows,pairs,meta):
    rows,checks=check_exclamations(src,rows,pairs)
    dump(folder/'短句复听.json',checks)
    edits,subs,n=timeline(rows,pairs)
    ff=['ffmpeg','-nostdin','-n','-v','error','-xerror']
    dest=folder/'净片';dest.mkdir()
    # 竖屏保持原构图，宽屏按原比放入竖屏，保留多人和产品。
    shape='scale=720:1280:force_original_aspect_ratio=decrease:flags=lanczos,pad=720:1280:(ow-iw)/2:(oh-ih)/2:color=0x121418,setsar=1'
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td);pcm=[]
        for i,edit in enumerate(edits):
            a,b=edit['source_ms'];x,y=edit['frames']
            require(y>x,'音画太短')
            base=ff+['-ss',tick(a),'-i',src]
            raw=run(base+['-t',tick(b-a),'-map','0:a:0','-ac','1','-ar','48000','-f','s16le','-'],stdout=sp.PIPE).stdout
            need=(b-a)*96
            require(abs(len(raw)-need)<4800,'原声解码不全')
            wave=np.frombuffer(raw[:need].ljust(need,b'\0'),dtype='<i2').copy()
            m=min(120,len(wave)//4)
            wave[:m]=(wave[:m]*np.linspace(0,1,m)).astype('i2')
            wave[-m:]=(wave[-m:]*np.linspace(1,0,m)).astype('i2')
            pcm.append(wave.tobytes())
            run(base+['-map','0:v:0','-vf','setpts=PTS-STARTPTS,fps=25,tpad=stop_mode=clone:stop_duration=0.16,'+shape,
                      '-frames:v',y-x,'-q:v',1,'-start_number',x+1,tmp/'%05d.jpg'])
        require(len(list(tmp.glob('*.jpg')))==n,'缺少目标帧')
        labels=folder/'画面复核.json'
        report=sanitize(tmp,n,meta,read(labels) if labels.is_file() else ())
        audio=b''.join(pcm)[:n*40*96].ljust(n*40*96,b'\0')
        require(np.max(np.abs(np.frombuffer(audio,dtype='<i2').astype('i4')))>150,'净片没有可用原声')
        (tmp/'voice.pcm').write_bytes(audio)
        run(ff+['-framerate','25','-i',tmp/'%05d.jpg','-f','s16le','-ar','48000','-ac','1','-i',tmp/'voice.pcm',
                '-map','0:v:0','-map','1:a:0','-c:v','libx264','-crf','14','-preset','fast','-pix_fmt','yuv420p','-threads','5',
                '-c:a','aac','-b:a','192k','-movflags','+faststart',dest/'clean.mp4'])
    with (dest/'clean.srt').open('x',encoding='utf8') as f:
        for i,(a,b,text) in enumerate(subs,1):f.write(f'{i}\n{stamp(a/1000)} --> {stamp(b/1000)}\n{text}\n\n')
    dump(dest/'音画.json',dict(edits=edits,frames=n,shots=report,sha256=digest(dest/'clean.mp4')))
    return dest/'clean.mp4'

def read_labels(src,it):
    # 整场稀疏抽帧可能刚好错开片中商品卡。只在候选自身补认字，不从同目录猜商品。
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        duration=it['end']-it['start']
        run(['ffmpeg','-nostdin','-n','-v','error','-ss',it['start'],'-i',src,'-t',duration,
             '-vf','fps=1,scale=720:-2','-q:v','2',root/'%06d.jpg'])
        return [dict(t=it['start']+r['i']+.5,lines=r['lines'],faces=r['faces']) for r in vision(root)]

def verify_price(path):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        run(['ffmpeg','-nostdin','-n','-v','error','-i',path,'-vf','fps=5,scale=720:-2','-q:v','2',root/'%06d.jpg'])
        left=[(r['i']/5,x['text']) for r in vision(root) for x in r['lines'] if price(x['text'])]
        require(not left,'合成后仍疑有价格 '+str(left[:3]))
