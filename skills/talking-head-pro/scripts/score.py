"""Compile module choices against immutable shot clocks. IDs and source references are data only."""
import math,re,copy
from pathlib import Path
from source import read,probe,fingerprint
from capacity import solve
from sync_text import normalize
from plan import load_job,STYLES
REGISTRY=read(Path(__file__).resolve().parents[1]/'references/modules.json')
def validrect(b):
    x,y,w,h=b
    return all(type(v) in (int,float) and math.isfinite(v) for v in b) and 0<=x<x+w<=1 and 0<=y<y+h<=1
def scoped(root,s):
    root=Path(root).resolve();path=(root/s).resolve(strict=True)
    if Path(s).is_absolute() or not path.is_relative_to(root) or not path.is_file():raise ValueError('只接受项目内的相对文件')
    return path
def resolve(obj,bank):
    if isinstance(obj,list):return [resolve(x,bank) for x in obj]
    if isinstance(obj,dict):return {k:resolve(v,bank) for k,v in obj.items()}
    if isinstance(obj,str) and obj.startswith('$'):
        v=bank
        for k in obj[1:].split('.'):v=v[int(k)] if type(v)==list else v[k]
        return copy.deepcopy(v)
    return obj
def moment(v,t):
    if type(v)==int:return v
    if '@' in v:
        key,tag=v.split('@',1)
        idx=t.get('_words',{}).get(key)
        if not idx or not normalize(tag):raise ValueError('缺词级时间 '+v)
        phrase=''.join(normalize(z['text']) for z in idx)
        if phrase.count(normalize(tag))!=1:raise ValueError('重音缺失或重复 '+v)
        spot=phrase.index(normalize(tag))
        for word in idx:
            spot-=len(normalize(word['text']))
            if spot<0:return word['start']-idx[0]['shift']
        raise ValueError('无法绑定重音 '+v)
    x=re.fullmatch(r'([A-Za-z0-9_]+)(?:([+-])(\d+))?',v)
    if not x or x[1] not in t:raise ValueError('找不到语句或重音 '+v)
    return t[x[1]]+(-1 if x[2]=='-' else 1)*int(x[3] or 0)
def safe_media(base,row):
    if row.get('verified') is not True or not row.get('rights') or not row.get('source'):raise ValueError('未核实授权与来源')
    p=scoped(base,row['file'])
    if p.suffix.lower() not in ('.mp4','.mov','.mkv','.jpg','.jpeg','.png','.webp','.wav','.mp3','.m4a'):raise ValueError('媒体扩展名异常')
    info=probe(p)
    if info['sha256']!=row['sha256']:raise ValueError('文件摘要已变 '+row['file'])
    return {**row,**info}
def stagebook(cfg,job,root):
    lines=job['edit']['lines'];n=job['edit']['duration'];time={r['id']:r['start'] for r in lines}
    time.update({r['id']:r['start'] for r in job['tracks']})
    time.update({'start':0,'end':n})
    time['_words']={s['id']:[dict(z,shift=s['src'][0]-s['start']) for z in s.get('words',[])] for s in lines}
    for row in job['tracks']:time['hit_'+row['id']]=row['layers']['graphic']['trigger']
    if cfg.get('transcript_id') and cfg['transcript_id']!=job['direction']['transcript_id']:raise ValueError('节目与原稿不匹配')
    for item in cfg.get('locks',[]):
        if not any(r['id']==item[0] and item[1] in r['text'] for r in lines):raise ValueError('原话已改变，需重排 '+item[0])
    if not cfg.get('locks') and not cfg.get('transcript_id'):raise ValueError('需要原句锁定')
    cases=solve(cfg['model']) if 'model'in cfg else {}
    bank={'cases':cases,'tables':cfg.get('tables',{})}
    for proof in cfg.get('proof',[]):
        key,value=proof
        if not any(x['id']==key and normalize(str(resolve(value,bank))) in re.findall('[零一二两三四五六七八九十百千万亿]+',normalize(x['text'])) for x in lines):
            raise ValueError('数值与对应原话不一致 '+key)
    media={};scenes=[];ids=set()
    for key in ('voice','music'):
        if key in cfg:
            m=media[key]=safe_media(root,cfg[key])
            if 'audio' not in m['streams']:raise ValueError('缺声音')
            if key=='voice' and (m['sha256']!=job['raw']['media']['sha256'] or m['ms']<n-20):raise ValueError('人声与原片不符')
    for s in cfg['scenes']:
        k=s['id'];a=moment(s['start'],time);b=moment(s['end'],time)
        if k in ids or not re.fullmatch('[A-Za-z0-9_-]+',k) or not 0<=a<b<=n:raise ValueError('场景编号或时长错误 '+str(k))
        if a!=(scenes[-1]['end'] if scenes else 0):raise ValueError('场景间有空白或重叠 '+k)
        ids.add(k);layers=[];lids=set()
        for ix,source in enumerate(s['layers']):
            r=resolve(source,bank);name=r['module']
            if name not in REGISTRY:raise ValueError('未注册模块 '+name)
            r.setdefault('id',name+str(ix))
            if r['id'] in lids:raise ValueError('重复图层 '+k)
            lids.add(r['id'])
            r['box']=r.get('box',[0,0,1,1])
            if not validrect(r['box']) or not validrect(r.get('from_box',r['box'])):raise ValueError('图层越界 '+k)
            r['in']=moment(r.get('in',a),time);r['out']=moment(r.get('out',b),time)
            if not a<=r['in']<r['out']<=b:raise ValueError('图层时间越界 '+k)
            if any(col not in r for col in REGISTRY[name]['needs']):raise ValueError('缺少 '+name+' 必填项')
            last=-1
            for e in r.get('events',[]):
                e['at']=moment(e['at'],time)
                if not max(last,r['in'])<=e['at']<r['out']:raise ValueError('事件次序不对 '+k)
                last=e['at']
            for x in r.get('clips',[]):
                key=x['asset']
                if key=='voice' and name!='host':raise ValueError('原片人像只通过 host 接入')
                if key not in media:media[key]=safe_media(root,cfg['assets'][key])
                m=media[key]
                if 'video' not in m['streams']:raise ValueError('选段无视频')
                if name=='host' and (key!='voice' or m['sha256']!=job['raw']['media']['sha256']):raise ValueError('仅使用原片人物')
                if x.get('purpose') in ('evidence','product') and (m.get('kind') not in ('document','source','original','product') or m.get('generated') or not m.get('locator')):raise ValueError('不可冒充事实或产品证据')
                if name=='host':
                    if job['edit']['cuts']:raise ValueError('人物需要先按精剪映射统一导出并重绑，避免音画错位')
                    x['offset']=r['in']
                x.setdefault('offset',0)
                if x['offset']<0 or (m['ms'] and x['offset']+r['out']-r['in']>m['ms']):raise ValueError('镜头长度不足 '+key+' '+k)
            validate(r)
            for e in r.get('events',[]):validate({**r,**e,'events':[]})
            layers.append(r)
        if not layers:raise ValueError('空场景')
        scenes.append({**s,'layers':layers,'start':a,'end':b})
    if not scenes or scenes[-1]['end']!=n:raise ValueError('节目未收束')
    return dict(version=1,title=cfg['title'],style=cfg.get('style','business'),duration=n,visuals=scenes,media=media,lines=lines,computed=cases,mark=cfg.get('mark','示意推演'),music_events=[(moment(x,time),db) for x,db in cfg.get('music_events',[])],fx=[(moment(x,time),kind) for x,kind in cfg.get('fx',[])])
