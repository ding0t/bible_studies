"""Skips what cannot run beside a downloaded open edition, each with its reason. A full build skips nothing here."""
import pytest

import query
from build import OPEN_DATA

_SCROLLS = "the Dead Sea Scrolls are not in the open edition"
_BYZANTINE = "the Byzantine text is not in the open edition"
NOT_IN_THE_OPEN_EDITION = {
    "test_dss.py": _SCROLLS,
    "test_a_copy_at_qumran_is_not_older_than_an_event_in_jesus_lifetime": _SCROLLS,
    "test_the_committed_file_is_this_ledgers": _SCROLLS,
    "test_deut_32_8_variant_carries_extant_words": _SCROLLS,
    "test_trace_attaches_scroll_readings_to_the_quoted_verse": _SCROLLS,
    "test_every_declared_table_has_rows": _SCROLLS,
    "test_a_verse_is_looked_for_in_the_text_it_was_joined_to": _BYZANTINE,
    "test_full_bible_sources_have_all_66_books": _BYZANTINE,
    "test_multi_word_verses_have_word_separators[scrollmapper-Byz]": _BYZANTINE,
    "test_every_work_is_placed_in_a_tradition": "it names the Modern Hebrew Bible, which is not in the open edition",
}
_SOURCES = "it reads the source texts, which are not downloaded"
READS_THE_SOURCES = {
    "test_a_build_without_its_sources_says_what_to_run", "test_both_witnesses_present",
    "test_every_break_in_the_text_closes_a_paragraph", "test_a_range_spans_its_verses",
    "test_genesis_1_1_reads_seven_pointed_words_without_cantillation", "test_greek_takes_only_the_nestle_aland_words",
    "test_qere_is_read_where_the_ketiv_differs", "test_every_translation_note_row_is_loaded",
    "test_the_numbering_comes_out_the_same_every_time",
}


def _open_edition() -> bool:
    try:
        conn = query.connect()
    except FileNotFoundError:
        return False
    try:
        return query.edition_note(conn) is not None
    finally:
        conn.close()


def pytest_collection_modifyitems(items):
    left_out = NOT_IN_THE_OPEN_EDITION if _open_edition() else {}
    sources = (OPEN_DATA / "morphhb" / "wlc").exists()
    for item in items:
        if reason := left_out.get(item.name) or left_out.get(item.path.name):
            item.add_marker(pytest.mark.skip(reason=reason))
        elif not sources and item.name in READS_THE_SOURCES:
            item.add_marker(pytest.mark.skip(reason=_SOURCES))
