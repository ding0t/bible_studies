"""The question search points to studies: the nearest first, nothing when none is near, and no question is stored."""
import sqlite3

import numpy as np
import pytest
import question_search as qs
import related_studies as rs
import word_meanings


def study(path, title, body):
    return rs.Study(path, {"title": title, "description": f"About {title}."}, body, {})


@pytest.fixture
def search(monkeypatch):
    long = "word " * 40
    found = {s.path: s for s in (study("sin/a.md", "Sin", f"# Sin\n\n{long}\n\n## How *it* began {{#start}}\n\n{long}\n\n## Questions\n\n{long}"),
                                 study("jesus/b.md", "Hope", f"# Hope\n\n## What lasts?\n\n{long}\n\n## References\n\n{long}"))}
    made = object.__new__(qs.Search)
    made.studies, made.sections = found, qs.sections(found)
    made.vectors = np.array([[1.0, 0.0] if s.anchor == "start" else [0.6, 0.8] if s.study.title == "Hope" else [0.0, 1.0] for s in made.sections])
    monkeypatch.setattr(qs, "vector", lambda q: {"near": [1.0, 0.0], "far": [0.0, -1.0]}[q])
    return made


def test_the_nearest_part_of_each_study_is_named(search):
    first, second = search.answer("near")
    assert (first["title"], first["heading"], first["anchor"]) == ("Sin", "How it began", "start")
    assert second["title"] == "Hope"


def test_nothing_is_offered_when_nothing_is_near(search):
    assert search.answer("far") == []


def test_sources_and_questions_are_not_searched(search):
    assert {s.heading for s in search.sections} == {"", "How it began", "What lasts?"}


def test_a_question_is_never_kept():
    question = "a question asked only by this test"
    try:
        qs.vector(question)
    except OSError:
        pytest.skip("the embedding model is not running")
    kept = sqlite3.connect(word_meanings.CACHE).execute("SELECT count(*) FROM meanings WHERE text LIKE ?", (f"%{question}%",))
    assert kept.fetchone()[0] == 0


def test_packing_the_numbers_for_the_page_keeps_their_direction():
    vectors = np.random.default_rng(1).normal(size=(20, 768))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    assert ((qs.unpacked(qs.packed(vectors)) * vectors).sum(axis=1) > 0.97).all()
