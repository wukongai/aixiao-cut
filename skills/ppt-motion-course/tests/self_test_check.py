#!/usr/bin/env python3
"""第 02 关 ppt-motion-course 隔离自测脚本（仅用标准库检查 3 套模板、安全区与 contain 防裁切）。"""

from __future__ import annotations

import json
import re
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = (
    "style-a-academy-course.yaml",
    "style-b-whiteboard-sketch.yaml",
    "style-c-news-flash.yaml",
)


def _extract_float(text: str, key: str) -> float:
    m = re.search(rf"^\s*{re.escape(key)}:\s*([0-9.]+)\s*$", text, re.MULTILINE)
    if not m:
        raise AssertionError(f"缺少数值字段: {key}")
    return float(m.group(1))


def main() -> int:
    checked = []
    for name in TEMPLATES:
        path = SKILL_DIR / "templates" / name
        assert path.is_file(), f"缺少模板文件: {name}"
        content = path.read_text(encoding="utf-8")
        assert "image_fit: contain" in content, f"{name} 必须锁定 image_fit: contain 防止裁切课件文字"
        assert _extract_float(content, "top_ratio") >= 0.15
        assert _extract_float(content, "bottom_ratio") >= 0.22
        assert _extract_float(content, "right_ratio") >= 0.15
        assert _extract_float(content, "left_ratio") >= 0.06
        checked.append(name)

    assert (SKILL_DIR / "scripts" / "run_ppt_course.py").is_file()
    print(json.dumps({"passed": True, "templates_checked": checked}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
