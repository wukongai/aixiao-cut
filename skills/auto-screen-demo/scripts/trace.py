"""Validate the recorder's monotonic frame, action and pointer clocks."""
from pathlib import Path
from math import isfinite

def check(obj):
    def ok(condition,msg):
        if not condition:raise ValueError(msg)
    def num(v):
        return isinstance(v,(float,int)) and not isinstance(v,bool) and isfinite(v)
    steps=obj.get('actions',[])
    ok(obj.get('verified') is True and steps and steps[-1].get('verified') is True,'缺少录屏或未验证最后一步')
    w,h=obj.get('width'),obj.get('height')
    ok(num(w) and num(h) and min(w,h)>0,'录屏尺寸不正确')
    end=0
    for i,a in enumerate(steps,1):
        before,at,until=a.get('before'),a.get('at'),a.get('end')
        ok(i==a.get('index') and all(map(num,(before,at,until))) and end<=before<=at<until,'缺少或颠倒操作步骤')
        l,t,r,b=a.get('rect',[])
        ok(all(map(num,(l,t,r,b))) and 0<=l<r<=w and 0<=t<b<=h,'控件超出录屏范围')
        end=until
    frames=obj.get('frames',[])
    moves=obj.get('moves',[])
    ok(len(frames)>=2*len(steps) and (moves or obj.get('kind') in ('desktop-archive','desktop-window')),'缺少连续画面或光标')
    for track in [frames,moves]:
        last=0
        for row in track:
            ok(num(row[0]) and row[0]>=last,'帧或光标时间异常')
            last=row[0]
    ok(frames[0][0]<=steps[0]['at'] and frames[-1][0]>=end-.1,'录屏未覆盖结果')
    for _,x,y in moves:ok(num(x) and num(y),'光标数据错误')
    for _,key in frames:
        ok(isinstance(key,str) and Path(key).name==key and key.endswith('.jpg') and chr(92) not in key,'帧文件名不安全')
    return steps
