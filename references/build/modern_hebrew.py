"""What a Hebrew word of the Bible means in Israel today, for the few whose meaning has moved. The lines are judged by the
author at http://127.0.0.1:8770/modern (word_review.py), and none is on the site until accepted.

    uv run python modern_hebrew.py     # checks that each quotation is the BSB's and that it has the word

Modern Hebrew was revived from the 1880s on and often gave an old word new work, so a modern sense is never evidence for
what a verse means. That is why the lines are few, and why each one gives the Bible's sense beside today's.
"""
import re
import tomllib
from pathlib import Path

import query
import word_entries

PATH = Path(__file__).resolve().parents[1] / "modern-hebrew.toml"
HEADER = """# What a Hebrew word of the Bible means today, where its meaning has moved. The lines were drafted by Claude on 2027-01-01
# for the author to judge in references/build/word_review.py (/modern), which writes `decision` here; one without a
# `decision` is not judged yet. `wiktionary` is that dictionary's wording for today's sense (CC BY-SA 4.0, by way of
# kaikki.org). A modern sense is never evidence for what a verse means.
"""


def read() -> dict[str, dict]:
    return tomllib.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {}


def faults(conn, lines: dict[str, dict]) -> list[str]:
    found = []
    for word, line in lines.items():
        book, chapter, verse = re.fullmatch(r"(\w+) (\d+):(\d+)", line["verse"]).groups()
        at = (book, int(chapter), int(verse))
        text = conn.execute("SELECT text FROM verses WHERE work_id = ? AND book = ? AND chapter = ? AND verse = ?",
                            (word_entries.READING, *at)).fetchone()[0]
        quoted = re.findall("“([^”]+)”", line["line"])
        # The one rendering of our own, which the line sets beside the BSB's.
        quoted = [q for q in quoted if "shalom" not in q]
        found += [f"{word}: “{q}” is not in {line['verse']}" for q in quoted if q not in text]
        if not conn.execute("SELECT 1 FROM interlinear_words WHERE work_id = 'berean-wlc' AND strongs_id = ? AND book = ? AND "
                            "chapter = ? AND verse = ?", (word[1:].rstrip("abcd"), *at)).fetchone():
            found.append(f"{word} is not in {line['verse']}")
    return found


def main() -> None:
    lines = read()
    wrong = faults(query.connect(), lines)
    print("\n".join(wrong) or f"{len(lines)} lines, every quotation is the BSB's")
    raise SystemExit(bool(wrong))


if __name__ == "__main__":
    main()
