"""The word studies against things known of these words, and against the counts of the word cards."""
import json

import export_dictionary
import pytest
import word_studies

OUT = export_dictionary.OUT


def study(number: str, letters: str) -> dict:
    return json.loads((OUT / "studies" / f"{export_dictionary.shard(number)}.json").read_text(encoding="utf-8"))[number][letters]


def names(found: list) -> set[str]:
    return {word[0] for word in found}


def test_in_the_qal_god_is_the_one_who_creates():
    bara = study("H1254", "a")
    assert "In the Qal, the one who does it is God in 33 of the 34 places that name the doer." in bara["z"]
    assert bara["s"][0] == "Qal"
    assert {"H3068", "H430"} <= names(bara["by"])


def test_the_company_and_the_poets_partners_are_the_known_ones():
    assert names(study("H2617", "a-")["c"][:3]) >= {"H571", "H5769"}      # "loving devotion and truth", "endures forever"
    assert study("H4941", "-")["a"][0][0] == "H6666"                        # justice and righteousness, Amos 5:24
    assert "H3034" not in names(study("H2617", "a-")["does"])              # it is people who give thanks


def test_the_new_testament_is_joined_by_the_septuagints_own_word():
    faith = study("G4102", "-")["n"]
    assert [["Hab", 2, 4], ["Rom", 1, 17], "H530"] in [q[:3] for q in faith]
    assert [["Joel", 2, 28], ["Acts", 2, 17], "G4151"] in [q[:3] for q in study("H7307", "-")["n"]]


def test_a_passive_verb_has_no_doer():
    assert word_studies.STEMS["P"] in word_studies.DONE_TO and word_studies.VOICES["P"] in word_studies.DONE_TO


def test_every_use_on_the_card_is_in_the_study():
    index = {line[0]: line[4] for line in json.loads((OUT / "index.json").read_text(encoding="utf-8"))}
    apart = []
    for path in (OUT / "studies").glob("H*.json"):
        for number, groups in json.loads(path.read_text(encoding="utf-8")).items():
            uses = sum(len(line.split()) for g in groups.values() for line in g["u"].values())
            if uses != index[number]:
                apart.append((number, uses, index[number]))
    assert not apart


@pytest.mark.parametrize("text, hebrew, marked", [("sf. Ps 59:18 of", True, "sf. {Ps 59:17} of"), ("Joel 3:1", True, "{Joel 2:28}"),
                                                  ("Jhn.13:35; Psa.22:4", False, "{John 13:35}; Psa.22:4")])
def test_an_articles_references_open_the_right_verse(text, hebrew, marked):
    english = {("Ps", 59, 18): ("Ps", 59, 17), ("Joel", 3, 1): ("Joel", 2, 28)}
    assert export_dictionary.article(text, hebrew, english) == marked
