"""The one place a book name or a passage reference is read.

Every database here keys on OSIS codes (Matt, 1Cor, Ps), and people and agents write "Matthew",
"MAT", "1 Corinthians" and "Rom 8:28-30". Seven modules each had their own table for that, so the
same name worked in one tool, raised in a second and returned a silent nothing in a third: in the
month to 2026-12-28, 302 of 4,092 batched lookups failed on a book name, and 23 more came back
empty as though the word or verse were not there.

    resolve_book("1 Corinthians")  -> "1Cor"      any name or code, or UnknownBook with a suggestion
    parse_reference("Rom 8:28-30") -> Reference("Rom", 8, 28, None, 30)
    @takes_book                    -> a lookup whose `book` argument accepts any of them
"""
from __future__ import annotations

import difflib
import functools
import inspect
import re
import unicodedata
from typing import NamedTuple

import book_map

SINGLE_CHAPTER_BOOKS = {"Obad", "Phlm", "2John", "3John", "Jude"}

# Short forms the ingested sources do not use but people do. A form that two books share is left
# out ("Hb", "Ez", "Ph"), so it gets an error naming the candidates rather than a guess.
_OTHER_ABBREVIATIONS = {
    "Gen": "ge gn", "Exod": "ex", "Lev": "lv", "Num": "nm numb", "Deut": "dt", "Josh": "jsh",
    "Judg": "jdgs", "Ruth": "rth", "1Sam": "1sm", "2Sam": "2sm", "1Kgs": "1kin 1kg",
    "2Kgs": "2kin 2kg", "1Chr": "1chron", "2Chr": "2chron", "Ps": "pss pslm", "Prov": "prv pr",
    "Eccl": "eccles qoh qoheleth", "Song": "sos canticles cant", "Isa": "is", "Jer": "jr",
    "Ezek": "ezk", "Dan": "dn", "Hos": "ho", "Joel": "jl", "Amos": "am", "Obad": "ob",
    "Jonah": "jnh", "Mic": "mi", "Nah": "na", "Zeph": "zp", "Hag": "hg", "Zech": "zc", "Mal": "ml",
    "Matt": "mt", "Mark": "mk mr", "Luke": "lk", "John": "jn", "Acts": "ac actsoftheapostles",
    "Rom": "rm ro", "Gal": "ga", "Phil": "philip", "Phlm": "philem", "1Tim": "1tm", "2Tim": "2tm",
    "Jas": "jm", "1Pet": "1pt", "2Pet": "2pt", "1John": "1jo", "2John": "2jo", "3John": "3jo",
    "Rev": "rv re apocalypse",
    # USFM's deuterocanon, which BibleOrgSys spells its own way
    "1Macc": "1ma", "2Macc": "2ma", "3Macc": "3ma", "4Macc": "4ma", "1Esd": "1es", "2Esd": "2es 2esdras",
    "EpJer": "lje", "PsSol": "pss.sol pssol",
}
_ORDINAL = re.compile(r"^(?:(iii|3rd|third)|(ii|2nd|second)|(i|1st|first)|(iv|4th|fourth))[\s._-]+")


class UnknownBook(ValueError):
    """The name is not a book this corpus holds."""


class Reference(NamedTuple):
    book: str
    chapter: int
    verse: int | None = None
    end_chapter: int | None = None
    verse_end: int | None = None


def _key(name: str) -> str:
    text = unicodedata.normalize("NFKC", str(name)).strip().lower()
    ordinal = _ORDINAL.match(text)
    if ordinal:
        text = str((3, 2, 1, 4)[ordinal.lastindex - 1]) + text[ordinal.end():]
    return re.sub(r"[\s._-]+", "", text)


def _build() -> dict[str, str]:
    table: dict[str, str] = {}

    def add(name: str, code: str) -> None:
        if table.setdefault(_key(name), code) != code:
            raise ValueError(f"{name!r} names both {table[_key(name)]} and {code}")

    osis = book_map.NUM_TO_OSIS
    for code in (*osis.values(), *book_map.DEUTEROCANON_OSIS, *book_map.LXX_WITNESS_BOOKS):
        add(code, code)
    for name, num in book_map.REFERENCE_NAME_TO_NUM.items():
        add(name, osis[num])
    for names in (book_map.MACULA_USFM_TO_OSIS, book_map.STEP_ABBREV_TO_OSIS,
                  book_map.CSB_NAME_TO_OSIS, book_map.TYNDALE_ABBREV_TO_OSIS,
                  book_map.SCROLLMAPPER_NAME_TO_OSIS, book_map.DEUTEROCANON_NAME_TO_OSIS,
                  book_map.DEUTEROCANON_BOS_TO_OSIS):
        for name, code in names.items():
            add(name, code)
    for bos, usfm in book_map.BOS_CODE_TO_USFM.items():
        add(bos, book_map.MACULA_USFM_TO_OSIS[usfm])
    for code, forms in _OTHER_ABBREVIATIONS.items():
        for form in forms.split():
            add(form, code)
    return table


_BOOKS = _build()
_NAMES = {code: book_map.NUM_TO_SLUG[num].replace("-", " ").title().replace(" Of ", " of ")
          for num, code in book_map.NUM_TO_OSIS.items()}
