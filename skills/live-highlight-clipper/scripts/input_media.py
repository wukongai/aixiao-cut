"""原片转写和画面取证，仅使用本机。"""
from __future__ import annotations
import argparse, json, hashlib, math, os, re, shutil, subprocess as sp, tempfile
from pathlib import Path
from difflib import SequenceMatcher

def require(ok, msg):
    if not ok: raise ValueError(msg)

def dump(p, obj):
    with Path(p).open('x',encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def run(args, **kw):
    return sp.run([str(x) for x in args],stdin=sp.DEVNULL,check=True,**kw)

def info(p):
    m=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries',
        'format=duration:stream=codec_type,width,height,duration,codec_name','-of','json',str(p)]))
    v=next((s for s in m['streams'] if s['codec_type']=='video'),None)
    a=next((s for s in m['streams'] if s['codec_type']=='audio'),None)
    require(v and a, '缺少音轨或有效画面')
    return dict(seconds=float(m['format']['duration']),width=v['width'],height=v['height'],
                video=v['codec_name'],audio=a['codec_name'],delay=abs(float(v.get('duration',0))-float(a.get('duration',0))))

def stamp(t):
    ms=round(t*1000)
    return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'

def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def fonts():
    from PIL import ImageFont
    choices=[*map(str,Path('/System/Library/AssetsV2').glob('com_apple_MobileAsset_Font8/*/AssetData/PingFang.ttc')),
             '/System/Library/Fonts/STHeiti Medium.ttc','C:/Windows/Fonts/msyhbd.ttc',
             '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc']
    path=next((x for x in choices if x and Path(x).is_file()),None)
    require(path,'需要可用的中文字体')
    def get(sz,serif=False):
        song=Path('/System/Library/Fonts/Supplemental/Songti.ttc')
        if serif and song.exists():return ImageFont.truetype(str(song),sz,0)
        idx=11 if 'PingFang' in path else 2 if 'NotoSansCJK' in path else 0
        try:return ImageFont.truetype(path,sz,idx)
        except OSError:return ImageFont.truetype(path,sz)
    return get



import sys
from collections import Counter
def simplify(strings):
    """macOS 使用系统 ICU 在本机转换简体，保留未改动的原转写。"""
    texts=[x.strip() for x in strings]
    if sys.platform!='darwin' or not re.search('[麼這發與聽們話個嗎機錄為國價學問說擇頭兒時場]', ''.join(texts)):
        return texts
    return convert(texts,b'Traditional-Simplified')

def convert(texts,method):
    try:
        import ctypes as ct
        lib=ct.CDLL('/usr/lib/libicucore.A.dylib')
        v=ct.c_void_p; n=ct.c_int32; ptr=ct.POINTER(n)
        start=lib.utrans_open
        start.restype=v;start.argtypes=[ct.c_char_p,n,v,n,v,ptr]
        apply=lib.utrans_transUChars;apply.restype=None;apply.argtypes=[v,v,ptr,n,n,ptr,ptr]
        close=lib.utrans_close;close.restype=None;close.argtypes=[v]
        status=n(0)
        obj=start(method,0,None,0,None,ct.byref(status))
        if not obj or status.value>0:return texts
        try:
            ret=[]
            for raw in texts:
                bytestr=raw.encode('utf-16-le');count=n(len(bytestr)//2);limit=n(count.value)
                cap=count.value*3+40; buf=ct.create_string_buffer(bytestr,cap*2)
                status=n(0);apply(obj,buf,ct.byref(count),cap,0,ct.byref(limit),ct.byref(status))
                ret.append(raw if status.value>0 else buf.raw[:2*count.value].decode('utf-16-le'))
            return ret
        finally:close(obj)
    except (OSError,AttributeError,UnicodeError):return texts


from PIL import Image,ImageStat,ImageChops
from statistics import median
def model_root():
    return Path.home()/'Library/Caches/live-highlight-clipper/asr-v1'

def speech_model():
    default=model_root()/'ggml-large-v3-turbo-q5_0.bin'
    if not default.is_file():default=Path('~/.local/share/aixiao-cut/whisper/ggml-small.bin')
    return default.expanduser()

def outfits(f,faces):
    # 仅记录衣服区域中位色与站位，不做身份识别，不保存人脸图像。
    if not faces:return []
    colors=[]
    with Image.open(f) as im:
        w,h=im.size
        for x,y,bw,bh in sorted(faces):
            if bw<.075 or y+bh*2.45>.88:continue
            region=im.crop((round(max(0,x+.07*bw)*w),round((y+1.62*bh)*h),
                            round(min(1,x+.93*bw)*w),round((y+2.43*bh)*h)))
            colors.append(dict(x=round(x+bw/2,3),y=y,c=[round(i) for i in ImageStat.Stat(region.convert('RGB')).median]))
    return colors

def vision(src,out,meta):
    interval=3 if meta['seconds']>3600 else 2
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);stills=p/'frames';stills.mkdir()
        run(['ffmpeg','-v','error','-nostdin','-threads','8','-n','-i',src,'-an','-vf',
            f'fps=1/{interval}:round=near,scale=480:-2:flags=bicubic','-q:v','3',stills/'%06d.jpg'])
        data={};engine='color'
        try:
            swift=Path(__file__).with_name('inspect.swift')
            r=run(['swift','-module-cache-path',Path(tempfile.gettempdir())/'clipper-swift-modules',swift,stills],
                  capture_output=True,text=True,timeout=max(450,int(meta['seconds']*.35)))
            for s in r.stdout.splitlines():
                item=json.loads(s);data[item['i']]=item
            if any('faces' in v for v in data.values()):engine='vision'
        except (ValueError,OSError,sp.SubprocessError) as e:print('本机视觉不可用',type(e).__name__,flush=True)
        frames=[];prev=None
        for i,f in enumerate(sorted(stills.glob('*.jpg'))):
            with Image.open(f) as im:thumb=im.convert('RGB').resize((24,36))
            band=thumb.crop((0,2,24,13))
            rgb=[round(x) for x in ImageStat.Stat(band).median]
            move=0 if prev is None else round(sum(ImageStat.Stat(ImageChops.difference(thumb,prev)).mean)/3,1)
            prev=thumb
            rec=data.get(i,{})
            faces=[box for box in rec.get('faces',[]) if box[2]>.06 and box[1]+box[3]*.5>.18]
            lines=[v for v in rec.get('lines',[]) if v['box'][1]<.68]
            frames.append(dict(t=round(min(meta['seconds'],i*interval+interval*.5),2),rgb=rgb,faces=faces,
                              move=move,lines=lines,outfits=outfits(f,faces)))
        require(frames and abs(len(frames)*interval-meta['seconds'])<interval+1,'抽帧未覆盖整场')
    result=dict(engine=engine,interval=interval,frames=frames)
    dump(out/'画面.json',result)
    print('自动抽帧',len(frames),'视觉',engine,flush=True)
    return result

def gap(x,y):
    return max(abs(a-b) for a,b in zip(x,y))
def breakpoints(v,seconds):
    # 持续的布景变化才换场。单帧商品特写不切断原话。
    f=v['frames'];marks=[0]
    for k in range(3,len(f)-3):
        x=f[k-3:k];y=f[k:k+3]
        if f[k]['t']-marks[-1]<16:continue
        if min(gap(a['rgb'],b['rgb']) for a in x for b in y)<60:continue
        if max(gap(z[0]['rgb'],z[-1]['rgb']) for z in [x,y])>43:continue
        marks.append(f[k]['t']-v['interval']/2)
    return marks+[seconds]
