"""Recover checked fragments, including interrupted sub-batches, without rewriting or retiming a take.
Only an explicit list of approved receipts is used. The full manuscript is always authoritative."""
from pathlib import Path
import hashlib,sys,re,argparse,subprocess as sp
from source import read,save,probe,sha,fingerprint
from chapter_voice import norm,perform,partition
def take(base,file,template):
    file=Path(file).resolve(strict=True);d=read(file);root=file.parent
    if not file.is_relative_to(base) or file.name!=d['name']+'.ok.json':raise ValueError('缺少已验收回执')
    f=(root/d['audio']).resolve(strict=True);m=(root/d['manifest']).resolve(strict=True)
    if not f.is_relative_to(root) or not m.is_relative_to(root):raise ValueError('越界片段')
    info=read(m)
    if info.get('provider')!='indextts2-local' or d.get('provider')!=info['provider'] or info.get('template_id')!=template or d.get('rc')!=0:raise ValueError('声音或引擎不同')
    if Path(info['output']).resolve()!=f or f.stat().st_size<10240 or d['sha256']!=sha(f) or probe(f)['ms']!=d['ms']:raise ValueError('音频指纹或时长不符')
    source=(root/(d['name']+'.txt')).resolve(strict=True)
    if not source.is_relative_to(root) or source.read_text().strip()!=d['text'].strip() or Path(info['source_brief']).resolve()!=source:raise ValueError('原句或来源不符')
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(f),'-f','null','-'],check=True)
    return dict(d,audio=str(f.relative_to(base)),manifest=str(m.relative_to(base)))
def plan(text,good,cap):
    full=norm(text);placed=[]
    rawpos=[m.start() for m in re.finditer(r'[\u3400-\u9fffA-Za-z0-9]',text)]+[len(text)]
    for item in good:
        v=norm(item['text']);k=full.find(v)
        if not v or k<0 or full.find(v,k+1)!=-1:raise ValueError('已有片段不能在稿件内唯一定位')
        placed.append((k,k+len(v),item))
    rows=[];cursor=0
    for l,r,clip in sorted(placed,key=lambda x:x[0])+[(len(full),len(full),None)]:
        if l<cursor:raise ValueError('已有录音重叠')
        if l>cursor:
            for block in partition(text[rawpos[cursor]:rawpos[l]],cap):
                rows.append(dict(start=cursor,end=cursor+len(norm(block)),text=block,action='record'))
                cursor=rows[-1]['end']
        if clip:
            rows.append(dict(start=l,end=r,text=clip['text'],action='keep',receipt=clip))
            cursor=r
    if norm(''.join(x['text'] for x in rows))!=full or not full or cursor!=len(full):raise ValueError('顺序或覆盖错误')
    return rows
def assemble(script,base,round_dir,factory,accepted,cap=158,apply=False):
    base=Path(base).resolve(strict=True);cfg=read(base/'parts.json');script=Path(script)
    if sha(script)!=cfg['input_sha256'] or (base/'voice.json').exists():raise ValueError('稿件变了或已经合成')
    text=script.read_text('utf-8-sig');template=cfg['template']
    receipts=read(accepted)
    if not receipts:raise ValueError('需要指定实际验过的片段')
    pieces=[take(base,base/x,template) for x in receipts]
    if not re.fullmatch('[A-Za-z0-9_-]+',round_dir) or not 80<=cap<=220:raise ValueError('需要独立的工作目录和安全分段大小')
    parent=base/round_dir
    if parent.is_symlink() or parent.exists():raise ValueError('使用新一轮目录，已完成项应显式列入复用清单')
    rows=plan(text,pieces,cap)
    print('reused',len(pieces),'record',len(rows)-len(pieces),'sizes',[x['end']-x['start'] for x in rows if x['action']=='record'],flush=True)
    if not apply:return
    parent.mkdir();save(parent/'plan.json',rows);parts=[]
    for idx,row in enumerate(rows):
        k='p%03d'%(idx+1)
        if row['action']=='keep':x=row['receipt']
        else:
            p=parent/(k+'.txt')
            with p.open('x',encoding='utf8') as w:w.write(row['text']+'\n')
            print('record',k,row['start'],row['end'],flush=True)
            result=perform(p,parent/k,factory,template=template,cap=cap)
            if len(result['parts'])!=1:raise ValueError('重录范围不符')
            x=take(base,parent/k/'b001.ok.json',template)
        if norm(x['text'])!=norm(row['text']):raise ValueError('文本不一致')
        parts.append(dict(x,name=k,start=row['start'],end=row['end']))
    if sha(script)!=cfg['input_sha256'] or ''.join(norm(x['text']) for x in parts)!=norm(text):raise ValueError('合成期间稿件改变')
    save(base/'voice.json',dict(input_sha256=cfg['input_sha256'],normalized=hashlib.sha256(text.encode()).hexdigest(),template=template,parts=parts,recovery=fingerprint(rows)))
    print('complete',len(parts),sum(x['ms'] for x in parts),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('script','base','round-dir','factory','accepted'):p.add_argument('--'+k,required=True)
    p.add_argument('--apply',action='store_true');p.add_argument('--cap',type=int,default=158)
    assemble(**vars(p.parse_args()))
