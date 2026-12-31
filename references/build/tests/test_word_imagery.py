"""The search for sound, look and wordplay: it finds the plays the commentaries name and leaves out plain relatives."""
import tomllib

import pytest
import query
import word_imagery
import word_meanings
import word_review


@pytest.fixture(scope="module")
def found():
    conn = query.connect()
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='entries'").fetchone():
        pytest.skip("run master_dictionary.py first")
    entries = {r["word_id"]: r for r in conn.execute("SELECT * FROM entries")}
    return word_imagery.from_lexicons(conn, entries), word_imagery.from_verses(conn, entries, word_meanings.Likeness())


@pytest.mark.parametrize("a, b, place", [("H8247", "H8245", "Jer 1:12"), ("H7019", "H7093", "Amos 8:2"), ("H4941", "H4939", "Isa 5:7"),
                                         ("H6174", "H6175", "Gen 3:1"), ("H392", "H391", "Mic 1:14")])
def test_well_known_plays_are_found_where_they_stand(found, a, b, place):
    assert any({w.rstrip("abcdefgh") for w in m["words"]} == {a, b} and place in m["places"] for m in found[1])


def test_a_verb_beside_its_own_noun_is_no_play(found):
    assert not any(m["words"] == ["H6458", "H6459"] for m in found[1])     # "chisel out" and "idol": one root


def test_the_lexicons_notes_are_told_apart(found):
    by_word = {(m["kind"], m["words"][0]): m for m in found[0]}
    assert "onomatopoeia" in by_word["sound", "H3213"]["note"]             # yalal, to wail: it mirrors the sound
    assert by_word["sound", "H4698"]["note"] == "Named for its sound: tinkling."
    assert by_word["sound", "H6848a"]["certainty"] == "doubtful"           # BDB: "from hissing?"
    assert ("sound", "H2194") not in by_word                                # BDB says it of an Arabic cousin


def test_a_picture_is_bdbs_account_of_the_word(found):
    by_word = {m["words"][0]: m for m in found[0] if m["kind"] == "picture"}
    assert by_word["H2661"]["note"] == "Mole, “as digger”. Its root is chaphar, “to dig”."
    assert by_word["H5299a"]["places"] == ["Isa 30:28"]
    # Notes about grammar, loans and other languages are in the same brackets.
    assert not {"H5777", "H6540", "H8460", "H5801"} & by_word.keys()


def test_a_judgement_is_kept_as_written(tmp_path):
    path = tmp_path / "word-imagery.toml"
    mark = {"decision": "accept", "kind": "wordplay", "words": ["H8245", "H8247"], "places": ["Jer 1:11", "Jer 1:12"], "note": "Shaqed “almond”"}
    word_review.save({"wordplay-H8245-H8247-Jer-1-11": mark}, path, word_review.IMAGERY_HEADER)
    assert tomllib.loads(path.read_text(encoding="utf-8")) == {"wordplay-H8245-H8247-Jer-1-11": mark}


def test_each_drafted_play_names_words_that_stand_in_its_verses():
    conn = query.connect()
    absent = [(play, n) for play, (numbers, places, _) in word_imagery.PLAYS.items() for n in numbers
              if not word_imagery.standing_in(conn, n, places)]
    # These are only heard in their verse, behind the word that stands there.
    assert absent == [("H389", "H393"), ("H2623", "H2623"), ("H5892b", "H5892"), ("H7926", "H7927")]
