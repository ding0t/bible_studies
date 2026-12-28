"""Word studies whose answers are known from somewhere else: a printed concordance, a lexicon's own
count, a New Testament quotation. A change to a source, the build or a query that moves one is found
here before a study rests on it."""
import json
import unicodedata

import pytest

import lookup
import query


@pytest.fixture(scope="module")
def conn():
    if not query.DB_PATH.exists():
        pytest.skip(f"{query.DB_PATH} not built -- run `uv run python build.py` first")
    connection = query.connect()
    yield connection
    connection.close()


def study(reference, word=None, **more):
    answer = lookup.call("bible_word_study", {"reference": reference, "word": word, **more})
    assert answer["status"] == "ok", answer
    return answer["result"]


def same(found, expected):
    """Greek and Hebrew marks have more than one legal order, and the sources use them all."""
    return unicodedata.normalize("NFC", found) == unicodedata.normalize("NFC", expected)


def one(reference, word, **more):
    words = study(reference, word, **more)["words"]
    assert len(words) == 1, [w["headword"] for w in words]
    return words[0]


# The New Testament counts are those of the printed concordances to the critical text.
@pytest.mark.parametrize("reference,word,word_id,uses", [
    ("John 3:7", "must", "G1163", 101),            # MACULA files it under "bind"
    ("1 John 4:8", "G26", "G26", 116),
    ("Eph 1:4", "ἄμωμος", "G299", 8),              # not the spice ἄμωμον of Revelation 18:13
    ("Matt 24:29", "Immediately", "G2112", 35),    # not εὐθύς
    ("Rom 12:2", "G1381", "G1381", 22),            # MACULA adds the noun at Hebrews 3:9
    ("Acts 22:8", "Ναζωραῖος", "G3480", 13),       # STEPBible calls it a form of "Nazareth"
    ("Mark 1:1", "gospel", "G2098", 75),           # 76 with Mark 16:15, which the SBLGNT brackets
    ("Eph 1:14", "ἀρραβων", "G728", 3),
    ("Isa 7:14", "virgin", "H5959", 7),
    ("Gen 1:1", "created", "H1254a", 53),
])
def test_a_word_is_counted_as_the_concordances_count_it(conn, reference, word, word_id, uses):
    found = one(reference, word)
    assert (found["word_id"], found["uses"]) == (word_id, uses)


def test_the_count_agrees_with_the_one_brown_driver_briggs_prints(conn):
    found = one("Ps 23:6", "חסד", limit=400)
    assert "247" in found["dictionaries"][0]["entry"].split("\n")[0]
    total = conn.execute("SELECT COUNT(*) FROM word_ids WHERE word_id GLOB 'H2617*'").fetchone()[0]
    assert total == 247 and found["uses"] <= total
    assert sum(len(uses) for uses in found["every_use"].values()) == found["uses"]


def test_classical_background_is_dated_and_kept_apart_from_the_bible_dictionaries():
    pledge = one("Eph 1:14", "G728")
    background = pledge["classical_background"]
    assert "forfeited if the purchase is not completed" in background["entry"]
    assert "[4th c.BC, Isaeus Orator 8.20]" in background["entry"]
    assert not any("Liddell" in d["dictionary"] for d in pledge["dictionaries"])
    long = one("John 1:1", "G3056")["classical_background"]
    assert long["truncated"] and len(long["entry"]) <= 6000 + long["entry"].count("\n")
    assert "classical_background" not in one("Isa 7:14", "virgin")
    # Liddell and Scott have no Aaron; STEPBible's copy of Abbott-Smith's article is not their evidence
    assert "classical_background" not in one("Luke 1:5", "G2")


def test_a_concordance_counts_the_word_and_not_its_form_or_its_neighbour(conn):
    counts = {number: next(r["count"] for r in query.lookup_concordance(conn, number, count_only=True)
                           if r["work_id"] == query.GREEK) for number in ("G1510", "G1163", "G1210", "G2258")}
    assert counts["G1510"] > 2400 and counts["G1163"] == 101 and counts["G1210"] == 43
    assert 400 < counts["G2258"] < 450  # one form of "to be" asked for by its own number


def test_a_form_opens_the_card_of_its_own_word(conn):
    """The pop-up's index and the number suggester both read this. By MACULA's number δεῖ opened "bind"."""
    opens: dict = {}
    for row in query.greek_numbers(conn):
        opens.setdefault(query.phrase_lib.letters(row["surface_form"]), set()).add(row["number"])
    expected = {"δει": "G1163", "ιερω": "G2411", "αυτουσ": "G846", "ην": "G2258", "μειζων": "G3187", "εδεηθη": "G1189"}
    assert {form: number for form, number in expected.items() if number not in opens[form]} == {}
    assert opens["δει"] == {"G1163"} and "G848" not in opens["αυτουσ"]
    # the SBLGNT's own readings, where the Berean's text and number are another word's
    here = {(r["book"], r["chapter"], query.phrase_lib.letters(r["surface_form"])): r["number"]
            for r in query.greek_numbers(conn)}
    assert (here["1Thess", 2, "ηπιοι"], here["Acts", 18, "στηριζων"]) == ("G2261", "G4741")
    count = query.lookup_concordance(conn, "G3187", count_only=True)
    assert next(r["count"] for r in count if r["work_id"] == query.GREEK) == 46


