"""Read the early church writings named in fathers.toml into bible-text.db.

Three kinds of file. Lake's Apostolic Fathers come from two open projects as marked-up text, Greek and English
under the same chapter and section numbers. Aristides is from Wikisource, one page to a version. The rest are
the Ante-Nicene Fathers and McGiffert's Eusebius from tertullian.org, web pages of 2004 with a paragraph to a section
and their footnotes on separate pages.

The footnotes are why the fathers can be asked about a Bible verse: the editors name the verse a father quotes at
the word where he quotes it. Each such verse goes in father_citations with the words before the mark, and with
`how` saying what sort of note it was.
"""
from __future__ import annotations

import hashlib
import html
import re
import sqlite3
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

import bible_refs
import source_catalog
import source_files

CATALOGUE = tomllib.loads((Path(__file__).resolve().parent / "fathers.toml").read_text(encoding="utf-8"))
TABLES = ("father_citations", "father_notes", "father_text", "father_writings")
_WEB = "https://tertullian.org/fathers2/"
_WIKI = "https://en.wikisource.org/w/index.php?action=raw&oldid={}"
_RAW = "https://raw.githubusercontent.com/{repo}/{commit}/data/{file}"


@dataclass
class Section:
    chapter: str
    section: str | None
    heading: str = ""
    paragraphs: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    marks: list[tuple[str, str]] = field(default_factory=list)  # (words before the mark, note)

    @property
    def text(self) -> str:
        return "\n\n".join(self.paragraphs)


# ---------------------------------------------------------------------------
# The web pages
# ---------------------------------------------------------------------------

# The pages print Greek in a font that draws Greek shapes for Latin letters. Its codes for accents are dropped,
# since the pages use them unevenly and most of the words have none.
_GREEK_FONT = str.maketrans("abgdezhqiklmncoprsjtufxywvABGDEZHQIKLMNCOPRSTUFXYW",
                            "αβγδεζηθικλμνξοπρσςτυφχψωϝΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ")
_FONT = re.compile(r"<FONT[^>]*FACE=['\"]?([\w ]+?)['\"]?\s*>(.*?)</FONT>", re.S | re.I)
_MARK = re.compile(r"<SUP>\s*<A\s+HREF=\"footnote/fn\d+\.htm#(P\d+_\d+)\"[^>]*>.*?</SUP>", re.S | re.I)
_BLOCK = re.compile(r"<(P|H\d)\b[^>]*>(.*?)(?=<(?:P|H\d|HR)\b|</BODY)", re.S | re.I)
_CHAPTER = re.compile(r"Chapter\s*([IVXLC]+)\b[\s.:\N{EM DASH}-]*(.*)", re.S)
_PREFACE = re.compile(r"(?:Preface|Introduction)\.?$")
_NUMBERED = re.compile(r"(\d{1,3})\.?\s*(?=[^\d\s.,;:])")
_RUN_ON = re.compile(r"(?<=[^\w\s]) (\d{1,3})\.? ?(?=[\"'\[]?[A-Z])")
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def roman(text: str) -> int:
    values = [_ROMAN[c] for c in text.lower()]
    return sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))


def _font(match: re.Match) -> str:
    face, words = match[1].lower(), html.unescape(re.sub(r"<[^>]+>", "", match[2]))
    if face != "spionic":
        return "[Hebrew]"
    return re.sub(r"[^\w\s,.;]|[\d_]", "", words).translate(_GREEK_FONT)


