"""Words that share a Strong's number each keep their own description, and judging one leaves the others alone."""
import export_popups as popups
import pytest
import word_review

SHARED = {"H2560": {"words": {"H2560a": "to churn", "H2560": "to churn", "H2560b": "to coat with tar"}, "word": "חָמַר", "decision": "accept",
                    "meaning": "to churn; to coat with tar", "was": "to aggitate", "reason": "The first foams. The second is tar.", "date": "2027-01-01"}}
CARD = {"id": "H2560", "hebrew": "חָמַר", "say": "cha.mar", "uses": 5, "current": "to aggitate", "proposal": "", "ids": [],
        "words": [{"id": "H2560a", "uses": 4}, {"id": "H2560b", "uses": 1}]}


@pytest.fixture
def decided():
    return {n: {**d, "words": dict(d["words"]), "reasons": {"H2560a": "It foams.", "H2560": "It foams.", "H2560b": "It is tar."}, "between": "One root."}
            for n, d in SHARED.items()}


def test_a_card_is_made_for_each_word(decided, monkeypatch):
    monkeypatch.setattr(word_review, "headwords", dict)
    cards, each = word_review.letters_apart([CARD], decided)
    assert [(c["id"], c["ids"], c["uses"]) for c in cards] == [("H2560a", ["H2560a", "H2560"], 4), ("H2560b", ["H2560b"], 1)]
    assert each["H2560b"]["reason"] == "It is tar."
    # Until its description is sorted, a number keeps one card.
    assert word_review.letters_apart([CARD], SHARED)[0] == [CARD]


def test_one_word_is_judged_by_itself(decided):
    word_review.judge_one(decided, "H2560", {"ids": ["H2560c"], "decision": "accept", "meaning": "to be red", "reason": "A face red from weeping."})
    assert decided["H2560"]["meaning"] == "to churn; to coat with tar; to be red"
    assert decided["H2560"]["reasons"]["H2560a"] == "It foams."
    word_review.judge_one(decided, "H2560", {"ids": ["H2560b"], "decision": "undo"})
    assert "H2560b" not in decided["H2560"]["words"] and decided["H2560"]["words"]["H2560c"] == "to be red"


def test_every_split_gives_each_judged_word_its_part():
    decided = popups.decisions()
    for number, split in word_review.splits().items():
        assert set(split["reasons"]) == set(decided[number]["words"]) and all(split["reasons"].values()), number
