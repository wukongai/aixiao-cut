"""在单份音轨上以独立识别器对照两组汉字，仍按原句时间码剪辑。"""
from input_media import *
from functools import lru_cache

@lru_cache(maxsize=1)
def local_asr():
    home=model_root()
    lib=home/f'lib-{sys.version_info.major}.{sys.version_info.minor}'
    if lib.is_dir() and str(lib) not in sys.path:sys.path.append(str(lib))
    if not all((home/w).is_file() for w in ('model.int8.onnx','tokens.txt','dict.txt')):return None
    try:
        import numpy as np,sherpa_onnx as so
    except ImportError:return None
    recog=so.OfflineRecognizer.from_sense_voice(model=str(home/'model.int8.onnx'),tokens=str(home/'tokens.txt'),language='zh',num_threads=4,use_itn=True)
    lex={}
    for line in (home/'dict.txt').read_text().splitlines():
        word,freq,cat=line.split()[:3]
        if 2<=len(word)<=5:lex[word]=(int(freq),cat)
    return np,recog,lex

def weight(text,i,j,lex):
    q=0
    for a in range(max(0,i-4),i+1):
        for b in range(j,min(a+5,len(text))+1):
            w=text[a:b]
            if w not in lex:continue
            freq,cat=lex[w];q=max(q,math.log1p(freq)+5*len(w)+1.6*(cat.startswith('n')))
    return q

def compare(rows,new,lex):
    orig='';mapping=[]
    for k,r in enumerate(rows):
        for l,c in enumerate(r['s']):
            if re.match('[a-zA-Z0-9\u3400-\u9fff]',c):
                orig+=c;mapping.append((k,l))
    other=re.sub('[^a-zA-Z0-9\u3400-\u9fff]','',new)
    match=SequenceMatcher(None,orig,other,autojunk=False)
    if match.ratio()<.53:return rows,[]
    res=[list(x['s']) for x in rows];log=[];phrases={}
    ops=match.get_opcodes()
    for ni,(op,i,j,x,y) in enumerate(ops):
        if op!='replace' or i==0 or j==len(orig) or j-i!=y-x or j-i>3:continue
        prev=ops[ni-1][2]-ops[ni-1][1];after=ops[ni+1][2]-ops[ni+1][1]
        if min(prev,after)<1 or max(prev,after)<2:continue
        a,b=orig[i:j],other[x:y]
        if any(not re.fullmatch('[\u3400-\u9fff]+',w) or re.search('没无别不只非能可要是否从到每第元钱斤两三四五六七八九十百千万',w) for w in (a,b)):continue
        # 排除读音明显不同的词、人物称谓和普通虚词。仅修正双路识别中有读音依据的词。
        if any(c in '他她它你我有很在代到的就这看' for c in a+b):continue
        if orig[i-1] in '老小阿姓' and j-i==1:continue
        sound=convert(list(a+b),b'Han-Latin; NFD; [:Nonspacing Mark:] Remove; NFC; Lower;')
        near=lambda x,y:x==y or (x[0]==y[0] and SequenceMatcher(None,x,y).ratio()>=.75) or (len(x)>2 and x[1:]==y[1:] and x[0]+y[0] in ('td','dt','bp','pb','nl','ln','kg','gk'))
        if not all(near(x,y) for x,y in zip(sound,sound[len(a):])):continue
        oldrank=weight(orig,i,j,lex)
        trial=orig[:i]+b+orig[j:]
        newrank=weight(trial,i,j,lex)
        # 两个识别器在同一前后文中有分歧，偏向能构成词典词的读法。
        repeat=(orig[max(0,i-1):j+1] in orig[:i-1]+orig[j+1:] and other.count(other[max(0,x-1):y+1])>=2 and oldrank==0)
        if not repeat and (newrank<=oldrank+1.15 or newrank<7):continue
        if '一' in a+b and newrank<16:continue
        for t,c in enumerate(b):
            k,l=mapping[i+t];res[k][l]=c
        log.append(dict(row=rows[mapping[i][0]]['i'],before=a,after=b))
        for u in range(max(0,i-3),i+1):
            for z in range(j,min(u+4,len(orig))+1):
                old=orig[u:z];fix=trial[u:z]
                if len(old)>=3 and fix in lex and old not in lex and other.count(fix)>=2:phrases[old]=fix
    for k,r in enumerate(rows):
        for old,fix in phrases.items():
            if old in ''.join(res[k]):
                res[k]=list(''.join(res[k]).replace(old,fix))
                log.append(dict(row=r['i'],before=old,after=fix))
    return [dict(r,s=''.join(txt)) for r,txt in zip(rows,res)],log
