"""A word's entry in this project's own dictionary: what the Dictionary page shows, for a lookup.

The meanings, reasons and roots are read from `entries` and `imagery` (master_dictionary.py). What was worked out from them, the
verses by their English, close words, the journey into Greek, is read from the files the page itself is served
(export_dictionary.py, close_words.py, export_popups.py), so the two cannot differ. app/src/connector/dictionary.js gives
the public connector the same entry under the same names.
"""
import functools
import json
import re
import sqlite3
import unicodedata
import urllib.error
from collections import defaultdict
from pathlib import Path

import numpy as np

import phrase as phrase_lib
import question_search
from study_notes_query import SourceUnavailable

ASSETS = Path(__file__).resolve().parents[2] / "docs" / "content" / "assets"
FROM = {"author": "this site, from its verses and the lexicons", "step": "STEPBible's lexicon; this site has not weighed it yet",
        "bdb": "Brown-Driver-Briggs; this site has not weighed it yet"}
# As close_words.PARTS has them.
PARTS = {"H": ["the Law", "the books of history", "the books of poetry", "the Prophets"],
         "G": ["the Gospels", "Acts", "Paul's letters", "the other letters", "Revelation"]}
RARE = 3
_SMALL = {"to", "be", "a", "an", "the"}


def _file(name: str) -> dict | list:
    path = ASSETS / name
    if path.parent.is_dir() and not path.exists():      # no word in that hundred has any
        return {}
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; export_popups.py, export_dictionary.py and meaning_search.py --export write it")
    return _read(path, path.stat().st_mtime_ns)


@functools.lru_cache(maxsize=64)
def _read(path: Path, written: int) -> dict | list:      # `written`, because a server left running outlives a rebuild
    return json.loads(path.read_text(encoding="utf-8"))


def _of(folder: str, number: str, word: str | None = None) -> dict:
    found = _file(f"{folder}/{number[0]}{int(number[1:]) // 100:02d}.json")
    return found.get(word or number) or found.get(number[1:]) or {}


def _at(place: list) -> str:
    return f"{place[0]} {place[1]}:{place[2]}"


def _word(number: str, form: str, meaning: str) -> str:
    return f"{form} ({number}) {meaning}"


def _times(n: int, what: str = "time") -> str:
    return f"{n} {what}{'s' * (n != 1)}"


def _sound(text: str) -> str:
    """"chesed", "ḥesed" and "hesed" are one search, as soundKey in app/src/utils/dictionary.js has it."""
    text = "".join(c for c in unicodedata.normalize("NFD", text or "") if not unicodedata.combining(c)).lower()
    text = re.sub("[^a-z]", "", text)
    for spelt, key in (("tz", "ts"), ("kh|ch|h", "h"), ("ph", "f"), ("[vw]", "v"), (r"(.)\1", r"\1")):
        text = re.sub(spelt, key, text)
    return text


def _find(conn: sqlite3.Connection, word: str) -> tuple[list[str], str]:
    """The Strong's numbers asked for, the best first, and the letter given with a number."""
    word = word.strip()
    if m := re.fullmatch(r"([HGhg])\s?0*(\d{1,4})([a-z]?)", word):
        return [f"{m[1].upper()}{m[2]}"], m[3]
    rows = conn.execute("SELECT number, headword, transliteration, meaning FROM entries ORDER BY uses DESC, word_id").fetchall()
    if re.search(r"[\u0370-\u03ff\u1f00-\u1fff\u0590-\u05ff]", word):
        same = [r for r in rows if phrase_lib.letters(r["headword"]) == phrase_lib.letters(word)]
        # Typed with its vowels or accents, it is one of the words these letters spell.
        exact = [r for r in same if phrase_lib.spelling(r["headword"]) == phrase_lib.spelling(word)]
        return list(dict.fromkeys(r["number"] for r in exact or same)), ""
    asked, heard, ranked = phrase_lib.words(word), _sound(word), defaultdict(list)
    plain = " ".join(w for w in asked.split() if w not in _SMALL) or asked.strip()
    for r in rows:
        first = " ".join(w for w in phrase_lib.words(re.split("[,;]", r["meaning"])[0]).split() if w not in _SMALL)
        if first == plain or (len(heard) > 2 and _sound(r["transliteration"]) == heard):
            ranked[0].append(r["number"])
        elif f" {plain} " in phrase_lib.words(r["meaning"]):
            ranked[1].append(r["number"])
    ranked[2] = [row[0] for row in _file("dictionary/index.json") if f" {plain} " in phrase_lib.words(row[7])]
    return list(dict.fromkeys(n for rank in range(3) for n in ranked[rank])), ""


