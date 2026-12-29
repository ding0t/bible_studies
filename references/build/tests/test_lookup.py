"""The front door: how a request is read, how it fails, and what the command line returns."""
import json

import pytest

import edersheim
import lookup
import query
import study_notes_query

needs_study_notes = pytest.mark.skipif(
    not study_notes_query.availability()["available"], reason="study-notes.db not mounted")
WITH_BOOK = [n for n, s in lookup.REGISTRY.items() if "book" in lookup._parameters(s.fn)]


# --- one way to name a passage ----------------------------------------------

@pytest.mark.parametrize("tool", WITH_BOOK)
def test_every_lookup_reads_a_book_the_same_way(tool):
    needed = {"strongs": "G932", "phrase": "king", "target": "WEB", "chapter": 1, "verse": 1}
    params = lookup._parameters(lookup.REGISTRY[tool].fn)
    args = {k: v for k, v in needed.items() if k in params}
    assert lookup.prepare(tool, {**args, "book": "1 Corinthians"})["book"] == "1Cor"
    with pytest.raises(ValueError, match="not a book name or code"):
        lookup.prepare(tool, {**args, "book": "Corinthiens"})


@pytest.mark.parametrize("tool,given,expected", [
    ("bible_verse", {"reference": "Rom 8:28", "work_id": "WEB"},
     {"book": "Rom", "chapter": 8, "verse": 28, "translation": "WEB"}),
    ("study_verse", {"ref": "Rom 8:28-30", "translation": "ESV"},
     {"book": "Rom", "chapter": 8, "verse": 28, "work_id": "ESV", "verse_end": 30}),
    ("bible_passage", {"book": "Rom", "start_chapter": "8", "start_verse": "28", "end_verse": "30"},
     {"book": "Rom", "chapter": 8, "verse_start": 28, "verse_end": 30}),
    ("bible_passage", {"book": "Rom", "chapter": 8, "verse": "28-30"},
     {"book": "Rom", "chapter": 8, "verse_start": 28, "verse_end": 30}),
    ("bible_concordance", {"strongs_id": "G932", "count_only": "true"},
     {"strongs": "G932", "count_only": True}),
    ("bible_crossref", {"book": "Ps 23:1", "from_scheme": "Hebrew"},
     {"book": "Ps", "chapter": 23, "verse": 1, "from_scheme": "masoretic"}),
    ("study_intro", {"reference": "Matt 5"}, {"book": "Matt"}),
])
def test_either_word_for_a_thing_will_do(tool, given, expected):
    assert lookup.prepare(tool, given) == expected


@pytest.mark.parametrize("tool,args,message", [
    ("bible_verse", {"book": "Rom", "chapter": 8}, r"needs verse .*reference='Rom 8:28'"),
    ("bible_verse", {"reference": "Rom 8:28-30"}, "bible_passage reads a range"),
    ("bible_verse", {"reference": "Rom 8:28", "colour": "red"}, "does not take 'colour'. It takes: book"),
    ("bible_verse", {"reference": "Rom 8:28", "verse": 3}, "disagree"),
    ("bible_verse", {"book": "Rom", "chapter": "eight", "verse": 1}, "chapter must be a number"),
    ("bible_passage", {"reference": "Rom 8:30-28"}, "before verse"),
    ("bible_domain", {"reference": "Rom 8:28"}, "does not take a reference"),
    ("bible_alignment_diff", {"reference": "Rom 8:28", "tally": {}}, "does not take 'tally'"),
])
def test_what_cannot_be_read_is_refused_with_what_to_send(tool, args, message):
    with pytest.raises(ValueError, match=message):
        lookup.prepare(tool, args)


# --- nothing found, no such verse, and out of reach are three answers --------

def test_nothing_recorded_is_an_answer_with_a_note():
    record = lookup.call("bible_concordance", {"strongs": "G932", "book": "Philemon"})
    assert record["status"] == "ok" and record["result"] == [] and "Nothing recorded" in record["note"]


def test_a_verse_no_bible_has_is_an_error():
    record = lookup.call("bible_interlinear", {"reference": "Romans 17:1"})
    assert (record["status"], record["error"]) == ("error", "Rom has 16 chapters; there is no chapter 17.")


def test_a_source_off_the_volume_is_unavailable_and_does_not_raise(monkeypatch):
    monkeypatch.setenv("BIBLE_MEDIA_ROOT", "/tmp/definitely-not-mounted")
    monkeypatch.setattr(edersheim, "appendix_ix", edersheim.appendix_ix.__wrapped__)
    for tool, args in [("edersheim_messianic", {"book": "Isa", "chapter": 53}),
                       ("study_verse", {"reference": "John 6:34"})]:
        record = lookup.call(tool, args)
        assert record["status"] == "unavailable" and record["remedy"], tool


# --- fitting -----------------------------------------------------------------

def test_only_the_long_result_is_cut():
    rows = [{"work_id": "w", "n": n} for n in range(1000)]
    records = {"long": {"status": "ok", "result": rows}, "short": {"status": "ok", "result": rows[:3]}}
    assert lookup.fit(records, 4000) == ["long"]
    assert len(records["short"]["result"]) == 3
    assert 0 < len(records["long"]["result"]) < 1000
    assert "of 1000 (w 1000)" in records["long"]["shortened"]
    assert sum(len(lookup.dumps(r)) for r in records.values()) <= 4000


# --- the command line --------------------------------------------------------

@pytest.mark.parametrize("argv,code", [
    (["bible_verse", "John 6:34", "--translation", "WEB"], lookup.EXIT_FOUND),
    (["bible_concordance", "--strongs", "G932", "--count-only"], lookup.EXIT_FOUND),
    (["bible_search", "wedding zebra"], lookup.EXIT_NOTHING),
    (["bible_verse", "Mathew 5:3"], lookup.EXIT_BAD_REQUEST),
    (["bible_nonsense"], lookup.EXIT_BAD_REQUEST),
    (["bible_verse", "John 6:34", "--translation"], lookup.EXIT_BAD_REQUEST),
])
def test_exit_codes(argv, code, capsys):
    assert lookup.main(argv) == code
    printed = capsys.readouterr()
    assert json.loads(printed.out) if code == lookup.EXIT_FOUND else printed.err


def test_a_batch_from_a_file(tmp_path, capsys):
    path = tmp_path / "requests.json"
    path.write_text(json.dumps([{"id": "a", "tool": "bible_verse", "args": {"reference": "John 6:34"}}]))
    assert lookup.main(["--batch", str(path)]) == lookup.EXIT_FOUND
    assert json.loads(capsys.readouterr().out)["results"]["a"]["result"]["text"]


@needs_study_notes
def test_no_answer_repeats_the_licence():
    for tool, args in [("study_verse", {"reference": "John 6:34"}), ("study_note", {"reference": "John 6:10"}),
                       ("study_esv_tags", {"reference": "John 6:54"}), ("dss_text", {"scroll": "4QFlor"}),
                       ("bible_translation_notes", {"reference": "John 6:34"})]:
        text = lookup.dumps(lookup.call(tool, args)["result"])
        assert not any(f'"{k}"' in text for k in ("tier", "license", "license_tier", "attribution")), tool


def test_a_study_may_ask_for_the_septuagint_or_the_masoretic_text_by_name():
    conn = query.connect()
    try:
        assert query.lookup_verse(conn, "Isa", 7, 14, "LXX")["work_id"] == "ebible-grcbrent"
        assert query.lookup_verse(conn, "Isa", 7, 14, "MT")["work_id"] == "morphhb-wlc"
    finally:
        conn.close()
