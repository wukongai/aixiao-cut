"""Offline regression checks. No user footage or per-project program in the kit."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from choice import decide,preset
from direction import Director,brief,mode_for
from vlog_route import route,TYPES,NAME

def fails(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('expected refusal')

def main():
    with TemporaryDirectory() as d:
        lib=Path(d)
        for code,style in TYPES.items():
            r=route('用 vlog-beat-cut 的'+style['display_name']+'，把我的开箱剪出高级感，标题用【沿用内置动效】')
            assert r['motion_mode']=='author' and r['style_code']==code and r['packaging']=='studio'
            c=decide(r,None,lib)
            assert c['style'].get('visual','C')==code and c['style']['base']=='C'
            r=route('用 vlog-beat-cut 的'+style['display_name']+' 做卡点短视频，标题用【开箱】')
            assert r['motion_mode']=='author' and r['packaging'] is None
            assert decide(r,None,lib)['style']['base']==code
        from intake import discover
        for phrase in ('这组开箱','这批掌机开箱','这一组拆箱'):
            request=route('用 vlog-beat-cut，把'+phrase+'剪出高级感，画风用日系胶片治愈风。')
            request['manuscript']='手记'
            fails(lambda:discover(request,None,decide(request,None,lib)['style'],[],None))
        assert route('用 vlog-beat-cut，沿用内置动效')['motion_mode']=='classic'
        assert route('用 vlog-beat-cut，沿用内置动效，重新设计动效')['matched_skill'] is None
        assert route('用录屏讲解动效') is None
        p=dict(skill=NAME,title='山路',style=c['style'],media=[dict(name='a.mp4',sha='a')],
               timeline=[dict(file=0,frames=2,at=0,start=0,style='A'),dict(file=0,frames=1,at=2,start=2,style='B')])
        file=lib/'project.json'
        file.write_text(json.dumps(p))
        edit=route('只改第二镜动效',file)
        assert edit['motion_change'] and decide(edit,p,lib)==c|{'title':'山路'}
        assert edit['only_shot']==2
        fails(lambda:mode_for(edit,p))
        assert mode_for(route('只把第一镜调暖',file),p)=='classic'
        p['motion']={'mode':'author'}
        assert mode_for(route('只把第一镜调暖',file),p)=='author'
        assert mode_for(edit,p)=='author'
        many=dict(p,timeline=p['timeline']*5)
        for text in ('保留这套配色、标题和切点，只重新设计第九镜的动效。','只改第九镜的动效，标题和配色保持不变'):
            keep=route(text,file)
            assert keep['motion_change'] and not keep['manuscript']
            assert decide(keep,many,lib)['title']==p['title'] and keep['only_shot']==9
        assert route('换成蓝色，动效不要改，标题不变',file)['motion_mode']=='inherit'
        assert route('改成红色，标题用【沿用内置动效】',file)['manuscript']=='沿用内置动效'
        plan=brief(p,'author')
        key=plan['cut_id']
        assert [r['accent'] for r in plan['takes']]==[TYPES[x]['palette']['accent'] for x in 'AB']
        q=deepcopy(p);q['timeline'][0]['accent']='#4499cc';q['title']='城市'
        assert brief(q,'author')['cut_id']==key
        q['timeline'][0]['start']=.5
        assert brief(q,'author')['cut_id']!=key
        q=deepcopy(p);q['media'][0]['sha']='b'
        src='reviewed local drawing'
        decisions=[('微风','首镜观察风向',True),('静物','不遮挡主体',False)]
        def draw(ctx,bgr):
            assert ctx.number==1 and ctx.t in (0,1)
            bgr[0,0,ctx.frame]=176
            return bgr
        host=Director(key,decisions,draw,src)
        fails(lambda:host.bind(brief(q,'author')))
        fails(lambda:host.bind(brief(p,'classic')))
        fails(lambda:Director(key,decisions[:1],draw,src).bind(plan))
        plate=np.zeros((1920,1080,3),np.uint8)
        host.bind(plan)
        fails(lambda:host.frame(0,1,plate))
        assert host.frame(0,0,plate)[0,0,0]==176 and not plate.any()
        host.frame(0,1,plate);fails(host.receipt)
        assert host.frame(1,0,plate) is plate
        record=host.receipt()
        assert [s['changed'] for s in record['shots']]==[2,0]
        fails(lambda:Director(key,decisions,draw,src+'x').bind(plan,record))
        bad=Director(key,decisions,lambda c,p:p[1:],src).bind(plan)
        fails(lambda:bad.frame(0,0,plate))
        for test in [Director(key,decisions,lambda c,p:p,src).bind(plan),
                     Director(key,decisions,draw,src).bind(plan,record,True,2),
                     Director(key,decisions,lambda c,p:255-p,src).bind(plan,record,True,2)]:
            test.frame(0,0,plate);test.frame(0,1,plate);test.frame(1,0,plate)
            fails(test.receipt)
        r=route('用 vlog-beat-cut 的日系胶片治愈风，把开箱剪出高级感，标题用【试拍】')
        brand=decide(r,None,lib)['style']
        target=preset(lib,'手记',brand)
        assert preset(lib,'手记')==brand and set(json.loads(target.read_text()))=={'skill','version','style'}
        fails(lambda:preset(lib,'手记',dict(brand,motion=record)))
        assert list(target.parent.glob('v*.json'))==[target] and preset(lib,'手记')==brand
        assert route('用 vlog-beat-cut 的【手记】拍开箱，标题用【河边】')['motion_mode']=='author'
    print(json.dumps(dict(passed=True,cases_checked=42)))

if __name__=='__main__':main()