def _verses(uses: dict[str, str], english: list[list], limit: int) -> dict[str, str]:
    """The verses under the English the BSB has in each: {"loyalty (13)": "Gen 21:23, ..."}."""
    under, times = defaultdict(dict), defaultdict(int)
    for book, line in uses.items():
        for chapter, verse, said in re.findall(r"(\d+):(\d+)([a-z-])", line):
            name = "put another way, or not translated" if said == "-" else english[ord(said) - 97][0]
            under[name][f"{book} {chapter}:{verse}"] = None
            times[name] += 1
    return {f"{name} ({times[name]})": ", ".join(list(under[name])[:limit]) + (f" and {len(under[name]) - limit} more verses" if len(under[name]) > limit else "")
            for name in sorted(under, key=lambda n: -times[n])}


def _one(number: str, rows: list[sqlite3.Row], evidence: dict, study: dict, near: dict, brief: dict[str, str], limit: int) -> dict:
    """One of the words a number covers: most numbers have only one."""
    lead, other = rows[0], "greek_for_it" if number[0] == "H" else "hebrew_behind_it"
    uses = sum(r["uses"] for r in rows)
    root = next((r for r in rows if r["root"]), None)
    found = {
        "word_id": ", ".join(r["word_id"] for r in rows), "headword": lead["headword"], "transliteration": lead["transliteration"],
        "meaning": lead["meaning"], "meaning_from": FROM[lead["meaning_from"]], "uses": uses, "septuagint_uses": lead["septuagint_uses"],
        "why_this_meaning": next((r["reason"] for r in rows if r["reason"]), None),
        "rare": f"{_times(uses, 'use')}, so there is little to learn it from" if 0 < uses <= RARE else None,
        "root": root and {"word_id": root["root"], "means": root["root_meaning"]},
        "lexicons_say": {who: says for who, says in evidence.get("d", [])},
        "what_stands_out": [re.sub(r"\{([HG]\d+) ([^{}]+)\}", r"\2 (\1)", line) for line in study.get("z", [])],
        "verses_by_english": _verses(study.get("u", {}), evidence.get("e", []), limit),
        "verb_forms": study.get("s"),
        other: {_word(*row[:3]): _times(row[3]) + (f"; {row[4]} in the New Testament" if len(row) > 4 else "") for row in evidence.get("x", [])},
        "quoted_in_the_new_testament": [f"{_at(new)} takes up {_at(old)}: {_word(*word)}" for old, new, *word in study.get("n", [])],
        "keeps_company_with": {_word(*row[:3]): f"{_times(row[3], 'verse')}, first {_at(row[4])}" for row in study.get("c", [])},
        "answered_in_poetry_by": {_word(*row[:3]): f"{_times(row[3], 'verse')}, first {_at(row[4])}" for row in study.get("a", [])},
        "who_does_it": {_word(*row[:3]): row[3] for row in study.get("by", [])},
        "done_to": {_word(*row[:3]): row[3] for row in study.get("to", [])},
        "what_is_done_with_it": {_word(*row[:3]): row[3] for row in study.get("had", [])},
        "what_it_does": {_word(*row[:3]): row[3] for row in study.get("does", [])},
        "others_with_the_same_english": {english: [_word(*row[:3]) for row in words] for english, words in study.get("w", [])},
        "related_words": [_word(*row) for row in evidence.get("f", [])],
        "most_at_home_in": PARTS[number[0]][near["p"]] if near.get("p", -1) >= 0 else None,
        "close_words": [{"word": brief[n], "verses_they_share": shared, **({"first": _at(at)} if at else {}),
                         "from": "the UBS dictionary" if listed else "nearness in meaning, by a language model",
                         **({"most_at_home_in": PARTS[number[0]][part]} if part >= 0 else {})}
                        for n, shared, at, listed, part in near.get("c", []) if n in brief],
        "opposites": [brief[n] for n in near.get("o", []) if n in brief],
    }
    return {k: v for k, v in found.items() if v}


