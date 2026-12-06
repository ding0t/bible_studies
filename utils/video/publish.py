"""Put a recorded video where the site can play it: the MP4, its WebVTT subtitles and a poster frame,
uploaded to the R2 bucket that serves PUBLIC_BASE.

    python3 utils/video/publish.py <slug>            # after capture.py, and after the author approves
    python3 utils/video/publish.py <slug> --dry-run  # write the poster and print the uploads only

Run from your own machine, logged in with `npx wrangler login`: the MP4 is built locally and never
enters the repo, so the deploy cannot upload it. Then set `video_url` in docs/data/videos/<slug>.toml
to the address this prints and commit it; hooks/videos.py puts the player on the study page. A
re-recording uploads to the same address and needs no commit; browsers pick it up within CACHE.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BUCKET = "the-way-media"
PUBLIC_BASE = "https://media.the-way.lewy.au"
# Short enough that a re-recording reaches readers the same day; R2 serves the bytes either way.
CACHE = "public, max-age=3600"

slug = sys.argv[1]
dry = "--dry-run" in sys.argv
d = ROOT / "build" / "video" / slug
mp4, srt, vtt, poster, web = d / f"{slug}.mp4", d / "subs.srt", d / "subs.vtt", d / "poster.jpg", d / "web.mp4"
for f in (mp4, srt):
    if not f.exists():
        raise SystemExit(f"{f.relative_to(ROOT)} is missing: run build_video.py and capture.py first")
# build_video.py writes scene.html and subs.srt together; capture.py records scene.html. An MP4 older
# than the scene was recorded from an earlier script, and its subtitles would no longer match it.
if mp4.stat().st_mtime < (d / "scene.html").stat().st_mtime:
    raise SystemExit(f"{mp4.name} is older than the build: the script was rebuilt after recording; run capture.py again")

# Browsers show no subtitle track muxed into an MP4, only a <track> file, and WebVTT is the format
# they read: the SRT's cues with the index lines dropped and a full stop before the milliseconds.
cues = re.sub(r"(?m)^\d+\n(?=\d\d:)", "", srt.read_text(encoding="utf-8"))
vtt.write_text("WEBVTT\n\n" + re.sub(r"(\d\d:\d\d:\d\d),(\d{3})", r"\1.\2", cues), encoding="utf-8")

# The site's copy drops the MP4's own subtitle track: the page gives the .vtt as a <track>, and with
# both, Safari's subtitle menu lists the muxed one again as unnamed entries. The local MP4 keeps it,
# for a group playing the file directly.
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-map", "0:v", "-map", "0:a", "-c", "copy",
                "-movflags", "+faststart", str(web)], check=True)

# The poster is the title card's last frame: the title and its question, what a reader sees before pressing play.
title = next(c for c in json.loads((d / "build.json").read_text())["cards"] if c["id"] == "title")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{title['t1'] - 0.3:.2f}", "-i", str(mp4), "-frames:v", "1",
                "-q:v", "3", str(poster)], check=True)

uploads = [(web, "video/mp4"), (vtt, "text/vtt; charset=utf-8"), (poster, "image/jpeg")]
for f, ctype in uploads:
    key = f"videos/{slug}{f.suffix}"  # web.mp4 goes up as <slug>.mp4
    cmd = ["npx", "wrangler", "r2", "object", "put", f"{BUCKET}/{key}", "--file", str(f), "--content-type", ctype,
           "--cache-control", CACHE, "--remote"]
    print(f"{f.name} ({f.stat().st_size / 1e6:.1f} MB) -> {PUBLIC_BASE}/{key}")
    if not dry:
        subprocess.run(cmd, check=True, cwd=ROOT / "app")
print(f'\nIn docs/data/videos/{slug}.toml:\nvideo_url = "{PUBLIC_BASE}/videos/{slug}.mp4"')
