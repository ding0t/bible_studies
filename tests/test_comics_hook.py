import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "hooks"), str(ROOT / "utils")]
import comics  # noqa: E402
from lib.comic import phone_panel  # noqa: E402

EMBED = "[![Two men (pray)](../assets/img/comics/two.svg)](../assets/img/comics/two.svg)"


def test_a_phone_version_is_added_only_where_one_is_drawn(tmp_path):
    page = f"Before\n\n{EMBED}\n\nAfter"
    assert comics.fit(page, tmp_path) == (page, None)
    (tmp_path / "two-phone.svg").touch()
    (tmp_path / "two-share.png").touch()
    out, share = comics.fit(page, tmp_path)
    assert f"{EMBED}{{ .comic-wide }}\n" in out and "two-phone.svg){ .comic-phone }\n\nAfter" in out
    assert share == "two"
    assert comics.fit(out, tmp_path)[0] == out, "a page that already carries both is left alone"


def test_a_section_strip_that_links_to_the_study_is_left_alone(tmp_path):
    (tmp_path / "two-phone.svg").touch()
    strip = "-   [![Two](../assets/img/comics/two.svg)](two.md)"
    assert comics.fit(strip, tmp_path) == (strip, None)


def test_a_phone_override_moves_a_bubble_but_cannot_reword_it():
    panel = {"say": [{"text": "Abba! Father!", "at": [0.3, 0.3]}], "phone": {"say": [{"at": [0.5, 0.1]}]}}
    assert phone_panel(panel)["say"] == [{"text": "Abba! Father!", "at": [0.5, 0.1]}]
    panel["phone"]["say"][0]["text"] = "Daddy"
    with pytest.raises(SystemExit):
        phone_panel(panel)
