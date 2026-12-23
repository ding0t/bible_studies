"""Fit a study's comic to the screen, and make it the picture a shared link shows.

A study embeds comics/<slug>.svg in its own source. When build_comics.py has drawn
<slug>-phone.svg (`phone = true`), this puts that version beside it, and series.css shows whichever
fits the screen. When utils/comic_share.py has drawn <slug>-share.png, docs/overrides/main.html uses
the first such comic on the page as its link preview, unless the page names its own `image:`.

Runs last in mkdocs.yml: after videos.py, which finds its place by the end of the wide comic's line,
and after llms.py, so the markdown copy for AI assistants carries each comic's words once. Youth
pages write both versions themselves (hooks/youth.py), with a class this pattern does not match.
"""

from __future__ import annotations

import re
from pathlib import Path

_EMBED = re.compile(r"^\[!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]*assets/img/comics/(?P<slug>[\w-]+)\.svg)\)\]\((?P=src)\)[ \t]*$", re.M)


def fit(markdown: str, comics_dir: Path) -> tuple[str, str | None]:
    """The page with a phone version beside each comic that has one, and the first comic with a
    share picture."""
    share = next((m["slug"] for m in _EMBED.finditer(markdown) if (comics_dir / f"{m['slug']}-share.png").exists()), None)

    def both(m):
        if not (comics_dir / f"{m['slug']}-phone.svg").exists():
            return m[0]
        phone = m["src"].removesuffix(".svg") + "-phone.svg"
        return f"[![{m['alt']}]({m['src']})]({m['src']}){{ .comic-wide }}\n[![{m['alt']}]({phone})]({phone}){{ .comic-phone }}"

    return _EMBED.sub(both, markdown), share


def on_page_markdown(markdown, page, config, files):  # noqa: ARG001 - hook signature
    markdown, share = fit(markdown, Path(config["docs_dir"]) / "assets" / "img" / "comics")
    if share and not page.meta.get("image"):
        page.meta["image"] = f"assets/img/comics/{share}-share.png"
        page.meta["image_alt"] = f"A panel of the one-minute comic for {page.meta.get('title') or 'this study'}"
    return markdown
