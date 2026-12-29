#!/usr/bin/env python3
"""模式 2 Step B：个人视觉风格库索引（style-library-index.json）注册与磁盘 SHA-256 防漂移校验。

严密同构 cwf-personal-writing-style 的 style_library.py 工程合同：
- 13 项必填字段 + 互斥模板兼容性校验；
- 强制相对 POSIX 路径，禁止绝对路径、.. 与跨目录 symlink；
- 未人工确认（未传 --confirm）仅允许写为 draft 不可调用状态；
- 防雷同换色未通过或负迁移红线不足 2 条时拒绝激活；
- 校验磁盘文件规范化 SHA-256，防止档案被静默篡改或漂移。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

SCHEMA = "aixiao-cut-visual-style-library/v1"
ENTRY_REQUIRED = {
    "profile_id",
    "display_name",
    "version",
    "mode",
    "status",
    "applicable_stages",
    "target_templates_compatibility",
    "profile_path",
    "theme_token_path",
    "content_sha256",
    "summary",
    "transfer_redlines",
    "limitations",
}
ENTRY_OPTIONAL = {"theme_sha256", "preview_path", "updated_at"}
MODE_ALLOWED_STATUS = {
    "personal": ("draft", "confirmed", "archived"),
    "public_benchmark_distill": ("draft", "research_trial", "archived"),
}
CALLABLE_STATUS = {"confirmed", "research_trial"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA_RE = re.compile(r"^[a-f0-9]{64}$")


class LibraryError(ValueError):
    """风格库索引契约或防漂移校验错误。"""


def _need(cond: bool, code: str, detail: str = "") -> None:
    if not cond:
        raise LibraryError(f"{code}: {detail}" if detail else code)


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _canonical_sha(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _safe_relative(raw: Any) -> bool:
    if not _text(raw) or "\\" in raw or "\0" in raw or re.match(r"^[A-Za-z]:", raw):
        return False
    posix = PurePosixPath(raw)
    return bool(posix.parts) and not posix.is_absolute() and ".." not in posix.parts


def _resolve_in_root(root: Path, rel_path: str) -> Path:
    candidate = root / PurePosixPath(rel_path)
    try:
        resolved = candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        if candidate.is_symlink():
            _need(False, "index_path_escape", rel_path)
        _need(False, "index_file_missing", rel_path)
    _need(resolved.is_relative_to(root) and resolved.is_file(), "index_path_escape", rel_path)
    return resolved


def _labels(value: Any, *, min_count: int = 1) -> bool:
    if not isinstance(value, list) or len(value) < min_count:
        return False
    return all(_text(x) for x in value) and len(value) == len(set(value))


def verify_library_index(index_obj: dict[str, Any], library_root: Path | None = None) -> dict[str, Any]:
    """执行 13 字段合同校验与可选磁盘 SHA-256 防漂移核验。"""
    _need(isinstance(index_obj, dict), "invalid_library_index", "顶层必须是 JSON 对象")
    expected_top = {"schema_version", "library_id", "updated_at", "default_policy", "entries"}
    _need(set(index_obj.keys()) == expected_top, "invalid_library_index", "顶层字段集合不匹配")
    _need(index_obj["schema_version"] == SCHEMA, "invalid_library_index_schema", str(index_obj["schema_version"]))
    _need(_text(index_obj["library_id"]), "invalid_library_index", "library_id 不能为空")
    _need(_text(index_obj["updated_at"]) and bool(DATE_RE.fullmatch(index_obj["updated_at"])), "invalid_library_index", "updated_at 需 YYYY-MM-DD")
    _need(index_obj["default_policy"] == "explicit_selection_or_none", "invalid_library_index", "default_policy 必须为 explicit_selection_or_none")
    _need(isinstance(index_obj["entries"], list), "invalid_library_index", "entries 必须是数组")

    root_resolved: Path | None = None
    if library_root is not None:
        root_resolved = library_root.expanduser().resolve(strict=True)
        _need(root_resolved.is_dir(), "invalid_library_root", str(library_root))

    seen: set[tuple[str, str]] = set()
    counts = {"callable": 0, "draft": 0, "archived": 0}
    for entry in index_obj["entries"]:
        _need(isinstance(entry, dict), "invalid_library_entry", "条目必须是对象")
        keys = set(entry.keys())
        _need(ENTRY_REQUIRED.issubset(keys) and keys.issubset(ENTRY_REQUIRED | ENTRY_OPTIONAL), "invalid_library_entry", "条目字段不符合 13 必填规范")
        _need(all(_text(entry[k]) for k in ("profile_id", "display_name", "version", "summary")), "invalid_library_entry", "基础文本字段不能为空")

        identity = (entry["profile_id"], entry["version"])
        _need(identity not in seen, "duplicate_library_entry", f"{identity}")
        seen.add(identity)

        mode = entry["mode"]
        _need(mode in MODE_ALLOWED_STATUS, "invalid_library_entry", f"未知 mode={mode}")
        status = entry["status"]
        _need(status in MODE_ALLOWED_STATUS[mode], "invalid_entry_status", f"mode={mode} 不允许 status={status}")
        _need(_labels(entry["applicable_stages"], min_count=1), "invalid_library_entry", "applicable_stages 必须非空去重")

        compat = entry["target_templates_compatibility"]
        _need(isinstance(compat, dict) and set(compat.keys()) == {"compatible", "incompatible", "notes"}, "invalid_library_entry", "target_templates_compatibility 结构错误")
        _need(_labels(compat["compatible"], min_count=1 if status in CALLABLE_STATUS else 0), "invalid_library_entry", "可调用状态 compatible 不能为空")
        _need(_labels(compat["incompatible"], min_count=0) and _text(compat["notes"]), "invalid_library_entry", "incompatible 或 notes 无效")
        _need(not (set(compat["compatible"]) & set(compat["incompatible"])), "template_compatibility_conflict", "compatible 与 incompatible 存在重叠")

        _need(_safe_relative(entry["profile_path"]) and _safe_relative(entry["theme_token_path"]), "invalid_library_path", "路径必须为安全相对 POSIX 路径")
        if "preview_path" in entry:
            _need(_safe_relative(entry["preview_path"]), "invalid_library_path", "preview_path 不安全")
        if "updated_at" in entry:
            _need(_text(entry["updated_at"]) and bool(DATE_RE.fullmatch(entry["updated_at"])), "invalid_library_entry", "entry.updated_at 无效")

        _need(_text(entry["content_sha256"]) and bool(SHA_RE.fullmatch(entry["content_sha256"])), "invalid_library_entry", "content_sha256 必须为 64 位小写 hex")
        if "theme_sha256" in entry:
            _need(_text(entry["theme_sha256"]) and bool(SHA_RE.fullmatch(entry["theme_sha256"])), "invalid_library_entry", "theme_sha256 必须为 64 位小写 hex")

        min_redlines = 2 if status in CALLABLE_STATUS else 0
        _need(_labels(entry["transfer_redlines"], min_count=min_redlines), "transfer_redlines_required", "可调用视觉风格必须声明至少 2 条负迁移防抄袭红线")
        _need(_labels(entry["limitations"], min_count=1), "invalid_library_entry", "limitations 不能为空")

        if status in CALLABLE_STATUS:
            counts["callable"] += 1
        elif status == "draft":
            counts["draft"] += 1
        else:
            counts["archived"] += 1

        if root_resolved is not None:
            prof_file = _resolve_in_root(root_resolved, entry["profile_path"])
            theme_file = _resolve_in_root(root_resolved, entry["theme_token_path"])
            prof_obj = json.loads(prof_file.read_text(encoding="utf-8"))
            theme_obj = json.loads(theme_file.read_text(encoding="utf-8"))
            _need(_canonical_sha(prof_obj) == entry["content_sha256"], "content_sha256_mismatch", entry["profile_id"])
            if "theme_sha256" in entry:
                _need(_canonical_sha(theme_obj) == entry["theme_sha256"], "theme_sha256_mismatch", entry["profile_id"])
            _need(prof_obj.get("id") == entry["profile_id"] and prof_obj.get("version") == entry["version"], "entry_metadata_mismatch", entry["profile_id"])

    return {
        "status": "library_index_checked",
        "library_id": index_obj["library_id"],
        "index_sha256": _canonical_sha(index_obj),
        "entry_count": len(index_obj["entries"]),
        "callable_count": counts["callable"],
        "draft_count": counts["draft"],
        "archived_count": counts["archived"],
        "files_verified": root_resolved is not None,
    }


def register_visual_style(
    *,
    library_root: Path,
    profile_src: Path,
    theme_src: Path,
    confirmed: bool = False,
    mode: str = "personal",
    compatible_templates: list[str] | None = None,
    library_id: str = "personal-visual-style-library",
) -> dict[str, Any]:
    """将蒸馏后的视觉档案与 Theme Token 登记到个人视觉风格库（未 --confirm 仅落 draft）。"""
    _need(profile_src.is_file() and theme_src.is_file(), "source_file_missing", "profile 或 theme JSON 不存在")
    profile_obj = json.loads(profile_src.read_text(encoding="utf-8"))
    theme_obj = json.loads(theme_src.read_text(encoding="utf-8"))

    # 人工确认激活前执行防抄袭与品牌换色硬校验
    dna_l2 = profile_obj.get("four_layer_dna", {}).get("layer2_visual_layout", {})
    if confirmed:
        _need(bool(dna_l2.get("anti_clone_palette_passed", False)), "anti_clone_palette_failed", "品牌底色与原片过于接近，禁止以激活状态入库")
        _need(_labels(profile_obj.get("transfer_redlines", []), min_count=2), "transfer_redlines_required", "缺少至少 2 条负迁移防抄袭红线")

    if mode not in MODE_ALLOWED_STATUS:
        raise LibraryError(f"不支持的 mode: {mode}")
    entry_status = ("confirmed" if mode == "personal" else "research_trial") if confirmed else "draft"

    # 更新落库档案的状态与模式
    profile_obj["mode"] = mode
    profile_obj["status"] = entry_status
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    library_root.mkdir(parents=True, exist_ok=True)
    profiles_dir = library_root / "profiles"
    themes_dir = library_root / "themes"
    profiles_dir.mkdir(exist_ok=True)
    themes_dir.mkdir(exist_ok=True)

    pid = str(profile_obj["id"]).strip()
    ver = str(profile_obj.get("version", "v1")).strip()
    rel_prof = f"profiles/{pid}-{ver}.json"
    rel_theme = f"themes/{pid}-{ver}-theme.json"

    (library_root / rel_prof).write_text(json.dumps(profile_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (library_root / rel_theme).write_text(json.dumps(theme_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    index_path = library_root / "style-library-index.json"
    if index_path.is_file():
        index_obj = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        index_obj = {
            "schema_version": SCHEMA,
            "library_id": library_id,
            "updated_at": today,
            "default_policy": "explicit_selection_or_none",
            "entries": [],
        }

    compat = compatible_templates or (["text-motion-card"] if "01-纯文字动效" in profile_obj.get("applicable_stages", []) else ["ppt-motion-course"])
    new_entry = {
        "profile_id": pid,
        "display_name": str(profile_obj["display_name"]),
        "version": ver,
        "mode": mode,
        "status": entry_status,
        "applicable_stages": list(profile_obj.get("applicable_stages", ["11-爆款风格蒸馏"])),
        "target_templates_compatibility": {
            "compatible": compat,
            "incompatible": ["heavy_story_live_action"],
            "notes": f"由 {profile_obj.get('upgrade_mode_spec', {}).get('name', '模式B')} 蒸馏入库，仅借节奏与排版骨架。",
        },
        "profile_path": rel_prof,
        "theme_token_path": rel_theme,
        "content_sha256": _canonical_sha(profile_obj),
        "theme_sha256": _canonical_sha(theme_obj),
        "summary": str(profile_obj["summary"]),
        "transfer_redlines": list(profile_obj.get("transfer_redlines", [])),
        "limitations": list(profile_obj.get("limitations", [])),
        "updated_at": today,
    }

    # 按 (profile_id, version) 幂等替换
    index_obj["entries"] = [
        e for e in index_obj["entries"] if not (e.get("profile_id") == pid and e.get("version") == ver)
    ]
    index_obj["entries"].append(new_entry)
    index_obj["updated_at"] = today

    # 写入前先跑完整防漂移校验
    verify_res = verify_library_index(index_obj, library_root=library_root)
    index_path.write_text(json.dumps(index_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "registered",
        "entry_status": entry_status,
        "callable": entry_status in CALLABLE_STATUS,
        "profile_id": pid,
        "index_path": str(index_path),
        "verification": verify_res,
    }


def _standalone_self_check() -> dict[str, Any]:
    sample = {
        "schema_version": SCHEMA,
        "library_id": "self-check-lib",
        "updated_at": "2026-12-29",
        "default_policy": "explicit_selection_or_none",
        "entries": [],
    }
    res = verify_library_index(sample, library_root=None)
    return {
        "mode": "self-check",
        "passed": res["status"] == "library_index_checked",
        "skill": "video-case-auditor",
        "component": "style_library_index",
        "schema_version": SCHEMA,
    }


def main(argv: list[str] | None = None) -> int:
    if not (argv if argv is not None else sys.argv[1:]) and not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            try:
                req = json.loads(raw)
            except json.JSONDecodeError:
                req = {}
            if isinstance(req, dict) and req.get("action") == "self_check":
                res = _standalone_self_check()
                print(json.dumps(res, ensure_ascii=False, indent=2))
                return 0 if res["passed"] else 1

    parser = argparse.ArgumentParser(description="个人视觉风格库 style-library-index.json 注册与防漂移校验")
    sub = parser.add_subparsers(dest="command", required=True)

    p_reg = sub.add_parser("register", help="将视觉档案与 Theme Token 登记到个人风格库")
    p_reg.add_argument("--library-root", type=Path, required=True, help="风格库根目录")
    p_reg.add_argument("--profile", type=Path, required=True, help="visual-profile.json 路径")
    p_reg.add_argument("--theme", type=Path, required=True, help="theme-tokens.json 路径")
    p_reg.add_argument("--mode", choices=["personal", "public_benchmark_distill"], default="personal")
    p_reg.add_argument("--confirm", action="store_true", help="显式人工确认激活（不传则仅登记为不可调用 draft）")
    p_reg.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify", help="校验风格库索引 13 项字段与磁盘 SHA-256 防漂移")
    p_ver.add_argument("--library-root", type=Path, required=True, help="风格库根目录")
    p_ver.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    try:
        if args.command == "register":
            res = register_visual_style(
                library_root=args.library_root,
                profile_src=args.profile,
                theme_src=args.theme,
                confirmed=args.confirm,
                mode=args.mode,
            )
        else:
            idx_path = args.library_root / "style-library-index.json"
            if not idx_path.is_file():
                raise LibraryError(f"index_file_missing: {idx_path}")
            idx_obj = json.loads(idx_path.read_text(encoding="utf-8"))
            res = verify_library_index(idx_obj, library_root=args.library_root)
    except LibraryError as exc:
        err = {"status": "blocked", "error": str(exc)}
        print(json.dumps(err, ensure_ascii=False, indent=2) if args.json else f"阻断: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"OK: {res['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
