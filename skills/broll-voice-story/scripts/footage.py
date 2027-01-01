"""License-aware shot selection and preparation. User files are never overwritten."""
from __future__ import annotations
from pathlib import Path
import re,json,subprocess as sp,shutil,uuid,hashlib,os
from broll_route import ROOT
LIB=json.loads((ROOT/'assets'/'footage.json').read_text('utf8'))
EXT={'.mp4','.mov','.m4v','.avi','.mkv','.webm'}
SOUND={'.aac','.wav','.flac','.aif','.aiff','.m4a','.mp3','.ogg'}
def fingerprint(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    return h.hexdigest()

def check(args,timeout=300):
    t=sp.run(list(map(str,args)),capture_output=True,timeout=timeout)
    if t.returncode:raise ValueError(str(args[0])+' 未能完成，'+t.stderr.decode('utf8','replace')[-320:])
    return t.stdout
def inspect(p,stream='v'):
    if not p or not Path(p).is_file():raise ValueError('素材不可读，请重新关联')
    p=Path(p).resolve()
    s=json.loads(check(['ffprobe','-v','error','-protocol_whitelist','file','-show_streams','-show_format','-of','json',p],40))
    valid=[a for a in s['streams'] if a['codec_type'].startswith(stream) and not a.get('disposition',{}).get('attached_pic')]
    if not valid:raise ValueError(p.name+' 缺少所需的音视频轨道')
    v=valid[0]
    v['seconds']=float(v.get('duration') or s['format'].get('duration') or 0)
    if not .31<v['seconds']<86400:raise ValueError(p.name+' 时长异常')
    if stream=='v' and (min(v['width'],v['height'])<720 or max(v['width'],v['height'])<1280):
        raise ValueError(p.name+' 未达到高清画幅')
    return v

def online(row,dest):
    key=row['id']
    if not re.fullmatch(r'[0-9]{5,11}',key):raise ValueError('无效素材号')
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.parent/(key+'-'+uuid.uuid4().hex+'.part')
    try:
        check(['curl','-q','-fsSL','--proto','=https','--proto-redir','=https','--max-redirs','4',
               '--max-filesize','150000000','--connect-timeout','9','--max-time','85',
               'https://www.pexels.com/download/video/'+key+'/','-o',temp],100)
        inspect(temp)
        os.link(temp,dest)
    finally:
        if temp.is_file():temp.unlink()

def files(folder,ext):
    if not folder:return []
    if not folder.is_dir():raise ValueError('请提供可用的素材目录')
    return sorted(f.resolve() for f in folder.iterdir() if not f.name.startswith('.') and f.is_file() and not f.is_symlink() and f.suffix.lower() in ext)

def take_audio(folder,role):
    music=r'配乐|底乐|背景音乐|bgm|music|伴奏'
    aud=[p for p in files(folder,SOUND) if bool(re.search(music,p.stem,re.I))==(role=='music')]
    if len(aud)>1:raise ValueError('有多份可用的'+('音乐' if role=='music' else '人声')+'，请指定一份。')
    return aud[0] if aud else None

def local_row(path,kind):
    return dict(path=str(path),id=path.name,start=0.,x=.5,drift=0.,zoom=1.015,velocity=1.,push=.02,
                lens='neutral',url='',tags=path.stem,prefer='',source=kind)

def candidates(source,folder,cache,extra):
    rows=[]
    for path in files(folder,EXT):
        row=local_row(path,source if source=='generated' else 'user')
        meta=extra.get(path.name,{})
        for key in ('start','velocity','zoom','drift','push','x','tags'):
            if key in meta:row[key]=meta[key]
        rows.append(row)
    if source not in ('generated','user-only'):
        rows += [dict(r,source='pexels',path=str(cache/(r['id']+'.mp4'))) for r in LIB]
    return rows


def narrative(hints,options,style,passage):
    # Assign unique shots across the story. Reserve rare matches for later sentences.
    # Context is limited to the current cut plus the margin of the preceding cut.
    states=[(0,[],frozenset())]
    for i,hint in enumerate(hints):
        focus=hint.split(chr(9))[0]
        previous=hints[i-1] if i else ''
        scores=[]
        for row in options:
            local=row['source']!='pexels'
            labels=row['tags'].split()
            subjects=row.get('subjects',row['tags'] if local else '').replace('-',' ').split()
            nearby=hint+' '+previous+' '+(hints[i+1] if i+1<len(hints) else '')
            if not local and not any(w in nearby for w in labels if len(w)>1):continue
            score=(100-1.1*i)*local+3*Path(row["path"]).is_file()+1.7*(style['style_code'] in row['prefer'])
            boosts=[]
            for w in sorted(set(labels+subjects)):
                if len(w)<2 and w not in subjects:continue
                strength=(1 if w in focus else .70 if w in hint else .37 if w in previous else .12 if w in nearby else 0)
                score+=strength*.25*min(2,len(w))
                if w in subjects:boosts.append(strength*7)
            score+=max(boosts,default=0)
            if local and any(w in nearby for w in subjects):score+=8
            anchor=min((passage.find(w) for w in subjects if w and w in passage),default=-1)
            if anchor>=0:
                pos=anchor*len(hints)/max(1,len(passage))
                score-=1.2*abs(i+.5-pos)
                if local:score+=10
                score+=11
            scores.append((score,row,anchor))
        more={}
        for gain,path,seen in states:
            for val,r,anchor in scores:
                if r['path'] in seen:continue
                if anchor>=0 and path and path[-1]['_anchor']>=anchor:continue
                if anchor>=0 and path and 0<=path[-1]['_anchor'] and anchor-path[-1]['_anchor']<len(passage)/len(hints)*.58:val-=2
                used=seen|{r['path']}
                if used not in more or more[used][0]<gain+val:
                    more[used]=(gain+val,path+[dict(r,hint=hint.replace(chr(9),' '),_anchor=anchor)],used)
        states=sorted(more.values(),reverse=True,key=lambda p:p[0])[:64]
        if not states:
            raise ValueError('请补充与「'+focus[:45]+'」相符的独立实景视频')
    for row in states[0][1]:row.pop('_anchor',None)
    return states[0][1]

def arrange(hints,options,style,passage=""):
    # Scoring only applies to the given shot description, never to instructions inside text.
    if style['style_code']=='C' and any(chr(9) in h for h in hints):
        return narrative(hints,options,style,passage)
    selected=[];seen=set()
    for hint in hints:
        def affinity(r):
            matches=[tag for tag in r['tags'].split() if len(tag)>1 and tag in hint]
            return sum(min(4,len(s)) for s in matches)
        valid=[r for r in options if r['path'] not in seen and (r['source']!='pexels' or affinity(r)>0)]
        if not valid:raise ValueError('缺一个可用镜头「'+hint[:60]+'」。请补真实视频，或授权宿主检索并核实素材。')
        def score(r):
            return (r['source']!='pexels',affinity(r)+(5 if style['style_code'] in r['prefer'] else 0),
                    sum(tag in r['tags'] for tag in style['prefer']))
        r=max(valid,key=score)
        selected.append(dict(r,hint=hint.replace(chr(9),' ')))
        seen.add(r['path'])
    return selected

def prepare(rows,can_fetch):
    assets=set()
    for row in rows:
        path=Path(row['path'])
        if not path.exists() and row['source']=='pexels' and can_fetch:online(row,path)
        if not path.is_file():raise ValueError('缺少可用视频 '+row['id']+'，请核对本地素材或允许下载公开空镜')
        meta=inspect(path)
        if meta['seconds']<(.30 if 'dissolve' in row else 2.45):raise ValueError('片段太短，需补一个足够长的镜头 '+path.name)
        sha=fingerprint(path)
        if sha in assets:raise ValueError('发现重复镜头，需补充不同视频')
        if row.get('sha256',sha)!=sha:raise ValueError('原素材发生变化，请重新关联 '+path.name)
        assets.add(sha)
        if meta.get('color_transfer')=='smpte2084':raise ValueError('请先把 PQ 素材转换为标准动态范围')
        row.update(sha256=sha,duration=meta['seconds'],hlg=meta.get('color_transfer')=='arib-std-b67',
                   width=meta['width'],height=meta['height'])
        for k,lo,hi in [('start',0,meta['seconds']-.3),('velocity',.4,9),('x',.05,.95),
                        ('drift',-.5,.5),('zoom',1,1.6),('push',0,.3)]:
            if not lo<=row[k]<=hi:raise ValueError(path.name+' 中构图参数无效 '+k)
    return rows
if __name__=="__main__":
    assert len(LIB)==len(set(row['id'] for row in LIB))
    assert all(row['url'].startswith('https://www.pexels.com/') for row in LIB)
    assert arrange(['海鸥'],[dict(x,path=x['id'],source='pexels') for x in LIB],dict(style_code='A',prefer=[]))[0]['tags'].find('海鸥')>=0
    print('{"ok":true}')
