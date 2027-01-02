"""Monotone alignment of authorized read-aloud copy against on-device Chinese speech recognition."""
from source import read,save,probe,fingerprint
from pathlib import Path
import re,difflib,subprocess as sp, tempfile,argparse,json,bisect
def normalize(s):
    han='零一二三四五六七八九'
    def decimal(m):
        n=int(m[0])
        if n<10:return han[n]
        if n<100:return (han[n//10] if n>=20 else '')+'十'+(han[n%10] if n%10 else '')
        return ''.join(han[int(k)] for k in m[0])
    return re.sub('[0-9]+',decimal,re.sub(r'\W','',s)).translate(str.maketrans('臺機單穩點來這個還張裡賣們幾麼給種頭時讓間為開左邊兩萬湧邊','台机单稳点来这个还张里卖们几么给种头时让间为开左边两万涌边'))
def recognize(media,model):
    with tempfile.TemporaryDirectory() as f:
        wav=Path(f)/'input.wav'
        sp.run(['ffmpeg','-v','error','-n','-i',str(Path(media).resolve(strict=True)),'-map','0:a:0','-ar','16000','-ac','1',str(wav)],check=True)
        sp.run(['whisper-cli','-ng','-l','zh','-m',str(Path(model).resolve(strict=True)),'-ojf','-ml','1','-np','-f',str(wav),'-of',str(wav)],stdout=sp.DEVNULL,check=True)
        return read(str(wav)+'.json')
def align(lines,rec,duration,manual=None):
    texts=[normalize(t) for t in lines];full=''.join(texts);heard='';times=[]
    if any(not t for t in texts):raise ValueError('空白语句')
    for part in rec['transcription']:
        token=normalize(part['text'])
        off=part['offsets'];a,b=off['from'],off['to']
        if not token or a<0 or a>=duration:continue
        heard+=token
        times.extend(round(a+(b-a)*k/len(token)) for k in range(len(token)))
    match=difflib.SequenceMatcher(None,full,heard,autojunk=False)
    pairs={i+k:times[j+k] for i,j,n in match.get_matching_blocks() for k in range(n)}
    exact=set(pairs);pairs[len(full)]=duration
    if not exact:raise ValueError('未匹配原文')
    pairs.setdefault(0,0)
    anchors=sorted(pairs)
    def at(i):
        if i in pairs:return pairs[i]
        j=bisect.bisect(anchors,i);a,b=anchors[j-1:j+1]
        return round(pairs[a]+(pairs[b]-pairs[a])*(i-a)/(b-a))
    starts=[];cursor=0;review=[];rows=[]
    for idx,s in enumerate(texts):
        key='S%03d'%(idx+1)
        ok=sum(j in exact for j in range(cursor,cursor+len(s)))/len(s)
        if ok<.8 or cursor not in exact:review.append([key,round(ok,3),'听校起点与文字'])
        t=at(cursor)
        if manual and key in manual:t=manual[key]
        starts.append(t)
        rows.append(dict(id=key,text=lines[idx],start=t,protect=True,offset=cursor))
        cursor+=len(s)
    if set(manual or {})-{r['id'] for r in rows}:raise ValueError('校对指向其他讲稿')
    for row,end,s in zip(rows,starts[1:]+[duration],texts):
        first=row.pop('offset');a=row['start']
        if type(a)!=int or a<0 or end<=a:raise ValueError('校对错位 '+row['id'])
        row['end']=end
        row['words']=[dict(text=k,start=min(end-1,max(a,at(first+j))),end=min(end,max(a+1,at(first+j+1)))) for j,k in enumerate(s)]
    return dict(lines=rows,duration=duration),dict(alignment=round(len(exact)/len(full),4),hypothesis=heard,checks=review,manual=manual or {},mode='已知讲稿与识别对齐，仍需回听')
def main():
    p=argparse.ArgumentParser()
    for k in ('media','text','out'):p.add_argument('--'+k,required=True)
    for k in ('recognition','model','corrections','script'):p.add_argument('--'+k)
    a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    info=probe(a.media)
    lines=[s.strip() for s in Path(a.text).read_text().splitlines() if s.strip()]
    if a.script and normalize(Path(a.script).read_text())!=normalize(''.join(lines)):raise ValueError('分句稿与合成底稿不一致')
    if a.recognition:
        stored=read(a.recognition)
        if stored['media']!=info['sha256']:raise ValueError('识别来自另一条音轨')
        rec=stored['recognition']
    else:
        if not a.model:raise ValueError('请提供本地语音模型')
        rec=recognize(a.media,a.model)
    save(out/'recognition.json',{'media':info['sha256'],'recognition':rec})
    obj,r=align(lines,rec,info['ms'],read(a.corrections) if a.corrections else None)
    obj['media']=info
    save(out/'lines.json',obj);save(out/'report.json',r)
    print(json.dumps(r,ensure_ascii=False))
if __name__=='__main__':main()
