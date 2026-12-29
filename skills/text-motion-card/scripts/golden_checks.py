"""Measure the same composition HyperFrames captures, then decode and compare the delivered file."""
from __future__ import annotations

import base64
import math
import subprocess
from pathlib import Path


def _font_faces(page, runs):
    # Ask Chromium which platform faces actually supplied the Chinese glyphs.
    client = page.context.new_cdp_session(page)
    client.send("DOM.enable")
    client.send("CSS.enable")
    faces = []
    for font, chars in runs.items():
        page.evaluate("""([font, chars]) => {
            const span = document.createElement('span');
            span.id = 'font-test';
            span.style.font = font;
            span.textContent = chars;
            document.body.appendChild(span);
        }""", [font, chars])
        root = client.send("DOM.getDocument")["root"]["nodeId"]
        node = client.send("DOM.querySelector", {"nodeId": root, "selector": "#font-test"})
        faces += client.send("CSS.getPlatformFontsForNode", node)["fonts"]
        page.evaluate("document.querySelector('#font-test').remove()")
    return faces


def inspect_project(out, fps, duration, refs, report):
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise RuntimeError("缺少 Playwright，请安装 playwright 并运行 python -m playwright install chromium") from exc
    n = math.ceil(round(duration * fps, 6))
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.route("http**://**", lambda route: route.abort())
            page.goto((out / "index.html").as_uri())
            page.evaluate("async () => { await document.fonts.ready; }")
            page.evaluate(Path(__file__).with_name("verify_frames.js").read_text(encoding="utf-8"))
            with refs.open("wb") as ref:
                for first in range(0, n, 30):
                    batch = page.evaluate("v => window.scanFrames(...v)", [first, min(first+30, n), fps])
                    for encoded in batch:
                        ref.write(base64.b64decode(encoded))
            audit = page.evaluate("window.frameReport")
            faces = _font_faces(page, audit["fonts"])
            browser.close()
    except Error as exc:
        raise RuntimeError("Chromium 字体与逐帧预检未通过 " + str(exc)[:640]) from exc
    left, top, right, bottom = audit["bounds"]
    margins = [top/1920, 1-bottom/1920, 1-right/1080, left/1080]
    audit["margins"] = dict(zip(("top", "bottom", "right", "left"), [round(x, 5) for x in margins]))
    report["composition"] = audit
    report["font"] = {"found": bool(faces), "faces": faces}
    safe = report["safe_area"]["safe_box"]
    if (left < safe["left"] or right > safe["right"] or top < safe["top"] or bottom > safe["bottom"]):
        report["safe_area"]["passed"] = False
        raise ValueError(f"动态文字越界，实测 {audit['bounds']}，限定 {safe}")
    if not faces or any("lastresort" in f["familyName"].replace(" ", "").lower() for f in faces):
        raise ValueError("未找到可用的中文字体")
    if not audit["text_runs"] or audit["min_body_px"] < 51:
        raise ValueError("正文小于 51px，请将过长句子分行")
    for i, beat in enumerate(audit["pages"], 1):
        if beat["full_frames"] < max(1, int(.85 * fps)):
            raise ValueError(f"第 {i} 页完整正文停留不足，请分行或调慢节奏")
    report["safe_area"]["measured_margins"] = audit["margins"]
    report["checks"].update(glyphs=True, visible_text_allowlist=True, animated_safe_area=True,
                            complete_pages=True)


def inspect_mp4(path, refs, fps, duration, size, report):
    from PIL import Image, ImageChops, ImageStat
    from engine.qa import probe_video_streams

    info = report["media_probe"] = probe_video_streams(path)
    if not (info.get("probed") and (info["width"], info["height"]) == size
            and info["video_codec"] == "h264" and info["audio_codec"] == "aac"
            and abs(info["duration_sec"] - duration) <= max(.07, 1 / fps)):
        raise ValueError(f"音视频流或时长异常 {info}")
    # Reject blank/stuck output, extra overlays, missing layers or a second layout path.
    thumb_size = (108, 192)
    frame_bytes = math.prod(thumb_size)
    decoded = refs.with_name("decoded.gray")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
                    "-vf", "scale=108:192:flags=area,format=gray", "-f", "rawvideo", str(decoded)],
                   check=True, timeout=180)
    if refs.stat().st_size != decoded.stat().st_size:
        raise ValueError("成片帧数与时间轴不一致")
    worst_mae, worst_tile = 0, 0
    with decoded.open("rb") as output, refs.open("rb") as expected:
        for frame in range(report["composition"]["frames"]):
            a = Image.frombytes("L", thumb_size, expected.read(frame_bytes))
            b = Image.frombytes("L", thumb_size, output.read(frame_bytes))
            diff = ImageChops.difference(a, b)
            mae = ImageStat.Stat(diff).mean[0]
            tile = diff.resize((18, 32), Image.Resampling.BOX).getextrema()[1]
            worst_mae, worst_tile = max(worst_mae, mae), max(worst_tile, tile)
            if mae > 3.5 or tile > 52:
                raise ValueError(f"第 {frame} 帧与黄金模板不一致，请检查叠字、水印或未加载的字体 "
                                 f"(MAE={mae:.2f}, tile={tile})")
    report["comparison"] = {"frames": decoded.stat().st_size // frame_bytes,
                            "max_mean_error": round(worst_mae, 3), "max_tile_error": worst_tile}
    report["checks"].update(decoded_matches_template=True, media_streams=True)
