"""Portable appearance preferences. Never persist manuscript, asset paths or edit points."""
import argparse, re, math
from pathlib import Path
from source import read,save,fingerprint
CHOICE={'font':['黑体','宋体','系统'], 'card':['磨砂','实色','描边'],
        'position':['自动','左上','右上','左下','右下','左侧','右侧'],
        'fx':['关闭','轻','标准'],'tone':['暖色','冷色','浅白','深色','原色']}
RANGE={'size':(48,82),'bottom':(.10,.32),'pace':(.65,1.55),'stock':(.05,.85)}
def checked(data):
    if not isinstance(data,dict) or set(data)-set(CHOICE)-set(RANGE)-{'accent'}:raise ValueError('样式只允许公开外观字段')
    for k,v in data.items():
        if k in CHOICE and v not in CHOICE[k]:raise ValueError('无效偏好 '+k)
        if k in RANGE and (type(v) not in (float,int) or not RANGE[k][0]<=v<=RANGE[k][1]):raise ValueError('参数越界 '+k)
        if k=='accent' and (not isinstance(v,str) or not re.fullmatch('#[0-9a-fA-F]{6}',v)):raise ValueError('色值无效')
    return data
def parse(note,base=None):
    if re.search('不要|不想|别|不允许|避免|不用|去掉|取消|不再|不能|禁止|不放|不加|不使用',re.sub('不要音效|去掉音效','',note)):
        raise ValueError('否定式偏好含义不唯一，请指明希望保留的外观，原样式不变')
    p=dict(checked(base or {}));changes={}
    for k,opts in CHOICE.items():
        if k in ('font','card','tone','position'):
            hit=[v for v in opts if v in note]
            if len(hit)>1:raise ValueError('存在多项'+k+'偏好')
            if hit:changes[k]=hit[0]
    for k,rx,mul in [('size',r'(?:字号|字幕大小|字体大小|字幕字号)\D{0,4}(\d+)',1),('bottom',r'(?:字幕底部|字幕距底|字幕留底|字幕位置|底部预留)\D{0,4}(\d+)%',.01),('stock',r'空镜(?:占比|比例)?\D{0,4}(\d+)%',.01),('pace',r'(?:动效|动画)(?:速度|节奏)?\D{0,4}(\d+(?:\.\d+)?)倍',1)]:
        m=re.search(rx,note)
        if m:changes[k]=float(m[1])*mul
    if re.search('关掉音效|不要音效|关闭音效|去掉音效|音效关闭',note):changes['fx']='关闭'
    elif '轻音效' in note or '音效轻' in note:changes['fx']='轻'
    elif '标准音效' in note:changes['fx']='标准'
    if '动效慢' in note:changes['pace']=.81
    if '动效快' in note:changes['pace']=1.18
    if '字幕上移' in note:changes['bottom']=min(.32,p.get('bottom',.21)+.025)
    if re.search('字幕大一点|字幕放大',note) and 'size' not in changes:changes['size']=min(82,p.get('size',62)+6)
    if re.search('字幕小一点|字幕缩小',note) and 'size' not in changes:changes['size']=max(48,p.get('size',62)-6)
    if '墨绿' in note:changes['accent']='#45BC92'
    m=re.search('#[0-9A-Fa-f]{6}',note)
    if m:changes['accent']=m[0]
    if not changes:raise ValueError('偏好无法安全解析，未写入')
    return checked({**p,**changes})
def palette(p):
    return {'冷色':('#101D33','#8BDBFF'),'暖色':('#2D1C1A','#FFB984'),'深色':('#101A29','#FCD382'),'浅白':('#FAF8EF','#17625E')}.get(p.get('tone'))
def options(d,row=None):
    return {**d.get('preferences',{}),**(row or {}).get('local_pref',{})}
def load(path):
    j=read(path)
    if set(j)!={'preferences','schema','digest'} or j['schema']!=1 or j['digest']!=fingerprint(j['preferences']):raise ValueError('偏好文件被改动')
    return checked(j['preferences'])
def store(p,path):
    save(path,dict(schema=1,preferences=checked(p),digest=fingerprint(p)))
def layout(d,p=None):
    from plan import STYLES
    look=d.get('production',{}).get('look') or 'business'
    st=STYLES['business' if look=='graphite' else look];p=p or options(d)
    port=d.get('vertical')
    safe=st['safe_area'] if port else dict(top=.055,bottom=.07,right=.055)
    w,h=(1080,1920) if port else (1920,1080)
    bottom=max(safe['bottom'],p.get('bottom',0))
    l=round(w*.055);right=round(w*(1-safe['right']))
    if port:l=max(l,w-right)
    return dict(w=w,h=h,l=l,r=right,top=math.ceil(safe['top']*h),floor=math.floor(h*(1-bottom)),minimum=safe['bottom'])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--base');a.add_argument('--note');a.add_argument('--save',required=True)
    a.add_argument('--approved',action='store_true');a.add_argument('--learn',help='用户已认可的一条时间线');a.add_argument('--cue')
    o=a.parse_args()
    if not o.approved:a.error('保存个人样式需明确授权')
    p=load(o.base) if o.base else {}
    if o.learn:
        t=read(o.learn);r=next(x for x in t['shots'] if x['id']==o.cue)
        p.update(options(t,r))
        if r.get('reading',{}).get('pace'):p['pace']=r['reading']['pace']
        if r['graphic']=='card':p.setdefault('card','磨砂')
    if o.note:p=parse(o.note,p)
    if not p:a.error('没有可迁移的已确认偏好')
    store(p,o.save)
