"""Download the open edition of bible-text.db, so the lookups work without building it.

The build needs about 24 GB of sources; this is one file. It holds the openly licensed texts only: see CREDITS.md
in the release, and references/README.md for what is left out. The file is checked against the SHA-256 kept in
references/sources.toml, so what arrives is what was tested.

Usage: uv run python fetch_open_edition.py [--replace]
"""
import argparse
import hashlib
import lzma
import shutil
import sys
import urllib.request

import source_catalog
from query import DB_PATH


def unpack(packed, target) -> None:
    """Into place only when whole, so an interrupted run never leaves half a database."""
    partial = target.with_name(target.name + ".partial")
    with lzma.open(packed) as source, partial.open("wb") as out:
        shutil.copyfileobj(source, out, 1 << 20)
    partial.replace(target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--replace", action="store_true", help="replace the database already here")
    args = parser.parse_args()
    if DB_PATH.exists() and not args.replace:
        print(f"{DB_PATH} is already here. A full build holds more than this download; --replace overwrites it.")
        return 1

    release = source_catalog.database("bible-text")["open_edition"]
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    packed = DB_PATH.with_name("open-edition.db.xz")
    print(f"downloading {release['url']}")
    with urllib.request.urlopen(release["url"]) as response, packed.open("wb") as out:
        shutil.copyfileobj(response, out, 1 << 20)
    with packed.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != release["sha256"]:
        packed.unlink()
        print(f"the download does not match its checksum, and was deleted: {digest}", file=sys.stderr)
        return 1
    unpack(packed, DB_PATH)
    packed.unlink()
    print(f"ready: {DB_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
