"""Source and perception constraints shared across production types. No episode names, IDs or times."""
import re
from director import norm
from production import MULTI,CARD,STORY

# A provider's tags are retrieval hints. Only explicit titles/attributes can support specificity.
DIMENSIONS=(
 (('过去','老式|旧式|古代|童年|档案|历史上|黑白照片|年代','historic|vintage|antique|retro|archive|black and white'),
  ('当下','现代化|当下|如今','modern|contemporary')),
 (('室内','室内|屋内|房间里|室内的','indoors?|interior|in a room'),
  ('室外','户外|露天|外景','outdoors?|exterior|outside')),
 (('内部','内部|里边|里面|车内|舱内','inside|interior|in the cabin'),
  ('外部','外面|外部|路边|街上|街道上','outside|exterior|roadside|street')),
 (('夜','夜晚|深夜|夜里|夜间|午夜','night|midnight|after dark'),
  ('白天','白天|正午|白昼','noon|daytime|daylight')),
 (('窗','玻璃窗|窗户|窗边|窗上|窗前|窗外|玻璃上|沿着玻璃','window|windshield|glass pane'),
  ('水面','湖面|海面|水面|河面','lake|sea surface|water surface|pond|ocean|river'),
  ('林地','树林|林地|森林','forest|woods|woodland')),
 (('细节','特写|近景|微距','macro|close up|closeup|detail'),
  ('全貌','鸟瞰|俯瞰|全景','aerial|drone|panoram|wide shot')),
)
def evaluate(text,item,focus=''):
    title=' '.join(str(item.get(k) or '') for k in ('title','description','setting','perspective')).lower().replace('-',' ')
    support=[];missing=[]
    for axis in DIMENSIONS:
        asked={name for name,zh,en in axis if re.search(zh,text)}
        seen={name for name,zh,en in axis if re.search(zh,title) or re.search(r'\b(?:'+en+r')\b',title)}
        if len(asked)>1:
            # A later shot in the same sentence cannot lend its time, vantage or setting.
            local={name for name,zh,en in axis if re.search(zh,focus)}
            if len(local)!=1:return None
            asked=local
        if asked and seen and (len(seen)>1 or not asked&seen):return None
        if asked and not seen:missing+=sorted(asked)
        support+=sorted(asked&seen)
    # Strong, explicitly requested constraints need support on retrieved stock.
    if item.get('topic') and any(v in missing for v in ('过去','细节','全貌','夜','白天','内部','外部','室外','室内','窗','水面','林地')):return None
    return support
def fit(text,item):
    from scout import subjects
    t=subjects(text)
    hits=list(dict.fromkeys(w for w in item.get('keywords',[]) if len(w)>=2 and w in t))
    if not hits:return
    # Check context in the sentence in which this material would be used.
    sents=[s for s in re.split('[。!?！？；;]',t) if s.strip()]
    best=None
    for s in sents:
        for clause in re.split('[，,：:]',s):
            anchors=[h for h in hits if h in clause]
            if not anchors:continue
            valid=evaluate(s,item,clause)
            if valid is None:continue
            core=max(anchors,key=lambda w:(len(w),-s.index(w)))
            weight=len(core)+min(4,len(anchors))*2+len(valid)*4
            if not best or weight>best[0]:best=(weight,core)
    return best
def check(rows,kind):
    """Compare a spoken obligation to the actual choice. Counts of effects cannot sign off a film."""
    results=[]
    for row in rows:
        op=row['graphic'];act=row['details'];source=row['source'];msg=None
        if row.get('approval'):continue
        if op=='document' and not source:msg='原件没有可核对来源'
        elif op=='cutaway' and not source:msg='空镜缺少可核对的素材'
        elif kind==MULTI and act and op in ('talk','keyline','quote','return'):
            msg='有动作关系却只保留了人像或文字，复核原声、动作和取材'
        elif kind==MULTI and op=='kinetic' and act and any(v.get('operation') in ('change','cause','carry') and not v.get('target') for v in act):
            msg='动作没有明确终态，需检查结果是否看得懂'
        elif kind==CARD and act and op=='talk':msg='有明确步骤但卡片没有落地'
        elif kind==STORY and op=='cutaway' and source.get('generated'):msg='须核对是否允许示意替代实拍'
        if msg:results.append(dict(cue=row['cue'],ms=row['ms'],reason=msg))
    return results