def _named(conn: sqlite3.Connection, ids: list[str]) -> dict[str, str]:
    """Each id as the Dictionary page lists it, with its word and meaning."""
    found = {}
    for word in ids:
        number = re.match(r"[HG]\d+", word)[0]
        rows = conn.execute("SELECT * FROM entries WHERE number=? ORDER BY uses DESC, word_id", (number,)).fetchall()
        lead = next((r for r in rows if r["word_id"] == word), rows[0])
        found[word] = _word(word.rstrip("-"), lead["headword"], lead["meaning"])
    return found


def _entry(conn: sqlite3.Connection, number: str, letter: str, limit: int) -> dict:
    rows = {r["word_id"]: r for r in conn.execute("SELECT * FROM entries WHERE number=? ORDER BY uses DESC, word_id", (number,))}
    if letter and f"{number}{letter}" not in rows:
        raise ValueError(f"no word {number}{letter}; the number has {', '.join(rows)}")
    groups = _of("dictionary", number)
    card, studies = _of("popups/words", number), _of("dictionary/studies", number)
    words = []
    for letters, evidence in groups.items():
        own = [rows[w] for w in (number + (x if x != "-" else "") for x in letters) if w in rows]
        if own and (not letter or letter in letters):
            near = _of("close", number, number + ((letters.replace("-", "")[:1] or "-") if len(groups) > 1 else ""))
            words.append(_one(number, own, evidence, studies.get(letters, {}), near,
                              _named(conn, [c[0] for c in near.get("c", [])] + near.get("o", [])), limit))
    # A word with a number to itself, and a description written for several words at once, have it said of the number.
    whys = [w.get("why_this_meaning") for w in words if w.get("why_this_meaning")]
    shared = whys[0] if whys and (len(groups) == 1 or len(whys) > 1 and len(set(whys)) == 1) else None
    if shared:
        for w in words:
            w.pop("why_this_meaning", None)
    first = next(iter(rows.values()))
    found = {
        "strongs": number, "language": first["language"], "part_of_speech": first["part_of_speech"],
        "sharing": f"{len(words)} unlike words share this number. Say which one a verse has." if len(words) > 1 else None,
        "how_they_are_related": next((r["sharing"] for r in rows.values() if r["sharing"]), None), "why_this_meaning": shared,
        "still_open": card.get("d"),
        "senses": {name: where for name, where in card.get("s", [])},
        "words": words,
        "only_the_original_shows": [{"kind": r["kind"], "note": r["note"], "certainty": r["certainty"], "who_says": r["who_says"]}
                                    for r in conn.execute("SELECT * FROM imagery WHERE words LIKE ? OR words GLOB ?", (f"%|{number}|%", f"*|{number}[a-z]|*"))],
    }
    return {k: v for k, v in found.items() if v}


