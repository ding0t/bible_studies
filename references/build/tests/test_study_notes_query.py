"""Tests for study_notes_query.py.

Two of these are regression tests for real incidents rather than hypotheticals:

- `test_john_6_34_esv_reads_sir` pins the quotation that a study once got wrong by drafting from
  memory ("Lord, give us this bread" for "Sir, give us this bread always"). This is the lookup the
  whole module exists to make cheap.
- The `EXPLAIN QUERY PLAN` tests pin the scan guard. On 2026-09-18 an agent hand-rolled survey
  queries against this database over SMB, waited 64-97s, and concluded the volume was hung. A
  comment saying "use the index" would not have prevented that; an assertion does.

The database lives on an external volume, so every test skips (never fails) when it is not
mounted -- an unmounted drive is a routine local condition, not a broken build.
"""
import pytest

import study_notes_query as snq

pytestmark = pytest.mark.skipif(
    not snq.availability()["available"],
    reason=f"study-notes.db unavailable: {snq.availability().get('reason')}",
)


@pytest.fixture(scope="module")
def conn():
    c = snq.connect()
    yield c
    c.close()


# --- the regression that motivated the module ------------------------------

def test_john_6_34_esv_reads_sir(conn):
    rows = snq.lookup_verse(conn, "John", 6, 34, work_id="esv-study-bible")
    assert len(rows) == 1
    assert "Sir, give us this bread always" in rows[0]["text"]
    assert "Lord, give us this bread" not in rows[0]["text"]


def test_verse_end_returns_the_range_in_order(conn):
    """A passage in one query: passage_brief relies on this to carry commercial text past 12 verses."""
    rows = snq.lookup_verse(conn, "Rev", 21, 1, work_id="esv-study-bible", verse_end=27)
    assert [r["verse"] for r in rows] == list(range(1, 28))
    assert "no temple in the city" in rows[21]["text"]


# --- P2: the wrong query is unrepresentable --------------------------------

@pytest.mark.parametrize("table,sql,params", [
    ("verses", "SELECT text FROM verses WHERE book=? AND chapter=? AND verse=?", ("John", 6, 34)),
    ("notes", "SELECT text FROM notes WHERE book=? AND chapter=?", ("John", 6)),
    ("notes", "SELECT text FROM notes WHERE book=? AND chapter=? AND verse_start<=? AND verse_end>=?",
     ("John", 6, 10, 10)),
])
def test_query_plans_use_an_index(conn, table, sql, params):
    """Every shape this module issues against a large table must SEARCH, never SCAN.

    A SCAN here was 60-100s back when this was NAS-mounted over SMB and read to an agent as a
    hung volume; still a needless full scan of a large table now it's local.
    """
    plan = " ".join(r["detail"] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, params))
    assert "SEARCH" in plan, f"{table}: expected an indexed SEARCH, got: {plan}"
    assert f"SCAN {table}" not in plan, f"{table}: full scan in plan: {plan}"


def test_missing_book_is_refused(conn):
    with pytest.raises(ValueError, match="book is required"):
        snq.lookup_note(conn, "", 6)


def test_missing_chapter_is_refused(conn):
    with pytest.raises(ValueError, match="chapter is required"):
        snq.lookup_note(conn, "John", None)


def test_a_book_outside_the_66_is_refused(conn):
    with pytest.raises(ValueError, match="66 books only"):
        snq.lookup_verse(conn, "Tobit", 1, 1)


def test_a_translations_usual_name_is_its_work(conn):
    """work_id="esv" once returned [] silently, and the ESV was reported as on an unmounted drive."""
    assert snq.lookup_verse(conn, "John", 6, 34, work_id="esv") == \
        snq.lookup_verse(conn, "John", 6, 34, work_id="esv-study-bible") != []


@pytest.mark.parametrize("lookup", [
    lambda c: snq.lookup_verse(c, "Matt", 18, 23, work_id="message"),
    lambda c: snq.lookup_note(c, "Matt", 18, 23, work_id="message"),
    lambda c: snq.lookup_intro(c, "Matt", work_id="message"),
])
def test_unknown_work_id_is_refused_with_the_valid_ids(conn, lookup):
    with pytest.raises(ValueError, match="esv-study-bible"):
        lookup(conn)


def test_list_works_does_not_scan_by_default(conn):
    """The default path must stay on the 11-row works table.

    This function's first draft counted notes and verses per work unconditionally and hung the
    module's own smoke test, so the guard is asserted rather than assumed.
    """
    plan = " ".join(
        r["detail"] for r in conn.execute(
            "EXPLAIN QUERY PLAN SELECT work_id, title, publisher, year, license_tier, attribution "
            "FROM works ORDER BY work_id"
        )
    )
    assert "notes" not in plan and "verses" not in plan
    works = snq.list_works(conn)
    assert works and "notes" not in works[0]


