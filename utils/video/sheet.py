"""A contact sheet of a built comic video, to look at before recording it.

    uv run --with playwright python utils/video/sheet.py <slug>            # every card, just before it leaves
    uv run --with playwright python utils/video/sheet.py <slug> 19 47.5    # or the frames at these times
-> build/video/<slug>/sheet.png, three frames to a row, each 640 wide.
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

import browser as browser_

OUT = Path(__file__).resolve().parent.parent.parent / "build" / "video"
slug, times = sys.argv[1], [float(t) for t in sys.argv[2:]]
d = OUT / slug
info = json.loads((d / "build.json").read_text())
vw, vh = info["size"]
times = times or [c["t1"] - 0.1 for c in info["cards"]]  # every pop done, nothing gone yet

frames = []
with sync_playwright() as pw:
    browser = browser_.launch(pw)
    page = browser.new_page(viewport={"width": vw, "height": vh})
    page.goto((d / "scene.html").as_uri() + "?capture")
    page.wait_for_function("window.DURATION > 0")
    for i, t in enumerate(times):
        page.evaluate(f"setTime({t})")
        f = d / f"_sheet{i}.png"
        page.locator("#stage").screenshot(path=str(f))
        frames.append(f)
    browser.close()

cols = min(3, len(frames))
rows = -(-len(frames) // cols)
inputs = [x for f in frames for x in ("-i", str(f))]
scaled = "".join(f"[{i}:v]scale=640:-1[s{i}];" for i in range(len(frames)))
pad = "".join(f"color=c=0x1b1813:s=640x{640 * vh // vw}:d=1[e{i}];" for i in range(len(frames), rows * cols))
cells = [f"[s{i}]" for i in range(len(frames))] + [f"[e{i}]" for i in range(len(frames), rows * cols)]
layout = "|".join(f"{c * 640}_{r * (640 * vh // vw)}" for r in range(rows) for c in range(cols))
graph = scaled + pad + ("".join(cells) + f"xstack=inputs={rows * cols}:layout={layout}" if len(cells) > 1 else f"{cells[0]}null")
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", graph, "-frames:v", "1", str(d / "sheet.png")], check=True)
for f in frames:
    f.unlink()
print(f"build/video/{slug}/sheet.png: {len(frames)} frames")
