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


def test_one_line_matches_multiline_and_keeps_beats():
    runner = _load_runner()
    for style, duration in zip("ABC", (20, 18, 16)):
        template = runner.load_local_template(style)
        a = runner.build_text_motion_brief(SAMPLE_COPY, template)
        b = runner.build_text_motion_brief(SAMPLE_COPY.replace("\n", ""), template)
        assert a.beats == b.beats
        assert [x.highlight for x in b.beats] == ["3 句话", "睡后资产", "热爱", "一万份"]
        assert b.beats[1].strike_text == "出租时间"
        assert len(b.beats) == 4 and b.total_duration_sec == duration


def test_second_script_and_static_shell(tmp_path):
    import json
    runner = _load_runner()
    raw = "阅读笔记，练好 2 点：1. 不要盲目重复，要改成刻意练习。2. 先定目标，每天练习十分钟。"
    for style in "ABC":
        out = tmp_path / style
        result = runner.run_pipeline(raw_text=raw, style=style, out_dir=out)
        assert result["passed"]
        data = json.loads((out / "brief.json").read_text(encoding="utf-8"))
        assert data["source_text"] == raw and len(data["beats"]) == 3
        assert [b["highlight"] for b in data["beats"]] == ["2 点", "刻意练习", "十分钟"]
        assert "纳瓦尔" not in (out / "content.js").read_text(encoding="utf-8")
        assert "阅读笔记" not in (out / "index.html").read_text(encoding="utf-8")
        assert (out / "artwork.js").read_bytes() == (
            runner.TEMPLATES_DIR / "golden" / runner.load_local_template(style)["artwork"]
        ).read_bytes()


def test_copy_is_not_executable_and_does_not_split_decimals(tmp_path):
    runner = _load_runner()
    raw = "每周读 2.5 小时。</script><script>alert(1)</script>"
    result = runner.run_pipeline(raw_text=raw, style="A", out_dir=tmp_path)
    assert result["passed"]
    assert "</script>" not in (tmp_path / "content.js").read_text(encoding="utf-8")
    assert "2.5" in (tmp_path / "OUTLINE.md").read_text(encoding="utf-8")


def test_block_bad_audio_and_watermark(tmp_path):
    import pytest
    runner = _load_runner()
    from golden_render import choose_music
    opts = dict(runner.load_local_template("A")["audio"])
    opts["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="配乐指纹"):
        choose_music(runner.TEMPLATES_DIR, opts, None, {})
    missing = runner.run_pipeline(raw_text=SAMPLE_COPY, style="C", out_dir=tmp_path / "missing",
                                  bgm_file=tmp_path / "missing.wav", render=True)
    assert not missing["passed"] and not missing["mp4"]
    blocked = runner.run_pipeline(raw_text="Watermark 试片", style="B", out_dir=tmp_path / "wm",
                                  render=True)
    assert not blocked["passed"] and blocked["mode"] == "blocked"
    assert not list(tmp_path.rglob("*.mp4"))


def test_does_not_overwrite_movie(tmp_path):
    import pytest
    runner = _load_runner()
    movie = tmp_path / "renders" / "old.mp4"
    movie.parent.mkdir()
    movie.write_bytes(b"keep this")
    with pytest.raises(FileExistsError):
        runner.run_pipeline(raw_text=SAMPLE_COPY, style="A", out_dir=tmp_path, render=True)
    assert movie.read_bytes() == b"keep this"


def test_measures_actual_motion_and_rejects_extra_text(tmp_path):
    import pytest
    runner = _load_runner()
    from golden_checks import inspect_project
    import json
    res = runner.run_pipeline(raw_text="开始练习，先做 2 步：1. 一次只做一件事。2. 留出十分钟。",
                              style="C", out_dir=tmp_path)
    report = json.loads(Path(res["qa_manifest"]).read_text(encoding="utf-8"))
    js = tmp_path / "artwork.js"
    original = js.read_text(encoding="utf-8")
    for command, error in [('letter("无关标记", 440, 700, 75, "#222");', "额外文字"),
                           ('ctx.translate(0, t > 1 ? 310 : 0);', "越界")]:
        js.write_text(original.replace("const {number", command + "\n  const {number", 1), encoding="utf-8")
        with pytest.raises((RuntimeError, ValueError), match=error):
            inspect_project(tmp_path, 4, res["duration_sec"], tmp_path / "ref.gray", report)


def test_same_preview_can_resume_but_unrelated_html_cannot(tmp_path):
    import pytest
    runner = _load_runner()
    html = tmp_path / "index.html"
    html.write_text("unrelated", encoding="utf-8")
    with pytest.raises(FileExistsError):
        runner.run_pipeline(raw_text=SAMPLE_COPY, style="A", out_dir=tmp_path)
    assert html.read_text(encoding="utf-8") == "unrelated"
    dest = tmp_path / "preview"
    for _ in range(2):
        assert runner.run_pipeline(raw_text=SAMPLE_COPY, style="C", out_dir=dest)["passed"]
    with pytest.raises(FileExistsError):
        runner.run_pipeline(raw_text=SAMPLE_COPY, style="B", out_dir=dest)
    (tmp_path / "redirect").symlink_to(dest, target_is_directory=True)
    with pytest.raises(ValueError):
        runner.run_pipeline(raw_text=SAMPLE_COPY, style="C", out_dir=tmp_path / "redirect")


def test_title_repeated_in_header_is_not_counted_as_body(tmp_path):
    import json
    runner = _load_runner()
    from golden_checks import inspect_project
    res = runner.run_pipeline(raw_text="《练习手册》\n1. 放下手机，专心练习十分钟。", style="C", out_dir=tmp_path)
    report = json.loads(Path(res["qa_manifest"]).read_text(encoding="utf-8"))
    inspect_project(tmp_path, 4, res["duration_sec"], tmp_path / "ref.gray", report)
    assert report["composition"]["min_body_px"] > 51
