"""Works out which English verse every verse of every Bible text is, and stores it in verse_map.

Two witnesses, because neither is enough alone:

    STEP      Tyndale House's TVTMS table lists where the English, Hebrew, Latin and Greek
              traditions number a passage differently, with tests on a Bible's chapter lengths that
              say which tradition it follows. One verse too many in a chapter fails every test.
    wording   each text is compared with one whose English numbers are known: an English text with
              the BSB, a Hebrew one with UHB (Hebrew printed under English numbers), a Greek New
              Testament with the Textus Receptus. The Greek Old Testament has nothing in its own
              language to be compared with, so it is read through the Hebrew: which Greek stems keep
              company with which Hebrew lemmas is learned from the text itself.

STEP proposes places, the wording and the run of the passage choose between them (a verse usually
follows the verse before it). `evidence` records which witnesses agreed.

The English numbers are the BSB's. STEP's are the KJV's, which differ only at Philippians 1:16-17.
"""
from __future__ import annotations

import collections
import functools
import math
import re
import sqlite3
import unicodedata
from pathlib import Path

HUB = "berean-bsb"
TVTMS = Path(__file__).resolve().parents[1] / "open-data" / "stepbible-data" / "Versification"

_STEP_BOOKS = {
    "Exo": "Exod", "Deu": "Deut", "Jos": "Josh", "Jdg": "Judg", "Rut": "Ruth", "1Sa": "1Sam", "2Sa": "2Sam",
    "1Ki": "1Kgs", "2Ki": "2Kgs", "1Ch": "1Chr", "2Ch": "2Chr", "Ezr": "Ezra", "Est": "Esth", "Psa": "Ps",
    "Pro": "Prov", "Ecc": "Eccl", "Sng": "Song", "Ezk": "Ezek", "Jol": "Joel", "Amo": "Amos", "Oba": "Obad",
    "Jon": "Jonah", "Nam": "Nah", "Zep": "Zeph", "Zec": "Zech", "Mat": "Matt", "Mrk": "Mark", "Luk": "Luke",
    "Jhn": "John", "Act": "Acts", "1Co": "1Cor", "2Co": "2Cor", "Php": "Phil", "1Th": "1Thess", "2Th": "2Thess",
    "1Ti": "1Tim", "2Ti": "2Tim", "Tit": "Titus", "Phm": "Phlm", "1Pe": "1Pet", "2Pe": "2Pet", "1Jn": "1John",
    "2Jn": "2John", "3Jn": "3John", "S3Y": "PrAzar", "Lje": "EpJer", "Man": "PrMan", "1Es": "1Esd", "2Es": "2Esd",
    "1Ma": "1Macc", "2Ma": "2Macc", "4Ma": "4Macc", "Oda": "Odes", "Ade": "AddEsth", "Esg": "EsthGr", "Ps2": "Ps151"}
_REF = re.compile(r"^([1-4]?[A-Z][A-Za-z0-9]{1,2})\.(\d+):(\d+|Title)(?:!([a-z]*\d*))?$")
_KJV_TO_BSB = {("Phil", 1, 16): ("Phil", 1, 17), ("Phil", 1, 17): ("Phil", 1, 16)}

Ref = tuple[str, int, int]


def _ref(text: str) -> Ref | None:
    m = _REF.match(text.strip())
    return m and (_STEP_BOOKS.get(m[1], m[1]), int(m[2]), 0 if m[3] == "Title" else int(m[3]))


@functools.cache
def step_rows() -> tuple[tuple[Ref, Ref, tuple[str, ...]], ...]:
    """(verse as a tradition numbers it, the English verse it is, the tests that say so)."""
    lines = next(TVTMS.glob("TVTMS*.txt")).read_text(encoding="utf-8-sig").split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("#DataStart(Expanded)"))
    out = []
    for line in lines[start + 2:]:
        if line.startswith("#DataEnd(Expanded)"):
            break
        cells = [c.strip() for c in line.split("\t")]
        # a Concatenation row only sums up the part-by-part rows beneath it
        if len(cells) < 9 or cells[0].startswith("'") or cells[3].startswith("Concatenation"):
            continue
        source, english = _ref(cells[1]), _ref(cells[2])
        if source and english:
            out.append((source, _KJV_TO_BSB.get(english, english),
                        tuple(t.strip() for t in cells[8].split("&") if t.strip())))
    return tuple(out)


