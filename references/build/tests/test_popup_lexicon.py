"""The pop-ups show the word a Strong's number stands for in the text, where the lexicon lists several under it."""
import export_popups as popups
import pytest
import query

LEXICON = next(iter(popups.LEXICONS.glob("TBESH*.txt")), None)


@pytest.fixture(scope="module")
def words():
    if LEXICON is None:
        pytest.skip("STEPBible's lexicons are not downloaded")
    conn = query.connect()
    return popups.read_lexicon(LEXICON, "H", popups.strongs_headwords(conn), popups.translated_as(conn))


@pytest.mark.parametrize("number, gloss", [
    (6965, "to arise"),         # listed first: "(Leb)-kamai", a part of another word
    (1540, "to reveal"),        # "Heglam", a name
    (7704, "land, soil"),       # "Sirion", a spelling of another word
    (6030, "to answer"),        # "to dwell", other letters
    (5892, "city"),             # "excitement", another word of the same spelling
    (4057, "wilderness"),       # "mouth"
    (5483, "horse"),            # "swallow"
    (3669, "Canaanite"),        # Strong's noun, "merchant", is the rarer sense
    (7121, "to call, call to"), (5315, "soul"), (1254, "to create"),
])
def test_the_word_the_text_uses_is_chosen(words, number, gloss):
    assert words[number]["g"] == gloss


def test_english_agrees_across_its_endings():
    assert popups.same_english("city", "cities") and popups.same_english("praise", "praised")
    assert popups.same_english("egg", "eggs") and popups.same_english("mix", "mixed")
    assert not popups.same_english("mouth", "month") and not popups.same_english("so", "son")
