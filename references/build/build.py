"""Build bible-text.db from the open-data/ submodules.

Master build artifact -- gitignored, fully regenerable from the submodules.
Contains ALL license tiers (open / restricted-nc / unknown) with heritage
metadata per work; tier filtering happens at export time (see export.py),
not here.
"""
import collections
import csv
import difflib
import html
import json
import math
import re
import sqlite3
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
import zipfile
from datetime import date, timezone
from pathlib import Path
from xml.etree import ElementTree

from book_map import (
    BOS_CODE_TO_USFM, DEUTEROCANON_BOS_TO_OSIS, DEUTEROCANON_OSIS, MACULA_USFM_TO_OSIS, NUM_TO_OSIS,
    SCROLLMAPPER_NAME_TO_OSIS, STEP_ABBREV_TO_OSIS,
)
import brown_driver_briggs
import phrase
import quotations
import source_catalog
import versification
from versification import scheme_for_work

REPO_ROOT = Path(__file__).resolve().parents[2]
OPEN_DATA = REPO_ROOT / "references" / "open-data"
RESTRICTED_DATA = REPO_ROOT / "references" / "restricted-data"
BUILD_DIR = Path(__file__).resolve().parent
OUT_DIR = BUILD_DIR / "out"
DB_PATH = OUT_DIR / "bible-text.db"
CACHE_DIR = BUILD_DIR / "cache"
TODAY = date.today().isoformat()

# Licence string -> tier now lives in references/sources.toml alongside the tier definitions and
# source locations, so the three can no longer disagree. license_map.yml was retired 2026-09-18;
# its contents and comments moved verbatim into the catalog's [license_map] table.
LICENSE_MAP = source_catalog.license_map()


def submodule_commit_at(rel_path: str) -> str:
    """Pinned commit of a submodule, by its path from the repo root. Sources live under two trees
    -- open-data/ and restricted-data/ -- and the tree a source sits in is the license boundary."""
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "submodule", "status", rel_path],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip().lstrip("-+U ").split()[0]


def submodule_commit(name: str) -> str:
    return submodule_commit_at(f"references/open-data/{name}")


def canonical_language(code: str | None) -> str | None:
    """Upstream language codes disagree (en/eng, he/heb/hbo). Normalise on write.

    The existing database carries the raw forms, so readers normalise too (see
    source_catalog.normalize_language); this keeps new ingests from adding to the mess.
    """
    return source_catalog.normalize_language(code)


def classify_license(license_str: str | None) -> str:
    """Fail-closed: an unlisted licence string is 'unknown', never silently 'open'."""
    if not license_str:
        return source_catalog.UNKNOWN_TIER
    return source_catalog.license_tier(license_str)


def init_db() -> sqlite3.Connection:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.executescript((BUILD_DIR / "schema.sql").read_text())
    return conn


def scrollmapper_scope() -> dict[str, str]:
    """translation_code -> language_code, restricted to English + original languages
    (Hebrew, Greek) per the current scope. Latin Vulgate and everything else in
    scrollmapper's 60+ other languages is available but deliberately excluded here --
    add to this dict (or extend the glob) if that scope ever changes."""
    source_dir = OPEN_DATA / "scrollmapper-bible-databases" / "sources"
    scope: dict[str, str] = {}
    for lang in ("en", "grc", "he", "hbo"):
        lang_dir = source_dir / lang
        if not lang_dir.is_dir():
            continue
        for entry in lang_dir.iterdir():
            if entry.is_dir():
                scope[entry.name] = lang
    # The BSB comes from its publisher's own release instead (ingest_berean_release), with its
    # footnotes and headings, which scrollmapper's copy drops.
    scope.pop("BSB", None)
    return scope


def ingest_scrollmapper(conn: sqlite3.Connection) -> None:
    source_dir = OPEN_DATA / "scrollmapper-bible-databases"
    sqlite_dir = source_dir / "formats" / "sqlite"
    commit = submodule_commit("scrollmapper-bible-databases")
    fork_url = "https://github.com/ding0t/bible_databases"
    scope = scrollmapper_scope()

    skipped, loaded = [], []
    tier_counts: dict[str, int] = {}

    for db_file in sorted(sqlite_dir.glob("*.db")):
        code = db_file.stem
        if code not in scope:
            continue  # out of scope: not English or an original-language text
        language = scope[code]
        try:
            src = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
            tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "translations" not in tables or f"{code}_verses" not in tables:
                skipped.append((code, "missing expected tables (empty/broken db)"))
                src.close()
                continue

            row = src.execute("SELECT translation, title, license FROM translations").fetchone()
            if row is None:
                skipped.append((code, "no translations row"))
                src.close()
                continue
            _, title, license_str = row
            # Upstream titles are markdown headings ("# BSB: Berean Standard Bible").
            title = re.sub(r"^#+\s*", "", title or "")
            tier = classify_license(license_str)

            work_id = f"scrollmapper-{code}"
            conn.execute(
                "INSERT INTO works (work_id, translation_code, title, language, source_id, "
                "source_repo_url, source_commit, ingested_at, license, license_tier, attribution) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (work_id, code, title, language, "scrollmapper-bible-databases", fork_url, commit,
                 TODAY, license_str, tier, "scrollmapper/bible_databases"),
            )

            rows = src.execute(
                f"SELECT DISTINCT b.name, v.chapter, v.verse, TRIM(v.text) "
                f"FROM {code}_verses v JOIN {code}_books b ON v.book_id = b.id "
                f"WHERE TRIM(v.text) != ''"
            ).fetchall()
            # Upstream stores each verse many times over (ASV: 217714 rows for 31102 references)
            # and the copies differ in whitespace, so DISTINCT on the raw text collapses only the
            # byte-identical ones. Normalize the whitespace, then where copies still disagree keep
            # the one with the most words: the disagreements are lost word separators
            # ("andperfect" for "and perfect"), so the wordiest copy is the intact one. Verified
            # across the 763 ASV references where normalizing alone wasn't enough.
            best: dict[tuple[str, int, int], str] = {}
            unmapped_books = set()
            for name, chapter, verse, text in rows:
                osis = SCROLLMAPPER_NAME_TO_OSIS.get(name)
                if osis is None:
                    unmapped_books.add(name)
                    continue
                normalized = re.sub(r"\s+", " ", text).strip()
                key = (osis, chapter, verse)
                current = best.get(key)
                if current is None or (len(normalized.split()), len(normalized)) > (len(current.split()), len(current)):
                    best[key] = normalized
            verse_rows = [(work_id, osis, chapter, verse, text)
                          for (osis, chapter, verse), text in best.items()]
            conn.executemany(
                "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)",
                verse_rows,
            )
            if unmapped_books:
                skipped.append((code, f"unmapped books (likely deuterocanonical, skipped): {sorted(unmapped_books)}"))

            tier_counts[tier] = tier_counts.get(tier, 0) + 1
            loaded.append((code, tier, len(verse_rows)))
            src.close()
        except sqlite3.Error as e:
            skipped.append((code, f"sqlite error: {e}"))

    conn.commit()
    full_skips = [(c, r) for c, r in skipped if "unmapped books" not in r]
    partial = [(c, r) for c, r in skipped if "unmapped books" in r]
    print(f"scrollmapper: loaded {len(loaded)} translations, {len(full_skips)} fully skipped, "
          f"{len(partial)} loaded-with-unmapped-extra-books (deuterocanonical/apocrypha, out of scope this pass)")
    print(f"  tier counts: {tier_counts}")
    for code, reason in full_skips:
        print(f"  SKIPPED {code}: {reason}")


def ingest_openbible_crossrefs(conn: sqlite3.Connection) -> None:
    """OpenBible.info's list, from the text file it publishes. The SQLite shards made from that file
    split each range into its two end verses (Romans 5:3-5 became 5:3 and 5:5) and repeat rows."""
    work_id = "openbible-crossrefs"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, None, "OpenBible.info Cross References", None, "scrollmapper-bible-databases",
         "https://github.com/ding0t/bible_databases", submodule_commit("scrollmapper-bible-databases"), TODAY,
         "CC-BY", "open", "openbible.info, https://www.openbible.info/labs/cross-references/"),
    )

    def place(text: str) -> tuple[str, int, int]:
        book, chapter, verse = text.split(".")
        return book, int(chapter), int(verse)

    rows = []
    source = OPEN_DATA / "scrollmapper-bible-databases" / "sources" / "extras" / "cross_references.txt"
    with source.open(encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            from_verse, to, votes = line.rstrip("\n").split("\t")[:3]
            first, _, last = to.partition("-")
            first = place(first)
            last = place(last) if last else first
            spans = [(first, last)]
            if first[0] != last[0]:  # 2 Chronicles 36:22 - Ezra 1:3: one range in each book
                end = conn.execute("SELECT chapter, verse FROM verses WHERE work_id='scrollmapper-KJV' AND book=? "
                                   "ORDER BY chapter DESC, verse DESC LIMIT 1", (first[0],)).fetchone()
                spans = [(first, (first[0], *end)), ((last[0], 1, 1), last)]
            rows += [(work_id, *place(from_verse), *start, *stop[1:], int(votes)) for start, stop in spans]
    conn.executemany(
        "INSERT INTO cross_references (work_id, from_book, from_chapter, from_verse, to_book, to_chapter, "
        "to_verse_start, to_chapter_end, to_verse_end, votes) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    print(f"cross_references: loaded {len(rows)} rows")


# The WEB's own footnote cross-references, as its translators marked them in the USFM. Tiny beside
# openbible -- a few hundred against 830,000 -- and not a general-purpose chain reference: they sit
# almost entirely on New Testament quotations of the Old, which is exactly where the derived links
# are measured. That makes them worth having despite the size. They are a genuinely independent
# witness, which openbible-via-scrollmapper is not: that file's own header reads
# "#www.openbible.info CC-BY", so checking the derived links against it twice would be checking
# them against one list twice.
#
# BibleOrgSys drops notes during ingest_ebible (cleanText), so these have to be read from the raw
# USFM rather than recovered from the verses table.
_WEB_XREF = re.compile(r"\\x\s.*?\\xo\s*(\d+):(\d+).*?\\xt\s*(.+?)\\x\*", re.S)
_WEB_TARGET = re.compile(r"^(?:((?:[1-4]\s)?[A-Za-z][A-Za-z ]*?)\s+)?(\d+):([\d,\s\u2013-]+)$")


def _parse_web_targets(raw: str) -> list[tuple[str, int, int, int]]:
    """One \\xt payload -> (book, chapter, verse_start, verse_end) rows.

    Handles the four shapes the WEB actually uses: a plain reference, a verse range, a comma list
    of verses in one chapter, and several references separated by ';' where a later one may omit
    the book and continue the previous. A cross-chapter range ("2 Kings 6:31-7:20", em-dash in the
    source) keeps its opening verse -- the schema addresses one chapter, and the anchor is the
    reference a reader follows.
    """
    out: list[tuple[str, int, int, int]] = []
    last_book: str | None = None
    for part in raw.split(";"):
        part = " ".join(part.split())
        part = re.sub(r"^(?:See|see|cf\.?)\s+", "", part)
        part = re.sub(r"\s*\(?LXX\)?$", "", part)
        part = part.split("\u2014")[0].strip()
        if not part:
            continue
        match = _WEB_TARGET.match(part)
        if not match:
            continue
        book = match.group(1) or last_book
        if book is None:
            continue
        last_book = book
        chapter = int(match.group(2))
        for chunk in match.group(3).split(","):
            chunk = chunk.strip()
            if re.fullmatch(r"\d+", chunk):
                out.append((book, chapter, int(chunk), int(chunk)))
            elif re.fullmatch(r"\d+\s*[-\u2013]\s*\d+", chunk):
                start, end = re.split(r"[-\u2013]", chunk)
                out.append((book, chapter, int(start), int(end)))
    return out


def ingest_web_crossrefs(conn: sqlite3.Connection) -> None:
    work_id = "web-crossrefs"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, None, "World English Bible Cross References", "eng", "ebible-eng-web",
         "https://ebible.org/find/details.php?id=eng-web", None, TODAY, "Public Domain", "open",
         "World English Bible, ebible.org"),
    )
    rows, skipped = [], collections.Counter()
    for path in sorted((CACHE_DIR / "eng-web").glob("*.usfm")):
        text = path.read_text(encoding="utf-8", errors="replace")
        id_match = re.search(r"\\id\s+(\S+)", text)
        if id_match is None:
            continue
        from_book = MACULA_USFM_TO_OSIS.get(id_match.group(1))
        if from_book is None:            # front matter, and the deuterocanonical books
            skipped[id_match.group(1)] += 1
            continue
        for chapter, verse, payload in _WEB_XREF.findall(text):
            for book, to_chapter, start, end in _parse_web_targets(payload):
                osis = SCROLLMAPPER_NAME_TO_OSIS.get(book)
                if osis is None:            # deuterocanonical targets (Wisdom), out of scope here
                    skipped[book] += 1
                    continue
                rows.append((work_id, from_book, int(chapter), int(verse),
                             osis, to_chapter, start, to_chapter, end, None))
    conn.executemany(
        "INSERT INTO cross_references (work_id, from_book, from_chapter, from_verse, to_book, to_chapter, "
        "to_verse_start, to_chapter_end, to_verse_end, votes) VALUES (?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    conn.commit()
    print(f"web cross_references: loaded {len(rows)} rows"
          + (f" (skipped: {dict(skipped)})" if skipped else ""))


# unfoldingWord's USFM marks every word with lemma, Strong's and morphology, and ULT additionally
# wraps its English in \zaln-s frames naming the original word being rendered. Four repos, three
# shapes: UHB/UGNT are tagged originals, ULT is a tagged translation carrying alignment, UHG is
# reStructuredText prose.
_UW_WORD = re.compile(r'\\w\s+([^|\\]+)\|([^\\]*)\\w\*')
_UW_ZALN_OPEN = re.compile(r'\\zaln-s\s*\|([^\\]*?)\\\*')
_UW_ATTR = re.compile(r'([\w-]+)="([^"]*)"')


def _uw_books(repo: Path):
    """(osis_book, usfm_text) for each book file, in canonical order."""
    for path in sorted(repo.glob("*.usfm")):
        match = re.search(r"\\id\s+(\S+)", path.read_text(encoding="utf-8", errors="replace")[:400])
        if match is None:
            continue
        osis = MACULA_USFM_TO_OSIS.get(match.group(1))
        if osis is not None:
            yield osis, path.read_text(encoding="utf-8", errors="replace")


def _uw_verses(usfm: str):
    r"""(chapter, verse, body) for each verse. USFM puts \c before its verses, so split on it."""
    for chunk in re.split(r"\\c\s+(\d+)", usfm)[1:]:
        if chunk.strip().isdigit() and len(chunk.strip()) < 4:
            chapter = int(chunk.strip())
            continue
        for m in re.finditer(r"\\v\s+(\d+)(.*?)(?=\\v\s+\d+|\Z)", chunk, re.S):
            yield chapter, int(m.group(1)), m.group(2)


# A footnote is \f, an optional caller (+), then marker-tagged content, closed by \f*. The content
# markers (\ft free text, \fq a quotation of the translated text, \fqa an alternative rendering)
# read as continuous prose once stripped, so they are dropped rather than preserved -- "\fq your
# cloak \ft or perhaps \fqa your clothes \ft (Hebrew Qere)" becomes exactly the sentence a reader
# wants. Original-language words inside a note carry the same \w markup as the running text and are
# reduced to the word itself; keeping their lemma/Strong's attributes would bury a one-word Qere
# reading in eighty characters of tagging.
_UW_FOOTNOTE = re.compile(r"\\f\s+\+?\s*(.*?)\\f\*", re.S)
_UW_FOOTNOTE_WORD = re.compile(r"\\\+?w\s+([^|\\]+)\|[^\\]*\\\+?w\*")
_UW_FOOTNOTE_MARKER = re.compile(r"\\[+a-z]+\*?")


def _alt_ref_row(work_id: str, book: str, chapter: int, verse: int,
                 alt: tuple[int | None, int]) -> tuple:
    r"""One versification_map row, resolving the chapter when \va did not state it.

    A bare \va gives the verse only, so the chapter comes from the scheme map -- which is exactly
    the part that is sometimes wrong (English Jonah 1:17 is Hebrew 2:1; align() leaves it at 1:17).
    The label set here is provisional -- _resolve_alt_chapters() then checks the chapter against the
    WLC text and upgrades it to 'verse+verified' or downgrades it to 'verse+unverified', so a caller
    is never left trusting an unchecked chapter as much as a stated one.
    """
    alt_chapter, alt_verse = alt
    if alt_chapter is not None:
        return (work_id, book, chapter, verse, "masoretic", alt_chapter, alt_verse, "explicit")
    ref = versification.align(book, chapter, max(verse, 1), "english", "masoretic")
    resolved_chapter = ref[1] if ref is not None else chapter
    return (work_id, book, chapter, verse, "masoretic", resolved_chapter, alt_verse, "verse+provisional")


def _hebrew_letters(text: str) -> str:
    """Consonants only -- vowels, cantillation, maqqef and morpheme separators all dropped.

    The two editions disagree about where a word divides (WLC writes a maqqef, UHB a word joiner),
    so any comparison that keeps word boundaries reports differences that are not there.
    """
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"[^\u05d0-\u05ea]", "", stripped)


def _resolve_alt_chapters(conn: sqlite3.Connection, work_id: str, rows: list) -> list:
    r"""Fix the chapter on every `verse+scheme` row by checking which one the WLC actually agrees with.

    \va states the verse but often not the chapter, and the scheme map is exactly what is unreliable
    at a chapter boundary -- it leaves English Jonah 1:17 at Hebrew 1:17 when the answer is 2:1, and
    English Job 41:2 at 41:26 when it is 40:26. Both are recoverable without guessing: morphhb-wlc is
    already ingested, so the candidate chapters can be tested against the text itself and the one
    that matches kept -- marked 'verse+verified'. A row that matches nothing keeps its inferred
    chapter and is marked 'verse+unverified' so a caller knows not to lean on it.
    """
    wlc = {}
    for book, chap, vs, text in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id='morphhb-wlc'"):
        wlc[(book, chap, vs)] = _hebrew_letters(text)
    source_text = {}
    for book, chap, vs, text in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id=?", (work_id,)):
        source_text[(book, chap, vs)] = _hebrew_letters(text)

    resolved = []
    for row in rows:
        wid, book, chapter, verse, scheme, alt_chapter, alt_verse, origin = row
        if origin == "explicit":
            resolved.append(row)
            continue
        mine = source_text.get((book, chapter, verse))
        if not mine:
            resolved.append(row)
            continue
        best, best_ratio = None, 0.0
        for candidate in (alt_chapter, chapter, chapter - 1, chapter + 1):
            theirs = wlc.get((book, candidate, alt_verse))
            if not theirs:
                continue
            ratio = difflib.SequenceMatcher(None, mine, theirs).ratio()
            if ratio > best_ratio:
                best, best_ratio = candidate, ratio
        if best is not None and best_ratio >= 0.9:
            resolved.append((wid, book, chapter, verse, scheme, best, alt_verse, "verse+verified"))
        else:
            resolved.append((wid, book, chapter, verse, scheme, alt_chapter, alt_verse,
                             "verse+unverified"))
    return resolved


def _uw_superscriptions(usfm: str):
    r"""(chapter, body) for each \d superscription block -- the psalm titles.

    UHB numbers verses the ULT's way, so where Hebrew counts a superscription as verse 1 and English
    does not, the title cannot be a \v at all: it sits in a \d block before the first verse, with its
    Hebrew number preserved alongside in \va. 64 psalms are built that way, and _uw_verses -- which
    splits on \v -- cannot see any of them. Their footnotes are Qere readings on names in the titles
    (Jeduthun at Psalms 39 and 77), so they are attributed to verse 1, the nearest reference an
    English-numbered reader can look up.
    """
    for chunk in re.split(r"\\c\s+(\d+)", usfm)[1:]:
        if chunk.strip().isdigit() and len(chunk.strip()) < 4:
            chapter = int(chunk.strip())
            continue
        head = re.split(r"\\v\s+\d+", chunk, maxsplit=1)[0]
        for m in re.finditer(r"\\d\b(.*?)(?=\\[cpqsm]\w*\s*\n|\Z)", head, re.S):
            yield chapter, m.group(1)


_UW_VA = re.compile(r"\\va\s+([0-9]+(?::[0-9]+)?)\s*\\va\*")


def _uw_alt_verse(body: str):
    r"""The Hebrew verse number this verse carries in \va, as (chapter_or_None, verse).

    UHB is numbered the ULT's way and records the Masoretic number alongside. It is inconsistent
    about the chapter: 131 markers give it outright ("32:1"), but Daniel 5:31 and Jonah 1:17 record
    a bare "1" where the Hebrew chapter also rolls over. So the chapter is returned only when the
    source actually stated it, and the caller falls back to the scheme map otherwise.
    """
    m = _UW_VA.search(body)
    if m is None:
        return None
    raw = m.group(1)
    if ":" in raw:
        chapter, verse = raw.split(":", 1)
        return int(chapter), int(verse)
    return None, int(raw)


