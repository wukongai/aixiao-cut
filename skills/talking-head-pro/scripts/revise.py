"""Bounded local revisions. A revision has its own timeline and media, never writes its parent."""
import argparse,copy,re,shutil
from pathlib import Path
from source import sha,read,save,fingerprint
from identity import parse
def selection(d,keys):
    selected=set(keys)
    ids={r['id'] for r in d['shots']}
    if not selected or not selected<=ids:raise ValueError('请指明存在的句子')
    return selected
def optimise(d,data):
    from budget import prepare
    out={};probe=copy.deepcopy(d)
    prepare(probe)
    for c in data['risks']:
        if c.get('repair')!='shorten_motion':continue
        r=next(r for r in d['shots'] if r['id']==c['cue'])
        q=r['reading'];gain=q['motion']-round(q['motion']*q['pace']/1.48)
        from budget import readback
        j=d['shots'].index(r)
        if probe['shots'][j].get('lend',0)>r.get('lend',0) and not probe['shots'][j]['reading']['short']:
            out[r['id']]={}
            continue
        if not q.get('hold_cue') and j+1<len(d['shots']) and readback(r,d['shots'][j+1]):
            out[r['id']]={}
            continue
        if q['available']+gain<=0:continue
        if gain>=65 and q['pace']<1.45 and not d.get('preferences',{}).get('pace'):
            out[r['id']]={'pace':1.48}
    return out
def refresh_actions(out,d):
    from visual import plan
    source=read(out/'decisions.json')
    if fingerprint(source)!=read(out/'receipt.json')['decision_sha256'] or source['script_hash']!=d['input']:raise ValueError('上游稿件或导演单改变')
    chars=read(out/'timed/alignment.json')['chars']
    voice=out/'timed/voice.wav'
    if sha(voice)!=d['voice_sha'] or len(chars)!=source['spoken']+1:raise ValueError('对齐记录与原声不符')
    assist=read(out/'semantics.json')['assist'] if (out/'semantics.json').exists() else {}
    from meaning import overlay
    ideas=plan(source['beats'],d['method'],overlay(out,source,assist))
    if [x['cue'] for x in ideas]!=[r['id'] for r in d['shots']]:raise ValueError('语义边界变化，需要新工程')
    changed={}
    for g,r in zip(ideas,d['shots']):
        if r['graphic']=='keyline' and r.get('guide',{}).get('action')=='重点卡':
            from factory_sync import focus_phrase
            from director import norm
            key=focus_phrase(r,r['guide'])
            if key and [key]!=r['words']:
                at=norm(r['text']).index(norm(key))
                r['words']=[key];r['show']=[chars[at+r['offset']]]
                r['layer_hash']=fingerprint([r['layer_hash'],key])
                changed[r['id']]={}
            continue
        if r['graphic'] not in ('kinetic','card'):continue
        if not g['events'] or g.get('hold'):
            if r['intent'].get('events'):raise ValueError('原动作存疑，重新规划 '+r['id'])
            continue
        for e in g['events']:
            for k,f in [('begin_ms','at'),('reveal_ms','reveal')]:
                if not 0<=e[f]<r['end']-r['offset']:raise ValueError('动作超出口播')
                e[k]=chars[r['offset']+e[f]]
        if g['events']==r['intent']['events'] and g['handoff']==r['intent'].get('handoff'):continue
        r['intent'].update(g);r['words']=[x['label'] for x in g['events']]
        r['show']=[x['reveal_ms'] for x in g['events']]
        if r['graphic']=='kinetic':r['figure']['items']=r['words']
        r['layer_hash']=fingerprint([r['layer_hash'],r['intent']])
        changed[r['id']]={}
    return changed

