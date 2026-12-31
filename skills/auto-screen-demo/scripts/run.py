"""AI 全自动录屏。完整渲染需要同套件的共享引擎。"""
from pathlib import Path
import json,sys
OWNER='auto-screen-demo'
def prepare():
    return dict(matched_skill=OWNER,question='想演示哪个软件或网页里的什么操作？',needs='goal',mode='capture')
if __name__=='__main__':
    if len(sys.argv)==1:
        text=sys.stdin.read().strip() if not sys.stdin.isatty() else ''
        if not text:
            print(json.dumps(dict(prepare(),status='needs_input'),ensure_ascii=False))
            sys.exit(0)
        sys.argv.extend(['--intent',text])
    root=Path(__file__).resolve().parents[3]
    if not (root/'engine/screen_cli.py').is_file():
        print(json.dumps(dict(prepare(),status='missing_suite',reason='本机缺少 aixiao-cut 共享引擎，请从完整套件运行'),ensure_ascii=False))
        sys.exit(2)
    sys.path.insert(0,str(root))
    from engine.screen_cli import execute
    execute(OWNER)