def _uw_footnotes(body: str):
    r"""(note_type, text) for each footnote in one verse body.

    UHB spends 930 of its 949 notes on a single job: it prints the Ketiv in the text and records the
    Qere here, flagged by a bare `Q`. That is the Masoretes' own "the consonants say X, read Y" --
    the reason UHB and morphhb-wlc disagree in 340 verses -- so it gets its own note_type rather
    than being filed under 'translator' with genuine translator prose. The one-letter flags are
    expanded because `Q` alone is opaque next to the reading it introduces.
    """
    for raw in _UW_FOOTNOTE.findall(body):
        text = _UW_FOOTNOTE_WORD.sub(r"\1", raw)
        text = _UW_FOOTNOTE_MARKER.sub(" ", text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue
        note_type = "translator"
        if text == "Q" or text.startswith("Q "):
            note_type, text = "qere", "Qere: " + text[1:].strip()
        elif text == "K" or text.startswith("K "):
            note_type, text = "ketiv", "Ketiv: " + text[1:].strip()
        yield note_type, text


def ingest_unfoldingword_text(conn: sqlite3.Connection, repo_name: str, work_id: str, title: str,
                              language: str, url_slug: str) -> None:
    """UHB and UGNT: the tagged original-language texts, stored as verse text.

    Their per-word lemma/Strong's/morphology is deliberately NOT loaded into `morphology`. That
    table is filled from MACULA off the same WLC and SBLGNT, and a second opinion keyed to the same
    columns would silently double every count a word study makes. What these two are here for is
    the text itself -- UGNT is a witness this database otherwise lacks, and both are what ULT's
    alignment resolves against.
    """
    repo = OPEN_DATA / repo_name
    if not repo.is_dir():
        print(f"{work_id}: {repo} missing -- skipped")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, None, title, language, repo_name,
         f"https://git.door43.org/unfoldingWord/{url_slug}", submodule_commit(repo_name), TODAY,
         "Creative Commons: BY-SA 4.0", "open",
         f"unfoldingWord, https://www.unfoldingword.org/{url_slug.split('_')[-1]}"),
    )
    rows, note_rows, map_rows = [], [], []
    for osis, usfm in _uw_books(repo):
        for chapter, verse, body in _uw_verses(usfm):
            words = [w for w, _ in _UW_WORD.findall(body)]
            if words:
                rows.append((work_id, osis, chapter, verse, " ".join(words)))
            for note_type, text in _uw_footnotes(body):
                note_rows.append((work_id, osis, chapter, verse, note_type, text))
            alt = _uw_alt_verse(body)
            if alt is not None:
                map_rows.append(_alt_ref_row(work_id, osis, chapter, verse, alt))
        # A psalm title that is Hebrew verse 1 cannot be a \v in an English-numbered text, so 64 of
        # them sit in a \d block that _uw_verses cannot see -- their text was absent from `verses`
        # entirely. Stored as verse 0: it is the only number that cannot collide with a real verse,
        # and it keeps the title attached to its psalm instead of merged into verse 1, which would
        # silently fuse two Hebrew verses into one row.
        for chapter, head in _uw_superscriptions(usfm):
            words = [w for w, _ in _UW_WORD.findall(head)]
            if words:
                rows.append((work_id, osis, chapter, 0, " ".join(words)))
            for note_type, text in _uw_footnotes(head):
                note_rows.append((work_id, osis, chapter, 0, note_type, text))
            alt = _uw_alt_verse(head)
            if alt is not None:
                map_rows.append(_alt_ref_row(work_id, osis, chapter, 0, alt))
    conn.executemany("INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", rows)
    conn.executemany(
        "INSERT INTO notes (work_id, book, chapter, verse, note_type, text) VALUES (?,?,?,?,?,?)",
        note_rows)
    conn.executemany(
        "INSERT INTO versification_map (work_id, book, chapter, verse, alt_scheme, alt_chapter, "
        "alt_verse, source) VALUES (?,?,?,?,?,?,?,?)", _resolve_alt_chapters(conn, work_id, map_rows))
    conn.commit()
    print(f"{work_id}: {len(rows)} verses, {len(note_rows)} notes, "
          f"{len(map_rows)} versification rows")


def ingest_ult(conn: sqlite3.Connection) -> None:
    r"""ULT: the English text, and the alignment that is the reason for taking it.

    Parsed with a stack because \zaln frames nest -- Genesis 1:1 opens one for אֵת and another for
    הַשָּׁמַיִם before closing both around "the heavens". Every open frame collects the English words
    that appear while it is open, so a nested pair produces two rows sharing that English. See the
    schema comment on word_alignment for why that is the honest shape rather than a defect.
    """
    repo = OPEN_DATA / "uw-ult"
    if not repo.is_dir():
        print("uw-ult: missing -- skipped")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("uw-ult", "ULT", "unfoldingWord Literal Text", "eng", "uw-ult",
         "https://git.door43.org/unfoldingWord/en_ult", submodule_commit("uw-ult"), TODAY,
         "Creative Commons: BY-SA 4.0", "open", "unfoldingWord, https://www.unfoldingword.org/ult"),
    )
    verse_rows, align_rows, note_rows = [], [], []
    for osis, usfm in _uw_books(repo):
        for chapter, verse, body in _uw_verses(usfm):
            for note_type, text in _uw_footnotes(body):
                note_rows.append(("uw-ult", osis, chapter, verse, note_type, text))
            english_all, stack = [], []
            for token in re.finditer(r"\\zaln-s\s*\|([^\\]*?)\\\*|\\zaln-e\\\*|\\w\s+([^|\\]+)\|([^\\]*)\\w\*", body):
                if token.group(1) is not None:
                    stack.append((dict(_UW_ATTR.findall(token.group(1))), []))
                elif token.group(2) is not None:
                    english_all.append(token.group(2))
                    for _, collected in stack:
                        collected.append(token.group(2))
                elif stack:
                    attrs, collected = stack.pop()
                    if collected and attrs.get("x-content"):
                        align_rows.append((
                            "uw-ult", osis, chapter, verse, " ".join(collected),
                            attrs["x-content"], attrs.get("x-lemma"), attrs.get("x-strong"),
                            attrs.get("x-morph"),
                            int(attrs["x-occurrence"]) if attrs.get("x-occurrence", "").isdigit() else None,
                        ))
            if english_all:
                verse_rows.append(("uw-ult", osis, chapter, verse, " ".join(english_all)))
        for chapter, head in _uw_superscriptions(usfm):
            for note_type, text in _uw_footnotes(head):
                note_rows.append(("uw-ult", osis, chapter, 1, note_type, f"{text} (on the superscription)"))
    conn.executemany("INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows)
    conn.executemany(
        "INSERT INTO word_alignment (work_id, book, chapter, verse, english, content, lemma, "
        "strong, morph, occurrence) VALUES (?,?,?,?,?,?,?,?,?,?)", align_rows)
    conn.executemany(
        "INSERT INTO notes (work_id, book, chapter, verse, note_type, text) VALUES (?,?,?,?,?,?)",
        note_rows)
    conn.commit()
    print(f"uw-ult: {len(verse_rows)} verses, {len(align_rows)} alignment rows, "
          f"{len(note_rows)} notes")


BEREAN_LICENSE = "Public Domain (dedicated 2023-04-30, https://berean.bible/terms.htm)"
# The Berean files spell two books differently from scrollmapper.
BEREAN_BOOK_TO_OSIS = {**SCROLLMAPPER_NAME_TO_OSIS, "Psalm": "Ps", "Revelation": "Rev"}
BEREAN_REF = re.compile(r"(.+) (\d+):(\d+)$")


def _berean_file(name: str, url: str) -> tuple[Path, str]:
    """Fetch a Berean download into the build cache, returning its path and SHA-256.

    Same reasoning as ingest_ebible: the Berean sites are file hosts, not git repos. BSB-publishing
    on GitHub re-cuts these files but drops the transliteration and parsing columns and has no BLB,
    so the canonical downloads are taken instead. Nothing is pinned, so the hash goes into
    source_commit -- two builds that disagree can at least tell they read different files.
    """
    import hashlib

    path = CACHE_DIR / "berean" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (compatible; bible_studies build script)"})
        with urllib.request.urlopen(request) as response:
            path.write_bytes(response.read())
    return path, "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def ingest_berean_literal(conn: sqlite3.Connection) -> None:
    """The Berean Literal Bible: one tab-separated "Genesis 1:1<TAB>text" line per verse.

    Its own header calls it "an early draft version and will be updated". Square brackets mark
    words the translators supplied, as in the printed BLB, and are kept.
    """
    path, digest = _berean_file("blb.txt", "https://literalbible.com/blb.txt")
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("berean-blb", "BLB", "Berean Literal Bible (Draft)", "eng", "literalbible.com",
         "https://berean.bible/downloads.htm", digest, TODAY, BEREAN_LICENSE, "open",
         "Berean Bible Translation Committee / Bible Hub",
         "Upstream marks this an early draft that will be updated; [brackets] are supplied words."),
    )
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        ref, _, text = line.partition("\t")
        match = BEREAN_REF.match(ref)
        if match and text.strip():
            rows.append(("berean-blb", BEREAN_BOOK_TO_OSIS[match[1]], int(match[2]), int(match[3]),
                         re.sub(r"\s+", " ", text).strip()))
    conn.executemany("INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", rows)
    conn.commit()
    print(f"berean-blb: {len(rows)} verses")


# Placeholders in the tables' English column for an original word with no English of its own:
# '-' untranslated, '. . .' rendered within another word's phrase, 'vvv' rendered in another verse.
BEREAN_NO_ENGLISH = {"", "-", ". . .", "vvv"}


def ingest_berean_interlinear(conn: sqlite3.Connection) -> None:
    """The Berean Interlinear: the BSB translation tables, one row per Hebrew, Aramaic or Greek word
    with its Strong's number, parsing and the BSB English that renders it.

    Goes into word_alignment beside the ULT, so the same question ("which word is this English
    rendering?") can be asked of a second, independent translation. Rows are stored in
    original-language order. The file runs in BSB English order and names the verse only on its
    first row, so the reference is carried forward and each verse re-sorted by Heb/Greek Sort.
    Words whose English is a placeholder are skipped, as the ULT ingest skips frames enclosing no
    English. Numbered in the English scheme: the references are the BSB's.
    """
    path, digest = _berean_file("bsb_tables.tsv", "https://bereanbible.com/bsb_tables.tsv")
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("berean-bib", "BIB", "Berean Interlinear Bible (BSB translation tables)", "eng",
         "bereanbible.com", "https://berean.bible/downloads.htm", digest, TODAY, BEREAN_LICENSE,
         "open", "Berean Bible Translation Committee / Bible Hub",
         "Hebrew is the WLC; Greek is the tables' Nestle base text. English is the BSB's. "
         "strong carries an H/G prefix; morph is the tables' short parsing code."),
    )
    for work_id, code, title, language in (
            ("berean-wlc", "WLC", "Westminster Leningrad Codex (Berean Interlinear's base text)", "heb"),
            ("berean-greek", "BGB", "Greek New Testament (Berean Interlinear's Nestle base text)", "grc")):
        conn.execute(
            "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
            "source_commit, ingested_at, license, license_tier, attribution, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (work_id, code, title, language, "bereanbible.com", "https://berean.bible/downloads.htm",
             digest, TODAY, BEREAN_LICENSE, "open", "Berean Bible Translation Committee / Bible Hub",
             "The text the BSB translates, word by word in the BSB's verse numbering: every word, "
             "including those the BSB leaves untranslated, with its transliteration, the tables' "
             "parsing code, the BSB English for it and that English's place in the BSB verse. "
             "Table interlinear_words."))
    by_verse: dict[tuple[str, int, int], list] = collections.defaultdict(list)
    original: dict[tuple[str, int, int], list] = collections.defaultdict(list)
    reference = None
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        next(reader)
        for row in reader:
            if row[12]:
                match = BEREAN_REF.match(row[12].strip())
                reference = (BEREAN_BOOK_TO_OSIS[match[1]], int(match[2]), int(match[3]))
            language, english = row[4], row[18].strip()
            if language not in ("Hebrew", "Aramaic", "Greek") or not row[5].strip():
                continue
            greek = language == "Greek"
            number = row[11] if greek else row[10]
            original[reference].append((
                float(row[1] if greek else row[0]), row[5].strip(), number or None,
                row[8].strip() or None, None if english in BEREAN_NO_ENGLISH else english,
                row[7].strip() or None, int(row[2]), "berean-greek" if greek else "berean-wlc"))
            if english in BEREAN_NO_ENGLISH:
                continue
            by_verse[reference].append((
                float(row[1] if greek else row[0]), english, row[5].strip(),
                f"{'G' if greek else 'H'}{number}" if number else None, row[8].strip() or None,
            ))
    align_rows = []
    for (book, chapter, verse), words in by_verse.items():
        seen: collections.Counter = collections.Counter()
        for _, english, content, strong, morph in sorted(words):
            seen[content] += 1
            align_rows.append(("berean-bib", book, chapter, verse, english, content, None, strong,
                               morph, seen[content]))
    conn.executemany(
        "INSERT INTO word_alignment (work_id, book, chapter, verse, english, content, lemma, "
        "strong, morph, occurrence) VALUES (?,?,?,?,?,?,?,?,?,?)", align_rows)
    morph_rows = []
    for (book, chapter, verse), verse_words in original.items():
        for position, (_, form, number, code, english, translit, bsb_sort, work_id) in \
                enumerate(sorted(verse_words), 1):
            morph_rows.append((work_id, book, chapter, verse, position, form, number, code, english,
                               translit, bsb_sort))
    conn.executemany(
        "INSERT INTO interlinear_words (work_id, book, chapter, verse, word_position, surface_form, "
        "strongs_id, morph_code, english, transliteration, english_position) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)", morph_rows)
    conn.commit()
    print(f"berean-bib: {len(align_rows)} alignment rows across {len(by_verse)} verses; "
          f"{len(morph_rows)} original-language words")


# bsb2usfm is the BSB's own publishing pipeline; a release tag pins both texts to one version.
BEREAN_RELEASE = "v5.19"
BEREAN_HEADING_MARKERS = {"s1", "s2", "ms", "qa", "d"}
_USFM_FOOTNOTE = re.compile(r"\\f \+(.*?)\\f\*", re.DOTALL)
_USFM_REF = re.compile(r"\\ref ([^|\\]*)\|([^\\]*)\\ref\*")
_USFM_TARGET = re.compile(r"(?:(\w{3}) )?(\d+)(?::(\d+))?(?:[-–](\d+)(?::(\d+))?)?")
SINGLE_CHAPTER_BOOKS = {"Obad", "Phlm", "2John", "3John", "Jude"}


def _usfm_plain(raw: str) -> str:
    """USFM to reading text. An opening marker owns the one space after it and a closing marker
    none, so `\\add “\\add*Be` must become `“Be` -- replacing markers with spaces would split it."""
    raw = _USFM_REF.sub(r"\1", raw)
    raw = re.sub(r"\\fv (\S+)\s*\\fv\*", r"\1 ", raw)
    raw = re.sub(r"\\fr \S+\s*", "", raw)
    raw = re.sub(r"\\[a-z]+\d*\*", "", raw)
    raw = re.sub(r"\\[a-z]+\d*\s?", "", raw)
    # The USFM spaces em dashes ("God —"); the printed BSB closes them up, and quotations should match.
    raw = re.sub(r"\s*—\s*", "—", raw)
    return re.sub(r"\s+", " ", raw).strip()


def _berean_release_usfm(edition: str) -> Path:
    usfm_dir = CACHE_DIR / "berean" / f"{edition}_usfm_{BEREAN_RELEASE}"
    if not any(usfm_dir.glob("*.usfm")):
        usfm_dir.mkdir(parents=True, exist_ok=True)
        zip_path = usfm_dir / f"{edition}_usfm.zip"
        url = (f"https://github.com/BSB-publishing/bsb2usfm/releases/download/{BEREAN_RELEASE}/"
               f"{edition}_usfm.zip")
        with urllib.request.urlopen(url) as response, open(zip_path, "wb") as f:
            f.write(response.read())
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(usfm_dir)
    return usfm_dir


def _parse_berean_usfm(usfm_dir: Path):
    """Verses, footnotes and headings from a bsb2usfm release, one book file at a time.

    A heading's verse is the next \\v after it, so a heading before \\c 1 (Psalms' "BOOK I") still
    lands on the right chapter. A \\d line that carries a \\v is a psalm superscription the BSB
    numbers as verse 1 -- verse text, not a heading. A parallel-passage line (\\r) belongs to the
    heading above it.
    """
    verses: dict[tuple[str, int, int], list[str]] = collections.defaultdict(list)
    headings: list[dict] = []
    for path in sorted(usfm_dir.glob("*.usfm")):
        book, chapter, verse, pending = None, 0, 0, []
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r"\\(\w+)\s?(.*)", line)
            if not match:
                continue
            marker, rest = match[1], match[2]
            if marker == "id":
                book = MACULA_USFM_TO_OSIS[rest.split()[0]]
            elif marker == "c":
                chapter, verse = int(rest), 0
            elif marker in ("h", "toc1", "toc2", "toc3", "mt1"):
                continue
            elif marker == "r":
                if headings:
                    headings[-1]["targets"] += [(m[1], m[2]) for m in _USFM_REF.finditer(rest)]
            elif marker in BEREAN_HEADING_MARKERS and "\\v " not in rest:
                heading = {"book": book, "level": marker, "text": _usfm_plain(rest), "targets": []}
                headings.append(heading)
                pending.append(heading)
            else:
                chunks = re.split(r"\\v (\d+)\s?", rest)
                if verse:
                    verses[(book, chapter, verse)].append(chunks[0])
                for number, text in zip(chunks[1::2], chunks[2::2]):
                    verse = int(number)
                    for heading in pending:
                        heading["chapter"], heading["verse"] = chapter, verse
                    pending = []
                    verses[(book, chapter, verse)].append(text)
    texts, notes = {}, {}
    for key, parts in verses.items():
        raw = " ".join(parts)
        notes[key] = [_usfm_plain(n) for n in _USFM_FOOTNOTE.findall(raw)]
        texts[key] = _usfm_plain(_USFM_FOOTNOTE.sub("", raw))
    return texts, notes, [h for h in headings if "verse" in h]


def ingest_berean_release(conn: sqlite3.Connection) -> None:
    """The BSB and the Majority Standard Bible from the bsb2usfm release, with their footnotes.

    The footnotes are the reason to take the BSB from here rather than scrollmapper: they record
    which Greek editions read a variant (CT, NA, SBL, WH, TR, GOC) and the translators' "Or ..."
    alternatives. The MSB translates the Majority (Byzantine) text, so it is the English witness to
    readings the critical text omits -- Matthew 6:13's doxology, John 7:53-8:11 -- and its notes
    name the critical text's reading. The BSB's section headings and parallel passages go into
    their own tables, as the translators' editorial reading of the text's structure.
    """
    meta = {
        "BSB": ("berean-bsb", "Berean Standard Bible",
                "A modern, readable translation; footnotes give variants by edition."),
        "MSB": ("berean-msb", "Majority Standard Bible",
                "The BSB committee's translation of the Majority (Byzantine) Greek text."),
    }
    for edition, (work_id, title, note) in meta.items():
        texts, notes, headings = _parse_berean_usfm(_berean_release_usfm(edition))
        conn.execute(
            "INSERT INTO works (work_id, translation_code, title, language, source_id, "
            "source_repo_url, source_commit, ingested_at, license, license_tier, attribution, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (work_id, edition, title, "eng", "bsb2usfm",
             "https://github.com/BSB-publishing/bsb2usfm", BEREAN_RELEASE, TODAY, BEREAN_LICENSE,
             "open", "Berean Bible Translation Committee / Bible Hub", note),
        )
        conn.executemany(
            "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)",
            [(work_id, b, c, v, t) for (b, c, v), t in texts.items() if t])
        conn.executemany(
            "INSERT INTO notes (work_id, book, chapter, verse, note_type, text) VALUES (?,?,?,?,?,?)",
            [(work_id, b, c, v, "translator", n) for (b, c, v), ns in notes.items() for n in ns])
        print(f"{work_id}: {sum(1 for t in texts.values() if t)} verses, "
              f"{sum(map(len, notes.values()))} footnotes")
        if edition == "BSB":
            _ingest_berean_structure(conn, work_id, headings, texts)
    conn.commit()


def _ingest_berean_structure(conn: sqlite3.Connection, work_id: str, headings: list[dict],
                              texts: dict) -> None:
    order = collections.defaultdict(list)
    for book, chapter, verse in sorted(texts, key=lambda k: (k[1], k[2])):
        order[book].append((chapter, verse))
    rank = {"ms": 0, "s1": 1, "d": 1, "s2": 2, "qa": 2}

    def span_end(i: int) -> tuple[int, int]:
        """The verse before the next heading of the same or a higher level in the book."""
        heading = headings[i]
        for later in headings[i + 1:]:
            if later["book"] != heading["book"]:
                break
            if rank[later["level"]] <= rank[heading["level"]]:
                verses = order[heading["book"]]
                position = verses.index((later["chapter"], later["verse"]))
                return verses[max(position - 1, 0)]
        return order[heading["book"]][-1]

    heading_rows, parallel_rows, unparsed = [], [], []
    for i, heading in enumerate(headings):
        end = span_end(i)
        heading_rows.append((work_id, heading["book"], heading["chapter"], heading["verse"], *end,
                             heading["level"], heading["text"]))
        for display, target in heading["targets"]:
            match = _USFM_TARGET.fullmatch(target.strip())
            to_book = MACULA_USFM_TO_OSIS.get(match[1]) if match and match[1] else None
            # Upstream sometimes drops the code ("Song of Solomon 1:1–17|1:1-17"); the display
            # text still names the book.
            if match and to_book is None:
                to_book = SCROLLMAPPER_NAME_TO_OSIS.get(display.rsplit(" ", 1)[0])
            if not match or to_book is None:
                unparsed.append(target)
                continue
            first = int(match[2])
            if match[3] is None and to_book in SINGLE_CHAPTER_BOOKS:  # "2JN 1-3" is verses
                to_verse, to_end = (1, first), (1, int(match[4] or first))
            elif match[3] is None:  # whole chapters ("PSA 18")
                last_chapter = int(match[4] or first)
                to_verse = (first, 1)
                to_end = (last_chapter, max(v for c, v in order[to_book] if c == last_chapter))
            elif match[5] is not None:  # "2CH 20:31-21:1"
                to_verse, to_end = (first, int(match[3])), (int(match[4]), int(match[5]))
            else:
                to_verse, to_end = (first, int(match[3])), (first, int(match[4] or match[3]))
            parallel_rows.append((work_id, heading["book"], heading["chapter"], heading["verse"],
                                  *end, heading["text"], to_book, *to_verse, *to_end))
    conn.executemany(
        "INSERT INTO section_headings (work_id, book, chapter, verse, end_chapter, end_verse, "
        "level, text) VALUES (?,?,?,?,?,?,?,?)", heading_rows)
    conn.executemany(
        "INSERT INTO parallel_passages (work_id, book, chapter, verse, end_chapter, end_verse, "
        "heading, to_book, to_chapter, to_verse, to_end_chapter, to_end_verse) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", parallel_rows)
    print(f"{work_id}: {len(heading_rows)} headings, {len(parallel_rows)} parallel passages"
          + (f", {len(unparsed)} unparsed: {unparsed[:5]}" if unparsed else ""))


