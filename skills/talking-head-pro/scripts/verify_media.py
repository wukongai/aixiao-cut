"""Decode the actual delivery. Measurements flag review, never grant editorial sign-off."""
import argparse,base64,bisect,collections,math
from pathlib import Path
import cv2,numpy as np
from production import CARD,STORY,MULTI
from identity import layout,options
from safearea import shapes
from source import read,save,sha,fingerprint
from staging import Playback

LIMIT={MULTI:(2.65,4.8,.010),CARD:(6.5,12,.004),STORY:(8,14,.003)}
def grid(img,w,h):
    return cv2.cvtColor(cv2.resize(img,(w,h),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
def stamp(image):
    return base64.b64encode(grid(image,24,16).tobytes()).decode('ascii')
def ranges(values,minimum):
    start=None
    for i,on in enumerate(list(values)+[False]):
        if on and start is None:start=i
        if not on and start is not None:
            if i-start>=minimum:yield start,i
            start=None
def region(s,g,port):
    if s['layout'] in ('glass','plate'):return (.06,.48,.84,.68) if port else (.15,.46,.85,.66)
    if s['layout']=='window':return (.15,.20,.83,.64)
    if s['mode'] in ('full','off'):return (.12,.11,.87,.665 if port else .74)
    if port:return (.06,.42,.84,.665) if s['side']=='upper' else (.06,.11,.84,.36)
    return (.33,.12,.94,.72) if s['side']=='left' else (.06,.12,.67,.72)
def crop(a,box):
    h,w=a.shape[:2];x,y,b,c=box
    return a[round(y*h):round(c*h),round(x*w):round(b*w)]
def intersection(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def slot_samples(frame,box,n):
    """Read inside list cells, excluding the connector, animated outline, captions and presenter."""
    from parallel_items import slot_box
    x,y,w,h=box
    for j in range(n):
        u,v,a,b=slot_box(dict(slot=j,count=n))
        rect=frame[round(y+h*(v-.37*b)):round(y+h*(v+.37*b)),round(x+w*(u-.44*a)):round(x+w*(u+.44*a))]
        grey=cv2.cvtColor(rect,cv2.COLOR_BGR2GRAY)
        yield j,float(grey.std())>18 and float(np.mean(np.abs(grey.astype('float32')-float(grey[0,0]))>48))>.012

def slot_transition(samples,reveal):
    # No credit for text preprinted before the word, or a decorative moving border.
    pre=[on for t,on in samples if reveal-500<=t<reveal]
    post=[on for t,on in samples if reveal<=t<reveal+520]
    return bool(pre and not any(pre) and len(post)>=2 and sum(post)>=2)
def audit(root,film=None,job=None,renders=None):
    root=Path(root);master=root/'output'
    film=Path(film or master/'film.mp4');job=Path(job or master/'timed/timeline.json')
    d=read(job);plan=read(renders or master/'renders.json');media=read(master/'media.json')
    if sha(job)!=plan['job']:raise ValueError('核对的版本与时间轴不一致')
    frames=d['frames'];kind=d.get('method',d.get('production',{}).get('kind',MULTI))
    port=d.get('vertical');clock=Playback(d);rows=d['shots'];checks=[];effects=collections.Counter()
    recipe={f:np.frombuffer(base64.b64decode(b),dtype=np.uint8).reshape(16,24) for x in plan['chapters'] for f,b in x.get('pictures',[])}
    movie=cv2.VideoCapture(str(film));cv2.setNumThreads(1)
    if not movie.isOpened() or abs(movie.get(5)-25)>.01:raise ValueError('需要已完成的 25fps 输出')
    w,h=(int(movie.get(z)) for z in (3,4))
    if (w,h)!=((1080,1920) if port else (1920,1080)):raise ValueError('成片尺寸错误')
    still,comp,threshold=LIMIT[kind]
    def flag(code,i,end,layer,reason,severity='review',fix=None):
        i=max(0,int(i));end=min(frames,max(i+1,int(end)))
        checks.append(dict(issue=code,cue=clock.at(min(frames-1,i))['cue'],start=round(i/25,3),end=round(end/25,3),layer=layer,reason=reason,severity=severity,repair=fix))
    captions=[c['start'] for c in d['captions']]
    prev=anc=prev2=None;layout_since=0;meta=collections.defaultdict(list);changes=[];stable=[];skip=[]
    face_checks=[];matched=collections.Counter();last_face=None;near=[];unseen=set();measured=[];noink=set()
    cells=collections.defaultdict(list);proof=[];reading_log=[]
    cascade=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
    for i in range(frames):
        ok,im=movie.read()
        if not ok:raise ValueError('解码中断于帧 '+str(i))
        s=clock.at(i);r=rows[s['row']];key=s['cue'];g=r['graphic'];t=i*40
        box=region(s,g,port)
        if g=='kinetic' and not s['lead'] and i%2==0:
            e=r['intent']['events'][0]
            if e['operation']=='collect':
                from choreography import panel
                for j,on in slot_samples(im,panel(d,r,s),e['count']):
                    cells[key,j].append((t,on))
        if i in recipe:
            err=float(cv2.absdiff(recipe[i],grid(im,24,16)).mean())
            if err>6:flag('frame_mismatch',i,i+1,'合成','编码画面与渲染记录不一致','block')
            else:matched[key]+=1
        small=grid(im,120 if port else 200,208 if port else 112)
        body=small[:int(len(small)*(.655 if port else .74))]
        reading=r.get('reading') or {}
        exempt=bool(reading and reading['complete']<=t<reading['complete']+reading['required'])
        skip.append(exempt)
        if prev is None:
            anc=body;changes.append(0.);stable.append(False)
        else:
            diff=cv2.absdiff(small,prev);roi=crop(diff,box)
            change=float(np.mean(diff[:len(body)]>24))
            local=float(np.mean(roi>14));changes.append(change)
            stable.append(local<threshold and not exempt)
            if not exempt and local<threshold and np.mean(diff>14)>threshold*2.5:near.append(i)
            if prev2 is not None and changes[-2]>.27 and change>.27 and (cv2.absdiff(small,prev2)>18).mean()<.035:
                flag('flash',i-1,i,'剪点','前后画面相近，中间一帧大面积突变','block')
            elif change>.42 and i not in boundaries and i-1 not in boundaries and i+1 not in boundaries:
                flag('jump',i,i+1,'剪点','镜内大面积突变，复看是否是原片动作或跳切')
            if (cv2.absdiff(cv2.resize(anc,(14,10)),cv2.resize(body,(14,10)))>18).mean()>.19:
                if i-layout_since>=comp*25 and sum(skip[layout_since:i])<(i-layout_since)*.42:
                    flag('static_layout',layout_since,i,'构图','低频构图长期未更新')
                layout_since=i;anc=body
        if i==0:boundaries={a['first'] for a in clock.spans}
        if i%8==0 or i in recipe:
            pref=options(d,r);geo=layout(d,pref)
            sub=d['captions'][max(0,bisect.bisect_right(captions,t)-1)]
            rects=shapes(d,r,sub['text'])
            if i<frames-12:
                for img,sz,x,y in rects:
                    hh,ww=img.shape[:2]
                    actual=im[y:y+hh,x:x+ww]
                    ink=img[:,:,3]>175
                    expected=ink & (img[:,:,0]>170)
                    ratio=float((cv2.cvtColor(actual,cv2.COLOR_BGR2GRAY)[expected]>140).mean()) if expected.any() else 0.
                    if ratio<.72 and sub['start'] not in noink:
                        flag('caption_hidden',i,i+8,'字幕','实片字形对位不足，检查遮挡或错版','block');noink.add(sub['start'])
                    elif expected.any() and ratio>=.72:
                        visible=y+int(np.where(expected)[0].max())+1
                        measured.append((h-visible)/h)
                        if visible>geo['floor'] or x<geo['l'] or x+ww>geo['r'] or y<geo['top']:
                            flag('unsafe',i,i+8,'字幕','实片字幕进入手机操作区','block')
            if i%16==0 and s['mode']!='off' and not cascade.empty():
                thumb=cv2.resize(im,(round(400*w/h),400))
                faces=cascade.detectMultiScale(cv2.cvtColor(thumb,cv2.COLOR_BGR2GRAY),1.15,5,minSize=(23,23))
                face_checks.append((i,s['mode'],bool(len(faces))))
                if len(faces):
                    x0,y0,fw,fh=max(faces,key=lambda f:f[2]);scale=h/400
                    face=(x0*scale,y0*scale,(x0+fw)*scale,(y0+fh)*scale)
                    if last_face and last_face[2]==s['mode'] and i-last_face[0]<=16 and max(last_face[1]/fw,fw/last_face[1])>1.42:
                        flag('host_scale',last_face[0],i+1,'人物','同景别脸部尺寸变化显著')
                    if any(intersection(face,(x,y,x+im0.shape[1],y+im0.shape[0]))>.08*fw*fh*scale**2 for im0,_,x,y in rects):
                        flag('face_overlay',i,i+16,'遮挡','字幕与检测到的脸部区域相交')
                    if s['layout']=='plate' or s['layout']=='glass' and (any(ms is not None and ms<=t for ms in r.get('show',[])) or r.get('carry_item',{}).get('until',0)>t):
                        from alternate import card_box
                        x,y,ww,hh=card_box(d,r,s['layout']=='plate')
                        lower=(face[0]+.22*fw*scale,face[1]+.62*fh*scale,face[2]-.22*fw*scale,face[1]+.87*fh*scale)
                        if intersection(lower,(x,y,x+ww,y+hh))>.012*fw*fh*scale**2:
                            flag('card_face',i,i+16,'遮挡','信息卡与下半脸相交，检查口型是否被挡')
                    last_face=i,int(fw),s['mode']
            roi=crop(small,box)
            meta[key].append((i,cv2.resize(roi,(36,18)).copy(),float(roi.std())))
        prev2,prev=prev,small
    movie.release()
    # A missing face is a review cue, never proof of bad footage. Require a reliable baseline.
    full=[ok for _,mode,ok in face_checks if mode=='full']
    if d.get('recording') and len(full)>=8 and sum(full)>=max(4,.26*len(full)):
        missed=[False]*frames
        for i,mode,ok in face_checks:
            if mode=='full' and not ok:missed[i:min(frames,i+16)]=[True]*min(16,frames-i)
        for a,b in ranges(missed,80):
            flag('host_missing',a,b,'遮挡','原计划人物主讲，连续多次未定位到脸。核对前景遮挡、离画或侧脸')
    if frames-layout_since>=comp*25:flag('static_layout',layout_since,frames,'构图','末段长时间无构图变化')
    for a,b in ranges(stable,round(still*25)):
        tiny=sum(a<=i<b for i in near)>.18*(b-a)
        flag('decoration_only' if tiny else 'still',a,b,'动画','边缘有动静，主体未推进' if tiny else '主体变化率低，复看停顿、讲述或读图是否必要')
    if not recipe:flag('unbound',0,frames,'来源','缺少逐段画面校验，旧片仅可诊断','block')
    duplicates=collections.defaultdict(list);items={a['id']:a for a in media['items']};history=[]
    for j,r in enumerate(rows):
        key=r['id'];g=r['graphic'];spans=[a for a in clock.spans if a['row']==j]
        a=spans[0]['first'];b=spans[-1]['end'];q=r.get('reading')
        if q:
            until=(b-(12 if b==frames else 0))*40
            if q.get('hold_cue') and j+1<len(rows) and rows[j+1]['id']==q['hold_cue']:
                follow=[s for s in clock.spans if s['row']==j+1]
                if follow and matched[q['hold_cue']] and all(s.get('art_row')==j and not s['lead'] for s in follow):
                    until=max(until,min(q['hold_until'],follow[-1]['end']*40,frames*40-480))
            if r.get('read_through') and j+1<len(rows) and rows[j+1].get('carry_item',{}).get('cue')==key and matched[rows[j+1]['id']]:
                until=max(until,min(frames*40-480,r['read_through']))
            if q.get('retained_by'):
                from parallel_items import persistent
                slot=r['intent']['events'][-1]['slot']
                for k,carry in enumerate(q['retained_by'],j+1):
                    if k>=len(rows) or rows[k]['id']!=carry or not matched[carry] or not persistent(rows[k-1],rows[k]):break
                    continuation=cells[carry,slot]
                    if not continuation or continuation[0][0]>until+80:break
                    for t,on in continuation:
                        if not on or t>until+80:break
                        until=max(until,min(frames*40-480,t+40))
                    if until<continuation[-1][0]:break
            remain=until-q['complete']
            reading_log.append(dict(cue=key,complete=q['complete'],until=until,available=max(0,remain),required=q['required']))
            if remain<q['required']:
                fix='shorten_motion' if g in ('card','kinetic','share','trend','balance') and q['pace']<1.48 else None
                flag('reading',max(a,min(b-1,q['reveal']//40)),b,'时间',f"完整可见后 {max(0,remain)} ms，建议 {q['required']} ms",'review',fix)
        samples=meta[key];anti=0.
        if samples:
            anti=max(float((cv2.absdiff(samples[0][1],z[1])>18).mean()) for z in samples)
        observed=any(not x['lead'] and x['layout'] not in ('lesson','memoir','center','close') for x in spans)
        motion=anti>=.025
        if g=='kinetic' and r['intent']['events'][0]['operation']=='collect':
            additions=[e for e in r['intent']['events'] if not e.get('revisit')]
            if additions:
                motion=True
                for e in additions:
                    seen=slot_transition(cells[key,e['slot']],e['reveal_ms'])
                    motion=motion and seen
                    proof.append(dict(cue=key,slot=e['slot'],reveal=e['reveal_ms'],appeared=seen))
        if g=='kinetic' and (not motion or not matched[key]):
            flag('motion_missing',a,b,'动画','主动作区域缺少可辨变化或画面证据','block');observed=False
        if g=='card':
            if not any(t is not None and t+150<b*40 for t in r['show']) or not samples or max(z[2] for z in samples)<12:
                observed=False;flag('card_hidden',a,b,'信息卡','卡片未形成可辨文字','block')
        if g=='cutaway':
            asset=items.get(r.get('asset'),{})
            from scout import subjects
            if not any(x and x in subjects(r['text']) for x in asset.get('keywords',[])):
                flag('semantic_fit',a,b,'选材','素材标签与肯定语境无交集，需复核对应物和动作')
            if not any(x['room']=='footage' and not x['lead'] for x in spans):observed=False
            if asset:duplicates[asset['sha256']].append((a,b))
        if observed and matched[key] and samples and max(z[2] for z in samples)>7:effects[g]+=1
        elif g not in ('talk','keyline','quote','value','restore','return'):
            flag('effect_unverified',a,b,'合成','目标画面未生效或缺少视觉证据','block')
        history.append((a,b,spans[-1]['layout']))
    for spans in duplicates.values():
        if len(spans)>1:
            for a,b in spans[1:]:flag('reuse',a,b,'选材','同源素材重复，复核是否有明确回扣')
    for j in range(4,len(history)):
        run=history[j-4:j+1];dur=[y-x for x,y,_ in run]
        if np.std(dur)/max(1,np.mean(dur))<.105 and len({s for _,_,s in run})<=2:
            flag('metronome',run[0][0],run[-1][1],'节奏','连续五段时长及构图高度重复')
    from visual import covers
    if not covers(kind,effects):flag('promise',0,frames,'导演','没有核到指定制作类型的有效主体画面 · '+kind,'block')
    if any(x['end']-x['start']>=15 for x in checks if x['issue']=='static_layout') and kind==MULTI:
        flag('coverage_review',0,frames,'导演','存在长段同构图，需确认视觉解释是否充分，不能仅凭出现过一次特效判为完成')
    if d.get('depth',{}).get('issues'):flag('depth',0,frames,'遮挡','人物前景提取未全部兑现，查看遮罩回执')
    exposure=sum(s['end']-s['first'] for s in clock.spans if s['room']=='footage' and not s['lead'] and s['mode']=='off' and rows[s['row']]['graphic']=='cutaway' and matched[s['cue']])
    ratio=options(d).get('stock') if kind==STORY else None
    if ratio and exposure/frames+max(.03,1/frames)<ratio:
        flag('stock_share',0,frames,'选材',f'空镜目标 {ratio:.1%}，有签名的离场空镜 {exposure/frames:.1%}，请核实可用语义与可替代素材')
    if not measured:flag('safe_unknown',0,frames,'字幕','未获得可对位的字形','block')
    return dict(movie=sha(film),timeline=sha(job),frames=frames,kind=kind,visual_hits=dict(effects),verified_samples=sum(matched.values()),
        cell_evidence=proof,reading_ms=reading_log,stock_check=dict(target=ratio,verified_span_frames=exposure,total=frames),still_limit=still,layout_limit=comp,bottom_min=round(min(measured),4) if measured else None,risks=sorted(checks,key=lambda c:c['start']),
        status='blocked' if any(c['severity']=='block' for c in checks) else 'review' if checks else 'machine_clear',
        human_review='pending',limits=['人脸为抽样估计','语义仅查获准标签与肯定语境，物件真实性需看原件','构图阈值只定位风险，阅读完成按动效时钟估计'])
def report(root,path,**args):
    data=audit(root,**args);path=Path(path)
    save(path,data)
    with path.with_suffix('.md').open('x',encoding='utf8') as h:
        h.write('# 成片审片 · '+data['kind']+'\n\n'+str(data['frames'])+' 帧，人工一倍速视听待核。实测底部最小留白 '+str(data['bottom_min'])+'。\n\n')
        for q in data['risks']:h.write('- %06.2f–%06.2f 秒 · %s · %s · %s\n'%(q['start'],q['end'],q['cue'],q['layer'],q['reason']))
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');p.add_argument('--out',required=True)
    o=p.parse_args();print(report(o.root,o.out)['status'])
