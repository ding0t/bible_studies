"""The word study behind a verse, from the open databases alone.

lookup_word_study answers steps 1 and 2 of the word study method (.claude/skills/develop-bible-study/
word-study-method.md) for every word of substance in a passage, or in full for one of them. It gathers
evidence and draws no conclusion: which sense a word has in this passage is the reader's judgment.

A word is counted by word_ids, which settles between two taggings; see schema.sql. The joins say CROSS
JOIN to fix their order: left to choose, SQLite reads a whole testament first.
"""
import itertools
import re
import sqlite3
import string
from collections import Counter

import dictionary_lookup
import phrase as phrase_lib
import query
from bible_refs import takes_book

HEBREW, GREEK, SEPTUAGINT = "macula-hebrew-wlc", "macula-greek-sblgnt", "lxx-lemmas"
CLASSICAL = "lsj"
_SUBSTANCE = ("noun", "verb", "adj", "adv")
_SENSE_FIELDS = ("glosses", "definition", "field", "synonyms", "antonyms", "comment")
_RARE = 5
_COMMON = 1000  # past this the figures say little about a verse, so they are given only when asked for
_SMALL_WORDS = re.compile(r"^(?:(?:and|but|so|then|or|for|the|a|an|of|in|on|with|by|to|from|as|"
                          r"my|your|his|her|its|our|their)\b\s*)+")
_ENGLISH = {"BSB": "berean-bib", "ULT": "uw-ult"}

# Writers, for the New Testament, as the method groups them; the Hebrew canon's parts, for the Old.
_GROUPS = {
    "Matthew": "Matt", "Mark": "Mark", "Luke and Acts": "Luke Acts", "John": "John 1John 2John 3John Rev",
    "Paul": "Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm", "Hebrews": "Heb",
    "James": "Jas", "Peter": "1Pet 2Pet", "Jude": "Jude",
    "Law": "Gen Exod Lev Num Deut", "History": "Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth",
    "Poetry and wisdom": "Job Ps Prov Eccl Song",
    "Prophets": "Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal",
}
_GROUP_OF = {book: group for group, books in _GROUPS.items() for book in books.split()}


def _headword(conn: sqlite3.Connection, word_id: str) -> str:
    row = conn.execute("SELECT headword FROM dictionary WHERE word_id=? ORDER BY work_id LIMIT 1",
                       (word_id,)).fetchone()
    return f"{row[0]} ({word_id})" if row else word_id


def _tally(conn: sqlite3.Connection, counts: Counter, most: int = 5) -> dict[str, int]:
    return {_headword(conn, word_id): n for word_id, n in counts.most_common(most)}


def _is_small(conn: sqlite3.Connection, word_id: str) -> bool:
    """Whether this is a small word (and, the, him), which a translation adds or drops freely."""
    row = conn.execute(
        "SELECT m.word_class FROM (SELECT * FROM word_ids WHERE word_id=? AND work_id=? LIMIT 200) w "
        "JOIN morphology m USING (work_id, book, chapter, verse, word_position) "
        "GROUP BY 1 ORDER BY COUNT(*) DESC LIMIT 1",
        (word_id, GREEK)).fetchone()
    return bool(row) and row[0] not in _SUBSTANCE


