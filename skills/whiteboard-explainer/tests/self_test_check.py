from pathlib import Path
import sys,json,tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import planner

def main():
    glyphs=planner.load_data()['glyphs']
    assert len(glyphs)>=9500 and len(glyphs['三'])==3
    words=['确定目标','留出时间','完成打勾','种子发芽']
    cues=[dict(text=w,start=i*2,end=i*2+2) for i,w in enumerate(words)]
    data=planner.plan(cues,'16:9',glyphs)
    assert [p['icon'] for p in data['parts']]==['target','clock','check','sprout']
    assert [p['start'] for p in data['parts']]==[0,2,4,6]
    assert len(data['scenes'])==2 and data['stroke_count']>30
    try:
        planner.plan(cues,'9:16',{})
        raise AssertionError("unknown")
    except ValueError: pass
    print(json.dumps(dict(passed=True,cases=5)))

if __name__=='__main__':main()
