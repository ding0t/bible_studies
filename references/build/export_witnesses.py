"""Emit the witnesses the Read page's "One verse through time" sets beside a verse, to
docs/content/assets/witnesses/: every Dead Sea Scroll that holds it, and the Targum in Aramaic and English.

The Hebrew, the Septuagint, the New Testament and the early church come from the files the pop-ups and the
connector already use, so only these two are written here.

- index.json            {"<Book>": [chapters]}: which chapters the page offers.
- <Book>/<n>.json       by English verse. A scroll is [name, words], a word [letters, whole, own, Strong's]:
                        `whole` is 0 where any letter is damaged or the editors' restoration, `own` is 1 where
                        the scroll has a word the Masoretic verse lacks. The Strong's number is 0 where
                        neither the Masoretic verse nor the lexicon settles which word it is, as with
                        "to him" and the like, which are no lexicon's words.

The scrolls are CC BY-NC 4.0 (Abegg, Bowley and Cook), so the page credits them and they stay out of
assets/popups/, which holds the open tier alone.

Usage: uv run python export_witnesses.py
"""
import json
import re
import shutil
import unicodedata
from collections import defaultdict
from pathlib import Path

import query
import versification

OUT = Path(__file__).resolve().parents[2] / "docs" / "content" / "assets" / "witnesses"
CHAPTERS = [("Isa", 7), ("Isa", 53)]
HEBREW, TAGGED = "morphhb-wlc", "macula-hebrew-wlc"
TARGUM, TARGUM_ENGLISH = "targum-jonathan", "targum-jonathan-en"


def letters(text: str) -> str:
    return re.sub(r"[^א-ת]", "", text or "").translate(str.maketrans("ךםןףץ", "כמנפצ"))


def skeleton(text: str) -> str:
    """The word without what the scrolls write freely: the vowel letters vav and yod, a final he or aleph, and
    which plural ending it takes."""
    return re.sub(r"(?<=..)[האמת]$", "", re.sub("[וי]", "", letters(text)))


def is_own(word: str, masoretic: list[str]) -> bool:
    """Whether the Masoretic verse has no such word however it is spelled. dss_variants compares dictionary
    forms, which also differ where the editors only filed the same word under another entry."""
    # The divine name is nearly all vowel letters: with so little left to compare, compare the whole word.
    short = len(letters(word)) - len(re.findall("[והי]", letters(word))) < 2
    form = letters if short else skeleton
    return not any(form(word) in form(other) for other in masoretic)


def lexicon(conn) -> dict[str, dict[str, set[int]]]:
    """Strong's numbers by headword: as it is pointed, and for verbs by letters alone, which is how the editors
    of the scrolls write a verb."""
    found = {"pointed": defaultdict(set), "verb": defaultdict(set), "headword": {}}
    for r in conn.execute("SELECT word_id, headword, part_of_speech FROM dictionary WHERE work_id='strongs-hebrew'"):
        number = int(re.sub(r"\D", "", r["word_id"]))
        found["headword"][number] = letters(r["headword"])
        if (r["part_of_speech"] or "").lower().startswith("v"):
            found["verb"][letters(r["headword"])].add(number)
        else:
            found["pointed"][pointed(r["headword"])].add(number)
    return found


def pointed(text: str) -> str:
    """Letters and vowels, without accents or the editors' number for a homograph. The scrolls' editors set the o
    of a word like "light" on the letter before its vav, where the lexicon sets it on the vav."""
    text = re.sub(r"[^\u05b0-\u05bc\u05c1\u05c2\u05c7א-ת]", "", unicodedata.normalize("NFD", text or ""))
    return text.replace("\u05b9ו", "ו\u05b9")


def tagged_words(conn, place: tuple, entries: dict) -> list[tuple[str, str, int]]:
    """The Masoretic verse's words as (spelling, dictionary form, Strong's number). A prefix or a pronoun ending
    carries a number with a letter that is no word's own -- 3807a is "to", 3807 is "to crush" -- so a number
    counts only where the lexicon has the same word under it."""
    out = []
    for r in conn.execute("SELECT surface_form, lemma, strongs_id FROM morphology WHERE work_id=? AND book=? AND"
                          " chapter=? AND verse=?", (TAGGED, *place)):
        number = int(re.sub(r"\D", "", r["strongs_id"]))
        if skeleton(entries["headword"].get(number, "")) == skeleton(r["lemma"]):
            out.append((r["surface_form"], r["lemma"], number))
    return out