TIPNR_KINDS = {"PERSON(s)": "person", "PLACE": "place", "PERSON+PLACE": "person+place",
               "OTHER": "other"}
# "Exo.4.14", "1Ki.12.18a" (a half-verse suffix STEP adds where a name occurs twice in a verse)
_STEP_REF = re.compile(r"\b([1-3][A-Z][a-z]|[A-Z][a-z]{2})\.(\d+)\.(\d+)(?!\d)")


def ingest_tipnr(conn: sqlite3.Connection) -> None:
    """STEP's TIPNR: every individual person and place, with family links and every verse.

    Records start with a `$==========` line naming their kind; the next line is the individual,
    the `–` lines under it each give one name form (with its Strong's number and all its verses),
    and `@` lines are STEP's prose summaries, of which only @Brief is kept. The file ends in a
    private section after the © line, and EXCLUDED OTHER records are STEP's own rejects; both are
    skipped. Its references follow the ESV, so the English scheme.
    """
    path = (OPEN_DATA / "stepbible-data" / "Proper Nouns" /
            "TIPNR - Translators Individualised Proper Names with all References - STEPBible.org CC BY.txt")
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("step-tipnr", None, "TIPNR: Translators Individualised Proper Names with all References",
         None, "stepbible-data", "https://github.com/ding0t/STEPBible-Data",
         submodule_commit("stepbible-data"), TODAY, "Creative Commons: BY 4.0", "open",
         "STEP Bible (www.STEPBible.org), Tyndale House Cambridge"),
    )
    name_rows, ref_rows, kind, record = [], set(), None, None

    def clean(value: str) -> str | None:
        value = re.sub(r"<[^>]+>", "", value).strip().lstrip("#").strip()
        return value if value and value not in {"+", ">"} else None

    def pair(value: str) -> str | None:  # "Amram@Exo.6.18-1Ch + Jochebed@Exo.6.20-Num"
        return ", ".join(p.strip() for p in value.split("+") if p.strip()) or None

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("©"):
            break
        if line.startswith("$"):
            label = line.split("\t")[0].strip("$= ")
            kind, record = TIPNR_KINDS.get(label), None
            continue
        if kind is None:
            continue
        fields = line.split("\t")
        if record is None:
            head, _, strongs = fields[0].partition("=")
            if "@" not in head:
                continue
            f = (fields + [""] * 9)[:9]
            person = kind != "place"
            record = [
                "step-tipnr", head.strip(), kind, head.split("@")[0], strongs.strip() or None,
                clean(f[1]) if person else None, clean(f[8]),
                pair(f[2]) if person else None,
                clean(f[3]) if person else None, clean(f[4]) if person else None,
                clean(f[5]) if person else None, clean(f[6]),
                None if person else pair(f[2]),
                None if person else clean(f[3]), clean(f[7]), None,
            ]
            name_rows.append(record)
        elif line.startswith("– ") and not line.startswith("– Total") and len(fields) > 5:
            strongs, _, form = fields[2].partition("=")
            sid = strongs.split("«")[0].strip() or None
            for abbrev, chapter, verse in _STEP_REF.findall(fields[5]):
                if abbrev in STEP_ABBREV_TO_OSIS:
                    ref_rows.add(("step-tipnr", record[1], STEP_ABBREV_TO_OSIS[abbrev], int(chapter),
                                  int(verse), sid, form.strip() or None))
        elif line.startswith("@Brief="):
            record[15] = line.split("=", 1)[1].split("\t")[0].strip() or None
    conn.executemany(
        "INSERT OR IGNORE INTO proper_names (work_id, name_id, kind, name, strongs, description, type, "
        "parents, siblings, partners, offspring, group_or_area, founder, inhabitants, summary, brief) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", name_rows)
    conn.executemany(
        "INSERT INTO name_references (work_id, name_id, book, chapter, verse, strongs, form) "
        "VALUES (?,?,?,?,?,?,?)", sorted(ref_rows, key=lambda r: (r[1], r[2], r[3], r[4])))
    conn.commit()
    print(f"step-tipnr: {len(name_rows)} individuals, {len(ref_rows)} verse references")


# STEP Bible's own web app (github.com/STEPBible/step, BSD-3-Clause) carries reference lists its
# STEPBible-Data repo does not: a harmony of the gospels, OT parallels, the names of God, NT
# quotations of the OT, miracles, prophets and the parts of each NT letter. The repo is 525 MB,
# so the seven JSON files are fetched at one pinned commit, the way the geocoding data is.
STEP_APP_COMMIT = "122f45356a585106e3acf6f3d4b2cb6c3a0d2ce0"
STEP_APP_LISTS = ("gospel_harmony", "ot_parallel", "names", "ot_in_nt_refs", "miracles",
                  "prophets", "nt_letters")
STEP_LETTER_PARTS = ("salutation", "thanksgiving", "blessing", "body opening", "body closing",
                     "greetings", "signature", "closing benediction")
_STEP_LIST_REF = re.compile(r"(?:([1-3]?[A-Z][a-z]+)\.)?(\d+)(?:[.:](\d+)[a-z]?)?"
                            r"(?:-(\d+)(?:[.:](\d+))?[a-z]?)?")


def fetch_step_app(name: str):
    """One JSON file from STEP's web app at the pinned commit, by its path under html/json/."""
    path = CACHE_DIR / "step-app" / STEP_APP_COMMIT[:12] / f"{name}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = (f"https://raw.githubusercontent.com/STEPBible/step/{STEP_APP_COMMIT}/"
               f"step-web/src/main/webapp/html/json/{name}.json")
        with urllib.request.urlopen(url) as response:
            path.write_bytes(response.read())
    return json.loads(path.read_text(encoding="utf-8"))


def step_list_refs(text: str, book: str | None, last_verse: dict) -> list[tuple]:
    """Ranges from STEP's list notation: "Gen.1:1-27", "Josh.19:28,21:30;1Chr.6:74",
    "Exod.4:3-4,30", "1Sam.27" (a whole chapter), the harmony's "1.1-17" under a gospel column,
    "Dan.10:8 ff" (read as the verse it starts from) and Philemon's bare "1-3" (verses). A book
    carries forward until another is named, as a chapter does across a comma."""
    ranges, chapter = [], None
    for part in re.split(r"[;,]", re.sub(r"\s*ff\b|[{}?]", "", text)):
        part = part.strip()
        match = _STEP_LIST_REF.fullmatch(part)
        if not part or not match:
            continue
        named, first, verse, to, to_verse = match.groups()
        if named:
            book = named if named in last_verse else STEP_ABBREV_TO_OSIS.get(named)
            chapter = None
        if book not in last_verse:
            continue
        if book in SINGLE_CHAPTER_BOOKS and verse is None:
            ranges.append((book, 1, int(first), 1, int(to or first)))
        elif verse is None and chapter is not None and not named:  # ",30" after "Exod.4:3-4"
            ranges.append((book, chapter, int(first), chapter, int(to or first)))
        elif verse is None:  # whole chapters
            end = int(to or first)
            ranges.append((book, int(first), 1, end, last_verse[book].get(end, 1)))
            chapter = end
        else:
            chapter = int(first)
            if to_verse is not None:
                ranges.append((book, chapter, int(verse), int(to), int(to_verse)))
                chapter = int(to)
            else:
                ranges.append((book, chapter, int(verse), chapter, int(to or verse)))
    return ranges


def ingest_step_lists(conn: sqlite3.Connection) -> None:
    """STEP's reference lists into reference_lists, one row per range, and the harmony's and the
    OT parallels' pairings into parallel_passages beside the BSB's, so bible_section and
    review_gaps see them without a second code path.

    Dropped on the way in: ot_in_nt_refs' third column, which is the ESV's wording of the
    quotation (Crossway's text, not STEP's to license), and the HTML the lists carry for display.
    """
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("step-lists", None, "STEP Bible reference lists (harmony, parallels, names of God, ...)",
         "en", "step-app", "https://github.com/STEPBible/step", STEP_APP_COMMIT, TODAY,
         "BSD-3-Clause", LICENSE_MAP.get("BSD-3-Clause", "unknown"),
         "STEP Bible (www.STEPBible.org), Tyndale House Cambridge"),
    )
    last_verse: dict[str, dict[int, int]] = collections.defaultdict(dict)
    for book, chapter, verse in conn.execute(
            "SELECT book, chapter, MAX(verse) FROM verses WHERE work_id='berean-bsb' "
            "GROUP BY book, chapter"):
        last_verse[book][chapter] = verse

    def plain(value: str) -> str:
        value = re.sub(r"<br\s*/?>", " ", value)
        value = re.sub(r"<[^>]+>|-?&nbsp;?e\.g\.&nbsp;?\{[^}]*\}", "", value).replace("&nbsp", " ")
        value = re.sub(r"\{([^}]*)\}", r"\1", value)
        return re.sub(r"\s+", " ", value).strip(" -;")

    rows, pairs, dropped = [], [], collections.Counter()

    def add(list_id, entry, label, refs, role=None, section=None, detail=None, strongs=None,
            count=None, uncertain=0, book=None):
        found = step_list_refs(refs, book, last_verse)
        if not found and refs.strip():
            dropped[list_id] += 1
        for r in found:
            rows.append(("step-lists", list_id, entry, section, label, detail, strongs, count, role,
                         uncertain, *r))
        return found

    for entry, (event, *gospels) in enumerate(fetch_step_app("gospel_harmony"), 1):
        spans = [s for book, refs in zip(("Matt", "Mark", "Luke", "John"), gospels)
                 for s in add("gospel-harmony", entry, event, refs, role=book, book=book)]
        pairs += [(event, a, b) for i, a in enumerate(spans) for b in spans[i + 1:] if a[0] != b[0]]
    for entry, (event, *passages) in enumerate(fetch_step_app("ot_parallel"), 1):
        spans = [s for i, refs in enumerate(passages, 1)
                 for s in add("ot-parallels", entry, event, refs, role=f"passage {i}")]
        pairs += [(event, a, b) for i, a in enumerate(spans) for b in spans[i + 1:]]
    section = "Old Testament"
    for entry, (name, notes, count, search) in enumerate(fetch_step_app("names"), 1):
        if not notes:  # the second table's heading row, "New Testament Name"
            section = "New Testament"
            continue
        add("divine-names", entry, plain(name), ";".join(re.findall(r"\{([^}]*)\}", notes)),
            section=section, detail=plain(notes),
            strongs=",".join(re.findall(r"strong=([HG]\d+[A-Za-z]?)", search)),
            count=int(count) if count.isdigit() else None)
    for entry, (nt, ot, _esv_wording) in enumerate(fetch_step_app("ot_in_nt_refs"), 1):
        label = nt.replace(".", " ", 1)
        add("ot-quotations", entry, label, nt, role="quoting")
        add("ot-quotations", entry, label, ot, role="quoted")
    for list_id, name in (("miracles", "miracles"), ("prophets", "prophets")):
        section = None
        for entry, (label, *rest) in enumerate(fetch_step_app(name), 1):
            refs = rest[-1]
            if not refs:
                section = plain(label).title()
                continue
            add(list_id, entry, plain(label), refs, section=section,
                detail=plain(rest[0]) if len(rest) > 1 else None)
    for entry, (book, *parts) in enumerate(fetch_step_app("nt_letters"), 1):
        book = book.rstrip(".")
        for part, value in zip(STEP_LETTER_PARTS, parts):
            # "16:5-14; 16:1-14?": STEP's range, then with "?" an alternative it is less sure of
            # -- sometimes only a verse ("1:12-14; 1:26?"), kept as written rather than guessed at.
            for piece in value.split(";"):
                add("letter-structure", entry, book, piece, role=part, uncertain=int("?" in piece),
                    book=book)

    conn.executemany(
        "INSERT INTO reference_lists (work_id, list_id, entry, section, label, detail, strongs, "
        "count, role, uncertain, book, chapter, verse, end_chapter, end_verse) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.executemany(
        "INSERT INTO parallel_passages (work_id, book, chapter, verse, end_chapter, end_verse, "
        "heading, to_book, to_chapter, to_verse, to_end_chapter, to_end_verse) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [("step-lists", *a, event, *b) for event, a, b in pairs])
    conn.commit()
    lists = collections.Counter(r[1] for r in rows)
    print(f"step-lists: {len(rows)} ranges in {len(lists)} lists ({dict(lists)}), "
          f"{len(pairs)} parallel pairs" + (f", unparsed: {dict(dropped)}" if dropped else ""))


GEOCODING_COMMIT = "7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f"


def ingest_openbible_geocoding(conn: sqlite3.Connection) -> None:
    """OpenBible.info's identifications of biblical places, pinned to one commit.

    Each ancient place lists candidate modern sites with a score; the best one gives the
    coordinates and the rest are kept as alternatives, since a disputed site is a fact a study
    should state. A place's TIPNR name_id comes from OpenBible's own linked_data.
    """
    base = f"https://raw.githubusercontent.com/openbibleinfo/Bible-Geocoding-Data/{GEOCODING_COMMIT}/data"
    paths = {}
    for name in ("ancient", "modern"):
        path = CACHE_DIR / "openbible-geocoding" / f"{name}.jsonl"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(f"{base}/{name}.jsonl") as response:
                path.write_bytes(response.read())
        paths[name] = path
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("openbible-geocoding", None, "OpenBible.info Bible Geocoding Data", None,
         "openbible-geocoding", "https://github.com/openbibleinfo/Bible-Geocoding-Data",
         GEOCODING_COMMIT, TODAY, "Creative Commons: BY 4.0", "open", "OpenBible.info"),
    )
    # OpenBible links TIPNR's name without the range suffix STEP has since added
    # ("Capernaum@Mat.4.13" for "Capernaum@Mat.4.13-Jhn"), so join on the name and first verse.
    tipnr = {re.sub(r"(@[^-]+)-.*$", r"\1", name_id): name_id
             for (name_id,) in conn.execute("SELECT name_id FROM proper_names")}
    modern = {}
    for line in paths["modern"].read_text(encoding="utf-8").splitlines():
        place = json.loads(line)
        modern[place["id"]] = place
    rows = []
    for line in paths["ancient"].read_text(encoding="utf-8").splitlines():
        place = json.loads(line)
        candidates = sorted(((a.get("score", 0), mid, a["name"])
                             for mid, a in (place.get("modern_associations") or {}).items()),
                            reverse=True)
        lon = lat = best_name = best_score = None
        if candidates:
            best_score, best_id, best_name = candidates[0]
            lonlat = (modern.get(best_id) or {}).get("lonlat")
            if lonlat:
                lon, lat = (float(x) for x in lonlat.split(","))
        linked = next((v["id"] for v in (place.get("linked_data") or {}).values()
                       if "@" in str(v.get("id", ""))), None)
        name_id = tipnr.get(re.sub(r"(@[^-]+)-.*$", r"\1", linked), linked) if linked else None
        verses = ";".join(v["readable"] for v in place.get("verses", []))
        rows.append(("openbible-geocoding", place["id"], place["friendly_id"], name_id,
                     ",".join(place.get("types", [])), best_name, lon, lat, best_score,
                     json.dumps([[n, s] for s, _, n in candidates[1:]], ensure_ascii=False),
                     verses))
    conn.executemany(
        "INSERT INTO place_locations (work_id, place_id, name, name_id, types, modern_name, lon, lat, "
        "score, alternatives, verses) VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    print(f"openbible-geocoding: {len(rows)} places, {sum(1 for r in rows if r[6] is not None)} "
          f"with coordinates, {sum(1 for r in rows if r[3])} linked to TIPNR")


def _html_table_text(block: str) -> str:
    """A `.. raw:: html` block as plain text: the case-ending tables of the Greek grammar are
    HTML, and stripping the block would throw the paradigms away. Style rules are dropped, each
    row becomes one line and cells are separated by ' | '."""
    block = re.sub(r"(?is)<style.*?</style>", "", block)
    block = re.sub(r"(?i)</t[dh]>\s*", " | ", block)
    block = re.sub(r"(?i)</tr>", "\n", block)
    block = re.sub(r"<[^>]+>", "", block)
    lines = [re.sub(r"(\s*\|\s*)+$", "", re.sub(r"\s+", " ", l)).strip() for l in html.unescape(block).splitlines()]
    return "\n".join(l for l in lines if l)


def _rst_prose(raw: str) -> tuple[str, str]:
    """(title, body) of one Sphinx article, with directives, cross-reference roles and include
    lines reduced to prose. Includes are not resolved: the articles are the point, not the HTML build."""
    lines = []
    source = raw.splitlines()
    i = 0
    while i < len(source):
        line = source[i]
        raw = re.match(r"(\s*)\.\. raw::\s*html", line)
        if raw:
            i += 1
            block = []
            while i < len(source) and (not source[i].strip() or len(source[i]) - len(source[i].lstrip()) > len(raw.group(1))):
                block.append(source[i])
                i += 1
            lines.extend(["", *_html_table_text("\n".join(block)).splitlines(), ""])
            continue
        if not line.startswith((":github_url:", ".. _", ".. include::", ".. toctree::")):
            lines.append(line)
        i += 1
    title = ""
    for k, line in enumerate(lines[:-1]):
        if line.strip() and set(lines[k + 1].strip()) in ({"="}, {"-"}) and lines[k + 1].strip():
            title = line.strip()
            break
    body = re.sub(r":ref:`([^<`]+)<[^>]+>`", r"\1", "\n".join(lines))
    body = re.sub(r":\w+:`([^`]+)`", r"\1", body)
    return title, body.strip()


def ingest_grammar(conn: sqlite3.Connection, work_id: str, submodule: str, title: str, repo: str,
                   url: str) -> None:
    """A unfoldingWord reference grammar (UHG for Hebrew, UGG for Greek), one row per article."""
    content_dir = OPEN_DATA / submodule / "content"
    if not content_dir.is_dir():
        print(f"{submodule}: missing -- skipped")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, None, title, "eng", submodule, f"https://github.com/ding0t/{repo}",
         submodule_commit(submodule), TODAY, "Creative Commons: BY-SA 4.0", "open",
         f"unfoldingWord, {url}"),
    )
    rows = []
    for path in sorted(content_dir.glob("*.rst")):
        if path.stem == "conf":
            continue
        article_title, body = _rst_prose(path.read_text(encoding="utf-8", errors="replace"))
        rows.append((work_id, path.stem, article_title or path.stem, body))
    conn.executemany(
        "INSERT INTO grammar_articles (work_id, slug, title, body) VALUES (?,?,?,?)", rows)
    conn.commit()
    print(f"{work_id}: {len(rows)} grammar articles")


def ingest_uhg(conn: sqlite3.Connection) -> None:
    ingest_grammar(conn, "uw-uhg", "uw-uhg", "unfoldingWord Hebrew Grammar", "en_uhg",
                   "https://www.unfoldingword.org/uhg")


def ingest_ugg(conn: sqlite3.Connection) -> None:
    ingest_grammar(conn, "uw-ugg", "uw-ugg", "unfoldingWord Greek Grammar", "en_ugg",
                   "https://www.unfoldingword.org/ugg")


# USFM three-letter book code to this database's book code.
USFM_BOOKS = {"GEN": "Gen", "EXO": "Exod", "LEV": "Lev", "NUM": "Num", "DEU": "Deut", "JOS": "Josh", "JDG": "Judg",
            "RUT": "Ruth", "1SA": "1Sam", "2SA": "2Sam", "1KI": "1Kgs", "2KI": "2Kgs", "1CH": "1Chr", "2CH": "2Chr",
            "EZR": "Ezra", "NEH": "Neh", "EST": "Esth", "JOB": "Job", "PSA": "Ps", "PRO": "Prov", "ECC": "Eccl",
            "SNG": "Song", "ISA": "Isa", "JER": "Jer", "LAM": "Lam", "EZK": "Ezek", "DAN": "Dan", "HOS": "Hos",
            "JOL": "Joel", "AMO": "Amos", "OBA": "Obad", "JON": "Jonah", "MIC": "Mic", "NAM": "Nah", "HAB": "Hab",
            "ZEP": "Zeph", "HAG": "Hag", "ZEC": "Zech", "MAL": "Mal", "MAT": "Matt", "MRK": "Mark", "LUK": "Luke",
            "JHN": "John", "ACT": "Acts", "ROM": "Rom", "1CO": "1Cor", "2CO": "2Cor", "GAL": "Gal", "EPH": "Eph",
            "PHP": "Phil", "COL": "Col", "1TH": "1Thess", "2TH": "2Thess", "1TI": "1Tim", "2TI": "2Tim", "TIT": "Titus",
            "PHM": "Phlm", "HEB": "Heb", "JAS": "Jas", "1PE": "1Pet", "2PE": "2Pet", "1JN": "1John", "2JN": "2John",
            "3JN": "3John", "JUD": "Jude", "REV": "Rev"}


