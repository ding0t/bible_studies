"""UBS's senses reach the right words, and nothing but their English and the names of their fields is published."""
import json

import export_popups
import pytest
import query
import word_fields


@pytest.fixture(scope="module")
def data():
    conn = query.connect()
    return word_fields.export(conn, set(export_popups.apart(conn)))


def test_every_field_has_a_subject(data):
    assert data["fields"] and not [f for f in data["fields"] if f[2] is None]


def test_words_with_the_same_letters_keep_their_own_senses(data):
    said = {n: " ".join(line[1] for line in data["words"][n]) for n in ("H637", "H639")}
    assert "also" in said["H637"] and "patience" not in said["H637"]
    assert "patience" in said["H639"] and "also" not in said["H639"]


def test_unlike_words_under_one_number_keep_their_own_senses(data):
    said = {n: " ".join(line[1] for line in data["words"][n]) for n in ("H8577b", "H6643a", "H6643b")}
    assert "serpent" in said["H8577b"]
    assert "gazelle" in said["H6643b"] and "gazelle" not in said["H6643a"]
    assert "H8577" not in data["words"]


def test_the_explanations_stay_out(data):
    text = json.dumps(data["words"], ensure_ascii=False)
    explained = [r[0] for r in query.connect().execute("SELECT definition FROM word_senses WHERE length(definition) > 60")]
    assert explained and not [e for e in explained if e in text]


def test_the_holy_spirit_is_not_run_together_with_unclean_spirits(data):
    line = next(line[1] for line in data["words"]["G4151"] if "Holy Spirit" in line[1])
    assert "unclean" not in next(sense for sense in line.split("; ") if "Holy Spirit" in sense)
