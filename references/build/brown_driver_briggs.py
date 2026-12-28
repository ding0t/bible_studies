"""Brown, Driver and Briggs' Hebrew lexicon (1906) in full, corrected and keyed to our Hebrew words.

The text is BibleAquifer's, given to the public domain (CC0), and so are the corrections: the Lamp Bible
project read the digital text against the printed page and lists each place they differ. Both are
downloaded at a fixed commit and checked against a recorded fingerprint, so every build reads the same
files.

Scanning also mistook Hebrew letters for others of the same shape (עולס for עולם). Those are corrected
here, and only where the lexicon itself cites the verse the right spelling stands in; see by_verse.
"""
import hashlib
import html
import json
import re
import urllib.request
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

from book_map import NUM_TO_OSIS

AQUIFER = {"BDBHebrewLexicon": "977f7445a39828f077a4b4d583a5328fbeb1fba1",
           "BDBAramaicLexicon": "ac639121a4d4a4762aedc5110eb905dc4f42e9a1"}
LAMP_COMMIT = "0919e86a715ce3823c85be81105f1fd2373388ca"
FINGERPRINT = "11cc37163d5a1548e9151537ded31e848d7ffa0e96898d5c8a6dfd9f75710398"
_FILES = 23
_RAW = "https://raw.githubusercontent.com"

# Letters a scan confuses. ד/ר and ו/י are left out: the manuscripts confuse them as well, and the
# lexicon prints such readings on purpose (Rodanim for Dodanim).
_ALIKE = [pair for a, b in ("סם", "כב", "הח", "הת", "חת", "וז", "נג", "עצ", "טמ", "ןז", "ןו", "ךד")
          for pair in ((a, b), (b, a))]
_LETTER = re.compile("[\u05d0-\u05ea]")
_HEBREW = re.compile(r'<span class="hebrew">(.*?)</span>|<cite>([^<]*)</cite>')
# Some book names, and "v:", stand outside the link they belong to.
_LINK = re.compile(r'(?:(?P<outside>(?:Ez|Ju|Lv|Ct|Hb|Is|Pr|Psalm|\b[12] (?:Ch|K|S)|\bOb:?))(?:</abbr>)?\s*|\bvv?:\s*)?<data class="bible-ref" '
                   r'data-start-ref="(?P<book>\d\d)(?P<chapter>\d{3})\d{3}"[^>]*>(?P<printed>.*?)</data>', re.S)
_NUMBERS = re.compile(r"(?:(\d+):\s*)?(\d+)([a-z]?(?:\s*[–-]\s*\d+)?)$")
_PREFIXES = re.compile("[והבכלמש]{0,3}")
_STEM = r"Qal|Niph|Pi|Pu|Hiph|Hoph|Hithp|Hithpa|Po|Pol|Pilp|Pe|Pa|Haph|Aph|Ithpe|Ithpa"
_SENSE = re.compile(rf"(?<!\()(?=<b>\s*(?:\d+\s*[.)]?(?:\s*[a-h]\.?)?|[a-h][.)]|[IVX]+\.|(?:{_STEM})\.?)\s*</b>)")

Verses = dict[tuple[str, int, int], set[str]]


def letters(text: str) -> str:
    return "".join(_LETTER.findall(html.unescape(text)))


