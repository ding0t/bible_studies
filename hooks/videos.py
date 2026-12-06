"""Put a comic's video on its study page, under the comic, once the video is published.

A video script (docs/data/videos/<slug>.toml) that sets `video_url` names a recorded MP4 uploaded by
utils/video/publish.py; its subtitles and poster sit beside it at the same address with .vtt and .jpg.
The player goes directly after the line that embeds comics/<slug>.svg, so it lands on whichever page
embeds the comic. It loads nothing until pressed (preload="none"), so a reader who never plays it
downloads only the poster.

The files live outside the repo, so the build checks they answer: a missing upload stops the deploy
(CI sets CI=true) rather than shipping a player that plays nothing. Away from CI it is only a note:
a warning would fail the local `mkdocs build --strict` whenever the machine is offline.
"""

from __future__ import annotations

import html
import logging
import os
import tomllib
import urllib.request
from pathlib import Path

from mkdocs.exceptions import PluginError

log = logging.getLogger("mkdocs.hooks.videos")

_videos: dict[str, str] = {}  # comic slug -> MP4 address


def _answers(url: str) -> bool:
    try:
        # Named: Cloudflare's bot check answers Python's default user agent with 403.
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "the-way site build (hooks/videos.py)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200
    except OSError:
        return False


def on_config(config):
    _videos.clear()
    src = Path(config.config_file_path).parent / "docs" / "data" / "videos"
    for path in sorted(src.glob("*.toml")):
        url = tomllib.loads(path.read_text(encoding="utf-8")).get("video_url")
        if url:
            _videos[path.stem] = url
    missing = [u for url in _videos.values() for u in (url, url.removesuffix(".mp4") + ".vtt") if not _answers(u)]
    if missing:
        msg = "videos: not reachable (run utils/video/publish.py): " + ", ".join(missing)
        if os.environ.get("CI"):
            raise PluginError(msg)
        log.info(msg)
    return config


def _player(url: str) -> str:
    base = html.escape(url.removesuffix(".mp4"))
    return (
        '<figure class="comic-video">\n'
        f'<video controls preload="none" playsinline crossorigin="anonymous" poster="{base}.jpg">\n'
        f'<source src="{html.escape(url)}" type="video/mp4">\n'
        f'<track kind="subtitles" src="{base}.vtt" srclang="en" label="English">\n'
        "</video>\n"
        "<figcaption>The comic as a voiced video, to watch with a group. "
        "Subtitles are in the player's menu.</figcaption>\n"
        "</figure>\n"
    )


def on_page_markdown(markdown, page, config, files):  # noqa: ARG001 - hook signature
    # The study embeds its comic in its own source; a section landing page gets the same embed from
    # hooks/section_plates.py, and the video belongs on the study only.
    source = Path(page.file.abs_src_path).read_text(encoding="utf-8") if page.file.abs_src_path else ""
    for slug, url in _videos.items():
        marker = f"comics/{slug}.svg)]"
        at = markdown.find(marker)
        if at < 0 or marker not in source:
            continue
        end = markdown.find("\n", at)
        end = len(markdown) if end < 0 else end
        markdown = markdown[: end + 1] + "\n" + _player(url) + markdown[end + 1 :]
    return markdown