def revision(project,path,changes,auto=False,protected=(),base=None,refresh=False):
    from chapter_render import render,mux
    from verify_media import report
    from rhythm import finish
    root=Path(project).resolve();out=root/'output';path=Path(path).resolve()
    if path.exists():raise ValueError('修订目录已存在')
    if not path.is_relative_to(root/'revisions'):raise ValueError('只能在工程的 revisions 内另存')
    original=out/'timed/timeline.json';prior=read(out/'renders.json')
    if sha(original)!=prior['job'] or sha(out/'film.mp4')!=read(out/'film.receipt.json')['sha256']:raise ValueError('原时间轴或母片变化')
    job=original
    if base:
        if not re.fullmatch('[A-Za-z0-9一-鿿_-]+',base):raise ValueError('旧版本名称无效')
        parent=root/'revisions'/base;job=parent/'timeline.json';prev=read(parent/'revision.json')
        if sha(job)!=prev['job'] or prev['original']!=sha(original) or sha(parent/'film.mp4')!=prev['film']:raise ValueError('上次版本已变化')
        reuse=parent/'pieces'
    else:
        found=[p.parent for p in (root/'work').glob('*/chapters.json') if read(p)['job']==prior['job']]
        if len(found)!=1:raise ValueError('无法定位唯一渲染目录')
        reuse=found[0]
    prev=read(job);d=copy.deepcopy(prev)
    if refresh:changes=refresh_actions(out,d)
    selected=selection(d,changes)
    stable={*protected}
    if stable&selected:raise ValueError('修改涉及已确认段')
    for r in d['shots']:
        if r['id'] in selected:
            values=changes[r['id']]
            if {'fx','stock'}&set(values):raise ValueError('整片声场和空镜目标请另开项目套用')
            r['local_pref']={**r.get('local_pref',{}),**values}
    finish(d)
    if d['captions']!=prev['captions'] or d['voice_sha']!=prev['voice_sha']:raise ValueError('原声或字幕发生变化')
    orig=read(reuse/'chapters.json')
    def stamp(x,r):return fingerprint([r,[s for s in x['stage']['spans'] if s['cue']==r['id']]])
    touched={r['id'] for r,p in zip(d['shots'],prev['shots']) if stamp(d,r)!=stamp(prev,p)}
    # Carry changes only along rendered edges, not all narrative references.
    for r in d['shots']:
        parent=r.get('intent',{}).get('handoff') if r.get('graphic')=='kinetic' else None
        if parent in touched or any(s.get('art_row') is not None and d['shots'][s['art_row']]['id'] in touched for s in d['stage']['spans'] if s['cue']==r['id']):
            touched.add(r['id'])
    if touched&stable:raise ValueError('返修牵连已确认段，暂停')
    if len(orig['chapters'])!=len(d['shots']) or orig['job']!=sha(job):raise ValueError('旧分片必须完整对应原时间轴')
    locked={i:x for i,(x,r) in enumerate(zip(orig['chapters'],d['shots']),1) if r['id'] not in touched}
    if any(not (reuse/('chapter-%03d.json'%i)).is_file() for i in locked):raise ValueError('缺少复用凭据')
    if not touched:raise ValueError('偏好没有发生变化')
    path.mkdir(parents=True);job=path/'timeline.json';save(job,d)
    pieces=path/'pieces';media=read(out/'media.json');index=root/'assets'/media['index']
    binary=next(iter((root/'work').glob('skin-*.dylib')),None)
    driver=out/'timed' if d.get('recording') else root/'work/visemes'
    if not (driver/'binding.json').exists():raise ValueError('需保留原表演工程')
    render(job,index,driver,binary,pieces,2,prior['preview'],reuse=reuse,locked=locked)
    revised=read(pieces/'chapters.json')
    kept=[];changed=[]
    for a,b,r in zip(orig['chapters'],revised['chapters'],d['shots']):
        if a['binding']==b['binding'] and a['sha256']==b['sha256']:kept.append(r['id'])
        else:changed.append(r['id'])
    if (stable|{d['shots'][i-1]['id'] for i in locked})&set(changed):raise ValueError('锁定镜头摘要变化，拒绝交付')
    movie=path/'film.mp4'
    mux(job,pieces,out/'mix',movie)
    result=report(root,path/'quality.json',film=movie,job=job,renders=pieces/'chapters.json')
    record=dict(automatic=auto,original=prior['job'],base=base,job=sha(job),requested=sorted(changes),
        unchanged=kept,rebuilt=changed,film=sha(movie),voice=d['voice_sha'],mix=sha(out/'mix/master.wav'),
        captions=fingerprint(d['captions']),review=result['status'],rollback=base or 'output')
    if (out/'factory/sync.json').exists():
        from factory_sync import project_back
        project_back(root,None,path)
    save(path/'revision.json',record);return record
def main():
    p=argparse.ArgumentParser();p.add_argument('project');p.add_argument('--version');p.add_argument('--base')
    p.add_argument('--cue',action='append');p.add_argument('--note');p.add_argument('--auto',action='store_true')
    p.add_argument('--refresh-actions',action='store_true',help='用当前动作模块复核原工程，锁定音轨、字幕和分镜边界')
    p.add_argument('--lock',action='append',default=[]);p.add_argument('--restore')
    o=p.parse_args();root=Path(o.project).resolve()
    if o.restore:
        if not re.fullmatch('[A-Za-z0-9一-鿿_-]+',o.restore):raise ValueError('版本名无效')
        dest=root/'output' if o.restore=='output' else root/'revisions'/o.restore
        if sha(dest/'film.mp4')!=read(dest/'film.receipt.json')['sha256']:raise ValueError('版本损坏')
        if not o.version or not re.fullmatch('[A-Za-z0-9一-鿿_-]+',o.version):raise ValueError('另存版本名无效')
        path=root/'revisions'/o.version;path.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(dest/'film.mp4',path/'film.mp4')
        save(path/'restore.json',dict(reverted_to=o.restore,film=sha(path/'film.mp4')))
        return
    if not o.version or not re.fullmatch('[A-Za-z0-9一-鿿_-]+',o.version):raise ValueError('版本名无效')
    d=read(root/'output/timed/timeline.json')
    if o.refresh_actions:
        if o.note or o.auto or o.cue:raise ValueError('动作复核和风格修订请分版本进行')
        changes={}
    elif o.auto:
        q=read(root/'review/quality.json')
        if q['movie']!=sha(root/'output/film.mp4') or q['timeline']!=sha(root/'output/timed/timeline.json'):raise ValueError('审片对象不符')
        changes=optimise(d,q)
        if not changes:return
    else:
        if not o.note:raise ValueError('需要一句修改请求')
        keys=o.cue or []
        if not keys:
            target=re.search('[「“](.+?)[」”]',o.note)
            keys=[r['id'] for r in d['shots'] if target and target[1] in r['text']]
            if len(keys)!=1:raise ValueError('句子匹配不唯一')
        changes={k:parse(re.sub('[「“].+?[」”]','',o.note)) for k in keys}
    revision(root,root/'revisions'/o.version,changes,o.auto,o.lock,o.base,o.refresh_actions)
if __name__=='__main__':main()
