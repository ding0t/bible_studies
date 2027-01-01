"""A line about today's Hebrew quotes the BSB as it stands, from a verse that has the word."""
import modern_hebrew
import query


def test_each_line_is_true_to_its_verse():
    lines = modern_hebrew.read()
    assert lines and not modern_hebrew.faults(query.connect(), lines)


def test_a_wrong_quotation_or_verse_is_caught():
    line = {"verse": "Amos 3:5", "line": "“Does a bird land in a net”"}
    assert modern_hebrew.faults(query.connect(), {"H4170": line})
    assert modern_hebrew.faults(query.connect(), {"H2830": {"verse": "Amos 3:5", "line": ""}})
