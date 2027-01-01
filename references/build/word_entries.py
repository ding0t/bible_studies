"""Fuller entries for the words the site's teaching rests on: references/word-entries.toml, checked against the text and
put on the review page with the evidence beside each.

    uv run python word_entries.py     # stops at the first entry with a wrong reference or quotation

A word is checked in every verse its senses cite, in the Hebrew Bible or the Greek New Testament, and each quotation in the verses its own line cites.
"""
import hashlib
import json
import re
import sys
import tomllib
from collections import Counter
from functools import lru_cache
from pathlib import Path

import bible_refs
import export_popups as popups
import query
import versification
import word_meanings

ENTRIES = Path(__file__).parents[1] / "word-entries.toml"
OUT = Path(__file__).with_name("out") / "word-entries.json"
READING = "berean-bsb"
TEXT = {"H": "macula-hebrew-wlc", "G": "macula-greek-sblgnt"}
OTHER = {"H": "greek", "G": "hebrew"}     # where an entry says what the other Testament's language has for the word
_REFERENCE = re.compile(r"((?:[123] )?[A-Z][a-z]+(?: of [A-Z][a-z]+)?) (\d+):(\d+)")


def read() -> dict[str, dict]:
    return tomllib.loads(ENTRIES.read_text(encoding="utf-8"))


def places(text: str) -> list[tuple[str, int, int]]:
    return [(bible_refs.resolve_book(book), int(chapter), int(verse)) for book, chapter, verse in _REFERENCE.findall(text)]


def plain(text: str) -> str:
    return " ".join(re.findall("[a-z]+", re.sub("[’']", "", text.lower())))


def faults(conn, word: str, entry: dict) -> list[str]:
    text_of, english = TEXT[word[0]], versification.hebrew_in_english(conn) if word[0] == "H" else {}
    out = []
    if len(entry["meaning"].split(";")) != len(entry["ids"]):
        out.append("the meaning has not one part for each group of ids")
    every = {r["word_id"] for r in conn.execute(
        "SELECT DISTINCT word_id FROM word_ids WHERE work_id=? AND (word_id=? OR word_id GLOB ?)", (text_of, word, f"{word}[a-z]"))}
    # The plain number is for uses the text leaves without a letter, and a number may have none left.
    if every - {word} != {w for group in entry["ids"] for w in group} - {word}:
        out.append(f"the text has {sorted(every)}")
    uses = {english.get(at, at) for at in (tuple(r) for r in conn.execute(
        "SELECT book, chapter, verse FROM word_ids WHERE work_id=? AND (word_id=? OR word_id GLOB ?)", (text_of, word, f"{word}[a-z]")))}
    for line in [*entry["senses"], *(entry[f] for f in ("definition", "setting", OTHER[word[0]], "inferred"))]:
        cited = places(line)
        verses = {at: conn.execute("SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?", (READING, *at)).fetchone()
                  for at in cited}
        out += [f"no such verse: {at}" for at, found in verses.items() if not found]
        if line in entry["senses"]:
            out += [f"{word} is not in {at}" for at in cited if at not in uses]
        text = " | ".join(plain(found["text"]) for found in verses.values() if found)
        # One or two words in quotation marks are a gloss.
        out += [f"not in the verses cited: {q}" for q in re.findall("“(.*?)”", line)
                if len(q.split()) > 2 and cited and plain(q) not in text]
    return out


def item(word: str, entry: dict, w: word_meanings.Witnesses) -> dict:
    """What the review page needs, in the shape word_meanings.judge gives it."""
    return {"id": word, "ids": entry["ids"], "entry": entry, "places": [],
            # Tells the page whether the draft has changed since the author judged it.
            "version": hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:12],
            **(hebrew_evidence if word[0] == "H" else greek_evidence)(word, w)}


def hebrew_evidence(word: str, w: word_meanings.Witnesses) -> dict:
    number = int(word[1:])
    found, now = word_meanings.evidence(number, w), w.now[number]
    return {
        "hebrew": now["l"], "say": now["t"], "part": now["p"], "uses": found["uses"], "live": w.was[number]["g"],
        "current": now["g"],
        "words": [{"id": x["id"], "uses": x["uses"], "step": x["step"], "bdb": x["bdb"],
                   "english": word_meanings.common(x["english"], 10, w.known, x["verb"]),
                   "greek": word_meanings.common(x["greek"], 5), "root": x["root"][:5]} for x in found["words"]],
        "literal": word_meanings.common(found["literal"], 6), "senses": found["senses"][:10],
    }


def greek_evidence(word: str, w: word_meanings.Witnesses) -> dict:
    def rows(sql: str, *args) -> list:
        return w.conn.execute(sql, args).fetchall()
    card = greek_cards(w.conn)[int(word[1:])]
    uses = rows("SELECT count(*) AS n FROM word_ids WHERE work_id=? AND word_id=?", TEXT["G"], word)[0]["n"]
    english = Counter(r["english"].lower() for r in rows(
        "SELECT english FROM interlinear_words WHERE work_id='berean-greek' AND strongs_id=? AND english IS NOT NULL", word[1:]))
    behind = Counter({f"{r['headword']} “{r['meaning']}”": r["n"] for r in rows(
        "SELECT e.headword, e.meaning, count(*) AS n FROM word_ids i JOIN entries e USING (word_id) WHERE i.work_id=? AND i.lxx_word_id=?"
        " GROUP BY i.word_id", TEXT["H"], word)})
    senses = rows("SELECT s.glosses, count(*) AS n FROM word_senses s JOIN sense_uses USING (sense_id) WHERE s.work_id='ubs-greek'"
                  " AND s.numbers LIKE ? GROUP BY s.sense_id ORDER BY n DESC", f"%|{word}|%")
    return {
        "hebrew": card["l"], "say": card["t"], "part": card["p"], "uses": uses, "live": card["g"], "current": card["g"],
        "words": [{"id": word, "uses": uses, "step": card["g"], "abbott": w.greek.get(word), "english": word_meanings.common(english, 10, w.known),
                   "greek": [(said, n) for said, n in behind.most_common(5)], "root": []}],
        "literal": [], "senses": [(r["glosses"], r["n"]) for r in senses[:10]],
    }


@lru_cache
def greek_cards(conn) -> dict[int, dict]:
    return popups.read_lexicon(next(popups.LEXICONS.glob("TBESG*.txt")), "G", english=popups.translated_as(conn))


def main() -> None:
    conn = query.connect()
    entries = read()
    wrong = [f"{word}: {fault}" for word, entry in entries.items() for fault in faults(conn, word, entry)]
    if wrong:
        sys.exit("\n".join(wrong))
    w = word_meanings.Witnesses(conn)
    OUT.write_text(json.dumps([item(word, entry, w) for word, entry in entries.items()], ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(entries)} entries checked and put on the review page")


if __name__ == "__main__":
    main()
