"""No verse carries what is not its wording. The build left codes, Strong's numbers and publisher's notes in
twenty texts for months, because every other test asks whether a verse is there and none asked what is in it."""
import collections
import pathlib
import re
import sqlite3

import pytest

import build
import clean_text

DB = pathlib.Path(build.DB_PATH)

# Left out of most critical editions, so its absence is an edition's judgement and never a fault of the copy.
MANUSCRIPTS = ("Matt 17:21 18:11 23:14 Mark 7:16 9:44 9:46 11:26 15:28 Luke 17:36 23:17 John 5:4 "
               "Acts 8:37 15:34 24:7 28:29 Rom 16:24")
_LATER_JUDGEMENTS = "Matt 21:44 Luke 24:12 24:40 John 21:25"  # Tischendorf's eighth edition left these out too
_OEB = "Ps 105:6 113:6 Luke 22:20 24:12 24:40"

# Every other verse a text lacks. A gap that is not here is new: read the source before adding it.
GAPS = {
    "ebible-grc-tisch": _LATER_JUDGEMENTS,
    "scrollmapper-Noyes": _LATER_JUDGEMENTS,  # he translated Tischendorf
    "sblgnt": "Rom 16:25-27",
    "scrollmapper-LEB": "Neh 7:68 Rom 16:25-27",
    "scrollmapper-StatResGNT": "Matt 16:3 Mark 16:9-20 Luke 22:43-44 John 7:53 8:1-11",
    "scrollmapper-OEB": _OEB,
    "scrollmapper-OEBcth": _OEB,
    "scrollmapper-Rotherham": "Matt 23:13",  # he numbers the one woe he prints 23:14
    "scrollmapper-Tyndale": "Rev 21:26",
    # holes in the copy
    "scrollmapper-KJVPCE": "Josh 15:1 Job 7:1 Hos 8:1 Rom 8:1",
    "scrollmapper-DRC": "1Kgs 17:19 Neh 7:46 Prov 30:29",
    "scrollmapper-CPDV": "Lev 15:23 Num 15:12",
}


@pytest.fixture(scope="module")
def conn():
    if not DB.exists():
        pytest.skip(f"{DB} not built -- run `uv run python build.py` first")
    connection = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    yield connection
    connection.close()


def refs(text: str) -> set[tuple[str, int, int]]:
    found, book = set(), None
    for word in text.split():
        if ":" in word:
            chapter, verse = word.split(":")
            first, _, last = verse.partition("-")
            found |= {(book, int(chapter), v) for v in range(int(first), int(last or first) + 1)}
        else:
            book = word
    return found


def test_no_verse_holds_anything_but_its_wording(conn):
    language = dict(conn.execute("SELECT work_id, language FROM works"))
    found = collections.defaultdict(list)
    # a scroll's gaps and the editors' signs for them are its content
    for work, book, chapter, verse, text in conn.execute(
            "SELECT work_id, book, chapter, verse, text FROM verses WHERE work_id NOT LIKE 'dss-%'"):
        if left := clean_text.leftovers(work, language[work], text):
            found[work].append(f"{book} {chapter}:{verse} {left[:3]}")
    assert not found, "\n".join(f"{w}: {len(v)} verses, e.g. {', '.join(v[:3])}" for w, v in found.items())


@pytest.mark.parametrize("work,language,given,wanted", [
    ("scrollmapper-YLT", "en", "darkness <FI>is<Fi> on the face <FI>it<Fi> , for", "darkness is on the face it, for"),
    ("berean-bsb", "eng", "the total number of men was 38,000 .", "the total number of men was 38,000."),
    ("berean-bsb", "eng", "(for he had removed it . . .) and", "(for he had removed it . . .) and"),
    ("scrollmapper-Tyndale", "en", "destroyed in one daye .xxiii. thousande", "destroyed in one daye .xxiii. thousande"),
    ("scrollmapper-TR", "grc", "αυτων επορνευσαν 4203 και επεσον", "αυτων επορνευσαν και επεσον"),
    ("scrollmapper-BBE", "en", "...", "..."),
    ("scrollmapper-Haweis", "en", "Amen. Written to the Hebrews from Italy by Timothy. \\p", "Amen."),
    ("ebible-engjps", "eng", "forgive their sin — ; and if not", "forgive their sin — ; and if not"),
])
def test_marks_go_and_words_stay(work, language, given, wanted):
    assert clean_text.clean(work, language, given) == wanted


def test_a_verse_is_looked_for_in_the_text_it_was_joined_to(conn):
    byzantine = dict(((b, c, v), t) for b, c, v, t in conn.execute(
        "SELECT book, chapter, verse, text FROM verses WHERE work_id='scrollmapper-Byz'"))
    assert byzantine["Rom", 16, 25].startswith("τω δε δυναμενω") and byzantine["Rom", 14, 23].endswith("αμαρτια εστιν")
    warned = {tuple(r) for r in conn.execute("SELECT book, chapter, verse FROM notes WHERE work_id='scrollmapper-Byz'")}
    assert warned == {ref for ref, text in byzantine.items() if re.search(r"\b(OMIT|OR)\b", text)}


def test_a_joined_verse_is_given_and_an_omitted_one_is_not(conn):
    def held(work, book, chapter, verse):
        return [tuple(r) for r in conn.execute(
            "SELECT chapter, verse FROM verse_map m JOIN works w ON m.work_id = COALESCE(w.numbered_as, w.work_id) "
            "WHERE w.work_id=? AND english_book=? AND english_chapter=? AND english_verse=? AND m.book IS NOT NULL",
            (work, book, chapter, verse))]
    assert held("scrollmapper-DRC", "Isa", 46, 13) == [(46, 12)]
    assert held("scrollmapper-OEB", "Ps", 100, 5) == [(100, 1)]
    # 11:25 has most of the words of 11:26, which the oldest manuscripts lack
    assert held("berean-bsb", "Mark", 11, 26) == [] == held("scrollmapper-ASV", "Luke", 17, 36)


def test_every_missing_verse_is_accounted_for(conn):
    kjv = {tuple(r) for r in conn.execute("SELECT book, chapter, verse FROM verses WHERE work_id='scrollmapper-KJV' AND verse>0")}
    problems = []
    for work, numbered_as in conn.execute(
            "SELECT work_id, numbered_as FROM works WHERE language IN ('en','eng','grc') AND work_id NOT LIKE 'targum-%' "
            "AND versification <> 'lxx' AND work_id IN (SELECT work_id FROM verses GROUP BY 1 HAVING COUNT(*) > 4000)").fetchall():
        have = {tuple(r) for r in conn.execute("SELECT book, chapter, verse FROM verses WHERE work_id=?", (work,))}
        placed = collections.defaultdict(set)
        for *own, book, chapter, verse in conn.execute(
                "SELECT book, chapter, verse, english_book, english_chapter, english_verse FROM verse_map "
                "WHERE work_id=? AND book IS NOT NULL", (numbered_as or work,)):
            placed[tuple(own)].add((book, chapter, verse))
        reached = set().union(*(placed.get(ref, {ref}) for ref in have))
        books = {book for book, _, _ in have}
        missing = {ref for ref in kjv - reached if ref[0] in books} - refs(MANUSCRIPTS)
        if missing != refs(GAPS.get(work, "")):
            by_book = " ".join(f"{b} {c}:{v}" for b, c, v in sorted(missing))
            problems.append(f'    "{work}": "{by_book}",')
    assert not problems, "\n".join(problems)