def ingest_uw_tn_quotations(conn: sqlite3.Connection) -> None:
    """unfoldingWord's Translation Notes, kept for one thing: where a note filed under the
    `writing-quotations` article names the Old Testament verse a New Testament verse quotes. That is
    an editor's explicit statement, independent of the derived links, so it serves as a second
    answer key (docs/dev/link-detection-research.md) and as a lead the Scripture Links page can show.
    The notes themselves are not loaded. References are in the ULT's English numbering."""
    repo = OPEN_DATA / "uw-tn"
    if not repo.is_dir():
        print("uw-tn: missing -- skipped")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("uw-tn-quotations", "TN", "unfoldingWord Translation Notes: quotations named", "eng", "uw-tn",
         "https://git.door43.org/unfoldingWord/en_tn", submodule_commit("uw-tn"), TODAY,
         "Creative Commons: BY-SA 4.0", "open", "unfoldingWord, https://www.unfoldingword.org/utn"),
    )
    usfm = USFM_BOOKS
    old_testament = set(list(usfm.values())[:39])
    names = {"genesis": "Gen", "exodus": "Exod", "leviticus": "Lev", "numbers": "Num", "deuteronomy": "Deut",
             "joshua": "Josh", "judges": "Judg", "ruth": "Ruth", "1 samuel": "1Sam", "2 samuel": "2Sam",
             "1 kings": "1Kgs", "2 kings": "2Kgs", "1 chronicles": "1Chr", "2 chronicles": "2Chr", "ezra": "Ezra",
             "nehemiah": "Neh", "esther": "Esth", "job": "Job", "psalm": "Ps", "psalms": "Ps", "proverbs": "Prov",
             "ecclesiastes": "Eccl", "song of songs": "Song", "isaiah": "Isa", "jeremiah": "Jer",
             "lamentations": "Lam", "ezekiel": "Ezek", "daniel": "Dan", "hosea": "Hos", "joel": "Joel",
             "amos": "Amos", "obadiah": "Obad", "jonah": "Jonah", "micah": "Mic", "nahum": "Nah",
             "habakkuk": "Hab", "zephaniah": "Zeph", "haggai": "Hag", "zechariah": "Zech", "malachi": "Mal"}
    linked = re.compile(r"\.\./\.\./([0-9a-z]{3})/(\d{3})/(\d{3})\.md")
    named = re.compile(r"\b(" + "|".join(sorted(names, key=len, reverse=True)) + r")\s+(\d{1,3}):(\d{1,3})", re.I)
    rows = set()
    for path in sorted(repo.glob("tn_*.tsv")):
        book = usfm.get(path.stem[3:6])
        if book is None or book in old_testament:
            continue
        with path.open(encoding="utf-8") as fh:
            for row in csv.reader(fh, delimiter="\t"):
                if len(row) < 7 or "quotation" not in row[3] or ":" not in row[0]:
                    continue
                chapter, verse = row[0].split(":", 1)
                verse = verse.split("-")[0]
                if not (chapter.isdigit() and verse.isdigit()):
                    continue
                found = [(usfm.get(b.upper()), c, v) for b, c, v in linked.findall(row[6])]
                found += [(names[n.lower()], c, v) for n, c, v in named.findall(row[6])]
                for target, c, v in found:
                    if target in old_testament:
                        rows.add(("uw-tn-quotations", book, int(chapter), int(verse), target, int(c), int(v), int(c), int(v)))
    conn.executemany("INSERT INTO cross_references (work_id, from_book, from_chapter, from_verse, to_book, "
                     "to_chapter, to_verse_start, to_chapter_end, to_verse_end) VALUES (?,?,?,?,?,?,?,?,?)", sorted(rows))
    conn.commit()
    print(f"uw-tn-quotations: {len(rows)} New Testament verses' quotations named")


def ingest_uw_tn_notes(conn: sqlite3.Connection) -> None:
    """The Translation Notes themselves: about 108,000 phrase-level notes plus book and chapter
    introductions. Kept in their own table because a note carries a quote, an occurrence and the
    Translation Academy article it rests on, none of which fit `notes`. They are a check on the
    exegesis (what figure is this, how might it be rendered), and a translator's note is advice for
    a reader of another language, so most of it says nothing about the meaning that the verse does
    not already carry. References are in the ULT's English numbering."""
    repo = OPEN_DATA / "uw-tn"
    if not repo.is_dir():
        print("uw-tn: missing -- skipped")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("uw-tn", None, "unfoldingWord Translation Notes", "eng", "uw-tn",
         "https://github.com/ding0t/en_tn", submodule_commit("uw-tn"), TODAY,
         "Creative Commons: BY-SA 4.0", "open", "unfoldingWord, https://www.unfoldingword.org/utn"),
    )
    rows = []
    for path in sorted(repo.glob("tn_*.tsv")):
        book = USFM_BOOKS.get(path.stem[3:6])
        if book is None:
            continue
        with path.open(encoding="utf-8", newline="") as fh:
            for row in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                if len(row) < 7 or row[0] == "Reference":
                    continue
                ref, support, quote, occurrence, note = row[0], row[3], row[4], row[5], row[6]
                kind, chapter, verse, verse_end = "note", 0, 0, 0
                if ref == "front:intro":
                    kind = "book-intro"
                elif ref.endswith(":intro") or ref.endswith(":front"):
                    kind = "chapter-intro" if ref.endswith(":intro") else "chapter-front"
                    chapter = int(ref.split(":")[0])
                else:
                    chapter_text, verses = ref.split(":", 1)
                    numbers = [int(n) for n in re.findall(r"\d+", verses)]
                    if not chapter_text.isdigit() or not numbers:
                        continue
                    chapter, verse, verse_end = int(chapter_text), numbers[0], numbers[-1]
                rows.append(("uw-tn", book, chapter, verse, verse_end, kind, support.rsplit("/", 1)[-1],
                             quote.replace("\u2060", ""), int(occurrence) if occurrence.isdigit() else 0,
                             note.replace("\\n", "\n").strip()))
    conn.executemany("INSERT INTO translation_notes (work_id, book, chapter, verse, verse_end, kind, "
                     "support, quote, occurrence, note) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    print(f"uw-tn: {len(rows)} translation notes")


def morphhb_words(xml_file: Path, work_id: str, book: str) -> list[tuple]:
    """Every word and mark of each verse, read from the OSIS directly.

    BibleOrgSys's getVerseDictList kept the lemma and morph only for the <w> elements on a verse's
    first source line: a word after a line break or a <note> came back bare, so 75,283 of the WLC's
    words had no Strong's number or parsing until 2026-11-05 (Psalm 1:1 kept three of its fifteen).
    Direct children of <verse> only: a qere sits inside a <note>, and was never a row."""
    ns = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
    rows = []
    for verse in ElementTree.parse(xml_file).getroot().iter(f"{ns}verse"):
        _, chapter, number = verse.get("osisID").rsplit(".", 2)
        position = 0
        for node in verse:
            if node.tag not in (f"{ns}w", f"{ns}seg"):
                continue
            position += 1
            tagged = node.tag == f"{ns}w"
            rows.append((work_id, book, int(chapter), int(number), position, node.text,
                         node.get("lemma") if tagged else None, node.get("morph") if tagged else None,
                         node.get("n") if tagged else None))
    return rows


def ingest_morphhb(conn: sqlite3.Connection) -> None:
    from BibleOrgSys import BibleOrgSysGlobals
    from BibleOrgSys.OriginalLanguages.HebrewWLCBible import OSISHebrewWLCBible
    from BibleOrgSys.Reference.VerseReferences import SimpleVerseKey

    BibleOrgSysGlobals.preloadCommonData()

    wlc_dir = OPEN_DATA / "morphhb" / "wlc"
    commit = submodule_commit("morphhb")
    work_id = "morphhb-wlc"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, "WLC", "Westminster Leningrad Codex", "heb", "morphhb",
         "https://github.com/ding0t/morphhb", commit, TODAY, "Public Domain (text); CC BY 4.0 (tagging)",
         "open", "Open Scriptures Hebrew Bible", "WLC text is public domain; morphological tagging is CC BY 4.0"),
    )

    verse_rows, morph_rows = [], []
    for xml_file in sorted(wlc_dir.glob("*.xml")):
        if xml_file.stem == "VerseMap":
            continue
        osis_book_code = xml_file.stem  # our canonical code, matches scrollmapper/sblgnt convention
        wlc = OSISHebrewWLCBible(str(xml_file))
        wlc.load()
        bos_book_code = list(wlc.books.keys())[0]  # BibleOrgSys's OWN internal BBB scheme -- lookups only, never stored
        book_obj = wlc.books[bos_book_code]

        for c in range(1, book_obj.getNumChapters() + 1):
            for v in range(1, book_obj.getNumVerses(c) + 1):
                key = SimpleVerseKey(bos_book_code, c, v)
                verse_text = wlc.getVerseText(key)
                if verse_text:
                    verse_rows.append((work_id, osis_book_code, c, v, verse_text))

        morph_rows += morphhb_words(xml_file, work_id, osis_book_code)
        print(f"  morphhb {osis_book_code} (internal {bos_book_code}): {book_obj.getNumChapters()} chapters loaded")

    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows,
    )
    conn.executemany(
        "INSERT INTO morphology (work_id, book, chapter, verse, word_position, surface_form, "
        "strongs_id, morph_code, cantillation_level) VALUES (?,?,?,?,?,?,?,?,?)", morph_rows,
    )
    conn.commit()
    print(f"morphhb: {len(verse_rows)} verses, {len(morph_rows)} morphology rows")


def ingest_sblgnt(conn: sqlite3.Connection) -> None:
    xml_dir = OPEN_DATA / "sblgnt" / "data" / "sblgnt" / "xml"
    commit = submodule_commit("sblgnt")
    work_id = "sblgnt"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, "SBLGNT", "SBL Greek New Testament", "grc", "sblgnt",
         "https://github.com/ding0t/SBLGNT", commit, TODAY, "CC BY 4.0", "open",
         "SBL & Logos Bible Software"),
    )

    verse_rows = []
    for xml_file in sorted(xml_dir.glob("*.xml")):
        if xml_file.stem == "sblgnt":  # combined file, skip -- using per-book files instead
            continue
        book_code = xml_file.stem
        tree = ElementTree.parse(xml_file)
        current_ref, parts, after_prefix = None, [], False

        def flush():
            if current_ref and parts:
                verse_rows.append((*current_ref, "".join(parts).strip()))

        # SBLGNT's XML carries no explicit word separator: <suffix> holds trailing punctuation
        # and is empty between plain words, while an apparatus siglum sits in a <prefix> bound to
        # the word after it. So the space goes before each word (or its prefix) whenever the
        # preceding suffix didn't already supply one. Reconstructing it any other way runs the
        # words together -- this reproduces data/sblgnt/text/*.txt exactly for all 7939 verses.
        for elem in tree.getroot().iter():
            if elem.tag == "verse-number":
                flush()
                ref = elem.get("id")  # e.g. "John 1:1"
                _, cv = ref.rsplit(" ", 1)
                c, v = cv.split(":")
                current_ref = (work_id, book_code, int(c), int(v))
                parts, after_prefix = [], False
            elif current_ref is None:
                continue
            elif elem.tag in ("w", "prefix"):
                if not after_prefix and parts and not parts[-1][-1:].isspace():
                    parts.append(" ")
                parts.append((elem.text or "").lstrip() if elem.tag == "prefix" else (elem.text or ""))
                after_prefix = elem.tag == "prefix"
            elif elem.tag == "suffix":
                if elem.text:
                    parts.append(elem.text)
                after_prefix = False
        flush()

    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows,
    )
    conn.commit()
    print(f"sblgnt: {len(verse_rows)} verses")


def macula_node_id(raw: str | None) -> str | None:
    """Normalize one MACULA xml:id to digits only.

    The corpus prefix ('n' for the Greek NT, 'o' for the Hebrew OT) is present on every xml:id but
    only on *Greek* pointers -- Hebrew subjref/participantref drop it. Stripping it on both sides is
    what lets a pointer join find anything; joined raw, every Hebrew coreference lookup returns zero
    rows and looks like missing data rather than a key mismatch.
    """
    if not raw:
        return None
    match = re.fullmatch(r"[a-z]?(\d+)", raw.strip())
    return match.group(1) if match else None


def macula_node_refs(raw: str | None) -> str | None:
    """Normalize a coreference pointer, which may name SEVERAL nodes, to a space-separated list.

    subjref/referent/participantref are multi-valued whenever the reference is compound -- a plural
    subject ('Paul and Timothy'), or a pronoun gathering up more than one antecedent. About 3.5k
    Greek and 15k Hebrew rows are like this, so treating the field as a single id silently discards
    every compound reference in the corpus and leaves exactly the plural subjects an exegete is most
    likely to be asking about.
    """
    if not raw:
        return None
    ids = [node for node in (macula_node_id(tok) for tok in raw.split()) if node]
    return " ".join(ids) or None


MORPH_COLUMNS = (
    "work_id, book, chapter, verse, word_position, surface_form, strongs_id, morph_code, "
    "cantillation_level, lemma, gloss, domain_code, node_id, word_class, syntactic_role, "
    "sub_type, state, frame, subject_ref, referent"
)
MORPH_PLACEHOLDERS = ",".join("?" * 20)


def ingest_macula_greek(conn: sqlite3.Connection) -> None:
    tsv_path = OPEN_DATA / "macula-greek" / "SBLGNT" / "tsv" / "macula-greek-SBLGNT.tsv"
    commit = submodule_commit("macula-greek")
    work_id = "macula-greek-sblgnt"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, "SBLGNT", "MACULA Greek Linguistic Datasets (SBLGNT)", "grc", "macula-greek",
         "https://github.com/ding0t/macula-greek", commit, TODAY, "CC BY 4.0", "open",
         "MACULA Greek Linguistic Datasets © Biblica, Inc.",
         "Louw-Nida domain data (domain/ln columns) is UBS MARBLE project data 'used with permission' "
         "to Clear-Bible specifically per their LICENSE.md -- not itself a separate blanket CC grant, "
         "cite carefully. strongs_id is occasionally a '+'-joined compound (one word, multiple Strong's "
         "numbers) -- lookups on a single number need to account for that, not just '='."),
    )

    morph_rows = []
    last_key, word_pos = None, 0
    with open(tsv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            verse_ref, _ = row["ref"].split("!")
            book_usfm, cv = verse_ref.split(" ")
            chapter, verse = cv.split(":")
            book = MACULA_USFM_TO_OSIS[book_usfm]
            key = (book, chapter, verse)
            word_pos = word_pos + 1 if key == last_key else 1
            last_key = key
            morph_rows.append((
                work_id, book, int(chapter), int(verse), word_pos,
                row["text"] or None, row["strong"] or None, row["morph"] or None, None,
                row["lemma"] or None, row["gloss"] or None, row["ln"] or row["domain"] or None,
                macula_node_id(row["xml:id"]), row["class"] or None, row["role"] or None,
                row["type"] or None, None, row["frame"] or None,
                macula_node_refs(row["subjref"]), macula_node_refs(row["referent"]),
            ))

    conn.executemany(
        f"INSERT INTO morphology ({MORPH_COLUMNS}) VALUES ({MORPH_PLACEHOLDERS})", morph_rows,
    )
    conn.commit()
    print(f"macula-greek: {len(morph_rows)} morphology rows")


def ingest_macula_hebrew(conn: sqlite3.Connection) -> None:
    tsv_path = OPEN_DATA / "macula-hebrew" / "WLC" / "tsv" / "macula-hebrew.tsv"
    commit = submodule_commit("macula-hebrew")
    work_id = "macula-hebrew-wlc"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, "WLC", "MACULA Hebrew Linguistic Datasets (WLC)", "heb", "macula-hebrew",
         "https://github.com/ding0t/macula-hebrew", commit, TODAY, "CC BY 4.0", "open",
         "MACULA Hebrew Linguistic Datasets © Biblica, Inc.",
         "domain_code is the `lexdomain` column (falling back to `contextualdomain`), from the Semantic "
         "Dictionary of Biblical Hebrew (SDBH). The raw TSV also carries `coredomain` and a separate "
         "`sdbh` sense-ID column, neither loaded here. Hebrew words are frequently split into multiple "
         "morpheme rows sharing one surface word (e.g. a prefixed preposition gets its own row before "
         "the noun it attaches to) -- word_position counts rows, not surface words. Spot-checked (Ps "
         "23:1): on some pronominal-suffix splits the `gloss` column is misassigned across the two "
         "morpheme rows even though `lemma`/`strong` are correct on each (verified against our own "
         "Strong's dictionary) -- e.g. the row for רֹעִי glossed 'shepherd' correctly carries strong "
         "H7473, but the gloss text itself sits on the wrong row of the pair. Not observed on simple "
         "article/preposition splits (spot-checked Gen 1:5) -- looks isolated to certain suffix "
         "constructions, not systemic, but don't trust `gloss` blindly on split rows without a check."),
    )

    morph_rows = []
    last_key, word_pos = None, 0
    with open(tsv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            verse_ref, _ = row["ref"].split("!")
            book_usfm, cv = verse_ref.split(" ")
            chapter, verse = cv.split(":")
            book = MACULA_USFM_TO_OSIS[book_usfm]
            key = (book, chapter, verse)
            word_pos = word_pos + 1 if key == last_key else 1
            last_key = key
            morph_rows.append((
                work_id, book, int(chapter), int(verse), word_pos,
                row["text"] or None, row["strongnumberx"] or None, row["morph"] or None, None,
                row["lemma"] or None, row["gloss"] or None, row["lexdomain"] or row["contextualdomain"] or None,
                macula_node_id(row["xml:id"]), row["class"] or None, None,
                row["type"] or None, row["state"] or None, row["frame"] or None,
                macula_node_refs(row["subjref"]), macula_node_refs(row["participantref"]),
            ))

    conn.executemany(
        f"INSERT INTO morphology ({MORPH_COLUMNS}) VALUES ({MORPH_PLACEHOLDERS})", morph_rows,
    )
    conn.commit()
    print(f"macula-hebrew: {len(morph_rows)} morphology rows")


def ingest_hebrew_literary_units(conn: sqlite3.Connection) -> None:
    """The paragraph breaks in the Westminster Leningrad text itself. Psalms and Obadiah carry none, so
    they get no rows: one unit the length of the Psalter would read as a finding."""
    ns = "{http://www.bibletechnologies.net/2003/OSIS/namespace}"
    rows = []
    for path in sorted((OPEN_DATA / "morphhb" / "wlc").glob("*.xml")):
        verses = []  # (chapter, verse, [(break, falls mid-verse)])
        for verse in ElementTree.parse(path).getroot().iter(f"{ns}verse"):
            _, chapter, number = verse.get("osisID").split(".")
            parts = [{"x-pe": "major", "x-samekh": "minor"}.get(part.get("type")) or part.tag for part in verse]
            breaks = [(part, f"{ns}w" in parts[i:]) for i, part in enumerate(parts) if part in ("major", "minor")]
            verses.append((int(chapter), int(number), breaks))
        if not any(breaks for *_, breaks in verses):
            continue
        for unit_type, closing in (("paragraph", ("major", "minor")), ("section", ("major",))):
            start = None
            for chapter, number, breaks in verses:
                start = start or (chapter, number)
                for mark, mid_verse in breaks:
                    if mark in closing:
                        rows.append(("morphhb-wlc", path.stem, unit_type, *start, chapter, number, mark, int(mid_verse)))
                        start = (chapter, number) if mid_verse else None
            if start:
                rows.append(("morphhb-wlc", path.stem, unit_type, *start, *verses[-1][:2], "end of book", 0))
    conn.executemany("INSERT INTO literary_units (work_id, book, unit_type, chapter, verse, end_chapter, end_verse, "
                     "closes_with, ends_mid_verse) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    print(f"literary_units: {len(rows)} Hebrew paragraphs and sections")


# BibleOrgSys's getVerseText documents that it "uses uncommon Unicode symbols to represent
# various formatted styles", and there is no flag to suppress them: cleanText already drops the
# notes but keeps these. Left in, they reached 47% of WEB verses and 24% of the Brenton LXX --
# "|A Psalm by David.|(1)Yahweh is my shepherd" -- polluting anything that quotes or tokenizes the
# text. Replaced with a space rather than deleted, since they sit between words.
# Deliberately NOT stripped: middle dot (Greek ano teleia, real punctuation) and Hebrew sof pasuq.
_BOS_STYLE_MARKERS = re.compile(r"[\u00b6\u00a6\u00a7\u2080-\u2089]+")


def _strip_bos_style_markers(text: str) -> str:
    return re.sub(r"\s+", " ", _BOS_STYLE_MARKERS.sub(" ", text)).strip()


def ingest_ebible(
    conn: sqlite3.Connection, ebible_id: str, translation_code: str, title: str, language: str,
    license_str: str = "Public Domain", license_tier: str = "open",
) -> None:
    """Fetches a USFM translation from eBible.org into a gitignored build cache and ingests it.

    eBible.org is a plain file host, not a git repo -- there's nothing to fork/submodule the way
    every other source in this file works. Rather than vendoring raw USFM into this repo (one
    translation per source would sprawl fast -- WEB today, several Greek/Hebrew texts are candidates
    next), the zip is fetched on demand into CACHE_DIR and re-ingested on every build. Re-run this
    function (or just build.py) to pick up any upstream edition update; nothing here is pinned.
    """
    from BibleOrgSys import BibleOrgSysGlobals
    from BibleOrgSys.Formats.USFMBible import USFMBible
    from BibleOrgSys.Reference.VerseReferences import SimpleVerseKey

    BibleOrgSysGlobals.preloadCommonData()

    usfm_dir = CACHE_DIR / ebible_id
    if not any(usfm_dir.glob("*.usfm")):
        usfm_dir.mkdir(parents=True, exist_ok=True)
        zip_path = usfm_dir / f"{ebible_id}_usfm.zip"
        request = urllib.request.Request(
            f"https://eBible.org/Scriptures/{ebible_id}_usfm.zip",
            headers={"User-Agent": "Mozilla/5.0 (compatible; bible_studies build script)"},
        )
        with urllib.request.urlopen(request) as response, open(zip_path, "wb") as f:
            f.write(response.read())
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(usfm_dir)
        # This edition tags words with USFM 3.0 word-level attributes (\w word|strong="G1234"\w*),
        # and NT books additionally double-tag some words with a non-standard \ww run carrying
        # the same attribute. The installed BibleOrgSys doesn't strip either correctly here (it
        # handles OT \w|attr fine but not NT), leaking "word|strong=\"G1234\"" into verse text.
        # We already get precise Strong's tagging from macula-greek/macula-hebrew/sblgnt, so this
        # is pure redundancy -- strip the \ww run entirely, then strip any surviving |attribute.
        for usfm_file in usfm_dir.glob("*.usfm"):
            text = usfm_file.read_text(encoding="utf-8")
            cleaned = re.sub(r"\\ww\s.*?\\ww\*", "", text, flags=re.DOTALL)
            cleaned = re.sub(r"\|[^\\]*", "", cleaned)
            if cleaned != text:
                usfm_file.write_text(cleaned, encoding="utf-8")

    edition_date = None
    id_lines = (usfm_dir.glob("*GEN*.usfm") if ebible_id.startswith("eng") else usfm_dir.glob("*.usfm"))
    for usfm_file in id_lines:
        match = re.search(r"^\\id\s+\S+.*?(\d{4}-\d{2}-\d{2})", usfm_file.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            edition_date = match.group(1)
        break

    work_id = f"ebible-{ebible_id}"
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, translation_code, title, language, "ebible.org",
         f"https://ebible.org/find/show.php?id={ebible_id}", edition_date, TODAY,
         license_str, license_tier, "eBible.org",
         f"Not a submodule -- fetched from https://eBible.org/Scriptures/{ebible_id}_usfm.zip into "
         "references/build/cache/ (gitignored) and re-ingested on every build, not pinned to a "
         "specific upstream git revision (eBible.org isn't git-hosted). source_commit above holds the "
         "USFM edition date self-reported in the \\id line, the closest thing to a version marker this "
         "source has. Confirm license per-id before adding another eBible.org source -- not all listed "
         "translations are public domain. LXX/deuterocanonical editions may use different "
         "chapter/verse numbering than the Masoretic/English versification in some books (Psalms, "
         "Daniel, Esther) -- don't assume (book,chapter,verse) lines up 1:1 against other works "
         "without checking for that specific book."),
    )

    bible = USFMBible(str(usfm_dir))
    bible.load()

    # The Brenton LXX follows the Greek canon's own shape, which hides three protocanonical books
    # from a plain USFM-code lookup. Daniel ships as Greek Daniel (BibleOrgSys code DNG) rather
    # than DAN -- that's Theodotion, the form the New Testament generally quotes -- Esther ships as
    # Greek Esther (ESG), and Nehemiah has no file of its own at all, being the back half of
    # 2 Esdras inside EZR at chapters 11-23. All three were being dropped as "deuterocanonical",
    # which is what made this edition look as though it lacked them.
    #
    # Greek Esther costs nothing to align, because its six additions are carried on *lettered*
    # sub-verses (1:1b-1s, 3:13a-g, 4:17a-x, 5:1a-2b, 8:12a-u, 10:3a-k) exactly so the numeric
    # verses keep the Masoretic numbering. The verse loop below is integer-only, so the additions
    # are skipped and what lands is the shared narrative -- eight of its ten chapters then match
    # the WLC verse-for-verse. Storing the additions would need a schema change (verses.verse is
    # INTEGER); see references/README.md before making one.
    #
    # The one place that costs something is Esther 1:1. Addition A's opening carries a plain
    # numeric 1 (the rest of it is 1b-1r), so it would land on Esth 1:1 and collide there with
    # every other work, where that address is "in the days of Ahasuerus". The Greek of the
    # Masoretic 1:1 is on the lettered 1:1s, which the integer loop can't reach. Dropping the
    # collision just finishes the exclusion of Addition A that skipping the lettered verses
    # already starts: LXX Esther then begins at 1:2, and nothing is filed under a reference that
    # means something else.
    #
    # The fourteen books outside the Hebrew canon (Tobit, Sirach, the Maccabees, ...) were once
    # skipped as out of scope, which left the Septuagint's text short of what lxx-lemmas already
    # covered. They map through DEUTEROCANON_BOS_TO_OSIS. Brenton prints some of their verses on
    # lettered sub-verses too (Tobit 4:7a-7l, fourteen in Sirach, three in 4 Maccabees), and
    # BibleOrgSys folds those into the numbered verse, so Tobit 4:7 carries what other editions
    # number 4:7-18 and 4:8-18 are empty. The text is all present, just under fewer addresses.
    lxx_aliases = ({"DNG": "Dan", "ESG": "Esth"} | DEUTEROCANON_BOS_TO_OSIS
                   if ebible_id == "grcbrent" else {})
    skip_esther_addition_a = ebible_id == "grcbrent"
    split_2_esdras = ebible_id == "grcbrent"

    verse_rows = []
    for bos_code in bible.getBookList():
        usfm_code = BOS_CODE_TO_USFM.get(bos_code, bos_code)
        osis_book = MACULA_USFM_TO_OSIS.get(usfm_code) or lxx_aliases.get(usfm_code)
        if osis_book is None:
            continue  # front matter and glossary
        book_obj = bible.books[bos_code]
        for c in range(1, book_obj.getNumChapters() + 1):
            for v in range(1, book_obj.getNumVerses(c) + 1):
                try:
                    verse_text = bible.getVerseText(SimpleVerseKey(bos_code, c, v))
                except KeyError:
                    continue  # versification gaps -- expected for LXX/deuterocanonical editions
                if not verse_text:
                    continue
                verse_text = _strip_bos_style_markers(verse_text)
                if not verse_text:
                    continue
                book, chapter = osis_book, c
                if split_2_esdras and osis_book == "Ezra" and c > 10:
                    book, chapter = "Neh", c - 10
                if skip_esther_addition_a and book == "Esth" and (chapter, v) == (1, 1):
                    continue
                verse_rows.append((work_id, book, chapter, v, verse_text))

    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows,
    )
    conn.commit()
    print(f"ebible-{ebible_id}: {len(verse_rows)} verses")


