"""实际调用高级口播。第三档按官方锁定时钟接口自动生成同帧图层并交回原声。"""
from pathlib import Path
import sys,json,subprocess as sp,shutil,os,tempfile
from input_media import read,run,require,info,digest,dump
HERE=Path(__file__).resolve().parent
def locate():
    skills=[HERE.parent.parent,Path.home()/'.codex/skills',Path.home()/'.agents/skills']
    scripts=next((p/'talking-head-pro/scripts' for p in skills if (p/'talking-head-pro/scripts/desk.py').is_file()),None)
    require(scripts and (scripts/'original.py').is_file(),'缺少已安装的 talking-head-pro 第三档原声入口')
    planner=Path.home()/'.config/aixiao-cut/planner.json'
    py=Path(read(planner)['python']) if planner.is_file() and not planner.is_symlink() else Path(sys.executable)
    require(py.is_absolute() and py.is_file(),'口播规划解释器不可用')
    require((Path.home()/'.config/aixiao-cut/talking-head-pro.json').is_file(),'缺少高级口播本机资源表')
    return scripts.resolve(),py

def select(it):
    if it['category']=='commerce':return 3,'commerce','转化强调'
    if it['kind']=='观点':return 2,'knowledge','知识浅白'
    return 3,'business','商业深色'

def retryable(review,issues,bind_gaps):
    return (bind_gaps=={} and review['blocked'] and review['review_state']=='blocked' and not review['editorial_review']
            and not review['preview_voice'] and not review['original_pending'] and not review['asr_review']
            and bool(issues) and all(x['issue']=='frame_mismatch' for x in issues))

def package(movie,folder,item):
    return render_tier(movie,folder,*select(item))

def render_tier(movie,folder,level,family,look):
    s,py=locate()
    root=folder/'高级口播'
    method='大博主多轨特效' if level==3 else '轻结构化信息卡'
    text=f'用 talking-head-pro，第 {level} 档「{method}」，{look}，竖屏，保留原画原声，制作成片。'
    dump(folder/'包装路由.json',dict(skill='talking-head-pro',request=text,level=level,look=family,desk=digest(s/'desk.py')))
    def call(name,args):
        with (folder/(name+'.log')).open('x') as log:
            code=sp.call(list(map(str,args)),stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT)
        if code:
            msg=(folder/(name+'.log')).read_text(errors='replace').strip().splitlines()
            raise RuntimeError(name+'失败 '+(' '.join(msg[-2:]))[-280:])
    call('口播导演',[sys.executable,'-B',s/'desk.py','--source',movie,'--project',root,'--request',text,'--stage','film'])
    if level==3:
        require('host-render-required' in (folder/'口播导演.log').read_text(),'导演未请求多轨回接')
        clock=root/'output/timed'
        data=read(clock/'timeline.json')
        require(data['production']['look']==family and data['vertical'],'导演选择与路由不一致')
        art=folder/'多轨图层'
        with tempfile.TemporaryDirectory() as tmp:
            glyph=Path(tmp)/'type'
            call('字形编译',['clang++','-std=c++17','-O2','-framework','CoreText','-framework','CoreGraphics','-framework','CoreFoundation',HERE/'glyph.cpp','-o',glyph])
            call('合成图层',[py,'-B',HERE/'layers.py',glyph,root,art,s,movie.with_name('音画.json')])
        call('原声回接',[py,'-B',s/'original.py','--clock',clock,'--pixels',art/'pixels.mp4','--art',art/'回执.json','--out',folder/'合成'])
        review=read(folder/'合成/review.json')
        master=folder/'合成/film.mp4'
        require(not review['preview_only'] and not review['material_review']['issues'] and review['master']==digest(master),
                '口播画面证据或母片未通过，保留预演')
        require(read(art/'宿主图层记录.json')['typesetting'],'没有同步字轨')
    else:
        review=read(root/'handoff.json')
        master=root/'output/film.mp4'
        require(review['master_hash']==digest(master),'信息卡母片已改变')
        if review['blocked']:
            issues=read(root/'review/quality.json')['risks']
            gaps=read(root/'04-审片.json').get('bind_gaps')
            require(retryable(review,issues,gaps),'信息卡未完成，保留工程')
            # 不采纳任何不合格预演。仅当二档合成技术校验失败时，在独立工程重做一次。
            retry=folder/'口播重制'
            retry.mkdir()
            dump(folder/'重制原因.json',dict(first=2,actual=3,issues=issues,look=family))
            print('信息卡编码帧未通过，自动调用 talking-head-pro 第三档重制',flush=True)
            return render_tier(movie,retry,3,family,look)
    return master

def check(master,movie):
    import numpy as np
    from clean import verify_price
    m=info(master)
    require((m['width'],m['height'])==(1080,1920) and m['audio']=='aac' and m['video']=='h264','不符合竖屏或音画规格')
    require(m['delay']<.09 and abs(m['seconds']-info(movie)['seconds'])<=.09,'音画或净片时长不一致')
    run(['ffmpeg','-nostdin','-v','error','-xerror','-i',master,'-map','0:v:0','-map','0:a:0','-f','null','-'])
    def signal(p):
        return np.frombuffer(run(['ffmpeg','-v','error','-i',p,'-map','0:a:0','-ac',1,'-ar',16000,'-f','s16le','-'],stdout=sp.PIPE).stdout,dtype='<i2').astype('float64')
    x,y=signal(master),signal(movie);n=min(len(x),len(y))
    corr=float(np.corrcoef(x[:n],y[:n])[0,1])
    require(corr>.93,'原声一致性不足，需检查音轨和时钟')
    verify_price(master)
    return dict(media=m,voice=round(corr,6),sha256=digest(master),review='音画与价格抽检通过，语义、转写和授权须另核')
