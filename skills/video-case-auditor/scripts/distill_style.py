#!/usr/bin/env python3
"""模式 2 Step A：profile 爆款风格蒸馏脚本（第 11 关核心）。

能力：
1. 不可迁移对标拦截（过滤强剧情实拍/颜值跳舞/电影特效等不可复用结构）；
2. 提取 VideoFactory 4 层视频视觉 DNA + Remotion/HyperFrames 兼容 Theme Token；
3. 生成 3 种微升级模式（A 高保真骨架复刻 / B 跨行业换肤微升级 / C 只借节奏融入已有模板）与负迁移防抄袭红线；
4. 强制产出 status="draft" 提案与一页人工确认单，绝不跳过人工确认直接入库。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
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

DEFAULT_BRAND_PALETTE = ("#0F2A24", "#FAF6EE", "#F5B82E")

UPGRADE_MODES = {
    "A": {
        "name": "模式 A｜高保真骨架复刻",
        "keep": "严格保留原片切镜秒数、布局构图与动效节奏",
        "replace": "100% 替换台词文案、品牌三色、字体与免版权 BGM，彻底清除原水印",
    },
    "B": {
        "name": "模式 B｜跨行业换肤微升级（推荐）",
        "keep": "保留爆款前 3 秒留存节奏、视觉层级与字号反差",
        "replace": "全量替换行业案例、品牌配色、字族与声音情绪，消除任何雷同感",
    },
    "C": {
        "name": "模式 C｜只借节奏融入已有模板",
        "keep": "仅提取前 3 秒钩子切换频率与单幕停留秒数",
        "replace": "整体视觉与声音完全沿用自己第 01/02 关已有招牌模板",
    },
}

DEFAULT_TRANSFER_REDLINES = [
    "严禁照搬原片台词、案例故事、专属观点或口播原文",
    "严禁保留原片水印、台标、账号标识与原片受版权保护音轨",
    "品牌主底色与强调色必须替换为己方品牌配色（RGB 欧氏距离 >= 45）",
]


def _standalone_self_check() -> dict[str, Any]:
    blocklist = RULES_DIR / "non-transferable-blocklist.yaml"
    ok = blocklist.is_file() and "dance_or_appearance" in blocklist.read_text(encoding="utf-8")
    return {
        "mode": "self-check",
        "passed": ok,
        "skill": "video-case-auditor",
        "component": "distill_style",
        "upgrade_modes": sorted(UPGRADE_MODES),
        "errors": [] if ok else ["缺少不可迁移对标黑名单 rules/non-transferable-blocklist.yaml"],
    }


def _hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    s = hex_str.strip().lstrip("#")
    if len(s) != 6 or not re.fullmatch(r"[0-9A-Fa-f]{6}", s):
        raise ValueError(f"无效颜色 hex 值（需 6 位如 #0F2A24）: {hex_str}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _color_distance(hex_a: str, hex_b: str) -> float:
    ra, ga, ba = _hex_to_rgb(hex_a)
    rb, gb, bb = _hex_to_rgb(hex_b)
    return round(math.sqrt((ra - rb) ** 2 + (ga - gb) ** 2 + (ba - bb) ** 2), 2)


def _canonical_sha256(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def check_transferability(probe: dict[str, Any], benchmark_tags: list[str] | None = None) -> dict[str, Any]:
    """先拦截不可迁移对标（强剧情实拍/颜值跳舞/电影特效等）。"""
    import yaml

    cfg = yaml.safe_load((RULES_DIR / "non-transferable-blocklist.yaml").read_text(encoding="utf-8"))
    blocked_defs = {item["id"]: item for item in cfg.get("blocked_tags", [])}
    thresholds = cfg.get("signal_thresholds", {})

    tags = {t.strip().lower() for t in (benchmark_tags or []) if t.strip()}
    blockers: list[dict[str, str]] = []
    for tag in sorted(tags):
        if tag in blocked_defs:
            d = blocked_defs[tag]
            blockers.append({"id": tag, "label": d["label"], "reason": d["reason"], "alternative": d["alternative"]})

    comp = float(probe["visual"]["avg_visual_complexity"])
    max_comp = float(thresholds.get("max_transferable_complexity", 0.78))
    if comp > max_comp:
        blockers.append(
            {
                "id": "high_live_action_complexity",
                "label": "高复杂度实拍/特效画面",
                "reason": f"画面视觉复杂度 {comp} 超过可程序化迁移上限 {max_comp}，大概率依赖强实拍或复杂特效。",
                "alternative": "改选纯文字/卡片/图文/结构化口播包装对标，或仅以模式 C 借其前 3 秒节奏。",
            }
        )

    dur = float(probe["media"]["duration_sec"])
    if dur < float(thresholds.get("min_duration_sec", 4.0)):
        blockers.append(
            {
                "id": "too_short",
                "label": "时长过短",
                "reason": f"参考视频仅 {dur}s，缺乏完整留存节奏结构。",
                "alternative": "选择 10–90 秒完整爆款视频。",
            }
        )

    return {
        "transferable": len(blockers) == 0,
        "blockers": blockers,
    }


def _parse_brand_palette(raw: str | None) -> tuple[str, str, str]:
    if not raw or not raw.strip():
        return DEFAULT_BRAND_PALETTE
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if len(parts) != 3:
        raise ValueError("品牌配色必须提供 3 个逗号分隔的 hex 颜色：背景,正文,强调色（如 #0F2A24,#FAF6EE,#F5B82E）。")
    for p in parts:
        _hex_to_rgb(p)
    return (parts[0].upper(), parts[1].upper(), parts[2].upper())


def distill_video_style(
    *,
    video_path: Path,
    out_dir: Path,
    profile_id: str = "",
    display_name: str = "",
    upgrade_mode: str = "B",
    brand_palette: str | None = None,
    benchmark_tags: list[str] | None = None,
    applicable_stages: list[str] | None = None,
) -> dict[str, Any]:
    if WORKBENCH_ROOT is None:
        raise RuntimeError("未找到 aixiao-cut 公共引擎 engine/video_probe.py。")
    from engine.video_probe import analyze_video_full

    mode_key = upgrade_mode.strip().upper()
    if mode_key not in UPGRADE_MODES:
        raise ValueError("upgrade_mode 仅支持 A / B / C。")

    bg_hex, fg_hex, accent_hex = _parse_brand_palette(brand_palette)
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = analyze_video_full(video_path, out_dir)
    transfer_check = check_transferability(probe, benchmark_tags=benchmark_tags)

    if not transfer_check["transferable"] and mode_key != "C":
        return {
            "status": "blocked_non_transferable",
            "transferable": False,
            "blockers": transfer_check["blockers"],
            "suggestion": "该对标属于不可迁移形态，已拦截蒸馏；若只借其前 3 秒节奏，请改用 --upgrade-mode C。",
        }

    media = probe["media"]
    visual = probe["visual"]
    audio = probe["audio"]
    src_bg = visual["dominant_bg_hex"]
    palette_dist = _color_distance(src_bg, bg_hex)
    anti_clone_ok = palette_dist >= 45.0 or mode_key == "C"

    slug = profile_id.strip() or re.sub(r"[^a-z0-9-]+", "-", video_path.stem.lower()).strip("-") or "distilled-style"
    slug = f"visual-{slug[:40]}"
    title = display_name.strip() or f"蒸馏风格｜{video_path.stem[:18]}（模式{mode_key}）"
    stages = applicable_stages or (
        ["01-纯文字动效", "11-爆款风格蒸馏"]
        if visual["estimated_visual_carrier"] == "pure_text_or_minimal_card"
        else ["02-PPT与图文动效", "11-爆款风格蒸馏"]
    )

    four_layer_dna = {
        "layer1_content_rhythm": {
            "duration_sec": media["duration_sec"],
            "hook_3s_cuts": visual["hook_3s_cut_count"],
            "avg_shot_duration_sec": visual["avg_shot_duration_sec"],
            "estimated_total_cuts": visual["estimated_cut_count"],
            "transfer_rule": "仅继承留存节奏与切页频率，严禁复制原片台词与案例故事",
        },
        "layer2_visual_layout": {
            "aspect_ratio": media["aspect_label"],
            "canvas": {"width": 1080, "height": 1920} if media["aspect_label"] == "9:16" else {"width": media["width"], "height": media["height"]},
            "carrier": visual["estimated_visual_carrier"],
            "source_dominant_bg_hex": src_bg,
            "source_background_tone": visual["background_tone"],
            "target_brand_palette": {
                "background": bg_hex,
                "text": fg_hex,
                "accent": accent_hex,
            },
            "palette_distance_from_source": palette_dist,
            "anti_clone_palette_passed": anti_clone_ok,
            "safe_area": {"top_ratio": 0.16, "bottom_ratio": 0.23, "right_ratio": 0.16, "left_ratio": 0.08},
        },
        "layer3_motion_transition": {
            "enter_motion": "punch_pop" if visual["avg_shot_duration_sec"] <= 3.2 else "soft_fade_rise",
            "emphasis_mechanism": "inline_accent_highlight",
            "cut_style": "crisp_cut" if visual["estimated_cut_count"] >= 4 else "smooth_dissolve",
        },
        "layer4_audio_atmosphere": {
            "source_audio_carrier": audio["estimated_audio_carrier"],
            "estimated_bpm": audio["estimated_bpm"],
            "sync_strategy": "beat_driven" if audio["estimated_audio_carrier"] == "bgm_dominant" else "speech_duration_driven",
            "target_bgm_mood": "dark_tension" if audio["estimated_bpm"] >= 110 else "warm_piano",
        },
    }

    theme_tokens = {
        "schema_version": "aixiao-cut-theme-tokens/v1",
        "profile_id": slug,
        "upgrade_mode": mode_key,
        "compatible_renderers": ["hyperframes", "remotion", "pillow-ffmpeg"],
        "canvas": four_layer_dna["layer2_visual_layout"]["canvas"],
        "safe_area": four_layer_dna["layer2_visual_layout"]["safe_area"],
        "colors": {
            "background": bg_hex,
            "text": fg_hex,
            "accent": accent_hex,
            "muted": "#94A3B8" if _hex_to_rgb(bg_hex)[0] < 100 else "#64748B",
        },
        "typography": {
            "font_family_stack": "'PingFang SC', 'Hiragino Sans GB', 'Noto Sans CJK SC', sans-serif",
            "headline_px": 72 if visual["avg_shot_duration_sec"] <= 3.2 else 64,
            "body_px": 38,
            "headline_to_body_ratio": 1.89 if visual["avg_shot_duration_sec"] <= 3.2 else 1.68,
        },
        "timing": {
            "default_beat_sec": max(2.2, min(5.5, float(visual["avg_shot_duration_sec"]))),
            "enter_motion": four_layer_dna["layer3_motion_transition"]["enter_motion"],
            "sync_strategy": four_layer_dna["layer4_audio_atmosphere"]["sync_strategy"],
        },
    }

    profile_payload = {
        "schema_version": "aixiao-cut-visual-profile/v1",
        "id": slug,
        "display_name": title,
        "version": "v1",
        "mode": "public_benchmark_distill",
        "status": "draft",
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source_benchmark_file": video_path.name,
        "applicable_stages": stages,
        "upgrade_mode": mode_key,
        "upgrade_mode_spec": UPGRADE_MODES[mode_key],
        "upgrade_options": UPGRADE_MODES,
        "four_layer_dna": four_layer_dna,
        "transfer_redlines": list(DEFAULT_TRANSFER_REDLINES),
        "limitations": [
            "本档案由单条参考视频蒸馏生成，当前为待人工确认草案（draft），未确认前不得直接入库激活。",
            "严禁借用原片台词、案例故事与水印；首次实片产出后仍需通过 3 眼手机安全区人工复核。",
        ],
        "summary": f"{UPGRADE_MODES[mode_key]['name']}：平均单幕 {visual['avg_shot_duration_sec']}s、品牌主色已换为 {bg_hex}/{accent_hex}、声音策略 {four_layer_dna['layer4_audio_atmosphere']['sync_strategy']}。",
    }

    profile_path = out_dir / "visual-profile.json"
    theme_path = out_dir / "theme-tokens.json"
    profile_path.write_text(json.dumps(profile_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    theme_path.write_text(json.dumps(theme_tokens, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    confirm_md = out_dir / "DISTILL_CONFIRMATION.md"
    confirm_md.write_text(
        "\n".join(
            [
                f"# 爆款视觉蒸馏确认单（待人工确认｜status: draft）",
                "",
                f"- **档案 ID**：`{slug}`（`v1`）",
                f"- **推荐微升级模式**：{UPGRADE_MODES[mode_key]['name']}",
                f"- **保留什么**：{UPGRADE_MODES[mode_key]['keep']}",
                f"- **全量替换**：{UPGRADE_MODES[mode_key]['replace']}",
                f"- **防雷同换色距离**：原底色 `{src_bg}` → 品牌底色 `{bg_hex}`（RGB 距离 `{palette_dist}`，{'✅ 通过' if anti_clone_ok else '❌ 距离过近，请更换更鲜明的品牌底色'}）",
                "",
                "## 四层视觉 DNA 摘要",
                f"1. **内容与节奏**：全片 `{media['duration_sec']}s`，前 3 秒切镜 `{visual['hook_3s_cut_count']}` 次，平均单幕 `{visual['avg_shot_duration_sec']}s`",
                f"2. **视觉与排版**：画幅 `{media['aspect_label']}`，载体 `{visual['estimated_visual_carrier']}`，目标品牌三色 `{bg_hex} / {fg_hex} / {accent_hex}`",
                f"3. **动效与转场**：入场 `{four_layer_dna['layer3_motion_transition']['enter_motion']}`，切镜 `{four_layer_dna['layer3_motion_transition']['cut_style']}`",
                f"4. **声音与氛围**：源音轨 `{audio['estimated_audio_carrier']}`，估算 BPM `{audio['estimated_bpm']}`，声画对齐 `{four_layer_dna['layer4_audio_atmosphere']['sync_strategy']}`",
                "",
                "## 负迁移防抄袭红线",
                *[f"- {r}" for r in DEFAULT_TRANSFER_REDLINES],
                "",
                "> ⚠️ **人工确认停点**：核对无误后，再调用 `scripts/style_library_index.py register --confirm` 写入个人视觉风格库。",
                "",
            ]
        ),
        encoding="utf-8",
    )

    return {
        "status": "draft_ready",
        "transferable": True,
        "anti_clone_palette_passed": anti_clone_ok,
        "profile_id": slug,
        "profile_sha256": _canonical_sha256(profile_payload),
        "theme_sha256": _canonical_sha256(theme_tokens),
        "visual_profile_json": str(profile_path),
        "theme_tokens_json": str(theme_path),
        "confirmation_md": str(confirm_md),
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

    parser = argparse.ArgumentParser(description="video-case-auditor 模式 2A：不可迁移拦截 + 4 层视觉 DNA 蒸馏")
    parser.add_argument("--video", type=Path, required=True, help="参考爆款本地 MP4 路径")
    parser.add_argument("--upgrade-mode", choices=["A", "B", "C"], default="B", help="微升级模式：A/B/C")
    parser.add_argument("--brand-palette", default="#0F2A24,#FAF6EE,#F5B82E", help="目标品牌三色：背景,正文,强调色")
    parser.add_argument("--benchmark-tags", default="", help="可选逗号分隔的对标特征标签（如 dance_or_appearance,heavy_story_live_action）")
    parser.add_argument("--profile-id", default="", help="可选自定义风格档案 ID")
    parser.add_argument("--display-name", default="", help="可选展示名称")
    parser.add_argument("--out", type=Path, required=True, help="蒸馏草案输出目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果")
    args = parser.parse_args(argv)

    tags = [t.strip() for t in args.benchmark_tags.split(",") if t.strip()]
    res = distill_video_style(
        video_path=args.video,
        out_dir=args.out,
        profile_id=args.profile_id,
        display_name=args.display_name,
        upgrade_mode=args.upgrade_mode,
        brand_palette=args.brand_palette,
        benchmark_tags=tags,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"[{res['status']}] transferable={res['transferable']}")
        if res.get("confirmation_md"):
            print(f"确认单: {res['confirmation_md']}")
        for blk in res.get("blockers", []):
            print(f"  - 拦截 [{blk['id']}]: {blk['reason']} -> 建议: {blk['alternative']}")
    return 0 if res["status"] == "draft_ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