def set_versification(conn: sqlite3.Connection) -> None:
    """Stamp each work with the scheme its (book, chapter, verse) references belong to.

    Done as one pass at the end rather than threaded through eight separate works INSERTs, so the
    classification lives in one readable place -- versification.scheme_for_work -- instead of
    being scattered across every ingest function.
    """
    rows = conn.execute("SELECT work_id FROM works").fetchall()
    conn.executemany(
        "UPDATE works SET versification=? WHERE work_id=?",
        [(scheme_for_work(work_id), work_id) for (work_id,) in rows],
    )
    conn.commit()
    counts = dict(conn.execute("SELECT versification, COUNT(*) FROM works GROUP BY versification"))
    print(f"versification: {counts}")



# Abegg's book codes are OSIS apart from these two, which between them carry a third of the
# biblical words in the corpus. Anything else that isn't already an OSIS code is a scroll
# designation used where the editors could not assign a canonical book -- unidentified fragments,
# skipped rather than guessed at.
DSS_BOOK_ALIASES = {"Is": "Isa", "Ex": "Exod"}


def ingest_dss(conn: sqlite3.Connection) -> None:
    """Biblical Dead Sea Scrolls from ETCBC's Text-Fabric edition of Martin Abegg's data.

    One work per scroll, because a scroll IS a witness: Isaiah 53:5 is attested by both 1Qisaa and
    1Q8 and they do not read alike (1Qisaa's fuller orthography has WHW>H where 1Q8 has WHW>), so
    collapsing them would destroy the only thing this corpus is for. 265 scrolls carry biblical
    references, giving ~13.4k scroll/book/chapter/verse rows.

    verses.text keeps the `full` transcription, brackets and all, because 31.8% of the biblical
    words carry an editorial mark -- [ ] for reconstruction, # and ? for damaged or uncertain
    letters. A scroll reading that differs from the Masoretic while sitting inside brackets is an
    editor's reconstruction, not manuscript evidence, and stripping that distinction would make
    the corpus quietly misleading for exactly the textual-critical work it exists to support.
    morphology.surface_form carries the clean `glyph` form for tokenizing and lemma queries.

    Licensed CC BY-NC 4.0 (stated in the data's own feature metadata, not just the repo README),
    so every row lands in the restricted-nc tier -- cite it, don't reproduce it wholesale.
    """
    from tf.fabric import Fabric

    tf_dir = RESTRICTED_DATA / "dss" / "tf" / "2.0"
    if not tf_dir.is_dir():
        print("dss: submodule not checked out, skipping")
        return
    commit = submodule_commit_at("references/restricted-data/dss")
    api = Fabric(locations=str(tf_dir), silent="deep").loadAll(silent="deep")
    F, L = api.F, api.L

    osis_codes = set(NUM_TO_OSIS.values())
    grouped: dict[tuple[str, str, int, int], list[int]] = {}
    for w in F.otype.s("word"):
        book, chapter, verse = F.book.v(w), F.chapter.v(w), F.verse.v(w)
        if not (book and chapter and verse):
            continue
        book = DSS_BOOK_ALIASES.get(book, book)
        if book not in osis_codes:
            continue  # a scroll designation, not a canonical book
        scroll_nodes = L.u(w, otype="scroll")
        if not scroll_nodes:
            continue
        try:
            key = (F.scroll.v(scroll_nodes[0]), book, int(chapter), int(verse))
        except ValueError:
            continue  # a non-numeric chapter/verse label
        grouped.setdefault(key, []).append(w)

    scrolls = sorted({k[0] for k in grouped})
    conn.executemany(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        [(f"dss-{s}", s, f"Dead Sea Scrolls: {s}", "hbo", "dss",
          "https://github.com/ding0t/dss", commit, TODAY,
          "Creative Commons: BY-NC 4.0", "restricted-nc",
          "Martin G. Abegg Jr., James E. Bowley and Edward M. Cook; Text-Fabric conversion by "
          "Jarod Jacobs, Martijn Naaijer and Dirk Roorda",
          "One work per scroll -- each is a separate manuscript witness and they disagree. Verse "
          "text is the `full` transcription including editorial marks: [ ] reconstruction, # and ? "
          "damaged or uncertain. Check those before resting an argument on a variant reading.")
         for s in scrolls],
    )

    verse_rows, morph_rows = [], []
    for (scroll, book, chapter, verse), words in grouped.items():
        work_id = f"dss-{scroll}"
        text = "".join((F.full.v(w) or "") + (F.after.v(w) or "") for w in words).strip()
        if text:
            verse_rows.append((work_id, book, chapter, verse, text))
        for position, w in enumerate(words, start=1):
            # rec/unc sit on SIGN nodes, one level below the word -- a word is only evidence when
            # none of its letters is a modern editor's reconstruction or a doubtful reading
            extant = 0 if any(F.rec.v(s) or F.unc.v(s) for s in L.d(w, otype="sign")) else 1
            morph_rows.append((work_id, book, chapter, verse, position,
                               F.glyph.v(w), F.lex.v(w), F.sp.v(w), extant))

    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows)
    conn.executemany(
        "INSERT INTO morphology (work_id, book, chapter, verse, word_position, surface_form, "
        "lemma, word_class, extant) VALUES (?,?,?,?,?,?,?,?,?)", morph_rows)
    conn.commit()
    whole = sum(1 for r in morph_rows if r[8])
    print(f"dss: {len(scrolls)} scrolls, {len(verse_rows)} verses, {len(morph_rows)} words, "
          f"{whole} fully extant ({100*whole//len(morph_rows)}%)")
    _ingest_dss_lines(conn, api)


def _ingest_dss_lines(conn: sqlite3.Connection, api) -> None:
    """Every line of every scroll into dss_lines, the sectarian texts included.

    ingest_dss keeps only words with a Bible reference, which leaves out exactly the scrolls that
    say how Scripture was read before Christ: 4Q174 reads 2 Samuel 7 and Amos 9:11 of 'the Branch of
    David', 4Q175 strings Deuteronomy 18 and Numbers 24 together, 1QS ix 11 waits for 'the
    Messiahs of Aaron and Israel'. Same corpus, same licence, so it is loaded from the same
    Text-Fabric api rather than a second time.
    """
    F, L = api.F, api.L
    rows, seqs = [], collections.Counter()
    # A siglum can label more than one scroll node (a scroll's biblical and non-biblical parts), so
    # line order is counted per siglum.
    for scroll_node in F.otype.s("scroll"):
        scroll = F.scroll.v(scroll_node)
        for fragment_node in L.d(scroll_node, otype="fragment"):
            fragment = F.fragment.v(fragment_node) or ""
            for line_node in L.d(fragment_node, otype="line"):
                words = L.d(line_node, otype="word")
                if not words:
                    continue
                text = "".join((F.full.v(w) or "") + (F.after.v(w) or "") for w in words).strip()
                glyph = " ".join(g for g in ((F.glyph.v(w) or "").replace("׳", "") for w in words) if g)
                extant = sum(1 for w in words
                             if not any(F.rec.v(s) or F.unc.v(s) for s in L.d(w, otype="sign")))
                seqs[scroll] += 1
                rows.append((scroll, fragment, str(F.line.v(line_node) or ""), seqs[scroll], text, glyph,
                             len(words), extant, 1 if F.biblical.v(words[0]) else 0))
    conn.executemany(
        "INSERT INTO dss_lines (scroll, fragment, line, seq, text, glyph, words, extant_words, "
        "biblical) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    sectarian = sum(1 for r in rows if not r[8])
    print(f"dss lines: {len(rows)} lines, {sectarian} non-biblical")


_SEFARIA_BOOKS = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus", "Num": "Numbers", "Deut": "Deuteronomy",
    "Josh": "Joshua", "Judg": "Judges", "1Sam": "I Samuel", "2Sam": "II Samuel", "1Kgs": "I Kings",
    "2Kgs": "II Kings", "Isa": "Isaiah", "Jer": "Jeremiah", "Ezek": "Ezekiel", "Hos": "Hosea",
    "Joel": "Joel", "Amos": "Amos", "Obad": "Obadiah", "Jonah": "Jonah", "Mic": "Micah",
    "Nah": "Nahum", "Hab": "Habakkuk", "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah",
    "Mal": "Malachi", "Ps": "Psalms", "Job": "Job", "Prov": "Proverbs", "Song": "Song of Songs",
    "Ruth": "Ruth", "Lam": "Lamentations", "Eccl": "Ecclesiastes", "Esth": "Esther",
    "1Chr": "I Chronicles", "2Chr": "II Chronicles",
}
_TORAH = ("Gen", "Exod", "Lev", "Num", "Deut")
_PROPHETS = ("Josh", "Judg", "1Sam", "2Sam", "1Kgs", "2Kgs", "Isa", "Jer", "Ezek", "Hos", "Joel",
             "Amos", "Obad", "Jonah", "Mic", "Nah", "Hab", "Zeph", "Hag", "Zech", "Mal")
_WRITINGS = ("Ps", "Job", "Prov", "Song", "Ruth", "Lam", "Eccl", "Esth")
_TG = "Tanakh/Targum"
_ETHERIDGE_PJ = "The Targum of Jonathan ben Uzziel, trans. J. W. Etheridge, London, 1862"
_SEFARIA_CC0 = "Sefaria Community Translation"


def _targum_files(work_id: str) -> list[tuple[str, str, str, str, str | None]]:
    """(osis book, category, title, language, version file) for each book of a Targum work.

    One work per Targum, because they are not one text and they are not one date: Onkelos is the
    official Babylonian Targum of the Torah, Pseudo-Jonathan a later Palestinian one that names
    Muhammad's wife and daughter (Genesis 21:21), and the Targum of the Writings was made book by
    book. A file the export lacks for a book is skipped when fetched, not invented.
    """
    if work_id == "targum-onkelos":
        # The export's other full edition, Torat Emet, was relabelled non-commercial in 2026.
        taj = "Targum Onkelos, vocalized according to the Yemenite Taj"
        return [(b, f"{_TG}/Onkelos/Torah", f"Onkelos {_SEFARIA_BOOKS[b]}", "Hebrew",
                 taj + (" " if b == "Gen" else "")) for b in _TORAH]  # Genesis is filed with a trailing space
    if work_id == "targum-pseudo-jonathan":
        return [(b, f"{_TG}/Targum Jonathan/Torah", f"Targum Jonathan on {_SEFARIA_BOOKS[b]}", "Hebrew",
                 f"Targum Jonathan on {_SEFARIA_BOOKS[b]}") for b in _TORAH]
    if work_id == "targum-pseudo-jonathan-en":
        return [(b, f"{_TG}/Targum Jonathan/Torah", f"Targum Jonathan on {_SEFARIA_BOOKS[b]}", "English",
                 _ETHERIDGE_PJ) for b in _TORAH]
    if work_id == "targum-fragment":
        return [(None, f"{_TG}/Targum Jerusalem", "Targum Jerusalem", "Hebrew", "Targum Jerusalem on Torah")]
    if work_id == "targum-fragment-en":
        return [(None, f"{_TG}/Targum Jerusalem", "Targum Jerusalem", "English",
                 "Targum Jerusalem, trans. J. W. Etheridge, London, 1862")]
    if work_id == "targum-jonathan":
        return [(b, f"{_TG}/Targum Jonathan/Prophets", f"Targum Jonathan on {_SEFARIA_BOOKS[b]}", "Hebrew",
                 "Mikraot Gedolot") for b in _PROPHETS]
    if work_id == "targum-jonathan-en":
        files = [("Isa", f"{_TG}/Targum Jonathan/Prophets", "Targum Jonathan on Isaiah", "English",
                  "London Chaldee Paraphrase, 1871")]
        return files + [(b, f"{_TG}/Targum Jonathan/Prophets", f"Targum Jonathan on {_SEFARIA_BOOKS[b]}",
                         "English", _SEFARIA_CC0) for b in _PROPHETS if b != "Isa"]
    if work_id == "targum-writings":
        files = [(b, f"{_TG}/Aramaic Targum/Writings", f"Aramaic Targum to {_SEFARIA_BOOKS[b]}", "Hebrew",
                  "Mikraot Gedolot") for b in _WRITINGS]
        return files + [(b, f"{_TG}/Targum Jerusalem", f"Targum of {_SEFARIA_BOOKS[b]}", "Hebrew",
                         "Wikisource Aramaic Targum to Chronicles") for b in ("1Chr", "2Chr")]
    if work_id == "targum-writings-en":
        files = [(b, f"{_TG}/Aramaic Targum/Writings", f"Aramaic Targum to {_SEFARIA_BOOKS[b]}", "English",
                  _SEFARIA_CC0) for b in _WRITINGS]
        return files + [("1Chr", f"{_TG}/Targum Jerusalem", "Targum of I Chronicles", "English", _SEFARIA_CC0)]
    raise ValueError(work_id)


# work_id -> (code, title, language, attribution). Every one is in masoretic versification
# (versification.scheme_for_work): Sefaria aligns each Targum, and each translation of one, to the
# Hebrew verse it renders -- Targum Psalm 22 has the Hebrew's 32 verses, Micah's Bethlehem verse is 5:1.
TARGUM_WORKS = {
    "targum-onkelos": ("Tg-Onkelos", "Targum Onkelos (Aramaic), vocalized by the Yemenite Taj", "arc",
                       "Hebrew Wikisource, by way of Sefaria"),
    "targum-pseudo-jonathan": ("Tg-PsJ", "Targum Pseudo-Jonathan on the Torah (Aramaic)", "arc",
                               "Sefaria ('Targum Jonathan on Genesis' and so on)"),
    "targum-pseudo-jonathan-en": ("Tg-PsJ-Etheridge", "Targum Pseudo-Jonathan, trans. J. W. Etheridge (1862)",
                                  "en", "J. W. Etheridge, The Targums of Onkelos and Jonathan ben Uzziel on the "
                                  "Pentateuch (London, 1862-65), via Sefaria"),
    "targum-fragment": ("Tg-Frag", "Fragment (Jerusalem) Targum on the Torah (Aramaic)", "arc",
                        "Sefaria ('Targum Jerusalem')"),
    "targum-fragment-en": ("Tg-Frag-Etheridge", "Fragment (Jerusalem) Targum, trans. J. W. Etheridge (1862)",
                           "en", "J. W. Etheridge (London, 1862-65), via Sefaria"),
    "targum-jonathan": ("Tg-Jon", "Targum Jonathan on the Prophets (Aramaic)", "arc",
                        "Sefaria, Mikraot Gedolot"),
    "targum-jonathan-en": ("Tg-Jon-en", "Targum Jonathan on the Prophets in English (Pauli 1871 for Isaiah; "
                           "Sefaria Community Translation, CC0, elsewhere)", "en",
                           "C. W. H. Pauli, The Chaldee Paraphrase on the Prophet Isaiah (London, 1871); "
                           "Sefaria Community Translation"),
    "targum-writings": ("Tg-Writ", "Targum of the Writings (Aramaic): Psalms, Job, Proverbs, the Megillot, "
                        "Chronicles", "arc", "Sefaria, Mikraot Gedolot; Chronicles from Wikisource"),
    "targum-writings-en": ("Tg-Writ-en", "Targum of the Writings in English (Sefaria Community Translation, CC0)",
                           "en", "Sefaria Community Translation"),
}
_OPEN_SEFARIA_LICENCES = {"Public Domain": "open", "CC0": "open", "CC-BY-SA": "open"}
_FOOTNOTE = re.compile(r'<sup class="footnote-marker">.*?</sup>\s*<i class="footnote">.*?</i>', re.S)
_TAG = re.compile(r"<[^>]+>")


