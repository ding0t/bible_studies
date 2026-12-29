"""Where the build gets a file that its publisher offers only as a download.

Our own copy comes first: references/open-data/bible-source-files holds each openly licensed one, laid out as
the cache is. A publisher can move a file or change its wording without notice, and then no one could rebuild
the database a study was checked against. The publisher is asked only for a file we do not hold, such as a
Sefaria text whose licence does not let us pass it on.
"""

from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent / "cache"
HELD_DIR = Path(__file__).resolve().parents[1] / "open-data" / "bible-source-files"


def fetch(name: str, url: str) -> Path:
    """The cached file called `name` (its path inside the cache), from our copy or else from `url`."""
    path = CACHE_DIR / name
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")  # so a download cut short is never taken for the file
    if (held := HELD_DIR / name).exists():
        shutil.copyfile(held, partial)
    else:
        request = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (compatible; bible_studies build script)"})
        with urllib.request.urlopen(request) as response:
            partial.write_bytes(response.read())
    return partial.replace(path)
