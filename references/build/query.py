"""Query library + CLI for bible-text.db.

Every lookup lives in a plain `lookup_*`/`list_works` function that takes a connection
and returns JSON-friendly data (dicts/lists) -- no printing, no argparse. lookup.py is the
front door the MCP server, batches and recorded evidence use to reach them. `main()` below
prints the same answers laid out for reading at a terminal; for JSON, or for a lookup it has no
command for, use lookup.py. Read-only; build.py owns writes.

A book is any name or code, and a passage may be one quoted word. Exits 0 found, 1 nothing
found, 2 bad request.

CLI examples:
    uv run python query.py word --strongs G680
    uv run python query.py word --lemma dikaiosune
    uv run python query.py concordance G4982 --book Mark
    uv run python query.py domain 23.136
    uv run python query.py verse Mark 5 27
    uv run python query.py passage "Romans 8:28-30"
    uv run python query.py search "on that day" --book Zechariah
    uv run python query.py verse Mark 5 27 --translation KJV
    uv run python query.py passage Mark 5 21 43
    uv run python query.py passage Mark 4 35 20 --end-chapter 5
    uv run python query.py crossref Mark 5 27
    uv run python query.py works
"""
import argparse
import difflib
import functools
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import bible_refs
import phrase as phrase_lib
import quotations
import source_catalog
import versification
from bible_refs import takes_book
from book_map import NUM_TO_OSIS

DB_PATH = Path(__file__).resolve().parent / "out" / "bible-text.db"
# The site's reading translation (sources.toml [reading_translation]): public domain, full Bible.
DEFAULT_TRANSLATION_WORK_ID = source_catalog.reading_translation()["work_id"]
_BOOK_ORDER = {code: num for num, code in NUM_TO_OSIS.items()}


def connect() -> sqlite3.Connection:
    """Open a read-only connection. Raises FileNotFoundError (not SystemExit) so callers
    other than the CLI -- the MCP server, a test, another script -- can catch it instead
    of the process being killed."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"{DB_PATH} not found -- run `uv run python build.py` first.")
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _resolve_work_id(conn: sqlite3.Connection, translation: str | None) -> str:
    """A translation code or work_id -> the work_id actually in the database.

    Resolved against `works` rather than by string convention. Guessing "scrollmapper-{code}"
    silently returned nothing for the five codes that live under a different prefix -- WEB among
    them, which is this repo's default English text: every lookup_verse(..., 'WEB') came back
    empty while the text sat in ebible-eng-web.
    """
    if not translation:
        return DEFAULT_TRANSLATION_WORK_ID
    if conn.execute("SELECT 1 FROM works WHERE work_id=?", (translation,)).fetchone():
        return translation
    # by translation_code, preferring a work that actually carries verses, then an open licence
    rows = conn.execute(
        "SELECT w.work_id FROM works w LEFT JOIN verses v ON v.work_id = w.work_id "
        "WHERE w.translation_code = ? COLLATE NOCASE "
        "GROUP BY w.work_id ORDER BY COUNT(v.rowid) = 0, w.license_tier != 'open', w.work_id",
        (translation,),
    ).fetchall()
    if rows:
        return rows[0]["work_id"]
    known = [r[0] for r in conn.execute("SELECT work_id FROM works")]
    close = [w for w in known if w.endswith(translation.lower())] or difflib.get_close_matches(
        translation.lower(), known, n=3)
    raise ValueError(
        f"{translation!r} is not a translation in bible-text.db (bible_works lists them)."
        + (f" Did you mean {' or '.join(close[:3])}?" if close else "")
        + " The ESV, NIV, NKJV, CSB, NASB, LSB and NLT are in study-notes.db only: use study_verse.")


# Works that tag words but hold no verse text, and the work whose text they tag. Asked for as a
# translation, the tagged work means "this text, with these tags".
TEXT_OF_TAGGED = {"macula-greek-sblgnt": "sblgnt", "macula-hebrew-wlc": "morphhb-wlc",
                  "lxx-lemmas": "ebible-grcbrent"}
_TAGGED_OF_TEXT = {"sblgnt": "macula-greek-sblgnt", "ebible-grcbrent": "lxx-lemmas"}


def _tagged_work(conn: sqlite3.Connection, work_id: str) -> str:
    """The morphology work a caller means, or ValueError. An id with no tagged words used to filter
    every row out and read as "this word never occurs"."""
    work_id = _TAGGED_OF_TEXT.get(work_id, work_id)
    if not conn.execute("SELECT 1 FROM morphology WHERE work_id=? LIMIT 1", (work_id,)).fetchone():
        raise ValueError(
            f"{work_id!r} has no word tagging. The tagged works are macula-greek-sblgnt (Greek New "
            f"Testament), macula-hebrew-wlc and morphhb-wlc (Hebrew), lxx-lemmas (Septuagint) and "
            f"the dss-* scrolls.")
    return work_id


# ---------------------------------------------------------------------------
# Lookup functions -- shared by the CLI below and mcp_server.py.
# ---------------------------------------------------------------------------

def _works_carrying(conn: sqlite3.Connection, book: str, limit: int = 6) -> str:
    """Which works hold a book, for a warning: the answer to a miss is usually another work."""
    works = [row[0] for row in conn.execute(
        "SELECT DISTINCT work_id FROM verses WHERE book=? ORDER BY work_id", (book,))]
    if not works:
        return f"No work in bible-text.db carries {book}."
    shown = ", ".join(works[:limit])
    more = f" and {len(works) - limit} more" if len(works) > limit else ""
    return f"{book} is in: {shown}{more}."


def _empty_result_reason(conn: sqlite3.Connection, work_id: str, book: str,
                          chapter: int | None = None, verse: int | None = None,
                          from_scheme: str = "english") -> str:
    """Why a verse or passage lookup found nothing, for a book and translation that both exist:
    the work does not carry the book (an NT-only Greek text), numbers the verse differently, or has
    no such verse. A bare empty list reads the same for all three."""
    has_any = conn.execute(
        "SELECT 1 FROM verses WHERE work_id=? AND book=? LIMIT 1", (work_id, book),
    ).fetchone()
    if not has_any:
        return f"{work_id} has no verses for {book} at all. {_works_carrying(conn, book)}"
    # The commonest cause of a miss in a book the work DOES carry is a versification mismatch, and
    # "check the reference" sends the caller looking for a typo that isn't there. uw-uhb numbers
    # verses the ULT's way and morphhb-wlc the Hebrew way, so Joel 2:28 is a real verse in one and
    # absent from the other; say which number to ask for instead of implying user error.
    if chapter is not None and verse is not None:
        target_scheme = _work_scheme(conn, work_id)
        if target_scheme == "masoretic" and from_scheme == "english":
            stated = _stated_alt_ref(conn, book, chapter, verse)
            if stated and conn.execute(
                "SELECT 1 FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                (work_id, book, stated["alt_chapter"], stated["alt_verse"]),
            ).fetchone():
                return (f"{work_id} uses masoretic versification. UHB records that "
                        f"{book} {chapter}:{verse} is {book} {stated['alt_chapter']}:"
                        f"{stated['alt_verse']} in Hebrew numbering -- ask for that reference.")
        if target_scheme != from_scheme:
            ref = _move(conn, book, chapter, verse, from_scheme, target_scheme)
            if ref is not None:
                a_book, a_chapter, a_verse = ref
                exists = conn.execute(
                    "SELECT 1 FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                    (work_id, a_book, a_chapter, a_verse),
                ).fetchone()
                if exists:
                    return (f"{work_id} uses {target_scheme} versification, where "
                            f"{book} {chapter}:{verse} ({from_scheme}) is "
                            f"{a_book} {a_chapter}:{a_verse}. Ask for that reference, or use "
                            f"`query.py parallel` to resolve it work to work.")
    missing = missing_reference(conn, book, chapter, verse, from_scheme) if chapter else None
    return missing or f"{book} exists in {work_id}, but not at the chapter/verse given -- check the reference."


def missing_reference(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                      scheme: str = "english") -> str | None:
    """Why a reference exists in no work numbered this way, or None if one has it.

    Asked only after a lookup finds nothing: "no cross-references" for Romans 17:1 is a mistyped
    reference, and used to look the same as a verse that has none.
    """
    works = "work_id IN (SELECT work_id FROM works WHERE versification=?)"
    last = conn.execute(f"SELECT MAX(chapter) FROM verses WHERE book=? AND {works}",
                        (book, scheme)).fetchone()[0]
    if last is None:
        return None  # no work in this scheme carries the book, so nothing can be said
    if not 1 <= chapter <= last:
        return f"{book} has {last} chapter{'s' if last > 1 else ''}; there is no chapter {chapter}."
    if verse is not None:
        final = conn.execute(f"SELECT MAX(verse) FROM verses WHERE book=? AND chapter=? AND {works}",
                             (book, chapter, scheme)).fetchone()[0]
        if final and not 1 <= verse <= final:
            return f"{book} {chapter} has {final} verses; there is no verse {verse}."
    return None

# Strong's numbers are stored bare (schema.sql explains why), so G1242 and H1242 are the same
# string in the table -- diatheke and boqer, "covenant" and "morning". A prefixed query therefore
# has to filter by the work's language or it silently mixes the testaments' numbering. The
# collision was always there; adding 566k Strong's-tagged Septuagint rows made it loud.
_STRONGS_LANGUAGES = {"G": ("grc",), "H": ("heb", "hbo")}


def _strongs_filter(strongs: str) -> tuple[str, list]:
    """(WHERE clause, params) restricting a Strong's lookup to the language its prefix names.

    Returned as a bare clause for the caller's `where` list rather than as SQL to append, because
    appending it after the other clauses while inserting its parameters before them binds every
    placeholder to the wrong value -- 'Matt' went to the language subquery and 'grc' to `book = ?`,
    and the lookup silently returned nothing. Clause and params have to move together.
    """
    languages = _STRONGS_LANGUAGES.get(strongs[:1].upper()) if strongs[:1].isalpha() else None
    if not languages:
        return "", []
    placeholders = ",".join("?" * len(languages))
    return (f"work_id IN (SELECT work_id FROM works WHERE language IN ({placeholders}))",
            list(languages))


# The same number is stored three ways, one per source: MACULA Hebrew zero-pads it ("0530"),
# the Westminster Leningrad morphology prefixes the particles it carries ("b/530", "c/d/530") and
# spaces a sense letter ("2530 a"), and MACULA and the LXX append the letter bare ("0539a"). An exact
# string match on "530" found none of the first and only a third of the second, so H530 counted 0
# in MACULA and 15 of 34 in the WLC while the pop-up, which parses the id, said 49.
_STORED_STRONGS = re.compile(r"(?:[a-z]/)*0*(\d+)(?: ?([a-zA-Z]))?")


def parse_strongs_id(raw: str | None) -> tuple[int, str] | None:
    """(number, sense letter or "") for a stored strongs_id, or None for a compound
    ("1537+4053", "1886a|0725") -- one word carrying several numbers is left out of every count,
    as export_popups.py leaves it out of the pop-up's."""
    m = _STORED_STRONGS.fullmatch(raw or "")
    return (int(m[1]), m[2] or "") if m else None


def _require_same_language(conn: sqlite3.Connection, strongs: str, work_id: str) -> None:
    languages = _STRONGS_LANGUAGES.get(strongs[:1].upper())
    language = conn.execute("SELECT language FROM works WHERE work_id=?", (work_id,)).fetchone()[0]
    if languages and language not in languages:
        raise ValueError(f"{strongs} is a {'Greek' if 'grc' in languages else 'Hebrew'} number and "
                         f"{work_id} is not a text in that language.")


GREEK = "macula-greek-sblgnt"


