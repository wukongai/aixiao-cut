"""No live requests, original files, or model downloads in the portable test."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from vlog_route import route
from intake import restrictions,query_terms,discover

def main():
    forbidden=['只用我的原片','不要用网上的素材','不要上网','别联网','离线剪','禁止搜索','不要自动搜素材','不从网上找','只能用自己的实拍','别找素材','禁网','不需要补素材']
    for intent in forbidden:
        assert restrictions(intent)=='local_only',intent
    restricted=route('用 vlog-beat-cut，片名是夜景，别联网')
    assert restricted['source_policy']=='local_only' and restricted['manuscript']=='夜景'
    r=route('用 vlog-beat-cut 没素材，帮我搜城市夜景做卡点')
    assert r['style_code']=='A' and r['manuscript']=='城市夜景'
    assert all('night' in q for q in query_terms(r,[]))
    c=route('用 vlog-beat-cut，找女生的手开箱新手机，剪个视频')
    assert c['style_code']=='C' and c['manuscript']=='手机开箱'
    assert all('woman hands' in q for q in query_terms(c,[]))
    owned=route('我的三段视频剪高燃卡点，不够就补夜景')
    assert owned['style_code']=='A' and owned['manuscript']=='城市夜景'
    for source in ('我的三段视频','我的3段视频','我这三段原片'):
        user=route(source+'剪高燃卡点，不够就补夜景')
        try:discover(user,None,{'base':'A'})
        except ValueError as err:assert '关联' in str(err)
        else:raise AssertionError(source)
    simple=route('没有素材，帮我找女生开箱手机的实拍，剪个视频')
    assert simple['style_code']=='C' and all('woman hands' in q for q in query_terms(simple,[]))
    b=route('用 vlog-beat-cut 的日系胶片治愈风拍海边，标题用【不许联网】')
    assert b['style_code']=='B' and b['source_policy']=='local_first'
    for invalid in ('../raw','file:///video','https://site','token 1','private 13800001111'):
        try:query_terms(c,[invalid])
        except ValueError:pass
        else:raise AssertionError(invalid)
    assert not route('用 broll-voice-story 按旁白搜空镜做解说')
    assert not route('按旁白找实拍做解说：这条小路通向大海。')
    assert not route('按文稿找夜景做配音解说：灯亮了。')
    assert route('用 vlog-beat-cut：夜景，别联网')['source_policy']=='local_only'
    assert route('用 vlog-beat-cut 开箱手机云台')['manuscript']=='手机云台'
    raw=route('找开箱裸视频，剪出高级感')
    assert raw['style_code']=='C' and discover(raw,None,{'base':'C'})['product_first']
    from composition import product,unique,similar
    import numpy as np
    r=np.arange(6400,dtype='f').reshape(4,40,40)%187
    assert similar(r,r[:,:,::-1]+2)
    for fn in [lambda:product(dict(primary=False)), lambda:unique(['同一机位','同一机位'],'重复')]:
        try:fn()
        except ValueError:pass
        else:raise AssertionError('缺少产品或画面重复未拦截')
    print(json.dumps({'ok':True,'network':False}))

if __name__=='__main__':main()
