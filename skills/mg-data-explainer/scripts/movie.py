"""Build a seekable local composition, check glyph geometry, export with HyperFrames."""
from pathlib import Path
from style import ROOT,ensure,read,write
import json
import shutil
import subprocess as sp

def compose(out,story,style,timing,legacy=False):
    w,h=(1920,1080) if style['ratio']=='16:9' else (1080,1920)
    p=out/'picture';p.mkdir()
    data=dict(timing,story=story,style=style,width=w,height=h,scene_type=style['scene_type'])
    if legacy:data['legacy_visual']=True
    write(out/'project.json',dict(schema=1,skill='mg-data-explainer',**data))
    if story['kind']=='spatial':
        from spatial import prepare
        prepare(out, data)
        return
    js=['params','brush','stage','geo','world','charts','motion']
    (p/'params.js').write_text('const DATA='+json.dumps(data,ensure_ascii=False,allow_nan=False)+';const STYLE=DATA.style;',encoding='utf-8')
    for f in js[1:]:shutil.copyfile(ROOT/'assets'/(f+'.js'),p/(f+'.js'))
    tags=''.join(f'<script src="{f}.js"></script>' for f in js)
    page=f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>数据与原理动画</title>
<style>*{{margin:0}}body,main,canvas{{width:{w}px;height:{h}px;display:block;overflow:hidden}}</style></head>
<body><main id="mg" data-composition-id="mg" data-width="{w}" data-height="{h}" data-start="0" data-duration="{timing['duration']}"><canvas width="{w}" height="{h}"></canvas></main>
{tags}<script>window.__timelines=window.__timelines||{{}};window.__timelines.mg=timeline;paint(0);</script></body></html>'''
    (p/'index.html').write_text(page,encoding='utf-8')

def verify(out,proof_only=False):
    data=read(out/'project.json')
    if data['story']['kind']=='spatial':
        from spatial import render
        return render(out, data, True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(headless=True)
        page=b.new_page(viewport=dict(width=data['width'],height=data['height']))
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((out/'picture/index.html').resolve().as_uri())
        page.evaluate('document.fonts.ready')
        ensure(not errors,'渲染异常 '+str(errors[:2]))
        if not (out/'proof.jpg').exists():
            import base64
            jpg=page.evaluate("""()=>{
              const thumb=document.createElement('canvas'),k=320/W;
              thumb.width=1280;thumb.height=Math.round(H*k)*3;
              const g=thumb.getContext('2d');
              for(let i=0;i<12;i++){
                paint((i+.45)*duration/12);
                g.drawImage(ctx.canvas,i%4*320,Math.floor(i/4)*Math.round(H*k),320,Math.round(H*k));
              }
              return thumb.toDataURL('image/jpeg',.95)
            }""")
            (out/'proof.jpg').write_bytes(base64.b64decode(jpg.split(',')[1]))
        report=page.evaluate("""(step)=>{
          let limits=[W,H,0,0],n=0,bad=[],frames=0;
          ctx.font='600 48px '+zh;
          const glyphs=[...'中科数这一'].map(k=>{let m=ctx.measureText(k);return [m.width,m.actualBoundingBoxLeft,m.actualBoundingBoxAscent,m.actualBoundingBoxDescent].join()});
          for(let f=0;f<DATA.frames;f+=step){
            frames++;
            window.trackBounds=[];paint(f/30);
            if(!window.trackBounds.length)throw Error('缺少文字');
            for(const [s,x,y,r,d] of window.trackBounds){
              limits=[Math.min(x,limits[0]),Math.min(y,limits[1]),Math.max(r,limits[2]),Math.max(d,limits[3])];
              n++;
              if(x<W*.055||y<H*.15||r>W*.85||d>H*.78||![x,y,r,d].every(Number.isFinite)){
                if(bad.length<6)bad.push([f,s,x,y,r,d])
              }
            }
          }
          return {frames,limits,labels:n,bad,chinese:new Set(glyphs).size>1}
        }""",15 if proof_only else 1)
        b.close()
    ensure(not errors and not report['bad'] and report['chinese'],'字体或手机安全区未通过 '+str(report))
    print('画面核验',report,flush=True)
    if not proof_only and not (out/'bounds.json').exists():write(out/'bounds.json',report)
    return report

def run(out,hf=None):
    ensure(not (out/'film.mp4').exists() and not (out/'silent.mp4').exists() and not (out/'composite.mp4').exists(),'已有成片，请另存工程')
    data=read(out/'project.json')
    if data['story']['kind']=='spatial':
        from spatial import render
        report=render(out,data,False)
        return validate_film(out,data,report,out/'composite.mp4')
    # Only resolve the installed binary, never treat text or a project field as a command.
    installed=shutil.which('hyperframes')
    candidates=([Path(installed)] if installed else [])+list((Path.home()/'.npm/_npx').glob('*/node_modules/.bin/hyperframes'))
    known=[p for p in candidates if p.is_file() and p.name=='hyperframes']
    ensure(known,'未找到本地 HyperFrames，请先确认可用的 CLI')
    if hf:
        known=[p for p in known if p.resolve()==Path(hf).resolve()]
        ensure(known,'只使用已安装的 HyperFrames')
    hf=str(known[0])
    report=verify(out)
    data=read(out/'project.json')
    with (out/'render.log').open('a',encoding='utf-8') as log:
        sp.run([hf,'render','picture','--fps','30','--workers','3','--quality','high',
                '--no-browser-gpu','--crf','15','--strict','--output','silent.mp4'],cwd=out,
                stdout=log,stderr=sp.STDOUT,check=True)
    target=out/'composite.mp4'
    sp.run(['ffmpeg','-nostdin','-v','error','-n','-i',str(out/'silent.mp4'),'-i',str(out/'narration.wav'),
            '-map','0:v:0','-map','1:a:0','-map_metadata','-1','-c:v','copy','-c:a','aac','-ar','48000',
            '-b:a','192k','-af','apad,atrim=end_sample='+str(data['frames']*1600),'-movflags','+faststart',str(target)],check=True)
    validate_film(out,data,report,target)

def validate_film(out,data,report,target):
    v,a=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(target)]))['streams']
    ensure((v['width'],v['height'],int(v['nb_frames']),v['codec_name'],a['codec_name'])==
           (data['width'],data['height'],data['frames'],'h264','aac') and
           abs(float(a['duration'])-data['duration'])<.005,'输出帧数、画幅或音画时长不符')
    sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(target),'-f','null','-'],check=True)
    write(out/'verified.json',dict(seconds=data['duration'],ratio=data['style']['ratio'],video='H.264',audio='AAC',checks=report))
    target.rename(out/'film.mp4')
    print(out/'film.mp4',flush=True)