# --- the licence is stated once --------------------------------------------

def test_the_licence_is_on_the_work_and_not_on_every_record(conn):
    assert all(w["license_tier"] and w["attribution"] and w["quote_allowance"] for w in snq.list_works(conn))
    records = snq.lookup_verse(conn, "John", 6, 34) + snq.lookup_note(conn, "John", 6, 10)
    assert records and not {"tier", "attribution", "quote_allowance"} & {k for r in records for k in r}


# --- searching for a wording ------------------------------------------------

def test_search_finds_a_wording_in_verses_and_in_notes(conn):
    niv = snq.lookup_search(conn, "wedding supper", "NIV")
    assert [(m["book"], m["chapter"], m["verse"]) for m in niv["matches"]] == [("Rev", 19, 9)]
    assert snq.lookup_search(conn, "wedding supper")["work_id"] == "esv-study-bible"
    assert snq.lookup_search(conn, "Passover", book="John", where="notes", limit=1)["matches"][0]["text"]


# --- truncation is always declared -----------------------------------------

def test_truncation_marks_itself(conn):
    long_one = snq.lookup_intro(conn, "Matt", work_id="esv-study-bible", max_chars=200)
    assert long_one
    rec = long_one[0]
    assert rec["truncated"] is True
    assert rec["full_length"] > 200
    assert len(rec["text"]) <= 201 + 1  # cap + ellipsis, after rstrip


def test_a_whole_note_is_not_marked(conn):
    rows = snq.lookup_note(conn, "John", 6, 10, work_id="esv-study-bible", max_chars=None)
    assert rows and not any("truncated" in r for r in rows)


def test_verse_text_is_never_truncated(conn):
    """Verifying a quotation against a clipped verse is worse than not verifying it."""
    rows = snq.lookup_verse(conn, "John", 6, 34)
    assert rows
    for r in rows:
        assert "truncated" not in r


# --- notes spanning several verses -----------------------------------------

def test_span_notes_are_returned_for_a_covered_verse(conn):
    rows = snq.lookup_note(conn, "John", 6, 10, work_id="esv-study-bible")
    spans = {(r["verse_start"], r["verse_end"]) for r in rows}
    assert (1, 15) in spans, "the 6:1-15 span note should cover v10"
    assert (10, 11) in spans


def test_empty_result_is_a_real_answer(conn):
    """The ESV has no note on John 6:34 -- that is data, not unavailability."""
    assert snq.lookup_note(conn, "John", 6, 34, work_id="esv-study-bible") == []
    assert snq.lookup_note(conn, "John", 6, 34) != []


# --- P4: degrade loudly and specifically -----------------------------------

def test_availability_reports_a_remedy_when_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("BIBLE_MEDIA_ROOT", str(tmp_path / "nope"))
    status = snq.availability()
    assert status["available"] is False
    assert "not mounted" in status["reason"]
    assert "BIBLE_MEDIA_ROOT" in status["remedy"]


def test_connect_raises_structured_error_when_absent(monkeypatch, tmp_path):
    monkeypatch.setenv("BIBLE_MEDIA_ROOT", str(tmp_path / "nope"))
    with pytest.raises(snq.SourceUnavailable) as e:
        snq.connect()
    assert e.value.as_dict()["available"] is False
    assert e.value.remedy


# --- the ESV tags (STEP's TTESV over the ESV text) ---------------------------

def test_esv_tags_align_genesis_16_13(conn):
    """The tags count words in the ESV 2016 text; if the tokenizer or the text drifts, "God"
    stops being El and the interlinear silently points at the wrong words."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='esv_tags'").fetchone():
        pytest.skip("esv_tags not built -- run `uv run python build_study_notes.py --esv-tags`")
    record = snq.lookup_esv_tags(conn, "Gen", 16, 13)[0]
    assert record["aligned"]
    words = {t["strongs"]: [] for t in record["tags"]}
    for t in record["tags"]:
        words[t["strongs"]].append(t["words"])
    assert words["H410"] == ["God"]
    assert words["H7210"] == ["seeing", "looks"]  # one word, rendered two ways


def test_esv_tags_two_words_one_original(conn):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='esv_tags'").fetchone():
        pytest.skip("esv_tags not built")
    tags = snq.lookup_esv_tags(conn, "John", 6, 54)[0]["tags"]
    assert {"words": "Whoever feeds", "position": 1, "strongs": "G5176"} in tags
