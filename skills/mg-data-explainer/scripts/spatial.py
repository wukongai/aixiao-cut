"""Local spatial renderer. Code comes only from this package, never from a project."""
from pathlib import Path
import math
import subprocess as sp
import tempfile
import sys
import re
from style import ROOT, T, default, ensure, write, style_only

SRC=ROOT/'assets'/'spatial'

def validate_motion(s):
    n=len(s['lines'])
    ensure(s['motion'] in ('particles','lattice'),'先核对需要的空间结构，其他题材请按内容设计新动作')
    b=s.get('phases')
    ensure(isinstance(b,list) and len(b)==n+1 and all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=19 for v in b)
           and all(x<y for x,y in zip(b,b[1:])),'必须按字幕指定递增的动作进度')
    prev=0
    for item in s.get('headings',[]):
        ensure(isinstance(item,list) and len(item) in (4,6) and 0<=prev<=item[0]<item[1]<=19 and
               all(isinstance(x,str) and len(x)<=23 for x in item[2:]),'请按时间顺序核对三维标题')
        prev=item[1]

def storyboard(data):
    s=data['story'];validate_motion(s)
    p=style_only(data['style'])
    ensure(p['scene_type']=='explain','三维原理动画需要原理解说科普动画类型')
    base=default(p['code'])['palette'];looks=[]
    # Keep the native appearance for the approved looks. Switching color grades
    # never selects another geometry, camera path or timing.
    original='ice' if s['motion']=='lattice' else 'amber'
    grade=T[p['code']]['spatial_tone'] if not p.get('original_tone') else original
    for i in range(len(s['lines'])):
        local=p['local'].get(str(i+1),{})
        info={'speed':local.get('speed',p['speed'])}
        if grade!=original:
            info['accent']=[.39,.85,1.] if grade=='ice' else [1.,.72,.35]
        for key in ('accent','bg','ink'):
            v=local.get(key,p['palette'][key])
            if v!=base[key] or key in local:
                info[key]=[x/255 for x in bytes.fromhex(v[1:])]
        looks.append(info)
    return dict(motion=s['motion'],looks=looks,beats=s['phases'],wide=p['ratio']=='16:9',
                headings=s.get('headings',[[0,19,'',s['title']]]),**{k:data[k] for k in ('cues','frames','duration')})

def prepare(out,data):
    write(out/'picture'/'motion.json',storyboard(data))

def compiler(exe):
    ensure(sys.platform=='darwin','此三维动作需要支持 Metal 的 macOS，本机不可用时请先确认其他表现方式')
    args=['clang++','-O3','-std=c++17','-fobjc-arc','-Wno-deprecated-declarations']
    for lib in ('Foundation','Metal','MetalPerformanceShaders','CoreGraphics','CoreText'):
        args+=['-framework',lib]
    sp.run([*args,'kino.mm','-o',str(exe)],cwd=SRC,check=True)

def render(out,data,proof):
    out=out.absolute()
    w,h=data['width'],data['height']
    ensure((w,h)==((1920,1080) if data['style']['ratio']=='16:9' else (1080,1920)),'请核对画幅')
    count=data['frames']
    ensure(type(count) is int and 1<=count<=108000 and abs(count/30-data['duration'])<.001,'请核对帧数')
    with tempfile.TemporaryDirectory(prefix='mg-motion-') as tmp:
        work=Path(tmp);exe=work/'draw';compiler(exe)
        job=storyboard(data)
        write(work/'motion.json',job)
        cmd=[str(exe),str(work/'motion.json')]
        ff=['ffmpeg','-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','bgra','-s',f'{w}x{h}','-r','30','-i','pipe:0']
        if proof:
            cmd += [str((i+.5)*data['duration']/12) for i in range(12)]
            ff += ['-vf','scale=320:-2,tile=4x3','-frames:v','1','-q:v','2',str(work/'proof.jpg')]
        else:
            ff += ['-i',str(out/'narration.wav'),'-map','0:v:0','-map','1:a','-map_metadata','-1',
                   '-vf','scale=out_color_matrix=bt709:flags=lanczos+accurate_rnd,format=yuv420p',
                   '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                   '-c:v','libx264','-profile:v','high','-level','4.1','-crf','17' if job['motion']=='particles' else '15',
                   '-preset','fast','-threads','8','-g','60','-bf','3','-c:a','aac','-ar','48000','-b:a','192k',
                   '-af','apad,atrim=end_sample='+str(count*1600),'-movflags','+faststart',str(out/'composite.mp4')]
        with (work/'render.log').open('wb') as log,sp.Popen(cmd,cwd=SRC,stdout=sp.PIPE,stderr=log) as worker:
            try:result=sp.run(ff,stdin=worker.stdout)
            finally:worker.stdout.close()
            rc=worker.wait()
        details=(work/'render.log').read_text()
        ensure(rc==0 and result.returncode==0,'三维渲染未完成 '+details[-280:])
        bound=re.search(r'limits (\d+) (\d+) (\d+) (\d+)',details)
        ensure(bound,'缺少安全区记录')
        limits=list(map(int,bound.groups()))
        ensure(w*.055<=limits[0]<limits[2]<=w*.85 and h*.15<=limits[1]<limits[3]<=h*.78,'三维文字超出安全区')
        report=dict(limits=limits,frames=12 if proof else count,bad=[],motion=job['motion'])
        if not proof:write(out/'bounds.json',report)
        if proof and not (out/'proof.jpg').exists():
            with (out/'proof.jpg').open('xb') as f:f.write((work/'proof.jpg').read_bytes())
        print(report,flush=True)
        return report
