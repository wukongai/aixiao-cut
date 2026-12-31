"""已有录屏精剪。完整渲染需要同套件的共享引擎。"""
from pathlib import Path
import json,sys
OWNER='screen-demo-edit'
def prepare():
    return dict(matched_skill=OWNER,question='把录好的视频发给我，或告诉我它在哪个文件夹。',needs='recording',mode='edit')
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
