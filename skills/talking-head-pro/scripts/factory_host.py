"""Run with the user's own Video Factory interpreter in isolated mode. No install or job writes."""
from pathlib import Path
import sys, json
def main():
    src=Path(sys.argv[1]).resolve(strict=True)
    sys.path.insert(0,str(src))
    from video_factory.studio import automatic as studio, analysis
    from video_factory.brief.schema import VideoBrief
    if not Path(studio.__file__).resolve().is_relative_to(src):raise ValueError('Video Factory 来源错误')
    r=json.load(sys.stdin)
    mode=r['mode']
    if mode=='check':
        b=VideoBrief.from_dict(r['brief'])
        d=r['draft']
        studio.checked_direction(d['direction'],d['scenes'],0,studio.PORTRAIT)
        if b.to_dict()!=r['brief']:raise ValueError('旧版 brief 往返改变了字段')
        result=dict(brief=b.brief_id,template=studio.PORTRAIT,validated=len(d['scenes']))
    elif mode=='direct':
        cues=r['cues']
        if not cues:
            cues=analysis.estimate(r['text'])
        length=r.get('length') or cues[-1]['end']
        name,instruction,actions=studio.RULES[studio.PORTRAIT]
        rule=dict(name=name,goal=r['kind'],instruction=instruction,actions=actions)
        title,shots=analysis.direct_sections(cues,length,rule,[],[])
        result=dict(title=title,scenes=shots,cues=cues,model=analysis.MODEL,template=studio.PORTRAIT)
    else:raise ValueError('未知的本机编导操作')
    print(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