def _count(conn: sqlite3.Connection, work_id: str, word_id: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM word_ids WHERE word_id=? AND work_id=?", (word_id, work_id)).fetchone()[0]


def _uses(conn: sqlite3.Connection, work_id: str, word_id: str) -> list[sqlite3.Row]:
    rows = conn.execute(
        "SELECT m.book, m.chapter, m.verse, m.surface_form, m.gloss, w.lxx_form "
        "FROM word_ids w CROSS JOIN morphology m USING (work_id, book, chapter, verse, word_position) "
        "WHERE w.word_id=? AND w.work_id=?", (word_id, work_id)).fetchall()
    return sorted(rows, key=lambda r: (query._BOOK_ORDER[r["book"]], r["chapter"], r["verse"]))


def _english_reference(conn: sqlite3.Connection, work_id: str, row: sqlite3.Row) -> str:
    place = (row["book"], row["chapter"], row["verse"])
    if work_id == HEBREW:
        place = query._move(conn, *place, "masoretic", "english") or place
    return f"{place[0]} {place[1]}:{place[2]}"


def _english_of(conn: sqlite3.Connection, places: list[tuple[str, int, int]], word_id: str) -> dict[str, list[str]]:
    """What each English version with word links has for this word here."""
    number = int(re.sub(r"\D", "", word_id))
    found: dict[str, list[str]] = {}
    for (name, work_id), place in itertools.product(_ENGLISH.items(), places):
        for english, strong in conn.execute(
                "SELECT english, strong FROM word_alignment WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                (work_id, *place)):
            digits = re.sub(r"\D", "", (strong or "").split(":")[-1])
            # unfoldingWord's Greek numbers carry a fifth digit for a variant of the word: G42860
            if work_id == "uw-ult" and word_id[0] == "G":
                digits = digits[:-1]
            if english and digits and int(digits) == number and english not in found.setdefault(name, []):
                found[name].append(english)
    return {name: words for name, words in found.items() if words}


def _septuagint(conn: sqlite3.Connection, word_id: str, total: int) -> dict[str, object]:
    """The bridge between the testaments: what the Septuagint has for a Hebrew word, or which Hebrew
    words it puts a Greek one for."""
    if word_id[0] == "H":
        rows = conn.execute(
            "SELECT lxx_word_id, lxx_form, COUNT(*) FROM word_ids "
            "WHERE word_id=? AND work_id=? AND lxx_form IS NOT NULL GROUP BY 1, 2", (word_id, HEBREW)).fetchall()
        greek: Counter = Counter()
        unnumbered: Counter = Counter()
        for number, form, count in rows:
            (greek if number else unnumbered)[number or form] += count
        greek = Counter({number: n for number, n in greek.items() if not _is_small(conn, number)})
        linked = sum(greek.values()) + sum(unnumbered.values())
        result: dict[str, object] = {"greek_for_it": _tally(conn, greek), "linked": f"{linked} of {total} uses"}
        if unnumbered:
            result["also_as_printed"] = dict(unnumbered.most_common(5))
        # a word met once or twice is as likely the translator's turn of phrase as its equivalent
        usual = [number for number, n in greek.most_common(2) if n >= 3 and n * 5 >= linked]
        if usual:
            result["new_testament_uses"] = {_headword(conn, number): _count(conn, GREEK, number) for number in usual}
        return result
    hebrew = Counter(dict(conn.execute(
        "SELECT word_id, COUNT(*) FROM word_ids WHERE lxx_word_id=? AND word_id IS NOT NULL GROUP BY 1", (word_id,))))
    uses = _count(conn, SEPTUAGINT, word_id)
    result = {"uses": uses, "hebrew_behind_it": _tally(conn, hebrew)}
    if uses < sum(hebrew.values()):
        # its tagging leaves some words unnumbered (μή) and files others apart (εἶδον)
        result["uses"] = f"at least {sum(hebrew.values())}; the Septuagint's tagging does not count this word whole"
    return result


def _filed(conn: sqlite3.Connection, word: sqlite3.Row) -> dict[str, dict[str, int]]:
    """Where the two taggings divide words differently, so a count by lemma or by number would not
    agree with this one: other words under the same lemma, and other lemmas under this word."""
    on = "USING (work_id, book, chapter, verse, word_position) "
    apart = Counter(dict(conn.execute(
        f"SELECT w.word_id, COUNT(*) FROM morphology m CROSS JOIN word_ids w {on}"
        "WHERE m.work_id=? AND m.lemma=? AND w.word_id IS NOT NULL AND w.word_id<>? "
        "GROUP BY 1 HAVING COUNT(*) > 2", (word["work_id"], word["lemma"], word["word_id"]))))
    within = dict(conn.execute(
        f"SELECT m.lemma, COUNT(*) FROM word_ids w CROSS JOIN morphology m {on}"
        "WHERE w.work_id=? AND w.word_id=? AND m.lemma<>? GROUP BY 1 HAVING COUNT(*) > 2",
        (word["work_id"], word["word_id"], word["lemma"])))
    return {name: value for name, value in (("counted_apart_from", _tally(conn, apart)),
                                            ("counted_with_lemma", within)) if value}


def _plain_number(word_id: str) -> str:
    """H2617a without the letter, which only OSHB and Brown-Driver-Briggs have."""
    return word_id.rstrip(string.ascii_lowercase)


def _senses(conn: sqlite3.Connection, word: sqlite3.Row) -> dict[str, sqlite3.Row]:
    """The word's senses in the UBS dictionary, lettered in its order. Matched by number or by headword:
    it lists the uses of εἶπον under λέγω."""
    rows = conn.execute(
        "SELECT * FROM word_senses WHERE work_id=? AND (letters=? OR numbers LIKE ?) ORDER BY sense_id",
        ("ubs-greek" if word["word_id"][0] == "G" else "ubs-hebrew", phrase_lib.letters(word["lemma"]),
         f"%|{_plain_number(word['word_id'])}|%"))
    alphabet = (a + b for a in ("", *string.ascii_lowercase) for b in string.ascii_lowercase)
    return dict(zip(alphabet, rows))


def _senses_at(conn: sqlite3.Connection, place: tuple[str, int, int], senses: dict[str, sqlite3.Row]) -> list[str]:
    here = {r[0] for r in conn.execute("SELECT sense_id FROM sense_uses WHERE book=? AND chapter=? AND verse=?", place)}
    return [letter for letter, sense in senses.items() if sense["sense_id"] in here]


def _ours(conn: sqlite3.Connection, word_id: str) -> sqlite3.Row | None:
    """The word in this project's own dictionary. The open edition people can download had none up to 0.22.0."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='entries'").fetchone():
        return None
    return conn.execute("SELECT meaning, meaning_from, reason FROM entries WHERE word_id=?", (word_id,)).fetchone()


def _summary(conn: sqlite3.Connection, word: sqlite3.Row, places: list[tuple[str, int, int]],
             senses_here: list[sqlite3.Row], asked_for: bool) -> dict[str, object]:
    word_id, testament = word["word_id"], word["work_id"]
    entry = conn.execute("SELECT headword, transliteration, gloss, title FROM dictionary JOIN works USING (work_id) "
                         "WHERE word_id=? AND gloss IS NOT NULL", (word_id,)).fetchone()
    ours = _ours(conn, word_id)
    by_book = dict(conn.execute("SELECT book, COUNT(*) FROM word_ids WHERE word_id=? AND work_id=? GROUP BY 1",
                                (word_id, testament)))
    total = sum(by_book.values())
    summary: dict[str, object] = {
        "at": [f"{book} {chapter}:{verse}" for book, chapter, verse in places],
        "word": word["surface_form"], "word_id": word_id,
        "headword": entry["headword"] if entry else word["lemma"],
        "transliteration": entry["transliteration"] if entry else None,
        **({"meaning": ours["meaning"], "meaning_from": dictionary_lookup.FROM[ours["meaning_from"]]} if ours else {}),
        **({"why_this_meaning": ours["reason"]} if ours and ours["reason"] and asked_for else {}),
        "dictionary_gloss": entry["gloss"] if entry else None,
        "dictionary_gloss_from": entry["title"] if entry else None,
        "english_here": _english_of(conn, places, word_id),
        "sense_here": {sense["glosses"] or sense["definition"]: sense["definition"] for sense in senses_here},
        "uses": total,
    }
    if total > _COMMON and not asked_for:
        return summary
    groups: Counter = Counter()
    for book, count in by_book.items():
        groups[_GROUP_OF[book]] += count
    summary["uses_in_this_book"] = by_book[word["book"]]
    summary["by_writer" if word_id[0] == "G" else "by_part"] = dict(groups.most_common())
    if total <= _RARE:
        summary["rare"] = [_english_reference(conn, testament, r) for r in _uses(conn, testament, word_id)]
    return summary | {"septuagint": _septuagint(conn, word_id, total)} | _filed(conn, word)


def _renderings(conn: sqlite3.Connection, word_id: str) -> dict[str, int]:
    """What the BSB has for the word throughout, without the small words its Hebrew carries joined on."""
    found: Counter = Counter()
    for (english,) in conn.execute("SELECT english FROM word_alignment WHERE work_id='berean-bib' AND strong=?",
                                   (_plain_number(word_id),)):
        found[_SMALL_WORDS.sub("", re.sub(r"\[[^\]]*\]", " ", english or "").lower().strip()).strip(" .,;:")] += 1
    found.pop("", None)
    return dict(found.most_common(15))


def _same_field(conn: sqlite3.Connection, senses_here: list[sqlite3.Row]) -> dict[str, dict[str, int]]:
    """Other words the dictionary puts in the field of meaning this word has here, with their verses."""
    fields = {}
    for sense in senses_here:
        fields[sense["field"]] = dict(conn.execute(
            "SELECT s.headword, COUNT(*) FROM word_senses s JOIN sense_uses u USING (sense_id) "
            "WHERE s.field_code=? AND s.work_id=? AND s.letters<>? GROUP BY s.headword ORDER BY 2 DESC LIMIT 10",
            (sense["field_code"], sense["work_id"], sense["letters"])).fetchall())
    return fields


def _article(entry: str, limit: int) -> dict[str, str]:
    """A dictionary article, cut at the end of a line where it is long; one on a preposition fills pages."""
    lines = entry.split("\n")
    room = limit * 100
    shown = [line for line, end in zip(lines, itertools.accumulate(map(len, lines))) if end <= room]
    if len(shown) == len(lines):
        return {"entry": entry}
    text = "\n".join(shown) if shown else lines[0][:room]
    return {"entry": text, "truncated": f"showing {len(text):,} of {len(entry):,} letters; raise limit for the rest"}


def _classical(conn: sqlite3.Connection, word_id: str, limit: int) -> dict[str, str] | None:
    row = conn.execute("SELECT w.title, d.entry FROM dictionary d JOIN works w USING (work_id) "
                       "WHERE d.work_id=? AND d.word_id=?", (CLASSICAL, word_id)).fetchone()
    if row is None:
        return None
    return {"dictionary": row["title"],
            "note": "How Greek writers used the word, from Homer on. This is its history; "
                    "the passage settles its sense there."} | _article(row["entry"], limit)


def _in_full(conn: sqlite3.Connection, word: sqlite3.Row, senses: dict[str, sqlite3.Row],
             senses_here: list[sqlite3.Row], limit: int) -> dict[str, object]:
    word_id, testament = word["word_id"], word["work_id"]
    plain = _plain_number(word_id)
    dictionaries = [dict(r) | _article(r["entry"], limit) for r in conn.execute(
        "SELECT w.title AS dictionary, d.headword, d.part_of_speech, d.entry FROM dictionary d "
        "JOIN works w USING (work_id) WHERE d.word_id IN (?, ?) AND d.work_id<>? AND d.entry IS NOT NULL "
        "ORDER BY d.work_id", (word_id, plain, CLASSICAL))]
    uses = _uses(conn, testament, word_id)
    listed: dict[str, list[str]] = {}
    for r in uses[:limit]:
        marks = ",".join(_senses_at(conn, (r["book"], r["chapter"], r["verse"]), senses))
        listed.setdefault(_GROUP_OF[r["book"]], []).append(
            f"{_english_reference(conn, testament, r)}{f' [{marks}]' if marks else ''} {r['surface_form']}"
            + (f" = {r['lxx_form']}" if r["lxx_form"] else "") + f" ({(r['gloss'] or '').replace('.', ' ')})")
    verses = dict(conn.execute(
        f"SELECT sense_id, COUNT(*) FROM sense_uses WHERE sense_id IN ({','.join('?' * len(senses))}) GROUP BY 1",
        [sense["sense_id"] for sense in senses.values()]))
    full: dict[str, object] = {
        "senses": {letter: {"word": sense["headword"], "verses": verses.get(sense["sense_id"], 0)}
                   | {k: sense[k] for k in _SENSE_FIELDS if sense[k]}
                   for letter, sense in senses.items()},
        "same_field_of_meaning": _same_field(conn, senses_here),
        "dictionaries": dictionaries, "bsb_has": _renderings(conn, word_id), "every_use": listed}
    if classical := _classical(conn, word_id, limit):
        full["classical_background"] = classical
    if plain != word_id:
        full["bsb_has_note"] = f"counted for {plain}, so it takes in any other word that shares the number"
    if len(uses) > limit:
        full["truncated"] = f"showing {limit} of {len(uses)} uses; raise limit for the rest"
    return full


def _is_wanted(wanted: str, word: sqlite3.Row, summary: dict) -> bool:
    if re.fullmatch(r"[GgHh]?\d+[a-z]?", wanted):
        return re.sub(r"[^\d]", "", wanted) == re.sub(r"[^\d]", "", word["word_id"])
    letters = phrase_lib.letters(wanted)
    if any(letters == phrase_lib.letters(form) for form in (word["surface_form"], word["lemma"], summary["headword"])):
        return True
    english = " ".join([word["gloss"] or "", summary.get("meaning") or "", summary["dictionary_gloss"] or "",
                        *(e for words in summary["english_here"].values() for e in words)])
    return f" {phrase_lib.words(wanted).strip()} " in phrase_lib.words(english.replace(".", " "))


@takes_book
def lookup_word_study(conn: sqlite3.Connection, book: str, chapter: int, verse: int, verse_end: int | None = None,
                      word: str | None = None, limit: int = 60) -> dict[str, object]:
    """Each noun, verb, adjective and adverb of a passage: its dictionary word, the sense the UBS
    dictionary lists the verse under, how often and by whom it is used, and its link through the
    Septuagint. Name one `word` for all its senses, its dictionary articles, every use marked with its
    sense, the other words in the same field of meaning and, for Greek, its classical background. A word
    used more than a thousand times has its total only, until it is asked for.

    `word` may be Greek or Hebrew, a Strong's number, or an English word from the BSB or ULT there.
    The reference is an English one; a Hebrew verse numbered otherwise is found and named.
    """
    found: dict[str, tuple[sqlite3.Row, dict]] = {}
    hebrew_numbers: list[str] = []
    greek = query._BOOK_ORDER[book] >= query._BOOK_ORDER["Matt"]
    for number in range(verse, (verse_end or verse) + 1):
        english = (book, chapter, number)
        place = english if greek else query._move(conn, *english, "english", "masoretic")
        if place is None:
            continue
        if place != english:
            hebrew_numbers.append(f"{place[0]} {place[1]}:{place[2]}")
        for row in conn.execute(
                "SELECT m.*, w.word_id FROM morphology m "
                "JOIN word_ids w USING (work_id, book, chapter, verse, word_position) "
                "WHERE m.work_id=? AND m.book=? AND m.chapter=? AND m.verse=? AND w.word_id IS NOT NULL "
                f"AND m.word_class IN ({','.join('?' * len(_SUBSTANCE))}) ORDER BY m.word_position",
                (GREEK if greek else HEBREW, *place, *_SUBSTANCE)):
            found.setdefault(row["word_id"], (row, {}))[1][english] = place
    words = []
    for word_id, (row, places) in found.items():
        if greek and _is_small(conn, word_id):  # καί, tagged an adverb where it means "also"
            continue
        senses = _senses(conn, row)
        here = dict.fromkeys(letter for place in places.values() for letter in _senses_at(conn, place, senses))
        senses_here = [senses[letter] for letter in here]
        summary = _summary(conn, row, list(places), senses_here, asked_for=False)
        if word is None:
            words.append(summary)
        elif _is_wanted(word, row, summary):
            words.append(_summary(conn, row, list(places), senses_here, asked_for=True)
                         | _in_full(conn, row, senses, senses_here, limit))
    result: dict[str, object] = {"reference": f"{book} {chapter}:{verse}" + (f"-{verse_end}" if verse_end else ""),
                                 "words": words}
    if hebrew_numbers:
        result["hebrew_reference"] = hebrew_numbers
    if word and not words:
        result["warning"] = (f"{word!r} is not a noun, verb, adjective or adverb of this passage; "
                             "ask without `word` for the list")
    return result
