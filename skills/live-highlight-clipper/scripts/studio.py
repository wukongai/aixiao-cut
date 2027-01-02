"""按整场布景中的主持阵容判断换班。仅用衣服取样和左右位置。"""
from input_media import *
from director import frame_slice
def distance(a,b):
    return sum(abs(x-y) for x,y in zip(a['c'],b['c']))/3+65*abs(a['x']-b['x'])+38*abs(a['y']-b['y'])

def set_cast(v):
    # 从开场第一组能跨多个采样点重复出现的站位建立参考。无稳定参考时不做过滤。
    fs=v['frames']
    scene=None
    for i in range(len(fs)):
        group=[f['outfits'] for f in fs[i:i+12] if f.get('outfits')]
        if len(group)<6:continue
        n=Counter(map(len,group)).most_common(1)[0][0]
        match=[g for g in group if len(g)==n]
        if len(match)<6:continue
        grid=[dict(x=median([a['x'] for a in col]),y=median([a['y'] for a in col]),
                   c=[median(channel) for channel in zip(*(a['c'] for a in col))]) for col in zip(*match)]
        if sum(sum(distance(a,b)<52 for a,b in zip(g,grid))>=max(1,n*.5) for g in match)>=5:
            scene=grid;break
    def flag(f):
        clothes=f.get('outfits',[])
        if not scene or not clothes:return None
        scores=[min(distance(a,b) for b in clothes) for a in scene]
        return any(s<51 for s in scores) and median(scores)<98
    marks=[flag(f) for f in fs]
    for i,f in enumerate(fs):
        pool=[x for x in marks[max(0,i-6):i+7] if x is not None]
        f['match']=round(sum(pool)/len(pool),3) if pool else None
    block=[f for f in fs if f['match'] is not None]
    off=sum(f['match']<.29 for f in block)
    on=sum(f['match']>.59 for f in block)
    return dict(active=bool(scene and on>=max(7,len(fs)*.045) and off>=max(12,len(fs)*.07)),
                stable=on,other=off,no_evidence=len(fs)-len(block),outfit_ref=scene)

def host_score(v,block,config):
    if not config['active']:return 1.
    fs=frame_slice(v,max(0,block[0]['a']-7),block[-1]['b']+7)
    scores=[f['match'] for f in fs if f.get('match') is not None]
    return round(sum(scores)/len(scores),3) if scores else .5

def phrasing(text):
    # 想看的是一个小事件或真实演示。用口头禅填满的长段要降分。
    return (2.4*bool(re.search('为什么|为啥|怎么[会能办样]|怎么办|什么叫|你知道|有没有|有人问|第一次|我发现|原来|有意思|我以为|我当时|你猜|没想到|什么区别',text[:24]))
         +1.8*bool(re.search('其实|所以|于是|但是|反而|然而|不过|明白了|才知道|没想到|竟然|原来|结果|就能|就可以|出来了|哈哈|特别好',text[len(text)//3:]))
         +2.2*bool(re.search('打开|伸[开出]|看得见|对比|拿出来|试试|试一下|咬|尝|试穿|试吃|试用|放进去|手感|靠在|嚼|泡[开上]|口感|实物|区别|操作|按键|调节|开关|材质|原料|摸着|舒服|做法|做工|厚度|功能|回弹|防水|穿上|穿起来|制作|脚感|旋转',text))
         -1.3*len(re.findall(r'朋友们|这个这个|销售|没错|对吧|是吧|就是这个|然后呢|而且呢|好嘞|等等|大家都|大家赶紧|也是这个|对对|还有就是|推荐|(?<!\d)\d{3,}',text))
         -.55*len(re.findall(r'呃|嗯|呀|哎|啊|唉|这个|他说|我们那个|你这个|那个',text)))
def repetition(title):
    from director import grams
    a,b=title
    return len(grams(a)&grams(b))>=2 or (len(a)>3 and a[-3:]==b[-3:])
def suitable(text):
    return not re.search(r'燃脂|热量|饱腹|减肥|管理[期身]|体重|卡路里|饭后|早晚服|瘦身|增强免疫|体脂|助眠|低脂|功效|延缓|临床|升糖|缓解|病症|营养补充|肠道|喝完.{0,6}睡不着|[一二三四五六七八九十\d]{3,}单|小黄车|品牌方|宝贝|牌子是|我们的价格|大家可以拍|赶紧去|几点钟|一二三四五|谢谢大家|上单|开售|赠品|来一波|[中上]奖|倒计时|点个关注|抽[一二十百]个|咱们直播',text)
