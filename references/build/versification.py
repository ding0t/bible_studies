"""Moves a reference from one Bible text's numbering to another's.

(book, chapter, verse) is not a universal address. Hebrew Joel 3:1 is English Joel 2:28, the verse Acts 2
quotes; Greek Psalm 22 is English Psalm 23, and so is the Douay-Rheims's, which numbers as the Latin does.
Reading one text under another's number returns the wrong verse and raises no error.

Every lookup moves references through move(), and nothing else holds a rule about numbering. It reads
verse_map, which verse_numbering.py fills at build time from STEPBible's table and the texts' own wording.

A side of a move is a work_id, or the name of a tradition, which stands for one text of it.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from book_map import NUM_TO_OSIS

SCHEMES = ("masoretic", "lxx", "latin", "english")

# The text whose numbers stand for a tradition when no work is named. English is the common ground
# the table is written in, so it needs none.
STANDS_FOR = {"english": None, "masoretic": "morphhb-wlc", "lxx": "ebible-grcbrent", "latin": "scrollmapper-DRC"}

Ref = tuple[str, int, int]
_PRINTED = frozenset(NUM_TO_OSIS.values())


@dataclass(frozen=True)
class Move:
    """Where a verse is found. `places` holds every verse that carries part of it, the main one first."""
    places: tuple[Ref, ...]
    title: str | None = None        # 'Ps 51': the verse is that psalm's title, which English does not number
    outside: Ref | None = None      # its English place in a book Protestant Bibles do not print (Song of the Three)
    evidence: str | None = None     # what verse_map rests on, when the number changed

    @property
    def ref(self) -> Ref | None:
        return self.places[0] if self.places else None

    @property
    def printed(self) -> Ref | None:
        """Where an English Bible prints it: a psalm's title stands at the head of verse 1."""
        return self.ref or ((self.title.split()[0], int(self.title.split()[1]), 1) if self.title else None)


def ref_text(ref: Ref) -> str:
    return f"{ref[0]} {ref[1]}:{ref[2]}"


def places_text(places) -> str:
    """'Num 25:19 + 26:1', the book given once."""
    first, *rest = sorted(places, key=lambda p: p[1:])
    return " + ".join([ref_text(first), *(f"{c}:{v}" if b == first[0] else ref_text((b, c, v)) for b, c, v in rest)])


def numbering(conn: sqlite3.Connection, side: str) -> str | None:
    """The work whose verse_map rows place this one's verses; None when it has the usual English numbers."""
    if side in STANDS_FOR:
        return STANDS_FOR[side]
    row = conn.execute("SELECT numbered_as FROM works WHERE work_id=?", (side,)).fetchone()
    if row is None:
        raise ValueError(f"unknown numbering {side!r}; it is a work_id or one of {', '.join(SCHEMES)}")
    return row[0]


def scheme_of(conn: sqlite3.Connection, work_id: str) -> str:
    """The tradition a work's numbering is nearest to."""
    row = conn.execute("SELECT versification FROM works WHERE work_id=?", (work_id,)).fetchone()
    return row[0] if row else "english"


def _in_english(conn, table: str | None, ref: Ref) -> tuple[list[Ref], str | None]:
    if table is None:
        return [ref], None
    rows = conn.execute("SELECT english_book, english_chapter, english_verse, evidence FROM verse_map "
                        "WHERE work_id=? AND book=? AND chapter=? AND verse=? ORDER BY 2, 3", (table, *ref)).fetchall()
    if not rows:
        return [ref], None
    return [tuple(r)[:3] for r in rows if r[0]], rows[0][3]


def _from_english(conn, table: str | None, ref: Ref) -> tuple[list[Ref], str | None]:
    if table is None:
        return [ref], None
    rows = conn.execute("SELECT book, chapter, verse, evidence FROM verse_map WHERE work_id=? AND english_book=? "
                        "AND english_chapter=? AND english_verse=? ORDER BY 2, 3", (table, *ref)).fetchall()
    found = [tuple(r)[:3] for r in rows if r[0]]
    renumbered = conn.execute("SELECT 1 FROM verse_map WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                              (table, *ref)).fetchone()
    if not rows:
        return ([], None) if renumbered or ref[2] == 0 else ([ref], None)
    # part may stand under another number and the rest under its own: English Numbers 26:1
    if found and not renumbered and ref[2] > 0 and has(conn, table, ref):
        found.append(ref)
    return found, rows[0][3]


def title_of(conn: sqlite3.Connection, psalm: int, to: str) -> list[Ref]:
    """The verses `to` gives a psalm's title, where it numbers it apart from the psalm."""
    return _from_english(conn, numbering(conn, to), ("Ps", psalm, 0))[0]


def has(conn, table: str, ref: Ref) -> bool:
    return any(conn.execute(f"SELECT 1 FROM {kind} WHERE work_id=? AND book=? AND chapter=? AND verse=? LIMIT 1",
                            (table, *ref)).fetchone() for kind in ("verses", "morphology"))


def move(conn: sqlite3.Connection, book: str, chapter: int, verse: int, from_: str, to: str) -> Move:
    """One verse, as `to` numbers it. No places means `to` has no verse that answers to it."""
    ref = (book, chapter, verse)
    source, target = numbering(conn, from_), numbering(conn, to)
    if source == target:
        return Move((ref,))
    english, why = _in_english(conn, source, ref)
    title = next((f"{b} {c}" for b, c, v in english if b == "Ps" and v == 0), None)
    places: list[Ref] = []
    outside = None
    for e in english:
        there, reason = _from_english(conn, target, e)
        why = why or reason
        if e[2] == 0 and source and len(there) > 1:
            # a title in two verses here and in two there: first to first, second to second
            siblings, _ = _from_english(conn, source, e)
            if len(siblings) == len(there):
                there = [there[siblings.index(ref)]]
        if e[0] != book and e[0] not in _PRINTED and not (target and has(conn, target, there[0] if there else e)):
            outside = outside or e
            continue
        places += [p for p in there if p not in places and p[2] > 0]
    places.sort(key=lambda p: (p != ref, p[1:]))
    return Move(tuple(places), title, outside, why)


def hebrew_in_english(conn: sqlite3.Connection) -> dict[tuple, tuple]:
    """(book, chapter, verse) in the Hebrew numbering -> the English verse, where they differ. A psalm's title is
    verse 0 in English and is read with verse 1."""
    return {(r["book"], r["chapter"], r["verse"]): (r["english_book"], r["english_chapter"], max(r["english_verse"], 1))
            for r in conn.execute("SELECT * FROM verse_map WHERE work_id='morphhb-wlc' AND book IS NOT NULL"
                                  " AND english_verse IS NOT NULL ORDER BY rowid DESC")}
