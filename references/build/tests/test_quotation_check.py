"""quotation_check: a labelled quotation against the BSB, which every copy of the database holds."""
import pytest

import quotation_check as qc


@pytest.fixture(scope="module")
def texts():
    return qc.Texts()


def kinds(page, texts):
    return [f.kind for f in qc.check_study("page.md", page, texts)[1]]


GOOD = [
    '"Jesus wept" (John 11:35, BSB)',
    '"For God so loved the world ... that everyone who believes in Him" (John 3:16, BSB)',
    '"God [the Father] so loved the world" (John 3:16, BSB)',
    '"[f]or God so loved the world" (John 3:16, BSB)',
    '"God so loved (\u1f20\u03b3\u03ac\u03c0\u03b7\u03c3\u03b5\u03bd, *\u0113gap\u0113sen*, G25) the world" (John 3:16, BSB)',
    'In John 11:33 He is moved. Verse 35 says it in two words: "Jesus wept" (BSB).',
    'See John 11 and then First John 4:19: "We love because He first loved us" (BSB).',
    '> \u271d\ufe0f John 11:35 (BSB)\n>\n> 35 Jesus wept.',
    'He grieved ("Jesus wept," John 11:35, BSB).',
]


@pytest.mark.parametrize("page", GOOD)
def test_what_an_author_may_do_is_not_reported(page, texts):
    counts, findings = qc.check_study("page.md", page, texts)
    assert (counts["ok"], findings) == (1, [])


@pytest.mark.parametrize(("page", "kind"), [
    ('"Jesus cried" (John 11:35, BSB)', "words"),
    ('"For God so loved the planet" (John 3:16, BSB)', "words"),
    ('"We love because He first loved us" (1 John 4:17, BSB)', "verse"),
    ('"We love because he First loved us" (1 John 4:19, BSB)', "capitals"),
    ('"Jesus wept" (Hezekiah 3:1, BSB)', "unchecked"),
    ('> \u271d\ufe0f John 11:35 (BSB)\n>\n> 35 Jesus cried.', "words"),
])
def test_what_differs_is_named_for_what_it_is(page, kind, texts):
    assert kinds(page, texts) == [kind]


def test_another_versions_words_are_named(texts):
    verse = texts.verses("KJV")[("John", 3, 16)]
    [finding] = qc.check_study("page.md", f'"{verse}" (John 3:16, BSB)', texts)[1]
    assert finding.kind == "version"
    assert finding.detail.endswith("KJV")


def test_a_version_not_held_is_unchecked_and_never_wrong(monkeypatch):
    def unreachable():
        raise qc.study_notes_query.SourceUnavailable("no volume", "attach it")
    monkeypatch.setattr(qc.study_notes_query, "connect", unreachable)
    assert kinds('"Jesus wept" (John 11:35, ESV)', qc.Texts()) == ["unchecked"]


def test_a_misquotation_made_on_purpose_is_left_alone(texts):
    assert kinds('<span class="s" data-wrong>"Jesus cried" (John 11:35, BSB)</span>', texts) == []


def test_a_finding_gives_its_line(texts):
    [finding] = qc.check_study("page.md", '# Title\n\nText.\n\n"Jesus cried" (John 11:35, BSB)', texts)[1]
    assert finding.line == 5


def test_a_father_quoted_by_title_and_place_is_checked(texts):
    page = "# Title\n\n\"{}\" (*Against Heresies* {})"
    assert kinds(page.format("had seen the blessed apostles", "3.3.3"), texts) == []
    assert kinds(page.format("had met the blessed apostles", "3.3.3"), texts) == ["words"]
    assert kinds(page.format("had seen the blessed apostles", "3.3.4"), texts) == ["verse"]
    assert kinds('# Title\n\n"Anything at all" (*Against Marcion* 3.24)', texts) == []
