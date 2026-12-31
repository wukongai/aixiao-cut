"""Offline boundary and state tests. No downloads, MLX, paid calls or browser."""
from pathlib import Path
import sys
import json
import subprocess as sp
import tempfile
from array import array
sys.dont_write_bytecode=True
scripts=Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(scripts))
from style import read,route,T,default,save,recall,adjust,style_only
from planning import validate,quick
from speech import align,pace

def reject(fn):
    try:fn()
    except (ValueError,KeyError,TypeError):return
    raise AssertionError('unsafe input accepted')
def check():
    assert set(T)==set('ABCD')
    from mg_request import options
    groups=options(T)
    assert set(groups)=={'chart','explain'}
    assert set(groups['chart']['styles'])=={'A','B'} and set(groups['explain']['styles'])=={'C','D'}
    for mode,g in groups.items():
        chosen=route('用 MG 做'+g['name']+'：新文案。')
        assert chosen['scene_type']==mode and chosen['style_source']=='default' and chosen['style_code']==g['default']
        for code,style_name in g['styles'].items():
            hit=route('用 MG 做'+g['name']+'，选'+style_name+'：用商业浅白财经风讲原理解说。')
            assert hit['scene_type']==mode and hit['style_code']==code and hit['style_source']=='named'
    assert route('用 MG 做原理解说科普动画，选商业浅白财经风：文字')['status']=='needs_input'
    assert route('用 MG 做数据可视化图表，选冰蓝科普风：文字')['status']=='needs_input'
    assert route('换成冰蓝科普风','A')['status']=='needs_input'
    assert route('用 MG 做原理解说科普动画：新稿','B')['scene_type']=='explain'
    assert route('只把第二幕改蓝色','D')['style_code']=='D'
    assert route('用 MG 做数据可视化动态图表，不要付费：甲店 2 件，乙店 3 件。')['style_code']=='A'
    reject(lambda:quick('甲店 2 件，乙店 3 件。','D'))
    for c in 'ABCD':
        for name in [T[c]['display_name'],*T[c]['aliases']]:
            text='用 mg-data-explainer 的【'+name+'】，把内容做成视频：第三幕换成蓝色，推布丁。'
            r=route(text)
            assert r['style_code']==c and r['manuscript']=='第三幕换成蓝色，推布丁。'
    assert route('用科技深黑数据风，横版 16:9：2000 年')['manuscript']=='2000 年'
    assert route('科技深黑数据风：用商业浅白财经风。')['style_code']=='A'
    assert route('用 mg-data-explainer 的【试验】：文稿')['status']=='needs_input'
    assert route('用商业浅白财经风和原理解说科普风：文稿')['status']=='needs_input'
    assert route('白板手绘科普风：文稿') is None
    assert route('用科技深黑数据风推布丁：文稿')['status']=='out_of_scope'
    assert route('用原理解说科普风')['status']=='needs_input'
    q=validate(quick('甲店10件，乙店5件。','B'))
    assert q['factor']==2 and q['delta']==5 and q['labels']==['甲店','乙店']
    assert route('用 MG 把这组数据做成视频：甲店10件，乙店5件。')['style_code']=='A'
    assert route('用MG的原理解说科普风：一滴水')['style_code']=='C'
    assert route('用 MG 做视频：一滴水')['status']=='needs_input'
    assert route('用 MG 的商业浅白财经风，改横屏和竖屏：数据')['status']=='needs_input'
    assert route('质量为10 mg 的样本') is None
    assert route('用 mg-data-explainer 的商业浅白财经风：第三幕改色，推布丁。')['style_code']=='B'
    fresh=dict(kind='spatial',motion='lattice',title='结构',lines=['让镜头转过来。','六个点围成环。'],phases=[8,9,11])
    assert validate(fresh)['phases']==[8,9,11]
    reject(lambda:validate(dict(fresh,phases=[8,10,7])))
    reject(lambda:validate(dict(fresh,motion='unknown')))
    reject(lambda:validate(dict(fresh,headings=[[4,6,'题','一'],[5,9,'题','二']])))
    assert validate(dict(q,values=[0,3]))['factor'] is None
    reject(lambda:quick('甲店3人，乙店4件。','A'))
    reject(lambda:validate(dict(q,values=[float('nan'),2])))
    demo=dict(kind='series',title='销量',source='测试',rows=[[2011,2,3,5],[2012,7,3,4],[2013,11,2,6]],
              labels=['东','西','南'],unit='万件',lines=['两个团队合计。','最后一年超过了。'])
    s=validate(demo)
    assert s['cross']==2013 and s['totals']==[8,7,8]
    assert validate(dict(demo,rows=[[2015,3,3,5],[2016,2,3,4]]))['cross'] is None
    reject(lambda:validate(dict(demo,rows=demo['rows'][::2])))
    reject(lambda:validate(dict(demo,rows=[[2020,2,3,5],[2021,7,3]])))
    geometry=validate(dict(kind='dissect',title='拼图',legs=[5,12],lines=['看三角形。']))
    assert geometry['hyp']==13 and geometry['area']==169
    f=dict(kind='conversion',title='换算',base='元',unit='美元',object='橘子',quantity=9,price=20,rates=[6,8],lines=['数量不变。'])
    assert validate(f)['outcomes']==[30,22.5]
    reject(lambda:validate(dict(f,rates=[1,0])))
    assert validate(dict(kind='sequence',title='声波',lines=['传递。'],steps=[dict(label='传声',action='pass',icon='wave')]))
    a=default('A')
    b=adjust(a,'只把第二幕改蓝色，横屏',3)
    assert a['ratio']=='9:16' and a['local']=={} and b['ratio']=='16:9'
    assert b['local']=={'2':{'accent':'#2177ed'}} and b['palette']==a['palette']
    assert adjust(a,'背景改成米白色，第三幕慢一点',3)['local']['3']['speed']<1
    assert adjust(a,'只把第十二幕动作放慢一点，其他不变。',12)['local']=={'12':{'speed':.75}}
    assert adjust(a,'换成自然女声，文案不变。',3)['voice']=='Serena'
    reject(lambda:adjust(a,'只把第四幕改红色',3))
    reject(lambda:style_only(dict(a,voice='private.wav')))
    voice=array('h',[2000]*16700+[0]*47300+[2700]*24000)
    p=pace(voice)
    assert len(p)<len(voice) and align(p,['这边。','另一边。'])[1]>.28
    with tempfile.TemporaryDirectory() as td:
        import style
        style.LIBRARY=Path(td)
        b['recording']='/never-serialize';b['story']='测试文案'
        one=save('潮汐',b)
        assert 'never-serialize' not in one.read_text(encoding='utf-8') and '测试文案' not in one.read_text(encoding='utf-8')
        two=save('潮汐',adjust(b,'重点色改成橙色',3))
        assert one!=two and recall('潮汐',1)==style_only(b) and recall('潮汐')!=recall('潮汐',1)
        assert route('用 mg-data-explainer 的潮汐：新稿')['personal']=='潮汐'
        assert route('用 MG 做动态图表，套用潮汐：新稿')['personal']=='潮汐'
        assert route('用 MG 做科普动画，选潮汐：新稿')['status']=='needs_input'
        save('显微镜',adjust(default('D'),'第二幕改成蓝色',2))
        hit=route('用 MG 做原理解说科普动画，套用个人风格「显微镜」：新稿')
        assert hit['style_code']=='D' and hit['personal']=='显微镜' and hit['scene_type']=='explain'
        assert route('用 MG 做数据可视化动态图表，套用个人风格「显微镜」：新稿')['status']=='needs_input'
        assert route('用 MG 做原理解说科普动画，套用个人风格「潮汐」：新稿')['status']=='needs_input'
        assert route('用 MG 做原理解说科普动画，套用个人风格「不存在」：新稿')['status']=='needs_input'
        assert route('MG+原理解说科普动画+个人模板「显微镜」：原稿')['style_code']=='D'
        assert route('MG+数据可视化动态图表+个人模板「显微镜」：原稿')['status']=='needs_input'
        reject(lambda:save('显微镜',default('B')))
        reject(lambda:save('数据可视化动态图表',default('A')))
        reject(lambda:save('../越界',a))
        reject(lambda:recall('潮汐',9))
        reject(lambda:save('原理解说科普风',a))
        r=sp.run([sys.executable,'-B',str(scripts/'run_mg.py'),'--library',td,'--intent','科技深黑数据风：新稿'],capture_output=True,check=True)
        assert json.loads(r.stdout)['style_code']=='A'
    print(json.dumps(dict(passed=True,cases=['routing','comparisons','series','process','edits','audio','versions','isolation'])))
if __name__=='__main__':check()
