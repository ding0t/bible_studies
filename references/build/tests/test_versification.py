"""Moving a reference between numberings.

(book, chapter, verse) means different things in different works, and getting it wrong is silent:
lookup_verse('Joel', 3, 1, 'WEB') once returned the English of Joel 3:1 with the Hebrew of Hebrew
Joel 3:1 attached, which is English 2:28, the verse Acts 2 quotes.

The named cases were each read in both languages. The last section compares the wording of whole
Bibles, so a rebuild that puts verses in the wrong place fails here.
"""
import collections
import os
import re
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

import pytest

import lookup
import query
import source_files
import verse_numbering
import versification
from book_map import MACULA_USFM_TO_OSIS

DB_PATH = Path(__file__).parent.parent / "out" / "bible-text.db"
WLC, LXX = "morphhb-wlc", "ebible-grcbrent"


@pytest.fixture(scope="module")
def conn():
    if not DB_PATH.exists():
        pytest.skip(f"{DB_PATH} not built -- run `uv run python build.py` first")
    connection = query.connect()
    yield connection
    connection.close()


def ref(text):
    book, numbers = text.split()
    return (book, *map(int, numbers.split(":")))


def moved(conn, text, from_, to):
    places = versification.move(conn, *ref(text), from_, to).places
    return versification.places_text(places) if places else None


def text_of(conn, work, text):
    row = conn.execute("SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?", (work, *ref(text)))
    return row.fetchone()[0]


# --- named cases: (Hebrew or Greek or Latin, English) --------------------------------------------

HEBREW = [
    ("Joel 3:1", "Joel 2:28"), ("Joel 4:1", "Joel 3:1"), ("Mal 3:19", "Mal 4:1"), ("Hos 2:1", "Hos 1:10"),
    ("Hos 2:25", "Hos 2:23"), ("Hos 1:9", "Hos 1:9"), ("Dan 3:31", "Dan 4:1"), ("Dan 4:1", "Dan 4:4"),
    ("Dan 6:1", "Dan 5:31"), ("Dan 6:29", "Dan 6:28"), ("Num 17:23", "Num 17:8"), ("Num 17:1", "Num 16:36"),
    ("2Kgs 12:1", "2Kgs 11:21"), ("Jonah 2:1", "Jonah 1:17"), ("Job 40:26", "Job 41:2"), ("Ps 22:19", "Ps 22:18"),
    ("Exod 7:25", "Exod 7:25"), ("Num 16:35", "Num 16:35"), ("Gen 1:1", "Gen 1:1"),
]
GREEK = [
    ("Joel 3:1", "Joel 2:28"), ("Mal 3:19", "Mal 4:1"), ("Hos 2:1", "Hos 1:10"), ("Dan 6:1", "Dan 5:31"),
    ("Num 17:23", "Num 17:8"), ("Ps 22:1", "Ps 23:1"), ("Ps 9:22", "Ps 10:1"), ("Ps 113:9", "Ps 115:1"),
    ("Ps 147:1", "Ps 147:12"), ("Ps 50:3", "Ps 51:1"), ("Ps 150:1", "Ps 150:1"), ("Prov 24:12", "Prov 24:12"),
    ("Prov 31:10", "Prov 31:10"),
    # the books the Greek sets in another order
    ("1Kgs 21:1", "1Kgs 20:1"), ("1Kgs 20:1", "1Kgs 21:1"),                              # Ben-hadad; Naboth
    ("Mal 3:22", "Mal 4:5"), ("Mal 3:23", "Mal 4:6"), ("Mal 3:24", "Mal 4:4"),           # Elijah; the law of Moses
    ("Jer 26:2", "Jer 46:2"), ("Jer 27:1", "Jer 50:1"), ("Jer 28:1", "Jer 51:1"), ("Jer 29:1", "Jer 47:1"),
    ("Jer 31:1", "Jer 48:1"), ("Jer 25:14", "Jer 49:34"), ("Jer 25:19", "Jer 49:39"), ("Jer 32:15", "Jer 25:15"),
    ("Jer 38:35", "Jer 31:37"), ("Jer 38:36", "Jer 31:35"), ("Jer 38:37", "Jer 31:36"),
    ("Jer 38:31", "Jer 31:31"), ("Jer 38:34", "Jer 31:34"), ("Jer 51:30", "Jer 44:30"), ("Jer 51:31", "Jer 45:1"),
    # no rule covered these before 2026-12-29: each either had no answer or the wrong verse
    ("Jer 30:1", "Jer 49:7"), ("Jer 30:17", "Jer 49:1"), ("Jer 30:23", "Jer 49:28"),     # Edom; Ammon; Kedar
    ("Jer 30:29", "Jer 49:23"),                                                          # Damascus
    ("Num 1:24", "Num 1:26"), ("Num 1:36", "Num 1:24"), ("Num 1:37", "Num 1:25"),                 # Judah; Gad
    ("Ps 129:4", "Ps 130:4"), ("Ps 86:7", "Ps 87:7"), ("Ezek 21:18", "Ezek 21:13"), ("Ezek 7:10", "Ezek 7:10"),
    ("Prov 24:35", "Prov 30:15"), ("Prov 24:54", "Prov 31:1"),                           # the leech; Lemuel
    ("Dan 3:91", "Dan 3:24"), ("Dan 3:97", "Dan 3:30"),                                  # after the Song of the Three
    ("Exod 20:13", "Exod 20:14"), ("Exod 20:14", "Exod 20:15"), ("Exod 20:15", "Exod 20:13"),
    ("Num 26:15", "Num 26:19"), ("Lev 8:20", "Lev 8:21"), ("1Kgs 7:38", "1Kgs 7:1"), ("1Kgs 5:15", "1Kgs 5:1"),
    ("Exod 38:1", "Exod 37:1"), ("Exod 37:2", "Exod 36:9"), ("Exod 36:9", "Exod 39:2"),
]


