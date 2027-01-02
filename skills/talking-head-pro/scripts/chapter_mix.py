"""Original, rights-checked score excerpts only. Sparse cues and an unmodified dialogue stem."""
from pathlib import Path
import subprocess as sp,math,argparse
import numpy as np
from clockbook import raw,write_wave
from source import read,save,sha
from mixdown import accents
def treatment(r,previous):
    m=r['feeling'];energy=r['performance']['drive'];punct=r.get('tab',False)
    quiet=m in ('共情','收束') or (m=='悬念' and r.get('ask') and not r['opening'])
    fx='turn' if punct else 'drop' if r.get('echo') or r['graphic'] in ('ledger','restore') else 'click'
    return dict(emotion=m,drive=energy,quiet=quiet,fx=fx,lead=punct or r['opening'],
                change=m!=previous and m in ('转折','紧张','释放','悬念') and energy>.46)
def compose(folder,out,bed=None):
    root=Path(folder);d=read(root/'timeline.json');n=d['ms'];beats=d['shots'];out=Path(out)
    if sha(root/'voice.wav')!=d['voice_sha']:raise ValueError('语音轨已改变')
    out.mkdir(parents=True,exist_ok=False);cues=[];intervals=[];meta={}
    if bed:
        bed=Path(bed);meta=read(bed.with_suffix('.json'))
        if not meta.get('approved') or not meta.get('source') or not meta.get('rights') or sha(bed)!=meta.get('sha256'):raise ValueError('缺少配乐授权或文件变化')
        source=raw(bed,1.).astype('float32')
        if len(source)<48000:raise ValueError('底乐过短')
        source*=min(3.,1090/max(1,np.sqrt((source**2).mean())))
    bedpcm=np.zeros(n*48,np.int16)
    last=-60000
    for j,r in enumerate(beats):
        t=r['start'];kind=r['graphic']
        if d.get('adaptive'):
            z=treatment(r,beats[j-1]['feeling'] if j else None)
            if d.get('production',{}).get('kind')=='文艺口播空镜' and not r['opening'] and not r.get('tab'):continue
            hits=sorted(set(x for x in r['show'] if x is not None))
            if z['lead']:hits=[t]
            elif kind=='cutaway' or kind=='talk':hits=[]
            for t0 in hits[:3]:
                if not z['quiet'] and (not cues or t0-cues[-1][0]>1260-475*z['drive']):cues.append([int(t0),z['fx']])
            if not bed or z['quiet'] or t<last+500:continue
            if not (z['lead'] or (z['change'] and t-last>30500) or (kind in ('bracket','allocation','matrix','slots','process') and t-last>51000)):continue
            start=t;span=min(n-start,len(source)//48,round((8700 if z['lead'] else 4800)+z['drive']*5700))
            for later in beats[j+1:]:
                if later['start']>=t+span:break
                if later.get('tab') or treatment(later,None)['quiet']:
                    span=later['start']-t-210;break
            if span<2150:continue
            candidates=np.linspace(0,max(0,len(source)//48-span),9,dtype=int)
            levels=sorted((float(np.mean(source[v*48:(v+span)*48:16]**2)),int(v)) for v in candidates)
            rank=min(8,max(0,round(z['drive']*8)+(len(intervals)%3)-1))
            origin=levels[rank][1]
            a=source[origin*48:(origin+span)*48].copy()
            up=min(len(a)//3,18000);down=min(len(a)//3,70000)
            a[:up]*=np.sin(np.linspace(0,math.pi/2,up))**2;a[-down:]*=np.cos(np.linspace(0,math.pi/2,down))**2
            tick=np.arange(0,len(a),480)
            duck=np.interp((tick/48+start)/40,np.arange(len(d['power'])),d['power'])
            duck=np.convolve(duck,np.ones(41)/41,'same')
            a*=np.interp(np.arange(len(a)),tick,.54+.36*z['drive']-.38*duck)
            bedpcm[start*48:(start+span)*48]=np.clip(a,-32767,32767).astype(np.int16)
            intervals.append(dict(start=start,stop=start+span,offset=origin,cue=r['id'],**z));last=start+span
            continue
        if kind=='chapter':cues.append([t,'turn'])
        if kind in ('return','restore','series','instants','compute','travel','bars','parallax'):
            hits=sorted(set(x for x in r['show'] if x is not None))
            for t0 in hits:
                if not cues or t0-cues[-1][0]>605:cues.append([t0,'click' if kind not in ('restore','return') else 'drop'])
        opening=j==0;closing=j==len(beats)-3 and t-last>7000
        if not bed:continue
        if not (opening or closing or kind=='chapter' or (kind in ('series','compute','return','restore') and t-last>=85000)):continue
        span=min(14500 if opening else n-t if closing else 10400 if kind=='chapter' else 8500,n-t,len(source)//48)
        start=max(t,last+300)
        if start>t+600 or span<650:continue
        span=min(span,n-start)
        origin=round((.71 if closing else (.137*len(intervals))%1)*max(0,len(source)//48-span))
        a=source[origin*48:(origin+span)*48].copy()
        up=min(len(a)//3,33000);down=min(len(a)//3,94000)
        a[:up]*=np.sin(np.linspace(0,math.pi/2,up))**2;a[-down:]*=np.cos(np.linspace(0,math.pi/2,down))**2
        ticks=np.arange(0,len(a),480)
        levels=np.interp((ticks/48+start)/40,np.arange(len(d['power'])),d['power'])
        levels=np.convolve(levels,np.ones(39)/39,'same')
        a*=np.interp(np.arange(len(a)),ticks,(.87-.42*levels) if kind=='chapter' or opening else (.69-.36*levels))
        bedpcm[start*48:(start+span)*48]=np.clip(a,-32767,32767).astype(np.int16)
        intervals.append(dict(start=start,stop=start+span,offset=origin,cue=r['id']));last=start+span
    fx=d.get('preferences',{}).get('fx')
    if fx=='关闭':cues=[]
    elif fx=='轻':cues=[c for i,c in enumerate(cues) if i==0 or c[0]-cues[i-1][0]>=2300]
    write_wave(out/'music.wav',bedpcm);accents(n,cues,out/'fx.wav')
    sp.run(['ffmpeg','-v','error','-n','-i',str(root/'voice.wav'),'-i',str(out/'music.wav'),'-i',str(out/'fx.wav'),'-filter_complex',
            '[0:a]highpass=f=65,acompressor=threshold=0.12:ratio=2.1:attack=8:release=115:makeup=1.18[v];[v][1:a][2:a]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.9:latency=1,loudnorm=I=-16:TP=-1.6:LRA=9,aresample=48000,apad,atrim=end_sample='+str(n*48)+'[a]','-map','[a]','-ac','2',str(out/'master.wav')],check=True)
    save(out/'mix.json',dict(voice=d['voice_sha'],source=meta,cues=cues,intervals=intervals,master=sha(out/'master.wav'),duration=n))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--folder',required=True);p.add_argument('--out',required=True);p.add_argument('--bed')
    compose(**vars(p.parse_args()))
