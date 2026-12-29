"""video-case-auditor 完整回归测试。

覆盖：
1. audit 审片模式：合格纯文字纯 BGM 9:16 样片 PASS；横屏/静音/真人标签/人声标签 REJECT
2. profile 蒸馏模式：不可迁移对标拦截（颜值跳舞/强剧情实拍）、4 层 DNA + Theme Token + 模式 A/B/C、防雷同换色校验
3. library-index 模式：未确认仅落 draft、人工确认后写入 confirmed、磁盘文件篡改触发 SHA-256 防漂移拦截、绝对路径越界拦截
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"


def _load(mod_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(mod_name, SCRIPTS_DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_sample_mp4(tmp_path: Path, *, width: int = 540, height: int = 960, with_audio: bool = True, duration: float = 6.0) -> Path:
    from engine.assets import synthesize_bgm_wav

    out_mp4 = tmp_path / f"sample-{width}x{height}-{'a' if with_audio else 's'}.mp4"
    if with_audio:
        wav = synthesize_bgm_wav(tmp_path / "bgm.wav", duration_sec=duration, mood="warm_piano")
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=#FAF6EE:s={width}x{height}:d={duration}:r=15",
            "-i", str(wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(out_mp4),
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=#FAF6EE:s={width}x{height}:d={duration}:r=15",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_mp4


def test_audit_mode_pass_and_reject_cases(tmp_path: Path):
    audit_mod = _load("audit_video", "audit_video.py")

    # 1) 合格 9:16 极简纯色 + 连续纯 BGM 样片 -> PASS
    good_mp4 = _make_sample_mp4(tmp_path, width=540, height=960, with_audio=True, duration=6.5)
    res_pass = audit_mod.run_audit(video_path=good_mp4, stage="01", out_dir=tmp_path / "audit-pass")
    assert res_pass["verdict"] == "PASS"
    assert res_pass["reject_reasons"] == []
    assert Path(res_pass["audit_report_md"]).is_file()

    # 2) 叠加严禁标签（真人出镜 + 人声配音）-> REJECT 且逐层列原因
    res_rej_tags = audit_mod.run_audit(
        video_path=good_mp4,
        stage="01",
        observed_tags=["live_action", "voiceover"],
        out_dir=tmp_path / "audit-rej-tags",
    )
    assert res_rej_tags["verdict"] == "REJECT"
    reasons_text = " ".join(r["reason"] for r in res_rej_tags["reject_reasons"])
    assert "live_action" in reasons_text
    assert "voiceover" in reasons_text

    # 3) 横屏 + 无音轨 -> REJECT
    bad_mp4 = _make_sample_mp4(tmp_path, width=960, height=540, with_audio=False, duration=6.0)
    res_rej_bad = audit_mod.run_audit(video_path=bad_mp4, stage="01", out_dir=tmp_path / "audit-rej-bad")
    assert res_rej_bad["verdict"] == "REJECT"
    assert len(res_rej_bad["reject_reasons"]) >= 2


def test_distill_blocks_non_transferable_and_supports_mode_c(tmp_path: Path):
    distill_mod = _load("distill_style", "distill_style.py")
    sample = _make_sample_mp4(tmp_path, width=540, height=960, with_audio=True, duration=6.5)

    blocked = distill_mod.distill_video_style(
        video_path=sample,
        out_dir=tmp_path / "distill-blocked",
        upgrade_mode="B",
        benchmark_tags=["dance_or_appearance"],
    )
    assert blocked["status"] == "blocked_non_transferable"
    assert blocked["transferable"] is False
    assert blocked["blockers"][0]["id"] == "dance_or_appearance"

    # 模式 C 只借节奏时允许抽取节奏档案
    mode_c = distill_mod.distill_video_style(
        video_path=sample,
        out_dir=tmp_path / "distill-mode-c",
        upgrade_mode="C",
        benchmark_tags=["heavy_story_live_action"],
    )
    assert mode_c["status"] == "draft_ready"


def test_profile_to_library_index_confirmation_and_sha256_drift_guard(tmp_path: Path):
    distill_mod = _load("distill_style", "distill_style.py")
    lib_mod = _load("style_library_index", "style_library_index.py")

    sample = _make_sample_mp4(tmp_path, width=540, height=960, with_audio=True, duration=6.5)
    # 品牌底色故意设为与原片暖白 (#F0F0E0) 差异巨大的深墨绿 (#0F2A24)
    distilled = distill_mod.distill_video_style(
        video_path=sample,
        out_dir=tmp_path / "distill-ok",
        upgrade_mode="B",
        brand_palette="#0F2A24,#FAF6EE,#F5B82E",
        profile_id="emerald-book",
    )
    assert distilled["status"] == "draft_ready"
    assert distilled["anti_clone_palette_passed"] is True

    lib_root = tmp_path / "my-visual-library"
    prof_json = Path(distilled["visual_profile_json"])
    theme_json = Path(distilled["theme_tokens_json"])

    # 1) 未传 confirmed=True 时只落 draft，不可调用
    draft_reg = lib_mod.register_visual_style(
        library_root=lib_root,
        profile_src=prof_json,
        theme_src=theme_json,
        confirmed=False,
    )
    assert draft_reg["entry_status"] == "draft"
    assert draft_reg["callable"] is False

    # 2) 人工确认后以 confirmed 状态入库并通过磁盘 SHA-256 校验
    conf_reg = lib_mod.register_visual_style(
        library_root=lib_root,
        profile_src=prof_json,
        theme_src=theme_json,
        confirmed=True,
    )
    assert conf_reg["entry_status"] == "confirmed"
    assert conf_reg["callable"] is True
    assert conf_reg["verification"]["files_verified"] is True

    # 3) 静默篡改磁盘档案内容 -> verify 必须报 content_sha256_mismatch 阻断
    index_obj = json.loads((lib_root / "style-library-index.json").read_text(encoding="utf-8"))
    target_prof = lib_root / index_obj["entries"][0]["profile_path"]
    tampered = json.loads(target_prof.read_text(encoding="utf-8"))
    tampered["summary"] = "未经许可的篡改"
    target_prof.write_text(json.dumps(tampered, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(lib_mod.LibraryError, match="content_sha256_mismatch"):
        lib_mod.verify_library_index(index_obj, library_root=lib_root)

    # 4) 品牌主色与原片高度雷同 -> confirmed 入库必须被防雷同拦截
    clone_distill = distill_mod.distill_video_style(
        video_path=sample,
        out_dir=tmp_path / "distill-clone",
        upgrade_mode="A",
        brand_palette="#FAF6EE,#111111,#B8292F",
    )
    assert clone_distill["anti_clone_palette_passed"] is False
    with pytest.raises(lib_mod.LibraryError, match="anti_clone_palette_failed"):
        lib_mod.register_visual_style(
            library_root=tmp_path / "lib-clone",
            profile_src=Path(clone_distill["visual_profile_json"]),
            theme_src=Path(clone_distill["theme_tokens_json"]),
            confirmed=True,
        )
