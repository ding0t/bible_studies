import pytest

from phrase import Phrase


@pytest.mark.parametrize("phrase,text,count", [
    ("on that day", "On that day, says the LORD; and on that  day", 2),
    ("the son", "the sons of the Son", 1),
    ("reign*", "He reigned; they will reign. Foreign kings", 2),
    ("don't", "Don’t be afraid", 1),
    ("εν αρχη", "Ἐν ἀρχῇ ἦν ὁ λόγος", 1),
    ("בראשית", "בְּרֵאשִׁ֖ית בָּרָ֣א", 1),
    ("day day", "day day day", 1),
    # one phrase as four editions write it: plain, slashes, invisible joiners, a scroll's marks
    ("בראשית ברא", "בראשית ברא אלהים", 1),
    ("בראשית ברא", "בְּ/רֵאשִׁ֖ית בָּרָ֣א אֱלֹהִ֑ים", 1),
    ("בראשית ברא", "בְּ\u2060רֵאשִׁ֖ית בָּרָ֣א", 1),
    ("בראשית ברא", "ב׳ר#אש]ית ברא?", 1),
    ("על פני", "עַל־פְּנֵ֣י תְה֑וֹם", 1),
    ("יהוה", "לַ/יהוָ֑ה", 0),
])
def test_whole_words_in_any_case_and_pointing(phrase, text, count):
    assert Phrase(phrase).count(text) == count


def test_nothing_to_search_for_is_refused():
    with pytest.raises(ValueError):
        Phrase(" , ")
