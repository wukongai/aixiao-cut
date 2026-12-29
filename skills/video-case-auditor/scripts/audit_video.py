#!/usr/bin/env python3
"""模式 1：audit 自动审片脚本（服务 5-搜案例 快速筛片与关卡 4 层视觉硬门槛校验）。

输入：本地 MP4 + 目标关卡编号（--stage 01/02）或自定义规则 YAML（--rules）。
输出：10 秒内抽帧 + 音轨分析，判定 PASS / REJECT 及 4 层逐项证据原因。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any


def _locate_workbench_root() -> Path | None:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "engine" / "video_probe.py").is_file():
            return parent
    return None


SKILL_DIR = Path(__file__).resolve().parent.parent
RULES_DIR = SKILL_DIR / "rules"
WORKBENCH_ROOT = _locate_workbench_root()
if WORKBENCH_ROOT is not None and str(WORKBENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKBENCH_ROOT))

STAGE_RULE_MAP = {
    "01": "stage-01-text-motion.yaml",
    "1": "stage-01-text-motion.yaml",
    "02": "stage-02-ppt-course.yaml",
    "2": "stage-02-ppt-course.yaml",
}


def _standalone_self_check() -> dict[str, Any]:
    """隔离环境零外部依赖自检：验证关卡 4 层硬门槛规则文件完整可读。"""
    expected = ("stage-01-text-motion.yaml", "stage-02-ppt-course.yaml", "non-transferable-blocklist.yaml")
    checked: list[str] = []
    errors: list[str] = []
    for name in expected:
        p = RULES_DIR / name
        if not p.is_file():
            errors.append(f"缺少规则文件:{name}")
            continue
        text = p.read_text(encoding="utf-8")
        if name.startswith("stage-") and "layer4_audio_atmosphere:" not in text:
            errors.append(f"关卡规则缺少 layer4_audio_atmosphere:{name}")
        checked.append(name)
    return {
        "mode": "self-check",
        "passed": len(errors) == 0,
        "skill": "video-case-auditor",
        "component": "audit_video",
        "rules_checked": checked,
        "errors": errors,
    }


def load_stage_rules(*, stage: str | None = None, rules_file: Path | None = None) -> dict[str, Any]:
    import yaml

    if rules_file is not None:
        if not rules_file.is_file():
            raise FileNotFoundError(f"自定义规则文件不存在: {rules_file}")
        return yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    if not stage:
        raise ValueError("必须指定 --stage（如 01/02）或 --rules <规则YAML>。")
    fname = STAGE_RULE_MAP.get(stage.strip())
    if not fname:
        raise ValueError(f"未找到关卡 '{stage}' 的预置规则，可选：{', '.join(sorted(STAGE_RULE_MAP))}")
    return yaml.safe_load((RULES_DIR / fname).read_text(encoding="utf-8"))


def evaluate_audit(
    probe: dict[str, Any],
    rules: dict[str, Any],
    *,
    observed_tags: list[str] | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """按 VideoFactory 4 层硬门槛对探针数据进行确定性审片打分与一票否决。"""
    media = probe["media"]
    visual = probe["visual"]
    audio = probe["audio"]
    tags = {t.strip().lower() for t in (observed_tags or []) if t.strip()}

    reasons_reject: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    layer_checks: dict[str, dict[str, Any]] = {}

    # 层 1：内容与节奏结构层
    l1_rule = rules.get("layer1_content_rhythm", {})
    l1_issues: list[str] = []
    dur = float(media["duration_sec"])
    min_dur = float(l1_rule.get("min_duration_sec", 3.0))
    max_dur = float(l1_rule.get("max_duration_sec", 300.0))
    if dur < min_dur:
        l1_issues.append(f"视频时长 {dur}s 短于下限 {min_dur}s")
    if dur > max_dur:
        l1_issues.append(f"视频时长 {dur}s 超过上限 {max_dur}s")
    max_shot = float(l1_rule.get("max_avg_shot_sec", 30.0))
    if float(visual["avg_shot_duration_sec"]) > max_shot and dur > max_shot:
        warnings.append({"layer": "layer1_content_rhythm", "message": f"单幕平均停留 {visual['avg_shot_duration_sec']}s 偏长（建议 <= {max_shot}s）"})
    for msg in l1_issues:
        reasons_reject.append({"layer": "layer1_content_rhythm", "reason": msg})
    layer_checks["layer1_content_rhythm"] = {
        "passed": len(l1_issues) == 0,
        "duration_sec": dur,
        "hook_3s_cut_count": visual.get("hook_3s_cut_count", 0),
        "avg_shot_duration_sec": visual["avg_shot_duration_sec"],
        "issues": l1_issues,
    }

    # 层 2：视觉与排版布局层
    l2_rule = rules.get("layer2_visual_layout", {})
    l2_issues: list[str] = []
    allowed_aspects = set(l2_rule.get("allowed_aspects", []))
    if allowed_aspects and media["aspect_label"] not in allowed_aspects:
        l2_issues.append(
            f"画幅 {media['aspect_label']}（{media['width']}x{media['height']}）不在允许范围 {sorted(allowed_aspects)} 内"
        )
    comp = float(visual["avg_visual_complexity"])
    if "max_visual_complexity" in l2_rule and comp > float(l2_rule["max_visual_complexity"]):
        l2_issues.append(
            f"画面视觉复杂度 {comp} 超出阈值 {l2_rule['max_visual_complexity']}（疑似实拍画面/复杂插画而非纯文字或简约卡片）"
        )
    if "min_visual_complexity" in l2_rule and comp < float(l2_rule["min_visual_complexity"]):
        l2_issues.append(
            f"画面视觉复杂度 {comp} 低于阈值 {l2_rule['min_visual_complexity']}（疑似纯黑/极简无图文卡片）"
        )
    allowed_carriers = set(l2_rule.get("allowed_carriers", []))
    if allowed_carriers and visual["estimated_visual_carrier"] not in allowed_carriers:
        l2_issues.append(
            f"推断画面载体 `{visual['estimated_visual_carrier']}` 不符合本关要求 {sorted(allowed_carriers)}"
        )
    forbidden_tags = {str(t).lower() for t in l2_rule.get("forbidden_tags", [])}
    hit_visual_tags = sorted(tags & forbidden_tags)
    for t in hit_visual_tags:
        l2_issues.append(f"命中本关视觉严禁项标签: `{t}`")
    if l2_rule.get("require_safe_area_clean") and visual.get("safe_area_edge_risks"):
        for risk in visual["safe_area_edge_risks"]:
            if strict:
                l2_issues.append(f"严格模式安全区拦截: {risk}")
            else:
                warnings.append({"layer": "layer2_visual_layout", "message": risk})

    for msg in l2_issues:
        reasons_reject.append({"layer": "layer2_visual_layout", "reason": msg})
    layer_checks["layer2_visual_layout"] = {
        "passed": len(l2_issues) == 0,
        "aspect": media["aspect_label"],
        "resolution": f"{media['width']}x{media['height']}",
        "dominant_bg_hex": visual["dominant_bg_hex"],
        "background_tone": visual["background_tone"],
        "avg_visual_complexity": comp,
        "estimated_visual_carrier": visual["estimated_visual_carrier"],
        "safe_area_edge_risks": visual.get("safe_area_edge_risks", []),
        "issues": l2_issues,
    }

    # 层 3：动效与转场层
    layer_checks["layer3_motion_transition"] = {
        "passed": True,
        "estimated_cut_count": visual["estimated_cut_count"],
        "rhythm_hint": "fast_cut" if visual["avg_shot_duration_sec"] <= 3.0 else "steady_card",
        "issues": [],
    }

    # 层 4：声音与氛围层
    l4_rule = rules.get("layer4_audio_atmosphere", {})
    l4_issues: list[str] = []
    if l4_rule.get("require_audio") and not audio["has_audio"]:
        l4_issues.append("视频缺少音轨，不符合有声/带音乐要求")
    if l4_rule.get("forbid_silent") and audio["is_silent"]:
        l4_issues.append(f"音轨为静音或无效音量（{audio['rms_dbfs']} dBFS）")
    forbidden_audio = set(l4_rule.get("forbidden_audio_carriers", []))
    if audio["estimated_audio_carrier"] in forbidden_audio:
        l4_issues.append(
            f"音轨信号判定为 `{audio['estimated_audio_carrier']}`，命中本关严禁声音载体 {sorted(forbidden_audio)}（{audio['note']}）"
        )
    forbidden_audio_tags = {str(t).lower() for t in l4_rule.get("forbidden_audio_tags", [])}
    for t in sorted(tags & forbidden_audio_tags):
        l4_issues.append(f"命中本关声音严禁项标签: `{t}`")
    if audio["estimated_audio_carrier"] == "mixed_audio" and "speech_or_voiceover_likely" in forbidden_audio:
        msg = "音轨处于音乐/人声混合模糊带，需人工听审 3 秒确认无人声配音"
        if strict:
            l4_issues.append(f"严格模式拒收不确定音轨: {msg}")
        else:
            warnings.append({"layer": "layer4_audio_atmosphere", "message": msg})

    for msg in l4_issues:
        reasons_reject.append({"layer": "layer4_audio_atmosphere", "reason": msg})
    layer_checks["layer4_audio_atmosphere"] = {
        "passed": len(l4_issues) == 0,
        "has_audio": audio["has_audio"],
        "rms_dbfs": audio["rms_dbfs"],
        "estimated_bpm": audio["estimated_bpm"],
        "estimated_audio_carrier": audio["estimated_audio_carrier"],
        "note": audio["note"],
        "issues": l4_issues,
    }

    verdict = "PASS" if len(reasons_reject) == 0 else "REJECT"
    return {
        "schema_version": "aixiao-cut-audit/v1",
        "verdict": verdict,
        "stage": str(rules.get("stage", "custom")),
        "stage_name": str(rules.get("stage_name", "自定义审片规则")),
        "file_name": media["file_name"],
        "reject_reasons": reasons_reject,
        "warnings": warnings,
        "layers": layer_checks,
        "frames": probe["frames"],
    }


def write_audit_markdown(out_dir: Path, report: dict[str, Any], elapsed_sec: float) -> Path:
    icon = "✅ PASS（通过）" if report["verdict"] == "PASS" else "❌ REJECT（打回）"
    lines = [
        f"# 自动审片报告｜{icon}",
        "",
        f"- **目标关卡**：{report['stage_name']}",
        f"- **审片文件**：`{report['file_name']}`",
        f"- **审片耗时**：`{elapsed_sec:.2f}s`",
        "",
        "## 四层逐项判定",
        "",
    ]
    for layer_key, detail in report["layers"].items():
        status = "通过" if detail["passed"] else "不通过"
        lines.append(f"- **{layer_key}**：{status}")
        for issue in detail.get("issues", []):
            lines.append(f"  - ❌ {issue}")
    if report["warnings"]:
        lines.extend(["", "## 复核提示（非硬阻断）", ""])
        for w in report["warnings"]:
            lines.append(f"- ⚠️ [{w['layer']}] {w['message']}")
    lines.extend(["", "## 抽帧证据", ""])
    for fr in report["frames"]:
        lines.append(f"- `{fr['timestamp_sec']:.2f}s`: `{fr['path']}`")
    lines.append("")
    md_path = out_dir / "AUDIT_REPORT.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path


def run_audit(
    *,
    video_path: Path,
    out_dir: Path,
    stage: str | None = None,
    rules_file: Path | None = None,
    observed_tags: list[str] | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    if WORKBENCH_ROOT is None:
        raise RuntimeError("未找到 aixiao-cut 公共引擎 engine/video_probe.py。")
    from engine.video_probe import analyze_video_full

    t0 = time.monotonic()
    rules = load_stage_rules(stage=stage, rules_file=rules_file)
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = analyze_video_full(video_path, out_dir)
    report = evaluate_audit(probe, rules, observed_tags=observed_tags, strict=strict)
    elapsed = round(time.monotonic() - t0, 2)
    report["elapsed_sec"] = elapsed

    json_path = out_dir / "audit-result.json"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path = write_audit_markdown(out_dir, report, elapsed)
    report["audit_json"] = str(json_path)
    report["audit_report_md"] = str(md_path)
    return report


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

    parser = argparse.ArgumentParser(description="video-case-auditor 模式 1：10 秒抽帧与 4 层硬门槛自动审片")
    parser.add_argument("--video", type=Path, required=True, help="待审核本地视频 MP4 路径")
    parser.add_argument("--stage", help="预置关卡编号（如 01、02）")
    parser.add_argument("--rules", type=Path, help="自定义 4 层硬门槛规则 YAML 路径")
    parser.add_argument("--observed-tags", default="", help="可选逗号分隔的视觉/听审标签（如 live_action,voiceover,watermark）")
    parser.add_argument("--strict", action="store_true", help="严格模式：混合模糊音轨或安全区预警直接按 REJECT 打回")
    parser.add_argument("--out", type=Path, required=True, help="审片输出目录（存抽帧与报告）")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = parser.parse_args(argv)

    tags = [t.strip() for t in args.observed_tags.split(",") if t.strip()]
    report = run_audit(
        video_path=args.video,
        out_dir=args.out,
        stage=args.stage,
        rules_file=args.rules,
        observed_tags=tags,
        strict=args.strict,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"[{report['verdict']}] {report['stage_name']} | {report['file_name']} ({report['elapsed_sec']}s)")
        for item in report["reject_reasons"]:
            print(f"  - REJECT [{item['layer']}]: {item['reason']}")
        print(f"报告: {report['audit_report_md']}")
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
