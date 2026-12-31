from pathlib import Path
import sys,json,tempfile

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import planner

def main():
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        try:
            planner.ordered(tmp)
            raise AssertionError("empty folder")
        except ValueError:pass
        for n in ['10.png','2.JPG','1.webp','script.txt']:(tmp/n).touch()
        assert [p.name for p in planner.ordered(tmp)]==['1.webp','2.JPG','10.png']
    cues=[dict(text='甲',start=0,end=1.2),dict(text='乙',start=1.2,end=4)]
    assert [p['start'] for p in planner.plan([{},{}],cues,4)['parts']]==[0,1.2]
    assert len(planner.plan([{},{},{}],cues,4)['parts'])==3
    assert 'contain' in (root/'templates/draw.js').read_text(encoding='utf8')
    print(json.dumps(dict(passed=True,cases=5)))

if __name__=='__main__':main()