class _Tests:
    """STEP's questions about a Bible's shape: is there a verse 30, is it the last, is it longer than 29?"""

    def __init__(self, sizes: dict[Ref, int]):
        self.sizes = sizes
        self.last: dict[tuple, int] = collections.defaultdict(int)
        for book, chapter, verse in sizes:
            self.last[book, chapter] = max(self.last[book, chapter], verse)
        self.passes = functools.cache(self._passes)

    def _size(self, side: str) -> int:
        total = 0
        for term in side.split("+"):
            m = re.match(r"(.+?)(?:\*(\d+))?$", term.strip())
            ref = _ref(re.sub(r"(:\d+)\.\d+$", r"\1", m[1]))
            total += (self.sizes.get(ref, 0) if ref else 0) * int(m[2] or 1)
        return total

    def _passes(self, test: str) -> bool:
        if m := re.match(r"^(.+?)=(Exist|NotExist|Last)$", test):
            name, asked = m[1], m[2]
            if "TextBeforeV1" in name:
                ref = _ref(name.replace("TextBeforeV1", "1"))
                there = (*ref[:2], 0) in self.sizes
            elif part := re.search(r":\d+\.(\d+)$", name):  # no text here marks parts of a verse
                there = part[1] in "01" and _ref(re.sub(r"\.\d+$", "", name)) in self.sizes
            else:
                ref = _ref(name)
                if asked == "Last":
                    return bool(ref) and self.last.get(ref[:2]) == ref[2]
                there = ref in self.sizes
            return there == (asked == "Exist")
        m = re.match(r"^([^<>]+)([<>])([^<>]+)$", test)
        if not m:
            raise ValueError(f"a test TVTMS did not use before: {test!r}")
        left, right = self._size(m[1]), self._size(m[3])
        return left < right if m[2] == "<" else left > right


# ---------------------------------------------------------------------------
# Wording
# ---------------------------------------------------------------------------

