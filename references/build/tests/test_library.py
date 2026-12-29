"""The studies library, against a small folder of studies written for the test."""
import pytest

import cross_study_claims
import library

HUMILITY = """---
title: "In Humility"
tags: ["humility", "lang/greek"]
draft: false
primary_passage: "Philippians 2:1-11"
bible_references: ["James 4:6-10"]
---

# In Humility

**In one sentence:** God lifts up
the lowly.

## Key Takeaways

### Lessons about Jesus

- He emptied **Himself**.

## A word for "low"

The adjective is <span data-strongs="G5011">ταπεινός</span> (*tapeinos*). See [Pride](../sin/pride.md#root).
Romans 8 is about hope. Paul humbled no one (Romans 8:27-30).
"""
PRIDE = """---
title: "Pride"
draft: true
primary_passage: "Philippians 2:3"
---

# Pride

Humility answers pride.
"""


@pytest.fixture(autouse=True)
def studies(tmp_path, monkeypatch):
    for name, text in (("christian-life/humility.md", HUMILITY), ("sin/pride.md", PRIDE)):
        (tmp_path / name).parent.mkdir()
        (tmp_path / name).write_text(text, encoding="utf-8")
    monkeypatch.setattr(cross_study_claims, "CONTENT", tmp_path)


def found(**asked):
    return [s["study"] for s in library.lookup_library_search(**asked)["studies"]]


def test_a_topic_ranks_the_study_about_it_first():
    assert found(term="humility") == ["christian-life/humility.md", "sin/pride.md"]
    assert found(term="humbl*") == ["christian-life/humility.md"]
    assert found(term="humbl") == []


def test_greek_is_found_without_its_accents_and_by_number():
    assert found(term="ταπεινος") == found(strongs="g5011") == ["christian-life/humility.md"]
    assert found(strongs="G501") == []


def test_a_verse_is_found_in_a_range_and_not_by_its_chapter():
    hit, = library.lookup_library_search(book="Rom", chapter=8, verse=28)["studies"]
    assert hit["role"] == "prose"
    assert [w["sentence"] for w in hit["where"]] == ["Paul humbled no one (Romans 8:27-30)."]
    assert found(book="Rom", chapter=8, verse=31) == []


def test_a_passage_and_a_term_must_both_be_met():
    assert found(book="Phil", chapter=2) == ["christian-life/humility.md", "sin/pride.md"]
    assert found(book="Phil", chapter=2, term="pride answers") == ["sin/pride.md"]


def test_a_study_at_a_glance():
    study = library.lookup_library_study("In Humility")
    assert study["point"] == "God lifts up the lowly."
    assert study["takeaways"] == {"Lessons about Jesus": "- He emptied Himself."}
    assert study["links"]["to"] == study["same_passage"] == [{"study": "sin/pride.md", "title": "Pride", "draft": True}]
    assert [s["study"] for s in library.lookup_library_study("pride")["links"]["from"]] == ["christian-life/humility.md"]


def test_a_wrong_name_offers_the_nearest():
    with pytest.raises(ValueError, match="christian-life/humility.md"):
        library.lookup_library_study("humilty")
