"""Workbench wrapper. The standalone selector is mirrored from mg-data-explainer."""
import json
from pathlib import Path
from mg_request import SKILL,select,mg_alias,split

STYLES=json.loads(Path(__file__).with_name('mg-styles.json').read_text(encoding='utf-8'))

def route_mg(text,previous,blocked):
    _,body=split(text,STYLES)
    old=None; old_type=None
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
                old_type=data.get('scene_type')
                if old_type and (old_type not in ('explain','chart') or old_type!=STYLES[old]['scene_type']):
                    return dict(status='needs_input',matched_skill=None,reason='请核对已有工程的类型和画风')
    return select(text,STYLES,old,blocked,old_type=old_type)

if __name__=='__main__':
    import sys
    request=route_mg(sys.stdin.read().strip(),None,['改大纲','搜公域案例','抓抖音','发布到抖音','推布丁','付费api','修改video-factory'])
    print(json.dumps(request,ensure_ascii=False))
