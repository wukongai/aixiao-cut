"""Fourth lesson dispatch. Only inspect the instruction, never the narration."""
import json
from pathlib import Path
import re

SKILL='mg-data-explainer'
STYLES=json.loads(Path(__file__).with_name('mg-styles.json').read_text(encoding='utf-8'))

def split(text):
    text=text.strip()
    # A style bound directly to the entry name is part of the instruction.
    prefix=re.match(r'^((?:请)?(?:使用|调用|用)?\s*mg(?:-data-explainer)?\s*(?:的)?\s*)([+＋【])',text,re.I)
    if prefix:
        tail=text[prefix.end():].lstrip()
        names=[name for item in STYLES.values() for name in [item['display_name'],*item['aliases']]]
        if any(tail.startswith(name) for name in names):
            if prefix[2]=='【' and '】' in tail:tail=tail.replace('】','',1)
            text=prefix[1]+' '+tail
    # Skip only the separator inside a ratio. A following colon may precede a number.
    for m in re.finditer(r'(?<!\d)(?:16[:：]9|9[:：]16)(?!\d)|[:：\n+＋【]',text):
        ch=m.group()
        if len(ch)>1:continue
        head=text[:m.start()].strip()
        if ch=='【':
            if not head or head in ('用','使用') or head.endswith(('的','用','模板','风格','专属','个人','另存为','存成','保存为','保存成')):continue
            if re.search(r'(另存|保存|存成|恢复)',head):continue
        body=text[m.end():].strip()
        if body.startswith('【') and body.endswith('】'):body=body[1:-1]
        elif ch=='【' and body.endswith('】'):body=body[:-1]
        return head,body
    return text,''

def mg_alias(head):
    # Unit strings like 10 mg and substrings of image filenames are not commands.
    return bool(re.search(r'(?:(?:用|调用|制作|生成|做|切到|换成|第\s*0?4\s*关)\s*|^\s*)mg(?![a-z0-9_-])',head,re.I))

def mode_missing(head):
    return not re.search('数据|图表|排名|柱状图|对比|数值|原理|科普|讲解机制',head)

def route_mg(text,previous,blocked):
    head,body=split(text)
    explicit=SKILL in head.lower() or mg_alias(head)
    codes=[c for c,d in STYLES.items() if any(k in head for k in [d['display_name'],*d['aliases']])]
    other=re.search(r'ppt-motion-course|story-book-motion|image-flip-course|whiteboard-explainer|text-motion-card|video-case-auditor|白板手绘|图片翻页|静态插画|心理漫画|代码动画|静态图片运镜|治愈水彩绘本|纯文字动效|实操录屏|操作录屏|审片|蒸馏|审核视频|视觉硬门槛',head,re.I)
    if other and not explicit:return None
    old=None
    if previous and not body:
        p=Path(previous)/'project.json'
        if p.is_file() and not p.is_symlink() and p.stat().st_size<4_000_000:
            try:data=json.loads(p.read_text(encoding='utf-8'))
            except (ValueError,OSError):data={}
            if isinstance(data,dict) and data.get('skill')==SKILL:
                meta=data.get('style')
                if not isinstance(meta,dict) or not isinstance(meta.get('code'),str) or meta['code'] not in STYLES:
                    return dict(status='needs_input',matched_skill=None,reason='请核对数据动画工程的风格信息')
                old=meta['code']
    if not (explicit or old or codes or re.search(r'第\s*(?:04|4|四)\s*关|动态图表|数据可视化|排名竞速|柱状图动画|原理解说|科普动画',head)):
        return None
    if any(x in head.lower() for x in blocked) or re.search('发布到|付费|搜公域|抓抖音',head):return dict(status='out_of_scope',matched_skill=None,reason='工作台不代发或付费')
    if re.search('动态图表|数据图表|数据可视化|科技深黑|商业浅白|柱状图|排名竞速',head) and re.search('原理|讲解机制|科普动画',head):
        return dict(status='needs_input',matched_skill=None,reason='请先选择动态图表或原理解说。')
    if re.search('横屏|横版|16[:：]9',head) and re.search('竖屏|竖版|9[:：]16',head):
        return dict(status='needs_input',matched_skill=None,reason='请确认本次的画幅')
    if re.search('女声|女老师',head) and re.search('男声|男老师',head):
        return dict(status='needs_input',matched_skill=None,reason='请确认本次的声音')
    if other or len(codes)>1:return dict(status='needs_input',matched_skill=None,reason='请确定本次只做哪一种效果')
    result=dict(matched_skill=SKILL,stage='第 04 关',manuscript=body,command=head,
                status='matched',next_step='将原始指令与数据交给 mg-data-explainer，先预览内容与讲解。')
    if not codes and not old and mg_alias(head) and mode_missing(head) and not re.search('专属|个人|模板|我的',head):
        return dict(result,status='needs_input',reason='要做动态图表，还是原理解说？')
    if not body and not old:return dict(result,status='needs_input',reason='请提供文案或已有工程')
    if not codes and not old and re.search(r'【[^】]+】|的[^，,。！ ]{1,30}(?:风格|风|模板)',head) and not re.search('专属|个人|我的',head):
        return dict(result,status='needs_input',reason='请核对风格名，或指定个人模板。')
    if not codes and not old and re.search('专属|个人|模板|我的',head):
        return dict(result,next_step='交由 mg-data-explainer 查找本地个人风格，未找到先核对名字。')
    if not codes and not old and mode_missing(head):
        return dict(result,status='needs_input',reason='要做动态图表，还是原理解说？')
    code=codes[0] if codes else old or ('C' if re.search('原理|科普|讲解机制',head) else 'A')
    return dict(result,style_code=code,style_name=STYLES[code]['display_name'],scene_type=STYLES[code]['scene_type'])


if __name__=='__main__':
    import sys
    request=route_mg(sys.stdin.read().strip(),None,['改大纲','搜公域案例','抓抖音','发布到抖音','推布丁','付费api','修改video-factory'])
    print(json.dumps(request,ensure_ascii=False))
