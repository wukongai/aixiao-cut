"""Compile the editorial layers without calling a renderer or authorizing downloads."""
import argparse, re, json, sys, copy
from pathlib import Path
from source import read,save,ingest,edit,stamp,fingerprint
from narrative import segment,LANG,shots
from materials import requests,resolve
from scenes import state_graph
from extract import derive
BASE=Path(__file__).resolve().parents[1]
STYLES={p.stem:read(p) for p in sorted((BASE/'templates').glob('*.yaml'))}
def style_id(s):
    ids=[k for k,v in STYLES.items() if s==k or any(a in s for a in [v['display_name'],*v['aliases']])]
    if len(ids)!=1:raise ValueError('风格未匹配或重复指定')
    return ids[0]
def pref(x):
    if set(x)-{'family','accent','pip','quiet'} or x.get('family','business') not in STYLES:raise ValueError('个人风格只允许风格、色值、人窗位置和静音效偏好')
    if 'accent'in x and not re.fullmatch('#[0-9a-fA-F]{6}',x['accent']):raise ValueError('非法颜色')
    if 'pip'in x and x['pip'] not in ['左上','右上','左下','右下']:raise ValueError('人窗位置无效')
    if 'quiet'in x and type(x['quiet'])!=bool:raise ValueError('静音效必须为布尔')
    return x
def apply_note(d,lines,n):
    hit=re.search(r'[“「](.+?)[”」]',n)
    ids=[r['id'] for r in lines if (hit and hit[1] in r['text']) or (not hit and re.search(r'(?<![A-Za-z0-9_-])'+re.escape(r['id'])+r'(?![A-Za-z0-9_-])',n))]
    if len(ids)!=1:raise ValueError('修改位置不唯一，请给句号 ID 或唯一引文')
    target=ids[0]
    if '恢复' in n:
        d.setdefault('overrides',{}).pop(target,None);return
    c=d.setdefault('overrides',{}).setdefault(target,{})
    if '墨绿' in n:c['accent']='#16856C'
    elif '浅白' in n:c['family']='knowledge'
    elif '带货' in n:c['family']='commerce'
    elif '商业' in n:c['family']='business'
    elif '去掉音效' in n:c['quiet']=True
    elif '全屏' in n:c['camera']='face'
    elif '标题' in n and re.search(r'改[为成]\s*([^，。]+)',n):c['title']=re.search(r'改[为成]\s*([^，。]+)',n)[1].strip()
    else:raise ValueError('未能安全解析修改。按说明用结构化改动或核对用户意图')