def lookup_dictionary(conn: sqlite3.Connection, word: str, limit: int = 30) -> dict:
    """A word's whole entry in this site's own dictionary, with no verse needed: its meaning and why, its senses, the words that
    share its number told apart, its verses under the English each has, its root and relations, the Greek or Hebrew
    that answers to it, where the New Testament quotes it, close words, opposites, and how sure the meaning is.

    `word` is a Strong's number (H8577, or H8577a for one of the words sharing it), Hebrew or Greek, how it sounds (chesed), or its
    English (widow). Several words found are listed in brief: ask again with the number. `limit` is the verses shown under each English.
    """
    numbers, letter = _find(conn, word)
    if not numbers:
        return {"warning": f"no word found for {word!r}; try another English word, its Strong's number, or bible_words_by_meaning"}
    if len(numbers) == 1:
        if not conn.execute("SELECT 1 FROM entries WHERE number=?", (numbers[0],)).fetchone():
            return {"warning": f"{numbers[0]} is not a word of the Hebrew Bible, the Greek New Testament or the Septuagint"}
        return _entry(conn, numbers[0], letter, limit)
    shown = numbers[:limit]
    said = defaultdict(list)
    for r in conn.execute(f"SELECT * FROM entries WHERE number IN ({','.join('?' * len(shown))}) ORDER BY uses DESC, word_id", shown):
        said[r["number"]].append(f"{r['headword']} ({r['transliteration']}) {r['meaning']}, {_times(r['uses'], 'use')}")
    return {"matches": {n: "; ".join(dict.fromkeys(said[n])) for n in shown if said[n]},
            "note": f"{len(numbers)} words found" + (f", {limit} shown" if len(numbers) > limit else "") + ". Ask again with a number for its whole entry."}


@functools.lru_cache(maxsize=1)
def _senses(written: int) -> tuple[dict, np.ndarray, np.ndarray]:
    index = json.loads((ASSETS / "ask" / "words.json").read_text(encoding="utf-8"))
    packed = np.fromfile(ASSETS / "ask" / "words.bin", dtype=np.uint8).reshape(len(index["senses"]), -1)
    return index, question_search.unpacked(packed), np.array([gain for *_, gain in index["senses"]])


def lookup_words_by_meaning(conn: sqlite3.Connection, meaning: str, language: str | None = None, limit: int = 10) -> dict:
    """Hebrew and Greek words for a meaning said in your own words ("someone who has lost their husband"), the nearest first.

    `language` is Hebrew or Greek, for one of them. A language model running on this machine judges the nearness, so each word is a lead:
    open it with bible_dictionary. On 40 test phrases a right word was among the first five for 28 and the first ten for 32.
    """
    meaning, initial = meaning.strip(), {"hebrew": "H", "h": "H", "greek": "G", "g": "G", "": ""}.get((language or "").strip().lower())
    if initial is None:
        raise ValueError(f"language is Hebrew or Greek, not {language!r}")
    if not 0 < len(meaning) <= question_search.SETTINGS["longestQuestion"]:
        raise ValueError(f"say the meaning in 1 to {question_search.SETTINGS['longestQuestion']} letters")
    index, vectors, gains = _senses((ASSETS / "ask" / "words.json").stat().st_mtime_ns)
    try:
        asked = np.array(question_search.vector(meaning))[:index["size"]]
    except (urllib.error.URLError, TimeoutError, KeyError) as e:
        raise SourceUnavailable(f"the language model is not answering ({e})",
                                f"Start LM Studio's server with {question_search.MODEL} loaded, or look the word up by plain English with bible_dictionary.") from e
    near = vectors @ (asked / np.linalg.norm(asked)) + gains
    found: dict[str, str] = {}
    for row in np.argsort(-near, kind="stable"):
        number, english, _ = index["senses"][row]
        if near[row] < index["nothingNear"] or len(found) == limit:
            break
        if number.startswith(initial):
            found.setdefault(number, english)
    words = []
    for number, english in found.items():
        rows = conn.execute("SELECT * FROM entries WHERE number=? ORDER BY uses DESC, word_id", (number.rstrip("-abcdefghijklmnopqrstuvwxyz"),)).fetchall()
        # One of the words that share a number: it and any other that means the same.
        own = next((r["meaning"] for r in rows if r["word_id"] == number), None)
        rows = [r for r in rows if own is None or r["meaning"] == own]
        says = "; ".join(dict.fromkeys(r["meaning"] for r in rows))
        words.append({"strongs": number, "headword": rows[0]["headword"], "transliteration": rows[0]["transliteration"], "meaning": says,
                      "uses": sum(r["uses"] for r in rows), **({"nearest_sense": english} if english and english != says else {})})
    if not words:
        return {"warning": "no word comes near that; try saying it another way, or a single English word with bible_dictionary"}
    return {"words": words, "note": "Found by a language model, the nearest first. Open a word with bible_dictionary before relying on it."}
