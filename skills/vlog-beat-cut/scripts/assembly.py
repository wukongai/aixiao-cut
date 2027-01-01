"""Lock host-reviewed selections to the exact local clips and licensed source intervals."""
from pathlib import Path
import math,shutil,subprocess as sp
from intake import plan_id
from scout import FF, SAFE, digest
from stock import PAGE,LICENSE,check,read,save,fresh

def verify_row(row):
    match=PAGE.fullmatch(row.get('url',''))
    check(match and match[2]==row['id'] and row['license']==LICENSE,'外部镜头缺少合法来源。')

def provenance(folder,data,prev,req):
    f=folder/'origins.json'
    if not f.exists():
        check(not prev or not prev.get('origins'),'请重新关联原工程的来源清单。')
        return None
    history=read(f)
    check(history['seal']==plan_id({k:v for k,v in history.items() if k!='seal'}),'来源记录已变化。')
    check(req['source_policy']!='local_only' or all(x['kind']=='local' for x in history['clips']),'本次只用本地，请关联自带实拍目录。')
    check(prev.get('origins')==history if prev else
          (history['request_sha']==plan_id(req['command']) and req['manuscript']==history['title']),
          '来源不属于本次请求，请重新备料或关联旧工程。')
    rows=history['clips']
    check(len(rows)==len(data),'来源未覆盖全部镜头。')
    for item,meta in zip(rows,data):
        check(item['name']==meta['name'] and item['sha']==meta['sha'],'原片已变，请重新备料。')
        if item['kind']=='stock':
            verify_row(item)
            check(not meta['audio'],'补充画面不得夹带外部音轨。')
        else:check(item['kind']=='local','来源不明。')
    return history

def reviewed(a,p):
    batch={}
    for folder in a.pool:
        m=read(folder/'stock.json')
        check(m['key']==p['key'],'候选来自不同请求。')
        for item in m['items']:
            if 'sha' not in item:continue
            verify_row(item)
            batch[item['id']]=(item,folder/(item['id']+'.mp4'))
    parts=[];raw=False
    if p['required']:
        decision=read(a.selection)
        check(decision['key']==p['key'] and decision.get('rights_reviewed') is True,'请核对本轮素材许可。')
        parts=decision['shots']
        raw=decision.get('raw_takes') is True
        if raw:
            check(p['base']=='C' and not p['local'] and 1<=len(parts)<=min(4,p['required']),
                  '连续开箱限同一商品的 1–4 条实拍，有自带原片先用自己的。')
        else:check(len(parts)==p['required'],'只补缺口，不能多选或用不足的素材交付。')
        if p['base']=='C':check(decision.get('same_product') is True,'先看样确认商品一致。')
        if p.get('hands_only'):
            check(decision.get('hands_checked') is True and (raw or all(x.get('crop') for x in parts)),
                  '只拍手时须逐段核对裁切后全时段构图，不能出现人脸、人物或倒影。')
    clips=[];occupied={};last=-1
    for local in p['local']:
        check(a.media and Path(local['name']).name==local['name'],'缺少本次原片。')
        path=a.media/local['name']
        check(path.is_file() and not path.is_symlink() and digest(path)==local['sha'],'自带原片已变。')
        clips.append((path,dict(kind='local',original_name=path.name,sha=local['sha'])))
    local_hash={x['sha'] for x in p['local']}
    seen=set()
    for pos,part in enumerate(parts):
        k=str(part['id']);check(k in batch,'只接受本批成功看样的素材。')
        item,path=batch[k]
        sha=item['sha']
        check(sha not in local_hash and path.is_file() and not path.is_symlink() and digest(path)==sha,'补片重复或文件变化。')
        if p['base']=='A' or raw:check(sha not in seen,'该机位已经使用，补充不同场景或机位。')
        note=part['visual']
        check(isinstance(note,str) and 2<=len(note.strip())<=100,'每段需要实际画面依据。')
        t=float(part['start']);duration=float(part['length'])
        limit=60 if raw else 10
        check(0<=t and 2.5<=duration<=limit and t+duration<=item['seconds']+.001,'请核对原片时段和可用时长。')
        check(t>=occupied.get(sha,0),'同一原片不能重复用帧或倒序。')
        occupied[sha]=t+duration
        focus=part.get('crop')
        if focus is not None:
            check(len(focus)==3 and all(type(x) in (int,float) and math.isfinite(x) for x in focus)
                  and 0<=focus[0]<=1 and 0<=focus[1]<=1 and 1<=focus[2]<=3,'请核对特写中心和放大比例。')
        index=part.get('slot',len(clips))
        check(type(index)==int and last<index<=len(clips),'补片位置需按成片顺序，保留原片先后。')
        last=index
        clips.insert(index,(path,dict(kind='stock',id=k,url=item['url'],license=LICENSE,
            original_sha=sha,start=t,length=duration,crop=focus,visual=note)))
        seen.add(sha)
    check(raw or (p.get('review_actions') and p['base']=='C' and not p['required']) or len(seen)+len(local_hash)>=2,'需多个不同实拍镜头，不能用单镜头切片充数。')
    return clips

def trim(src,dst,r):
    cmd=[*FF,*SAFE,'-ss',str(r['start']),'-t',str(r['length']),'-i',src,'-an','-map','0:v:0','-map_metadata','-1']
    if r['crop']:
        from stock import probe
        s=probe(src);w,h=s['width'],s['height']
        x,y,z=r['crop']
        cw=2*int(min(w,h*9/16)/z/2);ch=2*int(cw*16/9/2)
        check(cw>=540,'特写像素不足，请减少裁切或改用高清实拍。')
        left=max(0,min(w-cw,int(w*x-cw/2)))//2*2
        top=max(0,min(h-ch,int(h*y-ch/2)))//2*2
        cmd+=['-vf',f'crop={cw}:{ch}:{left}:{top}']
    sp.run([*cmd,'-c:v','libx264','-threads','3','-crf','14','-preset','veryfast','-pix_fmt','yuv420p','-n',dst],
           check=True,capture_output=True,timeout=220)

def prepare(a,p):
    clips=reviewed(a,p)
    if not a.apply:return dict(status='preview',items=[r for _,r in clips])
    out=fresh(a.out)
    for i,(src,r) in enumerate(clips,1):
        local=r['kind']=='local'
        dst=out/(f'{i:02d}'+(src.suffix if local else '.mp4'))
        if local:
            shutil.copyfile(src,dst)
            check(digest(dst)==r['sha'],'源片在复制期间变化。')
        else:
            trim(src,dst,r)
            r['sha']=digest(dst)
        r['name']=dst.name
    check(len(set(r['sha'] for _,r in clips))==len(clips),'发现相同副本，请换素材。')
    history=dict(key=p['key'],mode=p['mode'],title=p['title'],request_sha=p['request_sha'],clips=[r for _,r in clips])
    if p.get('hands_only'):history['hands_only']=True
    history['seal']=plan_id(history)
    save(out/'origins.json',history)
    return dict(status='prepared',local=len(p['local']),stock=len(clips)-len(p['local']),media=str(out.resolve()))
