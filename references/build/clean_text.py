"""Takes out of a verse what is not its wording: codes, numbers and notes an upstream copy left in.

The build runs clean_verses() once every text is loaded, so each work is cleaned in one place and anyone who
rebuilds gets the same result. Only marks go, never a word of the text. A rule names its work, because one
edition's litter is another's wording: Tyndale prints numbers as ".xxiii." and Etheridge's Targum prints the
Aramaic word in braces.

leftovers() is the same knowledge asked the other way round; tests/test_clean_text.py runs it on every verse.
"""
from __future__ import annotations

import re
import sqlite3

_NHEB = [(r"^4I saw", "I saw")]
_GREEK_TAGS = [(r"\{[A-Z0-9-]+\}|\(\d+:\d+\)|(?<!\S)(?:v )?\d+(?!\S)", " ")]  # Strong's numbers, another edition's verse numbers
_PARAGRAPH_SIGN = [("¶", " ")]
_DELITZSCH = [(r"\]\d+-\d+\[", " "),  # a verse range, reversed
              (r"\[ \([\w ]+ \d+:\d+\)([^\]]*)\]", r"\1")]  # "[ (III John 1:15) ... ]", where the count runs over
# Haweis prints where each letter was written after its last verse, as the King James does
_SUBSCRIPTION = (r"(?:(?:The (?:first|second) epistle|This epistle|Written to|To the Galatians, written|"
                 r"Unto the Philippians, written).*|THE END\.)$")

RULES: dict[str, list[tuple[str, str]]] = {
    "scrollmapper-YLT": [(r"</?F[Ii]>", "")],  # italics, for words Young supplied
    "scrollmapper-Haweis": [(r"\\p$", ""), (_SUBSCRIPTION, ""), (r"^Wherefore 1 beseech", "Wherefore I beseech")],
    "scrollmapper-Anderson": [(r"DENARIUS\.―.*$", "")],  # the book's table of coins
    "scrollmapper-TR": _GREEK_TAGS,
    "scrollmapper-Byz": [*_GREEK_TAGS, (r"&gt;|:(?=OMIT|END)|(?<=OMIT):", "")],
    "scrollmapper-WLC": [(r"(?: \d+)+$", ""), (r"^1 ", "")],  # the book's letter and verse totals
    "scrollmapper-HebModern": [*_DELITZSCH, (r"#THE UNBOUND BIBLE.*$", "")],
    "ebible-heb": _DELITZSCH,
    "scrollmapper-LEB": [(r"<note.*?(?:</note>|$)", ""), (r"^.*?</note>", ""), (r"&lt;/?\w+&gt;", "")],
    "scrollmapper-MKJV": [(r"[{}]", ""), (r"/(?=Book)", "")],
    "scrollmapper-RNKJV": [(r"\{[^}]*\}", ""),  # the King James margin, in Joshua only
                           (r'face="Times New Roman"&gt;', ""), ("_atnement", "atonement"),
                           ("^_nd they", "And they"), ("^_Nw it", "Now it")],
    "scrollmapper-DRC": [(r" _$", "")],
    "scrollmapper-Jubilee2000": [(r"<<|<>|>>", " ")],  # around a psalm's title, or where there is none
    "scrollmapper-AKJV": _PARAGRAPH_SIGN,
    "scrollmapper-KJVPCE": _PARAGRAPH_SIGN,
    "scrollmapper-StatResGNT": _PARAGRAPH_SIGN,
    **{f"scrollmapper-{w}": _NHEB for w in ("NHEB", "NHEBJE", "NHEBME")},
    "ebible-grcbrent": [("¥", " ")],  # around Sirach's title
    "targum-writings-en": [(r"(?i)^(?:ה\.\s+)?(?:chapter\s*\d*\s+(?:line|targum)?\s*)?\d+\.?\s+", "")],  # Ecclesiastes 9-12
    "targum-fragment-en": [(r"\b0(?= (?:Lord|Joseph)\b)", "O")],
    "targum-pseudo-jonathan-en": [(r"(?<=thirty)_(?=seven)", "-"), (r"<<$|_+", " ")],
}

# Each skip has its reason. A pattern is what may stay in that work.
KEEPS: dict[str, tuple[str, str]] = {
    "sblgnt": (r"(?<=[⸀⸁⸂])\d", "it numbers its apparatus signs where a verse has several"),
    "scrollmapper-LITV": (r"\d", "it prints the reference of each verse the New Testament quotes"),
    "berean-bsb": (r"\d", "it prints large numbers in figures"),
    "berean-msb": (r"\d", "it prints large numbers in figures"),
    "uw-ult": (r"\d", "it prints large numbers in figures"),
    "scrollmapper-LEB": (r"\d", "it prints large numbers in figures"),
    "scrollmapper-ACV": (r"666", "Revelation 13:18"),
    "scrollmapper-BBE": (r"^[.*]+$", "it prints these where the Hebrew was thought too damaged to translate"),
    "scrollmapper-Rotherham": (r"666|=", "Revelation 13:18, and the meanings it gives for names"),
    "scrollmapper-CPDV": (r"12 \(5 \+ 7\)", "the translator's own note, at Acts 20:7"),
    "scrollmapper-SP": (r"^[. ]+$", "its dots stand for words that cannot be read"),
    "scrollmapper-MapM": (r"^—$", "Joshua 21:36-37, which its Hebrew manuscripts lack"),
    "scrollmapper-Byz": (r"\b(?:OMIT|OR|END)\b", "see COLLATED"),
    "targum-writings-en": (r"\d|/", "the translator's notes and alternate renderings run on from the verse"),
    "targum-pseudo-jonathan-en": (r"[{}<>\d*]", "Etheridge's own notes and Aramaic words"),
    "targum-jonathan-en": (r"\*", "the translator's own note marks"),
    "targum-fragment-en": (r"\}", "one brace Etheridge's printer left open"),
    "targum-fragment": (r"\^", "marks where the fragments' editor joined two manuscripts"),
}