def _targum_clean(raw: str) -> str:
    return html.unescape(_TAG.sub("", _FOOTNOTE.sub("", raw))).replace("\xa0", " ").strip()


def ingest_targums(conn: sqlite3.Connection) -> None:
    """The Aramaic Targums and the open English translations of them, from Sefaria's export.

    A Targum is the synagogue's Aramaic rendering, and where it adds 'the Messiah' to a verse --
    'Behold, my servant the Messiah shall prosper' (Isaiah 52:13) -- it is a Jewish witness to a
    messianic reading made with no interest in supporting the church's. Every Targum is later than
    the New Testament in its written form, so it dates a reading's reception, never its origin
    before Christ; the dates and the case for older roots are in sources.toml [profiles.targums].

    Fail-closed on licence: a file is taken only when its own `license` field is Public Domain, CC0
    or CC BY-SA. That leaves out Cook's Psalms Targum and the Brill Targum of Samuel (unknown, CC BY-NC)
    and Neofiti (unknown) -- read those on sefaria.org. Each work's source_commit hashes the files
    it was built from, as _berean_file does, because the export bucket is not pinned.
    """
    import hashlib
    import sefaria

    verse_rows, works = [], []
    for work_id, (code, title, language, attribution) in TARGUM_WORKS.items():
        digest, licences, count = hashlib.sha256(), set(), 0
        for book, category, sefaria_title, sefaria_language, version in _targum_files(work_id):
            try:
                path = sefaria.fetch_path(category, sefaria_title, sefaria_language, version)
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    continue  # no such version of this book in the export
                raise
            data = json.loads(path.read_text(encoding="utf-8"))
            licence = data.get("license") or "unknown"
            if licence not in _OPEN_SEFARIA_LICENCES:
                print(f"{work_id}: {sefaria_title} ({version}) is {licence!r}, skipped")
                continue
            digest.update(path.read_bytes())
            licences.add(licence)
            text = data["text"]
            books = ({code: text[name] for code, name in _SEFARIA_BOOKS.items() if name in text}
                     if isinstance(text, dict) else {book: text})
            for osis, chapters in books.items():
                for c, verses in enumerate(chapters, start=1):
                    for v, raw in enumerate(verses or [], start=1):
                        if isinstance(raw, list):
                            raw = " ".join(x for x in raw if isinstance(x, str))
                        clean = _targum_clean(raw) if raw else ""
                        if clean:
                            verse_rows.append((work_id, osis, c, v, clean))
                            count += 1
        if not count:
            print(f"{work_id}: no open files, skipped")
            continue
        works.append((work_id, code, title, language, "sefaria-export",
                      "https://github.com/Sefaria/Sefaria-Export", "sha256:" + digest.hexdigest(), TODAY,
                      " + ".join(sorted(licences)), "open", attribution,
                      "Masoretic verse numbering. A Targum dates a reading's reception, not its origin: "
                      "see sources.toml [profiles.targums] for each one's date."))
        print(f"{work_id}: {count} verses")
    conn.executemany(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", works)
    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows)
    conn.commit()



def chapter_lengths(conn: sqlite3.Connection, work_id: str, book: str, chapter: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM verses WHERE work_id=? AND book=? AND chapter=?",
                        (work_id, book, chapter)).fetchone()[0]



# The Open Scriptures lemma files use their own book codes, and split Daniel, Susanna and Bel into
# the Old Greek and Theodotion. Theodotion's is the form the church received and the one Brenton
# carries (his Susanna has its 64 verses, his Bel its 42), so it takes the plain code and lines up
# with ebible-grcbrent; the Old Greek keeps its suffix. Tobit is left split: Brenton's chapters
# match neither TobBA nor TobS throughout.
LXX_LEMMA_BOOKS = {"DanTh": "Dan", "SusTh": "Sus", "BelTh": "Bel"}


# Swete's capitals were digitised with Latin look-alikes in places ("AΣΩΜΕΝ", "ΕBOΗΣA"). Only
# letters inside a word that already holds Greek are swapped, so a Latin word is never touched.
_LATIN_TO_GREEK_CAPS = str.maketrans("ABEHIKMNOPTXYZ", "ΑΒΕΗΙΚΜΝΟΡΤΧΥΖ")
_GREEK_LETTER = re.compile(r"[Ͱ-Ͽἀ-῿]")


def _swete_word(word: str) -> str:
    return word.translate(_LATIN_TO_GREEK_CAPS) if _GREEK_LETTER.search(word) else word


# Ode 10's title is labelled 51 although Ode 9 ends at Daniel 3:45, so the stale-label rule in
# ingest_swete cannot see it; it is the only title in these files that needs naming.
SWETE_TITLE_RUNS = {("Odes", "10")}

# (file in lxx-swete/data, OSIS book, chapters to take or None for all). Only what Brenton lacks.
SWETE_TEXTS = [
    ("28.Odae.txt", "Odes", None),
    ("35.Psalmi_Salomonis.txt", "PsSol", None),
    ("27.Psalmi.txt", "Ps", {"151"}),
]


def ingest_swete(conn: sqlite3.Connection) -> None:
    """The Odes, the Psalms of Solomon and Psalm 151 from Swete's Septuagint (1887-94).

    Brenton's edition, which supplies every other Septuagint verse here, has none of the three.
    The First1KGreek digitisation of Swete (CC BY-SA 4.0, via the lxx-swete fork) has all of them,
    as one word per line under a "book.chapter.verse" label. Only these three are taken, so the
    database does not carry two competing Greek texts of every other book.

    Two quirks of the conversion are handled here, and both are visible in the raw files:
    - A chapter's superscription is labelled with the previous chapter's last verse number (Psalm
      151's title is "151.6", Psalms of Solomon 2's is "2.8"). The first run of a chapter that
      repeats the previous chapter's last label is the title, stored as verse 0, the address the
      Odes' own titles already have.
    - Swete's Odes follow Codex Alexandrinus and number each Ode by its source passage's verses
      (Ode 9 opens at Daniel 3:26, Ode 11 at Luke 1:46). Ode 4 comes in two parts, each numbered
      by its own Isaiah chapter: "iva" is the song of the vineyard (Isaiah 5:1-9) and "ivb" the
      prayer of Isaiah 26:9-20. Both cannot hold chapter 4 (verse 9 exists in each), so Ode 4 is
      the first part and "ivb" is left out; Isaiah 26:9-20 is in ebible-grcbrent. Ode 14 (the
      morning hymn) carries no verse numbers at all; after its title it is stored whole as verse 1.
    Some OCR noise is left as it stands ("ΙΙροσευχὴ" for Προσευχὴ): only Latin look-alike capitals
    are corrected, because that substitution cannot change a Greek reading.
    """
    data_dir = OPEN_DATA / "lxx-swete" / "data"
    if not data_dir.is_dir():
        print("swete-lxx: lxx-swete submodule not checked out, skipping")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("swete-lxx", "Swete-LXX", "Swete Septuagint (Greek): Odes, Psalms of Solomon, Psalm 151",
         "grc", "lxx-swete", "https://github.com/ding0t/lxx-swete",
         submodule_commit("lxx-swete"), TODAY,
         "Creative Commons: BY-SA 4.0", "open",
         "H. B. Swete, The Old Testament in Greek according to the Septuagint (1887-94); "
         "digitised by the Open Greek and Latin Project (First1KGreek)",
         "Only the three texts Brenton lacks. Titles are verse 0. Odes follow Codex Alexandrinus "
         "and Swete's numbering, verse-numbered by their source passages; Ode 4 is its first part "
         "only (Isaiah 5:1-9), its second (Isaiah 26:9-20) is omitted; Ode 14 is unnumbered and "
         "stored as verse 1."),
    )
    verse_rows = []
    for filename, book, only_chapters in SWETE_TEXTS:
        runs = []  # [(chapter_label, verse_label, [words])] in file order
        for line in (data_dir / filename).read_text(encoding="utf-8").splitlines():
            label, _, word = line.partition(" ")
            _, chapter_label, verse_label = label.split(".")
            if runs and runs[-1][:2] == (chapter_label, verse_label):
                runs[-1][2].append(_swete_word(word))
            else:
                runs.append((chapter_label, verse_label, [_swete_word(word)]))

        verses = collections.defaultdict(list)
        previous_last_label = None
        for i, (chapter_label, verse_label, words) in enumerate(runs):
            opens_chapter = i == 0 or runs[i - 1][0] != chapter_label
            closes_chapter = i == len(runs) - 1 or runs[i + 1][0] != chapter_label
            if chapter_label == "ivb":
                if closes_chapter:
                    previous_last_label = verse_label  # Ode 5's title carries this label
                continue
            chapter = 4 if chapter_label == "iva" else int(chapter_label)
            if opens_chapter and (verse_label == previous_last_label
                                  or (book, chapter_label) in SWETE_TITLE_RUNS):
                if closes_chapter:  # Ode 14: title and hymn under one stale label
                    cut = next(n for n, w in enumerate(words, 1) if w.endswith("."))
                    verses[(chapter, 0)] += words[:cut]
                    verses[(chapter, 1)] += words[cut:]
                else:
                    verses[(chapter, 0)] += words
            else:
                verses[(chapter, int(verse_label))] += words
            if closes_chapter:
                previous_last_label = verse_label

        for (chapter, verse), words in verses.items():
            if only_chapters and str(chapter) not in only_chapters:
                continue
            verse_rows.append(("swete-lxx", book, chapter, verse, " ".join(words)))

    conn.executemany(
        "INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", verse_rows,
    )
    conn.commit()
    print(f"swete-lxx: {len(verse_rows)} verses")


