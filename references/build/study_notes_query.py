#!/usr/bin/env python3
"""Query library + CLI for study-notes.db (commercial study-Bible commentary, quotation-only).

Same contract as query.py: every lookup is a plain `lookup_*` function taking a connection and
returning JSON-friendly data, with no printing and no argparse. `main()` is a thin CLI over those
functions; `mcp_server.py` imports the same functions and wraps them as MCP tools. Two front ends,
one source of truth. Read-only -- build_study_notes.py owns writes.

Why this module exists, recorded because the reasoning is load-bearing
----------------------------------------------------------------------
study-notes.db had no query library and therefore no MCP tools, so agents needing an ESV note
hand-rolled sqlite3 against it. It lives outside the repo on its own volume (see media_root.py --
an NAS share over SMB until 2026-09-19, local disk since), and a hand-rolled query is overwhelmingly
likely to be a survey query -- `count(*)`, `SELECT DISTINCT work_id` -- which full-scans a 116 MB
file. Measured on 2026-09-18, while still NAS-mounted over SMB: `count(distinct work_id) FROM
verses` took **97 seconds**, `count(*) FROM notes` took 64. The indexed form of the same lookup
takes **0.1 s** -- and stays cheap now the file is local, whereas the unindexed form is merely fast
instead of merely slow, not gone as a bad habit worth having a guard against. One agent read the
SMB-era latency as the volume being "hung", reported it unavailable, and proposed drafting from
memory instead -- which is the failure this repo already has a scar from (a study rendered John
6:34 as "Lord, give us this bread"; the ESV reads "Sir").

So the point of this module is not convenience. It is that the only reachable query shapes are the
indexed ones, and that an absent volume reports itself as absent instead of looking slow.

    idx_sn_verses_ref (book, chapter, verse)
    idx_notes_ref     (book, chapter, verse_start, verse_end)
    idx_intro_book    (book)

`_require_indexed()` enforces that on the two large tables. `introductions` (213 rows) and
`topical_articles` (1,992) are small enough that a scan is cheap, so they are exempt -- and per
this repo's rule that an exemption carries its justification or it is a hole, that is the
justification, restated at each call site.

Licence discipline
------------------
Every work here is `quotation-only`. That tier governs how much may be **reproduced in a committed
file** -- a sentence or two with attribution -- and NOT whether it may be looked up. AGENTS.md is
explicit about this, and getting it backwards would defeat the module's main purpose: verifying a
quotation requires reading the whole verse.

So the caps below are deliberately generous enough to verify against. The licence and attribution
are the same for every record of a work, so they are stated once, by list_works and in the MCP
server's instructions, and not repeated on each verse (the author's decision, 2026-12-28).
Truncation, when it happens, is always declared (`truncated`, `full_length`) so a caller can never
mistake a clipped note for a whole one.

NOTE_CHARS default of 1500 keeps the great majority of notes whole (mean note length 267 chars),
while bounding the outliers -- the longest note in the database is 18,405 characters.

CLI examples:
    uv run python study_notes_query.py verse John 6 34 --work esv-study-bible
    uv run python study_notes_query.py verse "John 6:34" --work ESV
    uv run python study_notes_query.py search "in Christ" --book Ephesians
    uv run python study_notes_query.py note John 6 34
    uv run python study_notes_query.py intro Matt
    uv run python study_notes_query.py article "Passover"
    uv run python study_notes_query.py works
    uv run python study_notes_query.py status
"""
import argparse
import collections
import re
import sqlite3
import sys
import threading

import media_root
import phrase as phrase_lib
import source_catalog
from bible_refs import split_reference, takes_book
from book_map import NUM_TO_OSIS

_BOOK_ORDER = {code: num for num, code in NUM_TO_OSIS.items()}
_DB = "study-notes"

# Reproduction limit for the quotation-only tier, applied per record. See the module docstring:
# this bounds outliers so a single call cannot return an entire chapter's commentary, and it is
# NOT a restriction on lookup -- verse text is never truncated, because verifying a quotation
# against a clipped verse is worse than not verifying it.
NOTE_CHARS = 1500
MAX_ROWS = 50

