"""A download comes from our own copy first, and the publisher is asked only for what we do not hold."""

import re
import urllib.request
from pathlib import Path

import pytest

import brown_driver_briggs
import build
import fathers_text
import source_files


@pytest.fixture
def folders(tmp_path, monkeypatch):
    held, cache = tmp_path / "held", tmp_path / "cache"
    held.mkdir()
    monkeypatch.setattr(source_files, "HELD_DIR", held)
    monkeypatch.setattr(source_files, "CACHE_DIR", cache)
    return held, cache


def test_our_copy_is_used_and_the_publisher_is_not_asked(folders, monkeypatch):
    held, cache = folders
    (held / "ubs").mkdir()
    (held / "ubs" / "a.json").write_bytes(b"ours\r\n")
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_: pytest.fail("asked the publisher"))
    assert source_files.fetch("ubs/a.json", "https://example.org/a.json").read_bytes() == b"ours\r\n"
    assert [p.name for p in (cache / "ubs").iterdir()] == ["a.json"]


def test_the_publisher_is_asked_for_a_file_we_do_not_hold(folders, tmp_path):
    published = tmp_path / "published.json"
    published.write_text("theirs")
    assert source_files.fetch("sefaria/b.json", published.as_uri()).read_text() == "theirs"


def test_a_failed_download_is_not_taken_for_the_file(folders, tmp_path):
    for _ in range(2):
        with pytest.raises(OSError):
            source_files.fetch("sefaria/c.json", (tmp_path / "missing.json").as_uri())


def test_every_download_the_build_reads_is_one_we_hold(tmp_path, monkeypatch):
    # A file missing from our copy would otherwise go unnoticed: the publisher would quietly supply it.
    if not (source_files.HELD_DIR / "manifest.tsv").exists():
        pytest.skip("bible-source-files submodule not checked out")
    monkeypatch.setattr(source_files, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(build, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(build, "OUT_DIR", tmp_path)
    monkeypatch.setattr(build, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(urllib.request, "urlopen", lambda request: pytest.fail(f"asked {request.full_url}"))
    source = Path(build.__file__).read_text(encoding="utf-8")
    texts = re.findall(r'ingest_ebible\(conn, "([a-z-]+)"', source)
    assert len(texts) == 6
    assert all((source_files.HELD_DIR / name / f"{name}_usfm.zip").exists() for name in texts)
    for name, url in re.findall(r'_berean_file\("([\w.]+)", "([^"]+)"\)', source):
        build._berean_file(name, url)
    for name in re.findall(r'fetch_step_app\("([^"]+)"\)', source):
        build.fetch_step_app(name)
    brown_driver_briggs.download()
    conn = build.init_db()
    build.ingest_berean_release(conn)
    build.ingest_targums(conn)
    build.ingest_ubs_dictionaries(conn)
    build.ingest_openbible_geocoding(conn)
    fathers_text.ingest_fathers(conn)
    conn.close()
