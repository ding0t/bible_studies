"""Record a built comic video: step build/video/<slug>/scene.html frame by frame in headless Chromium,
encode with ffmpeg, then add the soundtrack and the subtitle track (off by default in players).

    uv run --with playwright python utils/video/capture.py <slug> [--fps 30]
-> build/video/<slug>/<slug>.mp4. About 2.5 s of work per second of video at 1920x1080.
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import browser as browser_

OUT = Path(__file__).resolve().parent.parent.parent / "build" / "video"
ap = argparse.ArgumentParser()
ap.add_argument("slug")
ap.add_argument("--fps", type=int, default=30)
a = ap.parse_args()
d = OUT / a.slug
vw, vh = json.loads((d / "build.json").read_text())["size"]
silent, final = d / "picture.mp4", d / f"{a.slug}.mp4"

# caffeinate: a Mac that sleeps mid-capture leaves the run stalled at 0% CPU. -w ties it to this
# process, so it ends with the capture however the capture ends.
subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
with sync_playwright() as pw:
    browser = browser_.launch(pw)
    page = browser.new_page(viewport={"width": vw, "height": vh})
    page.goto((d / "scene.html").as_uri() + "?capture")
    page.wait_for_function("window.DURATION > 0")
    duration = page.evaluate("window.DURATION")
    n = int(duration * a.fps)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(a.fps), "-i", "-",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(silent)], stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(n):
        page.evaluate(f"setTime({i / a.fps})")
        ff.stdin.write(page.locator("#stage").screenshot(type="png"))
        if i % 300 == 0:
            print(f"frame {i}/{n} ({100 * i / n:.0f}%) after {time.time() - t0:.0f}s", flush=True)
    ff.stdin.close()
    ff.wait()
    browser.close()
# Sound and subtitles in a second pass: muxing an .srt while frames stream through the pipe hung ffmpeg.
# Cut at the film's own length, not -shortest: the subtitle track ends with the last spoken line, so
# -shortest dropped the end card's silent hold, the seconds a group has to scan the QR code.
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(silent), "-i", str(d / "soundtrack.wav"), "-i", str(d / "subs.srt"),
                "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{n / a.fps:.3f}",
                "-c:s", "mov_text", "-metadata:s:s:0", "language=eng", "-movflags", "+faststart", str(final)], check=True)
silent.unlink()
print(f"{final.relative_to(OUT.parent.parent)}: {n} frames, {duration:.1f}s, captured in {time.time() - t0:.0f}s")
