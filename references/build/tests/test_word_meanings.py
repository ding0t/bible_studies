"""The audit of the dictionary's meanings: it finds another word's meaning, and what the author settles is kept."""
import re

import export_popups as popups
import pytest
import query
import word_meanings
import word_review


@pytest.fixture(scope="module")
def judged():
    if not any(popups.LEXICONS.glob("TBESH*.txt")):
        pytest.skip("STEPBible's lexicons are not downloaded")
    witnesses, likeness = word_meanings.Witnesses(query.connect()), word_meanings.Likeness()
    return lambda number: word_meanings.judge(number, witnesses, likeness, 0.68)


@pytest.mark.parametrize("number, first", [(2131, "fetter"), (6793, "shield"), (8615, "hope"), (6743, "to prosper")])
def test_another_words_meaning_is_replaced(judged, number, first):
    found = judged(number)
    assert found["kind"] == "wrong" and found["proposal"].split(";")[0] == first


def test_a_second_word_of_the_same_spelling_is_named(judged):
    assert judged(6643)["proposal"] == "beauty; gazelle"
    assert judged(6643)["ids"] == ["H6643a", "H6643b"]


def test_a_word_used_once_is_named_where_the_number_is_rare(judged):
    found = judged(6767)     # cymbals three times; locusts, whirring and a fishing spear once each
    assert set(found["ids"]) == {"H6767a", "H6767b", "H6767c", "H6767d"}
    assert "“whirring” in 1 and “spear” in 1" in found["reason"]


def test_a_reason_counts_only_the_verses_its_word_stands_in(judged):
    reason = judged(6862)["reason"]     # the UBS entry covers other words of this spelling too
    agreeing, listed = map(int, re.search(r"in (\d+) of the (\d+) verses", reason).groups())
    assert agreeing <= listed <= 75 and "“enemy” in 75" in reason


def test_a_sound_entry_is_left_alone(judged):
    assert judged(4428) is None     # king


def test_renderings_come_back_to_their_dictionary_form():
    known = {"practice", "donkey", "city", "wick", "wicked", "strike"}
    form = word_meanings.plain_form
    assert [form("practiced", known, True), form("struck", known, True), form("donkeys", known, False),
            form("cities", known, False), form("wicked", known, False)] == ["practice", "strike", "donkey", "city", "wicked"]


def test_a_decision_is_read_back_as_it_was_made(tmp_path, monkeypatch):
    monkeypatch.setattr(popups, "DECISIONS", tmp_path / "word-meanings.toml")
    made = {"H2131": {"words": {"H2131b": "fetter"}, "word": "זֵק", "decision": "accept", "meaning": "fetter",
                      "was": "missile", "reason": "The BSB translates it “chain” (4).\nSo says \"UBS\".", "date": "2026-12-31"}}
    word_review.save(made)
    assert popups.decisions() == made
    lexicon = {2131: {"g": "missile"}, 1: {"g": "father"}}
    popups.settle(lexicon)
    assert lexicon == {2131: {"g": "fetter", "y": made["H2131"]["reason"]}, 1: {"g": "father"}}


def test_a_kept_entry_is_not_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(popups, "DECISIONS", tmp_path / "word-meanings.toml")
    word_review.save({"H1": {"word": "אָב", "decision": "keep", "meaning": "father", "was": "father",
                             "reason": "", "date": "2026-12-31"}})
    lexicon = {1: {"g": "father"}}
    popups.settle(lexicon)
    assert lexicon == {1: {"g": "father"}}
