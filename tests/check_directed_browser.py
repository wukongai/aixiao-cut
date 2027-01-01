"""Small isolated browser integration test. Run with the local Playwright interpreter."""
from pathlib import Path
import sys
import tempfile
import wave
from PIL import Image
from playwright.sync_api import Error
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.direction import brief, BOARD, MG
from engine.directed_render import Director, render


def test_browser(root):
    audio=root/"silence-for-tests-only.wav"
    with wave.open(str(audio),"wb") as w:
        w.setparams((1,2,16000,0,"NONE",""))
        w.writeframes(bytes(57600))
    draft=dict(lines=["点。","线。","面。"],cuts=[0,.6,1.2,1.8],scenes=[
        dict(start=i,write=c,why="逐项比较",action="出现关键字和相应图形") for i,c in enumerate("点线面")])
    def draw(q,program,out,preview=True):
        return render(q,Director(q["cut_id"],program),root/out,preview=preview)
    board="用白板手绘科普风做竖屏视频：点。线。面。"
    x=brief(BOARD,board,draft,audio)
    blue=brief(BOARD,board,draft,audio,changes=["只把第二页字幕改成蓝色"])
    assert blue["palettes"][1]["sub"]=="#2563DB" and x["cut_id"]==blue["cut_id"]
    science=brief(MG,"用 MG 做原理解说科普动画：点。线。面。",draft,audio)
    pen="({g,i,write,item,P})=>{write(item.write,510,765,152,1,P.ink);g.fillRect(222+i,533,61,76)}"
    draw(x,pen,"base")
    draw(blue,pen,"blue")
    draw(x,pen,"restored")
    for j in range(3):
        p=f"cue-{j}.jpg"
        assert (root/"base"/p).read_bytes()==(root/"restored"/p).read_bytes()
        assert ((root/"blue"/p).read_bytes()==(root/"base"/p).read_bytes()) == (j!=1)
    def count_blue(prefix):
        im=Image.open(root/prefix/"cue-1.jpg").crop((200,1330,850,1490)).convert("RGB")
        return sum(b>145 and b-r>65 for r,g,b in im.getdata())
    assert count_blue("blue")>100 and count_blue("base")==0
    for q,src,title,why,preview in [
        (x,pen.replace("write(item","g.translate(-800,0);write(item"),"translation","文字越界",True),
        (science,"()=>{}","blank","只有底色",True),
        (science,"({g})=>{g.fillStyle='#e54';g.fillRect(100,300,220,190)}","still","全片画面静止",False)
    ]:
        try:
            draw(q,src,title,preview)
        except (Error, ValueError) as ex:
            assert why in str(ex),str(ex)
        else:
            raise AssertionError(title)
        assert not (root/title/"film.mp4").exists()
    print("PASS: page-local subtitle colour, unchanged neighbours, restore, bounds after translation, blank and still rejection")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as home:
        test_browser(Path(home))
