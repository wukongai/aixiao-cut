"""Offscreen rendering tests with disposable fixtures. No UI input, browser capture, music or account."""
from pathlib import Path
import json
import sys
import tempfile
import wave
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, Error
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from engine.direction import brief,PPT,MG
from engine.directed_render import Director,render
sys.path.insert(0,str(root/"skills/story-book-motion/scripts"))
from story_data import scene,visual_plan,reframe
from story_render import make_project


def test_render(out):
    with wave.open(str(out/"test.wav"),"wb") as w:
        w.setparams((1,2,16000,0,"NONE",""))
        w.writeframes(bytes(57600))
    lines=["先找支点。","两边加力。","保持平衡。"]
    deck=dict(lines=lines,cuts=[0,.6,1.2,1.8],scenes=[
        dict(start=i,why="看受力点",focus=x,action="按受力位置偏转",**({"write":"力"} if i==2 else {}))
        for i,x in enumerate(["支点","位置","平衡"])])
    def film(doc,source,name,preview=False):
        return render(doc,Director(doc["cut_id"],source),out/name,preview=preview)
    ppt=brief(PPT,"用 ppt-motion-course 的浅米白学院微课风，把下面这段干货做成视频："+"".join(lines),
              deck,out/"test.wav",changes=["只把第三页换成白板手绘风"])
    assert ppt["framesize"]==[1920,1080] and ppt["palettes"][2]["style"]=="B"
    film(ppt,"""({g,P,scene,progress,write})=>{
       g.save();g.translate(822,444);g.rotate(scene===1?.4*progress:0);
       g.fillStyle=P.ink;g.fillRect(-330,-9,660,18);g.restore();
       if(P.style==='B')write('力',764,590,96,1,P.ink);
       g.fillStyle=P.accent;g.fillRect(670+90*progress,314,44,90)
    }""","lesson")
    # Same layout and voice, change one border, change one medium, then restore.
    from copy import deepcopy
    plain=deepcopy(deck)
    plain["scenes"][2].pop("write")
    def slide(plan,edits):
        return brief(PPT,"用 ppt-motion-course 的浅米白学院微课风："+"".join(lines),
                     plan,out/"test.wav",changes=edits)
    border="只把第二页框选线改成蓝色"
    mark="只把第三页换成白板手绘风"
    base=slide(plain,[])
    blue=slide(plain,[border])
    board=slide(deck,[border,mark])
    back=slide(plain,[border,mark,"恢复原样"])
    assert base["audio"]==blue["audio"]==board["audio"]==back["audio"]
    assert base["cut_id"]==blue["cut_id"]==back["cut_id"]
    paint="""({g,P,progress,write})=>{
        g.fillStyle=P.accent;g.fillRect(566,382,144+132*progress,89)
        g.strokeStyle=P.edge;g.lineWidth=16;g.strokeRect(521,332,383,190)
        if(P.style==='B')write('力',775,606,96,1,P.ink)
    }"""
    for name,d in (("base",base),("blue",blue),("board",board),("back",back)):
        film(d,paint,name,True)
    film(base,paint.replace("g.fillRect(566,382,144+132*progress,89)",
                            "g.beginPath();g.arc(705,431,47+progress*28,0,7);g.fill()"),"alternate",True)
    for j in range(3):
        def image(name):return (out/name/f"cue-{j}.jpg").read_bytes()
        assert image("base")==image("back") and image("base")!=image("alternate")
        assert (image("base")==image("blue"))==(j!=1)
        assert (image("blue")==image("board"))==(j!=2)
    print("PPT re-direction, page 2 border, page 3 board and restore verified by pixel payloads")
    data=dict(source="测试仪读数",unit="毫米",series=["间隙"],rows=[["早",-2],["中",0],["晚",4.5]])
    chart=dict(lines=["清晨略低。","中间归零。","傍晚升高。"],cuts=deck["cuts"],scenes=[
        dict(start=0,why="观察零点",action="依次连起三次测量值")],data=data)
    d=brief(MG,"用 MG 做数据可视化动态图表，商业浅白财经风："+"".join(chart["lines"]),chart,out/"test.wav")
    js="""({table,point,fact,g,progress,P})=>{
      g.font='bold 52px sans-serif';g.fillStyle=P.ink;g.textAlign='center';
      for(let i=0;i<table.rows.length;i++){
        let p=point(i,0),x=240+210*i,y=1050-p.level*390;
        g.fillRect(x-8,y,16,20+40*progress);fact(i,0,x,y-18);g.fillText(p.label,x,1180)
      }
    }"""
    film(d,js,"chart")
    assert json.loads((out/"chart/project.json").read_text())["scene_type"]=="chart"
    for i,bad in enumerate(["g.fillText('12',x,y)","if(i<2)fact(i,0,x,y-18)",
                            "g.save();g.translate(x,y);g.scale(0,1);fact(i,0,0,0);g.restore()",
                            "g.save();g.translate(x,y);g.scale(.01,1);fact(i,0,0,0);g.restore()",
                            "g.save();g.globalAlpha=.67;g.fillStyle='rgba(0,0,0,.67)';fact(i,0,x,y);g.restore()"]):
        try:
            film(d,js.replace("fact(i,0,x,y-18)",bad),"fail"+str(i),True)
        except (ValueError,Error) as e:
            assert ("数值" in str(e)),e
        else:
            raise AssertionError("unbound or missing number accepted")
    print("PPT & MG 2 x 54 frames, unbound, missing, collapsed and faded values rejected")


def test_camera(out):
    images=[]
    for i in range(4):
        image=Image.new("RGB",(648,1024),(32+40*i,36,70))
        ImageDraw.Draw(image).rectangle((96,64,210,900),fill=(171,213,90))
        f=out/f"{i}.png"
        image.save(f)
        images.append(f)
    looks=[scene("B",i) for i in range(4)]
    script=dict(lines=list("正反左右"))
    frames=visual_plan(script,looks,images)["frames"]
    points=[[0,1.3,0,.5],[.27,1.3,1,.5],[.6,1.3,1,.5],[1,1.3,0,.5]]
    tracks={str(i+1):dict(key=f["key"],why="先找边缘再停住",points=points) for i,f in enumerate(frames)}
    new=reframe(looks,images,script["lines"],tracks)
    dst=out/"story"
    dst.mkdir()
    make_project(dict(cuts=[0,3,6,9,12],cues=[]),new,images,dst)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            page=browser.new_page(offline=True)
            page.goto((dst/"index.html").as_uri())
            page.evaluate("window.readyArt")
            def sample(t):
                page.evaluate("t=>{page(0,t,1)}",t)
                return page.locator("canvas").screenshot()
            assert sample(.01)!=sample(1.3)==sample(1.7)
            print("Camera changed framing then held identical pixels")
        finally:
            browser.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        test_render(Path(d))
        test_camera(Path(d))

