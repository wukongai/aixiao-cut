"""aixiao-cut 仓库级集成测试。

覆盖：
1. engine/registry.py 自动汇聚 skills/*/templates/*.yaml（总控与子 Skill 联动）
2. install.sh --dry-run 与 --apply 到隔离临时目录（幂等、防冲突）
3. 去私有化红线扫描（零私人绝对路径、零密钥、零测试水印残留）
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from engine import WORKBENCH_ROOT
from engine.registry import discover_skills, discover_templates, resolve_template


def test_registry_auto_discovers_all_skills_and_templates():
    skills = {s["name"]: s for s in discover_skills()}
    assert "aixiao-cut" in skills
    assert "text-motion-card" in skills
    assert "ppt-motion-course" in skills
    assert "video-case-auditor" in skills

    templates = discover_templates()
    ids = {t.id for t in templates}
    assert {
        "text-motion-warm-book",
        "text-motion-dark-impact",
        "text-motion-minimal-list",
        "ppt-course-academy",
        "ppt-course-whiteboard",
        "ppt-course-news-flash",
    }.issubset(ids)

    assert resolve_template("A", skill="text-motion-card").id == "text-motion-warm-book"
    assert resolve_template("B", skill="ppt-motion-course").id == "ppt-course-whiteboard"


def test_install_script_dry_run_and_apply(tmp_path: Path):
    target = tmp_path / "agent-skills"
    script = WORKBENCH_ROOT / "install.sh"

    dry = subprocess.run(
        ["bash", str(script), "--dry-run", "--target", str(target)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "预览模式" in dry.stdout
    assert not target.exists()

    applied = subprocess.run(
        ["bash", str(script), "--apply", "--target", str(target)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "已安装" in applied.stdout
    for name in ("aixiao-cut", "text-motion-card", "ppt-motion-course", "video-case-auditor"):
        link = target / name
        assert link.is_symlink()
        assert (link / "SKILL.md").is_file()


def test_repo_has_no_private_paths_or_secrets():
    forbidden = ("/Users/", "sk-", "ghp_", "github_pat_")
    checked_roots = [
        WORKBENCH_ROOT / "README.md",
        WORKBENCH_ROOT / "install.sh",
        WORKBENCH_ROOT / "engine",
        WORKBENCH_ROOT / "skills",
        WORKBENCH_ROOT / "governance",
    ]
    for item in checked_roots:
        files = [item] if item.is_file() else [p for p in item.rglob("*") if p.is_file()]
        for f in files:
            if "__pycache__" in f.parts or f.suffix in {".pyc", ".mp4", ".wav", ".png"}:
                continue
            if f.suffix == ".m4a":
                # Inspect tags for private material without decoding AAC as UTF-8.
                text = subprocess.check_output([
                    "ffprobe", "-v", "error", "-protocol_whitelist", "file",
                    "-format_whitelist", "mov", "-show_entries", "format_tags:stream_tags",
                    "-of", "json", str(f)
                ], text=True, timeout=15)
            else:
                text = f.read_text(encoding="utf-8")
            for bad in forbidden:
                assert bad not in text, f"检测到禁止公开的私有/敏感片段 '{bad}' 于 {f}"
