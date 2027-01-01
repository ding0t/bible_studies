"""The audit of the dictionary's meanings: it finds another word's meaning, and what the author settles is kept."""
import json
import re
import threading
import tomllib
import urllib.request

import export_popups as popups
import pytest
import query
import versification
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


def test_a_fuller_reason_leaves_each_meaning_with_its_word(tmp_path, monkeypatch):
    monkeypatch.setattr(popups, "DECISIONS", tmp_path / "word-meanings.toml")
    server = word_review.ThreadingHTTPServer(("127.0.0.1", 0), word_review.Handler)
    monkeypatch.setattr(word_review, "PORT", server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def accept(meaning, ids):
        url = f"http://127.0.0.1:{server.server_port}"
        item = {"id": "H6452", "hebrew": "פָּסַח", "decision": "accept", "meaning": meaning, "reason": "", "was": "to pass", "ids": ids}
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps([item]).encode(), {"Origin": url})) as reply:
            return json.loads(reply.read())["H6452"]["words"]
    try:
        settled = accept("to pass over; to limp", ["H6452a", "H6452b"])
        # The two are used equally often, so a rebuild may list them the other way round.
        assert accept("to pass over; to limp", ["H6452b", "H6452a"]) == settled
        assert accept("to limp; to pass over", ["H6452b", "H6452a"]) == {"H6452b": "to limp", "H6452a": "to pass over"}
        # The same wording can reach a word it left out before.
        assert accept("to limp", ["H6452a"]) == {"H6452a": "to limp"}
        assert accept("to limp", [["H6452a", "H6452b"]]) == {"H6452a": "to limp", "H6452b": "to limp"}
    finally:
        server.shutdown()
        server.server_close()


def test_a_reading_has_a_part_for_each_word_of_its_number(judged):
    # A decision gives each part to a word by its place, so a part too many or too few names the wrong one.
    for word, reading in tomllib.loads(word_meanings.READINGS.read_text(encoding="utf-8")).items():
        found = judged(int(word[1:]))
        if not found:      # the entry already says what the verses do, so there is no proposal to match
            continue
        parts = reading.get("ids", [[i] for i in found["ids"]])
        assert len(reading["meaning"].split(";")) == len(parts), word
        if "ids" in reading:
            # A reading may add a part for a word the proposal leaves out, and never joins two that it keeps apart.
            assert [kept for part in parts if (kept := [i for i in part if i in found["ids"]])] == [[i] for i in found["ids"]], word
            named = [i for part in reading["ids"] for i in part]
            assert len(set(named)) == len(named) and set(named) - {word} <= {w["id"] for w in found["words"]}, word      # its unlettered uses may all have found their letter


def test_a_reading_accounts_for_every_use_or_says_how_many_it_read():
    conn = query.connect()
    english = versification.hebrew_in_english(conn)
    for word, reading in tomllib.loads(word_meanings.READINGS.read_text(encoding="utf-8")).items():
        uses = {tuple(r) for r in conn.execute(
            "SELECT book, chapter, verse FROM word_ids WHERE work_id='macula-hebrew-wlc' AND (word_id=? OR word_id GLOB ?)",
            (word, f"{word}[a-z]"))}
        # The BSB's tagging has a use or two the other text files under a variant spelling (Hos 6:10).
        printed = {"{} {}:{}".format(*r) for r in conn.execute(
            "SELECT book, chapter, verse FROM interlinear_words WHERE work_id='berean-wlc' AND strongs_id=?", (word[1:],))}
        every, read = {"{} {}:{}".format(*english.get(use, use)) for use in uses} | printed, set(reading["verses"])
        # A word too common to read whole says how much was read, so the author is not told every use was.
        if "sampled" in reading:
            assert read < every and reading["sampled"] == f"{len(read)} of {len(every)} verses", word
        else:
            assert read == every, word
        for kin in reading["kin"]:
            assert conn.execute("SELECT 1 FROM dictionary WHERE word_id=?", (kin,)).fetchone(), (word, kin)
