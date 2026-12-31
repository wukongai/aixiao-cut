from pathlib import Path
import sys,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from run import prepare
data=prepare()
assert data['matched_skill']=='auto-screen-demo' and data['needs']=='goal' and data['question']
for t in ['paper','dark','course']:
    v=json.loads((root/'templates'/(t+'.yaml')).read_text(encoding='utf-8'))
    assert v['family']==t and v['skill']==data['matched_skill']
    assert v['canvas']['width']*v['canvas']['height']==1080*1920
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid input accepted')
from trace import check
step=dict(before=0,at=.4,end=1.3,index=1,rect=[1,2,15,12],verified=True)
good=dict(width=320,height=240,verified=True,frames=[[0,'initial.jpg'],[1.4,'final.jpg']],moves=[[.01,34,75]],actions=[step])
assert check(good)==[step]
for delta in [dict(verified=False),dict(actions=[dict(step,verified=False)]),dict(actions=[dict(step,end=.1)]),dict(frames=[[0,'../bad.jpg'],[2,'a.jpg']]),dict(moves=[]),dict(frames=[[0,'a.jpg'],[1,'b.jpg']])]:
    reject(lambda:check(dict(good,**delta)))
print(json.dumps({'passed':True,'cases':11}))
