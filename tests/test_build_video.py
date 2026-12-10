"""Tests for utils/build_video.py: the faults a code review found on 2026-12-05, kept from coming back.

    uv run --no-project --with pytest --with pytest-timeout python -m pytest tests/ -q --timeout=30
(also run by `npm test` in app/). A test past 30 seconds fails: it is part of the deploy gate.

Everything runs against the real comics, scripts and study pages. The BSB tests need
references/build/out/bible-text.db, which is gitignored and built locally, so they skip without it.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))
import build_comics  # noqa: E402
import build_video as bv  # noqa: E402
from lib import comic as lib  # noqa: E402

needs_bsb = pytest.mark.skipif(
    not (ROOT / "references/build/out/bible-text.db").exists(),
    reason="bible-text.db is gitignored, built by references/build/build.py; absent in CI",
)
SLUG = "the-treasure-and-the-pearl"


# ---- the BSB check -----------------------------------------------------------------------------------------
@needs_bsb
def test_unbroken_words_are_quoted():
    assert bv.check_bsb("Romans 8:32", "He who did not spare His own Son") == ("quoted", [])


@needs_bsb
def test_condensed_line_reports_what_it_leaves_out():
    assert bv.check_bsb("Matthew 19:27", "Look, we have left everything to follow You.") == ("condensed", ["peter", "replied"])


@needs_bsb
def test_a_line_that_opens_a_nested_quotation_is_quoted():
    # The BSB opens the watcher's words with ‘ (Daniel 4:14); the mark is punctuation, not part of "Cut".
    assert bv.check_bsb("Daniel 4:14", "Cut down the tree and chop off its branches") == ("quoted", [])


@needs_bsb
def test_a_dropped_negation_stops_the_build():
    # The review's case: drop "not" and the verse says its opposite.
    with pytest.raises(SystemExit, match="drops"):
        bv.check_bsb("Romans 8:32", "He who did spare His own Son")


@needs_bsb
def test_a_partial_word_is_not_a_quotation():
    with pytest.raises(SystemExit, match="not BSB wording"):
        bv.check_bsb("Matthew 13:44", "ingdom of heaven is like treasure hid")


@needs_bsb
def test_more_than_two_gaps_is_composing():
    with pytest.raises(SystemExit, match="gaps"):
        bv.check_bsb("Matthew 13:44", "kingdom like hidden field")


# ---- the script against its comic -----------------------------------------------------------------------------
def write_script(tmp_path, monkeypatch, text):
    (tmp_path / f"{SLUG}.toml").write_text(text, encoding="utf-8")
    monkeypatch.setattr(bv, "SRC", tmp_path)


SCRIPT = (bv.SRC / f"{SLUG}.toml").read_text(encoding="utf-8")


@needs_bsb
def test_every_video_script_matches_its_comic():
    for path in sorted(bv.SRC.glob("*.toml")):
        if path.stem != "voices":
            comic, _, checked, _ = bv.prepare(path.stem)
            spoken = [b for p in comic["panel"] for b in p.get("say", []) if b.get("style") != "fire"]
            # A lines card's English is checked too, though shown and never spoken.
            assert len([c for c in checked if c["panel"] != "lines"]) == len(spoken), path.name


def test_a_missing_panel_entry_stops_the_build(tmp_path, monkeypatch):
    write_script(tmp_path, monkeypatch, SCRIPT[: SCRIPT.rindex("[[panel]]")] + SCRIPT[SCRIPT.index("[[extra]]"):])
    with pytest.raises(SystemExit, match="9 panels and the script 8"):
        bv.prepare(SLUG)


@needs_bsb
def test_a_bubble_without_its_bsb_stops_the_build(tmp_path, monkeypatch):
    line = 'say = ["go, sell your possessions and give to the poor, and you will have *treasure* in heaven. Then come, follow Me."]'
    write_script(tmp_path, monkeypatch, SCRIPT.replace(line, "say = []"))
    with pytest.raises(SystemExit, match="1 bubble.* and the script 0"):
        bv.prepare(SLUG)


@needs_bsb
def test_a_panel_shown_twice_stops_the_build(tmp_path, monkeypatch):
    write_script(tmp_path, monkeypatch, SCRIPT.replace("show = [3, 4]", 'show = [3, 4]\n\n[[beat]]\nkind = "panels"\nshow = [3]'))
    with pytest.raises(SystemExit, match=r"\[3\] shown in more than one beat"):
        bv.prepare(SLUG)


BLESSING = "the-priestly-blessing"
BLESSING_SCRIPT = (bv.SRC / f"{BLESSING}.toml").read_text(encoding="utf-8")


@needs_bsb
def test_a_contrast_on_a_comic_without_headers_needs_its_own_columns(tmp_path, monkeypatch):
    (tmp_path / f"{BLESSING}.toml").write_text(BLESSING_SCRIPT.replace('columns = ["The blessing", "Jude"]\n', ""), encoding="utf-8")
    monkeypatch.setattr(bv, "SRC", tmp_path)
    with pytest.raises(SystemExit, match="needs `columns`"):
        bv.prepare(BLESSING)


@needs_bsb
def test_the_english_under_original_lines_is_held_to_the_bsb(tmp_path, monkeypatch):
    (tmp_path / f"{BLESSING}.toml").write_text(BLESSING_SCRIPT.replace("bless you and keep you\" }", "bless you and guard you\" }"),
                                              encoding="utf-8")
    monkeypatch.setattr(bv, "SRC", tmp_path)
    with pytest.raises(SystemExit, match="not BSB wording"):
        bv.prepare(BLESSING)


# ---- the layers ------------------------------------------------------------------------------------------------
def test_every_comic_panel_layers_cleanly():
    """Every panel of every comic, drawn as video layers: what belongs to the panel (name tags, haze, the
    flashback tint) is drawn once, and every bubble layer, fire jets included, holds its own bubble."""
    for path in sorted(build_comics.SRC.glob("*.toml")):
        comic = build_comics.load(path.stem)
        film = bv.Film(comic, {}, 1920, 1080)
        for k, p in enumerate(comic["panel"]):
            if "cast" not in p:
                continue
            parts, _, _ = film.panel_layers(k)
            where = f"{path.stem} panel {k}"
            for tag in {c["tag"].upper() for c in p["cast"] if c.get("tag")}:
                assert sum(f">{tag}<" in x for x in parts) == 1, f"{where}: tag {tag}"
            assert sum("url(#haze" in x for x in parts) <= 1, f"{where}: haze"
            assert sum(f'fill="{lib.SEPIA}" opacity="0.16"' in x for x in parts) <= 1, f"{where}: flashback tint"
            empty = bv.draw(k, film.boxes[k], p, figs=set(), bubbles=set(), caption=False, scene=False, frame=False)
            for j, _ in enumerate(p.get("say", [])):
                layer = next(x for x in parts if f'id="p{k}_say{j}"' in x)
                assert layer[layer.index(">") + 1: -len("</g>")] != empty, f"{where}: bubble {j} drew nothing"


def test_column_banners_stand_only_over_the_headed_rows():
    """header_row puts a comic's column headers over a later row: the full-width setting and verdict panels
    play without a banner, and the boxes leave the headers' space above the headed row."""
    comic = build_comics.load("the-unforgiving-servant")
    film = bv.Film(comic, {}, 1920, 1080)
    assert {1, 2, 3, 4, 6, 7} <= film.headed
    assert not {0, 5, 8, 9} & film.headed
    assert film.boxes[1][1] - (film.boxes[0][1] + film.boxes[0][3]) > 40


