"""The full Hebrew lexicon: what the correcting script changes, what it must leave alone, and the result."""
import sqlite3

import pytest

import brown_driver_briggs as lexicon
import build

VERSES = {("Gen", 32, 11): {"מכל", "החסדים"}, ("1Chr", 1, 7): {"ודדנים"}, ("Ps", 1, 1): {"אשרי"}}


def entry(hebrew: str, link: str = "01032011", printed: str = "Gn 32:11", before: str = "") -> dict[int, str]:
    return {1: f'<span class="hebrew">חֶסֶד</span> {before}<span class="hebrew">{hebrew}</span> '
               f'<data class="bible-ref" data-start-ref="{link}" data-end-ref="{link}">{printed}</data>'}


def corrected(entries: dict[int, str]) -> list:
    lexicon.name_the_books(entries)
    return [change[1:] for change in lexicon.by_verse(entries, VERSES)]


def test_a_misread_letter_is_corrected_from_the_verse_cited():
    entries = entry("חֲסָדִיס")
    assert corrected(entries) == [("חֲסָדִיס", "חֲסָדִים", "Gen 32:11")]
    assert "חֲסָדִים" in lexicon.article(entries[1])


@pytest.mark.parametrize("entries", [
    entry("רדנים", "13001007", "1 Ch 1:7"),       # Rodanim for Dodanim is a reading, not a slip
    entry("חֲסָדִיס", "19001001", "Psalm 1:1"),   # nothing like it in the verse cited
    entry("חֲסָדִיס", before='<span class="hebrew">חֲסָדִיס</span> '),  # printed twice, so meant
])
def test_what_may_be_meant_is_left_alone(entries):
    assert corrected(entries) == []


@pytest.mark.parametrize("printed, link, expected", [
    ("20:6", "20020006", "Prov 20:6"),
    ("1 K 5:32", "11005018", "1Kgs 5:32"),    # the link is in English numbering, the lexicon in Hebrew
    ("Jo 4:14", "43004014", "Joel 4:14"),
    ("5:3", "11005003", "5:3"),               # a book the print never named
])
def test_a_reference_is_given_the_book_the_print_leaves_off(printed, link, expected):
    def linked(start: str, text: str) -> str:
        return f'<data class="bible-ref" data-start-ref="{start}" data-end-ref="{start}">{text}</data>'
    entries = {1: f"{linked('20019022', 'Pr 19:22')}, {linked(link, printed)}"}
    lexicon.name_the_books(entries)
    assert lexicon.article(entries[1]) == f"Prov 19:22, {expected}"


@pytest.fixture(scope="module")
def articles():
    conn = sqlite3.connect(f"file:{build.DB_PATH}?mode=ro", uri=True)
    yield dict(conn.execute("SELECT word_id, entry FROM dictionary WHERE work_id='bdb'"))
    conn.close()


def test_words_that_share_a_number_have_their_own_articles(articles):
    assert "goodness, kindness" in articles["H2617a"] and "shame, reproach" in articles["H2617b"]
    assert "kindness of men towards men" in articles["H2617a"]
    assert "pl. חֲסָדִים Gen 32:11" in articles["H2617a"]


def test_nearly_every_word_has_the_full_article(articles):
    assert sum(len(text or "") > 100 for text in articles.values()) > 7500
    assert "pilgrim-feast" in articles["H2282"]  # its number also marks a line that only points elsewhere
