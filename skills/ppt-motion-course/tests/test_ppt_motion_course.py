"""第 02 关 ppt-motion-course 回归测试（assets 优先读取、缺图补卡、声画时长对齐与渲染烟测）。"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from PIL import Image

from engine.assets import synthesize_bgm_wav

SAMPLE_COURSE_COPY = """为什么你做的 PPT 别人划两秒就走了？
因为静态画面没有视线引导。
第一，每页只留 1 个核心重点，把多余字删掉。
第二，讲到哪一块，镜头就平滑推近高亮哪一块。
第三，配音和字幕同步对齐，观众听着看着都不累。"""


def _load_runner():
    script = Path(__file__).resolve().parent.parent / "scripts" / "run_ppt_course.py"
    spec = importlib.util.spec_from_file_location("run_ppt_course", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_assets_priority_and_missing_card_fallback(tmp_path: Path):
    runner = _load_runner()
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    img_path = assets_dir / "01-slide.png"
    Image.new("RGB", (800, 600), (245, 240, 230)).save(img_path)

    res = runner.run_pipeline(
        raw_text=SAMPLE_COURSE_COPY,
        style="A",
        assets_dir=assets_dir,
        out_dir=tmp_path / "dry-a",
        render=False,
    )
    assert res["mode"] == "dry-run"
    assert res["passed"] is True
    outline = Path(res["outline_md"]).read_text(encoding="utf-8")
    assert "user_asset:01-slide.png" in outline
    assert "auto_card" in outline
    assert Path(res["missing_image_prompts_md"]).is_file()


def test_real_render_voice_alignment_and_whiteboard(tmp_path: Path):
    runner = _load_runner()
    # 用可控时长的本地 WAV 模拟用户自有录音，验证 ffprobe 精确驱动时间轴与字幕对齐
    voice_wav = synthesize_bgm_wav(tmp_path / "user-voice.wav", duration_sec=6.0, mood="warm_piano")
    res = runner.run_pipeline(
        raw_text=SAMPLE_COURSE_COPY,
        style="B",
        voice_file=voice_wav,
        out_dir=tmp_path / "render-b",
        render=True,
        scale=0.5,
        fps=10,
    )
    assert res["mode"] == "rendered"
    assert res["passed"] is True
    assert abs(res["duration_sec"] - 6.0) < 0.2
    assert res["media_probe"]["has_audio"] is True
    srt_text = Path(res["subtitles_srt"]).read_text(encoding="utf-8")
    assert "00:00:00,000 -->" in srt_text
    assert Path(res["mp4"]).stat().st_size > 10_000


def test_news_flash_style_c_bgm_only_smoke(tmp_path: Path):
    runner = _load_runner()
    res = runner.run_pipeline(
        raw_text=SAMPLE_COURSE_COPY,
        style="C",
        out_dir=tmp_path / "render-c",
        render=True,
        scale=0.5,
        fps=10,
    )
    assert res["mode"] == "rendered"
    assert res["passed"] is True
    assert res["audio_alignment"]["voice_source"] == "none_bgm_only"
    assert Path(res["mp4"]).stat().st_size > 10_000
