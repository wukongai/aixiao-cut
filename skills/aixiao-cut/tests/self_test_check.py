#!/usr/bin/env python3
"""总控 Skill 独立自测脚本（供 skill_self_test.py 在隔离副本中执行）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

from route_workbench import route_intent  # noqa: E402


def main() -> int:
    r1 = route_intent("帮我把纳瓦尔宝典做成纯文字动效纯BGM视频")
    r2 = route_intent("把这份干货做成白板手绘科普PPT图文动效视频")
    r3 = route_intent("帮我搜公域案例并改大纲")
    r4 = route_intent("")

    assert r1["status"] == "matched" and r1["matched_skill"] == "text-motion-card"
    assert r2["status"] == "matched" and r2["matched_skill"] == "ppt-motion-course"
    assert r3["status"] == "out_of_scope"
    assert r4["status"] == "needs_input"

    print(
        json.dumps(
            {
                "passed": True,
                "cases_checked": 4,
                "routed_skills": [r1["matched_skill"], r2["matched_skill"]],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
