"""All times are absolute. Never move sound, captions, chapter edges or the next fact."""
import math,re
from identity import options
from source import fingerprint
from production import CARD,STORY
def calc(r,p):
    g=r['graphic'];hits=[t for t in r.get('show',[]) if t is not None]
    if g in ('cutaway','document') or not hits or g=='talk' and not r.get('backword'):return
    pace=p.get('pace',1)
    count=len(hits);labels=r.get('words',[])
    chars=sum(len(x) for x in labels[-2:]) or min(12,count*2+2)
    dense=g not in ('talk','quote','keyline','card','value','return')
    duration={'card':210,'talk':450,'keyline':340,'value':360,'kinetic':580,'trend':555,'balance':680,'share':740,'network':760}.get(g,720)
    if g in ('card','kinetic','share','trend','balance'):duration=round(duration/pace)
    finish=(math.ceil((max(hits)+duration)/40))*40
    need=math.ceil((490+min(13,chars)*69+min(6,count)*72+175*dense)/40)*40
    return dict(reveal=max(hits),complete=finish,required=need,pace=pace,motion=duration)
def readback(r,n):
    """A short choice about the just-shown result can keep the figure beside the speaker."""
    if r.get('graphic') not in ('share','trend','balance') or n.get('graphic')!='talk' or not n.get('ask'):return False
    if r['chapter']!=n['chapter'] or n['stop']-n['start']>3600 or r.get('asset'):return False
    if any(n.get(k) for k in ('opening','tab','echo','display_until','words','backword','asset','show','triggers','figure','guard_reason')):return False
    intent=n.get('intent') or {}
    if not isinstance(intent,dict) or intent.get('events') or intent.get('hold') or n.get('request') in ('证据','证据待核'):return False
    if (r.get('guide') or {}).get('shot')!=(n.get('guide') or {}).get('shot'):return False
    text=re.sub(r'[\s，。？！,.?!]','',n.get('text',''))
    if len(text)>16 or re.search(r'[\d%％二三四五六七八九十百]|如果|另外|别的|其他|不是|改变|换个',text):return False
    # Require an elliptical choice or an action already present in the previous utterance.
    # A classifier followed by a new noun is a new subject, not a reference.
    text=re.sub(r'[呢呀啊]$','',text)
    if re.fullmatch(r'(?:那么|那)?这(?:几|一)?[个项份种组类段条]怎么选',text):return True
    choice=re.fullmatch(r'(?:那么|那)?(?:你们?|大家|我们|咱们)?(?:会|想要?|要|会想)?(?:比较|更|最|优先|先)?(.*?)哪(?:一|几)?[个项份种组类段条]',text)
    if not choice:return False
    predicate=choice[1]
    return (predicate in ('','选','挑','选择','挑选','看好','偏向','喜欢','倾向','支持','偏爱','关注','看重','推荐')
            or bool(re.fullmatch('[一-鿿]{1,2}',predicate) and predicate in r.get('text','')))

