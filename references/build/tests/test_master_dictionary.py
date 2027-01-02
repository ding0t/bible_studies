"""Our own dictionary: each word under a number keeps its own meaning, and the cards and the database agree."""
import json
import re

import export_popups as popups
import master_dictionary
import pytest
import query
import versification


@pytest.fixture(scope="module")
def conn():
    found = query.connect()
    if not found.execute("SELECT 1 FROM sqlite_master WHERE name='entries'").fetchone():
        pytest.skip("run master_dictionary.py first")
    return found


def card(word: str) -> dict:
    shard = popups.OUT / "words" / f"{word[0]}{int(word[1:]) // 100:02d}.json"
    return json.loads(shard.read_text(encoding="utf-8"))[word[1:]]


def chapter(book: str, number: int) -> dict:
    return json.loads((popups.OUT / "original" / book / f"{number}.json").read_text(encoding="utf-8"))


def test_what_the_author_settled_is_in_the_database(conn):
    held = {r["word_id"]: r["meaning"] for r in conn.execute("SELECT * FROM entries WHERE meaning_from='author'")}
    words = {r[0] for r in conn.execute("SELECT word_id FROM entries")}      # a number's unlettered uses can all find their letter
    settled = [d for d in popups.decisions().values() if d["decision"] == "accept"]
    stale = [w for d in settled for w, meaning in d.get("words", {}).items() if w in words and held.get(w) != meaning]
    assert not stale, "run master_dictionary.py, then export_popups.py and export_dictionary.py"


def test_a_card_says_what_the_word_means_in_its_verse():
    several = {letters: meaning for letters, _, meaning, *_ in card("H6767")["m"]}
    assert several[chapter("Job", 41)["h"]["7"]["H6767"]] == "fishing spear"
    assert several[chapter("Isa", 18)["h"]["1"]["H6767"]] == "whirring"
    # The commonest is left unsaid.
    assert card("H6767")["m"][0][2] == "cymbals"
    assert "H6767" not in chapter("Ps", 150).get("h", {}).get("5", {})


def test_a_hebrew_word_is_counted_whole_and_placed_in_english_verses(conn):
    assert card("H1984")["c"]["ot"] == 165     # praise: MACULA files 161 of them under lettered numbers
    assert ["Job", 41, 7] in card("H6767")["o"]
    english = {(r["book"], r["chapter"], r["verse"]) for r in conn.execute(
        "SELECT book, chapter, verse FROM verses WHERE work_id=?", (query.DEFAULT_TRANSLATION_WORK_ID,))}
    lost = [(path.name, n, place) for path in (popups.OUT / "words").glob("H*.json")
            for n, entry in json.loads(path.read_text(encoding="utf-8")).items()
            for place in entry.get("o", []) if tuple(place) not in english]
    assert not lost


def test_hebrew_verses_are_read_under_their_english_numbers(conn):
    moved = versification.hebrew_in_english(conn)
    assert moved["Joel", 3, 1] == ("Joel", 2, 28)
    assert moved["Ps", 51, 1] == ("Ps", 51, 1)     # a title, read with the first verse


def test_a_word_carries_the_root_of_its_own_family(conn):
    root = {r["word_id"]: (r["root"], r["root_meaning"]) for r in conn.execute("SELECT word_id, root, root_meaning FROM entries")}
    assert root["H5299a"] == ("H5130b", "to move to and fro")     # the sieve
    assert root["H5299b"] == (None, None)                         # the height: BDB's root for it is no word of the Bible
    assert root["H2258a"][1] == "to bind"                         # a pledge: "travail" is a later sense of the same article
    assert root["H2282"][1] == "to make a pilgrimage"             # chag from chagag: the doubled letter drops out
    held = {letters: root for letters, _, _, _, _, root, *_ in card("H5299")["m"]}
    assert held["a"][0] == "H5130" and held["b"] == 0


def test_only_accepted_imagery_reaches_a_reader(conn):
    accepted = {k for k, m in master_dictionary.imagery().items() if m["decision"] == "accept"}
    assert {r["mark_id"] for r in conn.execute("SELECT mark_id FROM imagery")} == accepted


def test_words_that_share_a_number_keep_their_own_sound():
    sound = dict(query.connect().execute("SELECT word_id, transliteration FROM entries WHERE number='H8577'").fetchall())
    assert sound == {"H8577a": "tan", "H8577b": "tan.nin"}


def test_every_verse_says_which_word_it_has():
    left = [f"{path.parent.name} {path.stem}:{verse} {number}" for path in (popups.OUT / "original").glob("*/*.json")
            for verse, numbers in json.loads(path.read_text(encoding="utf-8")).get("h", {}).items()
            for number, letters in numbers.items() if not letters]
    assert left == []


def test_a_word_filed_under_a_look_alike_has_its_own_number():
    words = chapter("2Sam", 12)["v"]["17"]
    assert "H1262" in {w[1] for w in words} and "H1254" not in {w[1] for w in words}
