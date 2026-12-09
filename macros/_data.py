"""What every macro module shares: where the site's data lives, and the build's log."""
from __future__ import annotations

import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs" / "data"
log = logging.getLogger("macros")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def data_json(name: str, made_by: str) -> dict:
    """docs/data/<name>, read fresh on each call, so a re-export shows on the next page render (the
    hooks' on_serve watched these files; they sit outside docs_dir). Missing is not fatal: the export
    may not have run on this machine, and the page renders without the cards."""
    import json

    try:
        return json.loads(read(DATA / name))
    except FileNotFoundError:
        log.info("%s not found -- run %s", name, made_by)
        return {}
