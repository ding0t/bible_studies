"""Write the early church writings where the public connector reads them: docs/content/assets/lang/fathers/.

export_connector.py calls this as part of the whole; run alone, it rewrites the fathers and nothing else.

- writings.json            the writings in order: names, date, authorship, edition, and every chapter with its heading
- text/<writing>/<n>.json  one chapter: its sections, with the Greek where there is any and the verses the editors name
- verses/<Book>.json       by chapter of a Bible book, the places whose footnotes name it
- search/                  a word index by chapter, in the form of the site search's (hooks/llms.py, assets/search/),
                           so app/src/connector/studies.js reads both

The editors' footnotes are not served: they are long, a century old, and argue with one another.

Usage: uv run python export_fathers.py
"""
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import fathers
import query


def words(text: str) -> list[str]:
    """Must split as `words` in app/src/connector/studies.js does."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return [t for t in re.findall(r"[a-z0-9]+", re.sub(r"['\N{RIGHT SINGLE QUOTATION MARK}]s\b", "", text)) if len(t) > 1]


def file_name(chapter: str) -> str:
    return chapter.lower().replace(" ", "-")


def write(conn, out: Path) -> None:
    from export_connector import dump  # it imports this module

    shutil.rmtree(out, ignore_errors=True)
    editions = {r["work_id"]: r["title"] for r in conn.execute("SELECT work_id, title FROM works WHERE work_id LIKE 'fathers-%'")}
    greek = {(r["writing"], r["chapter"], r["section"]): r["text"] for r in conn.execute(
        "SELECT * FROM father_text WHERE work_id=?", (fathers.GREEK,))}
    named = defaultdict(dict)
    by_book: dict[str, dict] = defaultdict(lambda: defaultdict(list))
    held = fathers.writings(conn)
    place = {w["writing"]: i for i, w in enumerate(held)}
    for r in conn.execute("SELECT c.* FROM father_citations c JOIN father_writings w USING (writing) ORDER BY w.position, c.rowid"):
        named[r["writing"], r["chapter"], r["section"]][fathers.verse_label(r), r["how"]] = None
        row = [place[r["writing"]], r["chapter"], r["section"], r["verse"], r["verse_end"], r["how"], r["words"]]
        if row not in (rows := by_book[r["book"]][str(r["bible_chapter"])]):
            rows.append(row)

    catalogue, sections, index = [], [], defaultdict(lambda: defaultdict(list))
    for w in held:
        chapters: dict[str, dict] = {}
        for r in conn.execute("SELECT * FROM father_text WHERE writing=? AND work_id=? ORDER BY position", (w["writing"], w["work_id"])):
            chapter = chapters.setdefault(r["chapter"], {"heading": r["heading"], "sections": []})
            key = (w["writing"], r["chapter"], r["section"])
            section = {"n": r["section"], "text": r["text"], "greek": greek.get(key), "verses": list(named.get(key, []))}
            chapter["sections"].append({k: v for k, v in section.items() if v})
        for n, chapter in chapters.items():
            if verses := named.get((w["writing"], n, None)):
                if any("n" in s for s in chapter["sections"]):
                    chapter["verses"] = list(verses)
            dump(out / "text" / w["writing"] / f"{file_name(n)}.json", chapter)
            counts = Counter(words(" ".join([chapter["heading"], *(s["text"] for s in chapter["sections"])])))
            for word, times in counts.items():
                index[word[:2]][word].append([len(sections), times])
            sections.append([place[w["writing"]], n, chapter["heading"], sum(counts.values())])
        catalogue.append({k: v for k, v in {
            "id": w["writing"], "author": w["author"], "title": w["title"], "cite": fathers.cite(w), "date": w["date"],
            "authorship": w["authorship"], "link": w["link"], "names": w["names"].split("|") if w["names"] else None,
            "main": bool(w["main"]), "edition": editions[w["work_id"]],
            "chapters": [[n, c["heading"]] for n, c in chapters.items()]}.items() if v})
    dump(out / "writings.json", catalogue)
    for book, chapters in by_book.items():
        dump(out / "verses" / f"{book}.json", chapters)
    dump(out / "search" / "sections.json", sections)
    for prefix, found in index.items():
        dump(out / "search" / "terms" / f"{prefix}.json", found)
    files = [f for f in out.rglob("*.json")]
    print(f"{len(held)} early church writings, {len(sections)} chapters, {len(files)} files, "
          f"{sum(f.stat().st_size for f in files) / 1e6:.0f} MB -> {out}")


if __name__ == "__main__":
    from export_connector import OUT
    write(query.connect(), OUT / "fathers")