@pytest.mark.parametrize("scheme,theirs,english", [
    *(("masoretic", *case) for case in HEBREW), *(("lxx", *case) for case in GREEK),
    ("latin", "Ps 22:1", "Ps 23:1"), ("latin", "Ps 50:3", "Ps 51:1")])
def test_a_verse_moves_to_english_and_back(conn, scheme, theirs, english):
    assert moved(conn, theirs, scheme, "english") == english
    assert versification.move(conn, *ref(english), "english", scheme).ref == ref(theirs)


@pytest.mark.parametrize("scheme,english,theirs", [
    ("masoretic", "Num 26:1", "Num 25:19 + 26:1"), ("masoretic", "1Kgs 22:43", "1Kgs 22:43 + 22:44"),
    ("scrollmapper-DRC", "Rev 13:1", "Rev 12:18 + 13:1"), ("sblgnt", "3John 1:14", "3John 1:14 + 1:15")])
def test_every_part_of_a_divided_verse_is_given(conn, scheme, english, theirs):
    assert moved(conn, english, "english", scheme) == theirs


@pytest.mark.parametrize("kept", ["Jer 2:2", "Jer 7:2", "1Sam 23:13", "Ezek 40:31"])
def test_a_verse_does_not_slide_into_the_gap_of_one_the_greek_lacks(conn, kept):
    assert versification.move(conn, *ref(kept), "lxx", "english").places[0] == ref(kept)


def test_two_english_verses_may_be_one_elsewhere(conn):
    assert moved(conn, "Isa 63:19", "masoretic", "english") == "Isa 63:19 + 64:1"
    assert moved(conn, "Isa 64:1", "english", "masoretic") == "Isa 63:19"
    assert moved(conn, "Ps 13:6", "masoretic", "english") == "Ps 13:5 + 13:6"


@pytest.mark.parametrize("english,to", [
    ("Prov 30:1", "lxx"), ("1Sam 17:31", "lxx"), ("Jer 33:14", "lxx"), ("Acts 8:37", "berean-bsb"), ("Acts 8:37", "sblgnt")])
def test_a_verse_the_text_lacks_has_no_place_in_it(conn, english, to):
    assert versification.move(conn, *ref(english), "english", to).places == ()


@pytest.mark.parametrize("greek,english", [
    ("Exod 38:18", "Exod 36:34 + 36:36"), ("Exod 39:10", "Exod 38:30"), ("Exod 39:11", "Exod 39:32"),
    ("Exod 39:13", "Exod 39:1"), ("Exod 39:16", "Exod 39:37 + 39:38"), ("Exod 39:19", "Exod 39:41"),
    ("Exod 39:21", "Exod 39:34 + 39:40"), ("Exod 39:12", None)])  # the gold left over is only in the Greek