# Robinson and Pierpont's file mixes its comparison with other editions into the wording, "μενει OMIT μενει".
# Which words are the text cannot be told from the file, so nothing is cut and the reader is warned.
COLLATED = "scrollmapper-Byz"
_COLLATED_NOTE = ("This copy prints its comparison with other editions inside the verse: OMIT and OR introduce "
                  "what another edition lacks or reads. Check the wording in the MSB or the Textus Receptus.")

_LITTER = re.compile(r"[<>{}\\¥#_=^¶�]|&\w+;|\d|(?<=[^\W\d_])\*|/|\b(?:OMIT|OR|END)\b(?=.*[α-ω])")
_SPACED = re.compile(r"(?<![.—–-])\s+([,;:?!]|\.(?!\s?\.))")
_ENGLISH = ("en", "eng")


def clean(work_id: str, language: str, text: str) -> str:
    for pattern, new in RULES.get(work_id, ()):
        text = re.sub(pattern, new, text)
    if language in _ENGLISH and work_id != "scrollmapper-Tyndale":  # who prints ".xxiii." and "goo ?"
        text = _SPACED.sub(r"\1", text)
    if language in _ENGLISH or work_id in RULES:
        text = re.sub(r"\s+", " ", text).strip()
    return text


def leftovers(work_id: str, language: str, text: str) -> list[str]:
    """What in this verse is neither wording nor something the edition is known to print."""
    found = [m[0] for m in _SPACED.finditer(text)] if language in _ENGLISH and work_id != "scrollmapper-Tyndale" else []
    if work_id in KEEPS:
        if not (text := re.sub(KEEPS[work_id][0], "", text)):
            return found
    if work_id == "morphhb-wlc":
        text = text.replace("/", "")  # Open Scriptures divides a word from its prefixes
    return found + [m[0] for m in _LITTER.finditer(text)] + (["no wording"] if _wordless(language, text) else [])


def _wordless(language: str, text: str) -> bool:
    """Nothing here to read: no letters, or an English work's verse with only Hebrew in it."""
    return not re.search(r"[A-Za-z]" if language in _ENGLISH else r"[^\W\d_]", text)


def _split_joined_byzantine(rows: dict[tuple[str, int, int], str]) -> dict[tuple[str, int, int], str]:
    """Verses that file prints inside the one before, with their own number in the text: "v 10" in John
    8:9, "(16:25)" in Romans 14:23, where the Byzantine manuscripts have the doxology."""
    split = {}
    for (book, chapter, verse), text in rows.items():
        at, pieces = (book, chapter, verse), re.split(r"(?<=\S) (?:v (\d+)|\((\d+):(\d+)\)) ", text)
        split[at] = pieces[0]
        for alone, c, v, words in zip(*(pieces[i::4] for i in (1, 2, 3, 4))):
            new = (book, int(c or chapter), int(alone or v))
            if new not in rows:  # one that has its own row is another edition's numbering
                at = new
            split[at] = f"{split.get(at, '')} {words}".strip()
    return split


def clean_verses(conn: sqlite3.Connection) -> None:
    changed = dropped = 0
    for work_id, language in conn.execute("SELECT work_id, language FROM works").fetchall():
        rows = {(b, c, v): t for b, c, v, t in
                conn.execute("SELECT book, chapter, verse, text FROM verses WHERE work_id=?", (work_id,))}
        new = _split_joined_byzantine(rows) if work_id == COLLATED else rows
        new = {ref: clean(work_id, language, text) for ref, text in new.items()}
        for ref, text in new.items():
            # Sefaria's English Targum of the Prophets has the Aramaic itself in three verses, and
            # Delitzsch's Hebrew New Testament leaves only a full stop where it joined two
            if _wordless(language, text) and leftovers(work_id, language, text):
                conn.execute("DELETE FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?", (work_id, *ref))
                dropped += 1
            elif ref not in rows:
                conn.execute("INSERT INTO verses (work_id, book, chapter, verse, text) VALUES (?,?,?,?,?)", (work_id, *ref, text))
            elif text != rows[ref]:
                conn.execute("UPDATE verses SET text=? WHERE work_id=? AND book=? AND chapter=? AND verse=?", (text, work_id, *ref))
                changed += 1
            if work_id == COLLATED and re.search(r"\b(?:OMIT|OR)\b", text):
                conn.execute("INSERT INTO notes (work_id, book, chapter, verse, note_type, text) VALUES (?,?,?,?,'editor',?)",
                             (work_id, *ref, _COLLATED_NOTE))
    conn.commit()
    print(f"cleaned {changed} verses, dropped {dropped} with no wording of their own")