def validate(x):
    k=x['module']
    if k in ('footage','host'):
        if not 1<=len(x['clips'])<=(1 if k=='host' else 4):raise ValueError('选段数不符')
    if k=='share':
        if x['total']<=0 or sum(x['values'])!=x['total'] or min(x['values'])<0:raise ValueError('分项和分母不符')
        if not 0<=x.get('active',0)<len(x['values']):raise ValueError('选中项越界')
        if len(x['labels'])!=len(x['values']):raise ValueError('分项名称数量不符')
    if k=='network':
        nodes=x['nodes']
        if len({a['id'] for a in nodes})!=len(nodes) or any(not(0<=a['x']<=1 and 0<=a['y']<=1) for a in nodes):raise ValueError('节点重名或越界')
        keys={a['id'] for a in nodes}
        for e in x['edges']:
            if e['a']==e['b'] or e['a'] not in keys or e['b'] not in keys:raise ValueError('方向缺端点')
    if k=='series':
        seq=x['series']
        if len(x['x'])<2 or not seq or any(len(v['y'])!=len(x['x']) or v.get('unit',x['unit'])!=x['unit'] for v in seq):raise ValueError('请先对齐时基与单位')
        if any(type(v) not in (float,int) or not math.isfinite(v) for t in seq for v in t['y']):raise ValueError('缺失值不得当零')
        last=len(x['x'])-1
        for fld in ['band','window','initial']:
            if fld not in x:continue
            region=x[fld]
            if len(region)!=2 or not all(type(v)==int for v in region) or not 0<=region[0]<region[1]<=last:raise ValueError('事件区间超界或逆序')
        if 'mark'in x and (type(x['mark'])!=int or not 0<=x['mark']<=last):raise ValueError('标注超出时间范围')
        if 'active'in x and not 0<=x['active']<len(seq):raise ValueError('高亮序列不存在')
    if k=='focus' and not validrect(x['target']):raise ValueError('定位越界')
    if k in ('board','rail','ribbon','compare') and not 1<=len(x['items'])<=6:raise ValueError('分组后呈现，每屏一至六项')
    if k in ('board','rail','ribbon','compare') and (not 0<=x.get('active',0)<len(x['items']) or any(i<0 or i>=len(x['items']) for i in x.get('reject',[]))):raise ValueError('选项越界')
    if k=='compare' and (x['max']<=0 or any(not 0<=v['value']<=x['max'] for v in x['items'])):raise ValueError('对比标尺不足')
    if k in ('line','queue'):
        q=x['case']
        if len(q['stages'])>4:raise ValueError('请将长链拆段')
        if k=='queue' and (type(x['step'])!=int or x['step']<1 or q['demand']%x['step'] or any(row['wait']%x['step'] for row in q['stages'])):raise ValueError('每枚图标须精确代表整数件')
    for e in x.get('events',[]):
        kinds={'rail':{'active'},'share':{'active'},'board':{'active','show','reject'},'compare':{'active','show'},'network':{'active','show'},'line':{'active','show','reveal','note'},'queue':{'reveal'},'series':{'active','mark','note','window','band'},'ribbon':{'active','show','reveal','note'},'focus':{'note'}}
        if set(e)-{'at'}-kinds.get(k,set()):raise ValueError('当前模块不支持此变化 '+k)
        if 'show' in e and e['show']<0:raise ValueError('显示数量不可为负')
