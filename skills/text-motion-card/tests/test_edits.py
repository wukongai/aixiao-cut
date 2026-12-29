"""Check scoped edits against actual canvases, including negative and chained requests."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_text_motion.py"
spec = importlib.util.spec_from_file_location("card_runner", SCRIPT)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
from edits import parse

COPY = ("读完《纳瓦尔宝典》，最值钱的 3 句话：1. 别靠出租时间赚钱，要造睡后资产。"
        "2. 专长无法培训，只能从热爱里长出来。3. 用代码和媒体，把判断力免费复制一万份。")


def build(out, parent=None, *instructions, **kw):
    fields = {"from_project": parent} if parent else {"raw_text": COPY}
    result = runner.run_pipeline(out_dir=out, edits=instructions, **fields, **kw)
    assert result["passed"], result["errors"]
    assert Path(result["preview_html"]).exists()
    return json.loads((out / "brief.json").read_text()), json.loads(Path(result["qa_manifest"]).read_text())


def test_natural_language():
    assert parse("只把第 2 页的“睡后”两个字改为珊瑚橙，其他不变。") == ("word:睡后", "2", "#ff9469")
    assert parse("只把删除线改成蓝色") == ("strike", "0", "#2046b5")
    assert parse("仅第三页换成清单风") == ("style", "3", "C")
    assert parse("换成风格 B") == ("style", "0", "B")
    assert parse("把重点色换成墨绿色，其他不动") == ("accent", "0", "#116653")


def test_fork_switch_and_restore(tmp_path):
    a, b, c, d = (tmp_path / code for code in "abcd")
    original, qa = build(a, style="B", fps=24, scale=.5)
    saved = {p: p.read_bytes() for p in a.rglob("*") if p.is_file()}
    changed, _ = build(b, a, "把强调色改成薄荷绿", "只把第2页的“睡后”改为珊瑚橙")
    switched, qb = build(c, b, "第3页换成风格 C")
    reset, qc = build(d, c, "恢复原样")
    found, _ = build(tmp_path / "word", a, "把‘热爱’改为珊瑚橙")
    assert found["metadata"]["look"]["colors"] == {"3": {"word:热爱": "#ff9469"}}
    assert switched["metadata"]["look"]["pages"] == {"3": "C"}
    assert switched["metadata"]["look"]["colors"] == {
        "1": {"accent": "#50debb"}, "2": {"accent": "#50debb", "word:睡后": "#ff9469"},
        "4": {"accent": "#50debb"}}
    assert reset == original and changed["beats"] == original["beats"] == switched["beats"]
    assert qa["audio"] == qb["audio"] == qc["audio"]
    assert qb["extra"]["fps"] == 24 and qb["extra"]["scale"] == .5
    assert all(p.read_bytes() == saved[p] for p in saved)
    full, qd = build(tmp_path / "all", a, "换成暖白书单风")
    assert full["metadata"]["style_code"] == "A"
    assert full["beats"] == original["beats"] and qd["audio"] == qa["audio"]


def test_invalid_edits_and_output_conflict(tmp_path):
    a = tmp_path / "a"
    build(a, style="A")
    for change in ("换个风格", "改成朱红", "第0页换成风格 B", "第9页的下划线改成蓝色",
                   "第二页的删除线改成白色", "把“缺席文字”改成蓝色", "把背景改成#12gggg"):
        with pytest.raises(ValueError):
            build(tmp_path / "b", a, change)
        assert not (tmp_path / "b").exists()
    with pytest.raises(ValueError):
        build(a, a, "换成风格 B")
    with pytest.raises(FileExistsError):
        build(a, None, "只把印章改成蓝色", style="A")
    with pytest.raises(ValueError):
        build(tmp_path / "b", a, colors=["2.seal=not-a-color"])


def test_previous_project_is_only_data(tmp_path):
    a = tmp_path / "a"
    source, _ = build(a, style="B")
    (a / "artwork.js").write_text("throw Error('untrusted')")
    build(tmp_path / "b", a, colors=["2.strike=#abc"])
    assert "untrusted" not in (tmp_path / "b" / "artwork.js").read_text()
    source["beats"][0]["duration_sec"] = 54
    (a / "brief.json").write_text(json.dumps(source))
    with pytest.raises(ValueError, match="时长"):
        build(tmp_path / "c", a)


def test_exact_scope_and_preview_match_render(tmp_path):
    from playwright.sync_api import sync_playwright
    a, b, c, d = (tmp_path / code for code in "abcd")
    build(a, style="B")
    build(b, a, "只把第二页的「睡后」改成薄荷绿")
    build(c, b, "第3页换成清单风")
    build(d, c, "恢复原样")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def frames(path):
            page.goto((path / "index.html").as_uri())
            return page.evaluate("""() => pages.map(p=>{
              applyFrame(p.end_sec-.6);
              return screenCanvas.toDataURL();
            })""")

        orig, word, mixed, reset = map(frames, [a, b, c, d])
        assert orig == reset
        assert [x != y for x, y in zip(orig, word)] == [False, True, False, False]
        assert [x != y for x, y in zip(word, mixed)] == [False, False, True, False]
        page.goto((c / "preview.html").as_uri())
        assert page.evaluate("document.querySelector('#right').toDataURL()") == mixed[1]
        page.locator("#page").select_option("3")
        assert page.evaluate("document.querySelector('#right').toDataURL()") == mixed[2]
        page.locator("#page").select_option("2")
        page.locator(".swatch").first.click()
        page.locator("#undo").click()
        assert page.evaluate("document.querySelector('#right').toDataURL()") == mixed[1]
        assert not errors
        browser.close()


def test_ambiguous_edits_never_expand_and_original_stays_read_only(tmp_path):
    original = tmp_path / "source"
    runner.run_pipeline(raw_text="读书习惯。\n1. 读书，读书。\n2. 读 书。", style="A", out_dir=original)
    for text, error in [("把‘读书’改成蓝色", "多页"), ("第2页‘读书’改成蓝色", "同页"),
                        ("只改成暖白", "颜色")]:
        with pytest.raises(ValueError, match=error):
            build(tmp_path / "next", original, text)
    with pytest.raises(ValueError, match="新目录"):
        build(original / "dest", original, "恢复原样")
    assert not (original / "dest").exists()
    build(tmp_path / "unique", original, "第3页‘读书’改成蓝色")


def test_compound_sentence_and_style_palette(tmp_path):
    base = tmp_path / "base"
    build(base, None, "把强调色改成薄荷绿", style="B")
    data, _ = build(tmp_path / "next", base, "只把第二页的‘睡后’改成珊瑚橙，第三页换成清单风，其余不变。")
    look = data["metadata"]["look"]
    assert look["pages"] == {"3": "C"}
    assert "3" not in look["colors"] and "0" not in look["colors"]
    assert look["colors"]["2"] == {"word:睡后": "#ff9469", "accent": "#50debb"}
    for bad in ("把强调色改成薄荷绿，另外改点别的", "其余不变"):
        with pytest.raises(ValueError):
            build(tmp_path / "bad", base, bad)
