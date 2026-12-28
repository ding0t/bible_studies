"""One reader for every book name and reference; most cases are ones the logs show being typed."""
import pytest

import book_map
from bible_refs import UnknownBook, book_number, find_book, parse_reference, resolve_book, split_reference


@pytest.mark.parametrize("given,expected", [
    ("Matthew", "Matt"), ("MAT", "Matt"), ("matt", "Matt"), ("1 Corinthians", "1Cor"), ("1CO", "1Cor"),
    ("I Corinthians", "1Cor"), ("First John", "1John"), ("1_Samuel", "1Sam"), ("1-corinthians", "1Cor"),
    ("Psalm", "Ps"), ("PSA", "Ps"), ("Song of Songs", "Song"), ("Revelation", "Rev"), ("Jn", "John"),
    ("Tobit", "Tob"), ("1MA", "1Macc"), ("DanOG", "DanOG"),
    # one letter apart, and different books
    ("Jude", "Jude"), ("JUD", "Jude"), ("Judg", "Judg"), ("JDG", "Judg"), ("PHP", "Phil"), ("Phlm", "Phlm"),
])
def test_a_book_is_any_name_or_code(given, expected):
    assert resolve_book(given) == expected


def test_every_code_the_databases_use_reads_as_itself():
    for number, code in book_map.NUM_TO_OSIS.items():
        assert resolve_book(code) == code
        assert book_number(code) == number
    assert all(resolve_book(code) == code for code in book_map.DEUTEROCANON_OSIS)


@pytest.mark.parametrize("given,meant", [("Mathew", "Matthew"), ("2Kng", "2 Kings")])
def test_a_misspelling_is_refused_with_the_likely_book(given, meant):
    with pytest.raises(UnknownBook, match=f"Did you mean .*{meant}"):
        resolve_book(given)
    assert find_book(given) is None


@pytest.mark.parametrize("text,book,chapter,verse,end_chapter,verse_end", [
    ("Rom 8:28-30", "Rom", 8, 28, None, 30),
    ("II Kings 4:42–44", "2Kgs", 4, 42, None, 44),
    ("Gen 1:1-2:3", "Gen", 1, 1, 2, 3),
    ("Psalm 23", "Ps", 23, None, None, None),
    ("Ps.23.1", "Ps", 23, 1, None, None),
    ("Jude 3-5", "Jude", 1, 3, None, 5),
])
def test_references(text, book, chapter, verse, end_chapter, verse_end):
    ref = parse_reference(text)
    assert (ref.book, ref.chapter, ref.verse, ref.end_chapter, ref.verse_end) == \
        (book, chapter, verse, end_chapter, verse_end)


@pytest.mark.parametrize("text", ["Rom", "Rom 8:28, 30", "Mathew 5:3", ""])
def test_what_is_not_one_reference_is_refused(text):
    with pytest.raises(ValueError):
        parse_reference(text)


def test_a_quoted_reference_on_the_command_line_is_spread_out():
    assert split_reference(["Rom 8:28-30", "--limit", "3"]) == ["Rom", "8", "28", "30", "--limit", "3"]
    assert split_reference(["Rom 8:28-30"], "--verse-end") == ["Rom", "8", "28", "--verse-end", "30"]
    assert split_reference(["1 Samuel", "3", "1"]) == ["1 Samuel", "3", "1"]
    assert split_reference(["on that day"]) == ["on that day"]
