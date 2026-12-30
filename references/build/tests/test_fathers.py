"""The early church writings: that a citation reaches the right words, and says what it is.

Most of these are faults this data has had. The editors' introduction to Polycrates was once read as his own letter,
and two sections printed as one paragraph put Papias's words on Matthew under the wrong number.
"""
import json
import re
from pathlib import Path

import pytest

import fathers
import fathers_text
import lookup
import query

CITATIONS = json.loads((Path(__file__).resolve().parents[3] / "app/src/connector/fathers_citations.json").read_text())


@pytest.fixture(scope="module")
def conn():
    return query.connect()


def text(conn, citation):
    return " ".join(s["text"] for s in fathers.lookup_read(conn, citation)["sections"])


@pytest.mark.parametrize("citation, writing, kind, numbers", CITATIONS)
def test_a_citation_is_read_as_people_write_it(conn, citation, writing, kind, numbers):
    held = fathers.writings(conn)
    if writing is None:
        with pytest.raises(ValueError):
            fathers.resolve(held, citation)
    else:
        found, read_kind, read_numbers, _ = fathers.resolve(held, citation)
        assert (found["writing"], read_kind or "", read_numbers) == (writing, kind, numbers)


def test_every_section_is_reached_by_the_citation_it_is_given(conn):
    held = fathers.writings(conn)
    for w in held:
        for chapter, section in conn.execute("SELECT chapter, section FROM father_text WHERE writing=? AND work_id=?",
                                             (w["writing"], w["work_id"])):
            _, kind, numbers, end = fathers.resolve(held, fathers.cite(w, chapter, section))
            rows, _ = fathers._sections(conn, w, kind, numbers, end)
            assert [(r["chapter"], r["section"]) for r in rows][:1] == [(chapter, section)]


@pytest.mark.parametrize("citation, words", [
    ("1 Clement 5.4", "Peter, who because of unrighteous jealousy"),
    ("Ignatius, Smyrnaeans 7.1", "the Eucharist is the flesh of our Saviour Jesus Christ"),
    ("Irenaeus, Against Heresies 3.3.4", "Polycarp also was not only instructed by apostles"),
    ("Irenaeus, Against Heresies 5.33.4", "Papias, the hearer of John"),
    ("Aristides, Apology 15", "they do not commit adultery nor fornication"),
    ("Eusebius, Church History 3.39.16", "Matthew wrote the oracles in the Hebrew language"),
    ("Eusebius, Church History 4.15.1", "Polycarp"),
    ("Justin, Dialogue with Trypho 80", "a thousand years in Jerusalem"),
    ("Theophilus, To Autolycus 2.15", "On the fourth day the luminaries were made"),
])
def test_known_words_are_where_they_are_cited(conn, citation, words):
    assert words in text(conn, citation)


def test_the_editors_are_not_read_as_the_fathers(conn):
    assert text(conn, "Polycrates").startswith("As for us, then")
    for (words,) in conn.execute("SELECT text FROM father_text"):
        assert not re.match(r"\[a\.d\.", words, re.I)


def test_lakes_greek_and_english_share_their_numbers(conn):
    def places(work):
        return {tuple(r) for r in conn.execute("SELECT writing, chapter, section FROM father_text WHERE work_id=?", (work,))}
    assert places("fathers-lake-en") == places("fathers-lake-grc")


def test_chapters_run_without_a_gap(conn):
    for w in fathers.writings(conn):
        runs = {}
        for (chapter,) in conn.execute("SELECT DISTINCT chapter FROM father_text WHERE writing=? AND work_id=?",
                                       (w["writing"], w["work_id"])):
            stem, _, last = chapter.rpartition(" " if "." not in chapter else ".")
            if last.isdigit():
                runs.setdefault(stem, set()).add(int(last))
        for stem, numbers in runs.items():
            assert numbers == set(range(1, max(numbers) + 1)), (w["writing"], stem)


def test_a_doubtful_author_is_said(conn):
    assert "Clement did not write it" in fathers.lookup_read(conn, "2 Clement 1")["authorship"]
    found = fathers.lookup_search(conn, "Christ", "Hortatory Address")
    assert "doubted" in found["writings"][0]["authorship"]


@pytest.mark.parametrize("note, verses", [
    ("Matt. xxviii. 19.", [("Matt", 28, 19, None)]),
    ("Comp. 1 Cor. xv. 3, 4; Rom. iv. 25; vi. 4.", [("1Cor", 15, 3, 4), ("Rom", 4, 25, None), ("Rom", 6, 4, None)]),
    ("Eusebius, Hist. Eccl. iii. 39.", []),
    ("The fragment of John c. 100 is lost.", []),
    ("John iii. 99.", []),
])
def test_verses_are_read_from_a_footnote(conn, note, verses):
    lengths = {(b, c): v for b, c, v in conn.execute(
        "SELECT book, chapter, MAX(verse) FROM verses WHERE work_id='scrollmapper-KJV' GROUP BY book, chapter")}
    assert fathers_text.verses_named(note, lengths) == verses


def test_a_verse_finds_the_fathers_who_use_it():
    found = lookup.call("fathers_on_passage", {"reference": "Matt 28:19"})["result"]
    assert {"Didache 7", "Irenaeus, Against Heresies 3.17.1"} <= {m["citation"] for m in found["matches"]}
    nothing = lookup.call("fathers_on_passage", {"reference": "Philemon 3"})["result"]
    assert "does not show that no father used it" in nothing["warning"]


def test_a_missing_section_number_is_said_and_never_guessed(conn):
    answer = fathers.lookup_read(conn, "Eusebius 4.15.33")
    assert answer["sections"][0]["citation"].endswith("4.15.32") and "no number 33" in answer["remark"]
    with pytest.raises(ValueError, match="has no 9.9"):
        fathers.lookup_read(conn, "Irenaeus 9.9")


def test_greek_is_searched_with_or_without_accents(conn):
    assert fathers.lookup_search(conn, "ευχαριστια")["found"] == fathers.lookup_search(conn, "εὐχαριστία")["found"] > 0