def test_the_greek_tabernacle_chapters_as_read(conn, greek, english):
    assert moved(conn, greek, "lxx", "english") == english


@pytest.mark.parametrize("scheme,first,psalm", [
    ("masoretic", "Ps 54:1", 54), ("lxx", "Ps 53:1", 54), ("lxx", "Ps 20:1", 21), ("latin", "Ps 20:1", 21)])
def test_a_title_belongs_to_the_psalm_it_heads(conn, scheme, first, psalm):
    """Psalms 54 and 55, and many of David's, open with the same words."""
    assert versification.move(conn, *ref(first), scheme, "english").title == f"Ps {psalm}"


def test_a_psalm_title_is_said_to_be_one(conn):
    first = versification.move(conn, "Ps", 51, 1, "masoretic", "english")
    assert first.places == () and first.title == "Ps 51"
    assert moved(conn, "Ps 51:2", "masoretic", "lxx") == "Ps 50:2"
    assert query.lookup_alignment(conn, "Ps", 51, 1)["schemes"]["masoretic"]["title"] == "Ps 51:1 + 51:2"


def test_the_latin_additions_to_esther_are_not_taken_for_esther(conn):
    assert versification.move(conn, "Esth", 15, 1, "scrollmapper-DRC", "english").places == ()
    assert moved(conn, "Esth 9:1", "scrollmapper-DRC", "english") == "Esth 9:1"


def test_the_song_of_the_three_is_named_as_an_addition(conn):
    song = versification.move(conn, "Dan", 3, 52, "lxx", "english")
    assert song.places == () and song.outside[0] == "PrAzar"
    assert versification.move(conn, "Dan", 3, 52, "lxx", "masoretic").places == ()


@pytest.mark.parametrize("work,theirs,english", [
    ("scrollmapper-DRC", "Ps 23:1", "Ps 24:1"), ("ebible-engjps", "Dan 4:4", "Dan 4:4"),
    ("ebible-eng-web", "Rom 14:24", "Rom 16:25"), ("ebible-eng-web", "Matt 23:13", "Matt 23:14"),
    ("berean-msb", "Matt 23:14", "Matt 23:13"), ("scrollmapper-KJV", "Phil 1:16", "Phil 1:17"),
    ("scrollmapper-KJV", "Phil 1:17", "Phil 1:16"),
    ("scrollmapper-YLT", "Phil 1:16", "Phil 1:17"), ("scrollmapper-ASV", "Phil 1:16", "Phil 1:16"),
    ("scrollmapper-DRC", "Matt 5:4", "Matt 5:5"), ("sblgnt", "2Cor 13:13", "2Cor 13:14"),
    ("macula-greek-sblgnt", "2Cor 13:13", "2Cor 13:14"), ("lxx-lemmas", "JoshB 1:1", "Josh 1:1")])
def test_a_work_is_read_by_its_own_numbers(conn, work, theirs, english):
    assert moved(conn, theirs, work, "english") == english


def test_every_work_is_placed_in_a_tradition(conn):
    schemes = dict(conn.execute("SELECT work_id, versification FROM works").fetchall())
    assert set(schemes.values()) == set(versification.SCHEMES)
    assert schemes["ebible-engjps"] == "english" and schemes["scrollmapper-DRC"] == "latin"
    assert schemes["lxx-lemmas"] == "lxx" and schemes["scrollmapper-HebModern"] == "english"
    lost = conn.execute("SELECT work_id FROM works WHERE numbered_as IS NOT NULL AND numbered_as NOT IN "
                        "(SELECT work_id FROM verse_map)").fetchall()
    assert not lost


def test_an_unknown_numbering_is_refused(conn):
    with pytest.raises(ValueError, match="vulgata"):
        versification.move(conn, "Ps", 23, 1, "vulgata", "english")


# --- the lookups ---------------------------------------------------------------------------------