def _bare(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def english_words(text: str) -> frozenset[str]:
    return frozenset(w[:5] for w in re.findall(r"[a-z]{3,}", text.lower()))


def hebrew_words(text: str) -> frozenset[str]:
    # runs of letters, because the texts mark prefixes and suffixes in different ways
    letters = re.sub(r"[^\u05d0-\u05ea]", "", unicodedata.normalize("NFD", text))
    return frozenset(letters[i:i + 4] for i in range(max(1, len(letters) - 3))) if letters else frozenset()


def greek_words(text: str) -> frozenset[str]:
    return frozenset(w[:5] for w in re.findall(r"[α-ω]{3,}", _bare(text).replace("ς", "σ")))


class SameLanguage:
    """How alike two verses are, 0 to 1, a rare word counting for more than a common one."""
    holds_both = .5  # the share of a missing English verse that must be in its neighbour
    turns_about = .45  # how much better two neighbours must read the other way round
    two_languages = False
    disputed: frozenset[Ref] = frozenset()  # verses the oldest manuscripts lack, which a text may simply leave out

    def __init__(self, hub: dict[Ref, frozenset[str]], disputed: frozenset[Ref] = frozenset()):
        self.hub = hub
        self.disputed = disputed
        seen = collections.Counter(w for words in hub.values() for w in words)
        self.weights = {w: math.log((len(hub) + 1) / (1 + n)) + .01 for w, n in seen.items()}
        self.unseen = math.log(len(hub) + 1) + .01
        self.total = {ref: self._sum(words) for ref, words in hub.items()}
        self.index = collections.defaultdict(list)
        for ref, words in hub.items():
            for w in words:
                if seen[w] < 400:
                    self.index[ref[0], w].append(ref)

    def weight(self, word: str) -> float:
        return self.weights.get(word, self.unseen)

    def _sum(self, words) -> float:
        # fsum: a set is read in a different order each run, and plain addition would differ with it
        return math.fsum(self.weights.get(w, self.unseen) for w in words)

    def likeness(self, words: frozenset[str], ref: Ref) -> float:
        shared = words & self.hub.get(ref, frozenset())
        return self._sum(shared) / math.sqrt(self._sum(words) * self.total[ref]) if shared else 0.0

    def held(self, words: frozenset[str], ref: Ref) -> float:
        """How much of the English verse is in these words -- for a verse that holds two."""
        return self._sum(words & self.hub[ref]) / self.total[ref] if self.hub.get(ref) else 0.0

    def goes_on_to(self, words: frozenset[str], holds: list[Ref], ref: Ref) -> bool:
        """Has this verse room for another after what it holds, and some of that other's own words?"""
        held = frozenset().union(*(self.hub.get(h, frozenset()) for h in holds))
        own = self.hub[ref] - held
        # a verse that already holds three goes on repeating common words, so its length says less
        room = len(words) >= 1.25 * len(held) or len(holds) > 2
        return bool(own) and room and len(words & own) >= .2 * len(own)

    def nearest(self, words: frozenset[str], book: str, how_many: int = 3) -> list[Ref]:
        score = collections.Counter()
        for w in sorted(words):
            for ref in self.index.get((book, w), ()):
                score[ref] += self.weight(w)
        return sorted(score, key=lambda ref: (-score[ref], ref))[:how_many]


class GreekToHebrew(SameLanguage):
    """The same question asked across two languages, from a first guess at which verses match."""
    holds_both = .8  # common words bridge two languages easily: Brenton has no 1 Samuel 17:31
    turns_about = .6
    two_languages = True

    def __init__(self, hebrew: dict[Ref, frozenset[str]], pairs: list[tuple[frozenset[str], Ref]]):
        self.hub = hebrew
        greek, lemmas, together = collections.Counter(), collections.Counter(), collections.Counter()
        for words, ref in pairs:
            there = hebrew.get(ref)
            if there:
                greek.update(words)
                lemmas.update(there)
                together.update((g, h) for g in words for h in there)
        ratios = sorted(len(words) / len(hebrew[ref]) for words, ref in pairs if hebrew.get(ref))
        self.usual_length = ratios[len(ratios) // 2]
        self.partner: dict[str, dict[str, float]] = collections.defaultdict(dict)
        for (g, h), n in together.items():
            bond = 2 * n / (greek[g] + lemmas[h])
            if n >= 2 and bond > .15:
                self.partner[h][g] = bond
        self.weights = {h: math.log((len(hebrew) + 1) / (1 + n)) + .01 for h, n in lemmas.items()}
        self.unseen = math.log(len(hebrew) + 1) + .01
        self.total = {ref: self._sum(words) for ref, words in hebrew.items()}
        self.index = collections.defaultdict(list)
        by_greek = collections.defaultdict(list)
        for h, partners in self.partner.items():
            for g, bond in partners.items():
                if lemmas[h] < 200:
                    by_greek[g].append((h, bond))
        self.by_greek = by_greek
        for ref, words in hebrew.items():
            for h in words:
                self.index[ref[0], h].append(ref)

    def _matched(self, words, ref) -> float:
        return math.fsum(self.weight(h) * max((b for g, b in self.partner[h].items() if g in words), default=0)
                         for h in self.hub.get(ref, ()) if h in self.partner)

    def likeness(self, words, ref) -> float:
        there = self.total.get(ref)
        if not there:
            return 0.0
        # "The LORD spoke to Moses" is inside a great many longer verses, so lengths must agree too
        length = len(words) / len(self.hub[ref]) / self.usual_length
        fair = min(1.0, 1.4 * min(length, 1 / length)) if words else 0.0
        return min(1.0, 1.8 * fair * self._matched(words, ref) / there)

    def held(self, words, ref) -> float:
        return min(1.0, 1.8 * self._matched(words, ref) / self.total[ref]) if self.total.get(ref) else 0.0

    def nearest(self, words, book, how_many=3) -> list[Ref]:
        score = collections.Counter()
        for g in sorted(words):
            for h, bond in sorted(self.by_greek.get(g, ())):
                for ref in self.index.get((book, h), ()):
                    score[ref] += bond * self.weight(h)
        return sorted(score, key=lambda ref: (-score[ref], ref))[:how_many]


# ---------------------------------------------------------------------------
# Placing a text's verses
# ---------------------------------------------------------------------------

# In units of likeness. A verse goes on from the last unless the wording says otherwise by more than _JUMP.
_JUMP, _REPEAT, _STEP_PASSED, _STEP_LISTED, _SAME_NUMBER, _NOWHERE, _REVIEWED = .30, .16, .14, .04, .06, .13, .40


# Greek passages settled by reading, where STEP follows another edition's order. (chapter, first and
# last verse, English chapter, what to add to the verse); None has no counterpart.
# Jeremiah: the Septuagint sets the oracles against the nations mid-book. Each chapter names its
# nation, and names survive translation: 15 of 16, 37 of 38, 40 of 41, 3 of 3 and 27 of 27 place names
# agree verse by verse, and Hebrews 8:9-11 ties Greek 38:32-34 to English 31:32-34.
# Malachi closes on Moses in the Greek, so Elijah (4:5-6) comes before 4:4.
# Greek Jeremiah 30 holds Edom, Ammon, Kedar and Damascus, each headed with its name; STEP numbers them
# as Rahlfs does, Edom at the end of chapter 29. Brenton's Proverbs 24:35 is the leech's daughters.
# 3 Kingdoms 20 is Naboth's vineyard and 21 the Aramean war, the English order the other way round.
_REVIEWED_GREEK = {
    "Jer": [(25, 1, 13, 25, 0), (25, 14, 19, 49, 20), (25, 20, 20, None, 0), (26, 1, 99, 46, 0), (27, 1, 99, 50, 0),
            (28, 1, 99, 51, 0), (29, 1, 7, 47, 0),
            (30, 1, 16, 49, 6), (30, 17, 21, 49, -16), (30, 23, 28, 49, 5), (30, 29, 33, 49, -6), (31, 1, 99, 48, 0), (32, 15, 38, 25, 0),
            *[(n, 1, 99, n - 7, 0) for n in range(33, 51)],
            (38, 35, 35, 31, 2), (38, 36, 37, 31, -1),  # "if the heaven be raised" comes first of the three
            (51, 1, 30, 44, 0), (51, 31, 35, 45, -30)],
    # the Greek census counts Gad after Benjamin, in the same words as every other tribe
    "Num": [(1, 24, 35, 1, 2), (1, 36, 37, 1, -12)],
    "Mal": [(3, 22, 23, 4, -17), (3, 24, 24, 4, -20)],
    # the lemma file goes on counting where Brenton goes back to 25: its 32-36 are 25-29, verse for verse
    "Prov": [(24, 35, 53, 30, -20), (24, 54, 62, 31, -53), *[(n, 1, 99, n - 7, 0) for n in range(32, 37)]],
    "1Kgs": [(20, 1, 99, 21, 0), (21, 1, 99, 20, 0)],
}


# The tabernacle chapters, read verse by verse in both languages on 2026-12-29. The Greek retells the
# making in fewer words and lists the finished pieces in its own order (ark, altar, lampstand, table,
# garments, hangings, skins, pegs), so one verse often holds parts of two. The two copies number
# chapter 39 one apart. An empty list is a verse English lacks: what was made of the gold left over.
_READ_IN_EXODUS = {
    "ebible-grcbrent": {
        (38, 9): [(37, 10), (37, 11)], (38, 18): [(36, 34), (36, 36)],
        (39, 8): [(38, 30)], (39, 10): [(38, 30)], (39, 11): [(39, 32)], (39, 12): [], (39, 13): [(39, 1)],
        (39, 14): [(39, 33)], (39, 15): [(39, 39)], (39, 16): [(39, 37), (39, 38)], (39, 17): [(39, 37)],
        (39, 18): [(39, 36)], (39, 19): [(39, 41)], (39, 20): [(39, 38), (39, 40)], (39, 21): [(39, 34), (39, 40)],
    },
    "lxx-lemmas": {
        (37, 1): [(36, 8)], (38, 9): [(37, 10), (37, 11)], (38, 18): [(36, 34), (36, 36)],
        (39, 7): [(38, 30)], (39, 9): [(38, 30)], (39, 10): [(39, 32)], (39, 11): [], (39, 12): [(39, 1)],
        (39, 13): [(39, 33)], (39, 14): [(39, 35)], (39, 15): [(39, 38), (39, 39)], (39, 16): [(39, 37)],
        (39, 17): [(39, 36)], (39, 18): [(39, 41)], (39, 19): [(39, 38), (39, 40)], (39, 20): [(39, 34)],
        (39, 21): [(39, 40)],
    },
}


# English Bibles where one verse joins several, or neighbours change places, and the wording alone did not
# settle it. Read beside the King James on 2026-12-29.
_READ_IN_ENGLISH = {
    "scrollmapper-Geneva1599": {
        ("Job", 39, 30): [(39, 27), (39, 28), (39, 29), (39, 30), (40, 1), (40, 2), (40, 3), (40, 4), (40, 5)],
        ("Ps", 72, 19): [(72, 19), (72, 20)], ("Prov", 8, 33): [(8, 33), (8, 34)], ("Prov", 8, 34): [(8, 35)],
        ("Eccl", 7, 27): [(7, 25)], ("Eccl", 7, 29): [(7, 27), (7, 28), (7, 29)],
        ("2John", 1, 11): [(1, 11), (1, 12)],
    },
    "scrollmapper-DRC": {("2Thess", 2, 10): [(2, 10), (2, 11)]},
    "scrollmapper-Tyndale": {("Rev", 21, 26): [(21, 27)]},  # it has no 21:26
    **{f"scrollmapper-{oeb}": {
        ("Ps", 110, 1): [(110, v) for v in range(1, 8)], ("Ps", 111, 1): [(111, v) for v in range(1, 8)],
        ("1Cor", 1, 1): [(1, 2)], ("1Cor", 1, 2): [(1, 1)],  # the sender after the church, as a letter opens now
    } for oeb in ("OEB", "OEBcth")},
}


def reviewed_greek(refs) -> dict[Ref, Ref | None]:
    out = {}
    for book, chapter, verse in refs:
        for ch, first, last, to_chapter, add in _REVIEWED_GREEK.get(book, ()):
            if ch == chapter and first <= verse <= last:
                out[book, chapter, verse] = to_chapter and (book, to_chapter, verse + add)
    return out


def place(verses: dict[Ref, frozenset[str]], sizes: dict[Ref, int], alike: SameLanguage,
          reviewed: dict[Ref, Ref | None] | None = None) -> dict[Ref, tuple[list[Ref], str]]:
    """Every verse of a text -> the English verses it holds (none: it has no counterpart), and why."""
    reviewed = {ref: e for ref, e in (reviewed or {}).items() if e is None or e in alike.hub}
    tests = _Tests(sizes)
    passed, listed, outside = collections.defaultdict(list), collections.defaultdict(list), {}
    for source, english, asked in step_rows():
        if source in verses:
            holds = all(map(tests.passes, asked))
            (passed if holds else listed)[source].append(english)
            if holds and english[0] != source[0]:  # Daniel 13 is Susanna
                outside[source] = english
    for ref, english in reviewed.items():
        passed[ref] = [english] if english else []
        listed[ref] = []
        if english is None:
            outside[ref] = None

    following = {}
    order = sorted(alike.hub)
    for a, b in zip(order, order[1:]):
        if a[0] == b[0]:
            following[a] = b

    by_book = collections.defaultdict(list)
    for ref in sorted(verses):
        by_book[ref[0]].append(ref)
    placed: dict[Ref, tuple[list[Ref], str]] = {}
    for book, refs in by_book.items():
        if not any(h[0] == book for h in alike.hub):
            continue
        # every verse already reads as the English verse of its own number
        if all(alike.likeness(verses[ref], ref) >= .4 for ref in refs):
            placed.update({ref: ([ref], "wording") for ref in refs})
            _second_halves(book, placed, verses, alike, passed, following)
            continue
        settled = _best_path([r for r in refs if r not in outside], verses, alike, passed, listed, following, reviewed)
        settled.update({ref: None for ref in refs if ref in outside})
        _bring_strays_home(refs, settled, alike, passed, listed, following)
        _keep_own_number(settled, verses, alike, passed, listed)
        _turn_about(refs, settled, verses, alike, passed, following)
        _leave_what_is_held(settled, verses, alike, passed, listed)
        _fill_what_is_left([r for r in refs if r not in outside], settled, verses, alike, passed, listed, following)
        for ref, english in settled.items():
            placed[ref] = ([english] if english else [], _evidence(english, verses[ref], alike, passed[ref], listed[ref]))
        _second_halves(book, placed, verses, alike, passed, following)
    _titles(placed, passed, listed)
    for ref, english in outside.items():
        if english and ref in placed and not placed[ref][0]:
            placed[ref] = ([english], "step")
    return placed


def _best_path(refs, verses, alike, passed, listed, following, reviewed) -> dict[Ref, Ref | None]:
    paths: dict[Ref | None, tuple[float, tuple]] = {None: (0.0, ())}
    for ref in refs:
        words = verses[ref]
        options = {*passed[ref], *listed[ref], ref}
        here = alike.likeness(words, ref)
        if here < .55:
            # far from home, a chance likeness is likelier than a move STEP never heard of
            options.update(o for o in alike.nearest(words, ref[0])
                           if abs(o[1] - ref[1]) <= 1 or alike.likeness(words, o) >= .6)
        options.update(n for p in paths if p and (n := following.get(p)))
        options.update(p for p in paths if p)
        options = {o for o in options if o in alike.hub and o[0] == ref[0]}
        if len(options) > 24:
            options = set(sorted(options, key=lambda o: (-alike.likeness(words, o), o))[:20]) | (options & {ref, *passed[ref]})
        nowhere = max(s for s, _ in paths.values())
        into = {}
        for option in sorted(options):
            emission = (alike.likeness(words, option) + _STEP_PASSED * (option in passed[ref])
                        + _STEP_LISTED * (option in listed[ref]) + _SAME_NUMBER * (option == ref)
                        + _REVIEWED * (reviewed.get(ref) == option))
            # the Greek commandments run 14, 15, 13: STEP's word makes a jump cheap
            jump = _JUMP * .2 if option in passed[ref] else _JUMP
            best = max(((s - (0 if p and following.get(p) == option else _REPEAT if p == option else
                              jump * .5 if p is None else jump), trail) for p, (s, trail) in paths.items()),
                       key=lambda x: x[0])
            into[option] = (best[0] + emission, (best[1], option))
        best = max(paths.values(), key=lambda x: x[0])
        into[None] = (nowhere + _NOWHERE - _JUMP * .25, (best[1], None))
        top = max(s for s, _ in into.values())
        paths = {o: v for o, v in into.items() if v[0] > top - 2.0}
    trail, out = max(paths.values(), key=lambda x: x[0])[1], {}
    for ref in reversed(refs):
        trail, option = trail
        out[ref] = option
    return out


def _turn_about(refs, settled, verses, alike, passed, following) -> None:
    """Neighbours that changed places: the King James has Philippians 1:16 and 1:17 the other way about,
    and the Majority Text Matthew 23:13 and 23:14, which STEP does not mention."""
    for a, b in zip(refs, refs[1:]):
        x, y = settled[a], settled[b]
        if {x, y} <= {a, b} and following.get(a) == b:
            x, y = a, b
        elif not x or following.get(x) != y:
            continue
        gains = (alike.likeness(verses[a], y) - alike.likeness(verses[a], x),
                 alike.likeness(verses[b], x) - alike.likeness(verses[b], y))
        reads = min(alike.likeness(verses[a], y), alike.likeness(verses[b], x)) >= .25
        enough = .2 if y in passed[a] and x in passed[b] else alike.turns_about
        if reads and min(gains) > 0 and sum(gains) > enough:
            settled[a], settled[b] = y, x


def _leave_what_is_held(settled, verses, alike, passed, listed) -> None:
    """A verse that shares an English verse with a better match elsewhere, and that STEP does not send
    there, has no place: the Latin sets the Greek additions to Esther after it, as chapters 11 to 16."""
    holders = collections.defaultdict(list)
    for ref, english in sorted(settled.items()):
        if english:
            holders[english].append(ref)
    for english, refs in holders.items():
        best = max(refs, key=lambda r: (r == english, english in passed[r] or english in listed[r],
                                        alike.likeness(verses[r], english)))
        for ref in refs:
            beside = ref[1] == best[1] and abs(ref[2] - best[2]) <= 2
            if ref != best and not beside and english not in passed[ref] and english not in listed[ref]:
                settled[ref] = None


def _bring_strays_home(refs, settled, alike, passed, listed, following) -> None:
    """A verse far from its own number, that STEP does not send there and that no run of verses goes with,
    is a chance likeness. It takes the place its neighbours leave for it, or STEP's, or its own number."""
    run = {}
    for here, there in zip(refs, refs[1:]):
        if settled[here] and following.get(settled[here]) == settled[there]:
            run.setdefault(here, [here])
            run[here].append(there)
            run[there] = run[here]

    def strays(ref) -> bool:
        english = settled[ref]
        near = english and english[1] == ref[1] and abs(english[2] - ref[2]) <= 6
        return bool(english) and not (near or english in passed[ref] or english in listed[ref]
                                      or len(run.get(ref, ())) >= 4)

    before = {b: a for a, b in following.items()}
    lost = [ref for ref in refs if strays(ref)]
    for ref in lost:
        settled[ref] = None
    for _ in range(2):
        for i, ref in enumerate(refs):
            if ref not in lost or settled[ref]:
                continue
            taken = set(settled.values())
            gaps = [following.get(settled[refs[i - 1]]) if i else None,
                    before.get(settled[refs[i + 1]]) if i + 1 < len(refs) else None]
            own = [ref] if ref in alike.hub else []
            settled[ref] = next((o for o in (*passed[ref], *gaps, *own) if o in alike.hub and o not in taken), None)


def _keep_own_number(settled, verses, alike, passed, listed) -> None:
    """A verse moved only by the run of the passage, or onto a verse another one already holds, goes back
    to its own number when nothing else has it: "Behold, the day" is in Ezekiel 7:6 and 7:10. So does a
    lone Greek verse whose neighbours stayed: the Greek lacks Jeremiah 2:1, and 2:2 must not take its place."""
    reached = collections.Counter(settled.values())
    order = sorted(settled)
    around = {ref: (order[i - 1:i] + order[i + 1:i + 2]) for i, ref in enumerate(order)}
    for ref, english in sorted(settled.items()):
        if english == ref or ref not in alike.hub or reached[ref]:
            continue
        doubled = english and reached[english] > 1 and alike.likeness(verses[ref], ref) >= .25
        slid = (alike.two_languages and english not in passed[ref] and english not in listed[ref]
                and all(settled[n] == n for n in around[ref]))
        if doubled or slid or _evidence(english, verses[ref], alike, passed[ref], listed[ref]) == "sequence":
            reached[english] -= 1
            reached[ref] += 1
            settled[ref] = ref


def _fill_what_is_left(refs, settled, verses, alike, passed, listed, following) -> None:
    """A verse left with no place takes the one STEP names, if no other verse holds it and either the
    wording or the verses on each side agree."""
    before = {b: a for a, b in following.items()}
    reached = set(settled.values())
    for i, ref in enumerate(refs):
        if settled[ref]:
            continue
        gaps = {following.get(settled[refs[i - 1]]) if i else None,
                before.get(settled[refs[i + 1]]) if i + 1 < len(refs) else None}
        named = [e for e in (*passed[ref], *listed[ref]) if e in alike.hub and e not in reached
                 and (e in gaps or alike.likeness(verses[ref], e) >= .25)]
        if named:
            settled[ref] = max(named, key=lambda e: (alike.likeness(verses[ref], e), e))
            reached.add(settled[ref])


def _evidence(english, words, alike, passed, listed) -> str:
    reads = english is not None and alike.likeness(words, english) >= .25
    step = english in passed or english in listed
    return "step+wording" if step and reads else "wording" if reads else "step" if step else "sequence"


def _second_halves(book, placed, verses, alike, passed, following) -> None:
    """An English verse nothing reached may be the end of the verse before it or the start of the next:
    English Isaiah 64:1 is the second half of Hebrew 63:19, and Hebrew Deuteronomy 5:17 holds four."""
    holder = collections.defaultdict(list)
    for ref, (english_verses, _) in placed.items():
        if ref[0] == book:
            for e in english_verses:
                holder[e].append(ref)
    before = {b: a for a, b in following.items() if a[0] == book}
    unreached = sorted(e for e in alike.hub if e[0] == book and e not in holder)
    for english in [*unreached, *reversed(unreached)]:
        if english in holder:
            continue
        neighbours = [*holder.get(before.get(english), ()), *holder.get(following.get(english), ())]
        said = [ref for ref in neighbours if english in passed[ref]]
        # the BSB's Mark 11:25 has most of the words of 11:26, which it leaves out
        scored = [(alike.held(verses[ref], english), ref) for ref in neighbours if english not in alike.disputed]
        if said or (scored and max(scored)[0] >= alike.holds_both):
            ref = said[0] if said else max(scored)[1]
            placed[ref] = (sorted([*placed[ref][0], english]), placed[ref][1])
            holder[english].append(ref)
    if alike.two_languages:
        return
    unreached = [e for e in unreached if e not in alike.disputed]
    # An edition with fewer verses joins two, and in another translation's words: Douay Isaiah 46:12
    # goes on to the end of English 46:13. A joined verse is longer than what it already holds.
    for english in [*unreached, *reversed(unreached)]:
        if english in holder:
            continue
        for ref in [*holder.get(before.get(english), ()), *holder.get(following.get(english), ())]:
            if alike.goes_on_to(verses[ref], placed[ref][0], english):
                placed[ref] = (sorted([*placed[ref][0], english]), placed[ref][1])
                holder[english].append(ref)
                break


def _titles(placed, passed, listed) -> None:
    """A psalm title counted as a verse is the English title, written as verse 0. English Bibles print
    it inside verse 1, so by wording alone Hebrew Psalm 51:1-3 all read as English 51:1."""
    holders = collections.Counter(e for ref, (es, _) in placed.items() if ref[0] == "Ps" for e in es)
    for ref in sorted(r for r in placed if r[0] == "Ps"):
        english_verses, why = placed[ref]
        # a title goes with the psalm that follows it: 54 and 55 open with the same words
        psalm = next((e[1] for v in range(ref[2] + 1, ref[2] + 4) for e in placed.get((*ref[:2], v), ((), ""))[0]
                      if e[2] > 0), None)
        title = next((t for t in (*passed[ref], *listed[ref]) if t[0] == "Ps" and t[1:] == (psalm, 0)), None)
        shared = holders[(*title[:2], 1)] > 1 if title else False
        anothers = english_verses and english_verses[0][2] == 0 and english_verses[0] != title
        if title and ref[2] <= 2 and (not english_verses or anothers
                                      or (english_verses == [(*title[:2], 1)] and shared)):
            if english_verses:
                holders[english_verses[0]] -= 1
            placed[ref] = ([title], why)


# ---------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------

# Lemma files print two forms of some books side by side.
TWO_FORMS = {"DanOG": "Dan", "JoshA": "Josh", "JoshB": "Josh", "JudgA": "Judg", "JudgB": "Judg"}
HEBREW, GREEK, LATIN = "morphhb-wlc", "ebible-grcbrent", "scrollmapper-DRC"
_CONTENT_CLASSES = ("noun", "verb", "adj", "num", "adv", "ij", "x")


def _texts(conn, work: str) -> dict[Ref, str]:
    return {(b, c, v): t for b, c, v, t in conn.execute(
        "SELECT book, chapter, verse, text FROM verses WHERE work_id=? AND length(trim(text)) > 0", (work,))}


def _lemma_texts(conn, work: str) -> dict[Ref, str]:
    out = collections.defaultdict(list)
    for b, c, v, lemma in conn.execute("SELECT book, chapter, verse, lemma FROM morphology WHERE work_id=? "
                                       "AND lemma IS NOT NULL ORDER BY book, chapter, verse, word_position", (work,)):
        out[b, c, v].append(lemma)
    return {ref: " ".join(words) for ref, words in out.items()}


def _sizes(texts: dict[Ref, str]) -> dict[Ref, int]:
    return {ref: len(re.findall(r"\w+", t)) for ref, t in texts.items()}


def _place_same_language(conn, work: str, words, hub: dict[Ref, str]):
    texts = _texts(conn, work)
    disputed = frozenset() if words is hebrew_words else frozenset(hub.keys() - _texts(conn, HUB).keys())
    placed = place({ref: words(t) for ref, t in texts.items()}, _sizes(texts),
                   SameLanguage({ref: words(t) for ref, t in hub.items()}, disputed))
    for ref, english in _READ_IN_ENGLISH.get(work, {}).items():
        placed[ref] = ([(ref[0], *e) for e in english], "read")
    return placed


def _place_greek_old_testament(conn, work: str, hebrew_places) -> dict:
    lemmas = collections.defaultdict(set)
    marks = ",".join("?" * len(_CONTENT_CLASSES))
    for b, c, v, lemma in conn.execute(
            "SELECT book, chapter, verse, lemma FROM morphology WHERE work_id='macula-hebrew-wlc' AND lemma IS NOT NULL "
            f"AND coalesce(word_class, 'x') IN ({marks})", _CONTENT_CLASSES):
        for english in hebrew_places.get((b, c, v), ([], ""))[0]:
            lemmas[english].add(lemma)
    hebrew = {ref: frozenset(words) for ref, words in lemmas.items()}
    everything = _texts(conn, work) or _lemma_texts(conn, work)
    out, learned = {}, None
    # each form of a two-form book is a text of its own
    for forms in ({b for b, _, _ in everything} - set(TWO_FORMS), {"DanOG", "JoshB", "JudgB"}, {"JoshA", "JudgA"}):
        named = {(TWO_FORMS.get(r[0], r[0]), *r[1:]): r[0] for r in everything if r[0] in forms}
        if not named:
            continue
        texts = {ref: everything[(own, *ref[1:])] for ref, own in named.items()}
        words, sizes = {ref: greek_words(t) for ref, t in texts.items()}, _sizes(texts)
        if forms & set(TWO_FORMS):
            placed = place(words, sizes, learned)  # too few chapters to learn a vocabulary from
        else:
            tests, guess = _Tests(sizes), {}
            for source, english, asked in step_rows():
                if source in words and english in hebrew and source not in guess and all(map(tests.passes, asked)):
                    guess[source] = english
            reviewed = reviewed_greek(words)
            pairs = [(w, reviewed.get(ref) or guess.get(ref, ref)) for ref, w in words.items()]
            for _ in range(2):  # the second time from a vocabulary the first one straightened out
                learned = GreekToHebrew(hebrew, pairs)
                placed = place(words, sizes, learned, reviewed)
                pairs = [(words[ref], e) for ref, (es, _) in placed.items() for e in es]
        out.update({(named[ref], *ref[1:]): found for ref, found in placed.items()})
    for ref, english in _READ_IN_EXODUS.get(work, {}).items():
        out["Exod", *ref] = ([("Exod", *e) for e in english], "read")
    return out


def _place_work(job) -> tuple[str, dict]:
    db, work, kind, hebrew_places = job
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    if kind == "eng":
        hub = _texts(conn, HUB)
        hub.update({ref: t for ref, t in _texts(conn, "scrollmapper-KJV").items() if ref not in hub})
        return work, _place_same_language(conn, work, english_words, hub)
    if kind == "heb":
        return work, _place_same_language(conn, work, hebrew_words, _texts(conn, "uw-uhb"))
    if kind == "grc-nt":
        hub = _texts(conn, "scrollmapper-TR")
        hub.update({new: hub[old] for old, new in _KJV_TO_BSB.items()})
        return work, _place_same_language(conn, work, greek_words, hub)
    return work, _place_greek_old_testament(conn, work, hebrew_places)


def _rows(work: str, placed: dict, english_verses: set[Ref]) -> list[tuple]:
    rows, reached, books = [], set(), {TWO_FORMS.get(b, b) for b, _, _ in placed}
    for ref, (english, why) in placed.items():
        reached.update(english)
        if english == [(TWO_FORMS.get(ref[0], ref[0]), *ref[1:])] and ref[0] not in TWO_FORMS:
            continue
        for e in english or [(None, None, None)]:
            rows.append((work, *ref, *e, why))
    # English verses this text lacks, so that asking for one is answered rather than guessed
    rows += [(work, None, None, None, *e, "absent") for e in sorted(english_verses - reached) if e[0] in books]
    return rows


def number_works(conn: sqlite3.Connection, db_path) -> None:
    """Fill verse_map, and say of every work which numbering it uses (works.numbered_as) and which
    tradition that is nearest (works.versification)."""
    from concurrent.futures import ProcessPoolExecutor
    import os

    language = dict(conn.execute("SELECT work_id, language FROM works"))
    with_text = {w for (w,) in conn.execute("SELECT DISTINCT work_id FROM verses")}
    covers = collections.defaultdict(set)
    for w, book in conn.execute("SELECT DISTINCT work_id, book FROM verses"):
        covers[w].add(book)
    kinds = {}
    for w in with_text:
        if w.startswith(("dss-", "targum-")) or w == "uw-uhb":  # fragments, translations, and the yardstick
            continue
        if language[w] in ("eng", "en"):
            kinds[w] = "eng"
        elif language[w] in ("heb", "hbo") and "Gen" in covers[w]:
            kinds[w] = "heb"
        elif language[w] == "grc" and covers[w] & {"Gen", "Matt"}:
            kinds[w] = "grc-nt" if "Matt" in covers[w] else "grc-ot"
    kinds["lxx-lemmas"] = "grc-ot"

    db = str(db_path)
    hebrew = _place_work((db, HEBREW, "heb", None))[1]
    placed = {HEBREW: hebrew}
    jobs = [(db, w, k, hebrew if k == "grc-ot" else None) for w, k in sorted(kinds.items(), key=lambda x: x[1] != "grc-ot")
            if w != HEBREW]
    with ProcessPoolExecutor(max_workers=max(1, min(6, (os.cpu_count() or 2) - 2))) as pool:
        placed.update(pool.map(_place_work, jobs))

    english_verses = {tuple(r) for r in conn.execute("SELECT book, chapter, verse FROM verses WHERE work_id=? AND verse > 0",
                                                     ("scrollmapper-KJV",))}
    conn.execute("DELETE FROM verse_map")
    numbered_as: dict[str, str | None] = {}
    seen: dict[frozenset, str] = {}
    for work in sorted(placed, key=lambda w: (w not in (HEBREW, GREEK, LATIN, HUB, "sblgnt"), w)):
        rows = _rows(work, placed[work], english_verses)
        same = seen.setdefault(frozenset(r[1:7] for r in rows), work)
        numbered_as[work] = (same if rows else None)
        if rows and same == work:
            conn.executemany("INSERT INTO verse_map VALUES (?,?,?,?,?,?,?,?)", rows)

    traditions = {"masoretic": placed[HEBREW], "lxx": placed[GREEK], "latin": placed[LATIN]}

    def nearest(work: str) -> str:
        moved = {ref: es for ref, (es, _) in placed[work].items()}
        agree = {"english": sum(es == [ref] for ref, es in moved.items())}
        for name, other in traditions.items():
            agree[name] = sum(ref in other and other[ref][0] == es for ref, es in moved.items())
        return max(agree, key=agree.get)

    for work in language:
        if work in placed:
            scheme, numbering = nearest(work), numbered_as[work]
        else:
            scheme, numbering = _by_kinship(work)
        conn.execute("UPDATE works SET versification=?, numbered_as=? WHERE work_id=?", (scheme, numbering, work))
    conn.commit()
    counts = dict(conn.execute("SELECT versification, COUNT(*) FROM works GROUP BY versification"))
    print(f"verse_map: {conn.execute('SELECT COUNT(*) FROM verse_map').fetchone()[0]} rows; {counts}")


def _by_kinship(work: str) -> tuple[str, str | None]:
    """A work with nothing to compare is numbered as the text it was made from."""
    # the scrolls' editors and Sefaria's Targums give the Hebrew Bible's own references
    if work.startswith(("dss-", "targum-")) or work == "macula-hebrew-wlc":
        return "masoretic", HEBREW
    if work == "macula-greek-sblgnt":
        return "english", "sblgnt"
    if work == "swete-lxx":  # only the Psalms of Solomon, the Odes and Psalm 151
        return "lxx", GREEK
    return "english", None