def text_of(markup: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", "", markup, flags=re.S))).strip()


def download(folder: Path) -> tuple[list[list[dict]], list[dict]]:
    """The articles of each file, and the published corrections."""
    names = {f"{repo}-{n:03d}.json": f"{_RAW}/BibleAquifer/{repo}/{commit}/eng/json/{n:03d}.content.json"
             for repo, commit in AQUIFER.items() for n in range(_FILES)}
    names["corrections.json"] = (f"{_RAW}/mattsbennett/lamp-bdb-lexicon/{LAMP_COMMIT}"
                                 "/sources/bdb_aquifer/corrections.json")
    folder.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    for name, url in names.items():
        path = folder / name
        if not path.exists():
            with urllib.request.urlopen(url) as response:
                path.write_bytes(response.read())
        digest.update(path.read_bytes())
    if digest.hexdigest() != FINGERPRINT:
        raise ValueError(f"The Brown-Driver-Briggs files in {folder} are not the ones this build was checked "
                         f"with ({digest.hexdigest()}). Delete that folder and build again.")
    *articles, corrections = (json.loads((folder / name).read_text(encoding="utf-8")) for name in names)
    return articles, corrections["corrections"]


def entries_of(files: Iterable[list[dict]]) -> dict[int, str]:
    """Each printed entry by its number. An article is a root with its derivatives, named for its first
    entry's number; the rest number on from there."""
    entries = {}
    for article in (a for file in files for a in file if re.fullmatch(r"BDB\d+", a["content_id"])):
        parts = re.split(r"</?blockquote>", re.sub(r"<style>.*?</style>", "", article["content"], flags=re.S))
        for offset, part in enumerate(p for p in parts if text_of(p)):
            entries[int(article["content_id"][3:]) + offset] = part
    return entries


def published(entries: dict[int, str], corrections: list[dict]) -> int:
    """Apply the corrections read from the printed page; returns how many found their place.

    Each gives the plain text around the slip, so the markup between its letters is stepped over."""
    gap = r"(?:<[^>]+>|\s)*"
    done = 0
    for item in corrections:
        number = int(item["entry"].removeprefix("BDB-"))
        before, wrong, after = ([re.escape(html.escape(c, quote=False)) for c in item[part] if not c.isspace()]
                                for part in ("before", "from", "after"))
        place = re.compile(f"({gap.join(before)}{gap})({gap.join(wrong)})(?={gap}{gap.join(after)})")
        for near in (number, number + 1, number - 1):
            found = list(place.finditer(entries.get(near, "")))
            if len(found) == 1:
                at = found[0]
                entries[near] = (entries[near][:at.start(2)] + html.escape(item["to"], quote=False)
                                 + entries[near][at.end(2):])
                done += 1
                break
    return done


def name_the_books(entries: dict[int, str]) -> int:
    """Give each reference its book, which the print leaves off after the first ("20:6"); returns how many
    are left as printed.

    The chapter and verse are the printed ones, in Hebrew numbering: the links renumber some to the
    English. A link that leaves the book or chapter the print is in, without the print saying so, is
    wrong as often as right, so the print is kept there.
    """
    left = 0

    def named(match: re.Match) -> str:
        nonlocal here, left
        printed = text_of(match["printed"])
        numbers = _NUMBERS.search(printed)
        book, chapter = NUM_TO_OSIS[int(match["book"])], int(match["chapter"])
        if book == "John" and re.match(r"Jo\b", printed):  # the print has "Jn" for John
            book = "Joel"
        says_book = match["outside"] or re.search(r"[A-Za-z]{2}|\d ?[A-Z]", printed)
        if numbers and numbers[1]:
            chapter = int(numbers[1])
        if not numbers or not (says_book or (here and here[0] == book and (numbers[1] or here[1] == chapter))):
            left += 1
            return match[0]
        here = (book, chapter)
        return f"<cite>{book} {chapter}:{numbers[2]}{numbers[3]}</cite>"

    for number, markup in entries.items():
        here = None
        entries[number] = _LINK.sub(named, markup)
    return left


def by_verse(entries: dict[int, str], verses: Verses) -> list[tuple[int, str, str, str]]:
    """Correct Hebrew letters the scan misread; returns (entry, as scanned, corrected, verse).

    A word is changed only if it stands nowhere in the Hebrew Bible, occurs once in its entry, is not the
    entry's headword, and one letter swapped for its lookalike gives a word of the verse cited next, there
    perhaps with "and", "the" or another small word joined on. Run name_the_books first.
    """
    def words_of(span: str) -> list[str]:
        return re.split(r"[\s\u05be]+", span)

    known = {word[at:] for words in verses.values() for word in words
             for at in range(_PREFIXES.match(word).end() + 1)}
    changed = []
    for number, markup in entries.items():
        found = list(_HEBREW.finditer(markup))
        spans = [m[1] for m in found if m[1] is not None]
        counts = Counter(letters(word) for span in spans for word in words_of(span))
        for index, match in enumerate(found):
            if match[1] is None or match[1] == spans[0]:
                continue
            cited = next((m[2] for m in found[index + 1:index + 3] if m[2]), None)
            if cited is None:
                continue
            book, chapter, verse = re.match(r"(\w+) (\d+):(\d+)", cited).groups()
            there = {word[at:] for word in verses.get((book, int(chapter), int(verse)), ())
                     for at in range(_PREFIXES.match(word).end() + 1)}
            for word in words_of(match[1]):
                bare = letters(word)
                if len(bare) < 3 or bare in known or counts[bare] > 1:
                    continue
                right = {(at, new) for at, letter in enumerate(bare) for old, new in _ALIKE
                         if letter == old and bare[:at] + new + bare[at + 1:] in there}
                if len(right) == 1:
                    at, new = right.pop()
                    spot = [m.start() for m in _LETTER.finditer(word)][at]
                    fixed = word[:spot] + new + word[spot + 1:]
                    entries[number] = entries[number].replace(word, fixed, 1)
                    changed.append((number, word, fixed, f"{book} {chapter}:{verse}"))
    return changed


def article(markup: str) -> str:
    """An entry as plain text, a sense to a line, without its Strong's number."""
    markup = re.sub(r"^\s*(?:<p[^>]*>)?\s*<abbr>\[Str.*?\]</abbr>", "", markup, flags=re.S)
    markup = _SENSE.sub("\n", re.sub(r"\s+", " ", markup).replace("</p>", "\n"))
    return "\n".join(line for part in markup.split("\n") if (line := text_of(part)))


def matched(outline: list[tuple], entries: dict[int, str]) -> dict[int, int]:
    """Which entry each row of Open Scriptures' outline abridges: {row's index: entry number}.

    The outline has the letters that tell H2617a from H2617b, and it is in the printed order. A row is
    (number, headword, roman numeral or None, definitions). Rows only one entry fits best come first;
    where several fit alike, the one between its neighbours' entries is taken.
    """
    facts, by_number, by_word = {}, defaultdict(set), defaultdict(set)
    for number, markup in entries.items():
        text, first = text_of(markup), re.search(r'<span class="hebrew">(.*?)</span>', markup)
        opening = text.split(html.unescape(first[1]))[0] if first else ""
        marker = re.match(r"\[Str([^\]]*)\]", text)
        strongs = {int(n) for n in re.findall(r"\d+", marker[1])} if marker else set()
        roman = re.search(r"\b([IVX]+)\.", opening)
        facts[number] = (strongs, letters(first[1]) if first else "", roman and roman[1],
                         set(re.findall(r"[a-z]{3,}", text.lower())))
        by_word[facts[number][1]].add(number)
        for strong in strongs:
            by_number[strong].add(number)

    best: dict[int, list[int]] = {}
    for index, (strong, headword, roman, definitions) in enumerate(outline):
        words = re.findall(r"[a-z]{3,}", " ".join(definitions).lower())
        scores = {}
        for number in by_number[strong] | by_word[letters(headword)]:
            strongs, word, numeral, body = facts[number]
            scores[number] = (3 * (strong in strongs) + 3 * (word == letters(headword)) + 2 * (roman == numeral)
                              + (3 * sum(w in body for w in words) / len(words) if words else 0))
        if scores and max(scores.values()) >= 5:
            best[index] = [n for n, score in scores.items() if score == max(scores.values())]
    certain = _climbing([(index, numbers[0]) for index, numbers in best.items() if len(numbers) == 1])
    places = [index for index, _ in certain]
    result = {}
    for index, numbers in best.items():
        at = bisect_left(places, index)
        middle = certain[min(at, len(certain) - 1)][1]
        result[index] = min(numbers, key=lambda n: (abs(n - middle), n))
    return result


def _climbing(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The longest run of pairs whose second numbers rise too, so a stray match cannot mislead the rest."""
    tails, ends, back = [], [], {}
    for pair in pairs:
        at = bisect_right(tails, pair[1])
        tails[at:at + 1], ends[at:at + 1] = [pair[1]], [pair]
        back[pair] = ends[at - 1] if at else None
    run, pair = [], ends[-1] if ends else None
    while pair:
        run.append(pair)
        pair = back[pair]
    return run[::-1]
