"""消除分段与词边界错误。只能从自动入选区间内部向内收紧，不置换或添入其他事件。"""
from input_media import *
from director import grams, bare, HEDGE, PRODUCT, TRY
from alignment import local_asr
from copy import deepcopy

def review_numeric(src,r,other):
    if not any(re.search(r'\d',x['s']) for x in r):return {},''
    np,_,_=local_asr()
    import sherpa_onnx as so
    rec=so.OfflineRecognizer.from_sense_voice(model=str(model_root()/'model.int8.onnx'),
        tokens=str(model_root()/'tokens.txt'),language='zh',num_threads=3,use_itn=False)
    a=max(0,r[0]['a']-.4)
    wav=run(['ffmpeg','-v','error','-ss',a,'-i',src,'-vn','-t',r[-1]['b']-a+.4,
             '-ac',1,'-ar',16000,'-f','s16le','-'],stdout=sp.PIPE).stdout
    s=rec.create_stream();s.accept_waveform(16000,np.frombuffer(wav,dtype=np.int16).astype('float32')/32768.);rec.decode_stream(s)
    raw=re.sub(r'\s','',s.result.text)
    fixes={}
    # 第二套识别与关闭数字规整的复听必须给出同一上下文，单个模型不得改数字。
    for row in r:
        for m in re.finditer(r'([\u3400-\u9fff]{1,3})(\d+)(分钟|小时|秒钟|天|个月|年|星期|公里)',row['s']):
            pat=re.escape(m[1])+r'([一二两三四五六七八九十百千万零]+)'+m[3]
            found=re.search(pat,raw)
            if found and found[0] in other:fixes[m[0]]=found[0]
    return fixes,raw

def spellings(rows,i,j):
    extract=lambda rr:re.findall(r'[A-Za-z]{3,}',' '.join(p['s'] for p in rr))
    outside=Counter(x.upper() for x in extract(rows[max(0,i-16):i-1]+rows[j:j+13]))
    result={}
    for word in extract(rows[i-1:j]):
        closest=[k for k,n in outside.most_common() if n>=2 and len(k)==len(word) and
                 len(word)>=4 and sum(x!=y for x,y in zip(k,word.upper()))==1 and word[1:].lower()==k[1:].lower()]
        if len(closest)==1 and not outside.get(word.upper()):result[word]=closest[0]
    return result

def refine_one(item,rows,second,src):
    item=deepcopy(item)
    assert len(item['parts'])==1
    i,j=item['parts'][0]
    src_rows=rows[i-1:j]
    lookup=item['corrections']
    s=lambda r:lookup.get(str(r['i']),r['s'])
    num,raw=review_numeric(src,src_rows,second)
    edits={**spellings(rows,i,j),**num}
    def fixed(t):
        for old,new in edits.items():t=t.replace(old,new)
        return t
    for r in src_rows:
        t=fixed(s(r))
        if t!=r['s']:lookup[str(r['i'])]=t
    item['keywords']=[fixed(k) for k in item['keywords']]
    item['title']=[fixed(k) for k in item['title']]
    item['topic']=fixed(item['topic'])
    changes=[]
    # 长换气后的完整问题另起一个小故事。用题中实词核验主题归属。
    keys=set().union(*(grams(x) for x in [item['topic'],*item['keywords']]))
    for idx,r in enumerate(src_rows[1:],1):
        if r['headgap']<1.32 or not re.search('哪里|哪[的个]|为啥|为什么|怎么|[？?]',s(r)):continue
        if src_rows[-1]['b']-r['a']<10:continue
        pre=''.join(s(x) for x in src_rows[:idx]);post=''.join(s(x) for x in src_rows[idx:])
        if len(grams(pre)&keys)==0 and len(grams(post)&keys)>=2 and not HEDGE.search(pre):
            i=r['i'];changes.append('前一个话题结束，从本题的发问进入')
            break
    # 试用已经给出反应而后面又另讲操作步骤时，保留前一个完整事件。
    for idx,r in enumerate(rows[i:j],i):
        if r['headgap']<1.45 or rows[idx-1]['b']-rows[i-1]['a']<10:continue
        pre=''.join(s(x) for x in rows[i-1:idx]);rest=''.join(s(x) for x in rows[idx:j])
        if (re.search('用法|吃法|穿法|做法|操作步骤|接下来|我们再|再介绍|下一个|包装|第二种',rest[:24]) and
            len(grams(pre)&keys)>=2 and not (grams(rest)&keys) and not HEDGE.search(rest) and
            re.search('不想|不说|好[吃喝玩用]|太.{1,4}了|不错|厉害|我来|我[吃喝拿]|[呗啦]',pre[-36:])):
            j=idx;changes.append('停在现场反应，分开后续的操作步骤')
            break
    clip=rows[i-1:j];body=''.join(s(r) for r in clip)
    if i!=src_rows[0]['i'] and not (PRODUCT.search(body) or TRY.search(body)):item['kind']='故事'
    head=bare(s(clip[0]));title=item['title']
    question=re.match(r'^(.{3,8}?)(为什么.{2,7})$',head)
    if question and item['kind']!='商品':
        title=[question[1],question[2]+'？']
        changes.append('按原话提问，留住答案')
    elif question and '为什么' not in ''.join(title):
        # 反问不能去掉否定、语气或问词，避免把笑话写成对商品的负面断言。
        reaction=next((bare(s(x)) for x in reversed(clip) if re.search('我.{0,6}(?:不想|没想到|忍不住|还想|想再|服了|喜欢|不说|真没)',s(x)) and 4<=len(bare(s(x)))<=10),'')
        attrs=[t for t in item['keywords'] if t in body and 2<=len(t)<=4 and item['topic'] not in t and t not in head]
        if reaction and attrs and len(item['topic'])<=4:
            title=[attrs[-1]+'的'+item['topic'],reaction]
        else:title=[question[1],question[2]+'？']
        changes.append('还原反问的语气，用原声回答')
    elif i!=src_rows[0]['i'] and item['kind']=='故事':
        hook=next((re.sub('^(但是|可是|那个|其实|不过)','',bare(s(y))) for y in clip if '来自' in s(y) and len(bare(s(y)))<=13),'')
        last=bare(s(clip[-1]))
        if 4<=len(hook)<=10 and 4<=len(last)<=10:title=[hook,last]
    item['title']=title
    item['parts']=[[i,j]];item['start']=clip[0]['a'];item['end']=clip[-1]['b']
    item['seconds']=round(item['end']-item['start'],3)
    item['opening']=s(clip[0]);item['ending']=s(clip[-1])
    item['corrections']={k:v for k,v in lookup.items() if i<=int(k)<=j}
    item['focus_review']=dict(first_selection=[src_rows[0]['i'],src_rows[-1]['i']],edits=edits,
                              non_normalized=raw,notes=changes)
    return item

def finish(kept,rows,src,folder):
    reports=[read(p) for p in sorted(folder.glob('决策-*.json'))]
    result=[]
    for item in kept:
        review=next(q['verification'] for q in reports if q.get('chosen')==item)
        finer=refine_one(item,rows,review['second'],src)
        a,b=finer['parts'][0];lo,hi=item['parts'][0]
        require(lo<=a<b<=hi,'越出初选')
        result.append(finer)
    return result