def _plain(markup: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", "", _FONT.sub(_font, markup)))
    text = re.sub(r"\s+", " ", text).replace("`", "'")
    # The pages print a dash as a hyphen, and one after a colon only introduces a quotation.
    text = re.sub(r":\s?-\s*(?=\W|$)", ": ", text)
    text = re.sub(r"(?<=[,;:.!?\"])-(?=\w)", "\N{EM DASH}", text)
    return re.sub(r"\s+(?=[\],.;:])", "", text).strip()


def _corrected(text: str, writing: dict) -> str:
    for wrong, right in writing.get("misprints", {}).items():
        text = text.replace(wrong, right)
    return text


def _page(name: str) -> str:
    return source_files.fetch(f"fathers/{name}", _WEB + name).read_text(encoding="utf-8", errors="replace")


def _footnotes(page: str, body: str) -> dict[str, str]:
    notes = {}
    for name in sorted(set(re.findall(r"footnote/fn\d+\.htm", body))):
        parts = re.split(r'<A\s+NAME="(P\d+_\d+)"\s*>\s*</A>', _page(f"{page.split('/')[0]}/{name}"), flags=re.I)
        for mark, raw in zip(parts[1::2], parts[2::2]):
            notes[mark] = _plain(re.sub(r"<SUP>\s*\w+\s*</SUP>", "", raw, count=1, flags=re.I))
    return notes


def _blocks(page: str):
    """(is a heading, plain text, [(words before the mark, note)]) for each paragraph under the contents list."""
    body = _page(page + ".htm")
    body = body[[m.end() for m in re.finditer(r"<HR[^>]*>", body, re.I)][1]:]
    notes = _footnotes(page, body)
    for tag, raw in _BLOCK.findall(body):
        # A mark in a number is text elsewhere on the page: "A.D. 177" is never one.
        pieces = _MARK.split(raw)
        words, marks = "", []
        for i, piece in enumerate(pieces):
            if i % 2:
                marks.append((_plain(words), notes.get(piece, "")))
            else:
                words += re.sub(r"<SUP>.*?</SUP>", "", piece, flags=re.S | re.I)
        if text := _plain(words):
            if not re.fullmatch(r"[\s-]+", text):
                yield tag.upper() != "P" or bool(re.search(r"<FONT\s+SIZE=", raw, re.I)), text, marks


def _sections_in(text: str, marks: list, last: int):
    """(number or None, text, marks) for each numbered section of a paragraph. Most paragraphs are one section, some
    carry on the one before, and some run two together: "... concerning Mark. 16But concerning Matthew ..."."""
    starts = [(0, 0, None)]
    if (first := _NUMBERED.match(text)) and last <= int(first[1]) <= last + 9:
        starts, last = [(0, first.end(), int(first[1]))], int(first[1])
    for m in _RUN_ON.finditer(text):
        if int(m[1]) == last + 1:
            starts.append((m.start(), m.end(), last := last + 1))
    for (start, words, number), end in zip(starts, [s[0] for s in starts[1:]] + [len(text) + 1]):
        yield number, text[words:end].strip(), [(before[words:], note) for before, note in marks if start <= len(before) < end]


def read_pages(writing: dict) -> list[Section]:
    """The sections of a writing. `start_at` and `stop_at` name the headings that bound it, `skip` counts the
    editors' own paragraphs before it, `cut` begins what they wrote after it, `misprints` mends slips of typing
    and `splits` supplies the ones the page has lost."""
    shape, numbered, skip = writing["shape"], writing.get("numbered", False), writing.get("skip", 0)
    found: list[Section] = []
    for book, page in enumerate(writing["pages"], start=1):
        inside = "start_at" not in writing
        chapter, count, titled = None, 0, False
        for is_heading, text, marks in _blocks(page):
            if is_heading and not titled:  # the page's own title
                titled = True
                continue
            inside = inside or text == writing.get("start_at")
            if text == writing.get("stop_at"):
                break
            if not inside:
                continue
            if skip:
                skip -= not is_heading
                continue
            if (cut := text.find(writing["cut"]) if "cut" in writing else -1) >= 0:
                text, marks = text[:cut].strip(), [m for m in marks if len(m[0]) <= cut]
            if not text:
                continue
            text = _corrected(text, writing)
            named = _CHAPTER.match(text) if is_heading else None
            if named or (is_heading and _PREFACE.match(text)):
                number = str(roman(named[1])) if named else "preface"
                chapter = f"{book}.{number}" if shape == "books" else number
                heading = named[2].strip() if named else text
                found.append(Section(chapter, "1" if numbered else None, heading, marks=marks))
                continue
            if is_heading and shape == "fragments":
                # "I." and the title under it head one fragment
                if chapter is None or found[-1].paragraphs:
                    count += 1
                    chapter = str(count)
                    found.append(Section(chapter, None))
                found[-1].heading = " ".join(filter(None, [found[-1].heading, text]))
                found[-1].marks += marks
                continue
            if is_heading and chapter is not None and shape != "whole":
                chapter = "appendix"  # a document printed after the last chapter
                found.append(Section(chapter, None, text, marks=marks))
                continue
            if shape == "whole" and (chapter is None or is_heading):
                chapter = "1"
                found.append(Section(chapter, None, text if is_heading else ""))
                if is_heading:
                    continue
            if chapter is None:
                continue  # the editors' own introduction
            for split in writing.get("splits", []):
                if text.startswith(split["begins"]) and split["after"] == chapter:
                    chapter = split["chapter"]
                    found.append(Section(chapter, "1" if numbered else None, split["heading"]))
            for number, text, marks in _sections_in(text, marks, int(found[-1].section or 0)) if numbered else [(None, text, marks)]:
                if number and number > int(found[-1].section or 0):
                    found.append(Section(chapter, str(number), found[-1].heading))
                found[-1].paragraphs.append(text)
                found[-1].marks += marks
    for s in found:
        s.notes = [note for _, note in s.marks if note]
        if re.match(r"\[a\.d\.", s.text, re.I):
            raise ValueError(f"{writing['id']}: the editors' introduction was read as the father's words: {s.text[:60]!r}")
    return [s for s in found if s.paragraphs]


def read_wiki(writing: dict) -> list[Section]:
    """A Wikisource page whose chapters open with a Roman numeral. What stands before the first is the preface."""
    name = f"fathers/wikisource/{writing['wiki']}.wiki"
    page = source_files.fetch(name, _WIKI.format(writing["wiki"])).read_text(encoding="utf-8").partition("==Footnotes==")[0]
    found: list[Section] = []
    for block in re.split(r"\n\s*\n", re.sub(r"<ref>.*?</ref>", lambda m: re.sub(r"\n\s*\n", " ", m[0]), page, flags=re.S)):
        words, marks = "", []
        for i, piece in enumerate(re.split(r"<ref>(.*?)</ref>", block, flags=re.S)):
            if i % 2:
                marks.append((_plain(words), _plain(re.sub(r"\{\{small-caps\|(.*?)\}\}", r"\1", piece))))
            else:
                words += piece
        text = _plain(words)
        if text == writing.get("stop_at"):
            break
        if not found and not text.startswith(writing["start_at"]):
            continue
        if chapter := re.match(r"([IVX]+)\. ", text):
            found.append(Section(str(roman(chapter[1])), None))
            text, marks = text[chapter.end():], [(before[chapter.end():], note) for before, note in marks]
        elif not found:
            found.append(Section("preface", None))
        found[-1].paragraphs.append(text)
        found[-1].marks += marks
        found[-1].notes += [note for _, note in marks]
    return found


# ---------------------------------------------------------------------------
# Lake's text
# ---------------------------------------------------------------------------

_PARTS = {"pref": "preface", "praef": "preface", "epilogus_alius": "appendix", "alt_concl": "appendix"}
_QUOTES = ("\N{LEFT DOUBLE QUOTATION MARK}\N{RIGHT DOUBLE QUOTATION MARK}",
           "\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}")


def _tei_file(writing: dict, greek: bool) -> Path:
    edition = CATALOGUE["editions"]["lake-grc" if greek else "lake-en"]
    file = f"{writing['tei']}.{writing.get('greek', '1st1K-grc1') if greek else 'perseus-eng1'}.xml"
    url = _RAW.format(repo=edition["url"].removeprefix("https://github.com/"), commit=edition["commit"], file=file)
    return source_files.fetch(f"fathers/lake/{Path(file).name}", url)


def read_tei(path: Path, letter: str | None = None) -> list[Section]:
    """Lake's text, by chapter and section. His margin titles are the headings and his footnotes the notes."""
    def name(e):
        return e.tag.rsplit("}", 1)[-1]

    def words(e, notes, titles, depth=0) -> str:
        kind = name(e)
        if kind == "note":
            (titles if e.get("type") == "marginal" else notes).append(_tidy("".join(e.itertext())))
            return ""
        if kind == "head":
            return ""
        inner = (e.text or "") + "".join(words(c, notes, titles, depth + (kind == "q")) + (c.tail or "") for c in e)
        if kind == "gap":
            return " \N{HORIZONTAL ELLIPSIS} "
        return _QUOTES[depth % 2][0] + inner.strip() + _QUOTES[depth % 2][1] if kind == "q" else inner

    found: list[Section] = []

    def walk(e, above):
        parts = [c for c in e if name(c) == "div"]
        number = e.get("n", "")
        kind = e.get("subtype")
        if kind == "epistle" and number != letter:
            return
        here = above
        if kind == "book":  # Hermas: five visions, twelve mandates and ten similitudes, numbered here 1 to 27
            n = int(number)
            here = [f"Vision {n}" if n <= 5 else f"Mandate {n - 5}" if n <= 17 else f"Similitude {n - 17}"]
        elif kind in ("chapter", "section"):
            here = [*above, _PARTS.get(number, number)]
        if parts:
            for part in parts:
                walk(part, here)
            return
        notes, titles = [], []
        text = _tidy(" ".join(words(c, notes, titles) for c in e))
        if text:
            chapter, section = (here[:-1], here[-1]) if len(here) > 1 else (here, None)
            found.append(Section(".".join(chapter), None if chapter == ["preface"] else section,
                                 "; ".join(titles), [text], notes))

    body = next(e for e in ElementTree.parse(path).iter() if name(e) == "body")
    walk(body, [])
    # Lake titles a run of sections at its start, so a chapter goes by its first title.
    first: dict[str, str] = {}
    for s in found:
        if s.heading:
            first.setdefault(s.chapter, s.heading)
    for s in found:
        s.heading = first.get(s.chapter, "")
    return found


def _parted(s: Section) -> list[Section]:
    """A section that ran on into the next, whose number was left in the words: Ignatius, Smyrnaeans 11.2."""
    if not (s.section or "").isdigit() or not (m := re.search(rf"\s{int(s.section) + 1}[.,] (?=[^\W\d_])", s.text)):
        return [s]
    return [Section(s.chapter, s.section, s.heading, [s.text[:m.start()]], s.notes),
            Section(s.chapter, str(int(s.section) + 1), s.heading, [s.text[m.end():]])]


def _tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    # an elided word's apostrophe, read as a breathing on its last rho: παῤ for παρʼ
    text = re.sub("ῤ(?=\\s)", "ρ\N{MODIFIER LETTER APOSTROPHE}", text)
    return re.sub(r"\s+(?=[,.;:?!\u2019\u201d])|(?<=[\u2018\u201c])\s+", "", text).strip()


# ---------------------------------------------------------------------------
# The verses the footnotes name
# ---------------------------------------------------------------------------

_BOOK = r"(?:(?:[1-3]|I{1,3})\.?\s*)?[A-Z][a-z]+"
_VERSES = r"\s*\.?,?\s*(\d+)(?:\s*[-\u2013,]\s*(\d+))?"
_NAMED = re.compile(rf"(?P<before>\bad\s+|\bHist\.\s*|\bH\.\s*|\bChurch\s+)?(?P<book>{_BOOK})\.?\s+(?P<chapter>[ivxlc]+|[IVXLC]+|\d+(?!\.?\s+[A-Z]))"
                    rf"(?P<rest>\s*[.:,]?\s*(?P<verse>\d+)(?:\s*[-\u2013,]\s*(?P<end>\d+))?)?(?![\w])")
_AGAIN = re.compile(r"\s*[;,]\s*(?:and\s+)?(?P<chapter>[ivxlc]+)\.\s*(?P<verse>\d+)(?:\s*[-\u2013,]\s*(?P<end>\d+))?")
_LINKING = re.compile(r"\b(?:comp|compare|cf|see|and|also|sq|seq|ff?|lxx|sept|septuagint|quoted|from|vid|ver|etc|the|in|"
                      r"loosely|inexactly|not|exact|literally|to|or|of)\b\.?", re.I)
_COMPARED = re.compile(r"^\W*(?:comp|compare|cf|see)\b", re.I)


def verses_named(note: str, lengths: dict[tuple[str, int], int]) -> list[tuple[str, int, int | None, int | None]]:
    """(book, chapter, verse, last verse) for each Bible reference in a note, kept only if the Bible has it.

    `lengths` is the last verse of every chapter. It turns away "John c. 100", a date, which reads as a chapter.
    """
    found = []

    def keep(book, chapter, verse, end):
        last = lengths.get((book, chapter))
        if last is None or (verse and not 1 <= verse <= last):
            return
        end = end if verse and end and verse < end <= last else None
        if (book, chapter, verse, end) not in found:
            found.append((book, chapter, verse, end))

    for m in _NAMED.finditer(note):
        name = re.sub(r"^I{1,3}(?=[\s.])", lambda n: str(len(n[0])), m["book"]).replace(".", " ")
        book = None if m["before"] else bible_refs.find_book(name)
        if not book or name.lower() in ("is", "am", "so", "song"):
            continue
        if not m["verse"] and (m["chapter"].isdigit() or m["chapter"].isupper()):
            continue  # "Rev. I. Smith", "Matthew 5" in a list of pages
        number = int(m["chapter"]) if m["chapter"].isdigit() else roman(m["chapter"])
        keep(book, number, int(m["verse"]) if m["verse"] else None, int(m["end"]) if m["end"] else None)
        at = m.end()
        while more := _AGAIN.match(note, at):
            keep(book, roman(more["chapter"]), int(more["verse"]), int(more["end"]) if more["end"] else None)
            at = more.end()
    return found


def note_kind(note: str) -> str:
    """'quoted': the note only names verses. 'compared': it says to compare them. 'discussed': the editor writes
    about something and mentions them, so they may have little to do with the father's own words."""
    rest = _AGAIN.sub(" ", _NAMED.sub(" ", note))
    if len(re.findall(r"[^\W\d_]{2,}", _LINKING.sub(" ", rest))) > 6:
        return "discussed"
    return "compared" if _COMPARED.match(note) else "quoted"


def _near(words: str) -> str:
    """The last of the words before a footnote mark, from the start of a clause if there is one."""
    tail = words[-220:]
    if len(words) > 220:
        cut = re.search(r"[.;:?!\N{EM DASH}]\s*|\s", tail[:120])
        tail = "\N{HORIZONTAL ELLIPSIS}" + tail[cut.end() if cut else 0:]
    return tail


def _short_version(sections: list[Section]) -> dict[str, list[str]]:
    """Notes by chapter from the shorter Ignatius, printed on these pages as the first of each pair of paragraphs."""
    notes = {}
    for s in sections:
        if len(s.paragraphs) == 2:
            first = s.paragraphs[0]
            notes[s.chapter] = [note for before, note in s.marks if first.startswith(before[:60]) and len(before) <= len(first)]
    return notes


# ---------------------------------------------------------------------------
# Into the database
# ---------------------------------------------------------------------------

def _hash_of(names) -> str:
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update((source_files.CACHE_DIR / name).read_bytes())
    return "sha256:" + digest.hexdigest()


def ingest_fathers(conn: sqlite3.Connection) -> None:
    """After the Bible texts: the footnotes' verses are checked against the KJV's chapter lengths."""
    lengths = {(b, c): v for b, c, v in conn.execute(
        "SELECT book, chapter, MAX(verse) FROM verses WHERE work_id='scrollmapper-KJV' GROUP BY book, chapter")}
    for table in TABLES:
        conn.execute(f"DELETE FROM {table}")
    conn.execute("DELETE FROM works WHERE work_id LIKE 'fathers-%'")
    order = 0

    def store(work, writing, sections):
        nonlocal order
        for s in sections:
            order += 1
            conn.execute("INSERT INTO father_text VALUES (?,?,?,?,?,?,?)",
                         (work, writing["id"], s.chapter, s.section, order, s.heading, s.text))
            if work != "fathers-lake-grc":  # its notes on the manuscripts were keyed in a code never turned into Greek
                conn.executemany("INSERT INTO father_notes VALUES (?,?,?,?,?)",
                                 [(work, writing["id"], s.chapter, s.section, n) for n in s.notes])

    def cite(work, writing, chapter, section, note, words):
        for book, bible_chapter, verse, end in verses_named(note, lengths):
            conn.execute("INSERT INTO father_citations VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (work, writing["id"], chapter, section, book, bible_chapter, verse, end, note_kind(note), words))

    files: dict[str, set] = {}
    for position, writing in enumerate(CATALOGUE["writing"]):
        lake = writing["edition"] == "lake"
        work = "fathers-lake-en" if lake else f"fathers-{writing['edition']}"
        conn.execute("INSERT INTO father_writings VALUES (?,?,?,?,?,?,?,?,?,?)", (
            writing["id"], work, writing["author"], writing["title"], writing["date"], writing.get("authorship"),
            writing.get("link"), "|".join(writing.get("names", [])), int(writing.get("main", False)), position))
        if lake:
            for greek in (False, True):
                path = _tei_file(writing, greek)
                name = "fathers-lake-grc" if greek else work
                files.setdefault(name, set()).add(path.relative_to(source_files.CACHE_DIR))
                sections = read_tei(path, writing.get("letter"))
                for s in sections:
                    s.paragraphs = [_corrected(p, writing) for p in s.paragraphs]
                sections = [part for s in sections for part in _parted(s)]
                store(name, writing, sections)
            if "cites" in writing:
                pages = read_pages({"shape": "chapters", "pages": [writing["cites"]]})
                notes = _short_version(pages) if writing.get("short_version") else {}
                if not writing.get("short_version"):
                    for s in pages:
                        notes.setdefault(s.chapter, []).extend(s.notes)
                here = {c for (c,) in conn.execute("SELECT DISTINCT chapter FROM father_text WHERE writing=?", (writing["id"],))}
                for chapter, texts in notes.items():
                    if chapter in here and (chapter == "preface" or int(chapter) <= writing.get("cites_to", 999)):
                        for note in texts:
                            cite(work, writing, chapter, None, note, None)
        else:
            sections = read_wiki(writing) if "wiki" in writing else read_pages(writing)
            store(work, writing, sections)
            for s in sections:
                for words, note in s.marks:
                    cite(work, writing, s.chapter, s.section, note, _near(words) or None)
            files.setdefault(work, set()).update(
                p.relative_to(source_files.CACHE_DIR) for page in writing.get("pages", [])
                for p in [source_files.CACHE_DIR / "fathers" / f"{page}.htm"])

    for key, edition in CATALOGUE["editions"].items():
        work = f"fathers-{key}"
        conn.execute(
            "INSERT INTO works (work_id, translation_code, title, language, source_id, source_repo_url, source_commit, "
            "ingested_at, license, license_tier, attribution, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (work, None, edition["title"], edition["language"], "fathers", edition["url"],
             edition.get("commit") or _hash_of(files[work]), date.today().isoformat(), edition["license"],
             source_catalog.license_tier(edition["license"]), edition["attribution"],
             "Early church writings, not a Bible text: read them with the fathers_ lookups."))
    conn.commit()
    print("fathers: " + ", ".join(f"{conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]} {t.split('_')[1]}"
                                  for t in reversed(TABLES)))
