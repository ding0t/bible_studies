"""The scribes' paragraph breaks, against the Hebrew text they are read from."""
import pytest

import query
from build import OPEN_DATA


@pytest.fixture(scope="module")
def conn():
    c = query.connect()
    yield c
    c.close()


def test_every_break_in_the_text_closes_a_paragraph(conn):
    for marker, closes_with in (("x-pe", "major"), ("x-samekh", "minor")):
        printed = sum(p.read_text(encoding="utf-8").count(f'type="{marker}"')
                      for p in (OPEN_DATA / "morphhb" / "wlc").glob("*.xml"))
        stored = conn.execute("SELECT COUNT(*) FROM literary_units WHERE unit_type='paragraph' AND closes_with=?",
                              (closes_with,)).fetchone()[0]
        assert stored == printed > 1000


def test_the_servant_song_is_one_paragraph(conn):
    found = query.lookup_section(conn, "Isa", 53, 5)
    assert found["hebrew_paragraphs"] == [{"reference": "Isa 52:13-53:12", "closes_with": "minor"}]


def test_a_passage_is_answered_in_english_numbering(conn):
    """English Malachi 4:1 is Hebrew 3:19."""
    paragraphs = query.lookup_section(conn, "Mal", 4, 1)["hebrew_paragraphs"]
    assert [p["reference"] for p in paragraphs] == ["Mal 4:1-3"]


def test_a_break_inside_a_verse_puts_it_in_both_paragraphs(conn):
    paragraphs = query.lookup_section(conn, "Gen", 35, 22)["hebrew_paragraphs"]
    assert len(paragraphs) == 2 and paragraphs[0]["ends_mid_verse"]


def test_no_paragraphs_is_said_and_the_new_testament_is_left_alone(conn):
    assert "no paragraphs" in query.lookup_section(conn, "Ps", 23, 1)["hebrew_note"]
    assert "hebrew_paragraphs" not in query.lookup_section(conn, "Matt", 6, 9)
