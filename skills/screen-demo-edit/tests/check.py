from pathlib import Path
import sys,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from run import prepare
data=prepare()
assert data['matched_skill']=='screen-demo-edit' and data['needs']=='recording' and data['question']
for t in ['paper','dark','course']:
    v=json.loads((root/'templates'/(t+'.yaml')).read_text(encoding='utf-8'))
    assert v['family']==t and v['skill']==data['matched_skill']
    assert v['canvas']['width']*v['canvas']['height']==1080*1920
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid input accepted')
from timeline import cuts,retime,map_time
edit=cuts(9,[(2,5)],.2,[(3,4)])
assert len(edit)==3 and abs(edit[-1][-1]-7.4)<1e-6
assert abs(map_time(3.5,edit)-2.7)<1e-6
assert abs(map_time(6.4,edit,True)-8)<1e-6
assert retime([[1,1.4,'原声'],[2.3,2.5,'等待'],[6,6.9,'结果']],edit)==[[1.,1.4,'原声'],[4.4,5.3,'结果']]
assert cuts(2,[(.1,.3)])==[[0,2,0,2]]
reject(lambda:cuts(2,[(0,2)],.1))
reject(lambda:retime([[2.5,2.8,'等待']],edit))
print(json.dumps({'passed':True,'cases':11}))
