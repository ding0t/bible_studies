"""Emit how the reading translation sets its text on the page -- paragraphs, lines of poetry, stanza gaps and
section headings -- to docs/content/assets/layout/<Book>.json, for the Read page.

{"code": "BSB", "c": {"<chapter>": [[verse, offset, kind, heading?], ...]}}: from that letter of that verse on, the
text is set as `kind`: p a paragraph, m one with no indent, c centred, q1 q2 qr lines of poetry, li1 li2 list
items, d a psalm's title, b a gap, and s1 s2 ms qa h a heading, whose words come fourth. The headings are the
translators' own.

The verse text itself stays in assets/popups/verses/, and offsets are measured against it: a line that is not
found there stops the export.

Usage: uv run python export_layout.py
"""
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

import build
import query
import source_catalog

OUT = Path(__file__).resolve().parents[2] / "docs" / "content" / "assets" / "layout"
KINDS = {"p": "p", "lf": "m", "pc": "c", "q1": "q1", "q2": "q2", "qr": "qr", "li1": "li1", "li2": "li2", "d": "d"}
HEADINGS = {"s1": "s1", "s2": "s2", "ms": "ms", "qa": "qa", "d": "h"}
# A parallel-passage line, and a book's names, which the page already gives.
LEFT_OUT = {"r", "id", "h", "toc1", "toc2", "toc3", "mt1"}


def plain(raw: str) -> str:
    return build._usfm_plain(build._USFM_FOOTNOTE.sub("", raw))


def layout_of(lines: list[str], texts: dict[tuple[int, int], str], name: str) -> dict[int, list[list]]:
    out: dict[int, list[list]] = defaultdict(list)
    reached: dict[tuple[int, int], int] = defaultdict(int)
    chapter = verse = 0
    waiting: list[list] = []   # headings and gaps, until the text they stand before

    def place(raw: str, kind: str | None) -> None:
        text = plain(raw)
        if not text:
            return
        key = (chapter, verse)
        # The build mends stray spaces, so the letters are matched and the spaces are not.
        found = re.compile(r"\s*".join(map(re.escape, text.replace(" ", "")))).search(texts[key], reached[key])
        if not found:
            raise SystemExit(f"{name} {chapter}:{verse}: {text!r} is not in the verse as published")
        at = found.start()
        for item in waiting:
            out[chapter].append([verse, at, *item])
        waiting.clear()
        if kind:
            out[chapter].append([verse, at, kind])
        reached[key] = found.end()

    for line in lines:
        marker, rest = re.match(r"\\(\w+)\s?(.*)", line).groups() if line.startswith("\\") else (None, "")
        if marker is None or marker in LEFT_OUT:
            continue
        if marker == "c":
            chapter, verse = int(rest), 0
        elif marker == "b":
            waiting.append(["b"])
        elif marker in HEADINGS and "\\v " not in rest:
            waiting.append([HEADINGS[marker], plain(rest)])
        else:
            kind = KINDS[marker]
            before, *numbered = re.split(r"\\v (\d+)\s?", rest)
            if verse and plain(before):
                place(before, kind)
                kind = None
            for number, text in zip(numbered[::2], numbered[1::2]):
                verse = int(number)
                if plain(text):
                    place(text, kind)
                    kind = None
    return out


def main() -> None:
    conn = query.connect()
    reading = source_catalog.reading_translation()
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    size = 0
    for path in sorted(build._berean_release_usfm(reading["code"]).glob("*.usfm")):
        lines = path.read_text(encoding="utf-8").splitlines()
        book = build.MACULA_USFM_TO_OSIS[lines[0].split()[1]]
        texts = {(r["chapter"], r["verse"]): r["text"] for r in conn.execute(
            "SELECT chapter, verse, text FROM verses WHERE work_id=? AND book=?", (reading["work_id"], book))}
        data = {"code": reading["code"], "c": layout_of(lines, texts, book)}
        target = OUT / f"{book}.json"
        target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        size += target.stat().st_size
    print(f"{len(list(OUT.iterdir()))} books, {size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
