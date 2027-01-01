"""The sense each verse is given is one of the author's, and two uses in one verse are kept apart."""
import export_popups
import pytest
import query
import word_senses


@pytest.fixture(scope="module")
def words():
    return word_senses.load(query.connect())


def test_every_verse_read_has_its_word_as_often_as_it_is_listed(words):
    conn = query.connect()
    assert words and not [fault for word, senses in words.items() for fault in word_senses.faults(conn, word, senses)]


def test_the_senses_cited_as_examples_are_the_senses_those_verses_get(words):
    # The author's own examples are the answer key: each verse named under a sense must allow that sense.
    import word_entries
    conn = query.connect()
    for word, senses in words.items():
        uses = word_senses.uses(conn, word)
        for n, (_, text) in enumerate(senses.card, 1):
            for at in word_entries.places(text):
                found = {s for i, english in enumerate(uses[at]) for s in senses.at(at, i, english)}
                assert n in found, (word, at, n, found)


def test_two_uses_in_one_verse_keep_their_own_senses(words):
    ruach = words["H7307"]
    assert [ruach.at(("1Sam", 16, 14), i, "") for i in (0, 1)] == [[4], [5]]


def test_english_given_to_the_wrong_use_is_put_right():
    rows = [{"strongs_id": "7307", "english": e, "english_position": n, "surface_form": f}
            for n, (e, f) in enumerate([("the breath", "a"), ("the breath", "b"), ("O breath", "c"), ("winds", "d")])]
    export_popups.swap_english(rows, "7307", 2, 3)
    assert [(r["surface_form"], r["english"], r["english_position"]) for r in rows[2:]] == [("c", "winds", 3), ("d", "O breath", 2)]