def arrange(edl,story,states,bound,direct,profile):
    tracks=[];issues=[];overrides=direct.get('overrides',{})
    if set(overrides)-{c['id'] for c in story['beats']}:raise ValueError('局部指令对象不存在')
    for i,(c,v) in enumerate(zip(story['beats'],states)):
        k=c['id'];r=c['rule'];local=overrides.get(k,{})
        p=pref({**profile,**{q:w for q,w in local.items() if q not in ('title','camera')}})
        st=copy.deepcopy(STYLES[p.get('family','business')])
        if 'accent' in profile:st['palette']['accent']=profile['accent']
        if 'pip' in p:st['pip']=p['pip']
        fam=st['family'];asset=bound.get(k)
        if v['after']['kind']!='title':cam={'knowledge':'lesson','business':'exhibit','commerce':'compare'}[fam]
        elif asset:cam='cutaway' if fam=='commerce' or r=='CHAIN' else 'document'
        else:cam='face'
        if asset and v['after']['kind']!='title':
            if fam=='commerce' or r=='DOC':cam='document'
            issues.append([k,'同句两种主画面，需核对主次或拆句'])
        if r=='TYPE' and c.get('info')=='behind':
            issues.append([k,'缺独立人物蒙版，已改侧字，背字未验收'])
        if c.get('info')=='external':
            if asset or r!='TYPE' or c['claim'] not in ('illustration','hypothesis') or v['after']['kind']!='title' or not c.get('brief'):
                raise ValueError('独立动画须为专用示意镜头，附任务说明，不能代替证据或实拍')
            cam={'knowledge':'lesson','business':'exhibit','commerce':'compare'}[fam]
            issues.append([k,'待配独立动画'])
        if c['alignment'].startswith('比例'):issues.append([k,c['alignment']])
        if c['end']-c['trigger']<620 and cam!='face':issues.append([k,'重音后读图时间不足'])
        if c['claim']=='speech' and not v['after']['hypothesis'] and v['op'] in ('metric','subtract','add','open','replace'):issues.append([k,'数值来自口述，核对原文与口径'])
        if c['inferred']:issues.append([k,'机器初判，需核对语义'])
        cam=local.get('camera',cam)
        if cam not in ['face','lesson','exhibit','compare','document','cutaway']:raise ValueError('未知机位')
        if cam in ('document','cutaway') and not asset:raise ValueError('机位需要可用素材')
        title=local.get('title',c['title'])
        if not isinstance(title,str) or not title.strip():raise ValueError('画面标题无效')
        level=st['audio']['bed_db']- (5 if r in ('DOC','END','RECALL') else 0)
        cue=None if p.get('quiet') or r not in st['audio']['events'] else c['trigger']
        if r=='END':level-=5
        layers={'voice':[edl['lines'][i]['src'],[c['start'],c['end']]],'subtitle':c['text'],
             'host':{'camera':cam,'pip':st['pip'],'zoom':1.12 if r in ('HOOK','BREAK') else 1.0,'gestures':'source_only'},
             'graphic':{'title':title,'palette':st['palette'],'accent_after':local.get('accent'),'action':c['action'],'rule':r,'trigger':c['trigger'],
                        'state':v['version'],'scale':v['scale'],'focus':v['focus'],'family':fam,'previous':fingerprint(v['before']),
                        'caption':c.get('source','') or ('假设推演' if v['after']['hypothesis'] else '示意' if c['claim']=='illustration' else '')},
             'evidence':asset if cam in ('document','cutaway') else None,
             'music':{'level_db':level,'mode':st['rhythm']},'fx':cue}
        if c.get('info')=='external':
            if cam=='face':raise ValueError('独立动画需要讲解区')
            layers['graphic']['external']=c['brief']
        if r=='TYPE' and c.get('info')=='behind':
            if cam!='face':raise ValueError('背字需要全屏人物')
            layers['graphic']['behind']=True
        tracks.append(dict(id=k,sentence=c['sentence'],start=c['start'],end=c['end'],layers=layers))
    return tracks,issues
def compile_plan(raw,d,library=None,profile=None):
    d=copy.deepcopy(d)
    if set(d)-{'edits','cues','question','questions','overrides','dedupe','transcript_id'}:raise ValueError('未知顶层指令，检查输入')
    current=fingerprint([[r['id'],r['text'],r['start'],r['end']] for r in raw['lines']])
    if d.get('transcript_id') and d['transcript_id']!=current:raise ValueError('时间表或原句已变，请按新稿重新绑定镜头')
    d['transcript_id']=current
    edl=edit(raw,d)
    automatic=derive(edl['lines']) if not d.get('cues') else {}
    visual,expanded=shots(edl,{**d,'cues':automatic or d.get('cues',{})})
    story=segment(visual,expanded)
    for b in story['beats']:
        if b['id'] in automatic:b['inferred']=True
    states,review=state_graph(story['beats'])
    task=requests(story['beats']);bound,pending=resolve(task,library)
    tracks,checks=arrange(visual,story,states,bound,expanded,profile or {})
    gaps=edl['review']+review+checks+[[x['request']['id'],'缺素材或缺证据，未入片'] for x in pending]
    return dict(raw=raw,direction=d,profile=profile or {},edit=edl,story=story,states=states,requests=task,bindings=bound,pending=pending,
                tracks=tracks,review={'issues':gaps,'state':'待核对' if gaps else '可试渲，待人工审片','published':False})
def change(a,b):
    changes={}
    for stage in ('edit','story','states','requests','bindings','pending','tracks','review'):
        if a[stage]!=b[stage]:changes[stage]=True
    def flat(doc):
        return {(t['id'],key):fingerprint(v) for t in doc['tracks'] for key,v in t['layers'].items()}
    x,y=flat(a),flat(b)
    return {'stages':list(changes),'changed':sorted([list(k) for k in x.keys()|y.keys() if x.get(k)!=y.get(k)]),
            'unchangedVoiceMap':a['edit']['keep']==b['edit']['keep'],'sameSource':a['raw']==b['raw']}
