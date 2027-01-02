"""Double-check a long last take for a swallowed false start. ASR alone may omit it."""
import re,subprocess as sp, tempfile
from pathlib import Path
from director import norm
from speech_clock import retries
from source import asr
def clean(s):return re.sub('就是|就|的话|嗯|呃','',norm(s))
def agree(original,lead,tail,icu=None):
    x,y,z=map(clean,(original,lead,tail))
    prefix=x.startswith(y)
    if not prefix and icu and len(y)>=9 and x.startswith(y[:-1]) and len(y)<len(x):
        # The recognizer may choose a homophone on the clipped final syllable.
        a,b=sp.check_output([icu,'-x','Han-Latin; Latin-ASCII; Lower'],input=y[-1]+' '+x[len(y)-1],text=True).split()
        prefix=a==b and a.isascii() and a.isalpha()
    return (len(x)>=8 and len(y)>=6 and len(y)<len(x) and prefix and z==x
            and not re.search('[0-9%％Ａ-ＺA-Za-z]|没|未|不|无|别|反复|强调|再说|[？?!！]',original+lead+tail))
def check(movie,obj,model,icu):
    import numpy as np
    trials=retries(obj['lines'])
    if not trials:return
    log=[]
    for row in obj['lines']:
        sources=[a for a in obj['lines'] if trials.get(a['id'],[None])[0]==row['id']]
        if len(sources)!=2:continue
        a,b=row['start'],row['end'];duration=b-a
        if duration<3000 or duration>11000 or duration<1.25*(sources[0]['end']-sources[0]['start']):continue
        memo=dict(cue=row['id'],status='复听未证实，保留原句',source=[a,b]);log.append(memo)
        try:
            with tempfile.TemporaryDirectory() as td:
                def read_sound(begin,end):
                    return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',str(movie),'-map','0:a:0','-af',
                        f'aresample=16000:first_pts=0,atrim=start_sample={begin*16}:end_sample={end*16}','-ac','1','-f','s16le','-']),dtype='<i2')
                buf=read_sound(a,b)
                n=len(buf)//320
                if n<125:continue
                y=(buf[:n*320].reshape(n,320).astype('float32')**2).mean(axis=1)
                energy=np.convolve(y,np.ones(4)/4,mode='same')
                mid=min(range(round(.32*n),round(.67*n)),key=lambda i:energy[i])
                if energy[mid]>.045*np.percentile(y,80):continue
                pivot=a+mid*20
                def hear(samples,filename):
                    import wave
                    file=Path(td)/filename
                    with wave.open(str(file),'wb') as w:
                        w.setparams((1,2,16000,len(samples),'NONE','NONE'));w.writeframes(samples.tobytes())
                    words=asr(file,model)['transcription']
                    text=''.join(t['text'] for t in words)
                    return sp.check_output([icu,'-x','Traditional-Simplified'],input=text,text=True).strip() if Path(icu).is_file() else text
                start=hear(buf[:mid*320],'before.wav');end=hear(buf[mid*320:],'after.wav')
                memo.update(lead=start,tail=end,pivot=pivot)
                if not agree(row['text'],start,end,icu):continue
                row.update(start=pivot,words=[],confirmed_restart=True)
                memo['status']='两次独立复听支持截去未完的前缀，需复核接缝'
        except (OSError,ValueError,sp.CalledProcessError,KeyError) as ex:memo.update(failure=type(ex).__name__)
    if log:obj['take_review']=log