def test_verse_lookup_attaches_the_words_of_the_same_verse(conn):
    joel = query.lookup_verse(conn, "Joel", 3, 1, "WEB")
    assert joel["aligned_references"] == {"masoretic": "Joel 4:1", "lxx": "Joel 4:1"}
    assert "pour.out" not in " ".join(str(m["gloss"]) for m in joel["morphology"])
    assert "pour.out" in " ".join(str(m["gloss"]) for m in query.lookup_verse(conn, "Joel", 2, 28, "WEB")["morphology"])

    psalm = query.lookup_verse(conn, "Ps", 22, 18, "BSB")
    assert [m["strongs_id"] for m in psalm["morphology"] if m["work_id"] == WLC][0].startswith("2505")  # "divide"
    almonds = query.lookup_verse(conn, "Num", 17, 8, "WEB")["morphology"]
    assert "8247" in {m["strongs_id"] for m in almonds if m["work_id"] == "macula-hebrew-wlc"}
    assert {"καρυον", "κάρυον"} & {m["lemma"] for m in almonds if m["work_id"] == "lxx-lemmas"}
    # the Greek New Testament is numbered by its own edition too
    grace = query.lookup_verse(conn, "2Cor", 13, 14, "BSB")["morphology"]
    assert "χάρις" in {m["lemma"] for m in grace if m["work_id"] == "macula-greek-sblgnt"}
    assert "aligned_references" not in query.lookup_verse(conn, "Gen", 1, 1, "WEB")


def test_a_lookup_missing_a_verse_says_where_it_is(conn):
    warning = query.lookup_verse(conn, "Joel", 4, 1, "WEB")["warning"]
    assert "check the reference" in warning or "no" in warning
    assert query.lookup_verse(conn, "Acts", 8, 37, "BSB")["text"] is None


def test_crossrefs_are_found_from_a_hebrew_number(conn):
    aligned = query.lookup_crossref(conn, "Joel", 3, 1, from_scheme="masoretic", limit=5)
    assert any(r["reference"].startswith("Acts 2:") for r in aligned["links_from"])
    assert query.lookup_crossref(conn, "Ps", 151, 1, from_scheme="lxx")["links_from"] == []


def test_trace_and_variants_read_the_hebrew_at_the_english_psalm_verse(conn):
    assert "בְגָדַ" in query.lookup_trace(conn, "Ps", 22, 18)["original"]
    assert query.lookup_variants(conn, "Ps", 22, 16)["reference"] == "Ps 22:17"


@pytest.mark.parametrize("english,greek", [  # each quoted in the New Testament from the Greek
    ("Ps 40:6", "Ps 39:7"), ("Ps 45:6", "Ps 44:7"), ("Ps 102:25", "Ps 101:26"), ("Ps 22:22", "Ps 21:23"),
    ("Ps 69:22", "Ps 68:23"), ("Ps 110:1", "Ps 109:1"), ("Ps 118:22", "Ps 117:22")])
def test_parallel_finds_the_greek_the_new_testament_quotes(conn, english, greek):
    result = query.lookup_parallel(conn, *ref(english), source="WEB", target="Brenton-LXX")
    assert result["target"] == greek and result["text"]


def test_parallel_reads_every_part_and_says_when_there_is_none(conn):
    assert "σῶμα" in query.lookup_parallel(conn, "Ps", 40, 6, source="WEB", target="Brenton-LXX")["text"]
    numbers = query.lookup_parallel(conn, "Num", 26, 1, target="WLC")
    assert [p["reference"] for p in numbers["parts"]] == ["Num 25:19", "Num 26:1"]
    absent = query.lookup_parallel(conn, "Prov", 30, 1, source="WEB", target="Brenton-LXX")
    assert absent["text"] is None and absent["target"] == "no counterpart" and absent["warning"]


def test_the_shared_library_takes_a_text_or_a_tradition():
    """The MCP server and the command line both answer through lookup.py."""
    def align(**args):
        return lookup.call("bible_align", args)["result"]
    assert align(reference="Ps 23:1", translation="DRC")["schemes"]["english"]["reference"] == "Ps 24:1"
    assert align(reference="Ps 22:1", from_scheme="vulgate")["schemes"]["english"]["reference"] == "Ps 23:1"
    assert "sblgnt" in align(reference="2 Cor 13:14")["schemes"]["english"]["works_that_differ"]["2Cor 13:13"]


