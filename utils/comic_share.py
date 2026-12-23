"""Draw the picture a link to a study shows when it is shared: one comic panel beside the title.

    uv run --with playwright python utils/comic_share.py adopted     # one comic
    uv run --with playwright python utils/comic_share.py             # every comic with a [share] table

-> docs/content/assets/img/comics/<slug>-share.png, 1200 x 630. hooks/comics.py puts it on the page.
A comic asks for one with `share = { panel = 4 }`, the panel that tells the study's point at a glance.
It is a PNG because messaging apps do not render SVG. Re-run it after changing that panel.
"""

import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "video"))
import browser as browser_  # noqa: E402
import build_comics as bc  # noqa: E402
from lib.comic import render_share  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

slugs = sys.argv[1:] or [p.stem for p in sorted(bc.SRC.glob("*.toml")) if bc.load(p.stem).get("share")]
with sync_playwright() as pw:
    browser = browser_.launch(pw)
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    for slug in slugs:
        svg = base64.b64encode(render_share(bc.load(slug)).encode()).decode()
        page.set_content(f'<body style="margin:0"><img style="display:block;width:1200px" src="data:image/svg+xml;base64,{svg}">')
        page.evaluate("document.querySelector('img').decode()")
        out = bc.OUT / f"{slug}-share.png"
        page.screenshot(path=str(out))
        print(f"wrote {out.relative_to(bc.ROOT)}")
    browser.close()