def prepare(seq):
    rows=seq['shots'];kind=seq['method']
    for r in rows:
        r.pop('lend',None);r.pop('carry_item',None);r.pop('read_through',None)
        r['reading']=calc(r,options(seq,r))
        r['display_policy']='speech'
    for r,n in zip(rows,rows[1:]):
        if not r['reading'] or r['chapter']!=n['chapter'] or any(n.get(k) for k in ('opening','tab','backword','asset','echo','display_until')):continue
        if n.get('request') in ('证据','证据待核') or n['graphic']=='document' or r['graphic']=='ledger':continue
        if n.get('figure') and n['figure'].get('chain') and r['id'] in n['figure']['chain']:continue
        events=n['intent'].get('events',[]) if isinstance(n.get('intent'),dict) else []
        hits=[v for v in n['show'] if v is not None]
        first=min(hits+([] if n['graphic']=='card' else [x['begin_ms'] for x in events if 'begin_ms' in x])+[n['stop']])
        if n['graphic']=='talk':
            q=r['reading']
            if q['complete']+q['required']>r['end_frame']*40 and readback(r,n):
                # Only use frames before the actual fade. Never move the reveal, question or sound.
                until=n['end_frame']*40-(480 if n['end_frame']==seq.get('frames') else 0)
                if until>r['end_frame']*40:
                    room=until-q['required']-q['reveal']
                    if 0<room<q['motion'] and 'pace' not in options(seq,r):
                        pace=min(1.48,math.ceil(100*q['motion']/room)/100)
                        q=calc(r,dict(pace=pace));r['reading']=q
                    q.update(hold_cue=n['id'],hold_until=until)
                    continue
            if n.get('ask') or ((n.get('closing') or n['feeling'] not in ('叙述','推演')) and not (kind==CARD and r['graphic']=='card')):continue
            # A synthetic headline is never drawn on a bare speaker shot. Respect real anchors.
            plain=(kind==CARD and r['graphic']=='card' and not hits and not events
                   and not any(n.get(k) for k in ('words','triggers','guard_reason','figure'))
                   and not (isinstance(n.get('intent'),dict) and n['intent'].get('hold')))
            if not plain:first=min(first,n.get('focus_time') or n['start']+round(.34*(n['stop']-n['start'])))
        if first>=n['stop'] and n['graphic']!='talk':continue
        if r['graphic']=='talk' and r.get('backword'):continue
        deficit=r['reading']['complete']+r['reading']['required']-r['end_frame']*40
        slack=min(first-160,n['stop']-max(800,round((n['stop']-n['start'])*.31)))-r['end_frame']*40
        r['lend']=max(0,min(math.ceil(deficit/40),math.floor(slack/40)))
        if kind==CARD and r['graphic']==n['graphic']=='card' and r['words'] and hits and r['show'][-1]!=None:
            # Keep just the last verified result beside the next item. The next fact is still on time.
            complete=r['reading']['complete'];want=complete+r['reading']['required']
            visible=(r['end_frame']+r['lend'])*40
            limit=min(n['stop']-200,hits[2] if len(hits)>2 else n['stop'])
            if visible<want and complete<=visible and limit>visible:
                until=min(limit,max(want,hits[0]+600))
                n['carry_item']=dict(text=r['words'][-1],cue=r['id'],until=until)
                r['read_through']=until
    from parallel_items import persistent
    for i,r in enumerate(rows):
        q=r.get('reading')
        if q:
            through=max((r['end_frame']+r.get('lend',0))*40,r.get('read_through',0),q.get('hold_until',0))
            j=i
            while j+1<len(rows) and persistent(rows[j],rows[j+1]):
                j+=1
                q.setdefault('retained_by',[]).append(rows[j]['id'])
                through=(rows[j]['end_frame']+rows[j].get('lend',0))*40
            q['available']=through-q['complete']
            q['short']=max(0,q['required']-q['available'])
def align(rows):
    for a,b in zip(rows,rows[1:]):
        n=a.get('lend',0)
        if n:
            cut=a['end_frame']+n
            if cut>=b['end_frame']:raise ValueError('计时超界')
            a.update(end_frame=cut,stop=cut*40,extra_frames=n)
            b.update(first_frame=cut,start=cut*40)
    return rows
def refine(seq,rows,spans):
    prev=None
    for s in spans:
        r=rows[s['row']];pref=options(seq,r);intent=r['intent'] if isinstance(r.get('intent'),dict) else {}
        if prev and s['mode']==prev['mode']=='full' and not r.get('tab') and s['chapter']==prev['chapter']:
            z=prev['zoom'][1]
            s['zoom']=[z,round(z+max(-.07,min(.07,s['zoom'][1]-z)),4)]
        if r['graphic']=='kinetic' and not s['lead']:
            if prev and intent.get('handoff')==prev['cue'] and rows[prev['row']]['graphic']=='kinetic':
                for k in ('layout','mode','side','room','zoom','anchor','facing'):
                    if k in prev:s[k]=prev[k]
                s['transition']='relay'
            elif len(intent['events'])>=4:s.update(layout='diagram',mode='off',side='none',anchor='none')
            elif seq.get('vertical'):
                side='upper' if r['feeling'] in ('悬念','共情') or r.get('ask') else 'lower'
                s.update(side=side,mode='wide' if side=='upper' else 'small',layout='stack')
        pin=pref.get('position','自动')
        if pin!='自动' and s['mode'] in ('wide','small') and s['room']!='footage':
            side='left' if '左' in pin else 'right'
            if seq.get('vertical'):
                s.update(side='upper' if '上' in pin else 'lower',facing=side)
            else:s['side']=side
            if s['mode']=='small':s['anchor']='high' if '上' in pin else 'low' if '下' in pin else 'mid'
        i=s['row']
        if i and (rows[i-1].get('reading') or {}).get('hold_cue')==s['cue']:
            art=next((z for z in reversed(spans) if z['row']==i-1 and not z['lead']),None)
            if art and art['mode'] in ('small','wide') and art['room']!='footage':
                for key in ('layout','mode','side','room','anchor','backdrop','focus','offset','facing'):
                    if key in art:s[key]=art[key]
                    else:s.pop(key,None)
                s.update(lead=False,art_row=i-1,zoom=[art['zoom'][1]]*2,transition='hold',reason='短追问承接上一张图，人物继续讲述')
        prev=s
    return spans
