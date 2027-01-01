"""Direct local lesson entry. No sibling Skill is invoked."""
from pathlib import Path
import sys

HOME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOME.parent.parent))
if __name__ == "__main__":
    if not sys.argv[1:] and not sys.stdin.isatty():
        import json
        if json.loads(sys.stdin.read() or "{}").get("action")=="self_check":
            from planner import self_check
            self_check()
            raise SystemExit(0)
    if not (HOME.parent.parent/"engine/lesson_player.py").is_file():
        raise SystemExit("缺少套件公共引擎，请使用完整的 aixiao-cut。")
    if "--direct" in (sys.argv[1:]):
        from engine.direction import cli
        raise SystemExit(cli("whiteboard-explainer", sys.argv[1:]))
    from engine.lesson_player import main
    from planner import prepare
    raise SystemExit(main(HOME, prepare))
