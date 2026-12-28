"""lookup_verse/lookup_passage empty-result diagnostics.

An empty result (verses: [] / text: None) looks the same whether the caller typo'd the book
code, asked a translation for a book it doesn't cover, or gave a bad chapter/verse -- see
_empty_result_reason in query.py. These pin the three cases apart so a future edit can't quietly
collapse them back into one indistinguishable "nothing found".
"""
from pathlib import Path

import pytest

import query

DB_PATH = Path(__file__).parent.parent / "out" / "bible-text.db"


@pytest.fixture(scope="module")
def conn():
    if not DB_PATH.exists():
        pytest.skip(f"{DB_PATH} not built -- run `uv run python build.py` first")
    connection = query.connect()
    yield connection
    connection.close()


def test_unknown_book_is_refused(conn):
    with pytest.raises(ValueError, match="'2Kng' is not a book name or code. Did you mean"):
        query.lookup_verse(conn, "2Kng", 4, 42)


def test_valid_book_not_covered_by_translation_warns(conn):
    # ebible-grc-tisch is a Greek NT text -- Genesis is a real OSIS book it simply doesn't have.
    result = query.lookup_passage(conn, "Gen", 1, 1, 3, translation="ebible-grc-tisch")
    assert result["verses"] == []
    assert "has no verses for Gen at all" in result["warning"]


def test_uncovered_book_names_the_works_that_carry_it(conn):
    """The Septuagint spans two works: Brenton has no Odes, Swete does. A bare 'not covered' read
    as 'not in the repo' to an agent once, so the warning names where the book actually is."""
    result = query.lookup_verse(conn, "Odes", 1, 1, translation="ebible-grcbrent")
    assert result["text"] is None
    assert "Odes is in: swete-lxx" in result["warning"]


def test_translation_held_only_in_study_notes_points_to_study_verse(conn):
    """The ESV is not in bible-text.db at all. This used to answer that the translation 'may not
    cover that book', sending the caller after a coverage gap that does not exist."""
    with pytest.raises(ValueError, match="'ESV' is not a translation in bible-text.db.*study_verse"):
        query.lookup_verse(conn, "John", 3, 16, translation="ESV")


def test_a_book_by_name_is_the_book(conn):
    """A name used to earn a warning naming the code, or, in a concordance, an empty list."""
    for name, code in [("Tobit", "Tob"), ("1 Samuel", "1Sam"), ("Psalms of Solomon", "PsSol")]:
        assert query.lookup_verse(conn, name, 1, 1)["book"] == code
    assert query.lookup_concordance(conn, "G932", book="Matthew") == \
        query.lookup_concordance(conn, "G932", book="Matt") != []


def test_bad_verse_in_covered_book_warns(conn):
    result = query.lookup_verse(conn, "Jude", 1, 999)
    assert result["text"] is None
    assert result["warning"] == "Jude 1 has 25 verses; there is no verse 999."


def test_found_verse_has_no_warning(conn):
    result = query.lookup_verse(conn, "2Kgs", 4, 42)
    assert result["text"] is not None
    assert "warning" not in result


def test_translation_codes_resolve_to_works_that_exist(conn):
    """Resolution used to build 'scrollmapper-{code}' by convention. Five codes live under a
    different prefix -- WEB, SBLGNT, Brenton-LXX, Tischendorf, Delitzsch -- so asking for them by
    name hit a work_id that does not exist and came back empty. WEB is this repo's default English
    text, so the most ordinary lookup there is was silently returning nothing."""
    for code, expected in [("WEB", "ebible-eng-web"), ("SBLGNT", "sblgnt"),
                           ("Brenton-LXX", "ebible-grcbrent"), ("KJV", "scrollmapper-KJV")]:
        assert query._resolve_work_id(conn, code) == expected
        assert conn.execute("SELECT 1 FROM works WHERE work_id=?", (expected,)).fetchone()


