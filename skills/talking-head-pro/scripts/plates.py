"""Reusable timed picture passes. External renderers exchange data and pixels, never code."""
import argparse, math, subprocess as sp, re
from pathlib import Path
from PIL import Image,ImageOps
import json
from source import read,save,fingerprint,probe

def frame_count(row,fps):
    return math.ceil((row['at']+row['end'])*fps/1000)-math.ceil((row['at']+row['start'])*fps/1000)

def outstanding(job,groups):
    done={k for k,g in groups.items() if any(x['role']=='diagram' for x in g)}
    return [[k,msg] for k,msg in job['review']['issues'] if msg!='待配独立动画' or k not in done]

def packets(job,size,fps):
    out={}
    for shot,st,beat in zip(job['tracks'],job['states'],job['story']['beats'],strict=True):
        key=shot['id']; start=shot['start']; layers=shot['layers']; art=dict(layers['graphic'])
        art['trigger']-=start
        src=layers['evidence']
        # A shift of the entire scene does not invalidate its rendered moving picture.
        body=dict(format=1,output=list(size),fps=fps,duration=shot['end']-start,scene=st['scene'],
                  visual=art,graph=st,host=layers['host'],frame_text=layers['subtitle'],claim=beat['claim'],
                  background={k:src.get(k) for k in ('sha256','start','end','focus','use')} if src else None)
        out[key]=dict(slot=fingerprint(body),relative=body,at=start,chapter=beat['chapter'],sentence=shot['sentence'])
    return dict(version=1,unit='ms',shots=out)
def spec(path,job,size,fps):
    path=Path(path).resolve(strict=True);base=path.parent
    data=read(path);bank=packets(job,size,fps)['shots'];layers={};seen=set();files={}
    if data.get('version')!=1 or not isinstance(data.get('layers'),list) or not data['layers']:
        raise ValueError('缺合成清单或接口版本不一致')
    for row in data['layers']:
        if set(row)-set('id cue slot role file sha256 start end in box z rights source verified'.split()):
            raise ValueError('未定义的合成字段')
        key=row['cue'];uid=row['id'];role=row['role']
        if not re.fullmatch('[A-Za-z0-9_-]+',uid) or uid in seen:raise ValueError('图层 ID 重复或不合规')
        seen.add(uid)
        if key not in bank or row['slot']!=bank[key]['slot']:raise ValueError('画面依赖已变，请重做或复核 '+key)
        cue=bank[key]['relative']
        if cue['host']['camera']=='face':raise ValueError('全屏人物须保留原片，请先规划图解或资料镜头')
        if role not in ('diagram','annotation'):raise ValueError('只允许示意画面和透明标注')
        if cue['background'] and role!='annotation':raise ValueError('不能用示意动画遮换原资料')
        if not (row.get('verified') is True and all(isinstance(row.get(q),str) and row[q].strip() for q in ['source','rights'])):
            raise ValueError('缺动画来源、许可或核验')
        a,b,t,z=(row[n] for n in ['start','end','in','z'])
        if any(type(i)!=int for i in (a,b,t,z)) or not (0<=a<b<=cue['duration'] and t>=0):
            raise ValueError('图层相对时码越界')
        if a<cue['visual']['trigger']:raise ValueError('图层入点早于讲解触发点')
        if math.ceil((bank[key]['at']+b)*fps/1000)<=math.ceil((bank[key]['at']+a)*fps/1000):raise ValueError('图层短于一帧')
        x,y,w,h=row['box']
        if not (0<=x<x+w<=1 and 0<=y<y+h<=1):raise ValueError('图层超出讲解区')
        group=layers.setdefault(key,[])
        for old in group:
            if old['end']<=a or b<=old['start']:continue
            if old['z']==z or old['role']==role=='diagram':raise ValueError('重叠图层的顺序或主次不明确')
            if (role=='diagram' and z>=old['z']) or (old['role']=='diagram' and old['z']>=z):raise ValueError('标注应在图解上方')
        p=(base/row['file']).resolve(strict=True)
        if Path(row['file']).is_absolute() or not p.is_relative_to(base) or p.suffix.lower() not in ('.mov','.mp4','.mkv','.webm','.png','.webp'):
            raise ValueError('图层文件类型或路径异常')
        if p not in files:files[p]=probe(p)
        info=files[p]
        if row.get('sha256')!=info['sha256'] or 'video' not in info['streams']:raise ValueError('图层已变或无画面')
        still=p.suffix.lower() in ('.png','.webp')
        if (still and t) or (not still and info['ms']<t+b-a):raise ValueError('图层源选段不足')
        group.append({**row,'path':p,'still':still,'at':bank[key]['at']})
    for group in layers.values():group.sort(key=lambda r:r['z'])
    return layers

