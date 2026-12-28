"""TWOT's index is in the repo, so nothing here is skipped for a missing database."""
import unicodedata

import pytest

import phrase
import twot_lookup


@pytest.mark.parametrize("typed,strongs", [
    ("חֶסֶד", "H2617"), ("חסד", "H2617"), ("שָׁלוֹם", "H7965"), ("שלום", "H7965"), ("אָב", "H1")])
def test_a_word_is_found_with_or_without_its_points(typed, strongs):
    """TWOT writes an accent in חֶ֫סֶד and orders the points of שָׁלוֹם its own way, so both found nothing."""
    assert strongs in {e["strongs_id"] for e in twot_lookup.lookup_lemma(typed)}


def test_every_word_on_file_is_found_however_its_points_are_stored():
    _, by_lemma = twot_lookup._indexes()
    index = {}
    for lemma in by_lemma:
        index.setdefault(phrase.spelling(lemma), set()).add(lemma)
    sample = list(by_lemma)[::40]
    assert len(sample) > 100
    for lemma in sample:
        for form in ("NFC", "NFD"):
            found = {e["lemma"] for e in twot_lookup.lookup_lemma(unicodedata.normalize(form, lemma))}
            assert found == index[phrase.spelling(lemma)], lemma


@pytest.mark.parametrize("given", ["H7225", "7225", "b:H7225", "H07225"])
def test_a_strongs_number_in_any_form_the_sources_use(given):
    assert twot_lookup.lookup_strongs(given) == twot_lookup.lookup_strongs("H7225") != []


def test_a_dropped_homograph_letter_is_reported():
    assert {e["matched_without_suffix"] for e in twot_lookup.lookup_strongs("H1254a")} == {"H1254a"}


def test_a_greek_number_is_refused():
    with pytest.raises(ValueError, match="Hebrew/Aramaic only"):
        twot_lookup.lookup_strongs("G26")
