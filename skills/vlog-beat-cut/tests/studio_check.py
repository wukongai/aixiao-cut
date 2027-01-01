"""Portable offline checks for spontaneous product footage (no private assets)."""
from pathlib import Path
import sys
import tempfile
import json

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from choice import decide,standard,preset
from vlog_route import route
from studio_plan import collect,unpack
from studio_graphics import measure,put
from studio_optics import track
from studio import foley
import cv2 as cv
import numpy as np


def rejects(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('unsafe input accepted')


def main():
    request='把我随手拍得很乱的开箱素材剪出高级感'
    r=route(request)
    assert r['style_code']=='C' and r['packaging']=='studio'
    for text in ('用 vlog-beat-cut，开箱拍得很碎，帮我剪一下','用 vlog-beat-cut，开箱，高级包装'):
        assert route(text)['packaging']=='studio'
    for text in ('用 vlog-beat-cut，开箱，普通版','用 vlog-beat-cut，开箱，不要高级包装','用 vlog-beat-cut，开箱，标题用【高级感】','用 vlog-beat-cut 的高燃强鼓点卡点风，随手拍的开箱'):
        assert route(text)['packaging']!='studio'
    assert not route('用录屏介绍开箱怎么剪出高级感')
    from intake import discover,plan_id
    import stock
    for supplied in (request,'用 vlog-beat-cut，把我随手拍的这些开箱视频剪出高级感。','用 vlog-beat-cut，这些开箱素材很乱，帮我剪一下'):
        rejects(lambda:discover(route(supplied),None,standard('C')))
    assert discover(route('用 vlog-beat-cut，我没有素材，帮我搜手机开箱视频'),None,standard('C'))['required']>0
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'request.json'
        for n in (9,12,13):
            plan=dict(status='local_ready',base='C',local=list(range(n)),target=n,required=0,pack='studio')
            path.write_text(json.dumps(dict(plan,key=plan_id(plan))))
            if n<=12:assert len(stock.request(path,stage=True)['local'])==n
            else:rejects(lambda:stock.request(path,stage=True))
    product,items=unpack({'product':{'model':'one'},'clips':{}})
    assert product=={'model':'one'} and not items
    rejects(lambda:unpack({'product':{'path':'root'},'clips':{}}))
    with tempfile.TemporaryDirectory() as t:
        library=Path(t)
        style=decide(r,None,library)['style']
        saved=preset(library,'工作室',style)
        assert set(json.loads(saved.read_text()))=={'skill','version','style'}
        assert preset(library,'工作室')['pack']=='studio'
        assert 'pack' not in standard('C')
        old=preset(library,'复古',standard('C'))
        assert 'pack' not in preset(library,'复古') and saved!=old
    data=[{'name':key,'seconds':6} for key in 'ab']
    def seen(name):
        return dict(primary=True,hands_checked=True,box=[.2,.2,.8,.8],phase=name,action=name,sample=4)
    notes=dict(a={'actions':[seen('展示')]},b={'actions':[seen('拆封')]})
    assert [row[1] for row in collect(data,notes,True)]==[1,0]
    for bad in (dict(hands_checked=False),dict(primary=False),dict(sample=0),dict(box=[0,0,1,.001]),dict(window=[3,7]),dict(phase='错误')):
        rejects(lambda:collect(data,{'a':dict(seen('亮相'),**bad)},True))
    rejects(lambda:measure([(np.ones((20,60)),894,410,'')]))
    a=np.zeros((200,330,3),np.uint8)
    a[52:148,70:180]=np.random.default_rng(5).integers(0,250,(96,110,3),dtype=np.uint8)
    images=np.array([np.roll(a,4*i,axis=1) for i in range(24)])
    s=dict(source_box=[.31,.26,.65,.74],anchor=8)
    path=track(images,s)
    assert path[-1,0]-path[0,0]>.20 and s['stability']['confidence']>.75
    base=np.full((4,4,3),35,np.uint8)
    mask=np.array([[0,255],[255,0]],np.uint8)
    put(base,mask,1,1,'#FF0000')
    assert base[1,1].tolist()==[35]*3 and base[1,2].tolist()==[0,0,255]
    audio=np.zeros((192000,2),'f')
    foley(audio,[dict(at=0),dict(at=48,freeze_of=0)],48000)
    assert np.max(np.abs(audio))>.2 and np.isfinite(audio).all()
    print(json.dumps({'passed':True,'cases_checked':32}))


if __name__=='__main__':main()

