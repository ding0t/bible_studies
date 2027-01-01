"""The open edition holds only what may be passed on, and says what it left out."""
import hashlib
import lzma
import sqlite3
from pathlib import Path

import pytest

import export_open_edition as export
import fetch_open_edition as fetch
import lookup

WORKS = [("berean-bsb", "Public Domain", "open"), ("dss-4Q14", "Creative Commons: BY-NC 4.0", "restricted-nc"),
         ("scrollmapper-NHEB", "Unknown", "unknown"), ("scrollmapper-BBE", "Public Domain", "open"),
         ("scrollmapper-LEB", "Unknown", "unknown")]


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.executescript((Path(export.__file__).parent / "schema.sql").read_text(encoding="utf-8"))
    c.executemany("INSERT INTO works (work_id, license, license_tier) VALUES (?,?,?)", WORKS)
    c.executemany("INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,'John',1,1,'In the beginning')",
                  [(w,) for w, *_ in WORKS])
    c.execute("INSERT INTO morphology (work_id, book, chapter, verse, word_position, domain_code) "
              "VALUES ('berean-bsb','John',1,1,1,'33.100')")
    yield c
    c.close()


def test_only_what_may_be_passed_on_is_left(conn):
    export.reduce_to_open(conn)
    assert {r[0] for r in conn.execute("SELECT work_id FROM verses")} == {"berean-bsb", "scrollmapper-NHEB"}
    assert conn.execute("SELECT domain_code FROM morphology").fetchone() == (None,)
    assert export.problems(conn) == []
    assert "Wayne A. Mitchell" in export.credits(conn)


def test_the_dictionary_goes_out_with_whose_each_meaning_is():
    if not lookup.query.DB_PATH.exists():
        pytest.skip("out/bible-text.db not built")
    made = export.dictionary(lookup.query.connect())
    of = {w["word_id"]: w for w in made["words"]}
    assert of["H2617a"]["meaning_from"] == "author" and of["H2617a"]["reason"] and of["H2617a"]["senses"]
    assert of["H1"]["meaning_from"] == "step" and "reason" not in of["H1"]
    assert "STEPBible" in made["credit"]


def test_a_work_numbered_by_one_that_is_gone_stops_the_export(conn):
    """The first trial left two Bibles numbered as a third it had removed, and most lookups failed."""
    conn.execute("UPDATE works SET numbered_as='scrollmapper-LEB' WHERE work_id='berean-bsb'")
    export.reduce_to_open(conn)
    assert any("numbered as scrollmapper-LEB" in p for p in export.problems(conn))


def test_a_new_table_that_names_no_work_stops_the_export(conn):
    conn.execute("CREATE TABLE sermons (text TEXT)")
    export.reduce_to_open(conn)
    assert any("sermons names no work" in p for p in export.problems(conn))


def test_a_download_that_is_not_the_tested_file_is_refused(tmp_path, monkeypatch):
    packed = tmp_path / "release.xz"
    packed.write_bytes(lzma.compress(b"database"))
    release = {"url": packed.as_uri(), "sha256": "0" * 64}
    monkeypatch.setattr(fetch, "DB_PATH", tmp_path / "out" / "bible-text.db")
    monkeypatch.setattr(fetch.source_catalog, "database", lambda _: {"open_edition": release})
    monkeypatch.setattr("sys.argv", ["fetch"])
    assert fetch.main() == 1 and not fetch.DB_PATH.exists()
    release["sha256"] = hashlib.sha256(packed.read_bytes()).hexdigest()
    assert fetch.main() == 0 and fetch.DB_PATH.read_bytes() == b"database"
    assert fetch.main() == 1, "a database already here is not overwritten"


def test_an_empty_answer_says_what_this_copy_leaves_out(monkeypatch):
    monkeypatch.setattr(lookup.query, "edition_note", lambda _: export.NOTE)
    record = lookup.call("bible_domain", {"code": "no-such-code"})
    if record["status"] == "unavailable":
        pytest.skip("out/bible-text.db not built")
    assert record["note"].endswith(export.NOTE)