def greek_numbers(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Each New Testament word with the number whose dictionary card it should open: its form's own, where
    Strong gave the form one (ἦν, G2258), and otherwise its dictionary word's. MACULA's number alone
    sends δεῖ, "must", to "bind".

    Strong's 848 is the Textus Receptus' αὑτοῦ, "of himself"; MACULA has it on αὐτούς and αὐτήν, "them" and "her".
    """
    return conn.execute(
        "WITH words AS (SELECT DISTINCT word_id FROM word_ids WHERE work_id=:work) "
        "SELECT book, chapter, verse, surface_form, lemma, morph_code, CASE "
        "  WHEN strongs_id GLOB '[0-9]*' AND strongs_id NOT GLOB '*[^0-9]*' AND CAST(strongs_id AS INTEGER) "
        "    NOT IN (0, 848) AND 'G' || CAST(strongs_id AS INTEGER) NOT IN words THEN 'G' || CAST(strongs_id AS INTEGER) "
        "  ELSE word_id END AS number "
        "FROM morphology JOIN word_ids USING (work_id, book, chapter, verse, word_position) "
        "WHERE work_id=:work ORDER BY morphology.rowid", {"work": GREEK}).fetchall()


def _strongs_rows(conn: sqlite3.Connection, strongs: str, columns: str, where: list[str],
                  params: list) -> list[dict]:
    """Morphology rows carrying one Strong's number, however each source stores it.

    A plain query ("H539") counts plain rows only, and falls back to a work's lettered rows when
    that work has no plain ones -- the rule export_popups.py applies, because MACULA's letters are
    not always senses of the plain word (0539a is "foster-father", a sense of H539; 0001b is the
    Aramaic emphatic ending, nothing to do with H1). A lettered query ("H539a") matches that letter.

    MACULA's Greek is read by word_ids instead. Its numbers follow the form, so G1510 found 138 of the
    2,458 uses of "to be", and they file δεῖ under G1210, so "must" was counted as "bind". The number
    of one form (G2258, ἦν) still finds that form.
    """
    wanted = parse_strongs_id(strongs.lstrip("GHgh"))
    if wanted is None:
        raise ValueError(f"not a Strong's number: {strongs!r}")
    number, letter = wanted
    by_word = [] if letter or strongs[:1] in "Hh" else [dict(r) for r in conn.execute(
        f"SELECT {columns} FROM word_ids CROSS JOIN morphology USING (work_id, book, chapter, verse, word_position) "
        f"WHERE {' AND '.join(['word_id = ?', 'work_id = ?', *where])} ORDER BY work_id, book, chapter, verse",
        [f"G{number}", GREEK, *params])]
    # a cheap substring prefilter; the parse below makes it exact
    where = ["strongs_id LIKE ?", *where]
    params = [f"%{number}%", *params]
    language_clause, language_params = _strongs_filter(strongs)
    if language_clause:
        where.append(language_clause)
        params.extend(language_params)
    matched = []
    for row in conn.execute(
            f"SELECT {columns}, strongs_id AS _stored FROM morphology WHERE {' AND '.join(where)} "
            f"ORDER BY work_id, book, chapter, verse", params):
        parsed = parse_strongs_id(row["_stored"])
        if parsed and parsed[0] == number and (not letter or parsed[1].lower() == letter.lower()):
            matched.append((parsed[1], dict(row)))
    if not letter:
        with_plain = {r["work_id"] for sense, r in matched if not sense}
        matched = [(sense, r) for sense, r in matched
                   if not sense or r["work_id"] not in with_plain]
    for _, r in matched:
        del r["_stored"]
    if by_word:
        return [r for _, r in matched if r["work_id"] != GREEK] + by_word
    return [r for _, r in matched]


_PUNCT = "·,.;:!?()[]{}\u2019\u2018\u201c\u201d\u00b7\u037e\u2014\u2013-\u02bc\u1fbd"


def _strip_accents(text: str) -> str:
    """Letters only, accents and breathings removed — so a lemma cited with accents still matches
    running text that points it differently."""
    decomposed = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def lemma_sanity_warning(conn: sqlite3.Connection, lemma: str, book: str | None,
                          found: int) -> str | None:
    """Flag a lemma count that the verse text contradicts.

    Written after a real miss. `lemma='δεῖ'` returns ONE row for the whole of John, because MACULA
    files most occurrences under δέω and only two under δεῖ — so a study reported that John uses
    "must" once, when the string is there ten times. The query was correct SQL and the answer was
    nonsense, and nothing said so.

    The check is a disagreement, not a threshold: count the verses whose text actually contains the
    lemma's own letters, and compare. If the text has it far more often than the morphology does,
    the lemma is normalised under some other head and the count is an artefact. Accent-insensitive,
    because a lemma is cited with accents and the running text may point them differently.
    """
    if not lemma or len(lemma) < 2:
        return None
    bare = _strip_accents(lemma)
    # Compare like with like. The morphology table annotates exactly two texts, so the text scan has
    # to run over those two and no others: counting every Greek work in `verses` multiplies the hit
    # count by the number of editions held and makes the ratio measure the corpus, not the lemma.
    # That bug was in the first cut of this function and reported 50 verses of John for δεῖ.
    where = ["work_id IN ('sblgnt', 'morphhb-wlc')"]
    params: list = []
    if book:
        where.append("book = ?")
        params.append(book)
    hits = 0
    for (text,) in conn.execute(f"SELECT text FROM verses WHERE {' AND '.join(where)}", params):
        # whole words, not substrings: δει sits inside οὐδείς and εἶδεν, and a substring test
        # reported 379 verses of John for a lemma that is actually there nine times
        if bare in {w.strip(_PUNCT) for w in _strip_accents(text).split()}:
            hits += 1
    # one or two stray matches prove nothing; a wide gap does
    if hits >= 5 and hits >= found * 3:
        where_book = f" in {book}" if book else ""
        return (f"lemma '{lemma}' returns {found} morphology row(s){where_book}, but the string "
                f"appears in {hits} verses of the original-language text. The lemma is probably "
                f"normalised under a different head — MACULA files δεῖ under δέω, for instance. "
                f"Check before quoting this count.")
    return None


@takes_book
def lookup_word(conn: sqlite3.Connection, strongs: str | None = None, lemma: str | None = None,
                 book: str | None = None, work_id: str | None = None) -> list[dict]:
    """Every occurrence of a Strong's number or lemma, across the Greek/Hebrew morphology sources."""
    if not strongs and not lemma:
        raise ValueError("word lookup needs strongs or lemma")
    columns = "work_id, book, chapter, verse, surface_form, lemma, strongs_id, gloss, domain_code"
    where, params = [], []
    if lemma:
        where.append("lemma = ?")
        params.append(lemma)
    if book:
        where.append("book = ?")
        params.append(book)
    if work_id:
        where.append("work_id = ?")
        params.append(_tagged_work(conn, work_id))
    if strongs:
        return _strongs_rows(conn, strongs, columns, where, params)
    spellings = _lemmas_like(conn, lemma)
    where[0] = f"lemma IN ({','.join('?' * len(spellings))})"
    rows = conn.execute(
        f"SELECT {columns} FROM morphology WHERE {' AND '.join(where)} "
        f"ORDER BY work_id, book, chapter, verse",
        spellings + params[1:],
    ).fetchall()
    return [dict(r) for r in rows]


_HOMOGRAPH = re.compile(r"_\d+$")  # the scrolls file בֵּן as בֵּן_1


@functools.lru_cache(maxsize=2)
def _lemmas_on_file(database: str) -> list[tuple[str, str, str, bool]]:
    """(lemma, its spelling, its letters, whether it has points or accents) for every lemma. Kept,
    because finding them reads the whole table (0.5s) and the database does not change."""
    conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        lemmas = [r[0] for r in conn.execute("SELECT DISTINCT lemma FROM morphology WHERE lemma IS NOT NULL")]
    finally:
        conn.close()
    forms = [(lemma, _HOMOGRAPH.sub("", lemma)) for lemma in lemmas]
    return [(lemma, phrase_lib.spelling(word), phrase_lib.letters(word),
             phrase_lib.spelling(word) != phrase_lib.letters(word)) for lemma, word in forms]


def _lemmas_like(conn: sqlite3.Connection, lemma: str) -> list[str]:
    """Every way the sources file this word. MACULA writes ἀγάπη and the Septuagint tagging αγαπη, so
    an exact match found one testament and dropped the other without a word. Accents typed are held
    to where the source has them; typed without, the letters decide."""
    on_file = _lemmas_on_file(conn.execute("PRAGMA database_list").fetchone()["file"])
    spelling, letters = phrase_lib.spelling(lemma), phrase_lib.letters(lemma)
    found = [word for word, its_spelling, its_letters, marked in on_file
             if its_spelling == spelling
             or (its_letters == letters and (spelling == letters or not marked))]
    return found or [word for word, _, its_letters, _ in on_file if its_letters == letters] or [lemma]


@takes_book
def lookup_word_annotated(conn: sqlite3.Connection, strongs: str | None = None,
                          lemma: str | None = None, book: str | None = None,
                          work_id: str | None = None) -> list[dict]:
    """lookup_word, with a lemma-count sanity warning prepended when one applies.

    This composition used to live in mcp_server.py, which meant the MCP tool and any other caller
    could disagree about whether the warning appeared. It belongs here for the same reason every
    other lookup does: one source of truth, so the CLI, the MCP tool and research_batch cannot
    drift. The warning arrives as a row rather than an exception because the caller still wants the
    data -- a count that is an artefact of lemma normalisation looks exactly like a real one.
    """
    rows = lookup_word(conn, strongs=strongs, lemma=lemma, book=book, work_id=work_id)
    if lemma:
        found = len(rows)
        spellings = Counter(_HOMOGRAPH.sub("", unicodedata.normalize("NFC", r["lemma"])) for r in rows)
        # the Septuagint's unaccented form is the same word again, and not another one
        spellings = Counter({w: n for w, n in spellings.items() if phrase_lib.spelling(w) != phrase_lib.letters(w)})
        if len({phrase_lib.spelling(w) for w in spellings}) > 1:
            rows = [{"warning": f"{lemma!r} fits several words: "
                     + ", ".join(f"{word} ({n})" for word, n in spellings.most_common())
                     + ". Type its vowels or accents, or use a Strong's number, for one of them."}] + rows
        warning = lemma_sanity_warning(conn, lemma, book, found)
        if warning:
            return [{"warning": warning}] + rows
    return rows


@takes_book
def lookup_concordance(conn: sqlite3.Connection, strongs: str, book: str | None = None,
                        work_id: str | None = None, count_only: bool = False) -> list[dict]:
    """Every occurrence of one Strong's number -- the word-study-method.md 'concord across
    the corpus' step, without hand-writing the GROUP BY each time.

    count_only=True returns one count per source, for a bare frequency claim ("basileia occurs N
    times in the New Testament"). The sources are never added together: two of them tag the same
    Hebrew text, so a single total gave H2617 as 492 when each counts about 245, and G932's 581
    was 419 in the Septuagint plus 162 in the New Testament."""
    where, params = [], []
    if book:
        where.append("book = ?")
        params.append(book)
    if work_id:
        work_id = _tagged_work(conn, work_id)
        _require_same_language(conn, strongs, work_id)
        where.append("work_id = ?")
        params.append(work_id)
    rows = _strongs_rows(conn, strongs, "work_id, book, chapter, verse, gloss", where, params)
    if count_only:
        counts = Counter(r["work_id"] for r in rows) or {work_id: 0}
        return [{"strongs_id": strongs, "book": book, "work_id": work, "count": count}
                for work, count in counts.items()]
    return rows


@takes_book
def lookup_search(conn: sqlite3.Connection, phrase: str, translation: str | None = None,
                  book: str | None = None, limit: int = 50) -> dict[str, object]:
    """Every verse of one translation containing an exact wording, with totals by book.

    For a claim about English (or Greek or Hebrew) wording: "'on that day' occurs N times in
    Zechariah". Counts belong to the translation searched; for a claim about the original, use
    lookup_concordance. A phrase running across a verse break is not found.
    """
    wanted = phrase_lib.Phrase(phrase)
    work_id = _resolve_work_id(conn, translation)
    work_id = TEXT_OF_TAGGED.get(work_id, work_id)
    sql, params = "SELECT book, chapter, verse, text FROM verses WHERE work_id=? AND text LIKE ?", [work_id, wanted.like]
    if book:
        sql += " AND book=?"
        params.append(book)
    matches = [{**dict(r), "count": n} for r in conn.execute(sql, params) if (n := wanted.count(r["text"]))]
    return phrase_lib.summarise(phrase, work_id, matches, limit, lambda b: _BOOK_ORDER.get(b, 99))


def lookup_domain(conn: sqlite3.Connection, code: str) -> list[dict]:
    """Every word sharing a Louw-Nida (Greek) or SDBH lexdomain (Hebrew) code -- the
    semantic-domain cross-check step in word-study-method.md."""
    rows = conn.execute(
        "SELECT DISTINCT work_id, lemma, gloss, strongs_id FROM morphology "
        "WHERE domain_code = ? OR domain_code LIKE ? OR domain_code LIKE ? "
        "ORDER BY work_id, lemma",
        (code, f"{code} %", f"% {code}%"),
    ).fetchall()
    return [dict(r) for r in rows]


@takes_book
def lookup_syntax(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                   work_id: str | None = None) -> dict[str, object]:
    """Clause-level syntax and coreference for one verse, from the MACULA annotation.

    Answers the questions morphology alone can't: which word is the subject, which the object, what
    an implicit subject actually refers to, what a pronoun points back at, and (Hebrew) whether a
    noun is in construct and which conjugation a verb is.

    Each word's subject_ref/referent pointer is resolved to the word it names -- including across
    verses, which is the common case for a pronoun or an implicit subject whose antecedent sits in an
    earlier verse. An unresolved pointer means the target is outside this corpus's annotation, not
    that the reference is broken.
    """
    if work_id:
        work_id = _tagged_work(conn, work_id)
    rows = conn.execute(
        "SELECT work_id, word_position, surface_form, lemma, gloss, node_id, word_class, "
        "syntactic_role, sub_type, state, frame, subject_ref, referent FROM morphology "
        "WHERE book=? AND chapter=? AND verse=? AND node_id IS NOT NULL "
        + ("AND work_id=? " if work_id else "")
        + "ORDER BY work_id, word_position",
        (book, chapter, verse, work_id) if work_id else (book, chapter, verse),
    ).fetchall()

    words = [dict(r) for r in rows]
    # Pointers are space-separated and may name several nodes (a plural subject, a pronoun with more
    # than one antecedent), so every pointer resolves to a *list*, even when it holds one id.
    wanted = {
        (w["work_id"], node)
        for w in words for p in ("subject_ref", "referent") if w[p] for node in w[p].split()
    }
    targets: dict[tuple[str, str], dict] = {}
    for wid, node in wanted:
        hit = conn.execute(
            "SELECT book, chapter, verse, surface_form, gloss FROM morphology "
            "WHERE work_id=? AND node_id=? LIMIT 1", (wid, node),
        ).fetchone()
        if hit:
            targets[(wid, node)] = dict(hit)

    for w in words:
        for pointer, label in (("subject_ref", "subject"), ("referent", "refers_to")):
            if not w[pointer]:
                continue
            nodes = w[pointer].split()
            found = [targets[(w["work_id"], n)] for n in nodes if (w["work_id"], n) in targets]
            w[label] = found
            if len(found) < len(nodes):
                w[f"{label}_unresolved"] = len(nodes) - len(found)

    result: dict[str, object] = {
        "book": book, "chapter": chapter, "verse": verse, "words": words,
    }
    if not words:
        result["warning"] = (
            "No MACULA syntax rows for this verse. MACULA covers the Hebrew OT (macula-hebrew-wlc) "
            "and Greek NT (macula-greek-sblgnt) only -- there is no syntax annotation for English "
            "translations. If the reference is inside that range, the verse may simply be unannotated."
        )
    return result


def _work_scheme(conn: sqlite3.Connection, work_id: str) -> str:
    row = conn.execute("SELECT versification FROM works WHERE work_id=?", (work_id,)).fetchone()
    return row["versification"] if row else "english"


# The work whose verse counts stand for a scheme when the caller names no work.
_SCHEME_WORK = {"english": "berean-bsb", "masoretic": "morphhb-wlc", "lxx": "ebible-grcbrent"}


def _move(conn: sqlite3.Connection, book: str, chapter: int, verse: int, from_scheme: str,
          to_scheme: str, from_work: str | None = None) -> tuple[str, int, int] | None:
    """One verse moved between schemes, psalm titles included. None means no counterpart.

    versification.align() moves the chapter and deliberately not the verse (see its SCOPE note), so
    on its own it put English Psalm 22:18 at Hebrew 22:18 -- "I count all my bones" -- when the
    garments verse is Hebrew 22:19, and every verse-level lookup that trusted it read the verse
    before in every psalm with a title. The shift is measured between two works' verse counts, as
    lookup_parallel does, because which English editions count the title is per digitisation.
    It sits between english and masoretic only: the lxx numbers a psalm's verses as the Hebrew
    does, so an lxx move goes through masoretic and changes the chapter alone.
    """
    if from_scheme not in versification.SCHEMES:
        raise ValueError(f"unknown numbering {from_scheme!r}; it is one of {', '.join(versification.SCHEMES)}")
    if from_scheme == to_scheme:
        return (book, chapter, verse)
    if book != "Ps":
        return versification.align(book, chapter, verse, from_scheme, to_scheme)
    if from_scheme == "lxx":
        hebrew = versification.align(book, chapter, verse, "lxx", "masoretic")
        if hebrew is None or to_scheme == "masoretic":
            return hebrew
        return _move(conn, *hebrew, "masoretic", to_scheme)
    if to_scheme == "lxx":
        hebrew = _move(conn, book, chapter, verse, from_scheme, "masoretic", from_work)
        return hebrew and versification.align(*hebrew, "masoretic", "lxx")
    # UHB states the Hebrew number per verse (versification_map), which also catches the chapters a
    # count cannot: Psalm 13 has six verses in both, yet English 13:5-6 is Hebrew 13:6. Its numbers
    # are the standard English ones, so they hold only for a work that counts the chapter that way.
    standard = from_work is None or from_scheme != "english" or (
        _chapter_verse_count(conn, from_work, book, chapter)
        == _chapter_verse_count(conn, _SCHEME_WORK["english"], book, chapter))
    if standard:
        stated = conn.execute(
            "SELECT book, alt_chapter, alt_verse FROM versification_map WHERE book=? AND chapter=? "
            "AND verse=? AND source IN ('explicit', 'verse+verified') LIMIT 1"
            if from_scheme == "english" else
            "SELECT book, chapter, verse FROM versification_map WHERE book=? AND alt_chapter=? "
            "AND alt_verse=? AND verse > 0 AND source IN ('explicit', 'verse+verified') "
            "ORDER BY chapter, verse LIMIT 1",
            (book, chapter, verse)).fetchone()
        if stated:
            return tuple(stated)
    ref = versification.align(book, chapter, verse, from_scheme, to_scheme)
    if ref is None:
        return None
    offset = versification.superscription_offset(
        _chapter_verse_count(conn, from_work or _SCHEME_WORK[from_scheme], book, chapter),
        _chapter_verse_count(conn, _SCHEME_WORK[to_scheme], ref[0], ref[1]))
    # a Hebrew title verse (Psalm 51:1-2) has no English verse of its own
    return (ref[0], ref[1], ref[2] - offset) if ref[2] - offset >= 1 else None


def _aligned_refs(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                   from_scheme: str, from_work: str | None = None) -> dict[str, tuple[str, int, int]]:
    """This reference expressed in every versification scheme present in the database. A scheme is
    absent from the result when it has no counterpart for the verse (LXX Psalm 151, say). Pass the
    work the reference was read from, so a psalm's title is counted the way that work counts it."""
    schemes = [r[0] for r in conn.execute("SELECT DISTINCT versification FROM works")]
    resolved = {}
    for scheme in schemes:
        ref = _move(conn, book, chapter, verse, from_scheme, scheme, from_work)
        if ref is not None:
            resolved[scheme] = ref
    return resolved


def _stated_alt_ref(conn: sqlite3.Connection, book: str, chapter: int, verse: int):
    """The Hebrew reference UHB itself records for this verse, or None.

    Preferred over `versification.align()` wherever it exists, because the verse is stated per verse
    by the source rather than inferred from two works' verse counts, and the chapter is checked
    against the WLC text rather than assumed. `source` says which: 'explicit' and 'verse+verified'
    are both checked, 'verse+unverified' is not. Measured against morphhb-wlc it lands
    on the right verse for 2,014 of 2,027 rows, where align() alone manages 173 -- and it is the only
    thing here that gets English Jonah 1:17 to Hebrew 2:1 or English Job 41:2 to Hebrew 40:26.
    """
    row = conn.execute(
        "SELECT alt_chapter, alt_verse, source FROM versification_map "
        "WHERE book=? AND chapter=? AND verse=? LIMIT 1", (book, chapter, verse),
    ).fetchone()
    return dict(row) if row else None


def _stated_english_ref(conn: sqlite3.Connection, book: str, chapter: int, verse: int):
    """The reverse: given a Hebrew (masoretic) reference, the English number UHB gives it."""
    row = conn.execute(
        "SELECT chapter, verse FROM versification_map "
        "WHERE book=? AND alt_chapter=? AND alt_verse=? LIMIT 1", (book, chapter, verse),
    ).fetchone()
    return dict(row) if row else None


_LAST_VERSE = 999  # past the longest chapter: "to the end"


def _english_span(conn: sqlite3.Connection, work_id: str, rows: list, book: str) -> dict[str, str]:
    """Which English verses a Hebrew or Greek passage is, where the numbers differ. Psalm 23 of the
    Septuagint is English Psalm 24, and nothing in the text says so."""
    scheme = _work_scheme(conn, work_id)
    if scheme == "english" or not rows:
        return {}
    asked = [(book, r["chapter"], r["verse"]) for r in (rows[0], rows[-1])]
    english = [_move(conn, *ref, scheme, "english", work_id) for ref in asked]
    if english == asked:
        return {}
    first, last = ("no verse of its own" if ref is None else "{} {}:{}".format(*ref) for ref in english)
    return {"numbering": scheme, "english_reference": first if first == last else f"{first} to {last}"}


@takes_book
def lookup_verse(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                  translation: str | None = None) -> dict[str, object]:
    """Translation text plus every morphology row and note for one verse -- the single most
    common per-verse lookup when drafting a study."""
    work_id = _resolve_work_id(conn, translation)
    tagged_by = work_id if work_id in TEXT_OF_TAGGED else None
    work_id = TEXT_OF_TAGGED.get(work_id, work_id)
    scheme = _work_scheme(conn, work_id)
    verse_row = conn.execute(
        "SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
        (work_id, book, chapter, verse),
    ).fetchone()

    # The reference is read in the requested work's own scheme, so morphology and notes have to be
    # fetched at whatever that verse is called in THEIR scheme. Querying them at the caller's
    # numbers silently pairs an English verse with a different Hebrew one: ask for Joel 3:1 in an
    # English work and the unaligned query returns the morphology of Hebrew Joel 3:1, which is
    # English Joel 2:28 -- the Acts 2 verse, not the one asked for.
    aligned = _aligned_refs(conn, book, chapter, verse, scheme, work_id)
    morph_rows, notes = [], []
    for other_scheme, (a_book, a_chapter, a_verse) in aligned.items():
        morph_rows += conn.execute(
            "SELECT m.work_id, m.word_position, m.surface_form, m.lemma, m.strongs_id, m.gloss, "
            "m.domain_code FROM morphology m JOIN works w ON w.work_id = m.work_id "
            "WHERE w.versification=? AND m.book=? AND m.chapter=? AND m.verse=? "
            + ("AND m.work_id=? " if tagged_by else "") + "ORDER BY m.work_id, m.word_position",
            (other_scheme, a_book, a_chapter, a_verse, *([tagged_by] if tagged_by else [])),
        ).fetchall()
        notes += conn.execute(
            "SELECT n.work_id, n.text FROM notes n JOIN works w ON w.work_id = n.work_id "
            "WHERE w.versification=? AND n.book=? AND n.chapter=? AND n.verse=?",
            (other_scheme, a_book, a_chapter, a_verse),
        ).fetchall()

    result = {
        "book": book, "chapter": chapter, "verse": verse, "work_id": work_id,
        "versification": scheme,
        "text": verse_row["text"] if verse_row else None,
        "morphology": [dict(r) for r in morph_rows],
        "notes": [dict(r) for r in notes],
    }
    # only worth reporting when the reference actually moves
    realigned = {s: r for s, r in aligned.items() if s != scheme and r != (book, chapter, verse)}
    if realigned:
        result["aligned_references"] = {
            s: f"{b} {c}:{v}" for s, (b, c, v) in realigned.items()
        }
    # A stated mapping beats an inferred one, and disagreements are worth showing rather than
    # silently preferring one -- they mark the verses where the scheme map is wrong.
    stated = _stated_alt_ref(conn, book, chapter, verse) if scheme == "english" else None
    if stated:
        result["stated_hebrew_reference"] = (
            f"{book} {stated['alt_chapter']}:{stated['alt_verse']}")
        result["stated_hebrew_source"] = stated["source"]
    if verse_row is None:
        result["warning"] = _empty_result_reason(conn, work_id, book, chapter, verse, scheme)
    return result


@takes_book
def lookup_passage(conn: sqlite3.Connection, book: str, chapter: int, verse_start: int | None = None,
                    verse_end: int | None = None, end_chapter: int | None = None, translation: str | None = None,
                    include_notes: bool = False) -> dict[str, object]:
    """Translation text for a verse range -- for studying a pericope without N separate
    verse lookups. Text only unless include_notes is set, to keep the common case cheap. Without
    verse_start it reads the whole chapter; with verse_start alone, that one verse."""
    end_chapter = end_chapter or chapter
    if verse_end is None:
        verse_end = verse_start if verse_start and end_chapter == chapter else _LAST_VERSE
    verse_start = verse_start or 1
    work_id = _resolve_work_id(conn, translation)
    work_id = TEXT_OF_TAGGED.get(work_id, work_id)
    rows = conn.execute(
        "SELECT chapter, verse, text FROM verses WHERE work_id=? AND book=? AND "
        "(chapter > ? OR (chapter = ? AND verse >= ?)) AND "
        "(chapter < ? OR (chapter = ? AND verse <= ?)) "
        "ORDER BY chapter, verse",
        (work_id, book, chapter, chapter, verse_start, end_chapter, end_chapter, verse_end),
    ).fetchall()
    result = {
        "book": book, "start_chapter": chapter, "start_verse": verse_start, "end_chapter": end_chapter,
        "end_verse": rows[-1]["verse"] if rows and verse_end == _LAST_VERSE else verse_end,
        "work_id": work_id,
        **_english_span(conn, work_id, rows, book),
        "verses": [dict(r) for r in rows],
    }
    if not rows:
        result["warning"] = _empty_result_reason(conn, work_id, book, chapter, verse_start,
                                                 _work_scheme(conn, work_id))
    if include_notes:
        notes = conn.execute(
            "SELECT work_id, chapter, verse, text FROM notes WHERE book=? AND "
            "(chapter > ? OR (chapter = ? AND verse >= ?)) AND "
            "(chapter < ? OR (chapter = ? AND verse <= ?)) "
            "ORDER BY chapter, verse",
            (book, chapter, chapter, verse_start, end_chapter, end_chapter, verse_end),
        ).fetchall()
        result["notes"] = [dict(r) for r in notes]
    return result


def _span_text(book: str, chapter: int, verse: int, end_chapter: int, end_verse: int) -> str:
    """'Rom 8:28', 'Rom 5:3-5' or 'John 7:53-8:11'."""
    if (chapter, verse) == (end_chapter, end_verse):
        return f"{book} {chapter}:{verse}"
    return f"{book} {chapter}:{verse}-{end_verse if end_chapter == chapter else f'{end_chapter}:{end_verse}'}"


@takes_book
def lookup_crossref(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                    verse_end: int | None = None, end_chapter: int | None = None, min_votes: int = 0,
                    limit: int = 20, from_scheme: str = "english") -> dict[str, object]:
    """Cross-references for a verse, a passage or a whole chapter (OpenBible.info), in both directions.

    `links_from` are the passages this one points to, `links_to` the verses elsewhere that point
    here, each highest-voted first and up to `limit`; `found` counts them all. A link between two
    verses of the passage itself is left out. In a passage, `verses` says which of its verses a link
    belongs to; in links_to, `names` is given where the link is to a wider or narrower range.

    The data is numbered in the english scheme, so a reference read off a Hebrew or Septuagint text
    has to be moved first: from_scheme='masoretic' for Joel 3:1 out of the WLC gives the links for
    english Joel 2:28, which is the verse it is.
    """
    end_chapter = end_chapter or chapter
    if verse_end is None:
        numbered_in = ENGLISH_WORK if from_scheme == "english" else ORIGINAL_WORK[from_scheme]
        verse_end = verse if verse and end_chapter == chapter else (
            _chapter_verse_count(conn, numbered_in, book, end_chapter) or _LAST_VERSE)
    first = _move(conn, book, chapter, verse or 1, from_scheme, "english")
    last = _move(conn, book, end_chapter, verse_end, from_scheme, "english")
    if first is None or last is None:
        return {"links_from": [], "links_to": []}
    book, start, end = first[0], first[1:], last[1:]
    asked = _span_text(book, *start, *end)
    inside = "to_book = ? AND (to_chapter, to_verse_start) >= (?, ?) AND (to_chapter_end, to_verse_end) <= (?, ?)"
    span = (book, *start, *end)

    pointing_out: dict[tuple, dict] = {}
    for r in conn.execute(
            "SELECT * FROM cross_references WHERE from_book = ? AND (from_chapter, from_verse) >= (?, ?) "
            f"AND (from_chapter, from_verse) <= (?, ?) AND votes >= ? AND NOT ({inside}) "
            "ORDER BY votes DESC, from_chapter, from_verse", (*span, min_votes, *span)):
        target = _span_text(r["to_book"], r["to_chapter"], r["to_verse_start"], r["to_chapter_end"], r["to_verse_end"])
        link = pointing_out.setdefault((target, r["work_id"]), {
            "reference": target, "votes": r["votes"], "work_id": r["work_id"], "verses": []})
        link["verses"].append(f"{r['from_chapter']}:{r['from_verse']}")

    pointing_in: dict[tuple, dict] = {}
    for r in conn.execute(
            "SELECT * FROM cross_references WHERE to_book = ? AND to_chapter <= ? AND to_chapter_end >= ? "
            "AND (to_chapter, to_verse_start) <= (?, ?) AND (to_chapter_end, to_verse_end) >= (?, ?) AND votes >= ? "
            "AND NOT (from_book = ? AND (from_chapter, from_verse) >= (?, ?) AND (from_chapter, from_verse) <= (?, ?)) "
            "ORDER BY votes DESC, from_chapter, from_verse",
            (book, end[0], start[0], *end, *start, min_votes, *span)):
        source = f"{r['from_book']} {r['from_chapter']}:{r['from_verse']}"
        link = pointing_in.setdefault((source, r["work_id"]), {
            "reference": source, "votes": r["votes"], "work_id": r["work_id"], "names": []})
        link["names"].append(_span_text(book, r["to_chapter"], r["to_verse_start"], r["to_chapter_end"], r["to_verse_end"]))

    for link in pointing_out.values():
        if start == end:
            del link["verses"]
    for link in pointing_in.values():
        if link["names"] == [asked]:
            del link["names"]
    return {"reference": asked, "found": {"links_from": len(pointing_out), "links_to": len(pointing_in)},
            "links_from": list(pointing_out.values())[:limit], "links_to": list(pointing_in.values())[:limit]}


def _chapter_verse_count(conn: sqlite3.Connection, work_id: str, book: str, chapter: int) -> int | None:
    row = conn.execute(
        "SELECT COUNT(*) n FROM verses WHERE work_id=? AND book=? AND chapter=?", (work_id, book, chapter)
    ).fetchone()
    return row["n"] or None


@takes_book
def lookup_parallel(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                    target: str, source: str | None = None) -> dict[str, object]:
    """The same verse in another work, aligned in both directions a reference can move.

    versification.align() handles the chapter, which is a property of the scheme. The verse needs
    a second step it cannot do: Hebrew and Greek count a psalm's superscription as verse 1 and most
    English editions don't, and whether a given edition does is a per-digitisation choice rather
    than a scheme rule -- scrollmapper-KJV counts them, ebible-eng-web doesn't. So the offset is
    MEASURED between the two works actually named, from the verse counts already in the database.

    Validated against 60 New Testament quotations of the Psalms, anchored independently on both the
    Greek (NT against the LXX) and the English (NT against an English psalter): the measured offset
    reproduces the true verse in every one. Without it, Hebrews 10:5's source resolved to LXX Psalm
    39:6 when the verse it quotes is 39:7.
    """
    src = _resolve_work_id(conn, source)
    tgt = _resolve_work_id(conn, target)
    aligned = versification.align(book, chapter, verse,
                                  _work_scheme(conn, src), _work_scheme(conn, tgt))
    result: dict[str, object] = {
        "source": f"{book} {chapter}:{verse}", "source_work": src, "target_work": tgt,
    }
    if aligned is None:
        result["warning"] = f"{tgt} has no counterpart for {book} {chapter}:{verse}"
        return result
    a_book, a_chapter, a_verse = aligned

    src_n = _chapter_verse_count(conn, src, book, chapter)
    tgt_n = _chapter_verse_count(conn, tgt, a_book, a_chapter)
    # Only Psalms carry titles; align() already places every other book's verse.
    offset = versification.superscription_offset(src_n, tgt_n) if a_book == "Ps" else 0
    if offset:
        result["verse_offset"] = offset
    a_verse -= offset

    row = conn.execute(
        "SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
        (tgt, a_book, a_chapter, a_verse),
    ).fetchone()
    result["target"] = f"{a_book} {a_chapter}:{a_verse}"
    result["text"] = row["text"] if row else None
    if row is None:
        result["warning"] = _empty_result_reason(conn, tgt, a_book)
    return result


# Which scheme each class's to_* references are numbered in, so a query reference can be aligned
# into it before lookup. Callers give a reference as an English Bible numbers it.
LINK_TARGET_SCHEME = {
    "quotation-greek": "lxx",
    "inner-biblical": "masoretic",
    "quotation-hebrew": "masoretic",
    "allusion-lemma": "lxx",
    "quotation-crosslang": "masoretic",
}


@takes_book
def lookup_links(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                  link_type: str | None = None, min_run: int = 0,
                  from_scheme: str = "english") -> dict[str, object]:
    """Every derived link at one reference, in both directions, grouped by class.

    The classes are not equivalent evidence and are never merged:

      quotation-greek   the New Testament quoting the Septuagint. A textual fact -- author and
                        translator were writing the same language.
      inner-biblical    the Hebrew Old Testament quoting itself. Equally textual, and with no
                        translation standing between the two sides.
      quotation-hebrew  a Hebrew New Testament matching the Hebrew Old Testament. CANDIDATES: those
                        are 19th-century translations, so a match means a Hebraist judged this to be
                        a quotation. It catches quotations the Greek misses, where the New Testament
                        follows the Hebrew rather than the Septuagint -- verify in Greek before
                        relying on one.
      allusion-lemma    shared RARE vocabulary between the Septuagint and the Greek New Testament,
                        with no shared phrasing required. Scored on `idf_overlap` (summed rarity),
                        not on alignment, which is 0 for this class by construction. It reaches
                        what quotation matching cannot -- Revelation 21:20's jewels against Ezekiel
                        28:13 -- and because the lemma files cover the deuterocanon it surfaces
                        allusions to Wisdom and Sirach that no cross-reference list carries.

    Grade by `longest_run`, the longest contiguous shared token run; 8 or more reads as quotation.
    `corroborated` means a cross-reference list -- openbible's, or the WEB translators' own
    footnotes -- independently names the same passage, and a
    strong run WITHOUT it is a link the tradition missed rather than a weak result.
    """
    if link_type and link_type not in LINK_TARGET_SCHEME:
        raise ValueError(f"unknown link_type {link_type!r}; it is one of {', '.join(LINK_TARGET_SCHEME)}")
    wanted = [link_type] if link_type else list(LINK_TARGET_SCHEME)
    out: dict[str, list] = {}
    into: dict[str, list] = {}
    aligned_as: dict[str, str] = {}

    for kind in wanted:
        # inner-biblical links run Hebrew to Hebrew, so their quoting verse is numbered masoretic;
        # every other kind quotes from the New Testament
        source = _move(conn, book, chapter, verse, from_scheme,
                       "masoretic" if kind == "inner-biblical" else "english")
        out[kind] = [dict(r) for r in conn.execute(
            "SELECT to_book, to_chapter, to_verse, to_english_chapter, to_english_verse, "
            "shared_ngrams, containment, longest_run, alignment, idf_overlap, corroborated "
            "FROM scripture_links "
            "WHERE link_type=? AND from_book=? AND from_chapter=? AND from_verse=? AND longest_run>=? "
            "ORDER BY alignment DESC, idf_overlap DESC, to_book, to_chapter, to_verse",
            (kind, *source, min_run))] if source else []

        target = _move(conn, book, chapter, verse, from_scheme, LINK_TARGET_SCHEME[kind])
        if target is None:
            into[kind] = []
            continue
        aligned_as[kind] = f"{target[0]} {target[1]}:{target[2]}"
        into[kind] = [dict(r) for r in conn.execute(
            "SELECT from_book, from_chapter, from_verse, shared_ngrams, containment, longest_run, "
            "alignment, idf_overlap, corroborated FROM scripture_links "
            "WHERE link_type=? AND to_book=? AND to_chapter=? AND to_verse=? AND longest_run>=? "
            "ORDER BY alignment DESC, idf_overlap DESC, from_book, from_chapter, from_verse",
            (kind, *target, min_run))]

    return {
        "reference": f"{book} {chapter}:{verse}",
        "aligned_as": aligned_as,
        "quotation_run_threshold": quotations.QUOTATION_RUN,
        "links_from": {k: v for k, v in out.items() if v},
        "links_to": {k: v for k, v in into.items() if v},
    }


# Each interlinear in word_alignment, and the work holding the English verse it aligns.
INTERLINEARS = {
    "ult": ("uw-ult", "uw-ult", "ULT, aligned to UHB/UGNT"),
    "bsb": ("berean-bib", "berean-bsb", "BSB, Berean Interlinear: WLC/Nestle base"),
}


@takes_book
def lookup_interlinear(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                        from_scheme: str = "english", interlinear: str = "ult") -> dict[str, object]:
    """Which original-language word each English word renders: unfoldingWord's ULT alignment, or
    with interlinear="bsb" the Berean Interlinear's BSB translation tables.

    The gap this fills: everything else here describes the two sides separately. `verse` gives a
    translation, `word` gives a lemma's occurrences, `syntax` gives clause roles -- but none of them
    says *this English word renders that Hebrew word*, which is the question a reader actually asks
    when a study makes something turn on a term.

    The mapping is many-to-many and is reported as it stands. Genesis 1:1's "the heavens" renders
    both אֵת and הַשָּׁמַיִם, because the object marker has no English of its own and the alignment
    encloses the phrase twice. Flattening that to one row per English phrase would invent a
    precision the data does not have, so both rows come back.

    The two are independent translations of different base texts, so where they agree the
    rendering does not hang on one committee's choice. The Berean rows carry no lemma; their morph
    is the tables' own parsing code ("V-Qal-Perf-3ms"), and their strong an unpadded "H1254".

    Numbered in the English scheme, since both are English translations; pass `from_scheme` if your
    reference is masoretic or lxx.
    """
    if interlinear not in INTERLINEARS:
        raise ValueError(f"interlinear must be one of {sorted(INTERLINEARS)}")
    work_id, text_work, _ = INTERLINEARS[interlinear]
    reference = _move(conn, book, chapter, verse, from_scheme, "english")
    if reference is None:
        return {"reference": f"{book} {chapter}:{verse}", "rows": [],
                "warning": "no English-scheme counterpart for this reference"}
    e_book, e_chapter, e_verse = reference
    rows = [dict(r) for r in conn.execute(
        "SELECT english, content, lemma, strong, morph, occurrence FROM word_alignment "
        "WHERE work_id=? AND book=? AND chapter=? AND verse=? ORDER BY rowid",
        (work_id, e_book, e_chapter, e_verse))]
    text = conn.execute(
        "SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
        (text_work, e_book, e_chapter, e_verse)).fetchone()
    return {"reference": f"{e_book} {e_chapter}:{e_verse}", "text": text[0] if text else None,
            "rows": rows}


@takes_book
def lookup_alignment_diff(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                          verse_end: int | None = None, from_scheme: str = "english",
                          tally: list | None = None) -> dict[str, object]:
    """Where the ULT and the Berean Interlinear render the same original word differently.

    The two are independent committees working from different base texts, so a word they render
    alike does not hang on one translator's choice, and a word they render differently is one a
    study should look at before resting an argument on an English term (`differences`).
    `text_differs` lists original words one base text has and the other lacks, usually a verse
    boundary or a psalm title numbered differently. See alignment_diff.py for how the comparison
    is made and what it deliberately skips. A difference is reported, never judged.

    Numbered in the English scheme; pass `from_scheme` if your reference is masoretic or lxx.
    """
    import alignment_diff

    reference = _move(conn, book, chapter, verse, from_scheme, "english")
    if reference is None:
        return {"reference": f"{book} {chapter}:{verse}", "differences": [], "text_differs": [],
                "warning": "no English-scheme counterpart for this reference"}
    e_book, e_chapter, e_verse = reference
    last = verse_end if verse_end and verse_end >= verse else verse
    numbers = list(range(e_verse, e_verse + (last - verse) + 1))

    ult_text_work = "uw-uhb" if conn.execute(
        "SELECT 1 FROM verses WHERE work_id='uw-uhb' AND book=? LIMIT 1", (e_book,)).fetchone() else "uw-ugnt"
    bsb_text_work = "berean-wlc" if ult_text_work == "uw-uhb" else "berean-greek"

    def rows(work_id: str, v: int) -> list[dict]:
        return [dict(r) for r in conn.execute(
            "SELECT english, content, occurrence, strong FROM word_alignment WHERE work_id=? AND book=? "
            "AND chapter=? AND verse=? ORDER BY rowid", (work_id, e_book, e_chapter, v))]

    def ult_words(v: int) -> list[str]:
        row = conn.execute("SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                           (ult_text_work, e_book, e_chapter, v)).fetchone()
        return alignment_diff.split_words(row[0]) if row else []

    def bsb_words(v: int) -> list[str]:
        return [r[0] for r in conn.execute(
            "SELECT surface_form FROM interlinear_words WHERE work_id=? AND book=? AND chapter=? AND verse=? "
            "ORDER BY word_position", (bsb_text_work, e_book, e_chapter, v))]

    if not any(rows("berean-bib", v) for v in numbers) or not any(rows("uw-ult", v) for v in numbers):
        return {"reference": f"{e_book} {e_chapter}:{numbers[0]}", "differences": [], "text_differs": [],
                "warning": "one of the two alignments has no rows here, so there is nothing to compare"}
    result = alignment_diff.compare(
        [rows("uw-ult", v) for v in numbers], [rows("berean-bib", v) for v in numbers],
        [ult_words(v) for v in numbers], [bsb_words(v) for v in numbers], numbers, tally)
    span = f"{numbers[0]}" + (f"-{numbers[-1]}" if len(numbers) > 1 else "")
    return {"reference": f"{e_book} {e_chapter}:{span}", **result}


def _overlap_sql(prefix: str = "") -> str:
    """Rows whose (chapter, verse)..(end_chapter, end_verse) span overlaps a range. Six params:
    the range's end chapter twice and end verse, then its start chapter twice and start verse."""
    c, v, ec, ev = (f"{prefix}chapter", f"{prefix}verse", f"{prefix}end_chapter", f"{prefix}end_verse")
    return (f"({c} < ? OR ({c} = ? AND {v} <= ?)) AND ({ec} > ? OR ({ec} = ? AND {ev} >= ?))")


def _hebrew_units(conn: sqlite3.Connection, book: str, chapter: int, verse: int, end: int) -> dict[str, object]:
    """The Hebrew scribes' own paragraphs over an english-numbered range; nothing for the New Testament."""
    first = _move(conn, book, chapter, verse, "english", "masoretic")
    last = _move(conn, book, chapter, end, "english", "masoretic")
    if not conn.execute("SELECT 1 FROM verses WHERE work_id='morphhb-wlc' AND book=? LIMIT 1", (book,)).fetchone() \
            or first is None or last is None:
        return {}
    found: dict[str, list] = {"paragraph": [], "section": []}
    for r in conn.execute(
            f"SELECT * FROM literary_units WHERE book=? AND {_overlap_sql()} ORDER BY chapter, verse",
            (book, last[1], last[1], last[2], first[1], first[1], first[2])):
        ends = [_move(conn, book, r[c], r[v], "masoretic", "english")
                for c, v in (("chapter", "verse"), ("end_chapter", "end_verse"))]
        unit = {"reference": _span_text(book, *ends[0][1:], *ends[1][1:]), "closes_with": r["closes_with"]}
        if r["ends_mid_verse"]:
            unit["ends_mid_verse"] = True
        found[r["unit_type"]].append(unit)
    if not found["paragraph"]:
        return {"hebrew_paragraphs": [], "hebrew_note": "the Hebrew text marks no paragraphs in this book"}
    return {"hebrew_paragraphs": found["paragraph"], "hebrew_sections": found["section"]}


@takes_book
def lookup_section(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                   verse_end: int | None = None, from_scheme: str = "english") -> dict[str, object]:
    """Where a passage sits in its book's structure, and what else tells the same story.

    `sections` are the BSB's section headings whose span overlaps the range, every level from the
    psalter's five books down to an acrostic letter -- so a study can see at once that Matthew
    6:9-13 sits inside "The Lord's Prayer" (6:5-15). `parallels` are the passages the BSB's
    translators mark as parallel to those sections: Luke 11:1-4 for that one, the synoptic gospels
    generally, Kings beside Chronicles, a psalm beside the narrative it belongs to. STEP Bible's
    harmony of the gospels and its OT parallels sit beside them (work_id 'step-lists', the event
    as the heading), so a gospel passage gets every account of the same event. `parallel_to`
    runs the other way: sections elsewhere that name this range as their parallel.

    `hebrew_paragraphs` and `hebrew_sections` are the breaks in the Leningrad Codex: a paragraph runs
    to the next break, minor or major, and a section to the next major one. They are the scribes'
    early reading of where the text turns, older than chapters and headings, and other manuscripts
    place some of them differently.

    The headings and parallels are editorial -- the translators' reading of where the text turns and what it echoes.
    They are a fast first map and a check that a parallel account was not missed, never evidence
    for a claim about the text and never to be quoted as Scripture.
    """
    reference = _move(conn, book, chapter, verse, from_scheme, "english")
    if reference is None:
        return {"reference": f"{book} {chapter}:{verse}", "sections": [], "parallels": [],
                "warning": "no English-scheme counterpart for this reference"}
    book, chapter, verse = reference
    end = verse_end if verse_end and verse_end >= verse else verse
    span = (chapter, chapter, end, chapter, chapter, verse)
    sections = [dict(r) for r in conn.execute(
        "SELECT chapter, verse, end_chapter, end_verse, level, text FROM section_headings "
        f"WHERE book=? AND {_overlap_sql()} ORDER BY chapter, verse, level", (book, *span))]
    parallels = [dict(r) for r in conn.execute(
        "SELECT work_id, heading, chapter, verse, end_chapter, end_verse, to_book, to_chapter, "
        "to_verse, to_end_chapter, to_end_verse FROM parallel_passages WHERE book=? AND "
        f"{_overlap_sql()} ORDER BY chapter, verse", (book, *span))]
    parallel_to = [dict(r) for r in conn.execute(
        "SELECT work_id, book, chapter, verse, end_chapter, end_verse, heading FROM parallel_passages "
        f"WHERE to_book=? AND {_overlap_sql('to_')} ORDER BY book, chapter, verse", (book, *span))]
    for row in parallels:
        row["reference"] = (f"{row['to_book']} {row['to_chapter']}:{row['to_verse']}"
                            + (f"-{row['to_end_verse']}" if row["to_end_chapter"] == row["to_chapter"]
                               else f"-{row['to_end_chapter']}:{row['to_end_verse']}"))
    return {"reference": f"{book} {chapter}:{verse}" + (f"-{end}" if end != verse else ""),
            "sections": sections, **_hebrew_units(conn, book, chapter, verse, end),
            "parallels": parallels, "parallel_to": parallel_to,
            "source": "BSB section headings and parallel lines (work_id berean-bsb); STEP Bible's "
                      "harmony of the gospels and OT parallels (work_id step-lists). Editorial; "
                      "never quote as Scripture"}


REFERENCE_LISTS = ("gospel-harmony", "ot-parallels", "divine-names", "ot-quotations", "miracles",
                   "prophets", "letter-structure")


@takes_book
def lookup_lists(conn: sqlite3.Connection, list_id: str | None = None, book: str | None = None,
                 chapter: int | None = None, verse: int | None = None,
                 verse_end: int | None = None, label: str | None = None) -> dict[str, object]:
    """STEP Bible's curated lists: which entries touch a passage, or a whole list in order.

    Pass book/chapter (and verse) for every entry whose ranges overlap the passage -- the harmony
    event a gospel verse belongs to with every gospel's account of it, the OT text an NT verse
    quotes (or the NT verses quoting an OT one), the name of God first used there, the miracle,
    the prophet, the letter part. Pass `list_id` alone for the whole list in STEP's order, or with
    `label` for the entries whose label contains it. Each entry carries all of its ranges, so the
    other accounts come back with the one asked about.
    """
    if list_id is not None and list_id not in REFERENCE_LISTS:
        raise ValueError(f"unknown list {list_id!r}; it is one of {', '.join(REFERENCE_LISTS)}")
    where, params = [], []
    if book:
        if chapter is None:
            where.append("book=?")
            params.append(book)
        else:
            end = verse_end if verse and verse_end and verse_end >= verse else verse
            where.append(f"book=? AND {_overlap_sql()}")
            params += [book, chapter, chapter, end if end else 999, chapter, chapter, verse or 1]
    if list_id:
        where.append("list_id=?")
        params.append(list_id)
    if label:
        where.append("label LIKE ?")
        params.append(f"%{label}%")
    if not where:
        raise ValueError("pass a passage, a list_id, or both")
    keys = conn.execute(
        f"SELECT DISTINCT list_id, entry FROM reference_lists WHERE {' AND '.join(where)} "
        "ORDER BY list_id, entry", params).fetchall()
    entries = []
    for list_name, entry in keys:
        rows = conn.execute(
            "SELECT section, label, detail, strongs, count, role, uncertain, book, chapter, verse, "
            "end_chapter, end_verse FROM reference_lists WHERE list_id=? AND entry=? ORDER BY rowid",
            (list_name, entry)).fetchall()
        first = rows[0]
        item = {"list": list_name, "entry": entry, "label": first["label"]}
        for field in ("section", "detail", "strongs", "count"):
            if first[field] not in (None, ""):
                item[field] = first[field]
        item["ranges"] = [{"role": r["role"], "reference": _range_text(r),
                           **({"uncertain": True} if r["uncertain"] else {})} for r in rows]
        entries.append(item)
    return {"entries": entries,
            "source": "STEP Bible (www.STEPBible.org), Tyndale House Cambridge: editorial lists, "
                      "never evidence and never quoted as Scripture"}


def _range_text(row) -> str:
    start = f"{row['book']} {row['chapter']}:{row['verse']}"
    if (row["end_chapter"], row["end_verse"]) == (row["chapter"], row["verse"]):
        return start
    if row["end_chapter"] == row["chapter"]:
        return f"{start}-{row['end_verse']}"
    return f"{start}-{row['end_chapter']}:{row['end_verse']}"


def _names_detail(conn: sqlite3.Connection, rows: list) -> list[dict[str, object]]:
    detail = []
    for row in rows:
        entry = {k: v for k, v in dict(row).items() if v is not None and k != "work_id"}
        refs = conn.execute(
            "SELECT book, chapter, verse FROM name_references WHERE name_id=? "
            "ORDER BY rowid", (row["name_id"],)).fetchall()
        entry["verse_count"] = len(refs)
        entry["first_verses"] = [f"{b} {c}:{v}" for b, c, v in refs[:8]]
        if row["kind"] in ("place", "person+place"):
            place = conn.execute(
                "SELECT modern_name, lon, lat, score, alternatives FROM place_locations "
                "WHERE name_id=?", (row["name_id"],)).fetchone()
            if place:
                entry["location"] = dict(place)
        detail.append(entry)
    return detail


@takes_book
def lookup_names(conn: sqlite3.Connection, name: str | None = None, book: str | None = None,
                 chapter: int | None = None, verse: int | None = None,
                 verse_end: int | None = None) -> dict[str, object]:
    """Who and where: every individual person and place by name, or everyone named in a passage.

    From STEP's TIPNR, one row per INDIVIDUAL rather than per name -- the 29 Zechariahs come back
    as 29 people, each with father, mother, siblings, spouses, children, tribe and every verse
    that names them. That is the check before writing "Zechariah" in a study: which one, and is
    the family link the study assumes one the text makes? Family links are STEP name_ids; a
    suffix marks a looser link -- (a) ancestor rather than parent, (d) a people descended from
    them, (f) founder, (?) STEP's judgment where the text is ambiguous.

    A place also carries its location from OpenBible.info: the best-scoring modern site with
    its confidence (0-1000) and the alternatives. Emmaus has six candidates and Qalunya leads on
    338 -- a disputed identification, and a study should say so rather than name the site.

    Pass `name` (case-insensitive, exact) or a reference; a place OpenBible knows but TIPNR does
    not comes back under `unlinked_places`.
    """
    if name:
        rows = conn.execute(
            "SELECT * FROM proper_names WHERE name = ? COLLATE NOCASE ORDER BY name_id",
            (name,)).fetchall()
        unlinked = [dict(r) for r in conn.execute(
            "SELECT name, modern_name, lon, lat, score, alternatives, verses FROM place_locations "
            "WHERE name = ? COLLATE NOCASE AND (name_id IS NULL OR name_id NOT IN "
            "(SELECT name_id FROM proper_names))", (name,))]
        result: dict[str, object] = {"name": name, "individuals": _names_detail(conn, rows)}
        if unlinked:
            result["unlinked_places"] = unlinked
        if not rows and not unlinked:
            result["warning"] = ("no individual by that exact name; try the English spelling the "
                                 "ESV uses (TIPNR follows the ESV)")
        return result
    if not (book and chapter and verse):
        raise ValueError("pass a name, or book, chapter and verse")
    end = verse_end if verse_end and verse_end >= verse else verse
    rows = conn.execute(
        "SELECT DISTINCT p.* FROM name_references r JOIN proper_names p ON p.name_id = r.name_id "
        "WHERE r.book=? AND r.chapter=? AND r.verse BETWEEN ? AND ? ORDER BY p.kind, p.name",
        (book, chapter, verse, end)).fetchall()
    return {"reference": f"{book} {chapter}:{verse}" + (f"-{end}" if end != verse else ""),
            "individuals": _names_detail(conn, rows)}


GRAMMAR_WORKS = {"hebrew": "uw-uhg", "greek": "uw-ugg"}


def lookup_grammar(conn: sqlite3.Connection, term: str, full: bool = False,
                   language: str | None = None) -> list[dict[str, object]]:
    """Search the unfoldingWord reference grammars -- Hebrew (UHG) and Greek (UGG) -- by slug,
    title or body. `language` ('hebrew' or 'greek') limits it to one.

    The lexicons in this database say what a word means. This says what a *form* does -- what a
    gentilic adjective is, what the definite article does to a construct chain, what the genitive
    case ending signals -- which develop-bible-study's Phase 4 asks for ("grammar/syntax points that
    affect meaning") and which nothing here could previously answer without recall.

    Matched loosely on purpose: a morphology code like `Ncfsa` is not what anyone types, so slug and
    title are searched first and the body only if that finds nothing.
    """
    if language and language.lower() not in GRAMMAR_WORKS:
        raise ValueError(f"unknown language {language!r}; it is one of {', '.join(GRAMMAR_WORKS)}")
    works = [GRAMMAR_WORKS[language.lower()]] if language else list(GRAMMAR_WORKS.values())
    marks = ",".join("?" * len(works))
    needle = f"%{term.lower().replace(' ', '_')}%"
    rows = [dict(r) for r in conn.execute(
        f"SELECT work_id, slug, title, body FROM grammar_articles WHERE work_id IN ({marks}) AND "
        "(lower(slug) LIKE ? OR lower(title) LIKE ?) ORDER BY length(slug)",
        (*works, needle, f"%{term.lower()}%"))]
    if not rows:
        rows = [dict(r) for r in conn.execute(
            f"SELECT work_id, slug, title, body FROM grammar_articles WHERE work_id IN ({marks}) AND "
            "lower(body) LIKE ? ORDER BY length(slug) LIMIT 8", (*works, f"%{term.lower()}%"))]
    if not full:
        for r in rows:
            body = str(r["body"])
            r["body"] = body[:600] + ("…" if len(body) > 600 else "")
    return rows


@takes_book
def lookup_translation_notes(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                             verse_end: int | None = None, support: str | None = None,
                             include_intro: bool = False, limit: int = 60) -> dict[str, object]:
    """unfoldingWord Translation Notes on a verse, a range or a whole chapter.

    A note names the original-language phrase (`quote`), the figure or construction it is
    (`support`: figs-metaphor, figs-metonymy, figs-idiom, figs-activepassive, writing-pronouns ...)
    and suggests how a translator might render it. That is a CHECK on the exegesis, never a source
    for it: the notes are written for a translator working into another language, and where one
    names an ambiguity the verse itself carries the evidence. References are in the ULT's English
    numbering. CC BY-SA 4.0, so these stay out of the site's browser data.

    `verse` omitted means the whole chapter; `include_intro` adds the book and chapter
    introductions, which are the long ones. The result is cut at `limit` notes and says so.
    """
    start = verse if verse is not None else 1
    end = (verse_end or verse) if verse is not None else 10_000
    sql = ("SELECT chapter, verse, verse_end, support, quote, occurrence, note FROM translation_notes "
           "WHERE book=? AND chapter=? AND kind='note' AND verse<=? AND verse_end>=?")
    params: list[object] = [book, chapter, end, start]
    if support:
        sql += " AND support=?"
        params.append(support)
    rows = [dict(r) for r in conn.execute(sql + " ORDER BY verse, rowid", params)]
    result: dict[str, object] = {
        "reference": f"{book} {chapter}" + (f":{verse}" + (f"-{verse_end}" if verse_end and verse_end != verse else "")
                                           if verse is not None else ""),
        "numbering": "english (the ULT's)",
        "total": len(rows),
        "notes": rows[:limit],
    }
    if len(rows) > limit:
        result["truncated"] = f"{len(rows) - limit} more; narrow the range or pass support= to filter"
    if include_intro:
        result["introductions"] = [dict(r) for r in conn.execute(
            "SELECT kind, chapter, note FROM translation_notes WHERE book=? AND "
            "((kind='book-intro') OR (kind='chapter-intro' AND chapter=?)) ORDER BY chapter", (book, chapter))]
    if not rows:
        result["warning"] = (f"no Translation Notes for {result['reference']}. Silence is not evidence: the notes "
                             "cover only phrases a translator needs help with, and the book may not be covered.")
    return result


@takes_book
def lookup_variants(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                     from_scheme: str = "english") -> dict[str, object]:
    """Where the Dead Sea Scrolls read something the Masoretic text does not.

    Compared at lemma level, because the scrolls' fuller spelling and their habit of writing a
    prefix as a separate word make 99% of verses "differ" on surface forms and tell you nothing.
    Only fully-extant scroll words count: 46% of signs in this corpus are a modern editor's
    reconstruction, so a differing word that is not extant is damage rather than a reading.

    Reported one way only. A lemma the scroll has and the Masoretic lacks is a reading; a lemma the
    Masoretic has and the scroll lacks is nearly always a hole in the leather, and reporting it
    would invent omissions. Pass a whole chapter by leaving `verse` unset.

    This is what makes the claim that the scrolls side with the New Testament against the Masoretic
    checkable rather than something taken on report -- but check `extant_words` before leaning on
    any single row. A reading from a verse where six words survive carries less than one from
    twenty.
    """
    reference = _move(conn, book, chapter, verse or 1, from_scheme, "masoretic")
    if reference is None:
        return {"reference": f"{book} {chapter}", "readings": [],
                "warning": "no Masoretic counterpart for this reference"}
    sql = ("SELECT work_id, book, chapter, verse, lemma, extant_words FROM dss_variants "
           "WHERE book=? AND chapter=?")
    params: list = [reference[0], reference[1]]
    if verse is not None:
        sql += " AND verse=?"
        params.append(reference[2])
    sql += " ORDER BY verse, extant_words DESC, work_id, lemma"
    rows = [dict(r) for r in conn.execute(sql, params)]
    return {
        "reference": f"{reference[0]} {reference[1]}" + (f":{reference[2]}" if verse else ""),
        "scheme": "masoretic",
        "readings": rows,
        "scrolls": sorted({r["work_id"] for r in rows}),
    }


# The names the scrolls are cited by in the literature, for the sigla Abegg's data uses.
DSS_ALIASES = {
    "4qflor": "4Q174", "4qflorilegium": "4Q174", "4qtest": "4Q175", "4qtestimonia": "4Q175",
    "4qcommgena": "4Q252", "4qpgena": "4Q252", "11qmelch": "11Q13", "11qmelchizedek": "11Q13",
    "4qmessap": "4Q521", "4qpisaa": "4Q161", "4qsm": "4Q285", "4qaramaicapocalypse": "4Q246",
    "1qisaa": "1Qisaa", "1qisa-a": "1Qisaa", "1qh": "1QHa", "1qsa": "1QSa", "1qsb": "1QSb",
    "1qser": "1QS", "cd": "CD", "damascus": "CD",
}
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
          "xi": 11, "xii": 12, "xiii": 13, "xiv": 14, "xv": 15, "xvi": 16, "xvii": 17, "xviii": 18,
          "xix": 19, "xx": 20}
DSS_MARKS = ("[ ] an editor's reconstruction, not evidence; # a damaged letter; ? an uncertain one; "
             "ε a gap; ׳ a morpheme break (the scrolls write some suffixes apart)")


def _dss_fragment_label(fragment: str) -> str:
    """'1-2 i' / 'frags 1-2 col. i' -> 'f1_2i'; 'ix' / 'col. 9' -> '9'; Abegg's own label unchanged."""
    raw = fragment.strip().lower().replace("frags", "").replace("frag", "").replace("col.", " ").strip()
    if raw in _ROMAN:
        return str(_ROMAN[raw])
    m = re.fullmatch(r"(\d+(?:[-_+]\d+)*)\s*([ivx]+)?", raw)
    if m and (m.group(2) or not m.group(1).isdigit()):
        return "f" + re.sub(r"-", "_", m.group(1)) + (m.group(2) or "")
    return fragment.strip()


def _dss_consonants(text: str) -> str:
    stripped = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return re.sub(r"[^א-ת]", "", stripped)


def lookup_dss_text(conn: sqlite3.Connection, scroll: str | None = None, fragment: str | None = None,
                    line: int | str | None = None, line_end: int | str | None = None,
                    search: str | None = None, limit: int = 40) -> dict[str, object]:
    """A Dead Sea Scroll by column or fragment and line, the sectarian texts included.

    `scroll` is the siglum (4Q174, 1QS, CD) or the name it is cited by (4QFlor, 11QMelch).
    `fragment` takes Abegg's label or the printed form: '1-2 i' (fragments 1-2, column i), 'ix'
    (column ix). With a scroll alone, the fragments are listed; add `fragment` for its lines and
    `line`/`line_end` for a range. `search` finds lines whose consonants contain the given Hebrew,
    spacing ignored (משיח, צמח דויד), in one scroll or all.

    Every row keeps the editors' marks, and `extant_words` says how many words survive whole.
    A reading inside [ ] is the editor's reconstruction: say so, or leave it out.
    """
    resolved = None
    if scroll:
        resolved = DSS_ALIASES.get(re.sub(r"\s+", "", scroll.lower()), scroll)
        known = conn.execute("SELECT scroll FROM dss_lines WHERE scroll = ? COLLATE NOCASE LIMIT 1",
                             (resolved,)).fetchone()
        if known is None:
            return {"scroll": scroll, "lines": [],
                    "warning": f"no scroll {scroll!r} in dss_lines; sigla are Abegg's (4Q174, 1QS, CD, "
                               f"1Qisaa); 1QH is 1QHa"}
        resolved = known["scroll"]
    base = {"marks": DSS_MARKS}
    if search:
        needle = _dss_consonants(search)
        sql = ("SELECT scroll, fragment, line, text, words, extant_words, biblical FROM dss_lines "
               "WHERE replace(glyph, ' ', '') LIKE ?")
        params: list = [f"%{needle}%"]
        if resolved:
            sql += " AND scroll = ?"
            params.append(resolved)
        sql += " ORDER BY biblical, scroll, seq LIMIT ?"
        params.append(limit)
        rows = [dict(r) for r in conn.execute(sql, params)]
        return {**base, "search": search, "consonants": needle, "scroll": resolved, "lines": rows,
                "truncated": len(rows) == limit}
    if resolved is None:
        return {"lines": [], "warning": "give a scroll, or a search"}
    if fragment is None:
        frags = [dict(r) for r in conn.execute(
            "SELECT fragment, COUNT(*) AS lines, SUM(words) AS words, SUM(extant_words) AS extant_words "
            "FROM dss_lines WHERE scroll = ? GROUP BY fragment ORDER BY MIN(seq)", (resolved,))]
        return {**base, "scroll": resolved, "fragments": frags}
    label = _dss_fragment_label(fragment)
    sql = ("SELECT fragment, line, text, words, extant_words, biblical FROM dss_lines "
           "WHERE scroll = ? AND fragment = ?")
    rows = [dict(r) for r in conn.execute(sql + " ORDER BY seq", (resolved, label))]
    if not rows and label.isdigit():
        # A bare number is a column in a scroll (1QS 5) but a fragment in a cave-4 copy (4Q285 f7).
        label = "f" + label
        rows = [dict(r) for r in conn.execute(sql + " ORDER BY seq", (resolved, label))]
    if not rows:
        frags = [r["fragment"] for r in conn.execute(
            "SELECT DISTINCT fragment FROM dss_lines WHERE scroll = ? ORDER BY seq", (resolved,))]
        return {**base, "scroll": resolved, "fragment": label, "lines": [],
                "warning": f"no fragment {label!r} in {resolved}; it has {frags[:30]}"}
    if line is not None:
        lines = [r["line"] for r in rows]
        start, end = str(line), str(line_end if line_end is not None else line)
        if start not in lines or end not in lines:
            return {**base, "scroll": resolved, "fragment": label, "lines": [],
                    "warning": f"{resolved} {label} has lines {lines[0]}-{lines[-1]}"}
        rows = rows[lines.index(start):lines.index(end) + 1]
    return {**base, "scroll": resolved, "fragment": label, "lines": rows}


# The witness to quote for each scheme when showing a link's original-language text.
ORIGINAL_WORK = {"lxx": "ebible-grcbrent", "masoretic": "morphhb-wlc", "english": "sblgnt"}
ENGLISH_WORK = "ebible-eng-web"


def _verse_text(conn: sqlite3.Connection, work_id: str, book: str, chapter: int,
                 verse: int) -> str | None:
    row = conn.execute(
        "SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
        (work_id, book, chapter, verse)).fetchone()
    return row["text"] if row else None


def _shared_span(left: str | None, right: str | None, greek: bool) -> str | None:
    """The longest run of words the two verses actually share, in their ORIGINAL spelling.

    The point of the whole exercise. A cross-reference list asserts that two verses are connected;
    this shows the reader the words on which the claim rests, so they can judge it rather than
    trust it. Matching runs on the normalised forms -- accents and pointing removed -- but the span
    returned is sliced out of the original text, because that is what a study quotes.
    """
    if not left or not right:
        return None
    normalise = quotations.normalise_greek if greek else quotations.normalise_hebrew
    left_words, right_words = left.split(), right.split()
    left_keys = [(normalise(w) or [""])[0] for w in left_words]
    right_keys = {(normalise(w) or [""])[0] for w in right_words}

    best_start = best_length = 0
    start = length = 0
    for index, key in enumerate(left_keys):
        if key and key in right_keys:
            if length == 0:
                start = index
            length += 1
            if length > best_length:
                best_start, best_length = start, length
        else:
            length = 0
    if best_length < 2:
        return None
    return " ".join(left_words[best_start:best_start + best_length])


@takes_book
def lookup_trace(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                  translation: str | None = None) -> dict[str, object]:
    """Everything the corpus knows about one verse, with the evidence for each connection shown.

    A cross-reference list gives you a list of references. This gives you, for each connection: how
    it was established, how strongly, the linked verse in its ORIGINAL language, an English
    rendering, and -- the part no reference list carries -- the words the two verses actually share.
    A reader can then judge the link instead of taking it on trust.

    Connections are grouped by how they were established and ordered by what that is worth, never
    merged into one relevance score:

      quotation-greek / inner-biblical   textual fact -- same language on both sides
      allusion-lemma                     shared rare vocabulary, no shared phrasing
      quotation-hebrew                   a 19th-century translator's judgement; verify in Greek
      cross-references                   crowd-assembled and inherited; leads, not evidence

    Where a link lands on an Old Testament verse the Dead Sea Scrolls also attest, any scroll
    reading the Masoretic lacks is attached to it -- so a study can see at once whether the verse a
    New Testament writer quoted is textually disputed.
    """
    scheme = _work_scheme(conn, _resolve_work_id(conn, translation))
    english_ref = _move(conn, book, chapter, verse, scheme, "english") or (book, chapter, verse)
    result: dict[str, object] = {
        "reference": f"{book} {chapter}:{verse}",
        "english": _verse_text(conn, ENGLISH_WORK, *english_ref),
        "connections": [],
        "leads": [],
    }
    for work in ("sblgnt", "morphhb-wlc"):
        own = _move(conn, book, chapter, verse, scheme, _work_scheme(conn, work))
        original = _verse_text(conn, work, *own) if own else None
        if original:
            result["original"] = original
            result["original_work"] = work
            break

    links = lookup_links(conn, book, chapter, verse, from_scheme=scheme)
    order = ["quotation-greek", "inner-biblical", "allusion-lemma", "quotation-hebrew"]
    for kind in order:
        for direction, rows in (("quotes", links["links_from"].get(kind, [])),
                                 ("quoted by", links["links_to"].get(kind, []))):
            for row in rows:
                if direction == "quotes":
                    target = (row["to_book"], row["to_chapter"], row["to_verse"])
                    target_scheme = LINK_TARGET_SCHEME[kind]
                    # use the stored english reference rather than re-aligning: it already carries
                    # the measured verse offset, and align() alone puts Hebrews 10:5's source at
                    # Psalm 40:7 when the verse it quotes is 40:6
                    stored_english = ((row["to_book"], row["to_english_chapter"],
                                       row["to_english_verse"])
                                      if row["to_english_chapter"] else None)
                else:
                    target = (row["from_book"], row["from_chapter"], row["from_verse"])
                    target_scheme = "english" if kind in ("quotation-greek", "allusion-lemma") else "masoretic"
                    stored_english = None
                greek = target_scheme in ("lxx", "english")
                original = _verse_text(conn, ORIGINAL_WORK[target_scheme], *target)
                to_english = stored_english or _move(conn, *target, target_scheme, "english")
                entry = {
                    "method": kind,
                    "direction": direction,
                    "reference": f"{target[0]} {target[1]}:{target[2]}",
                    "scheme": target_scheme,
                    "english_reference": f"{to_english[0]} {to_english[1]}:{to_english[2]}" if to_english else None,
                    "original": original,
                    "english": _verse_text(conn, ENGLISH_WORK, *to_english) if to_english else None,
                    "shared": _shared_span(result.get("original"), original, greek),
                    "strength": (row["idf_overlap"] if kind == "allusion-lemma" else row["alignment"]),
                    "corroborated": bool(row["corroborated"]),
                }
                if to_english and target_scheme in ("lxx", "masoretic"):
                    masoretic = _move(conn, *to_english, "english", "masoretic")
                    if masoretic:
                        entry["scroll_readings"] = [dict(r) for r in conn.execute(
                            "SELECT work_id, lemma, extant_words FROM dss_variants "
                            "WHERE book=? AND chapter=? AND verse=?", masoretic)]
                result["connections"].append(entry)

    crossrefs = lookup_crossref(conn, *english_ref, min_votes=8, limit=12)
    leads: dict[str, dict] = {}
    for direction, rows in (("points to", crossrefs["links_from"]), ("pointed to by", crossrefs["links_to"])):
        for row in rows:
            lead = leads.setdefault(row["reference"], {"reference": row["reference"], "votes": row["votes"],
                                                       "direction": direction})
            if lead["direction"] != direction:
                lead.update(direction="both ways", votes=max(lead["votes"], row["votes"]))
    for lead in sorted(leads.values(), key=lambda lead: -lead["votes"])[:12]:
        first = bible_refs.parse_reference(lead["reference"].split("-")[0])
        text = _verse_text(conn, ENGLISH_WORK, first.book, first.chapter, first.verse)
        lead["english"] = f"{text} …" if text and "-" in lead["reference"] else text
        result["leads"].append(lead)
    return result


@takes_book
def lookup_alignment(conn: sqlite3.Connection, book: str, chapter: int, verse: int,
                      from_scheme: str = "english") -> dict[str, object]:
    """One reference expressed in every versification scheme in the database, with the works that
    use each. The check to run before comparing a Hebrew or Greek verse against an English one."""
    refs = _aligned_refs(conn, book, chapter, verse, from_scheme)
    schemes = {}
    for scheme in versification.SCHEMES:
        works = [r["work_id"] for r in conn.execute(
            "SELECT work_id FROM works WHERE versification=? ORDER BY work_id", (scheme,))]
        if not works:
            continue
        ref = refs.get(scheme)
        schemes[scheme] = {
            "reference": f"{ref[0]} {ref[1]}:{ref[2]}" if ref else None,
            "work_count": len(works),
            "example_works": works[:4],
        }
    return {"query": f"{book} {chapter}:{verse}", "from_scheme": from_scheme, "schemes": schemes}


def list_works(conn: sqlite3.Connection) -> list[dict]:
    """Every ingested source and its license tier -- check before citing."""
    rows = conn.execute(
        "SELECT work_id, title, license_tier, license FROM works ORDER BY license_tier, work_id"
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# CLI -- formats the same data the functions above return.
# ---------------------------------------------------------------------------

def cmd_word(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    rows = lookup_word(conn, strongs=args.strongs, lemma=args.lemma, book=args.book, work_id=args.work_id)
    if args.lemma:
        warning = lemma_sanity_warning(conn, args.lemma, args.book, len(rows))
        if warning:
            print(f"  WARNING: {warning}\n")
    if not rows:
        print("No matches.")
        return EXIT_NOTHING
    for r in rows:
        print(f"{r['work_id']:22} {r['book']} {r['chapter']}:{r['verse']:<4} {r['surface_form'] or '-':12} "
              f"lemma={r['lemma'] or '-':14} strongs={r['strongs_id'] or '-':8} domain={r['domain_code'] or '-':10} {r['gloss'] or ''}")


def cmd_concordance(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    rows = lookup_concordance(conn, args.strongs, book=args.book, work_id=args.work_id,
                               count_only=args.count_only)
    if not rows:
        print("No matches.")
        return EXIT_NOTHING
    if args.count_only:
        for row in rows:
            print(f"{row['count']} occurrence(s) in {row['work_id'] or 'any source'}.")
        return EXIT_FOUND if any(row["count"] for row in rows) else EXIT_NOTHING
    last_book = None
    for r in rows:
        if r["book"] != last_book:
            print(f"\n-- {r['book']} ({r['work_id']}) --")
            last_book = r["book"]
        print(f"  {r['chapter']}:{r['verse']:<4} {r['gloss'] or ''}")
    print(f"\n{len(rows)} occurrence(s).")


def cmd_domain(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    rows = lookup_domain(conn, args.code)
    if not rows:
        print("No matches.")
        return EXIT_NOTHING
    for r in rows:
        print(f"{r['work_id']:22} {r['lemma'] or '-':16} strongs={r['strongs_id'] or '-':8} {r['gloss'] or ''}")


def cmd_verse(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    result = lookup_verse(conn, args.book, args.chapter, args.verse, translation=args.translation)
    print(f"{result['book']} {result['chapter']}:{result['verse']} ({result['work_id']})")
    print(f"  {result['text'] or '(not found for this work_id)'}")
    if result.get("warning"):
        print(f"  WARNING: {result['warning']}")
    # lookup_verse resolves this so the morphology below comes from the right verse, but it was
    # never shown. Worth printing: it is the only signal that the same reference names a different
    # verse in another work here (uw-uhb is numbered the ULT's way, morphhb-wlc the Hebrew way),
    # which otherwise fails silently when two Hebrew works are compared by reference.
    if result.get("aligned_references"):
        others = ", ".join(f"{s} {r}" for s, r in sorted(result["aligned_references"].items()))
        print(f"  NOTE: this verse is numbered differently elsewhere -- {others}. "
              f"Works in another scheme must be queried at their own number.")
    if result.get("stated_hebrew_reference"):
        stated = result["stated_hebrew_reference"]
        inferred = (result.get("aligned_references") or {}).get("masoretic")
        if inferred and inferred != stated:
            print(f"  NOTE: UHB states the Hebrew reference is {stated} "
                  f"({result['stated_hebrew_source']}), against {inferred} from the scheme map. "
                  f"Prefer the stated one.")
        elif not inferred:
            print(f"  NOTE: UHB states the Hebrew reference is {stated} "
                  f"({result['stated_hebrew_source']}); the scheme map reports no shift.")

    last_work = None
    for r in result["morphology"]:
        if r["work_id"] != last_work:
            print(f"\n  -- {r['work_id']} --")
            last_work = r["work_id"]
        print(f"    {r['word_position']:2} {r['surface_form'] or '-':12} lemma={r['lemma'] or '-':14} "
              f"strongs={r['strongs_id'] or '-':8} domain={r['domain_code'] or '-':10} {r['gloss'] or ''}")

    for n in result["notes"]:
        print(f"\n  -- note ({n['work_id']}) --\n  {n['text']}")

    if result["text"] is None and not result["morphology"]:
        return EXIT_NOTHING
    print(
        "\n  (For commercial study-Bible commentary -- ESV Study Bible, Cultural Backgrounds "
        "Study Bible, etc. -- query study-notes.db separately; see references/README.md. "
        "That data is quotation-only and deliberately not in this database.)"
    )


ROLE_LABELS = {
    "s": "subject", "v": "verb", "o": "object", "io": "indirect-obj",
    "adv": "adverbial", "p": "predicate", "vc": "copula",
}


def cmd_syntax(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    result = lookup_syntax(conn, args.book, args.chapter, args.verse, work_id=args.work_id)
    print(f"{result['book']} {result['chapter']}:{result['verse']} -- syntax")
    if result.get("warning"):
        print(f"  WARNING: {result['warning']}")
        return

    last_work = None
    for w in result["words"]:
        if w["work_id"] != last_work:
            print(f"\n  -- {w['work_id']} --")
            last_work = w["work_id"]
        role = ROLE_LABELS.get(w["syntactic_role"], w["syntactic_role"]) or "-"
        bits = f"class={w['word_class'] or '-':7} role={role:12}"
        if w["sub_type"]:
            bits += f" type={w['sub_type']:18}"
        if w["state"]:
            bits += f" state={w['state']}"
        print(f"    {w['word_position']:2} {w['surface_form'] or '-':14} {bits}  {w['gloss'] or ''}")
        for label in ("subject", "refers_to"):
            for t in w.get(label) or []:
                print(f"       -> {label}: {t['surface_form'] or '-'} ({t['gloss'] or '-'}) "
                      f"@ {t['book']} {t['chapter']}:{t['verse']}")
            if w.get(f"{label}_unresolved"):
                print(f"       -> {label}: {w[f'{label}_unresolved']} pointer(s) outside "
                      "the annotated corpus")


def cmd_passage(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    result = lookup_passage(
        conn, args.book, args.chapter, args.verse_start, args.verse_end,
        end_chapter=args.end_chapter, translation=args.translation, include_notes=args.notes,
    )
    span = (f"{result['book']} {result['start_chapter']}:{result['start_verse']}-"
            f"{result['end_chapter']}:{result['end_verse']}")
    if not result["verses"]:
        print(f"No verses found for {span} ({result['work_id']}).")
        print(f"  WARNING: {result['warning']}")
        return EXIT_NOTHING
    print(f"{span} ({result['work_id']})")
    last_chapter = None
    for r in result["verses"]:
        if r["chapter"] != last_chapter:
            print(f"\n  -- ch. {r['chapter']} --")
            last_chapter = r["chapter"]
        print(f"  {r['verse']:<4} {r['text']}")

    for n in result.get("notes", []):
        print(f"\n  -- note {n['chapter']}:{n['verse']} ({n['work_id']}) --\n  {n['text']}")


METHOD_LABEL = {
    "quotation-greek": ("quotation", "Greek on both sides -- a textual fact"),
    "inner-biblical": ("quotation", "Hebrew on both sides -- a textual fact"),
    "allusion-lemma": ("allusion", "shared rare vocabulary, no shared phrasing"),
    "quotation-hebrew": ("candidate", "a 19th-century Hebrew NT's judgement -- verify in Greek"),
}


def _wrap(text: str, width: int = 92, indent: str = "        ") -> str:
    import textwrap
    return "\n".join(textwrap.wrap(text, width, initial_indent=indent, subsequent_indent=indent))


def cmd_trace(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_trace(conn, args.book, args.chapter, args.verse, args.translation)
    print(f"\n{r['reference']}")
    if r.get("original"):
        print(_wrap(r["original"], indent="    "))
    if r.get("english"):
        print(_wrap(r["english"], indent="    "))

    if not r["connections"]:
        print("\n  no derived connection at this verse")
    seen_method = None
    for c in r["connections"]:
        kind, why = METHOD_LABEL[c["method"]]
        if c["method"] != seen_method:
            seen_method = c["method"]
            print(f"\n  ── {kind.upper()}  ({why})")
        verb = {"quotation-greek": ("quotes", "quoted by"),
                "inner-biblical": ("quotes", "quoted by"),
                "allusion-lemma": ("echoes", "echoed by"),
                "quotation-hebrew": ("may quote", "may be quoted by")}[c["method"]]
        direction = verb[0] if c["direction"] == "quotes" else verb[1]
        eng = f" = {c['english_reference']}" if c["english_reference"] != c["reference"] else ""
        mark = "corroborated" if c["corroborated"] else "not in any reference list"
        print(f"\n    {direction} {c['reference']}{eng}   strength {c['strength']}  [{mark}]")
        if c["shared"]:
            print(f"        shared: {c['shared']}")
        if c["original"]:
            print(_wrap(c["original"]))
        if c["english"]:
            print(_wrap(c["english"]))
        for v in c.get("scroll_readings") or []:
            print(f"        scroll variant: {v['work_id']} reads {v['lemma']} "
                  f"({v['extant_words']} words of that verse survive)")

    if args.leads and r["leads"]:
        print("\n  ── LEADS  (crowd-assembled cross-references -- worth chasing, not evidence)")
        for lead in r["leads"]:
            print(f"    {lead['reference']:14} {lead['votes']:4} votes")


def cmd_interlinear(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_interlinear(conn, args.book, args.chapter, args.verse, interlinear=args.interlinear)
    print(f"{r['reference']} ({INTERLINEARS[args.interlinear][2]})\n")
    if r.get("warning"):
        print(f"  {r['warning']}")
        return
    if r.get("text"):
        print(f"  {r['text']}\n")
    if not r["rows"]:
        print("  no alignment recorded for this verse")
        return EXIT_NOTHING
    for row in r["rows"]:
        strong = row["strong"] or ""
        print(f"  {str(row['english'])[:34]:36} <- {row['content']}")
        print(f"  {'':36}    {str(row['lemma'] or ''):16} {strong:12} {row['morph'] or ''}")


def cmd_section(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_section(conn, args.book, args.chapter, args.verse, args.verse_end)
    print(f"{r['reference']} ({r.get('source', '')})\n")
    for s in r["sections"]:
        print(f"  [{s['level']:>2}] {s['chapter']}:{s['verse']}-{s['end_chapter']}:{s['end_verse']}  {s['text']}")
    for kind in ("hebrew_sections", "hebrew_paragraphs"):
        for u in r.get(kind, []):
            print(f"  {kind[:-1].replace('_', ' ')}: {u['reference']}  ({u['closes_with']} break)")
    for p in r["parallels"]:
        print(f"  parallel: {p['reference']}  (under \"{p['heading']}\")")
    for p in r.get("parallel_to", []):
        print(f"  named as parallel by: {p['book']} {p['chapter']}:{p['verse']}  \"{p['heading']}\"")


def cmd_names(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    if args.book:
        r = lookup_names(conn, book=args.book, chapter=args.chapter, verse=args.verse)
    else:
        r = lookup_names(conn, name=args.name)
    if r.get("warning"):
        print(f"  {r['warning']}")
    for p in r.get("individuals", []):
        print(f"  {p['name_id']}  [{p['kind']}] {p.get('brief') or p.get('description') or ''}")
        for field in ("parents", "partners", "offspring", "group_or_area"):
            if p.get(field):
                print(f"      {field}: {p[field]}")
        if p.get("location"):
            loc = p["location"]
            print(f"      location: {loc['modern_name']} ({loc['lat']}, {loc['lon']}), score {loc['score']}")
        print(f"      {p['verse_count']} verses, from {', '.join(p['first_verses'][:4])}")


def cmd_grammar(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    rows = lookup_grammar(conn, args.term, full=args.full, language=args.language)
    if not rows:
        print(f"no grammar article matching {args.term!r}")
        return EXIT_NOTHING
    for row in rows[: 1 if args.full else 6]:
        print(f"\n  {row['title']}  ({row['slug']}, {row['work_id']})")
        for line in str(row["body"]).splitlines():
            if line.strip():
                print(f"    {line}")


def cmd_translation_notes(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_translation_notes(conn, args.book, args.chapter, args.verse, args.verse_end, args.support,
                                 include_intro=args.intro, limit=args.limit)
    print(f"{r['reference']}  ({r['numbering']}; {r['total']} notes)\n")
    for intro in r.get("introductions", []):
        print(f"  [{intro['kind']}] {str(intro['note'])[:1200]}\n")
    for n in r["notes"]:
        print(f"  {n['chapter']}:{n['verse']}  [{n['support'] or '-'}]  {n['quote']}")
        print(f"      {n['note']}")
    if r.get("truncated"):
        print(f"\n  ... {r['truncated']}")
    if r.get("warning"):
        print(f"  {r['warning']}")


def cmd_alignment_diff(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_alignment_diff(conn, args.book, args.chapter, args.verse, args.verse_end)
    print(f"{r['reference']}: {r.get('agreed', 0)} words rendered alike, "
          f"{len(r['differences'])} rendered differently, {len(r['text_differs'])} in one base text only\n")
    for d in r["differences"]:
        print(f"  {d['verse']:>3}  {d['original']}   ULT: {d['ult']}   |   BSB: {d['bsb']}")
    for d in r["text_differs"]:
        print(f"  {d['verse']:>3}  {d['original']}   {d['kind']}: {d['english']}")
    if r.get("warning"):
        print(f"  {r['warning']}")


def cmd_variants(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_variants(conn, args.book, args.chapter, args.verse)
    print(f"{r['reference']} (masoretic numbering)\n")
    if not r["readings"]:
        print("  no scroll reading here that the Masoretic lacks")
        if r.get("warning"):
            print(f"  {r['warning']}")
        return EXIT_NOTHING
    current = None
    for row in r["readings"]:
        ref = f"{row['book']} {row['chapter']}:{row['verse']}"
        if ref != current:
            current = ref
            print(f"  {ref}")
        print(f"     {row['work_id']:14} reads {row['lemma']:14} "
              f"({row['extant_words']} words of the verse survive)")
    print("\n  lemma-level, fully-extant scroll words only; weigh by how much of the verse survives")


def cmd_quotations(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_links(conn, args.book, args.chapter, args.verse,
                     link_type=args.type, min_run=args.min_run)
    print(f"{r['reference']}\n")
    labels = {"quotation-greek": "quotes (Greek, New Testament -> Septuagint)",
              "inner-biblical": "quotes (Hebrew, within the Old Testament)",
              "quotation-hebrew": "matches a Hebrew New Testament -- CANDIDATES, verify in Greek",
              "allusion-lemma": "shares rare vocabulary with (allusion, not quotation)"}
    for kind, rows in r["links_from"].items():
        print(f"  {labels[kind]}:")
        for q in rows:
            eng = (f" = {q['to_book']} {q['to_english_chapter']}:{q['to_english_verse']}"
                   if q["to_english_chapter"] else "")
            strength = (f"rarity={q['idf_overlap']:5.1f}" if kind == "allusion-lemma"
                        else f"align={q['alignment']:3d} run={q['longest_run']:2d}")
            print(f"   {'*' if q['corroborated'] else ' '} {q['to_book']} {q['to_chapter']}:"
                  f"{q['to_verse']}{eng}   {strength} containment={q['containment']:.2f}")
    for kind, rows in r["links_to"].items():
        print(f"  quoted by ({kind}):")
        for q in rows:
            print(f"   {'*' if q['corroborated'] else ' '} {q['from_book']} {q['from_chapter']}:"
                  f"{q['from_verse']}   align={q['alignment']:3d} run={q['longest_run']:2d}"
                  f" containment={q['containment']:.2f}")
    if not r["links_from"] and not r["links_to"]:
        print("  no link found")
        return EXIT_NOTHING
    print("\n  * corroborated by an independent cross-reference list")


def cmd_parallel(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_parallel(conn, args.book, args.chapter, args.verse, target=args.target, source=args.source)
    shift = f"  (verse offset {r['verse_offset']:+d})" if "verse_offset" in r else ""
    print(f"{r['source']} ({r['source_work']})  ->  {r.get('target', '--')} ({r['target_work']}){shift}\n")
    if r.get("text"):
        print(f"  {r['text']}")
    if r.get("warning"):
        print(f"  warning: {r['warning']}")
        return EXIT_NOTHING


def cmd_align(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    result = lookup_alignment(conn, args.book, args.chapter, args.verse, args.from_scheme)
    print(f"{result['query']} (given as {result['from_scheme']})\n")
    for scheme, info in result["schemes"].items():
        ref = info["reference"] or "-- no counterpart --"
        print(f"  {scheme:<10} {ref:<16} {info['work_count']} works, e.g. {', '.join(info['example_works'])}")


def cmd_crossref(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    found = lookup_crossref(conn, args.book, args.chapter, args.verse, args.verse_end, min_votes=args.min_votes,
                            limit=args.limit, from_scheme=args.from_scheme)
    if not (found["links_from"] or found["links_to"]):
        print("No cross-references found.")
        return EXIT_NOTHING
    for heading, side in (("points to", "links_from"), ("is pointed to by", "links_to")):
        print(f"{found['reference']} {heading} {found['found'][side]}:")
        for r in found[side]:
            detail = ", ".join(r.get("verses") or r.get("names") or [])
            print(f"  {r['reference']:18} votes={r['votes']:<4} {detail}")

def cmd_search(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    r = lookup_search(conn, args.phrase, args.translation, args.book, args.limit)
    print(f"{r['occurrences']} occurrence(s) in {r['found_in']} verse(s) of {r['work_id']}")
    for m in r["matches"]:
        print(f"  {m['book']} {m['chapter']}:{m['verse']}  {m['text']}")
    if r.get("truncated"):
        print(f"  ... {r['truncated']}")
    return EXIT_FOUND if r["matches"] else EXIT_NOTHING


def cmd_works(conn: sqlite3.Connection, args: argparse.Namespace) -> int | None:
    for r in list_works(conn):
        print(f"{r['license_tier']:14} {r['work_id']:30} {r['title'] or ''}  ({r['license'] or 'no license recorded'})")


# As grep: a script can tell "nothing there" from "you asked wrongly".
EXIT_FOUND, EXIT_NOTHING, EXIT_BAD_REQUEST = 0, 1, 2
# Commands that take the end of a verse range as an option rather than a fourth word.
_RANGE_BY_OPTION = {"tn", "aligndiff", "crossref"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_word = sub.add_parser("word", help="Look up a Strong's number or lemma")
    p_word.add_argument("--strongs", help="e.g. G680 or H5060 (G/H prefix optional)")
    p_word.add_argument("--lemma", help="exact lemma match, e.g. σῴζω")
    p_word.add_argument("--book", help="restrict to one book, e.g. Mark")
    p_word.add_argument("--work-id", help="restrict to one source, e.g. macula-greek-sblgnt")
    p_word.set_defaults(func=cmd_word)

    p_conc = sub.add_parser("concordance", help="Every occurrence of a Strong's number, grouped by book")
    p_conc.add_argument("strongs", help="e.g. G4982 or H2930")
    p_conc.add_argument("--book", help="restrict to one book")
    p_conc.add_argument("--work-id", help="restrict to one source, e.g. macula-greek-sblgnt")
    p_conc.add_argument("--count-only", action="store_true",
                         help="just the total, not every occurrence")
    p_conc.set_defaults(func=cmd_concordance)

    p_search = sub.add_parser("search", help="Every verse containing an exact wording (BSB unless told otherwise)")
    p_search.add_argument("phrase", help='e.g. "on that day"; reign* matches a beginning')
    p_search.add_argument("--translation", help="e.g. WEB, KJV, sblgnt, ebible-grcbrent")
    p_search.add_argument("--book")
    p_search.add_argument("--limit", type=int, default=50)
    p_search.set_defaults(func=cmd_search)

    p_dom = sub.add_parser("domain", help="Every word sharing a Louw-Nida/SDBH domain code")
    p_dom.add_argument("code", help="e.g. 23.136")
    p_dom.set_defaults(func=cmd_domain)

    p_verse = sub.add_parser("verse", help="Translation text + morphology + notes for one verse")
    p_verse.add_argument("book", help="book name or code, e.g. Mark")
    p_verse.add_argument("chapter", type=int)
    p_verse.add_argument("verse", type=int)
    p_verse.add_argument("--translation", help="e.g. KJV, ASV, ebible-heb (default: the reading translation)")
    p_verse.set_defaults(func=cmd_verse)

    p_syntax = sub.add_parser(
        "syntax", help="Clause-level syntax + coreference for one verse (MACULA Hebrew/Greek only)")
    p_syntax.add_argument("book", help="book name or code, e.g. Mark")
    p_syntax.add_argument("chapter", type=int)
    p_syntax.add_argument("verse", type=int)
    p_syntax.add_argument("--work-id", dest="work_id",
                          help="restrict to one corpus, e.g. macula-greek-sblgnt")
    p_syntax.set_defaults(func=cmd_syntax)

    p_passage = sub.add_parser("passage", help="Translation text for a verse range")
    p_passage.add_argument("book", help="book name or code, e.g. Mark")
    p_passage.add_argument("chapter", type=int, help="start chapter")
    p_passage.add_argument("verse_start", type=int, nargs="?", help="omit for the whole chapter")
    p_passage.add_argument("verse_end", type=int, nargs="?", help="end verse (in --end-chapter, if given, else in `chapter`)")
    p_passage.add_argument("--end-chapter", type=int, help="if the passage spans chapters (default: same as `chapter`)")
    p_passage.add_argument("--translation", help="e.g. KJV, ASV, ebible-heb (default: the reading translation)")
    p_passage.add_argument("--notes", action="store_true", help="include translator/study notes in range")
    p_passage.set_defaults(func=cmd_passage)

    p_xref = sub.add_parser("crossref", help="Cross-references to and from a verse or passage")
    p_xref.add_argument("book", help="book name or code, e.g. Mark")
    p_xref.add_argument("chapter", type=int)
    p_xref.add_argument("verse", type=int)
    p_xref.add_argument("--verse-end", type=int, help="last verse of a passage")
    p_xref.add_argument("--min-votes", type=int, default=0, help="filter out low-confidence links")
    p_xref.add_argument("--limit", type=int, default=20)
    p_xref.add_argument("--from-scheme", default="english", choices=versification.SCHEMES,
                        help="scheme the reference is given in (default: english)")
    p_xref.set_defaults(func=cmd_crossref)

    p_trace = sub.add_parser("trace", help="Everything linking to a verse, with the evidence shown")
    p_trace.add_argument("book", help="book name or code, e.g. Heb")
    p_trace.add_argument("chapter", type=int)
    p_trace.add_argument("verse", type=int)
    p_trace.add_argument("--translation", help="scheme the reference is given in (default: English)")
    p_trace.add_argument("--leads", action="store_true",
                         help="also show crowd-assembled cross-references")
    p_trace.set_defaults(func=cmd_trace)

    p_inter = sub.add_parser("interlinear", help="Which original word each English word renders (ULT or BSB)")
    p_inter.add_argument("book", help="book name or code, e.g. Gen")
    p_inter.add_argument("chapter", type=int)
    p_inter.add_argument("verse", type=int)
    p_inter.add_argument("--interlinear", choices=sorted(INTERLINEARS), default="ult")
    p_inter.set_defaults(func=cmd_interlinear)

    p_sec = sub.add_parser("section", help="BSB section headings and parallel passages for a verse")
    p_sec.add_argument("book")
    p_sec.add_argument("chapter", type=int)
    p_sec.add_argument("verse", type=int)
    p_sec.add_argument("verse_end", type=int, nargs="?")
    p_sec.set_defaults(func=cmd_section)

    p_names = sub.add_parser("names", help="People and places: by name, or everyone named in a verse")
    p_names.add_argument("name", nargs="?")
    p_names.add_argument("--book")
    p_names.add_argument("--chapter", type=int)
    p_names.add_argument("--verse", type=int)
    p_names.set_defaults(func=cmd_names)

    p_gram = sub.add_parser("grammar", help="Hebrew and Greek grammar articles (unfoldingWord UHG, UGG)")
    p_gram.add_argument("--language", choices=sorted(GRAMMAR_WORKS), help="limit to one language")
    p_gram.add_argument("term", help="a slug, title or phrase -- e.g. gentilic, construct, dual, genitive, aorist")
    p_gram.add_argument("--full", action="store_true", help="print the first match in full")
    p_gram.set_defaults(func=cmd_grammar)

    p_tn = sub.add_parser("tn", help="unfoldingWord Translation Notes on a passage (a check on exegesis)")
    p_tn.add_argument("book", help="book name or code, e.g. Matt")
    p_tn.add_argument("chapter", type=int)
    p_tn.add_argument("verse", type=int, nargs="?")
    p_tn.add_argument("--verse-end", type=int)
    p_tn.add_argument("--support", help="only notes on one Translation Academy article, e.g. figs-metaphor")
    p_tn.add_argument("--intro", action="store_true", help="include the book and chapter introductions")
    p_tn.add_argument("--limit", type=int, default=60)
    p_tn.set_defaults(func=cmd_translation_notes)

    p_ad = sub.add_parser("aligndiff", help="Where the ULT and the Berean Interlinear render an original word differently")
    p_ad.add_argument("book", help="book name or code, e.g. Rom")
    p_ad.add_argument("chapter", type=int)
    p_ad.add_argument("verse", type=int)
    p_ad.add_argument("--verse-end", type=int)
    p_ad.set_defaults(func=cmd_alignment_diff)

    p_var = sub.add_parser("variants", help="Scroll readings the Masoretic text does not carry")
    p_var.add_argument("book", help="book name or code, e.g. Isa")
    p_var.add_argument("chapter", type=int)
    p_var.add_argument("verse", type=int, nargs="?", help="omit for the whole chapter")
    p_var.set_defaults(func=cmd_variants)

    p_quot = sub.add_parser("quotations", help="What this verse quotes, and who quotes it")
    p_quot.add_argument("book", help="book name or code, e.g. Heb")
    p_quot.add_argument("chapter", type=int)
    p_quot.add_argument("verse", type=int)
    p_quot.add_argument("--min-run", type=int, default=0,
                        help="drop pairs below this verbatim token run (8 = quotation)")
    p_quot.add_argument("--type", choices=sorted(LINK_TARGET_SCHEME),
                        help="restrict to one link class (default: all three)")
    p_quot.set_defaults(func=cmd_quotations)

    p_par = sub.add_parser("parallel", help="The same verse in another work, chapter- and verse-aligned")
    p_par.add_argument("book", help="book name or code, e.g. Ps")
    p_par.add_argument("chapter", type=int)
    p_par.add_argument("verse", type=int)
    p_par.add_argument("--source", help="translation the reference is given in (default: the reading translation)")
    p_par.add_argument("--target", required=True, help="translation to find it in")
    p_par.set_defaults(func=cmd_parallel)

    p_align = sub.add_parser("align", help="One reference as each versification scheme numbers it")
    p_align.add_argument("book", help="book name or code, e.g. Joel")
    p_align.add_argument("chapter", type=int)
    p_align.add_argument("verse", type=int)
    p_align.add_argument("--from-scheme", default="english", choices=versification.SCHEMES,
                         help="scheme the reference is given in (default: english)")
    p_align.set_defaults(func=cmd_align)

    p_works = sub.add_parser("works", help="List every ingested source and its license tier")
    p_works.set_defaults(func=cmd_works)

    argv = sys.argv[1:]
    if argv:
        argv = argv[:1] + bible_refs.split_reference(
            argv[1:], "--verse-end" if argv[0] in _RANGE_BY_OPTION else None)
    args = parser.parse_args(argv)
    try:
        conn = connect()
    except FileNotFoundError as e:
        raise SystemExit(str(e))
    try:
        code = args.func(conn, args) or EXIT_FOUND
        if code == EXIT_NOTHING and getattr(args, "book", None) and getattr(args, "chapter", None):
            problem = missing_reference(conn, bible_refs.resolve_book(args.book), args.chapter,
                                        getattr(args, "verse", None), getattr(args, "from_scheme", "english"))
            if problem:
                raise ValueError(problem)
        return code
    except ValueError as e:
        print(f"{args.command}: {e}", file=sys.stderr)
        return EXIT_BAD_REQUEST
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
