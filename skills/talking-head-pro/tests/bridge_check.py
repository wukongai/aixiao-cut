"""Offline contract test using only geometric foreground/mattes. This is not a provider test."""
import sys,tempfile,json,subprocess as sp,wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import bridge
from source import read,save,sha
passed=[]
def ok(k,x):
    if not x:raise AssertionError(k)
    passed.append(k)
def reject(k,fn):
    try:fn()
    except ValueError:passed.append(k);return
    raise AssertionError(k)
with tempfile.TemporaryDirectory() as td:
    root=Path(td);p=root/'timed';p.mkdir()
    with wave.open(str(p/'voice.wav'),'wb') as h:
        h.setparams((1,2,48000,0,'NONE',''));h.writeframes(bytes(96000))
    voice=sha(p/'voice.wav')
    with (p/'captions.srt').open('x') as h:h.write('1\n00:00:00,000 --> 00:00:01,000\n调试\n\n')
    save(p/'timeline.json',dict(voice_sha=voice,frames=25,ms=1000,shots=[dict(chapter=1,first_frame=0,end_frame=25)]))
    for kind,bg,fg,fps in [('green','0x00ff00','red',25),('mask','black','white',25),('bad','black','red',25),('wrong','0x00ff00','red',24)]:
        params=f'color=c={bg}:s=720x900:r={fps}:d=1,drawbox=x=217:y=74:w=286:h=410:c={fg}:t=fill,drawbox=x=128:y=472:w=464:h=428:c={fg}:t=fill'
        sp.run(['ffmpeg','-v','error','-n','-f','lavfi','-i',params,'-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(root/(kind+'.mp4'))],check=True)
    bridge.export(root,root/'job')
    ok('默认仅离线',read(root/'job/job.json')['transport']=='offline')
    ok('原声完整',voice==sha(root/'job/voice.wav'))
    for key,mask in [('green',None),('bad',root/'mask.mp4')]:
        out=root/key;result=bridge.accept(root,out,root/(key+'.mp4'),voice,'内部几何测试',provider='local',mask=mask)
        ok('遮罩 '+key,len(result['coverage'])==17)
        obj=bridge.External(out);a=obj.draw(11,.65,.25);b=obj.draw(3,.29,.05,True,True);obj.close()
        ok('任意帧 '+key,a[0,0,3]<20 and a[298,376,3]>250 and b.shape[0]==334)
    for file,identity,rights in [('wrong',voice,'内部几何测试'),('bad',voice,'内部几何测试'),('green','x','内部几何测试'),('green',voice,'')]:
        reject('拒绝错配 '+file+str(len(identity))+str(len(rights)),lambda:bridge.accept(root,root/'reject',root/(file+'.mp4'),identity,rights,provider='local'))
    with (root/'green/talent.mp4').open('ab') as h:h.write(b'X')
    reject('篡改回传',lambda:bridge.check(root,root/'green'))
    import chapter_render
    live=root/'live';(live/'timed').mkdir(parents=True)
    d=read(p/'timeline.json');d['recording']='camera1'
    save(live/'timed/timeline.json',d)
    reject('原片禁止导出',lambda:bridge.export(live,live/'handoff'))
    reject('原片禁止导入',lambda:bridge.accept(live,live/'out',root/'bad.mp4',voice,'不可替换'))
    cfg=dict(type='recording',original='camera1',kind='recording')
    chapter_render.cast(d,cfg)
    reject('防止渲染换角',lambda:chapter_render.cast(d,dict(type='external')))
    reject('防止套入录制图像',lambda:chapter_render.cast({},cfg))
    reject('拒绝异源表演',lambda:chapter_render.cast(d,dict(cfg,original='camera2')))
print(json.dumps(dict(passed=len(passed),tests=passed),ensure_ascii=False,indent=2))
