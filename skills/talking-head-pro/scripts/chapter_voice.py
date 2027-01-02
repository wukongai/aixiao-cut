"""Checkpointed, local Audio Factory batches. The manuscript is never rewritten."""
import argparse,sys,re,subprocess as sp,time,hashlib,json,os
from pathlib import Path
from source import sha,probe,save,read
from director import norm
def interrupted(log):
    """Allow only the observed local worker shutdown during decoding. Fail closed otherwise."""
    try:status=json.loads(log[log.rindex('{\n  "ok": false,'):])
    except (ValueError,TypeError):return False
    err=status.get('error')
    if status.get('ok') is not False or not isinstance(err,str):return False
    if not err.startswith('indextts2-local 合成失败:\ncommand: uv run --project ') or 'synth_indextts_longform.py' not in err:return False
    if '\nstdout:' not in err or not err.endswith('\nstderr:\n') or err.count('stderr:')!=1:return False
    content=err.split('\nstdout:',1)[1].split('\nstderr:',1)[0].rstrip()
    if re.search(r'4015|returncode|Traceback|Error:|EADDRINUSE|No space|ENOSPC|in use|disk full|out of memory|permission denied|port conflict|磁盘|占用|空间不足|权限|参数错误|配置失败',log,re.I):return False
    if 'starting inference' not in content:return False
    tail=content[content.rfind('torch.Size('):]
    return bool(re.fullmatch(r"torch.Size\(\[1, \d+\]\)\s*(?:Use the specified emotion vector\s*0%\| *\| 0/25 \[00:00<\?, \?it/s\])?/[^\n]+/multiprocessing/resource_tracker.py:\d+: UserWarning: resource_tracker: There appear to be \d+ leaked semaphore objects to clean up at shutdown\s+warnings.warn\('resource_tracker: There appear to be %d '",tail))

BATCH_CHARS=198
def signed_audio(root,item,template,expected=None):
    """Validate a normal or recovered take, using its original source and factory identity."""
    if item.get('rc')!=0 or item.get('provider')!='indextts2-local':raise ValueError('工厂退出异常或提供方不符')
    if expected and any(item.get(k)!=expected[k] for k in ('name','text','start','end')):raise ValueError('分段不一致')
    root=Path(root).resolve(strict=True)
    f=(root/item['audio']).resolve(strict=True);m=(root/item['manifest']).resolve(strict=True)
    if not f.is_relative_to(root) or not m.is_relative_to(root):raise ValueError('声音回执越界')
    if expected and (f!=root/(expected['name']+'.mp3') or m!=root/expected['name']/'factory-manifest.json'):raise ValueError('分段文件身份错误')
    info=read(m);src=f.with_suffix('.txt')
    if info.get('provider')!=item['provider'] or info.get('template_id')!=template:raise ValueError('工厂清单与音色不符')
    if Path(info.get('output','')).resolve()!=f or Path(info.get('source_brief','')).resolve()!=src or src.is_symlink() or src.read_text().strip()!=item['text'].strip():raise ValueError('工厂清单与口播不符')
    if item.get('plan_hash') and sha(m.parent/'reading-plan.json')!=item['plan_hash']:raise ValueError('朗读导演单变化')
    if f.stat().st_size<10240 or sha(f)!=item['sha256'] or item['ms']!=probe(f)['ms']:raise ValueError('声音缓存变化')
    return f

def partition(text,cap=BATCH_CHARS):
    if not 1<=cap<=4000:raise ValueError('分段参数超界')
    pieces=[]
    for p in text.strip().splitlines():
        if not norm(p):continue
        if len(norm(p))<=cap:pieces.append(p);continue
        for s in re.findall(r'[^。？！!?]+[。？！!?]*',p):
            pieces.extend([s[j:j+cap] for j in range(0,len(s),cap)])
    groups=[]
    for s in pieces:
        if groups and len(norm(groups[-1]+s))<=cap:groups[-1]+='\n\n'+s
        else:groups.append(s)
    if not groups or norm(''.join(groups))!=norm(text):raise ValueError('文本覆盖不完整')
    return groups

