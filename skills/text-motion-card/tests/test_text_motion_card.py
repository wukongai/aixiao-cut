"""第 01 关 text-motion-card 回归测试（大纲、三风格反差、安全区拦截、真实渲染烟测）。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from engine.safe_area import validate_safe_area_config

SAMPLE_COPY = """读完《纳瓦尔宝典》，最值钱的 3 句话：
1. 别靠出租时间赚钱，要造睡后资产。
2. 专长无法培训，只能从热爱里长出来。
3. 用代码和媒体，把判断力免费复制一万份。"""


def _load_runner():
    script = Path(__file__).resolve().parent.parent / "scripts" / "run_text_motion.py"
    spec = importlib.util.spec_from_file_location("run_text_motion", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_three_styles_are_distinct_and_bgm_only():
    runner = _load_runner()
    a = runner.load_local_template("A")
    b = runner.load_local_template("B")
    c = runner.load_local_template("C")
    assert len({a["palette"]["background"], b["palette"]["background"], c["palette"]["background"]}) == 3
    assert len({a["audio"]["bgm_mood"], b["audio"]["bgm_mood"], c["audio"]["bgm_mood"]}) == 3
    for tpl in (a, b, c):
        assert tpl["audio"]["mode"] == "bgm_only"
        assert tpl["audio"]["forbid_voiceover"] is True


def test_dry_run_generates_outline_without_mp4(tmp_path: Path):
    runner = _load_runner()
    res = runner.run_pipeline(raw_text=SAMPLE_COPY, style="A", out_dir=tmp_path / "demo-a", render=False)
    assert res["mode"] == "dry-run"
    assert res["passed"] is True
    assert res["mp4"] is None
    assert Path(res["outline_md"]).is_file()
    assert Path(res["index_html"]).is_file()
    assert "睡后资产" in Path(res["outline_md"]).read_text(encoding="utf-8")
    assert "~~出租时间~~" in Path(res["outline_md"]).read_text(encoding="utf-8")


def test_safe_area_rejects_watermark_and_overflow():
    bad = validate_safe_area_config(
        canvas={"width": 1080, "height": 1920},
        safe_area={"top_ratio": 0.10, "bottom_ratio": 0.12, "right_ratio": 0.08, "left_ratio": 0.06},
        texts=["测试水印示例"],
        font_family="Hiragino Sans GB",
    )
    assert bad["passed"] is False
    assert any("顶部留空不足" in e for e in bad["errors"])
    assert any("底部留空不足" in e for e in bad["errors"])
    assert any("右侧留空不足" in e for e in bad["errors"])
    assert any("测试水印" in e for e in bad["errors"])


def test_real_render_smoke_style_b(tmp_path: Path):
    runner = _load_runner()
    res = runner.run_pipeline(
        raw_text=SAMPLE_COPY,
        style="B",
        out_dir=tmp_path / "demo-b",
        render=True,
        scale=0.5,
        fps=10,
    )
    assert res["mode"] == "rendered"
    assert res["passed"] is True
    mp4 = Path(res["mp4"])
    assert mp4.is_file() and mp4.stat().st_size > 10_000
    assert res["media_probe"]["has_audio"] is True
    assert res["media_probe"]["width"] == 540
    assert res["media_probe"]["height"] == 960