class Passes:
    def __init__(self,groups,size,fps):
        self.groups=groups; self.fps=fps; self.size=size; self.live={}; self.receipts={}
    def close_one(self,uid):
        streamer=self.live.pop(uid)
        if isinstance(streamer,Image.Image):streamer.close();return
        r=self.receipts[uid]
        if r['frames']==r['expected']:
            rc=streamer.wait(timeout=8);streamer.stdout.close()
            if rc:raise ValueError('动态图层读取失败 '+uid)
            return
        if streamer.poll() is None:streamer.terminate()
        streamer.stdout.close();streamer.wait(timeout=8)
    def close(self):
        for uid in list(self.live):self.close_one(uid)
    def read(self,row,fi):
        key=row['id'];w,h=self.size
        if key not in self.live:
            if row['still']:
                with Image.open(row['path']) as f:self.live[key]=f.convert('RGBA')
            else:
                offset=row['in']+fi*1000/self.fps-row['at']-row['start']
                meta=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,pix_fmt','-of','json',str(row['path'])]))['streams'][0]
                if row['role']=='annotation' and not meta['pix_fmt'].startswith(('rgba','bgra','argb','abgr','yuva','gbrap','ya','rgba64')):
                    raise ValueError('标注视频需要透明通道 '+key)
                ratio=min(w/meta['width'],h/meta['height'])
                row['dims']=(max(1,round(meta['width']*ratio)),max(1,round(meta['height']*ratio)))
                w,h=row['dims']
                vf=f'fps={self.fps},format=rgba,scale={w}:{h},format=rgba'
                self.live[key]=sp.Popen(['ffmpeg','-v','error','-ss',str(max(0,offset)/1000),'-i',str(row['path']),'-map','0:v:0','-vf',vf,'-frames:v',str(frame_count(row,self.fps)),'-an','-pix_fmt','rgba','-f','rawvideo','-'],stdout=sp.PIPE)
            self.receipts[key]={**{k:row[k] for k in ('id','cue','slot','sha256','source','rights','z','box','start','end','in','role')},'first':fi,'frames':0,'expected':frame_count(row,self.fps)}
        q=self.live[key]
        if isinstance(q,Image.Image):im=q
        else:
            w,h=row['dims']
            buf=q.stdout.read(w*h*4)
            if len(buf)!=w*h*4:raise ValueError('动态图层解码长度不足 '+key)
            im=Image.frombytes('RGBA',(w,h),buf)
        if row['role']=='annotation':
            # Check only the actual artwork, excluding padded margins.
            shape=im.getchannel('A')
            if sum(i*v for i,v in enumerate(shape.histogram()))>.42*255*im.width*im.height:
                raise ValueError('标注遮挡过多，请使用透明通道 '+key)
        r=self.receipts[key];r['frames']+=1;r['last']=fi
        return im
    def active(self,key,fi):
        clock=fi*1000/self.fps
        active=[x for x in self.groups.get(key,[]) if x['start']<=clock-x['at']<x['end']]
        ids={x['id'] for x in active}
        for uid in list(self.live):
            if uid not in ids:self.close_one(uid)
        return [(x,self.read(x,fi)) for x in active]
    def report(self):
        for group in self.groups.values():
            for row in group:
                count=frame_count(row,self.fps)
                if self.receipts.get(row['id'],{}).get('frames')!=count:raise ValueError('未完整入画 '+row['id'])
        return list(self.receipts.values())
def over(canvas,rect,passes):
    left,top,w,h=rect
    for row,image in passes:
        x,y,fw,fh=row['box'];ww=max(1,int(w*fw));hh=max(1,int(h*fh))
        tile=ImageOps.contain(image,(ww,hh),Image.Resampling.LANCZOS)
        loc=(int(left+x*w+(ww-tile.width)/2),int(top+y*h+(hh-tile.height)/2))
        canvas.paste(tile,loc,tile.getchannel('A'))
if __name__=='__main__':
    from plan import load_job
    p=argparse.ArgumentParser()
    for q in ('plan','out'):p.add_argument('--'+q,required=True)
    p.add_argument('--size',default='1080x1920');p.add_argument('--fps',type=int,default=25,choices=[10,15,24,25,30])
    a=p.parse_args()
    size=tuple(map(int,a.size.split('x')))
    if len(size)!=2 or min(size)<240 or max(size)>3840 or any(n%2 for n in size):raise ValueError('无效画幅')
    result=packets(load_job(a.plan),size,a.fps);save(a.out,result)
    print(len(result['shots']),'shots')
