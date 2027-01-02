"""Frame-accurate set selection, anchor-aware cuts and deliberate negative space."""
from blocking import readable,staging,enter
import bisect,collections,re
from source import fingerprint
import framing
SPECIAL={'ledger','matrix','process','slots','scale','clockline','schedule','bracket','groups','pitch','allocation','series','restore'}
EMPHASIS={'keyline','quote','return','value'}
SPECIAL.update({'network','balance','share','trend','kinetic'})
def omit_flash(rows):
    """An optional word behind the speaker must have time to settle after its entrance."""
    for r in rows:
        label=r.get('backword')
        if not label or r['graphic']!='talk' or r.get('words')!=[label] or len(r.get('show',[]))!=1:continue
        at=r['show'][0]
        if at is not None and r['end_frame']*40-at>=max(1100,len(label)*320):continue
        r['omitted_backword']=dict(text=label,at=at,reason='说到原词后停留不够，保留主讲与完整字幕')
        r.pop('backword');r['words']=[];r['show']=[]
def protect_questions(seq,captions):
    """Leave the spoken clock untouched. Borrow reading time only before a later reveal."""
    import production
    if seq.get('production',{}).get('kind',production.MULTI)!=production.MULTI:return
    rows=seq['shots']
    for a,q,b in zip(rows,rows[1:],rows[2:]):
        if q['graphic']!='talk' or not q.get('ask') or q.get('words') or q.get('backword') or q.get('omitted_backword') or q.get('echo'):continue
        if a['graphic'] not in SPECIAL-{'pitch','restore'} or a['graphic']!=b['graphic']:continue
        if not a['chapter']==q['chapter']==b['chapter'] or q.get('tab') or b.get('tab'):continue
        if any(r.get('asset') or r.get('request')=='证据待核' or r.get('echo') for r in (a,q,b)):continue
        if any(framing.spoken_side(r) for r in (q,b)):continue
        if q['stop']-q['start']>=800 or q['caption_idx']+1!=b['caption_idx']:continue
        now,nxt=captions[q['caption_idx']],captions[b['caption_idx']]
        if now['stop']!=nxt['start'] or now['cue']!=q['id'] or nxt['cue']!=b['id']:continue
        hits=[t for k in ('show','triggers') for t in (b.get(k) or []) if t is not None]
        if not hits:continue
        budget=max(720,120*len(re.sub(r'\W','',nxt['text'])))
        target=min(now['start']+840,now['stop']+620,nxt['stop']-budget,min(hits)-160,b['stop']-1040)
        if target<=now['stop'] or target-now['start']<max(600,110*len(re.sub(r'\W','',now['text']))):continue
        q['display_until']=now['stop']=nxt['start']=target
def keep_board(rows,spans):
    for last,turn,nxt in zip(spans,spans[1:],spans[2:]):
        i=turn['row'];r=rows[i]
        if not r.get('display_until') or last['row']!=i-1 or nxt['row']!=i+1:continue
        end=(r['display_until']+39)//40
        if not turn['end']<=end<=nxt['end']-24 or last['lead'] or nxt['lead']:continue
        if rows[i-1]['graphic']!=rows[i+1]['graphic'] or rows[i-1]['graphic'] not in SPECIAL:continue
        for k in ('mode','layout','side','anchor','room','backdrop','focus','offset','facing'):
            if k in last:turn[k]=last[k]
            else:turn.pop(k,None)
        turn.update(end=end,art_row=i-1,zoom=[last['zoom'][1]]*2,transition='hold',reason='短问句延续上张图，人物和声音继续，不抢答')
        nxt['first']=end;nxt['pulse']=max(end,nxt['pulse'])
