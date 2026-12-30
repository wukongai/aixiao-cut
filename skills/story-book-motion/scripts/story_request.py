"""Read the learner's request. Keep story text separate from all control fields."""
from __future__ import annotations
import re
from story_data import ROOT, load, require, story, norm


def catalog():
    styles={}
    for path in sorted((ROOT/'templates').glob('style-*.yaml')):
        spec=load(path)
        code=spec['style_code']
        require(code not in styles,'风格编号重复')
        styles[code]=spec
    return styles


def clean(value):
    return re.sub(r'[\s`【】《》「」“”]', '', value).casefold().removesuffix('模板')


def resolve(value):
    key=clean(value)
    matches=[code for code,t in catalog().items()
             if key and key in {clean(s) for s in [code,t['id'],t['display_name'],*t.get('aliases',[])]}]
    require(len(matches)==1,'请核对画风名称。有多个风格时只选一个。')
    return matches[0]


def parse_request(text):
    """Accept a complete classroom sentence or just a style and the new manuscript."""
    parts=re.split(r'[：:\n+＋]',text.strip(),maxsplit=1)
    head=clean(parts[0])
    head=re.sub(r'^(?:请)?(?:帮我)?(?:用|使用|调用|按)?(?:story-book-motion的?)?', '', head)
    head=re.sub(r'[,，]?(?:把|将)?(?:下面|以下)?(?:这段|这篇|这个)?(?:内容|故事|文案|稿子|文字|原文)?(?:做成|制成|生成)(?:视频|短片|动画)$','',head)
    head=re.sub(r'[,，]?(?:做|做成|制作)(?:这个|这篇|这段)(?:故事|稿子|内容|文案)$','',head)
    code=resolve(head)
    return code,parts[1].strip() if len(parts)==2 else ''


def read_source(args):
    if args.intent is not None:
        text=args.intent
    elif not args.story:
        return None
    elif args.story.suffix.lower() in ('.json','.docx'):
        return story(args.story)
    else:
        text=args.story.read_text(encoding='utf-8-sig').strip()
    lines=[s.strip() for s in text.splitlines() if s.strip()]
    if len(lines)==1:
        for boundary in (r'(?<=[。！？!?])',r'(?<=[。！？!?，,；;])'):
            clauses=[v.strip() for v in re.split(boundary,text) if v.strip()]
            if len(clauses)==4 and all(norm(v) for v in clauses):
                lines=clauses
                break
    if len(lines)==4 and all(len(v)<=180 and norm(v) for v in lines):
        return dict(lines=lines)
    # Short ideas need creative expansion by the host. Never cut words or invent facts here.
    require(not (args.render or args.voice_only),'由宿主先整理四幕、预览并确认')
    code=args.style or 'A'
    if args.preset:
        code=args.spec.get('style') or args.spec['scenes'][0]['style']
        require(code in catalog(),'预设中的画风不存在')
    return dict(ready=False,style=code,style_name=catalog()[code]['display_name'],manuscript=text,
                status='adapt_manuscript' if text else 'needs_content',
                next_action='由宿主按原意编排四幕，保持事实并给出预览，学员无需分句。' if text else '优先使用当前对话中的故事，确实没有时只问故事。')