def ingest_lxx_lemmas(conn: sqlite3.Connection) -> None:
    """Lemmatise the Septuagint from the Open Scriptures Septuagint Project's lemma files.

    The gap this closes: we had the Septuagint's text but not its lemmas, which blocked every
    lemma-level question about the Old Testament in the language the New Testament authors read it
    in. CCAT's morphological database is restrictively licensed and is why our own GreekResources
    fork ships without it -- but these lemma files are a separate work, CC BY 4.0, carrying only a
    key and a lemma per word and none of CCAT's text. They were sitting in open-data/ unused.

    Stored as morphology rather than verses: there is no surface form here, and the word ORDER is
    CCAT/Rahlfs's, not Brenton's. Those two editions agree on word count in only 73% of verses and
    on position in 47%, so word_position indexes this source's own sequence and must not be joined
    positionally to `ebible-grcbrent`. Verse-level lemma SETS are what this is for.
    """
    lemma_dir = OPEN_DATA / "greek-resources" / "LxxLemmas"
    if not lemma_dir.is_dir():
        print("lxx-lemmas: greek-resources submodule not checked out, skipping")
        return
    conn.execute(
        "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, "
        "source_commit, ingested_at, license, license_tier, attribution, notes) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("lxx-lemmas", None, "Septuagint lemmas (Open Scriptures Septuagint Project)", "grc",
         "greek-resources", "https://github.com/ding0t/GreekResources",
         submodule_commit("greek-resources"), TODAY,
         "Creative Commons: BY 4.0", "open", "Open Scriptures Septuagint Project",
         "Lemmas only -- no surface form, no morphology code, none of CCAT's restricted text. Word "
         "order follows CCAT/Rahlfs, NOT Brenton: do not join positionally to ebible-grcbrent. "
         "Covers the deuterocanon too, so allusions to Wisdom and Sirach are visible here."),
    )
    # The same fork carries a Greek Word List indexing New Testament AND Septuagint vocabulary,
    # which covers 100% of the lemmas here and carries a Strong's number for 93% of the tokens.
    # Worth taking: the Septuagint had no Strong's tagging at all, so a concordance could not follow
    # a Greek word across the testaments -- and the Septuagint is the Old Testament as the New
    # Testament's authors read it.
    word_list = {}
    gwl_path = OPEN_DATA / "greek-resources" / "GreekWordList.js"
    if gwl_path.is_file():
        match = re.search(r"\{.*\}", gwl_path.read_text(encoding="utf-8-sig"), re.DOTALL)
        if match:
            for key, entry in json.loads(match.group(0)).items():
                normalised = quotations.normalise_greek(key)
                if normalised:
                    word_list[normalised[0]] = entry

    rows = []
    for path in sorted(lemma_dir.glob("*.js")):
        book = LXX_LEMMA_BOOKS.get(path.stem, path.stem)
        for ref, words in json.loads(path.read_text(encoding="utf-8")).items():
            parts = ref.split(".")
            if len(parts) != 3:
                continue
            try:
                chapter, verse = int(parts[1]), int(parts[2])
            except ValueError:
                continue
            for position, word in enumerate(words, start=1):
                normalised = quotations.normalise_greek(word.get("key") or "")
                if normalised:
                    entry = word_list.get(normalised[0], {})
                    strongs = entry.get("strong")
                    rows.append(("lxx-lemmas", book, chapter, verse, position, normalised[0],
                                 word.get("lemma"),
                                 str(strongs).lstrip("GH") if strongs else None,
                                 entry.get("pos")))
    conn.executemany(
        "INSERT INTO morphology (work_id, book, chapter, verse, word_position, lemma, gloss, "
        "strongs_id, word_class) VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    books = len({r[1] for r in rows})
    tagged = sum(1 for r in rows if r[7])
    print(f"lxx-lemmas: {books} books, {len(rows)} lemmatised words, "
          f"{tagged} with a Strong's number ({100*tagged//len(rows)}%)")



def derive_dss_variants(conn: sqlite3.Connection) -> None:
    """Where a scroll reads something the Masoretic does not.

    Compared at LEMMA level, and that choice is the whole difference between signal and noise. On
    surface forms 99% of comparable verses "differ" -- 1QIsaa's fuller spelling and the scrolls'
    habit of writing a prefix as its own word swamp everything. At lemma level both vanish and the
    figure falls to 28%, leaving readings: Isaiah 2:20's moles, where the scroll has one word where
    the Masoretic has two.

    Only fully-extant scroll words count. 46% of signs in this corpus are a modern editor's
    reconstruction, so a differing word that isn't extant is a hole in the leather, not a variant.
    But how much of the SURROUNDING verse survives is recorded rather than filtered on: an earlier
    cut at five surviving words discarded Deuteronomy 32:8 in 4Q37, the best-known variant here,
    where only four survive and "sons of God" is among them, whole.

    One direction only: a lemma the scroll has and the Masoretic lacks is a reading; a lemma the
    Masoretic has and the scroll lacks is almost always damage, and recording it would manufacture
    omissions out of gaps.
    """
    masoretic: dict[tuple, set[str]] = {}
    for book, chapter, verse, lemma in conn.execute(
            "SELECT book, chapter, verse, lemma FROM morphology WHERE work_id='macula-hebrew-wlc' "
            "AND lemma IS NOT NULL AND lemma != ''"):
        key = quotations.normalise_hebrew(lemma)
        if key:
            masoretic.setdefault((book, chapter, verse), set()).add(key[0])

    scrolls: dict[tuple, list[str]] = {}
    for work_id, book, chapter, verse, lemma in conn.execute(
            "SELECT work_id, book, chapter, verse, lemma FROM morphology "
            "WHERE work_id LIKE 'dss-%' AND extant = 1 AND lemma IS NOT NULL AND lemma != ''"):
        key = quotations.normalise_hebrew(lemma)
        # single-letter lemmas are the article, the conjunction and the prepositions -- artefacts of
        # how each source tokenizes a prefix, never a variant reading
        if key and len(key[0]) > 1:
            scrolls.setdefault((work_id, book, chapter, verse), []).append(key[0])

    rows = []
    for (work_id, book, chapter, verse), lemmas in sorted(scrolls.items()):
        if len(lemmas) < 2:
            continue        # nothing to compare against; see the schema note on why this is 2
        against = masoretic.get((book, chapter, verse))
        if not against:
            continue
        for lemma in sorted(set(lemmas) - against):
            rows.append((work_id, book, chapter, verse, lemma, len(lemmas)))
    conn.executemany(
        "INSERT INTO dss_variants (work_id, book, chapter, verse, lemma, extant_words) "
        "VALUES (?,?,?,?,?,?)", rows)
    conn.commit()
    verses = len({(r[1], r[2], r[3]) for r in rows})
    print(f"dss variants: {len(rows)} readings across {verses} verses, "
          f"{len({r[0] for r in rows})} scrolls")


def derive_scripture_links(conn: sqlite3.Connection) -> None:
    """Compute the three typed link classes. Runs last -- it reads `verses` for four works and
    `cross_references` for corroboration.

    Corroboration is a second opinion from a source with no connection to the method: openbible's
    cross-references are crowd-assembled and English-scheme, so where they name the same passage,
    two unrelated lines of evidence agree. Recorded per row rather than used as a filter -- a strong
    verbatim run that openbible does NOT carry is a link a cross-reference list missed, which is the
    point of deriving these at all.
    """
    fetch = "SELECT book, chapter, verse, text FROM verses WHERE work_id=? ORDER BY book, chapter, verse"
    nt_books = {r[0] for r in conn.execute(
        "SELECT DISTINCT book FROM verses WHERE work_id='sblgnt'")}
    rows: list[tuple] = []

    def english_ref(book, chapter, verse, scheme, source_work):
        aligned = versification.align(book, chapter, verse, scheme, "english")
        if aligned is None:
            return None
        # the chapter comes from the scheme, the verse has to be measured -- otherwise Hebrews
        # 10:5's source records as English Psalm 40:7 when the verse it quotes is 40:6
        # Only Psalms carry titles. align() already places every other book's verse, and measuring
        # anyway shifted LXX Micah 5:1 to English 5:3 because the chapters differ in length.
        offset = versification.superscription_offset(
            chapter_lengths(conn, source_work, book, chapter),
            chapter_lengths(conn, "ebible-eng-web", aligned[0], aligned[1])) if aligned[0] == "Ps" else 0
        shifted = aligned[2] - offset
        # A title shift that lands below verse 1 was never a title: the two chapters differ for
        # some other reason, and shifting the front is the wrong correction. Hosea is now mapped
        # explicitly above, but the guard stays -- it is what turned that bug into a visible
        # impossible reference (English Hosea 2:-1) rather than a plausible wrong one.
        if shifted < 1:
            return (aligned[0], aligned[1], aligned[2])
        return (aligned[0], aligned[1], shifted)

    def record(link_type, from_work, to_work, pair, to_scheme, strong=0, basis=None, phrases=None,
               lemma_score=None):
        fb, fc, fv = pair["from"]
        tb, tc, tv = pair["to"]
        english = english_ref(tb, tc, tv, to_scheme, to_work)
        corroborated = 0
        if english is not None:
            corroborated = 1 if conn.execute(
                # The Translation Notes stay out: they are the answer key the new rules were tested on.
                "SELECT 1 FROM cross_references WHERE work_id != 'uw-tn-quotations' "
                "AND from_book=? AND from_chapter=? AND from_verse=? "
                "AND to_book=? AND (to_chapter, to_verse_start - 2) <= (?, ?) "
                "AND (to_chapter_end, to_verse_end + 2) >= (?, ?) LIMIT 1",
                (fb, fc, fv, english[0], *english[1:], *english[1:])).fetchone() else 0
        rows.append((link_type, from_work, fb, fc, fv, to_work, tb, tc, tv, pair["shared_ngrams"],
                     pair["containment"], pair["longest_run"], pair["alignment"],
                     pair["idf_overlap"], corroborated,
                     english[1] if english else None, english[2] if english else None,
                     strong, basis, phrases, lemma_score))

    # 1. the Greek class -- the New Testament quoting the Septuagint, in one language. Against the
    # Hebrew canon's books only. With Brenton's deuterocanon indexed too, 186 new pairs appeared
    # and the strongest were shared formulas, not quotations: doxologies against 4 Maccabees
    # 18:24, "God of Abraham, Isaac and Jacob" against the Prayer of Manasseh, and 1 Esdras, which
    # repeats Chronicles and Ezra. The deuterocanon is reached by the lemma-allusion class below,
    # which is scored for exactly that kind of echo.
    lxx_rows = [r for r in conn.execute(fetch, ("ebible-grcbrent",)).fetchall()
                if r[0] not in DEUTEROCANON_OSIS]
    lxx_tokens, lxx_index = quotations.build_index(lxx_rows)
    nt_rows = conn.execute(fetch, ("sblgnt",)).fetchall()
    nt_tokens = {(b, c, v): quotations.normalise_greek(t) for b, c, v, t in nt_rows}
    greek = {(p["from"], p["to"]): p for p in quotations.find_quotations(nt_rows, lxx_tokens, lxx_index)}
    phrases = quotations.unique_phrases(nt_rows, lxx_rows)
    def cites_scripture(ref):
        b, c, v = ref
        # Revelation never cites Scripture by formula; its "it is written" is a name written in the
        # book of life (13:8; 17:8), which admitted two false links to Numbers 14:14.
        if b == "Rev":
            return False
        return bool((set(nt_tokens.get(ref, ())) | set(nt_tokens.get((b, c, v - 1), ()))) & quotations.FORMULA_FORMS)

    documents = len(lxx_tokens)
    for key in phrases:
        if key not in greek:          # a unique phrase the shared-4-gram retrieval never compared
            a, b = nt_tokens[key[0]], lxx_tokens[key[1]]
            common = quotations.ngrams(a) & quotations.ngrams(b)
            greek[key] = {"from": key[0], "to": key[1], "shared_ngrams": len(common),
                          "containment": round(len(common) / max(1, len(quotations.ngrams(a))), 4),
                          "longest_run": quotations.longest_shared_run(a, b),
                          "alignment": quotations.local_alignment(a, b),
                          "idf_overlap": round(sum(math.log(documents / len(lxx_index[g])) for g in common), 3)}
    for key in sorted(greek):
        pair, n = greek[key], phrases.get(key, 0)
        basis = [name for name, ok in (
            ("alignment", pair["alignment"] >= quotations.QUOTATION_ALIGNMENT),
            ("unique-phrases", n >= quotations.UNIQUE_PHRASES),
            ("formula+phrases", n >= quotations.FORMULA_PHRASES and cites_scripture(key[0]))) if ok]
        record("quotation-greek", "sblgnt", "ebible-grcbrent", pair, "lxx", strong=int(bool(basis)),
               basis="+".join(basis) or None, phrases=n)

    # 2. inner-biblical -- the Hebrew Old Testament quoting itself. Trigrams, because Hebrew packs
    # more into a word than Greek does; a higher shared-gram floor to compensate.
    wlc = [r for r in conn.execute(fetch, ("morphhb-wlc",)).fetchall() if r[0] not in nt_books]
    heb_tokens, heb_index = quotations.build_index(wlc, quotations.normalise_hebrew, n=3)

    def same_context(source, target):
        """A verse resembling its own neighbours is continuous prose, not a citation."""
        return source[0] == target[0] and abs(source[1] - target[1]) <= 1

    surface: dict[tuple, dict] = {}
    for pair in quotations.find_quotations(wlc, heb_tokens, heb_index, quotations.normalise_hebrew,
                                            n=3, min_shared=4, exclude=same_context):
        if pair["alignment"] < quotations.QUOTATION_ALIGNMENT:
            continue
        key = tuple(sorted([pair["from"], pair["to"]]))   # the relation is symmetric; store it once
        surface.setdefault(key, pair)

    # The same text on MACULA's lemmas: prefixes split and spelling normalised, so a vowel letter
    # no longer breaks a word. Candidates share two lemma trigrams that are not all particles.
    keyed: dict[tuple, list] = collections.defaultdict(list)
    for b, c, v, s, lemma in conn.execute(
            "SELECT book, chapter, verse, strongs_id, lemma FROM morphology WHERE work_id='macula-hebrew-wlc' "
            "ORDER BY book, chapter, verse, word_position"):
        k = (s or "").split("+")[0].strip() or (lemma or "")
        if k:
            keyed[(b, c, v)].append(k)
    df = collections.Counter(k for seq in keyed.values() for k in set(seq))
    weights = {k: math.log(len(keyed) / n) for k, n in df.items()}
    stop = {k for k, _ in collections.Counter(k for seq in keyed.values() for k in seq).most_common(40)}
    trigram_index: dict[tuple, set] = collections.defaultdict(set)
    trigrams = {}
    for ref, seq in keyed.items():
        grams = {tuple(seq[i:i + 3]) for i in range(len(seq) - 2) if not set(seq[i:i + 3]) <= stop}
        trigrams[ref] = grams
        for g in grams:
            trigram_index[g].add(ref)
    lemma_scores: dict[tuple, float] = {}
    for ref, grams in trigrams.items():
        hits: collections.Counter = collections.Counter()
        for g in grams:
            if len(trigram_index[g]) <= 60:
                for t in trigram_index[g]:
                    if t != ref:
                        hits[t] += 1
        for t, n in hits.items():
            key = tuple(sorted([ref, t]))
            if n >= 2 and key not in lemma_scores and not same_context(ref, t):
                lemma_scores[key] = quotations.weighted_alignment(keyed[ref], keyed[t], weights)

    def in_a_run(key):
        a, b = key
        return any(lemma_scores.get(tuple(sorted([(a[0], a[1], a[2] + d), (b[0], b[1], b[2] + d)])), 0)
                   >= quotations.LEMMA_RUN for d in (-1, 1))

    heb_docs = len(heb_tokens)
    for key in sorted(set(surface) | {k for k, v in lemma_scores.items() if v >= quotations.LEMMA_RUN}):
        score = lemma_scores.get(key)
        if score is None and key[0] in keyed and key[1] in keyed:
            score = quotations.weighted_alignment(keyed[key[0]], keyed[key[1]], weights)
        score = score or 0.0
        # A surface match the lemmas do not confirm is a formula ("the rest of the acts of...", "speak
        # to the people of Israel and say") -- 16% corroborated -- so the lemma rules decide.
        basis = [name for name, ok in (
            ("alignment", key in surface and (score >= quotations.LEMMA_ALIGNMENT or in_a_run(key))),
            ("lemma", score >= quotations.LEMMA_ALIGNMENT),
            ("lemma-run", quotations.LEMMA_RUN <= score < quotations.LEMMA_ALIGNMENT and in_a_run(key))) if ok]
        if not basis:
            continue
        pair = surface.get(key)
        if pair is None:
            a, b = heb_tokens.get(key[0], []), heb_tokens.get(key[1], [])
            common = quotations.ngrams(a, 3) & quotations.ngrams(b, 3)
            pair = {"from": key[0], "to": key[1], "shared_ngrams": len(common),
                    "containment": round(len(common) / max(1, len(quotations.ngrams(a, 3))), 4),
                    "longest_run": quotations.longest_shared_run(a, b),
                    "alignment": quotations.local_alignment(a, b),
                    "idf_overlap": round(sum(math.log(heb_docs / len(heb_index[g])) for g in common if g in heb_index), 3)}
        record("inner-biblical", "morphhb-wlc", "morphhb-wlc", pair, "masoretic", strong=1,
               basis="+".join(basis), lemma_score=round(score, 1))

    # 3. the Hebrew New Testament -- candidates only, see the schema comment
    hebrew_nt = [r for r in conn.execute(fetch, ("ebible-heb",)).fetchall() if r[0] in nt_books]
    for pair in quotations.find_quotations(hebrew_nt, heb_tokens, heb_index,
                                            quotations.normalise_hebrew, n=3, min_shared=3):
        if pair["alignment"] >= quotations.QUOTATION_ALIGNMENT:
            record("quotation-hebrew", "ebible-heb", "morphhb-wlc", pair, "masoretic", strong=1,
                   basis="hebrew-nt")

    # 4. rare-lemma allusion -- the Septuagint against the Greek New Testament, both lemmatised.
    # Same language and a shared lemma inventory (96% of NT tokens have a lemma the LXX also uses),
    # so this needs no bridge: where two passages share several lemmas that are rare across the
    # whole corpus, that is evidence even with no shared phrasing. It reaches what quotation
    # matching cannot -- Revelation 21:20's jewels against Ezekiel 28:13, and, because the lemma
    # files cover the deuterocanon, Paul at the Areopagus against Wisdom 13:10.
    lemma_verses: dict[tuple, set[str]] = {}
    for work, table_rows in (("lxx-lemmas", conn.execute(
            "SELECT book, chapter, verse, lemma FROM morphology WHERE work_id='lxx-lemmas'")),
            ("macula-greek-sblgnt", conn.execute(
            "SELECT book, chapter, verse, lemma FROM morphology WHERE work_id='macula-greek-sblgnt' "
            "AND lemma IS NOT NULL AND lemma != ''"))):
        for book, chapter, verse, lemma in table_rows:
            normalised = quotations.normalise_greek(lemma or "")
            if normalised:
                lemma_verses.setdefault((work, book, chapter, verse), set()).add(normalised[0])

    frequency: collections.Counter = collections.Counter()
    for lemmas in lemma_verses.values():
        frequency.update(lemmas)
    vocabulary = len(frequency)
    rare_index: dict[str, list] = {}
    for (work, book, chapter, verse), lemmas in lemma_verses.items():
        if work != "lxx-lemmas":
            continue
        for lemma in lemmas:
            if frequency[lemma] <= quotations.RARE_LEMMA_VERSES:
                rare_index.setdefault(lemma, []).append((book, chapter, verse))

    for (work, book, chapter, verse), lemmas in sorted(lemma_verses.items()):
        if work != "macula-greek-sblgnt":
            continue
        rare = {l for l in lemmas if frequency[l] <= quotations.RARE_LEMMA_VERSES}
        if len(rare) < 2:
            continue
        hits: collections.Counter = collections.Counter()
        for lemma in rare:
            for target in rare_index.get(lemma, ()):
                hits[target] += 1
        for target, count in sorted(hits.items()):
            if count < 2:
                continue
            shared = rare & lemma_verses[("lxx-lemmas", *target)]
            weight = sum(math.log(vocabulary / frequency[l]) for l in shared)
            if weight < quotations.ALLUSION_WEIGHT:
                continue
            record("allusion-lemma", "macula-greek-sblgnt", "lxx-lemmas",
                   {"from": (book, chapter, verse), "to": target, "shared_ngrams": len(shared),
                    "containment": round(len(shared) / len(rare), 4), "longest_run": 0,
                    "alignment": 0, "idf_overlap": round(weight, 3)}, "lxx", strong=1, basis="rare-lemmas")

    # 5. across the languages -- see quotations.CROSSLANG_SCORE. The lexicon is learned from the
    # Septuagint's own translation of each verse; the New Testament is then read against the Hebrew.
    def strongs_key(raw):
        m = re.match(r"(\d+)", (raw or "").split("/")[-1].strip())
        return m.group(1) if m else None
    lxx_seq: dict[tuple, list] = collections.defaultdict(list)
    # by word_ids, so a form such as ἦν or a misfiled δεῖ meets the same word in the other Testament
    greek_words = ("SELECT book, chapter, verse, ltrim(word_id, 'G') FROM word_ids WHERE work_id=? "
                   "ORDER BY book, chapter, verse, word_position")
    for b, c, v, s in conn.execute(greek_words, ("lxx-lemmas",)):
        k = strongs_key(s)
        if k and b not in DEUTEROCANON_OSIS:
            lxx_seq[(b, c, v)].append("3588" if k == "3801" else k)
    heb_seq: dict[tuple, list] = collections.defaultdict(list)
    for b, c, v, s in conn.execute("SELECT book, chapter, verse, strongs_id FROM morphology "
                                   "WHERE work_id='morphhb-wlc' ORDER BY book, chapter, verse, word_position"):
        k = strongs_key(s)
        if k:
            heb_seq[(b, c, v)].append(k)
    two_form = {"DanOG": "Dan", "JoshA": "Josh", "JoshB": "Josh", "JudgA": "Judg", "JudgB": "Judg"}
    verse_pairs = []
    for (b, c, v), greek_keys in lxx_seq.items():
        m = versification.align(two_form.get(b, b), c, v, "lxx", "masoretic")
        if m and m in heb_seq:
            verse_pairs.append((greek_keys, heb_seq[m]))
    lexicon = quotations.learn_lexicon(verse_pairs)
    heb_df = collections.Counter(k for seq in heb_seq.values() for k in set(seq))
    heb_weights = {k: math.log(len(heb_seq) / n) for k, n in heb_df.items()}
    heb_stop = {k for k, _ in collections.Counter(k for seq in heb_seq.values() for k in seq).most_common(40)}
    heb_postings: dict[str, set] = collections.defaultdict(set)
    for ref, seq in heb_seq.items():
        for k in set(seq) - heb_stop:
            heb_postings[k].add(ref)
    nt_seq: dict[tuple, list] = collections.defaultdict(list)
    for b, c, v, s in conn.execute(greek_words, ("macula-greek-sblgnt",)):
        k = strongs_key(s)
        if k:
            nt_seq[(b, c, v)].append(k)
    citing = {r for r in nt_seq if cites_scripture(r)}
    for ref in sorted(citing):
        translated = [lexicon.get(g, []) for g in nt_seq[ref]]
        keys = sorted({h for opts in translated for h in opts[:2] if h not in heb_stop and h in heb_postings})
        candidates: set = set()
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                both = heb_postings[keys[i]] & heb_postings[keys[j]]
                if len(both) <= 400:
                    candidates |= both
        scored = sorted(((quotations.crosslang_alignment(translated, heb_seq[t], heb_weights, heb_stop), t)
                         for t in candidates), reverse=True)
        if not scored:
            continue
        best, target = scored[0]
        margin = best - (scored[1][0] if len(scored) > 1 else 0)
        if best >= quotations.CROSSLANG_SCORE and margin >= quotations.CROSSLANG_MARGIN:
            record("quotation-crosslang", "sblgnt", "morphhb-wlc",
                   {"from": ref, "to": target, "shared_ngrams": 0, "containment": 0.0, "longest_run": 0,
                    "alignment": int(round(best)), "idf_overlap": 0.0},
                   "masoretic", strong=1, basis="crosslang", lemma_score=round(best, 1))

    conn.executemany(
        "INSERT INTO scripture_links (link_type, from_work, from_book, from_chapter, from_verse, "
        "to_work, to_book, to_chapter, to_verse, shared_ngrams, containment, longest_run, "
        "alignment, idf_overlap, corroborated, to_english_chapter, to_english_verse, strong, basis, "
        "unique_phrases, lemma_score) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows)
    conn.commit()
    for link_type, in conn.execute("SELECT DISTINCT link_type FROM scripture_links"):
        total, strong, agreed = conn.execute(
            "SELECT COUNT(*), SUM(strong), SUM(strong AND corroborated) FROM scripture_links "
            "WHERE link_type=?", (link_type,)).fetchone()
        print(f"links {link_type:20} {total:6} pairs, {strong or 0:5} strong ({agreed or 0} corroborated)")
        for basis, n, c in conn.execute(
                "SELECT basis, COUNT(*), SUM(corroborated) FROM scripture_links WHERE link_type=? AND strong "
                "GROUP BY basis ORDER BY COUNT(*) DESC", (link_type,)):
            print(f"      {basis:34} {n:5}  {100 * (c or 0) / n:3.0f}% corroborated")


def _plain(markup: str) -> str:
    """A dictionary article without its markup, a sense to a line."""
    text = re.sub(r"\s+", " ", markup)
    text = re.sub(r"<BR ?/?>|<br ?/?>|<sense\b", lambda m: "\n" + (m.group() if m.group() == "<sense" else ""), text)
    text = re.sub(r'<sense n="([^"]+)">', r"\1. ", text)
    text = re.sub(r"<status.*?</status>|<page [^>]*>", "", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("__", "")
    lines = (re.sub(r"\s+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def _dictionary_work(conn: sqlite3.Connection, work_id: str, title: str, language: str, submodule: str,
                     repo: str, license_str: str, attribution: str, notes: str, rows: list[tuple],
                     downloaded: tuple[str, str] | None = None) -> None:
    """`downloaded` is the address and commit of a source fetched at build time, which has no submodule."""
    url, commit = downloaded or (f"https://github.com/ding0t/{repo}", submodule_commit(submodule))
    conn.execute(
        "INSERT INTO works (work_id, title, language, source_id, source_repo_url, source_commit, ingested_at, "
        "license, license_tier, attribution, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (work_id, title, language, submodule, url, commit,
         TODAY, license_str, "open", attribution, notes))
    conn.executemany("INSERT INTO dictionary VALUES (?,?,?,?,?,?,?)", [(work_id, *row) for row in rows])
    print(f"{work_id}: {len(rows)} dictionary entries")


def step_greek_rows() -> list[list[str]]:
    """TBESG's records: number, its relation to another number, that number, word, transliteration, class,
    gloss, article."""
    path = next((OPEN_DATA / "stepbible-data" / "Lexicons").glob("TBESG*"))
    return [line.split("\t") for line in path.read_text(encoding="utf-8-sig").split("\n")
            if re.match(r"G\d{4,5}\t", line)]


def _liddell_scott() -> list[tuple]:
    """STEP's edition of Liddell-Scott-Jones, which hides each group of citations behind a label with its
    earliest date ("Refs 4th c.BC+"). The citation of that date is put back, so a use can be looked up."""
    def cited(match: re.Match) -> str:
        works, label = html.unescape(match[1]), match[2]
        kept = [name for name in ("LXX", "NT") if name in label]
        if date := re.search(r"(\d+\w\w)\S* (c\.(?:BC|AD))", label):
            when = rf"{date[1]}(?:-\d+\w\w)? {re.escape(date[2])}(?:\(\?\))?"
            # a writer's date stands before the citation, a papyrus's or inscription's after it
            first = (re.search(rf"(?<![\w-]){when}: ([^;]*?)(?=, (?:compare|etc|cf|\+|\d+\w\w)|;|$)", works)
                     or re.search(rf"(“[^”]+”[^;“”()]*) \({when}\)", works))
            kept.append(f"{date[1]} {date[2]}" + (f", {first[1].strip(' .:')}" if first else ""))
        return f"[{'; '.join(kept)}]" if kept else ""

    articles: dict[str, list[list[str]]] = {}
    for path in sorted((OPEN_DATA / "stepbible-data" / "Lexicons").glob("TFLSJ*")):
        for line in path.read_text(encoding="utf-8-sig").split("\n"):
            cells = line.split("\t")
            # words Liddell and Scott lack are filled in from Abbott-Smith, which is loaded already
            if re.match(r"G\d{4,5}\t", line) and not re.search(r"<ref=|not in LSJ|LSJ has no entry", cells[7], re.I):
                cells[7] = _plain(re.sub(r'\[<a [^>]*?title="([^"]*)"[^>]*>([^<]*)</a>\]', cited, cells[7]))
                articles.setdefault(f"G{int(cells[0][1:])}", []).append(cells)
    return [(word_id, rows[0][3], rows[0][4], rows[0][5].removeprefix("G:"), None,
             "\n".join(dict.fromkeys(r[7] for r in rows))) for word_id, rows in articles.items()]


def _brown_driver_briggs(conn: sqlite3.Connection, indexed: list[tuple], outlines: dict[str, str],
                         printed_order: dict[str, int]) -> list[tuple]:
    files, corrections = brown_driver_briggs.download(CACHE_DIR / "brown-driver-briggs")
    entries = brown_driver_briggs.entries_of(files)
    from_print = brown_driver_briggs.published(entries, corrections)
    brown_driver_briggs.name_the_books(entries)
    verses = {(book, chapter, verse): {brown_driver_briggs.letters(w) for w in re.split(r"[\s\u05be]+", text)} - {""}
              for book, chapter, verse, text in conn.execute(
                  "SELECT book, chapter, verse, text FROM verses WHERE work_id='morphhb-wlc'")}
    from_verses = brown_driver_briggs.by_verse(entries, verses)

    indexed = sorted(indexed, key=lambda item: printed_order.get(item[0], -1))
    outline = []
    for outline_id, (word_id, headword, *_) in indexed:
        markup = outlines.get(outline_id, "")
        roman, word = re.search(r'^<entry[^>]* mod="([IVX]+)"', markup), re.search(r"<w>(.*?)</w>", markup)
        outline.append((int(re.sub(r"\D", "", word_id) or 0), word[1] if word else headword, roman and roman[1],
                        re.findall(r"<def>(.*?)</def>", markup)))
    full = brown_driver_briggs.matched(outline, entries)
    print(f"bdb: {from_print} corrections from the printed page, {len(from_verses)} from the verses cited; "
          f"{len(full)} of {len(indexed)} words have the full article")
    return [(*row, brown_driver_briggs.article(entries[full[at]]) if at in full
             else _plain(outlines[outline_id]) if outline_id in outlines else None)
            for at, (outline_id, row) in enumerate(indexed)]


def ingest_dictionaries(conn: sqlite3.Connection) -> None:
    """Two dictionaries for each language, so no meaning rests on one. STEP's Hebrew one (TBESH) is left
    out: its header asks for the Online Bible's permission before the definitions are used."""
    senses: dict[str, list[list[str]]] = {}
    for row in step_greek_rows():
        senses.setdefault(f"G{int(row[0][1:])}", []).append(row)
    greek = []
    for word_id, rows in senses.items():
        # a word STEP divides by meaning repeats its article for each
        articles = list(dict.fromkeys(_plain(r[7]) for r in rows))
        greek.append((word_id, rows[0][3], rows[0][4], rows[0][5].removeprefix("G:"),
                      "; ".join(dict.fromkeys(r[6] for r in rows)), "\n".join(articles)))
    _dictionary_work(conn, "abbott-smith", "Abbott-Smith's Greek lexicon, abridged by STEPBible (TBESG)", "grc",
                     "stepbible-data", "STEPBible-Data", "CC BY 4.0", "STEPBible.org, Tyndale House Cambridge",
                     "Covers the New Testament and the Septuagint. Articles name the Hebrew a word chiefly renders.",
                     greek)

    _dictionary_work(conn, "lsj", "Liddell-Scott-Jones Greek-English Lexicon, edited by STEPBible (TFLSJ)", "grc",
                     "stepbible-data", "STEPBible-Data", "CC BY 4.0", "STEPBible.org, Tyndale House Cambridge",
                     "Greek from Homer on: a word's history, not its sense in a verse. One dated citation is kept for each "
                     "group STEPBible lists, and its entries copied from Abbott-Smith are left out.",
                     _liddell_scott())

    lexicon = OPEN_DATA / "hebrew-lexicon"
    outlines = {m[1]: m[0] for m in re.finditer(
        r'<entry id="([^"]+)".*?</entry>', (lexicon / "BrownDriverBriggs.xml").read_text(encoding="utf-8"), re.S)}
    printed_order = {outline_id: at for at, outline_id in enumerate(outlines)}
    ns = {"o": "http://openscriptures.github.com/morphhb/namespace"}
    indexed = []
    for entry in ElementTree.parse(lexicon / "LexicalIndex.xml").getroot().iterfind(".//o:entry", ns):
        word, xref = entry.find("o:w", ns), entry.find("o:xref", ns)
        if xref is None or not xref.get("strong"):
            continue
        indexed.append((xref.get("bdb"), (f"H{xref.get('strong')}{xref.get('aug') or ''}", word.text,
                                          word.get("xlit"), entry.findtext("o:pos", None, ns),
                                          entry.findtext("o:def", None, ns))))
    _dictionary_work(conn, "bdb", "Brown-Driver-Briggs Hebrew lexicon", "heb", "bdb-aquifer", "", "Creative Commons CC0",
                     "BibleAquifer; corrections by the Lamp Bible project; word numbers by the Open Scriptures "
                     "Hebrew Bible Project (CC BY 4.0)",
                     "The full articles of 1906, corrected by script (brown_driver_briggs.py). Some misread Hebrew "
                     "letters remain, so take a Hebrew spelling from the Bible text. An article that has no match "
                     "is Open Scriptures' outline of it.",
                     _brown_driver_briggs(conn, indexed, outlines, printed_order),
                     downloaded=("https://github.com/BibleAquifer/BDBHebrewLexicon",
                                 brown_driver_briggs.AQUIFER["BDBHebrewLexicon"]))

    strong = []
    for entry in ElementTree.parse(lexicon / "HebrewStrong.xml").getroot().iterfind(".//o:entry", ns):
        word = entry.find("o:w", ns)
        parts = ["".join(part.itertext()).strip() for tag in ("source", "meaning", "usage")
                 if (part := entry.find(f"o:{tag}", ns)) is not None]
        strong.append((entry.get("id"), word.text, word.get("xlit"), word.get("pos"), None, "\n".join(parts)))
    _dictionary_work(conn, "strongs-hebrew", "Strong's Hebrew dictionary", "heb", "hebrew-lexicon", "HebrewLexicon",
                     "CC BY 4.0 (text public domain)", "Open Scriptures Hebrew Bible Project",
                     "1890. The last line of an entry lists the KJV's renderings, which are not meanings.", strong)

    raw = (OPEN_DATA / "strongs" / "greek" / "strongs-greek-dictionary.js").read_text(encoding="utf-8")
    entries = json.loads(raw[raw.index("{", raw.index("strongsGreekDictionary =")):raw.rindex("}") + 1])
    _dictionary_work(conn, "strongs-greek", "Strong's Greek dictionary", "grc", "strongs", "strongs",
                     "CC BY-SA 3.0 (text public domain)", "Open Scriptures",
                     "1890. The last line of an entry lists the KJV's renderings, which are not meanings.",
                     [(word_id, e.get("lemma", ""), e.get("translit"), None, None,
                       "\n".join(e[k].strip() for k in ("derivation", "strongs_def", "kjv_def") if e.get(k)))
                      for word_id, e in entries.items()])
    conn.commit()


UBS_COMMIT = "cead258c2b143966d9890bbe8e38d375b5fff6a7"


def _ubs_text(text: str | None) -> str | None:
    """A UBS comment with its codes spelled out: {S:04300303100004} is John 3:31, {L:word<...>} a link."""
    def spelled(match: re.Match) -> str:
        kind, value = match[1], match[2]
        if kind == "S" and value[:9].isdigit() and int(value[:3]) in NUM_TO_OSIS:
            return f"{NUM_TO_OSIS[int(value[:3])]} {int(value[3:6])}:{int(value[6:9])}"
        return "" if kind == "N" else re.sub(r"<.*", "", value)
    return re.sub(r"\s+", " ", re.sub(r"\{(\w):([^}]*)\}", spelled, text or "").replace("|", " ")).strip() or None


def ingest_ubs_dictionaries(conn: sqlite3.Connection) -> None:
    """The United Bible Societies' dictionaries: every sense of a word, with the verses it is used in.

    They are the open release of Louw-Nida's successor and of SDBH. MACULA carries codes from both "with
    permission" given to it alone, so this is the source anyone else can rely on.
    """
    for language, initial, name, title in (
            ("grc", "G", "greek/JSON/UBSGreekNTDic-v1.1-en.JSON", "UBS Dictionary of the Greek New Testament"),
            ("heb", "H", "hebrew/JSON/UBSHebrewDic-v0.9.4-en.JSON", "UBS Dictionary of Biblical Hebrew")):
        work_id = "ubs-greek" if initial == "G" else "ubs-hebrew"
        path = CACHE_DIR / "ubs" / Path(name).name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://raw.githubusercontent.com/ubsicap/ubs-open-license/{UBS_COMMIT}/dictionaries/{name}"
            with urllib.request.urlopen(url) as response:
                path.write_bytes(response.read())
        conn.execute(
            "INSERT INTO works (work_id, title, language, source_id, source_repo_url, source_commit, ingested_at, "
            "license, license_tier, attribution, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (work_id, title, language, "ubs-open-license", "https://github.com/ubsicap/ubs-open-license", UBS_COMMIT,
             TODAY, "CC BY-SA 4.0", "open", f"{title} © United Bible Societies",
             "Which sense a verse has is its editors' judgment. Very common words (to be, not, all) have no verse list."))
        senses, uses = [], set()
        for entry in json.loads(path.read_text(encoding="utf-8-sig")):
            # 'A4430' is Aramaic, which Strong numbers with the Hebrew
            numbers = "".join(f"{initial}{int(digits)}|" for code in entry.get("StrongCodes") or []
                              if (digits := re.sub(r"\D", "", code)))
            for base in entry["BaseForms"]:
                for meaning in base.get("LEXMeanings") or []:
                    english = next(s for s in meaning["LEXSenses"] if s["LanguageCode"] == "en")
                    field = (meaning.get("LEXSubDomains") or meaning.get("LEXDomains") or [{}])[0]
                    sense_id = initial + meaning["LEXID"]
                    senses.append((work_id, sense_id, entry["Lemma"], phrase.letters(entry["Lemma"]), f"|{numbers}",
                                   ", ".join(english["Glosses"] or []),
                                   _ubs_text((english.get("DefinitionShort") or "").lstrip("= ")),
                                   field.get("Domain"), field.get("DomainCode"),
                                   ", ".join(meaning.get("LEXSynonyms") or []) or None,
                                   ", ".join(meaning.get("LEXAntonyms") or []) or None,
                                   _ubs_text(english.get("Comments"))))
                    uses |= {(NUM_TO_OSIS[int(ref[:3])], int(ref[3:6]), int(ref[6:9]), sense_id)
                             for ref in meaning.get("LEXReferences") or []}
        conn.executemany("INSERT INTO word_senses VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", senses)
        conn.executemany("INSERT INTO sense_uses VALUES (?,?,?,?)", sorted(uses))
        print(f"{work_id}: {len(senses)} senses, {len(uses)} verses under them")
    conn.commit()


def _by_place(rows) -> dict[tuple, list]:
    places: dict[tuple, list] = {}
    for book, chapter, verse, *rest in rows:
        places.setdefault((book, chapter, verse), []).append(rest)
    return places


def _other_greek_numberings() -> list[dict[tuple, list[tuple[str, int]]]]:
    """Each New Testament verse's words as (letters, number), from STEPBible and from unfoldingWord. Neither
    project's numbers come from the Berean's or from MACULA's, so two that agree are worth more than one."""
    codes = [NUM_TO_OSIS[n] for n in range(40, 67)]
    step: dict[tuple, list] = {}
    abbreviations = dict(zip("Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe "
                             "1Jn 2Jn 3Jn Jud Rev".split(), codes))
    for path in (OPEN_DATA / "stepbible-data").glob("Translators*/TAGNT*"):
        for line in path.read_text(encoding="utf-8-sig").split("\n"):
            place = re.match(r"(\w{3})\.(\d+)\.(\d+)[^#\t]*#\d+", line)
            cells = line.split("\t")
            if place and (number := re.match(r"G(\d+)", cells[3])):
                step.setdefault((abbreviations[place[1]], int(place[2]), int(place[3])), []).append(
                    (phrase.letters(cells[1].split(" (")[0]), int(number[1])))
    unfolding: dict[tuple, list] = {}
    for file_number, book in enumerate(codes, start=41):
        chapter = verse = 0
        text = next((OPEN_DATA / "uw-ugnt").glob(f"{file_number}-*.usfm")).read_text(encoding="utf-8")
        for m in re.finditer(r'\\c (\d+)|\\v (\d+)|\\w ([^|]+)\|[^\\]*?strong="G(\d+)\d"', text):
            if m[1]:
                chapter = int(m[1])
            elif m[2]:
                verse = int(m[2])
            else:
                unfolding.setdefault((book, chapter, verse), []).append((phrase.letters(m[3]), int(m[4])))
    return [step, unfolding]


def derive_word_ids(conn: sqlite3.Connection) -> None:
    """Which dictionary word each MACULA and Septuagint word is (schema.sql, word_ids).

    Greek: the number most of the Berean, STEPBible, unfoldingWord and MACULA give the word, or else the
    Berean's. MACULA's alone follow the form, and file δεῖ under "bind". Hebrew: OSHB's number, whose letters part
    homographs. Either falls back to MACULA's own number where the texts differ.
    """
    entries: dict[int, set[str]] = {}
    for row in step_greek_rows():
        entries.setdefault(int(row[0][1:]), set()).update(phrase.letters(w) for w in re.split(r"[,/ ]+", row[3]) if w)
    lemmas: dict[int, collections.Counter] = {}
    for number, lemma in conn.execute("SELECT strongs_id, lemma FROM morphology WHERE work_id='macula-greek-sblgnt'"):
        if (number or "").isdigit():
            lemmas.setdefault(int(number), collections.Counter())[phrase.letters(lemma)] += 1
    head = {}
    for row in step_greek_rows():
        if re.search(r"= a (Form|Spelling) of", row[1]) and row[2].startswith("G"):  # a name's can be Hebrew
            number, target = int(row[0][1:]), int(re.sub(r"\D", "", row[2]))
            # STEP calls ἦν a form of εἰμί, and also Σαῦλος of Παῦλος and Ναζωραῖος of Ναζαρέθ. A number
            # MACULA files under its own headword, and not its target's, is a word in its own right.
            lemma = lemmas[number].most_common(1)[0][0] if number in lemmas else None
            if lemma not in entries[number] or lemma in entries.get(target, ()):
                head[number] = target
    by_headword = {word: n for n in sorted(entries, reverse=True) for word in entries[n]}

    def greek_id(number: str | int | None) -> str | None:
        digits = re.sub(r"\D", "", str(number or ""))
        return f"G{head.get(int(digits), int(digits))}" if digits and int(digits) else None

    def bare(text: str | None) -> str:
        return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", text or "")).casefold()

    def taken(words: list[tuple], form: str) -> str | None:
        same = next((pair for pair in words if pair[0] == form), None)
        if same:
            words.remove(same)
        return greek_id(same[1]) if same else None

    berean = _by_place(conn.execute(
        "SELECT book, chapter, verse, surface_form, strongs_id FROM interlinear_words "
        "WHERE work_id='berean-greek' AND strongs_id IS NOT NULL ORDER BY book, chapter, verse, word_position"))
    others = _other_greek_numberings()
    out, tagged = [], []
    by_form: dict[str, collections.Counter] = {}
    for place, words in _by_place(conn.execute(
            "SELECT book, chapter, verse, word_position, surface_form, strongs_id, lemma, morph_code FROM morphology "
            "WHERE work_id='macula-greek-sblgnt' ORDER BY book, chapter, verse, word_position")).items():
        texts = [[(phrase.letters(form), number) for form, number in berean.get(place, [])],
                 *(list(text.get(place, [])) for text in others)]
        for position, form, number, lemma, parsing in words:
            votes = [v for text in texts if (v := taken(text, phrase.letters(form)))]
            # MACULA votes last, so a tie goes to the Berean, and not at all on δέω, where it files δεῖ and
            # δέομαι. Where one other text at most has the word, the rest print another there, and that one may
            # be numbering theirs: MACULA is the only one of the four made on this text. A few of its numbers are
            # misprints ("Silas" on ποιήσας), so its number must be an entry for its lemma, ἔξεστι(ν) or the like.
            plain = phrase.letters(re.sub(r"\(.*?\)", "", lemma or ""))
            if (number or "").isdigit() and plain in entries.get(int(number), ()) and lemma != "δέω":
                votes = [*(votes if len(votes) > 1 else []), greek_id(number)]
            word_id = collections.Counter(votes).most_common(1)[0][0] if votes else greek_id(number)
            if lemma == "εὐθύς":  # all three count it as εὐθέως, but the lexicons have an entry for each
                word_id = "G2117"
            elif number == "3187":  # μείζων, which they all file under μέγας but for one misaccented use
                word_id = "G3173"
            # Strong passed over some words, which STEP numbers after his last (5624) and others file under a
            # neighbour: ὀλιγοπιστία under ὀλιγόπιστος, the spice ἄμωμον under ἄμωμος
            own = by_headword.get(phrase.letters(lemma), 0)
            if number == "0" or own > 5624 and (greek_id(own) in votes or "+" in number):
                word_id = greek_id(own)
            tagged.append((*place, position, word_id, bare(form), (bare(form), number, lemma, parsing)))
    # The taggers are not always consistent: ἔλεγεν is λέγω in 55 verses and εἶπον in 15. One form with one
    # lemma and parsing is one word, by its commonest number.
    alike: dict[tuple, collections.Counter] = {}
    for *_, word_id, _, same in tagged:
        alike.setdefault(same, collections.Counter())[word_id] += 1
    for book, chapter, verse, position, word_id, form, same in tagged:
        commonest, uses = alike[same].most_common(1)[0]
        word_id = commonest if uses > 2 else word_id
        by_form.setdefault(form, collections.Counter())[word_id] += 1
        out.append(("macula-greek-sblgnt", book, chapter, verse, position, word_id, None, None))
    for book, chapter, verse, position, number in conn.execute(
            "SELECT book, chapter, verse, word_position, strongs_id FROM morphology WHERE work_id='lxx-lemmas'"):
        out.append(("lxx-lemmas", book, chapter, verse, position, greek_id(number), None, None))

    oshb = _by_place(conn.execute(
        "SELECT book, chapter, verse, surface_form, strongs_id FROM morphology WHERE work_id='morphhb-wlc' "
        "ORDER BY book, chapter, verse, word_position"))
    greek = {}
    # MACULA prints χ and ξ in each other's place throughout this column: δόχα for δόξα, ἀρξῇ for ἀρχῇ
    swapped = str.maketrans("χξΧΞ", "ξχΞΧ")
    with open(OPEN_DATA / "macula-hebrew" / "WLC" / "tsv" / "macula-hebrew.tsv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            form = row["greek"].translate(swapped)
            if bare(form):  # a few thousand hold only a mark
                # a form the New Testament has takes its number there, or εἶδον is "know" in one
                # testament and "see" in the other
                known = by_form.get(bare(form))
                greek[macula_node_id(row["xml:id"])] = (
                    form, known.most_common(1)[0][0] if known else greek_id(row["greekstrong"]))
    for place, words in _by_place(conn.execute(
            "SELECT book, chapter, verse, word_position, surface_form, strongs_id, node_id, word_class "
            "FROM morphology WHERE work_id='macula-hebrew-wlc' ORDER BY book, chapter, verse, word_position")).items():
        # OSHB writes prefixes as letters before the number: 'c/2617 a' over וָ/חֶסֶד
        left = [(_hebrew_letters(part), number.replace(" ", ""))
                for form, numbers in oshb.get(place, []) if numbers
                for part, number in zip(form.split("/"), numbers.split("/")) if number[:1].isdigit()]
        for position, form, number, node, _ in words:
            letters = _hebrew_letters(form or "")
            same = next((pair for pair in left if pair[0] == letters), None)
            if same:
                left.remove(same)
            # MACULA's lettered numbers are its own, for prefixes and suffixes
            own = f"H{int(number)}" if number and number.isdigit() else None
            word_id = own if not same else None if same[1].endswith("+") else f"H{same[1]}"
            out.append(("macula-hebrew-wlc", *place, position, word_id, *greek.get(node, (None, None))))
    conn.executemany("INSERT INTO word_ids VALUES (?,?,?,?,?,?,?,?)", out)
    conn.commit()
    print(f"word_ids: {len(out)} words, {sum(1 for r in out if r[6])} with the Septuagint's word for them")


def setup_problem() -> str | None:
    """What stops a build from being complete, and the command that mends it. Asked first, because an
    ingest whose source is absent only skips it, and the old database is deleted before the new begins."""
    # held for reference; no ingest opens these
    unread = {"scrollmapper-bible-databases-deuterocanonical", "hebrew-vocab-tools", "bhsa", "mounce-dictionary"}
    hebrew = OPEN_DATA / "macula-hebrew" / "WLC" / "tsv" / "macula-hebrew.tsv"
    absent = []
    for path in re.findall(r"path = (references/\S+)", (REPO_ROOT / ".gitmodules").read_text(encoding="utf-8")):
        tree, name = path.split("/")[1:]
        source = (OPEN_DATA if tree == "open-data" else RESTRICTED_DATA) / name
        if name in unread or (tree == "restricted-data" and not source.exists()):
            continue  # the guide says to remove the restricted folder before selling anything
        # a download cut short leaves only Git's own marker, and a plain update then does nothing
        if not source.is_dir() or all(f.name == ".git" for f in source.iterdir()):
            absent.append(path)
    if "references/open-data/macula-hebrew" not in absent and not hebrew.exists():
        absent.append("references/open-data/macula-hebrew")
    if absent:
        return (f"These source texts are not downloaded, or only in part: {', '.join(p.split('/')[-1] for p in absent)}.\n"
                f"From the top of the repository, run:\n  git submodule update --init --depth 1 --force {' '.join(absent)}")
    with open(hebrew, "rb") as f:
        if f.read(7) == b"version":
            return ("The Hebrew word data is only a placeholder, because Git LFS was not installed when it was "
                    "downloaded.\nInstall Git LFS (macOS: brew install git-lfs), then from the top of the "
                    "repository run:\n  git lfs install\n  git -C references/open-data/macula-hebrew lfs pull")
    return None


def main() -> None:
    if problem := setup_problem():
        sys.exit(problem)
    conn = init_db()
    ingest_scrollmapper(conn)
    ingest_openbible_crossrefs(conn)  # after ingest_scrollmapper: reads the KJV's chapter lengths
    ingest_morphhb(conn)
    ingest_sblgnt(conn)
    ingest_macula_greek(conn)
    ingest_macula_hebrew(conn)
    ingest_hebrew_literary_units(conn)
    ingest_ebible(conn, "eng-web", "WEB", "World English Bible", "eng")
    ingest_web_crossrefs(conn)   # after ingest_ebible: reads the USFM that call caches
    ingest_ebible(conn, "grcbrent", "Brenton-LXX", "Brenton Septuagint (Greek)", "grc")
    ingest_swete(conn)
    ingest_ebible(conn, "grc-tisch", "Tischendorf", "Tischendorf 8th ed. Greek New Testament", "grc")
    ingest_ebible(conn, "heb", "Delitzsch", "Delitzsch Hebrew Bible (OT+NT)", "heb")
    # A second, independent Hebrew rendering of the Greek NT. Salkinson (1885) and Ginsburg's
    # revision (1886) confined themselves to vocabulary attested in the Tanakh, where Delitzsch
    # wrote a more Mishnaic register -- so the pair shows two different answers to the same
    # question, which is the whole reason for holding both. Like Delitzsch it is a 19th-century
    # translation FROM the Greek, not a witness to any Hebrew original.
    ingest_ebible(conn, "hebsg", "Salkinson", "Salkinson-Ginsburg Hebrew New Testament", "heb")
    ingest_unfoldingword_text(conn, "uw-uhb", "uw-uhb", "unfoldingWord Hebrew Bible", "hbo", "hbo_uhb")
    ingest_unfoldingword_text(conn, "uw-ugnt", "uw-ugnt", "unfoldingWord Greek New Testament", "grc", "el-x-koine_ugnt")
    ingest_ult(conn)
    ingest_berean_release(conn)
    ingest_berean_literal(conn)
    ingest_berean_interlinear(conn)
    ingest_tipnr(conn)
    ingest_step_lists(conn)      # after ingest_berean_release: reads the BSB's chapter lengths
    ingest_openbible_geocoding(conn)
    ingest_uw_tn_quotations(conn)
    ingest_uw_tn_notes(conn)
    ingest_uhg(conn)
    ingest_ugg(conn)
    ingest_dss(conn)
    ingest_targums(conn)
    ingest_lxx_lemmas(conn)
    set_versification(conn)
    derive_word_ids(conn)        # after the Berean, MACULA, OSHB and Septuagint words
    derive_scripture_links(conn)  # after derive_word_ids: reads its Greek numbers
    derive_dss_variants(conn)
    ingest_dictionaries(conn)
    ingest_ubs_dictionaries(conn)
    conn.close()
    print(f"\nBuild complete: {DB_PATH}")


if __name__ == "__main__":
    main()