def compose(seq):
    import production
    if seq.get('production',{}).get('kind',production.MULTI)!=production.MULTI:
        return production.stage(seq,readable(seq['shots']))
    rows=readable(seq['shots']);power=seq['power'];sets=seq['adaptive']['sets']
    spans=[];use=collections.Counter();lastset=-400;place='studio';wall=None;absent=[];previous=''
    space=seq['adaptive'].get('space',{})
    for n,row in enumerate(rows):
        a,b=row['first_frame'],row['end_frame'];k=row['id'];op=row['graphic'];m=row['feeling'];p=row['performance']
        force=p['drive'];ch=row['chapter'];stamp=row['start'];span=b-a
        if a!= (spans[-1]['end'] if spans else 0) or span<=0:raise ValueError('镜头区间未连续')
        options=seq['adaptive'].get('backgrounds',{}).get(k)
        if options and not seq.get('recording') and not seq.get('vertical'):
            place='location';wall=min(options,key=lambda z:use['wall',z]);use['wall',wall]+=1;lastset=a
        elif (wall and wall not in sets) or row['tab'] or a-lastset>300 or row['closing'] or m=='共情':
            if row['opening'] or row['closing'] or m in ('共情','收束'):place='studio'
            elif sets and (row['tab'] or m in ('紧张','释放') or re.search('看台|选手|门将|赛场|场地|进球|球场|教练',row['text'])):place='location'
            elif m=='推演' or (n and rows[n-1]['graphic'] in SPECIAL):place='draft'
            elif m in ('悬念','转折') and place!='night':place='night'
            else:place='studio'
            wall=sets[(ch-1+use['location'])%len(sets)] if place=='location' else None
            use[place]+=1;lastset=a
        hits=[x for x in row['show'] if x is not None]
        at=min(hits or [stamp])//40
        strongest=max(range(a,b),key=lambda i:(sum(power[i:min(b,i+5)])/min(5,b-i)-abs((i-a)/span-.6)*.14))
        strongest=p.get('stress_frame',strongest)
        shot=max(a,min(b-1,strongest));pivot=at if hits and at-a>=15 else shot
        def write(x,y,kind,mode,side,room,zoom,end,reason,ghost=False):
            if y<=x:return
            transition='cut'
            if row['tab'] and x==a and op!='document':transition='chapter'
            elif m=='转折' and not ghost and room in ('paper','draft','night'):transition='accent'
            elif room=='studio' and m in ('共情','收束'):transition='settle'
            spans.append(dict(cue=k,row=n,chapter=ch,first=x,end=y,mode=mode,layout=kind,side=side,room=room,
                            backdrop=wall if room=='location' else None,zoom=[round(zoom,4),round(end,4)],pulse=min(y-1,max(x,pivot)),
                            transition=transition,lead=ghost,reason=reason))
        def solo(x,y,lead=False):
            instruction=row.get('guide',{}).get('action')
            if not lead and instruction in ('原画','还原','缓推','聚光'):
                end={'原画':.797,'还原':.797,'缓推':.866,'聚光':.877}[instruction]
                write(x,y,'close' if instruction=='聚光' else 'center','full','center',place,.858 if instruction=='还原' else .797,end,'主编导 · '+instruction,lead)
                return
            tight=m in ('悬念','转折','紧张') or force>.67
            z=.891 if tight else (.797 if m in ('收束','共情','叙述') else .824)
            dz=.015+.028*force
            if m in ('开场','收束','共情'):dz=-.019;z+=.033
            role='close' if tight else 'center'
            if not lead and row.get('backword') and not seq.get('recording') and not seq.get('vertical'):role='behind'
            # A held, energetic assertion may earn one measured punch-in.
            mid=min(y-31,max(x+40,shot))
            if role!='behind' and not lead and y-x>103 and force>.57 and not row['tab']:
                write(x,mid,'center','full','center',place,.797,.811,'先交代情境，等待表演重音',lead)
                write(mid,y,'close','full','center',place,.896,.919,'在本句能量峰值切近，保留直视',lead)
            else:write(x,y,role,'full','center',place,z,z+dz,'把视线留给讲述者，语速和停顿决定推拉幅度',lead)
        if op=='talk':solo(a,b)
        elif op=='document':write(a,b,'original','off','none','paper',0,0,'给可核对原件留出完整空间')
        elif op=='cutaway':
            start=max(a,(enter(row)+39)//40);cap=round(135-force*48) if row['asset_kind']=='video' else 124
            if row.get('asset_len') and row['asset_kind']=='video':cap=min(cap,(row['asset_len']-100)//40)
            start=max(a,min(start,b-30)) if (row.get('material_start') or stamp)<b*40 else b
            if start-a<24:start=a
            if cap<24 or b-start<24:
                if b-a>=16 and (row['asset'] or '').startswith('mesh-') and n+1<len(rows) and rows[n+1].get('asset')==row['asset']:
                    write(a,b,'insert','off','none','footage',0,0,'短引子后以同一个三维物件衔接讲解')
                else:solo(a,b,True);absent.append(k)
                continue
            if start>a:solo(a,start,True)
            stop=min(b,start+cap)
            if b-stop<25 and (row['asset_kind']!='video' or b-start<(row.get('asset_len') or 0)//40-1):stop=b
            if b-stop<25 and stop!=b and b-start>=50:stop=b-25
            field=space.get(row['asset'])
            lay,mode,favor,zone,why=framing.reserved(row,field,spans,(stop-start)/25)
            if seq.get('recording') and lay=='floating' and not seq.get('vertical'):
                lay='split';mode='wide';why='原片保留身体和背景的完整范围，避免原画遮住素材'
            z,dz={'small':(.287,.0),'wide':(.668,.012),'off':(0.,0.)}[mode]
            write(start,stop,lay,mode,favor,'footage',z,z+dz,why)
            spans[-1].update(anchor=zone)
            if stop<b:solo(stop,b,True)
        else:
            cut=staging(row)[0]
            if op in SPECIAL:cut=a
            if op in ('share','trend','balance') and hits and not (row.get('figure') or {}).get('held'):
                cut=max(a,min(hits)//40-8)
            if op=='kinetic':
                from parallel_items import debut,persistent
                lead_until=debut(row)
                if row.get('intent',{}).get('relation') and row['intent'].get('events'):
                    lead_until=max(a,row['intent']['events'][0]['begin_ms']//40-3)
                if lead_until is not None and (b-lead_until>=24 or n+1<len(rows) and persistent(row,rows[n+1])):
                    cut=min(b-1,lead_until)
            if cut-a<24 or (b-cut<31 and op!='kinetic'):cut=a
            if cut>a:solo(a,cut,True)
            s=framing.choose_side(row,spans,space.get(wall))
            if op in EMPHASIS:
                room='night' if m in ('悬念','紧张') else 'paper' if m in ('转折','释放') else 'draft'
                if wall and op=='keyline':room='location'
                if row['opening'] or row.get('echo'):room='night'
                if row.get('echo'):
                    s=next((a['side'] for a in reversed(spans) if a['cue']==row['echo']['cue'] and not a['lead']),s)
                z=.774 if m in ('悬念','紧张','转折') else .695
                write(cut,b,'headline','wide',s,room,z,z+.012+.024*force,'短句从口播原词提出，人物在另一侧接话')
            elif op in SPECIAL:
                room='pitch' if op=='pitch' else 'draft' if op in ('schedule','ledger','matrix','clockline','bracket') else 'paper'
                # Maintain the same scale and side while a table continues updating.
                style=framing.graph(row,previous,spans,rows)
                if previous==op and spans[-1]['side'] in ('left','right') and not framing.spoken_side(row):s=spans[-1]['side']
                if style=='diagram':
                    write(cut,b,'diagram','off','none',room,0,0,'把整幅空间交给推演或自主制作的物件')
                elif style=='explainer':
                    write(cut,b,'explainer','wide',s,room,.56,.576,'半身贴近推演区，保留连续的目光')
                else:
                    z=.326 if style=='inset' else .307
                    write(cut,b,style,'small',s,room,z,z,'用独立区域为图解让位，窗口随图形密度换位')
            else:write(cut,b,'legacy','small','right','draft',.276,.276,'保留已验证的独立关系图')
        previous=op
    if any(x['end']!=y['first'] for x,y in zip(spans,spans[1:])) or spans[-1]['end']!=seq['frames']:raise ValueError('画面有漏帧')
    framing.refine(seq,rows,spans)
    if seq.get('visual_version'):
        from budget import refine
        refine(seq,rows,spans)
    keep_board(rows,spans)
    return dict(spans=spans,suppressed=absent,composition=framing.inspect(spans),signature=fingerprint([spans,seq['adaptive']['analysis'],seq.get('vertical')]))
class Playback:
    def __init__(self,d):
        self.spans=d['stage']['spans'];self.points=[z['first'] for z in self.spans]
    def at(self,f):
        return self.spans[bisect.bisect_right(self.points,f)-1]
    def mode(self,f):return self.at(f)['mode']