THE_NAME = 3068


def strongs_of(form: str, lemma: str, tagged: list, entries: dict) -> int:
    """The first of these to name one word and one only: the Masoretic verse's word of the same spelling, its word
    of the same dictionary form, that form with its vowels, its word spelled alike but for vowel letters, and
    the lexicon's word of that form. Otherwise 0."""
    unpointed = not re.search(r"[\u05b0-\u05bc\u05c7]", lemma)
    if letters(lemma) == "יהוה":
        return THE_NAME
    steps = (
        lambda: {n for surface, _, n in tagged if letters(surface) == letters(form)},
        lambda: {n for _, own, n in tagged if letters(own) == letters(lemma)},
        lambda: {n for _, own, n in tagged if pointed(own) == pointed(lemma)},
        lambda: {n for surface, _, n in tagged if len(skeleton(form)) > 1 and skeleton(surface) == skeleton(form)},
        lambda: entries["verb"][letters(lemma)] if unpointed else entries["pointed"][pointed(lemma)],
    )
    return next((next(iter(found)) for step in steps if len(found := step()) == 1), 0)


def scroll_words(conn, work: str, verse: tuple, masoretic: list[str], tagged: list, entries: dict) -> list[list]:
    variants = {r["lemma"] for r in conn.execute(
        "SELECT lemma FROM dss_variants WHERE work_id=? AND book=? AND chapter=? AND verse=?", (work, *verse))}
    out, prefix, whole = [], "", 1
    for r in conn.execute("SELECT surface_form, lemma, extant FROM morphology WHERE work_id=? AND book=? AND chapter=?"
                          " AND verse=? AND surface_form IS NOT NULL ORDER BY word_position", (work, *verse)):
        form = r["surface_form"].replace("׳", "")
        whole = whole and r["extant"]
        # The editors write a one-letter prefix as its own word.
        if len(letters(form)) == 1:
            prefix += form
            continue
        own = r["extant"] and letters(r["lemma"]) in {letters(v) for v in variants} and is_own(form, masoretic)
        out.append([prefix + form, int(bool(whole)), int(bool(own)), strongs_of(form, r["lemma"], tagged, entries)])
        prefix, whole = "", 1
    if prefix:
        out.append([prefix, int(bool(whole)), 0, 0])
    return out


def main() -> None:
    conn = query.connect()
    shutil.rmtree(OUT, ignore_errors=True)
    index: dict[str, list[int]] = {}
    entries = lexicon(conn)
    linked = total = 0
    for book, chapter in CHAPTERS:
        verses: dict[str, dict] = {}
        for row in conn.execute("SELECT verse, text FROM verses WHERE work_id=? AND book=? AND chapter=? ORDER BY verse",
                                (HEBREW, book, chapter)):
            place = (book, chapter, row["verse"])
            english = versification.move(conn, *place, "masoretic", "english").printed or place
            if english[1] != chapter:
                raise SystemExit(f"{place} is English {english}: give this chapter its own verse numbers first")
            entry = verses.setdefault(str(english[2]), {})
            masoretic = row["text"].replace("/", "").split()
            tagged = tagged_words(conn, place, entries)
            for scroll in conn.execute("SELECT work_id FROM verses WHERE work_id LIKE 'dss-%' AND book=? AND chapter=?"
                                       " AND verse=? ORDER BY work_id", place):
                words = scroll_words(conn, scroll["work_id"], place, masoretic, tagged, entries)
                total += len(words)
                linked += sum(bool(w[3]) for w in words)
                if any(w[1] for w in words):
                    entry.setdefault("scrolls", []).append([scroll["work_id"].removeprefix("dss-"), words])
            # The best preserved first.
            entry.get("scrolls", []).sort(key=lambda s: -sum(w[1] for w in s[1]))
            for work, field in ((TARGUM, "targum"), (TARGUM_ENGLISH, "targum_english")):
                if found := conn.execute("SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                                         (work, *place)).fetchone():
                    entry[field] = found["text"].strip().rstrip(":")
        path = OUT / book / f"{chapter}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(verses, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index.setdefault(book, []).append(chapter)
        print(f"{book} {chapter}: {len(verses)} verses, {path.stat().st_size / 1024:.0f} KB")
    print(f"{linked} of {total} scroll words linked to the lexicon")
    (OUT / "index.json").write_text(json.dumps(index), encoding="utf-8")


if __name__ == "__main__":
    main()
