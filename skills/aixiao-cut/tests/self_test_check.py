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

    for request in ("按《春水》风格", "按《一个句号》风格", "第 03 关", "第三关", "水墨画风做一条原创故事", "用一个句号的女孩讲一个故事", "黑白心理漫画",
                    "把四张图做成绘本动效", "story-book-motion 让水墨动画里的白板动起来",
                    "用 story-book-motion 给课件中的小故事做动画"):
        new = route_intent(request)
        assert new["matched_skill"] == "story-book-motion" and "fixed" in new["next_step"]
    assert route_intent("心理漫画制作的操作录屏")["status"] == "unmatched"
    assert route_intent("把水墨画风推布丁")["status"] == "out_of_scope"
    assert route_intent("给视频做蒸馏审片")["matched_skill"] == "video-case-auditor"

    assert route_intent("给这条水墨动画审片")["matched_skill"] == "video-case-auditor"
    assert route_intent("水墨风格分镜蒸馏")["matched_skill"] == "video-case-auditor"
    assert route_intent("story-book-motion 和 ppt-motion-course")["status"] == "needs_input"

    print(
        json.dumps(
            {
                "passed": True,
                "cases_checked": 20,
                "routed_skills": [r1["matched_skill"], r2["matched_skill"], new["matched_skill"]],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
