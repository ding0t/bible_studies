"""What the search by meaning shows and matches keeps to what may be shown, and its test phrases name real words."""
import json
import tomllib

import meaning_search
import query


def test_the_page_gets_no_explanation_only_english():
    explained = {r[0] for r in query.connect().execute("SELECT definition FROM word_senses WHERE length(definition) > 60")}
    shown = {english for _, english, _ in json.loads((meaning_search.OUT / "words.json").read_text(encoding="utf-8"))["senses"]}
    assert explained and not explained & shown


def test_every_test_phrase_names_words_that_exist():
    known = {r[0] for r in query.connect().execute("SELECT number FROM entries")}
    named = {w for words in tomllib.loads(meaning_search.TESTS.read_text(encoding="utf-8"))["phrases"].values() for w in words}
    assert named and not {w for w in named if w not in known and int(w[1:]) not in known}