def test_original_words_on_a_thread_card_never_overlap():
    words = ["μακροθύμησον", "πάντα"]
    xs = bv.thread_xs(words, 1920)
    half = [bv.larkin.width_of(w, 88, True) / 2 for w in words]
    assert xs[1] - xs[0] > half[0] + half[1]


def test_a_long_line_under_the_panels_wraps_inside_the_frame():
    line = "Both cases agree that someone who goes on refusing mercy will meet the Father as the servant met the king."
    rows = bv.after_rows(line, 1920)
    assert len(rows) == 2 and all(bv.larkin.width_of(r, 38, True) <= 1920 - 160 for r in rows)
    assert bv.after_rows("Mercy received is the measure of mercy owed.", 1920) == ["Mercy received is the measure of mercy owed."]


# ---- subtitles ---------------------------------------------------------------------------------------------------
def test_subtitle_cues_fit_two_lines_of_42():
    text = "When the young man heard this, he went away in sorrow, because he had great wealth. " * 3
    for _, _, cue in bv.cues(0, 20, text, until=25):
        assert all(len(row) <= 42 for row in cue.split("\n")) and cue.count("\n") <= 1


def test_a_short_line_is_held_but_never_over_the_next():
    assert bv.cues(10.0, 10.4, "θησαυρός", until=20) == [(10.0, 11.5, "θησαυρός")]
    (_, end, _), = bv.cues(10.0, 10.4, "θησαυρός", until=11.25)
    assert end <= 11.2


# ---- the study -----------------------------------------------------------------------------------------------------
def test_the_study_is_the_one_page_that_embeds_the_comic():
    assert bv.study_of(SLUG, {}) == ROOT / "docs/content/salvation/the-treasure-and-the-pearl.md"


def test_a_script_can_name_its_study():
    assert bv.study_of(SLUG, {"study": "salvation/x"}) == ROOT / "docs/content/salvation/x.md"


def test_a_comic_no_study_embeds_stops_the_build():
    with pytest.raises(SystemExit, match="0 study pages"):
        bv.study_of("no-such-comic", {})