def test_a_verse_that_is_not_in_the_text_asked_about_is_said_to_be_missing(conn):
    assert "ebible-grcbrent has no Jer 26:1" in query.lookup_alignment(conn, "Jer", 26, 1, "lxx")["warning"]
    assert "no chapter 17" in query.lookup_alignment(conn, "Rom", 17, 1)["warning"]
    assert "warning" not in query.lookup_alignment(conn, "Joel", 2, 28)


# --- the wording of whole Bibles ------------------------------------------------------------------

def test_every_verified_hebrew_number_uhb_states_is_the_one_given(conn):
    """UHB records the Hebrew number of each verse itself, and no part of verse_map was made from it."""
    rows = conn.execute("SELECT book, chapter, verse, alt_chapter, alt_verse FROM versification_map "
                        "WHERE verse > 0 AND source IN ('explicit', 'verse+verified')").fetchall()
    assert len(rows) > 1900
    wrong = [tuple(r) for r in rows if (r["book"], r["alt_chapter"], r["alt_verse"]) not in
             versification.move(conn, r["book"], r["chapter"], r["verse"], "english", "masoretic").places]
    # UHB's bare "1" was filed under chapter 11; Hebrew 12:1 is the verse, "seven years old"
    assert [w for w in wrong if w[:3] != ("2Kgs", 11, 21)] == []


def test_the_hebrew_numbers_the_jps_prints_are_the_ones_given(conn):
    """The 1917 JPS prints "(3-19)" where a Hebrew verse begins under another number. The build takes these
    out of the text and reads nothing from them, so they are a second outside check on every Old Testament verse."""
    held = source_files.HELD_DIR / "engjps" / "engjps_usfm.zip"
    if not held.exists():
        pytest.skip("bible-source-files submodule not checked out")
    checked, wrong = 0, set()
    with zipfile.ZipFile(held) as zf:
        for name in sorted(n for n in zf.namelist() if n.endswith(".usfm")):
            text = zf.read(name).decode("utf-8")
            book, chapter = MACULA_USFM_TO_OSIS[re.search(r"\\id (\w+)", text)[1]], 0
            for c, v, words in re.findall(r"\\c (\d+)|\\v (\d+)\s((?:(?!\\[cv] ).)*)", text, re.S):
                if c:
                    chapter = int(c)
                    continue
                stated = [(book, int(a), int(b)) for a, b in re.findall(r"\((\d+)-(\d+)\)", words)]
                ours = {*versification.move(conn, book, chapter, int(v), "english", "masoretic").places}
                if book == "Ps" and v == "1":
                    ours.update(versification.title_of(conn, chapter, "masoretic"))
                checked += 1
                if not set(stated or [(book, chapter, int(v))]) <= ours:
                    wrong.add((book, chapter))
    assert checked == 23145
    assert wrong == {("Exod", 20), ("Deut", 5),  # it counts the four short commandments as one verse
                     ("Neh", 7),                  # it has verse 68, which the Leningrad Codex lacks
                     ("Ps", 70)}                  # this copy leaves out that psalm's numbers