def test_default_english_lookup_returns_text(conn):
    assert query.lookup_verse(conn, "Joel", 2, 28, "WEB")["text"]


def test_a_prefixed_strongs_number_does_not_mix_the_testaments(conn):
    """Strong's numbers are stored bare, so G1242 and H1242 are one string in the table -- diatheke
    and boqer, 'covenant' and 'morning'. Without a language filter a Greek word study silently
    collects Hebrew hits. The collision predates the Septuagint tagging; adding 566k Strong's-tagged
    Greek rows is what made it loud enough to notice."""
    greek = {r["work_id"] for r in query.lookup_concordance(conn, "G1242")}
    hebrew = {r["work_id"] for r in query.lookup_concordance(conn, "H1285")}
    assert greek and hebrew
    assert not (greek & hebrew), "a prefixed lookup reached into the other language"
    assert "lxx-lemmas" in greek, "the Septuagint should answer a Greek concordance"
    # unprefixed stays unfiltered -- the caller did not say which numbering they meant
    assert {r["work_id"] for r in query.lookup_concordance(conn, "1242")} > greek


def test_septuagint_is_reachable_by_strongs_number(conn):
    """The Septuagint had no Strong's tagging at all, so a word could not be followed across the
    testaments -- and the Septuagint is the Old Testament as the New Testament's authors read it."""
    rows = query.lookup_concordance(conn, "G1242")
    assert sum(1 for r in rows if r["work_id"] == "lxx-lemmas") > 100


def test_hebrew_strongs_matches_however_each_source_stores_it(conn):
    # MACULA stores ʾemunah as "0530" and the WLC morphology as "530", "b/530", "c/d/530". An exact
    # string match counted 0 and 15; the pop-up, which parses the id, said 49.
    def count(strongs, work_id):
        return query.lookup_concordance(conn, strongs, work_id=work_id, count_only=True)[0]["count"]

    # The two WLC taggings agree. This read 34 for morphhb-wlc until 2026-11-05, when the ingest
    # stopped losing the tags of every word after a line break in the OSIS (build.morphhb_words).
    assert count("H530", "macula-hebrew-wlc") == 49
    assert count("H530", "morphhb-wlc") == 49
    first = query.lookup_concordance(conn, "H0530", work_id="macula-hebrew-wlc")
    assert ("Exod", 17, 12) in {(r["book"], r["chapter"], r["verse"]) for r in first}


def test_lettered_strongs_counts_only_when_asked_for(conn):
    # 0539a is "foster-father": a plain H539 query leaves it out, as the pop-up does, and a
    # lettered query returns it alone.
    rows = query.lookup_word(conn, strongs="H539")
    assert {r["strongs_id"] for r in rows if r["work_id"] == "macula-hebrew-wlc"} == {"0539"}
    lettered = query.lookup_concordance(conn, "H539a", work_id="macula-hebrew-wlc")
    assert lettered and len(lettered) < 96


def test_parse_strongs_id_leaves_compounds_out():
    assert query.parse_strongs_id("c/d/530") == (530, "")
    assert query.parse_strongs_id("2530 a") == (2530, "a")
    assert query.parse_strongs_id("0539a") == (539, "a")
    assert query.parse_strongs_id("1537+4053") is None
    assert query.parse_strongs_id("1886a|0725") is None


# --- counting and searching -------------------------------------------------

def test_a_count_is_per_source_and_never_a_sum(conn):
    """G932 was reported as 581, which is the Septuagint's 419 and the New Testament's 162 added."""
    counts = {r["work_id"]: r["count"] for r in query.lookup_concordance(conn, "G932", count_only=True)}
    assert counts == {"lxx-lemmas": 419, "macula-greek-sblgnt": 162}


def test_a_count_of_nothing_is_a_row_saying_nought(conn):
    rows = query.lookup_concordance(conn, "G932", book="Phlm", count_only=True)
    assert [r["count"] for r in rows] == [0]