def perform(script,out,factory,template='aixiao-light-v1',cap=BATCH_CHARS,plan_only=False):
    if template not in ('aixiao-light-v1','aixiao-healing-v1'):raise ValueError('仅限已配置的本地单人音色')
    out=Path(out).resolve(); out.mkdir(parents=True,exist_ok=True)
    lock=out/'parts.json';rows=[];i=0
    for n,t in enumerate(partition(Path(script).read_text('utf-8-sig'),cap),1):
        b='b%03d'%n;j=i+len(norm(t));rows.append(dict(name=b,text=t,start=i,end=j));i=j
    plan=dict(input_sha256=sha(script),template=template,parts=rows)
    if lock.exists():
        if read(lock)!=plan:raise ValueError('原稿、切分或音色改变，请换工作目录')
    else:save(lock,plan)
    if plan_only:return plan
    if sys.platform=='darwin' and not any(k in os.environ for k in ('PYTORCH_MPS_LOW_WATERMARK_RATIO','PYTORCH_MPS_HIGH_WATERMARK_RATIO')):
        os.environ.setdefault('PYTORCH_MPS_LOW_WATERMARK_RATIO','0.62')
        os.environ.setdefault('PYTORCH_MPS_HIGH_WATERMARK_RATIO','1.0')
    clips=[]; failures=[]
    for row in rows:
        b=row['name'];src=out/(b+'.txt');dst=out/(b+'.mp3');ok=out/(b+'.ok.json')
        if ok.exists():
            item=read(ok);signed_audio(out,item,template,row)
            clips.append(item);continue
        if not src.exists():
            with src.open('x',encoding='utf8') as w:w.write(row['text']+'\n')
        if src.read_text().strip()!=row['text'].strip():raise ValueError('分段输入被改动')
        log=out/(b+'.log')
        if log.exists() or dst.exists() or (out/b).exists():raise RuntimeError(b+' 有未验收产物，请先核查工厂日志与进程')
        print(time.strftime('%T'),b,len(rows),row['end']-row['start'],flush=True)
        with log.open('xb') as w:
            rc=sp.run([sys.executable,'-B',str(factory),'--brief',str(src),'--template',template,'--output',str(dst),'--json'],stdout=w,stderr=sp.STDOUT).returncode
        man=out/b/'factory-manifest.json'; info=read(man) if man.exists() else {}
        if not dst.exists() or dst.stat().st_size<10240:
            details=log.read_text(errors='replace')
            if not rc or not info or not interrupted(details):raise RuntimeError(b+' 请查日志和 seg 数')
            failures.append(b)
            if len(failures)>1:raise RuntimeError('连续异常，保留进度')
            continue
        if rc!=0:raise RuntimeError(b+' 工厂异常退出，残留音频不能签收')
        if info.get('template_id')!=template or info.get('provider')!='indextts2-local':raise ValueError('音色或提供方不匹配')
        m=probe(dst);sp.run(['ffmpeg','-v','error','-xerror','-i',str(dst),'-f','null','-'],check=True)
        if 'audio' not in m['streams'] or m['ms']<=0:raise ValueError('音频损坏')
        item=dict(**row,**m,audio=dst.name,rc=rc,manifest=str(man.relative_to(out)),provider=info['provider'],attribution=info.get('source_attribution'))
        rp=man.parent/'reading-plan.json'
        if rp.is_file():item['plan_hash']=sha(rp)
        signed_audio(out,item,template,row)
        save(ok,item);clips.append(item)
        print(time.strftime('%T'),b,'ok',m['ms'],flush=True)
    if failures:raise RuntimeError('需核查 '+str(failures))
    if sha(script)!=plan['input_sha256']:raise ValueError('合成过程中原稿变化')
    result=dict(input_sha256=plan['input_sha256'],normalized=hashlib.sha256(Path(script).read_text('utf-8-sig').encode()).hexdigest(),parts=clips,template=template)
    if not (out/'voice.json').exists():save(out/'voice.json',result)
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('script','factory','out'):ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--cap',type=int,default=BATCH_CHARS);ap.add_argument('--template',default='aixiao-light-v1')
    ap.add_argument('--plan-only',action='store_true')
    perform(**vars(ap.parse_args()))
