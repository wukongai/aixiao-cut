"""Draw the actual analytical layer before/after each word across adjacent statements."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import numpy as np,cv2,structures,figures
cv2.setNumThreads(1)
def panel(s,ms):
    a=np.zeros((1080,1920,3),np.uint8);a[:]=[34,24,13]
    figures.graphic(a,s,ms,230,1460,.5)
    return a
def draw(t):
    lines=[dict(id=str(i),text=txt,chapter=1) for i,txt in enumerate(t.split(' '))]
    group={};structures.extend(lines,group)
    assert len(group)==len(lines)
    shots=[dict(figure=f,graphic=f['kind'],start=0,stop=2600,show=[None if v is None else 650 for v in f['cues']]) for f in group.values()]
    return [(panel(r,0),panel(r,2500)) for r in shots]
checks=[];summary=[]
for t in ('原有九十张。 卖出三十张。 送走十张。 剩下五十张。','工厂把玩具送到仓库。 仓库把玩具交给商店。 商店把玩具交给顾客。','书籍占百分之五十。 唱片占百分之三十。 杂志占百分之二十。'):
    frames=draw(t)
    for i,(before,after) in enumerate(frames):
        delta=np.count_nonzero(cv2.absdiff(before,after))
        assert delta>3000
        checks.append(int(delta))
        if i:
            diff=np.count_nonzero(cv2.absdiff(frames[i-1][1],before))
            assert diff<2500,diff
            checks.append(int(diff))
    summary.append(np.hstack([cv2.resize(frames[i][1],(480,270),interpolation=cv2.INTER_AREA) for i in (0,1,-1)]))
u=draw('原有九十张。 卖出三十张。 送走二十张。 剩下四十张。')
v=draw('原有九十张。 卖出三十张。 送走十张。 剩下五十张。')
assert np.array_equal(u[1][1],v[1][1]) and not np.array_equal(u[-1][1],v[-1][1])
checks.append(1)
if len(sys.argv)>1:
    with open(sys.argv[1],'xb') as h:h.write(cv2.imencode('.jpg',np.vstack(summary))[1].tobytes())
print(json.dumps(dict(passed=len(checks),channel_changes=checks)))