def test_every_english_verse_finds_its_own_hebrew(conn):
    def texts(work):
        return {(b, c, v): verse_numbering.hebrew_words(t) for b, c, v, t in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id=?", (work,))}
    hebrew, wrong = texts(WLC), []
    for place, words in texts("uw-uhb").items():
        if place[2] == 0:
            continue
        there = set().union(*(hebrew.get(p, ()) for p in versification.move(conn, *place, "english", WLC).places))
        if len(words & there) < .8 * len(words):
            wrong.append(place)
    assert wrong == [("Neh", 7, 68)]  # the Leningrad Codex has no such verse


@pytest.mark.parametrize("work", ["ebible-engjps", "scrollmapper-DRC", "scrollmapper-CPDV", "scrollmapper-Geneva1599",
                                  "ebible-eng-web", "scrollmapper-ASV", "scrollmapper-KJV"])
def test_an_english_bible_reads_as_the_verse_it_is_placed_at(conn, work):
    def texts(w):
        return {(b, c, v): verse_numbering.english_words(t) for b, c, v, t in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id=?", (w,))}
    alike, misplaced, total = verse_numbering.SameLanguage(texts("berean-bsb")), [], 0
    for place, words in texts(work).items():
        english = versification.move(conn, *place, work, "english").ref
        if english not in alike.hub or not words:
            continue
        total += 1
        here = alike.likeness(words, english)
        if here < .25:
            best = alike.nearest(words, place[0], 1)
            if best and alike.likeness(words, best[0]) > here + .25:
                misplaced.append((place, english, best[0]))
    assert len(misplaced) <= .003 * total, misplaced[:8]


def test_two_copies_of_the_septuagint_agree(conn):
    """Brenton's text and the lemma file are numbered apart and were placed apart, so the same Greek
    sentence must reach the same English verse from both. Only a sentence found once can be compared:
    Numbers 7 gives the same offering twelve times, and "the word of the LORD came to me" is everywhere."""
    by_words = collections.defaultdict(list)
    for place, text in verse_numbering._texts(conn, LXX).items():
        by_words[place[0]].append((place, verse_numbering.greek_words(text)))
    same, different = 0, []
    for place, lemma in verse_numbering._lemma_texts(conn, "lxx-lemmas").items():
        if place[0] not in ("Exod", "Num", "1Kgs", "Prov", "Jer", "Dan", "Mal"):
            continue
        words = verse_numbering.greek_words(lemma)
        (best, there), (second, _) = sorted(
            ((len(w & words) / (len(w | words) or 1), p) for p, w in by_words[place[0]]), reverse=True)[:2]
        if best < .5 or best - second < .2 or len(words) < 6:
            continue
        ours = versification.move(conn, *place, "lxx-lemmas", "english").places
        theirs = versification.move(conn, *there, LXX, "english").places
        if set(ours) & set(theirs) or ours == theirs:
            same += 1
        else:
            different.append((place, ours, there, theirs))
    assert same > 1000 and len(different) <= 3, (same, different)


def test_the_lemma_file_counts_on_through_proverbs(conn):
    assert moved(conn, "Prov 32:1", "lxx-lemmas", "english") == "Prov 25:1"
    assert moved(conn, "Prov 36:27", "lxx-lemmas", "english") == "Prov 29:27"


def test_the_greek_names_the_nation_the_english_does(conn):
    for greek, stem in [("Jer 26:2", "αιγυπτ"), ("Jer 31:1", "μωαβ"), ("Jer 30:29", "δαμασκ"), ("Jer 30:23", "κηδαρ")]:
        plain = "".join(c for c in unicodedata.normalize("NFD", text_of(conn, LXX, greek).lower())
                        if not unicodedata.combining(c))
        nation = {"αιγυπτ": "Egypt", "μωαβ": "Moab", "δαμασκ": "Damascus", "κηδαρ": "Kedar"}[stem]
        assert stem in plain and nation in text_of(conn, "berean-bsb", moved(conn, greek, "lxx", "english"))


_PLACE_TWO_BOOKS = """
import hashlib, sqlite3, sys
import verse_numbering as vn
conn = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
books = ("Ps", "Jer")
greek = {r: vn.greek_words(t) for r, t in vn._texts(conn, vn.GREEK).items() if r[0] in books}
hebrew = {r: vn.hebrew_words(t) for r, t in vn._texts(conn, "uw-uhb").items() if r[0] in books}
alike = vn.GreekToHebrew(hebrew, [(w, r) for r, w in greek.items()])
placed = vn.place(greek, {r: len(w) for r, w in greek.items()}, alike, vn.reviewed_greek(greek))
print(hashlib.sha256(repr(sorted(placed.items())).encode()).hexdigest())
"""


def test_the_numbering_comes_out_the_same_every_time(conn):
    """Sets are read in a different order each run, and until 2026-12-29 a tie went to whichever verse
    came first: Psalm 130:4 had a Greek verse in one build and none in the next."""
    runs = [subprocess.Popen([sys.executable, "-c", _PLACE_TWO_BOOKS, str(DB_PATH)], stdout=subprocess.PIPE, text=True,
                             cwd=DB_PATH.parent.parent, env={**os.environ, "PYTHONHASHSEED": seed})
            for seed in ("1", "2", "3")]
    answers = {run.communicate(timeout=60)[0] for run in runs}
    assert len(answers) == 1 and answers.pop().strip()