def test_a_work_without_word_tags_or_in_the_other_language_is_refused(conn):
    with pytest.raises(ValueError, match="no word tagging"):
        query.lookup_concordance(conn, "G932", work_id="berean-bsb")
    with pytest.raises(ValueError, match="is a Greek number"):
        query.lookup_concordance(conn, "G932", work_id="macula-hebrew-wlc")


def test_a_tagged_work_asked_for_as_a_translation_gives_its_text(conn):
    result = query.lookup_verse(conn, "John", 1, 1, translation="macula-greek-sblgnt")
    assert result["text"].startswith("Ἐν ἀρχῇ")
    assert {m["work_id"] for m in result["morphology"]} == {"macula-greek-sblgnt"}


def test_a_passage_without_verses_is_the_chapter(conn):
    assert len(query.lookup_passage(conn, "Ps", 117)["verses"]) == 2
    assert len(query.lookup_passage(conn, "Rom", 8, 28)["verses"]) == 1


def test_search_agrees_with_a_direct_reading_of_the_text(conn):
    found = query.lookup_search(conn, "on that day", "KJV", "Zechariah", limit=3)
    texts = [r[0].lower() for r in conn.execute(
        "SELECT text FROM verses WHERE work_id='scrollmapper-KJV' AND book='Zech'")]
    assert found["found_in"] == sum("on that day" in t for t in texts)
    greek = query.lookup_search(conn, "εν αρχη ην ο λογος", "sblgnt")
    assert [(m["book"], m["chapter"], m["verse"]) for m in greek["matches"]] == [("John", 1, 1)]


@pytest.mark.parametrize("phrase", ["בראשית ברא", "ביום ההוא", "על פני", "כה אמר יהוה", "יהוה צבאות"])
def test_hebrew_wording_counts_agree_across_two_editions(conn, phrase):
    """morphhb-wlc divides its prefixes with slashes and scrollmapper-WLC does not. The first cut
    found "in the beginning God created" nowhere, and a hand count of the same text agreed with it."""
    divided = query.lookup_search(conn, phrase, "WLC")["occurrences"]
    plain = query.lookup_search(conn, phrase, "scrollmapper-WLC")["occurrences"]
    assert divided > 0 and abs(divided - plain) <= 1


@pytest.mark.parametrize("typed,strongs,book", [
    ("חסד", "H2617", "Ps"), ("חֶסֶד", "H2617", "Ps"), ("αγαπη", "G26", "1John"), ("ἀγάπη", "G26", "1John")])
def test_a_word_is_found_with_or_without_its_points(conn, typed, strongs, book):
    rows = [r for r in query.lookup_word_annotated(conn, lemma=typed, book=book) if "warning" not in r]
    known = query.lookup_word(conn, strongs=strongs, book=book)
    refs = {(r["chapter"], r["verse"]) for r in rows if r["work_id"].startswith("macula")}
    assert refs and refs >= {(r["chapter"], r["verse"]) for r in known if r["work_id"].startswith("macula")}


def test_a_greek_word_is_found_in_both_testaments_however_it_is_typed(conn):
    """The Septuagint's lemmas carry no accents and MACULA's do, so each spelling found one of them."""
    counts = [{w: sum(r.get("work_id") == w for r in query.lookup_word_annotated(conn, lemma=typed))
               for w in ("lxx-lemmas", "macula-greek-sblgnt")} for typed in ("ἀγάπη", "αγαπη")]
    assert counts[0] == counts[1] == {"lxx-lemmas": 19, "macula-greek-sblgnt": 116}


def test_a_septuagint_passage_says_which_english_verses_it_is(conn):
    psalm = query.lookup_passage(conn, "Ps", 23, 1, 2, translation="Brenton-LXX")
    assert psalm["english_reference"] == "Ps 24:1 to Ps 24:2"
    assert "english_reference" not in query.lookup_passage(conn, "Gen", 1, 1, 3, translation="Brenton-LXX")
