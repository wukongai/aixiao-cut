"""Explicit recovery after an interrupted local synthesis. Preserve old files, keep ordered offsets.
Recovery never kills a model, bypasses the provider preflight, or substitutes a voice."""
from pathlib import Path
import argparse,sys,subprocess as sp,hashlib
from chapter_voice import perform,norm,interrupted,signed_audio
from source import read,sha,save,probe
def inspect(script,base,confirmed,archived=()):
    base=Path(base).resolve();plan=read(base/'parts.json');text=Path(script).read_text('utf-8-sig')
    if (base/'voice.json').exists():raise ValueError('本批已有最终回执，不能覆盖')
    if sha(script)!=plan['input_sha256'] or ''.join(norm(b['text']) for b in plan['parts'])!=norm(text):raise ValueError('原稿指纹不同')
    actions=[];known=set();left=set(archived)
    for r in plan['parts']:
        k=r['name']
        if k!='b%03d'%(len(actions)+1):raise ValueError('分段编号错误')
        ok=base/(k+'.ok.json');f=base/(k+'.mp3');log=base/(k+'.log')
        if ok.is_file():
            item=read(ok)
            signed_audio(base,item,plan['template'],r)
            actions.append((r,'keep',item));continue
        if f.exists():raise ValueError('先人工核对残留音频 '+k)
        for tmp in (base/k).glob('seg*.wav'):
            digest=sha(tmp)
            if k not in confirmed or digest not in left:raise ValueError('先人工核对未成套的中间音频 '+k)
            left.remove(digest)
        if log.exists():
            msg=log.read_text(errors='replace')
            if k not in confirmed or not interrupted(msg):raise ValueError('仅接受已逐段检查的特定模型中断 '+k)
            known.add(k)
        elif (base/k).exists() or (base/(k+'.txt')).exists():raise ValueError('未完成的工作区 '+k)
        actions.append((r,'split' if log.exists() else 'new',None))
    if known!=set(confirmed) or left:raise ValueError('中断清单不一致')
    return plan,actions
def resume(script,base,factory,reviewed,apply=False,cap=175,archived=()):
    base=Path(base).resolve()
    if not 80<=cap<=240:raise ValueError('请缩短恢复批次')
    plan,actions=inspect(script,base,reviewed,archived)
    print([(r['name'],act) for r,act,_ in actions],flush=True)
    if not apply:return
    clips=[];cursor=0
    for r,act,item in actions:
        k=r['name'];b=base/(k+'.txt')
        if act=='keep':
            if cursor!=r['start']:raise ValueError('复用位置不符')
            clips.append(item);cursor=r['end'];continue
        if not b.exists():
            with b.open('x',encoding='utf8') as w:w.write(r['text']+'\n')
        if b.read_text().strip()!=r['text'].strip():raise ValueError('片段变化')
        child=base/('recover-'+k);print('batch',k,act,flush=True)
        receipt=perform(b,child,factory,template=plan['template'],cap=cap)
        for j,part in enumerate(receipt['parts'],1):
            fix=part.copy();fix.update(name=k+'-'+str(j),start=cursor,end=cursor+len(norm(part['text'])),
                 audio=str((child/part['audio']).relative_to(base)),manifest=str((child/part['manifest']).relative_to(base)))
            cursor=fix['end'];clips.append(fix)
        if cursor!=r['end']:raise ValueError('补录位置不符')
    if sha(script)!=plan['input_sha256']:raise ValueError('恢复期间原稿变动')
    text=Path(script).read_text('utf-8-sig')
    if ''.join(norm(x['text']) for x in clips)!=norm(text):raise ValueError('漏句')
    out=dict(input_sha256=plan['input_sha256'],normalized=hashlib.sha256(text.encode()).hexdigest(),parts=clips,template=plan['template'],recovered=sorted(reviewed),skipped_incomplete_sha256=sorted(archived))
    save(base/'voice.json',out);print('ok',len(clips),sum(x['ms'] for x in clips),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('script','base','factory'):p.add_argument('--'+k,required=True)
    p.add_argument('--reviewed',nargs='+',required=True);p.add_argument('--apply',action='store_true')
    p.add_argument('--cap',type=int,default=175)
    p.add_argument('--archived',nargs='*',default=[])
    resume(**vars(p.parse_args()))