_OSIS_TO_NUM = {code: num for num, code in book_map.NUM_TO_OSIS.items()}


def find_book(name: str | None) -> str | None:
    """The OSIS code for a book given any way, or None."""
    return _BOOKS.get(_key(name)) if name else None


def book_number(name: str) -> int | None:
    """1 (Genesis) to 66 (Revelation), or None for a name that is not one of the 66."""
    return _OSIS_TO_NUM.get(find_book(name) or "")


def resolve_book(name: str) -> str:
    """The OSIS code for a book given any way, or UnknownBook saying what was probably meant."""
    code = find_book(name)
    if code:
        return code
    close = difflib.get_close_matches(_key(name), _BOOKS, n=4, cutoff=0.7)
    codes = list(dict.fromkeys(_BOOKS[c] for c in close))[:2]
    hint = " or ".join(f"{_NAMES.get(c, c)} ({c})" for c in codes)
    raise UnknownBook(f"{name!r} is not a book name or code."
                      + (f" Did you mean {hint}?" if hint else "")
                      + " Names, OSIS and USFM codes all work: Matthew, Matt, MAT, 1 Corinthians, 1Cor.")


_REFERENCE = re.compile(r"^(?P<book>(?:[1-4]\s*)?[^\W\d][^\d]*?)[\s.]*(?P<rest>\d.*)?$")
_N = r"(\d+)[a-c]?"
_SPAN = re.compile(rf"^(\d+)(?:(?:\s*[:.]\s*|\s+){_N}(?:(?:\s*-\s*|\s+)(?:(\d+)\s*[:.]\s*)?{_N})?)?$")
_CHAPTERS = re.compile(r"^(\d+)\s*-\s*(\d+)$")


def parse_reference(text: str) -> Reference:
    """'Rom 8:28-30', 'Romans 8 28 30', 'Gen 1:1-2:3', 'Psalm 23', 'Jude 3', 'Ps.23.1'.

    One passage at a time. In a one-chapter book a bare number is a verse, as the site's pop-up
    reads it: 'Jude 3' is verse 3. Raises ValueError when it cannot be read; never guesses.
    """
    cleaned = re.sub(r"[\u2010-\u2015]", "-", str(text)).strip()
    match = _REFERENCE.match(cleaned)
    if not match:
        raise ValueError(f"cannot read {text!r} as a reference; write it like 'Rom 8:28-30'")
    book = resolve_book(match["book"].strip(" ."))
    rest = (match["rest"] or "").strip()
    if not rest:
        raise ValueError(f"{text!r} names a book but no chapter; write it like '{book} 1:1'")
    chapters = _CHAPTERS.match(rest)
    if chapters:
        first, last = int(chapters[1]), int(chapters[2])
        if book in SINGLE_CHAPTER_BOOKS:
            return Reference(book, 1, first, None, last)
        return Reference(book, first, None, last, None)
    span = _SPAN.match(rest)
    if not span:
        raise ValueError(f"cannot read {text!r}: give one passage at a time, like '{book} 8:28-30'")
    chapter, verse, end_chapter, verse_end = (int(g) if g else None for g in span.groups())
    if verse is None and book in SINGLE_CHAPTER_BOOKS and chapter != 1:
        return Reference(book, 1, chapter)
    return Reference(book, chapter, verse, end_chapter if end_chapter != chapter else None, verse_end)


def takes_book(lookup):
    """Let a lookup's `book` argument be any name or code; the function sees the OSIS code.

    On the library function itself, so a script calling it directly gets the same answer as the
    MCP server, a batch and the command line.
    """
    position = list(inspect.signature(lookup).parameters).index("book")

    @functools.wraps(lookup)
    def resolved(*args, **kwargs):
        if kwargs.get("book"):
            kwargs["book"] = resolve_book(kwargs["book"])
        elif len(args) > position and args[position]:
            args = (*args[:position], resolve_book(args[position]), *args[position + 1:])
        return lookup(*args, **kwargs)

    return resolved


def split_reference(argv: list[str], verse_end_flag: str | None = None) -> list[str]:
    """Command-line words with a quoted reference spread out: ["Rom 8:28-30"] -> Rom 8 28 30.

    A shell passes "Rom 8:28" (or an unsplit "Rom 8 28" out of a loop) as one word, which argparse
    read as a book with no chapter. `verse_end_flag` is for commands that take the end of a range as
    an option.
    """
    out: list[str] = []
    for word in argv:
        if word.startswith("-") or not re.search(r"\D[\s.:]*\d", word) or not re.search(r"[\s:]", word):
            out.append(word)
            continue
        try:
            ref = parse_reference(word)
        except ValueError:
            out.append(word)
            continue
        out += [ref.book, str(ref.chapter)]
        if ref.verse is not None:
            out.append(str(ref.verse))
        if ref.verse_end is not None:
            out += [verse_end_flag, str(ref.verse_end)] if verse_end_flag else [str(ref.verse_end)]
        if ref.end_chapter is not None:
            out += ["--end-chapter", str(ref.end_chapter)]
    return out
