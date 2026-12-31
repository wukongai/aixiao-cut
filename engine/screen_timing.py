"""Keep a single source clock for video, voice, highlights and captions."""
import json
import os
import re
from pathlib import Path
import subprocess as sp

def run(argv):
    return sp.run(list(map(str,argv)),check=True,stdout=sp.PIPE,stderr=sp.PIPE,timeout=900)

def probe(p):
    v=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',p]).stdout)
    return float(v['format']['duration']),next((s for s in v['streams'] if s['codec_type']=='video'),None),any(s['codec_type']=='audio' for s in v['streams'])

def asr(source,out,model=None,prompt=''):
    model=Path(model or os.getenv('WHISPER_MODEL','~/.local/share/aixiao-cut/whisper/ggml-small.bin')).expanduser()
    if not model.is_file():
        raise ValueError('请接入已安装的本地 Whisper 模型，或使用与录屏匹配的字幕')
    wave=out/'speech.wav'
    run(['ffmpeg','-nostdin','-loglevel','error','-n','-i',source,'-vn','-ar','16000','-ac','1',wave])
    args=['whisper-cli','-m',model,'-l','zh','-ng','-t','5','-f',wave,'-ojf','-of',out/'recognized']
    if prompt:args.extend(['--prompt',prompt[:140]])
    run(args)
    raw=json.loads((out/'recognized.json').read_text(encoding='utf-8'))['transcription']
    result=[]
    for s in raw:
        text=re.sub(r'(\[.*?\]|【.*?】)','',s['text']).strip()
        if text:
            result.extend(split(s['offsets']['from']/1000,s['offsets']['to']/1000,text))
    if not result:raise ValueError('没有听清讲解，不推测原话')
    return result

def split(a,b,txt,limit=17):
    txt=txt.strip()
    spans=[]
    while len(txt)>limit:
        strong=[m.end() for m in re.finditer(r'[，、。！？,.!?。]',txt[:limit]) if m.end()>limit*.25]
        pos=max(strong or [m.end() for m in re.finditer(r'\s',txt[:limit])if m.end()>limit*.45] or [limit])
        if pos==limit and re.match(r'[a-zA-Z0-9]',txt[limit-1]) and re.match(r'[a-zA-Z0-9]',txt[limit]):
            word=re.search(r'[a-zA-Z0-9]+$',txt[:limit])
            if word and word.start()>0:pos=word.start()
            else:pos=limit+len(re.match(r'[a-zA-Z0-9]+',txt[limit:])[0])
        spans.append(txt[:pos].strip())
        txt=txt[pos:].strip()
    if txt:spans.append(txt)
    den=sum(map(len,spans));n=0;result=[]
    for s in spans:
        end=n+len(s)
        if s.strip(' ，。,.'):result.append([a+(b-a)*n/den,a+(b-a)*end/den,s.strip(' ，。,.')])
        n=end
    return result

def srt_read(p,limit=17):
    rows=[]
    for chunk in re.split(r'\n\s*\n',Path(p).read_text(encoding='utf-8-sig').strip()):
        a=re.search(r'(\d+):(\d\d):(\d\d)[,.](\d\d\d)\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d\d\d)[^\n]*\n(.+)',chunk,re.S)
        if not a:raise ValueError('字幕格式不正确')
        h,m,s,f,h2,m2,s2,f2=map(int,a.groups()[:8])
        start=h*3600+m*60+s+f/1000;finish=h2*3600+m2*60+s2+f2/1000
        if finish<=start or (rows and start<rows[-1][1]-.02):raise ValueError('字幕时间需要递增，无重叠')
        rows.extend(split(start,finish,' '.join(a[9].splitlines()),limit))
    return rows

def stamp(t):
    v=round(t*1000)
    return f'{v//3600000:02d}:{v//60000%60:02d}:{v//1000%60:02d},{v%1000:03d}'

def srt_write(path,rows):
    path.write_text('\n\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{txt}' for i,(a,b,txt) in enumerate(rows,1))+'\n',encoding='utf-8')

def silences(src,threshold=.8):
    text=run(['ffmpeg','-hide_banner','-nostdin','-i',src,'-vn','-af',f'silencedetect=n=-38dB:d={threshold}','-f','null','-']).stderr.decode('utf8','ignore')
    return list(zip(*[list(map(float,re.findall('silence_'+k+r': ([0-9.]+)',text))) for k in ('start','end')]))

from .screen_parts import load
from functools import lru_cache

@lru_cache(maxsize=1)
def _edits():
    return load('screen-demo-edit','timeline')

def cuts(*args,**kwargs):
    return _edits().cuts(*args,**kwargs)

def map_time(*args,**kwargs):
    return _edits().map_time(*args,**kwargs)

def retime(*args,**kwargs):
    return _edits().retime(*args,**kwargs)