def dump(plan,out,prior=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    from propose import propose
    save(out/'suggestions.json',propose(plan['edit']['lines']))
    for k,x in plan.items():save(out/(k+'.json'),x)
    hashes={k:fingerprint(x) for k,x in plan.items()}
    save(out/'manifest.json',dict(version=1,hashes=hashes))
    if prior:save(out/'diff.json',change(prior,plan))
    subs=[];rows=['# 逐句制作清单','','时间按精剪后计算。* 表示待核对。','', '|原句与成片时间|说明意图|画面与触发|素材|声音|','|---|---|---|---|---|']
    for i,(c,t) in enumerate(zip(plan['story']['beats'],plan['tracks']),1):
        l=t['layers'];g=l['graphic'];mark='*' if any(k==c['id'] for k,msg in plan['review']['issues']) else ''
        # Captions and audio follow the physical cut, independently of the visual shot count.
        src=l['evidence'];file=src['file'] if src else '缺资料' if any(x['request']['id']==t['id'] for x in plan['pending']) else '原片或绘图'
        rows.append('|'+ '|'.join(str(q).replace('|','／').replace('\n',' ') for q in [f"{c['id']}{mark} {stamp(t['start'])} {c['text']}",c['purpose'],f"{l['host']['camera']} · {g['title']} · {stamp(g['trigger'])} {c['action']}",file,l['music']['mode']])+'|')
    rows.extend(['','## 复核项','']+['- '+k+' '+m for k,m in plan['review']['issues']])
    for i,c in enumerate(plan['edit']['lines'],1):
        subs.append(f"{i}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n")
    (out/'captions.srt').write_text('\n'.join(subs),encoding='utf-8')
    (out/'plan.md').write_text('\n'.join(rows),encoding='utf-8')
def load_job(root):
    root=Path(root);m=read(root/'manifest.json')
    if m['version']!=1:raise ValueError('工程版本不匹配')
    result={}
    for k,h in m['hashes'].items():
        if not k.isalpha():raise ValueError('无效分层文件名')
        result[k]=read(root/(k+'.json'))
        if fingerprint(result[k])!=h:raise ValueError('分层文件已被修改，需重编 '+k)
    return result
def main():
    p=argparse.ArgumentParser()
    for k in ['lines','media','model','direction','library','profile','style','note','prior','save-style','accent']:p.add_argument('--'+k)
    p.add_argument('--out',required=True)
    a=p.parse_args();prev=load_job(a.prior) if a.prior else None
    if prev and (a.lines or a.media or a.model):raise ValueError('换原片需新工程，以免沿用旧稿')
    raw=prev['raw'] if prev else ingest(a.lines,a.media,a.model)
    d=read(a.direction) if a.direction else copy.deepcopy(prev['direction']) if prev else {}
    if a.note:
        keys=[{'id':v['id'],'text':''} for c in d.get('cues',{}).values() for v in c.get('shots',[]) if 'id'in v]
        apply_note(d,raw['lines']+keys,a.note)
    opt=pref(read(a.profile) if a.profile else dict(prev['profile']) if prev else {})
    if a.style:opt['family']=style_id(a.style)
    if a.accent:opt['accent']=a.accent
    pref(opt)
    if prev and prev['bindings'] and not a.library:raise ValueError('续改含素材工程需原素材目录清单')
    plan=compile_plan(raw,d,a.library,opt);dump(plan,a.out,prev)
    if a.save_style:save(a.save_style,{'family':opt.get('family','business'),**opt})
    print(json.dumps({'skill':'talking-head-pro','lines':len(plan['tracks']),'pending':len(plan['pending']),'review':len(plan['review']['issues']),'out':a.out},ensure_ascii=False))
if __name__=='__main__':
    if len(sys.argv)==1:
        obj=json.load(sys.stdin)
        print(json.dumps(compile_plan(obj,{}),ensure_ascii=False))
    else:main()
