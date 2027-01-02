"""bible_dictionary: how a word is found, and that unlike words sharing a number are kept apart."""
import pytest

import lookup
import query


@pytest.fixture(scope="module", autouse=True)
def built():
    if not query.DB_PATH.exists():
        pytest.skip(f"{query.DB_PATH} not built -- run `uv run python build.py` first")


def ask(word, **more):
    answer = lookup.call("bible_dictionary", {"word": word, **more})
    assert answer["status"] == "ok", answer
    return answer["result"]


@pytest.mark.parametrize("word, number", [("widow", "H490"), ("chesed", "H2617"), ("hesed", "H2617"), ("to forgive", "H5545"), ("אב", "H1"), ("αγαπη", "G26")])
def test_a_word_is_found_by_its_english_its_sound_or_its_letters(word, number):
    found = ask(word)
    assert number == found.get("strongs") or number == next(iter(found["matches"]))


def test_vowels_settle_which_word_was_typed():
    assert ask("אָב")["strongs"] == "H1"


def test_unlike_words_under_one_number_keep_their_own_verses():
    monster, jackal = ask("H8577")["words"]
    assert jackal["meaning"] == "jackal" and "Mic 1:8" in " ".join(jackal["verses_by_english"].values())
    assert "Gen 1:21" in " ".join(monster["verses_by_english"].values())
    assert [w["word_id"] for w in ask("H8577a")["words"]] == ["H8577a"]


def test_each_word_under_one_number_has_its_own_close_words():
    churn, _, red = ask("H2560")["words"]
    assert "H119" in str(red["close_words"]) and "H119" not in str(churn.get("close_words"))


def test_a_meaning_says_whose_it_is():
    assert ask("H2617a")["words"][0]["meaning_from"].startswith("this site")
    assert ask("H1")["words"][0]["meaning_from"].startswith("STEPBible")
    # The author's wording was once shown as STEPBible's.
    assert ask("G1656")["words"][0]["lexicons_say"]["STEPBible"] != ask("G1656")["words"][0]["meaning"]


def test_a_letter_or_word_there_is_none_of_is_said_plainly():
    assert "the number has" in lookup.call("bible_dictionary", {"word": "H8577q"})["error"]
    assert "no word found" in ask("zzqx")["warning"]


def by_meaning(meaning, **more):
    answer = lookup.call("bible_words_by_meaning", {"meaning": meaning, **more})
    if answer["status"] == "unavailable":
        assert "LM Studio" in answer["remedy"]
        pytest.skip("LM Studio is not running")
    assert answer["status"] == "ok", answer
    return answer["result"]


def test_a_word_is_found_by_an_idea_in_the_language_asked_for():
    assert by_meaning("someone who has lost their husband")["words"][0]["strongs"] == "H490"
    greek = by_meaning("someone who has lost their husband", language="Greek")["words"]
    assert greek[0]["strongs"] == "G5503" and all(w["strongs"][0] == "G" for w in greek)


def test_without_the_model_it_says_what_to_start(monkeypatch):
    monkeypatch.setattr("word_meanings.MODEL_URL", "http://127.0.0.1:9/v1/embeddings")
    answer = lookup.call("bible_words_by_meaning", {"meaning": "a widow"})
    assert answer["status"] == "unavailable" and "LM Studio" in answer["remedy"]


def test_a_meaning_that_cannot_be_asked_is_refused():
    assert "Hebrew or Greek" in lookup.call("bible_words_by_meaning", {"meaning": "a widow", "language": "Latin"})["error"]
    assert "letters" in lookup.call("bible_words_by_meaning", {"meaning": " "})["error"]
