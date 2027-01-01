"""The fuller entries cite the text truly, and what the author accepts keeps every sense with its word."""
import json
import threading
import urllib.request

import export_popups as popups
import pytest
import query
import word_entries
import word_review


@pytest.fixture(scope="module")
def conn():
    return query.connect()


@pytest.mark.parametrize("word", word_entries.read())
def test_an_entry_cites_the_text_truly(conn, word):
    assert not word_entries.faults(conn, word, word_entries.read()[word])


def test_a_wrong_verse_and_a_wrong_quotation_are_caught(conn):
    entry = word_entries.read()["H2617"] | {"senses": ["Love: “The LORD is my shepherd” (Genesis 1:1)."]}
    assert word_entries.faults(conn, "H2617", entry) == [
        "H2617 is not in ('Gen', 1, 1)", "not in the verses cited: The LORD is my shepherd"]


def test_a_greek_entry_is_checked_in_the_new_testament(conn):
    entry = word_entries.read()["G1515"] | {"senses": ["Peace: He made it (Colossians 1:20)."]}     # the verb stands there
    assert word_entries.faults(conn, "G1515", entry) == ["G1515 is not in ('Col', 1, 20)"]


def test_an_accepted_greek_meaning_reaches_its_card_and_no_hebrew_one(tmp_path, monkeypatch):
    monkeypatch.setattr(popups, "DECISIONS", tmp_path / "word-meanings.toml")
    word_review.save({"G1391": {"decision": "accept", "meaning": "glory, praise", "reason": "why"},
                      "H1391": {"decision": "accept", "meaning": "Gibeah", "reason": ""}})
    hebrew, greek = {1391: {}}, {1391: {}}
    popups.settle(hebrew)
    popups.settle(greek, "G")
    assert (hebrew[1391]["g"], greek[1391]) == ("Gibeah", {"g": "glory, praise", "y": "why"})


def test_an_accepted_entry_keeps_its_senses_when_the_meaning_is_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(popups, "DECISIONS", tmp_path / "word-meanings.toml")
    server = word_review.ThreadingHTTPServer(("127.0.0.1", 0), word_review.Handler)
    monkeypatch.setattr(word_review, "PORT", server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    item = {"id": "H2617", "hebrew": "חֶסֶד", "decision": "accept", "reason": "", "was": "kindness", "ids": [["H2617a", "H2617"], ["H2617b"]]}

    def send(**more):
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps([item | more]).encode(), {"Origin": url})) as reply:
            reply.read()
        return popups.decisions()["H2617"]
    try:
        first = send(meaning="loving devotion; disgrace", senses=["Love: “abounding”", "Shame"], entry="one")
        assert first["words"] == {"H2617a": "loving devotion", "H2617": "loving devotion", "H2617b": "disgrace"}
        after = send(meaning="steadfast love; disgrace")
        assert (after["senses"], after["entry"]) == (["Love: “abounding”", "Shame"], "one")
    finally:
        server.shutdown()
        server.server_close()
