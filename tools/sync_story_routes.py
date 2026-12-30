"""Derive the standalone workbench's story routes from the production Skill."""
import argparse
import json
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
SOURCE = SKILLS / "story-book-motion" / "scripts"
DEST = SKILLS / "aixiao-cut" / "scripts"
FIELDS = ("id", "display_name", "family", "scene_type", "aliases")


def main():
    parser = argparse.ArgumentParser(description="检查第 03 关与总控入口是否一致")
    parser.add_argument("--apply", action="store_true", help="将差异写入总控独立包")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(SOURCE))
    from story_request import catalog
    from story_routing import SCENES, default_selection

    specs = catalog()
    styles = {code: {k: spec[k] for k in FIELDS} for code, spec in specs.items()}
    for kind in SCENES:
        default = default_selection(kind, specs)
        styles[default["style_code"]]["scene_default"] = True
    outputs = {
        "story-styles.json": (json.dumps(styles, ensure_ascii=False, indent=2) + "\n").encode(),
        "story_routing.py": (SOURCE / "story_routing.py").read_bytes(),
    }
    changed = []
    for name, data in outputs.items():
        target = DEST / name
        if target.is_symlink():
            parser.error(f"请先核对总控的符号链接 {name}")
        if not target.is_file() or target.read_bytes() != data:
            changed.append(name)
    if not changed:
        print(f"总控与第 03 关一致，共 {len(styles)} 个风格。")
        return 0
    print("、".join(changed))
    if not args.apply:
        print("检测到差异。核对后加 --apply 同步。")
        return 1
    for name in changed:
        (DEST / name).write_bytes(outputs[name])
    print("总控独立包已更新。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
