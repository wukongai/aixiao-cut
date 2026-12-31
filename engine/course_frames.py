"""Render the same seekable preview in all three independent lesson authors."""
from __future__ import annotations
import base64
import subprocess


def encode_page(page, cdp, dest, start, stop, fps):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "image2pipe", "-framerate", str(fps),
               "-vcodec", "mjpeg", "-i", "-", "-an", "-c:v", "libx264", "-crf", "13",
               "-preset", "veryfast", "-threads", "3", "-pix_fmt", "yuv420p", "-bf", "0",
               "-video_track_timescale", "90000", str(dest)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for frame in range(start, stop):
            page.evaluate("t => draw(t)", frame/fps)
            shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 98, "optimizeForSpeed": True})
            encoder.stdin.write(base64.b64decode(shot["data"]))
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("视频编码失败")