# Tier and its reproduction limit come from references/sources.toml, so this module cannot drift
# from what the catalog says the licence permits. See source_catalog.quote_allowance().
DEFAULT_TIER = source_catalog.database(_DB)["default_tier"]
QUOTE_ALLOWANCE = source_catalog.quote_allowance(DEFAULT_TIER)


class SourceUnavailable(Exception):
    """The database or the volume holding it is not reachable.

    Carries a remedy, because the failure this module exists to prevent was an agent guessing at
    the cause of an unreachable source rather than being told it.
    """

    def __init__(self, reason: str, remedy: str):
        super().__init__(reason)
        self.reason = reason
        self.remedy = remedy

    def as_dict(self) -> dict:
        return {"available": False, "reason": self.reason, "remedy": self.remedy}


def db_path():
    return source_catalog.database(_DB)["resolved_path"]


def _stat_within(fn, timeout: float = 2.0):
    """Run a filesystem check with a hard wall-clock bound, returning None on timeout.

    is_dir()/is_file() on a *wedged* mount -- present in `mount`, not merely absent, but not
    answering -- block uninterruptibly in the kernel; no signal or join(timeout) cancels the
    syscall itself. Written against an SMB share (the NAS this lived on until 2026-09-19) but kept
    now $BIBLE_MEDIA_ROOT is local disk, since the same failure mode applies to any mount -- a
    stalled network share if the variable is ever pointed at one again, or an external disk that
    drops mid-read. The daemon thread here is abandoned, not killed, if it doesn't return in time;
    that leaks one blocked thread per wedge instead of hanging the whole MCP server, which is what
    happened before this existed -- the reachability check meant to prevent a hang was itself the
    hang.
    """
    result: list[bool] = []
    thread = threading.Thread(target=lambda: result.append(fn()), daemon=True)
    thread.start()
    thread.join(timeout)
    return result[0] if result else None


def availability() -> dict:
    """Whether the database is reachable, as data rather than as an exception.

    Call this instead of inferring availability from a slow or failed query -- the distinction
    between 'absent' and 'slow' is exactly what was lost in the incident above. A wedged mount is
    a third state neither of those checks catches on its own, since is_dir()/is_file() themselves
    hang on one -- see _stat_within.
    """
    root = media_root.media_root()
    path = db_path()
    root_ok = _stat_within(root.is_dir)
    if root_ok is None:
        return {
            "available": False,
            "reason": f"External reference volume is mounted but not responding: {root}",
            "remedy": "The mount is wedged, not absent -- if it's a network share, unmount and "
                      "remount it; if it's local/external disk, check it's actually attached. "
                      "Don't retry this lookup.",
            "path": str(path),
        }
    if not root_ok:
        return {
            "available": False,
            "reason": f"External reference volume not mounted: {root}",
            "remedy": "Mount it, or point $BIBLE_MEDIA_ROOT at where it actually is.",
            "path": str(path),
        }
    path_ok = _stat_within(path.is_file)
    if path_ok is None:
        return {
            "available": False,
            "reason": f"study-notes.db path check timed out, mount is wedged: {path}",
            "remedy": "The mount is wedged, not absent -- if it's a network share, unmount and "
                      "remount it; if it's local/external disk, check it's actually attached. "
                      "Don't retry this lookup.",
            "path": str(path),
        }
    if not path_ok:
        return {
            "available": False,
            "reason": f"study-notes.db not found at {path}",
            "remedy": "Build it: `uv run python build_study_notes.py` from references/build.",
            "path": str(path),
        }
    return {"available": True, "path": str(path)}