def test_the_testaments_are_linked_by_the_same_numbers(conn):
    """Found once the forms of a word met under one number."""
    assert conn.execute("SELECT 1 FROM scripture_links WHERE link_type='quotation-crosslang' AND from_book='Rom' "
                        "AND from_chapter=9 AND from_verse=17 AND to_book='Exod' AND to_chapter=9 AND to_verse=16").fetchone()


def test_words_filed_together_are_named(conn):
    apart = one("John 3:7", "must")["counted_apart_from"]
    assert {name.split("(")[1]: uses for name, uses in apart.items()} == {"G1210)": 43, "G1189)": 10}


def test_a_play_on_two_senses_shows_both_and_every_use_says_which(conn):
    again = one("John 3:3", "again")
    assert {"again", "from above, from the top of"} <= set(again["sense_here"])
    john = again["every_use"]["John"]
    assert john[0].startswith("John 3:3 [a,b") and any(use.startswith("John 3:31 [a] ") for use in john)


@pytest.mark.parametrize("reference,word,greek", [
    ("Isa 7:14", "virgin", "παρθένος (G3933)"),    # Matthew 1:23 quotes it
    ("Ps 23:6", "mercy", "ἔλεος (G1656)"),
    ("Joel 2:28", "Spirit", "πνεῦμα (G4151)"),     # Acts 2:17
])
def test_the_septuagint_leads_from_a_hebrew_word_to_the_new_testament(conn, reference, word, greek):
    assert same(next(iter(one(reference, word)["septuagint"]["greek_for_it"])), greek)


def test_the_septuagint_leads_back_from_greek_to_hebrew(conn):
    behind = one("Rom 3:25", "G2435")["septuagint"]["hebrew_behind_it"]
    assert same(next(iter(behind)), "כַּפֹּרֶת (H3727)")  # the mercy seat
    wounds = one("Isa 53:5", "H2250")["septuagint"]["also_as_printed"]
    assert any(query.phrase_lib.letters(form).startswith("μωλωπ") for form in wounds)  # 1 Peter 2:24's word, which has no number there


def test_the_linked_greek_is_in_the_septuagints_verse(conn):
    """The links are another project's. MACULA prints χ and ξ in each other's place, which this caught."""
    def words(text):
        return query.phrase_lib.words(text).split()
    texts: dict = {}
    for chapter, verse, text in conn.execute(
            "SELECT chapter, verse, text FROM verses WHERE work_id='ebible-grcbrent' AND book='Isa'"):
        texts[chapter, verse] = words(text)
    links = [(words(form), texts[chapter, verse]) for chapter, verse, form in conn.execute(
        "SELECT chapter, verse, lxx_form FROM word_ids WHERE book='Isa' AND lxx_form IS NOT NULL")
        if (chapter, verse) in texts]
    assert len(links) > 10000
    assert sum(set(form) <= set(text) for form, text in links) / len(links) > 0.9


def test_references_are_english_ones(conn):
    joel = study("Joel 2:28", "Spirit", limit=400)
    assert joel["hebrew_reference"] == ["Joel 3:1"]
    uses = [use for part in joel["words"][0]["every_use"].values() for use in part]
    assert any(use.startswith("Joel 2:28 ") for use in uses) and not any(use.startswith("Joel 3:1 ") for use in uses)


def test_a_passage_gives_each_word_once_and_a_wrong_word_is_answered(conn):
    passage = study("Eph 1:3-14")["words"]
    ids = [word["word_id"] for word in passage]
    assert len(ids) == len(set(ids)) > 40
    assert next(w for w in passage if w["word_id"] == "G5485")["at"] == ["Eph 1:6", "Eph 1:7"]
    assert "ask without" in study("John 3:16", "covenant")["warning"]


def test_a_word_study_needs_nothing_that_is_not_openly_licensed(conn):
    used = [r[0] for table in ("dictionary", "word_senses", "word_ids") for r in conn.execute(
        f"SELECT DISTINCT license_tier FROM works JOIN {table} USING (work_id)")]
    assert set(used) == {"open"}
    assert "Online Bible" not in json.dumps([r[0] for r in conn.execute("SELECT attribution FROM works")])
