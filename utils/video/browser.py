"""The headless Chromium that capture.py and sheet.py drive.

`uv run --with playwright` takes the newest Playwright, which expects a browser build it may not have
downloaded. Any cached headless shell renders these SVG pages the same, so use the newest one found
and let Playwright fetch its own (`uv run --with playwright playwright install chromium-headless-shell`)
only when there is none.
"""
from pathlib import Path

CACHE = Path.home() / "Library" / "Caches" / "ms-playwright"


def launch(pw):
    shells = sorted(CACHE.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"),
                    key=lambda p: int(p.parts[-3].rsplit("-", 1)[1]))
    return pw.chromium.launch(executable_path=str(shells[-1])) if shells else pw.chromium.launch()