def connect() -> sqlite3.Connection:
    """Open a read-only connection, raising SourceUnavailable (not SystemExit) so the MCP server,
    a test or another script can turn it into a structured answer.

    `immutable=1` rather than `mode=ro`: it promises the file will not change underneath us, which
    lets SQLite skip locking and the WAL/shm sidecar files entirely -- faster (measured 0.07s vs
    0.11s on an indexed lookup, back when this was a network share) and avoids writing lock files
    onto a read-only mount -- the review skill already calls this form mandatory under the sandbox.
    """
    status = availability()
    if not status["available"]:
        raise SourceUnavailable(status["reason"], status["remedy"])
    mode = source_catalog.database(_DB)["connect"]  # 'immutable' per the catalog
    conn = sqlite3.connect(f"file:{db_path()}?{'immutable=1' if mode == 'immutable' else 'mode=ro'}",
                           uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _require_canonical(book: str) -> None:
    if book not in _BOOK_ORDER:
        raise ValueError(f"study-notes.db holds the 66 books only, and {book} is not one of them; "
                         f"bible_verse and bible_passage carry the Septuagint's other books.")


def _require_indexed(book: str, chapter: int | None = None, *, need_chapter: bool = True) -> None:
    """Refuse a query that would scan `notes` or `verses`.

    Raises ValueError naming the index that should have been used, rather than running a query
    that takes a minute and reads as a hung volume.
    """
    if not book:
        raise ValueError(
            "book is required -- an unfiltered query scans the whole table (60-100s when this "
            "lived on the NAS over SMB; still a needless full scan now it's local). "
            "Use idx_notes_ref / idx_sn_verses_ref by passing at least book and chapter."
        )
    _require_canonical(book)
    if need_chapter and chapter is None:
        raise ValueError(
            f"chapter is required for {book} -- book alone still scans a large slice. "
            f"Pass a chapter to use the index."
        )


# The names people use for these translations, and the work that holds each one's text.
WORK_ALIASES = {
    "ESV": "esv-study-bible", "NIV": "niv-biblical-theology-study-bible",
    "NKJV": "nkjv-cultural-backgrounds-study-bible", "CSB": "csb-ancient-faith-study-bible",
    "NASB": "nasb-2020", "LSB": "lsb-2021", "NLT": "nlt-life-application-study-bible",
    "NA28": "na28-greek-nt",
}


def _resolve_work(conn: sqlite3.Connection, work_id: str | None) -> str | None:
    """A work_id or a translation's usual name -> the work_id, refusing one the database lacks.

    An unknown id otherwise filters every row out, and the empty result reads as "no such verse"
    or "source unavailable": on 2026-12-07 work_id="esv" did exactly that, and the ESV was
    reported as needing an unmounted drive.
    """
    if not work_id:
        return None
    wanted = WORK_ALIASES.get(work_id.upper(), work_id.lower())
    known = [r[0] for r in conn.execute("SELECT work_id FROM works ORDER BY work_id")]
    if wanted not in known:
        raise ValueError(
            f"{work_id!r} is not in study-notes.db. It holds {', '.join(WORK_ALIASES)} "
            f"(work_ids: {', '.join(known)}). Omit it to get every work. Public-domain "
            f"translations such as the BSB, WEB and KJV are in bible_verse and bible_passage."
        )
    return wanted


def _clip(text: str, limit: int | None) -> tuple[str, bool, int]:
    full = len(text or "")
    if limit is None or full <= limit:
        return text, False, full
    return text[:limit].rstrip() + "…", True, full


@takes_book
def lookup_verse(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                 work_id: str | None = None, verse_end: int | None = None) -> list[dict]:
    """A verse's text from the commercial translations (ESV, NIV, NKJV, CSB, NASB, LSB, NA28).

    This is the quotation-verification path: bible-text.db has none of these translations, so a
    study quoting the ESV can only be checked here. Verse text is never truncated -- see module
    docstring. `verse_end` returns verse..verse_end in the same chapter as one result, so a
    passage costs one query rather than one per verse.
    """
    _require_indexed(book, chapter)
    work_id = _resolve_work(conn, work_id)
    sql = ("SELECT work_id, book, chapter, verse, text FROM verses "
           "WHERE book=? AND chapter=? AND verse BETWEEN ? AND ?")
    params: list = [book, chapter, verse, max(verse, verse_end or verse)]
    if work_id:
        sql += " AND work_id=?"
        params.append(work_id)
    sql += " ORDER BY work_id, verse"
    return [dict(r) for r in conn.execute(sql, params)]


# How STEP counted the ESV's words: letters and apostrophes, a hyphen splitting a word. Measured
# against all 366,199 tags, this leaves 0.57% pointing past the end of their verse (whitespace
# splitting, 0.87%); those verses report `aligned: false` rather than a word that may be wrong.
_ESV_WORD = re.compile(r"[\w\u2019']+")


@takes_book
def lookup_esv_tags(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                    verse_end: int | None = None) -> list[dict]:
    """Which ESV words render which Hebrew or Greek word, verse by verse.

    STEP's TTESV tags the most significant English word for each original word ("face" for
    H6440, not "face of"), sometimes two adjacent words ("without form", H8414) and sometimes two
    numbers on one word ("separated", H914+H996). An original word with no English word of its
    own is not listed, and English the ESV supplies carries no tag. Use it to see what the ESV
    is translating where a study argues from its wording, and to find the verses where the ESV
    renders one Hebrew or Greek word two ways -- never to quote: the words are the ESV's
    (quotation-only), the tags Tyndale House's (CC BY-NC).
    """
    _require_indexed(book, chapter)
    end = max(verse, verse_end or verse)
    text = {r["verse"]: r["text"] for r in conn.execute(
        "SELECT verse, text FROM verses WHERE work_id='esv-study-bible' AND book=? AND chapter=? "
        "AND verse BETWEEN ? AND ?", (book, chapter, verse, end))}
    tags: dict[int, list] = {}
    for r in conn.execute(
            "SELECT verse, word_start, word_end, strongs FROM esv_tags WHERE book=? AND chapter=? "
            "AND verse BETWEEN ? AND ? ORDER BY verse, word_start", (book, chapter, verse, end)):
        tags.setdefault(r["verse"], []).append(r)
    results = []
    for v in range(verse, end + 1):
        words = _ESV_WORD.findall(text.get(v, ""))
        rows = tags.get(v, [])
        aligned = bool(words) and all(r["word_end"] <= len(words) for r in rows)
        record = {"work_id": "esv-study-bible", "reference": f"{book} {chapter}:{v}",
                  "aligned": aligned,
                  "tags": [{"words": " ".join(words[r["word_start"] - 1:r["word_end"]]) if aligned else None,
                            "position": r["word_start"], "strongs": r["strongs"]} for r in rows]}
        if not aligned:
            record["warning"] = ("the tags point past this verse's words: the ESV text here differs "
                                 "from the 2011/2016 text STEP tagged, so no word is shown")
        results.append(record)
    return results


def esv_renderings(conn: sqlite3.Connection) -> dict[str, collections.Counter[str]]:
    """Every Strong's number's ESV renderings across the canon, counted: {'H3727': {'mercy seat': 22}}.

    A deliberate whole-table read of `esv_tags` and the ESV `verses`, for
    alignment_ranking.py's report -- the one batch job that needs the canon at once. It is not an
    MCP tool and must not become one: per-passage questions go through lookup_esv_tags, which uses
    the index. Numbers are written unpadded ('H914', not 'H0914'); a tag naming two numbers counts
    for each. Single-word renderings only leave this function: the text is the ESV's
    (quotation-only), the tags Tyndale House's (CC BY-NC).
    """

    text = {(r["book"], r["chapter"], r["verse"]): r["text"] for r in conn.execute(
        "SELECT book, chapter, verse, text FROM verses WHERE work_id='esv-study-bible'")}
    words_of: dict = {}
    found: dict[str, collections.Counter] = {}
    for r in conn.execute("SELECT book, chapter, verse, word_start, word_end, strongs FROM esv_tags"):
        key = (r["book"], r["chapter"], r["verse"])
        if key not in words_of:
            words_of[key] = _ESV_WORD.findall(text.get(key, ""))
        words = words_of[key]
        if r["word_end"] > len(words):
            continue
        english = " ".join(words[r["word_start"] - 1:r["word_end"]]).lower()
        for sid in r["strongs"].split("+"):
            m = re.match(r"([HG])0*(\d+)", sid)
            if m:
                found.setdefault(m.group(1) + m.group(2), collections.Counter())[english] += 1
    return found


@takes_book
def lookup_search(conn: sqlite3.Connection, phrase: str, work_id: str | None = None,
                  book: str | None = None, where: str = "verses", limit: int = 50) -> dict[str, object]:
    """Every verse of one commercial translation containing an exact wording, or, with
    where="notes", every study note containing it. Defaults to the ESV.

    Exempt from the no-scan rule: a phrase has no index to use, and reading one work's rows took
    0.14s on 2026-12-28. A batch's deadline still interrupts it if the volume is slow.
    """
    if where not in ("verses", "notes"):
        raise ValueError(f"where must be 'verses' or 'notes', not {where!r}")
    wanted = phrase_lib.Phrase(phrase)
    work_id = _resolve_work(conn, work_id or "ESV")
    columns = "verse" if where == "verses" else "verse_start, verse_end, note_type"
    sql = f"SELECT book, chapter, {columns}, text FROM {where} WHERE work_id=? AND text LIKE ?"
    params: list = [work_id, wanted.like]
    if book:
        _require_canonical(book)
        sql += " AND book=?"
        params.append(book)
    matches = []
    for row in conn.execute(sql, params):
        count = wanted.count(row["text"])
        if count:
            record = {**dict(row), "count": count}
            if where == "notes":
                record["text"] = _clip(record["text"], 400)[0]
            matches.append(record)
    return phrase_lib.summarise(phrase, work_id, matches, limit, lambda b: _BOOK_ORDER[b])


@takes_book
def lookup_note(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                work_id: str | None = None, note_type: str | None = None,
                max_chars: int | None = NOTE_CHARS, limit: int = MAX_ROWS) -> list[dict]:
    """Study notes whose verse span covers the reference.

    A note is stored against a span (`verse_start`..`verse_end`), so a verse is often covered by
    more than one: the ESV Study Bible covers John 6:10 both with its note on 6:1-15 (the feeding
    as a messianic sign) and with the one on 6:10-11 (the crowd's size). Both are returned, which
    is usually what you want -- the span note carries the argument, the verse note the detail.
    Omit `verse` for the whole chapter.

    An empty result is a real answer, not a failure: the ESV has no note on John 6:34, though
    three other works do. Do not read it as the source being unavailable -- call availability()
    for that.
    """
    _require_indexed(book, chapter)
    work_id = _resolve_work(conn, work_id)
    sql = ("SELECT work_id, book, chapter, verse_start, verse_end, note_type, text FROM notes "
           "WHERE book=? AND chapter=?")
    params: list = [book, chapter]
    if verse is not None:
        sql += " AND verse_start<=? AND verse_end>=?"
        params += [verse, verse]
    if work_id:
        sql += " AND work_id=?"
        params.append(work_id)
    if note_type:
        sql += " AND note_type=?"
        params.append(note_type)
    sql += " ORDER BY verse_start, work_id LIMIT ?"
    params.append(limit)

    out = []
    for row in conn.execute(sql, params):
        rec = dict(row)
        text, truncated, full_length = _clip(rec["text"], max_chars)
        rec["text"] = text
        if truncated:
            rec["truncated"], rec["full_length"] = True, full_length
        out.append(rec)
    return out


@takes_book
def lookup_intro(conn: sqlite3.Connection, book: str, work_id: str | None = None,
                 max_chars: int | None = NOTE_CHARS) -> list[dict]:
    """Book and section introductions -- authorship, date, audience, structure.

    Exempt from _require_indexed's chapter rule: `introductions` holds 213 rows in total, so even
    a full scan of it is trivially cheap. idx_intro_book still covers the book filter.
    """
    if book:
        _require_canonical(book)
    work_id = _resolve_work(conn, work_id)
    sql = "SELECT work_id, scope, book, section_name, title, text FROM introductions WHERE book=?"
    params: list = [book]
    if work_id:
        sql += " AND work_id=?"
        params.append(work_id)
    sql += " ORDER BY work_id, scope"
    out = []
    for row in conn.execute(sql, params):
        rec = dict(row)
        text, truncated, full_length = _clip(rec["text"], max_chars)
        rec["text"] = text
        if truncated:
            rec["truncated"], rec["full_length"] = True, full_length
        out.append(rec)
    return out


@takes_book
def lookup_article(conn: sqlite3.Connection, term: str | None = None, book: str | None = None,
                   chapter: int | None = None, max_chars: int | None = NOTE_CHARS,
                   limit: int = MAX_ROWS) -> list[dict]:
    """Topical articles, by title match and/or by the passage they are attached to.

    Exempt from the chapter rule for the same reason as lookup_intro: `topical_articles` holds
    1,992 rows, and a LIKE over its titles is cheap. The passage filter joins through
    topical_article_refs, which is indexed by nothing but is only 15,326 rows.
    """
    if book:
        _require_canonical(book)
    if not term and not book:
        raise ValueError("pass a term, a book, or both -- an unfiltered article list is not useful.")

    sql = "SELECT DISTINCT a.id, a.work_id, a.title, a.text FROM topical_articles a"
    params: list = []
    if book:
        sql += " JOIN topical_article_refs r ON r.article_id = a.id AND r.book = ?"
        params.append(book)
        if chapter is not None:
            sql += " AND r.chapter = ?"
            params.append(chapter)
    if term:
        sql += " WHERE a.title LIKE ?" if "WHERE" not in sql else " AND a.title LIKE ?"
        params.append(f"%{term}%")
    sql += " ORDER BY a.title LIMIT ?"
    params.append(limit)

    out = []
    for row in conn.execute(sql, params):
        rec = dict(row)
        text, truncated, full_length = _clip(rec["text"], max_chars)
        rec["text"] = text
        if truncated:
            rec["truncated"], rec["full_length"] = True, full_length
        out.append(rec)
    return out


def list_works(conn: sqlite3.Connection, with_counts: bool = False) -> list[dict]:
    """Every work in study-notes.db with its tier and attribution. Instant: `works` has 11 rows.

    `with_counts` adds per-work note/verse totals and is **off by default because it scans both
    large tables** -- ~90s back when this was NAS-mounted over SMB, the exact cost this module
    exists to avoid (still a needless full scan now it's local). The first draft of
    this function did the counts unconditionally and hung the CLI on its own smoke test, which is a
    fair demonstration that the scan guard has to apply to this module's own queries and not only
    to the ones it accepts from callers. Turn it on deliberately, from the terminal, when you
    actually want an inventory; never on an agent's default path.
    """
    rows = conn.execute(
        "SELECT work_id, title, publisher, year, license_tier, attribution FROM works "
        "ORDER BY work_id"
    ).fetchall()
    out = [dict(r) | {"quote_allowance": QUOTE_ALLOWANCE} for r in rows]
    if with_counts:
        for rec in out:
            rec["notes"] = conn.execute(
                "SELECT COUNT(*) FROM notes WHERE work_id=?", (rec["work_id"],)
            ).fetchone()[0]
            rec["verses"] = conn.execute(
                "SELECT COUNT(*) FROM verses WHERE work_id=?", (rec["work_id"],)
            ).fetchone()[0]
    return out


# ---------------------------------------------------------------------------
# CLI -- formats the same data the functions above return.
# ---------------------------------------------------------------------------

def _print_records(records: list[dict], body_key: str = "text") -> int:
    """Prints them, and returns the exit code: 0 found, 1 nothing found, as query.py."""
    if not records:
        print("(no results)")
        return 1
    for r in records:
        ref = r.get("title") or f"{r.get('book','')} {r.get('chapter','')}".strip()
        if r.get("verse_start") is not None:
            ref = f"{r['book']} {r['chapter']}:{r['verse_start']}"
            if r["verse_end"] != r["verse_start"]:
                ref += f"-{r['verse_end']}"
        elif r.get("verse") is not None:
            ref = f"{r['book']} {r['chapter']}:{r['verse']}"
        flag = f"  [truncated, full {r['full_length']} chars]" if r.get("truncated") else ""
        print(f"\n{r['work_id']:38} {ref}{flag}")
        print(f"  {r.get(body_key,'')}")
    return 0


def cmd_verse(conn, args):
    return _print_records(lookup_verse(conn, args.book, args.chapter, args.verse, args.work, args.verse_end))


def cmd_note(conn, args):
    return _print_records(lookup_note(conn, args.book, args.chapter, args.verse, args.work, args.type))


def cmd_intro(conn, args):
    return _print_records(lookup_intro(conn, args.book, args.work))


def cmd_article(conn, args):
    return _print_records(lookup_article(conn, args.term, args.book, args.chapter))


def cmd_search(conn, args):
    r = lookup_search(conn, args.phrase, args.work, args.book, args.where, args.limit)
    print(f"{r['occurrences']} occurrence(s) in {r['found_in']} {args.where} of {r['work_id']}")
    return _print_records([{"work_id": r["work_id"], **m} for m in r["matches"]])


def cmd_works(conn, args):
    for r in list_works(conn, with_counts=args.counts):
        line = f"{r['license_tier']:16} {r['work_id']:38} {(r['title'] or '')[:34]}"
        if args.counts:
            line += f"  notes={r['notes']:>6} verses={r['verses']:>6}"
        print(line)


def cmd_status(conn, args):  # conn unused: status must work when connect() would fail
    status = availability()
    print("available" if status["available"] else "UNAVAILABLE")
    for k in ("path", "reason", "remedy"):
        if status.get(k):
            print(f"  {k}: {status[k]}")


def main() -> int | None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p_v = sub.add_parser("verse", help="Verse text from a commercial translation (ESV, NIV, …)")
    p_v.add_argument("book"); p_v.add_argument("chapter", type=int); p_v.add_argument("verse", type=int)
    p_v.add_argument("verse_end", type=int, nargs="?")
    p_v.add_argument("--work", "--work-id", help="ESV, NIV, NASB ... or a work_id")
    p_v.set_defaults(func=cmd_verse)

    p_n = sub.add_parser("note", help="Study notes covering a verse")
    p_n.add_argument("book"); p_n.add_argument("chapter", type=int)
    p_n.add_argument("verse", type=int, nargs="?")
    p_n.add_argument("--work", "--work-id"); p_n.add_argument("--type",
                                                 choices=["study_note", "footnote", "cross_reference"])
    p_n.set_defaults(func=cmd_note)

    p_i = sub.add_parser("intro", help="Book/section introductions")
    p_i.add_argument("book"); p_i.add_argument("--work", "--work-id")
    p_i.set_defaults(func=cmd_intro)

    p_a = sub.add_parser("article", help="Topical articles by title and/or passage")
    p_a.add_argument("term", nargs="?"); p_a.add_argument("--book"); p_a.add_argument("--chapter", type=int)
    p_a.set_defaults(func=cmd_article)

    p_s = sub.add_parser("search", help="Every verse, or note, containing an exact wording")
    p_s.add_argument("phrase"); p_s.add_argument("--work", "--work-id", help="default: the ESV")
    p_s.add_argument("--book"); p_s.add_argument("--where", choices=["verses", "notes"], default="verses")
    p_s.add_argument("--limit", type=int, default=50)
    p_s.set_defaults(func=cmd_search)

    p_w = sub.add_parser("works", help="Every work with its tier and attribution")
    p_w.add_argument("--counts", action="store_true",
                     help="also count notes/verses per work -- scans both large tables, slow")
    p_w.set_defaults(func=cmd_works)
    sub.add_parser("status", help="Is the database reachable?").set_defaults(func=cmd_status)

    args = parser.parse_args(split_reference(sys.argv[1:]))
    if args.command == "status":
        return cmd_status(None, args)
    try:
        conn = connect()
    except SourceUnavailable as e:
        print(f"{e.reason}\n{e.remedy}", file=sys.stderr)
        return 3
    try:
        return args.func(conn, args)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
