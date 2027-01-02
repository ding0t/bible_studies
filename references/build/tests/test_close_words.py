"""The words set beside each word: near it in meaning, in its own language, and never a neighbour for God's Spirit."""
import json

import close_words
import export_dictionary
import export_popups as popups


def found(word: str) -> dict:
    return json.loads((close_words.OUT / f"{export_dictionary.shard(word.rstrip('abcdefghij'))}.json").read_text(encoding="utf-8")).get(word, {})


def close(number: str) -> set[str]:
    return {row[0] for row in found(number).get("c", [])}


def test_the_words_for_gold_are_set_side_by_side():
    assert {"H3800", "H6337"} <= close("H2091")
    assert next(row for row in found("H3800")["c"] if row[0] == "H6337")[1:3] == [2, ["Song", 5, 11]]


def test_each_word_under_one_number_has_its_own_close_words():
    churn, red = close("H2560a"), close("H2560c")
    assert "H119" in red and "H119" not in churn
    assert not found("H2560")


def test_an_aramaic_word_is_not_offered_for_a_hebrew_one():
    assert "H1722" not in close("H2091")


def test_gods_spirit_is_not_set_beside_demons_and_mediums():
    assert not {"H7700", "H178", "H3049"} & close("H7307")
    assert not found("G4151").get("c")


def test_peace_is_set_against_the_sword():
    assert "H2719" in found("H7965")["o"]


def test_mercy_is_followed_from_hosea_to_matthew():
    study = json.loads((export_dictionary.OUT / "studies" / "H26.json").read_text(encoding="utf-8"))["H2617"]["a"]
    assert [["Hos", 6, 6], ["Matt", 9, 13], "G1656"] in [row[:3] for row in study["n"]]


def test_a_doubt_is_kept_and_a_note_on_the_wording_is_not():
    doubts = popups.doubts()
    assert doubts["H254"].endswith("so its shape is unknown.")
    assert not [word for word, text in doubts.items() if "draft" in text or "counted wording" in text]
