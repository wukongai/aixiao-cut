"""Behavior of the public course entry point. No personal media or online synthesis."""
import json
import sys
import wave
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL/"scripts"))
from run_ppt_course import run_pipeline
from course_edits import apply_edits, parse_edit
from course_timing import read_srt, srt_content


def project(res):
    return json.loads(Path(res["project"]).read_text(encoding="utf8"))


def test_case_one_and_original_formats(tmp_path):
    first = run_pipeline(storyboard=SKILL/"examples/opening.json", out_dir=tmp_path/"course")
    base = project(first)["base"]
    assert first["mode"] == "dry-run" and base["aspect"] == "16:9"
    assert [p["kind"] for p in base["pages"]] == ["cover", "focus", "cards"]
    assert [x["title"] for x in base["pages"][2]["items"]] == ["为什么换", "怎么学", "练什么"]
    assert "avatar" not in base and not list((tmp_path/"course").glob("*.m4a"))
    for style in ("A", "B"):
        p = project(run_pipeline(storyboard=SKILL/"examples/portrait.json", style=style, out_dir=tmp_path/style))
        assert p["base"]["aspect"] == "9:16"
        assert [s["art"] for s in p["base"]["pages"]] == list(range(6))


def test_disjoint_changes_and_single_page_restore(tmp_path):
    res = run_pipeline(storyboard=SKILL/"examples/three-steps.json", out_dir=tmp_path/"sample")
    data = project(res)
    base = data["base"]
    edits = apply_edits(base, {}, ["只把第二页下划线改成蓝色", "只把第三页换成白板手绘风"])
    assert edits == {"2": {"line": "#2563DB"}, "3": {"style": "B"}}
    assert apply_edits(base, edits, ["恢复第二页原样"]) == {"3": {"style": "B"}}
    assert apply_edits(base, edits, [], reset=True) == {}
    assert apply_edits(base, {}, ["最后一页改成蓝色"]) == {"3": {"accent": "#2563DB"}}
    assert project(res) == data
    for bad in ("把第零页改成红色", "只把第5页改成蓝色", "前两页改成蓝色", "第二、三页改成红色",
                "2.line=url(bad)", "第三页下划线改成蓝色", "第二页下划线改个颜色"):
        with pytest.raises(ValueError):
            apply_edits(base, edits, [bad])
    with pytest.raises(ValueError):
        run_pipeline(from_project=tmp_path/"sample", out_dir=tmp_path/"sample", edits=["主色改成绿色"])


def test_illustrations_do_not_recolor_unrelated_decorations(tmp_path):
    b = project(run_pipeline(storyboard=SKILL/"examples/portrait.json", out_dir=tmp_path/"p"))["base"]
    with pytest.raises(ValueError):
        apply_edits(b, {}, ["第二页下划线改成蓝色"])
    assert apply_edits(b, {"2": {"style":"B"}}, ["第二页下划线改成蓝色"])["2"]["line"] == "#2563DB"
    assert parse_edit("2.line=#AC3F18") == (2, "line", "#AC3F18")


def test_recording_no_clone_and_exact_edit(tmp_path):
    wav, srt = tmp_path/"local.wav", tmp_path/"local.srt"
    with wave.open(str(wav), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        f.writeframes(b"\x10\x00\xef\xff"*24000)
    cues = [dict(start=0, end=1, text="第一堂课"), dict(start=1, end=3, text="留一个重点")]
    srt.write_text(srt_content(cues), encoding="utf8")
    first = run_pipeline(out_dir=tmp_path/"first", srt=srt, voice_file=wav, render=True, scale=.25, fps=8)
    assert first["passed"] and first["frames"] == 24
    assert (first["media_probe"]["width"], first["media_probe"]["height"]) == (480, 270)
    assert first["audio_alignment"]["timing"] == "srt"
    assert read_srt(Path(first["subtitles_srt"])) == cues
    fork = run_pipeline(from_project=tmp_path/"first", edits=["第二页下划线改成蓝色"],
                        out_dir=tmp_path/"fork", render=True)
    assert [q["reused"] for q in fork["clips"]] == [True, False]
    assert first["clips"][1]["sha256"] != fork["clips"][1]["sha256"]
    assert first["audio_sha256"] == fork["audio_sha256"]
    assert project(first)["base"] == project(fork)["base"]
    reset = run_pipeline(from_project=tmp_path/"fork", reset=True, out_dir=tmp_path/"reset", render=True)
    assert Path(reset["mp4"]).read_bytes() == Path(first["mp4"]).read_bytes()
    with pytest.raises(ValueError, match="不一致"):
        run_pipeline(out_dir=tmp_path/"wrong", srt=srt, voice_file=wav, raw_text="另一门课")
    with pytest.raises(ValueError, match="重叠"):
        srt.write_text(srt_content([cues[0], cues[0]]), encoding="utf8")
        read_srt(srt)


def test_measured_speech_segments_offline(tmp_path, monkeypatch):
    import course_timing
    import engine.assets
    from run_ppt_course import _concat_wav_with_silence

    def fake(line, path, backend):
        assert backend["backend"] == "test"
        with wave.open(str(path), "wb") as f:
            f.setparams((1, 2, 44100, 0, "NONE", "NONE"))
            f.writeframes(b"\x01\x00"*44100)
        return path, 1.0

    monkeypatch.setattr(course_timing, "stock_voice", lambda edge: {"backend": "test"})
    monkeypatch.setattr(engine.assets, "synthesize_tts_segment", fake)
    cues, duration, alignment = course_timing.timeline(["开场", "重点"], [], None, True,
                                                       tmp_path, "local", _concat_wav_with_silence)
    assert alignment["timing"] == "measured_segments"
    assert duration == pytest.approx(2.48)
    assert cues[1]["start"] == 1.24 and cues[1]["end"] == duration


def test_edits_are_scoped_to_requested_attribute():
    assert parse_edit("请把微课第二页划线改成蓝色") == (2,"line","#2563DB")
    assert parse_edit("只把第三页标题改成“白板”") == (3,"title","白板")
    assert parse_edit("只修改第三页为白板手绘") == (3,"style","B")
    assert parse_edit("还原第三页") == (3,"reset","")
