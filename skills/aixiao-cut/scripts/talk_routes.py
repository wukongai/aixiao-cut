"""No preset table in the orchestrator. Ask the adjacent stage for its decision."""
import json,re,subprocess,sys
from pathlib import Path
def route(kit,text,header,project=None):
    src=Path(kit)/'skills'/'talking-head-pro'/'scripts'
    maybe=bool(re.search(r'talking-head-pro|第\s*(?:08|8|八)\s*关|轻结构化信息卡|大博主多轨特效|文艺口播空镜|口播高级包装|口播(?:初剪|包装|剪辑|精剪)|(?:姜\s*(?:dora|多[拉啦])|小\s*(?:lin|林)说?|温义飞|岛主醒醒|灰色模板).{0,8}(?:剪|包装|模式|口播|风)|只剪气口|真人口播(?:剪辑|包装|精剪|原片)|口播原片',header,re.I))
    # A numbered level by itself may also refer to unrelated courses.
    maybe=maybe or bool(re.search(r'气口初剪|只(?:去|删|剪)(?:掉)?(?:气口|停顿)',header) or
        re.search(r'(?:档位|层次)\s*[1-4一二三四]|[1-4一二三四]\s*档',header) and
        re.search(r'口播|拍摄|实拍|视频|访谈|剪辑|原片|岛主醒醒|姜多[拉啦]|小(?:林|lin)说|温义飞',header,re.I))
    if not maybe and not (project and (Path(project)/'production.json').is_file() and (Path(project)/'input.json').is_file()):return
    if not maybe and re.search(r'([a-z]+-)+[a-z]+',header,re.I):return
    try:
        if not (src/'desk.py').is_file():raise FileNotFoundError()
        p=subprocess.run([sys.executable,'-B',str(src/'desk.py'),'--route',*(['--resume',str(project)] if project else [])],
             input=json.dumps(dict(request=text,header=header),ensure_ascii=False),capture_output=True,encoding='utf-8',timeout=10,check=True)
        return json.loads(p.stdout)
    except (OSError,ValueError,subprocess.SubprocessError):
        if maybe:return dict(status='needs_input',matched_skill=None,reason='请检查同级 talking-head-pro 的入口与依赖')

if __name__=='__main__':
    request=json.load(sys.stdin)['request']
    header=request.splitlines()[0].split('：',1)[0]
    print(json.dumps(route(Path(__file__).resolve().parents[3],request,header),ensure_ascii=False))
