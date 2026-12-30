#!/usr/bin/env python3
"""Compare every labelled Bible quotation in the studies with the text of the version it names.

    uv run python quotation_check.py                  # every published study
    uv run python quotation_check.py humility         # one study, by path, file name or title
    uv run python quotation_check.py --drafts --json

A quotation is read where it names its verse and version: "..." (John 3:16, ESV), a block headed
> ✝️ John 3:16 (ESV), or "..." (ESV) after a reference in the same paragraph. Words are compared and
punctuation is not. What an author may do is allowed for: leave words out at an ellipsis, put words in
[brackets], quote part of a verse. Each finding is one of:

    words      the words are not in that verse of that version; the nearest wording is shown
    verse      the words are in that version, at another verse close by
    version    the words are in that verse of another version
    capitals   the same words with different capitals inside the quotation
    unchecked  the text could not be read: a version not held, or a reference that will not parse

An early church writing is read the same way from "..." (*Against Heresies* 3.3.3), where the database holds
it. The Apostolic Fathers are held in one translation of several in use, so other words there are unchecked.

It changes nothing. Exits 0 when all that could be checked agree, 1 when something differs. The ESV and
the other commercial versions are only in study-notes.db; without it their quotations are unchecked.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import functools
import json
import re
import sys
from dataclasses import asdict, dataclass

import bible_refs
import cross_study_claims as claims
import fathers
import library
import query
import study_notes_query

COMMERCIAL = ("ESV", "NIV", "NKJV", "CSB", "NASB", "LSB", "NLT")
OPEN = ("BSB", "WEB", "KJV", "ASV", "YLT")
_VERSION = rf"(?:{'|'.join(COMMERCIAL + OPEN)})"
_CITATION = re.compile(rf"\(((?:[^()]|\n)*?\d(?:[^()]|\n)*?),\s+({_VERSION})\b([^()]*)\)")
_FATHER = re.compile(r"\(((?:[^()*]*,\s*)?\*[^*()]+\*,?\s+\d[\d.:]*(?:[-–]\d+)?)[^()]*\)")
_BARE = re.compile(rf"\(({_VERSION})\)")
_BLOCK = re.compile(rf"^([ \t]*)> ✝️ ([^\n(]+?) \(({_VERSION})\)[^\n]*((?:\n[ \t]*>[^\n]*)*)", re.M)
_NOT_THE_TEXT = re.compile(r"Study Bible|note|introduction|Apocrypha|LXX|margin|adapted|paraphras", re.I)
_NUMBERED = r"(?! (?:Samuel|Kings|Chronicles|Corinthians|Thessalonians|Timothy|Peter|John)\b)"
_REFERENCE = re.compile(r"(?:(?:[1-3]|First|Second|Third) )?(?:Song of )?[A-Z][a-z]+ \d+\b" + _NUMBERED +
                        r"(?:[-–]\d+)?(?::\d+(?:[-–]\d+(?::\d+)?)?(?:, ?\d+(?:[-–]\d+)?\b(?!:))*)?")
_POINTER = re.compile(_REFERENCE.pattern + r"|\b[Vv]erses? \d+(?:[-–]\d+)?|\b\d+:\d+(?:[-–]\d+)?")
_TAG = re.compile(r"</?[a-z][^<>]*>")
# The spot-the-mistake page misquotes on purpose, and marks the sentence that does.
_WRONG_ON_PURPOSE = re.compile(r"<span[^<>]*\bdata-wrong\b[^<>]*>.*?</span>", re.S)
# an original word set inside a quotation: (ψυχή), (*sōtēria*), (Πέτρος, *Petros*, G4074)
_GLOSS = re.compile(r"\((?:<[^>]+>|[^()])*?(?:[\u0370-\u03ff\u1f00-\u1fff\u0590-\u05ff]|\*[^*()]+\*|\b[GH]\d{1,4}\b)[^()]*\)")
_GAP = "\x00"
Verse = tuple[str, int, int]


@dataclass
class Finding:
    study: str
    line: int
    kind: str
    reference: str
    version: str
    quoted: str
    detail: str


class Texts:
    """Each version's verses, read once when first asked for."""

    def __init__(self):
        self._held: dict[str, dict[Verse, str]] = {}

    @functools.cached_property
    def fathers(self) -> Fathers:
        return Fathers()

    def verses(self, version: str) -> dict[Verse, str]:
        if version not in self._held:
            self._held[version] = self._read(version)
        return self._held[version]

    def _read(self, version: str) -> dict[Verse, str]:
        try:
            if version in COMMERCIAL:
                conn = study_notes_query.connect()
                work = study_notes_query._resolve_work(conn, version)
            else:
                conn = query.connect()
                work = query._resolve_work_id(conn, version)
        except (study_notes_query.SourceUnavailable, FileNotFoundError):
            return {}
        rows = conn.execute("SELECT book, chapter, verse, text FROM verses WHERE work_id=? ORDER BY rowid", (work,))
        held = {(r["book"], r["chapter"], r["verse"]): r["text"] or "" for r in rows}
        conn.close()
        return held


class Fathers:
    """The early church writings, by citation: (their name, their sections' words, the chapter's) or None."""

    def __init__(self):
        self.conn = query.connect()
        self.held = fathers.writings(self.conn)

    def compare(self, quoted: str, citation: str) -> tuple[str, str, str] | None:
        """(kind, the edition, what to say), or None for a writing the database does not hold."""
        try:
            writing, kind, numbers, end = fathers.resolve(self.held, citation.replace("*", ""))
        except ValueError:
            return None
        try:
            rows, extra = fathers._sections(self.conn, writing, kind, numbers, end)
        except ValueError as e:
            return "verse", writing["work_id"], str(e)
        if rows is None:
            return "unchecked", writing["work_id"], "the citation gives no chapter"
        fragments = _fragments(quoted)
        source = [w for r in rows for w in _words(r["text"])]
        if _in_order(fragments, source, fold=True):
            return "ok", writing["work_id"], ""
        for r in self.conn.execute("SELECT chapter, section, text FROM father_text WHERE writing=? AND work_id=? ORDER BY position",
                                   (writing["writing"], writing["work_id"])):
            if sum(map(len, fragments)) > 3 and _in_order(fragments, _words(r["text"]), fold=True):
                return "verse", writing["work_id"], f"the words are at {fathers.cite(writing, r['chapter'], r['section'])}"
        if writing["work_id"] == "fathers-lake-en":
            return "unchecked", writing["work_id"], "not in Lake's translation, the one held here"
        return "words", writing["work_id"], _difference(fragments, source)


def _words(text: str) -> list[str]:
    """The words alone, capitals kept: markup, punctuation and verse numbers gone."""
    text = re.sub(r"<[^>]+>|[*_`]|\]\([^)]*\)", "", text).replace("’", "'").replace("‘", "'")
    return [w for w in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", re.sub(r"(?<=\w)[-—–](?=\w)", " ", text))]


def _fragments(quoted: str) -> list[list[str]]:
    """The runs of words quoted, broken where the author left words out or put their own in."""
    text = re.sub(r"\[(\w)\](?=\w)", r"\1", _GLOSS.sub(" ", quoted))
    # a word altered to fit, perceiv[ed], and a transliteration standing in for a word, *kānāp̄*
    text = re.sub(r"\w+\[\w+\]|\*[^*\n]*[^\x00-\x7f’‘“”—–][^*\n]*\*", _GAP, text)
    text = re.sub(r"\[[^\]]*\](?!\()|…|\.(?:\s?\.){2,}", _GAP, text)
    return [words for part in text.split(_GAP) if (words := _words(part))]


def _joined(words: list[str]) -> str:
    return f" {' '.join(words)} "


def _in_order(fragments: list[list[str]], source: list[str], fold: bool) -> bool:
    text, at = _joined(source), 0
    if fold:
        text = text.lower()
    for words in fragments:
        run = _joined(words).lower() if fold else _joined(words)
        found = text.find(run, at)
        if found < 0:
            return False
        at = found + len(run) - 1
    return True


def cited_verses(citation: str) -> list[tuple[str, int, int, int, int]]:
    """'Matthew 24:10, 12; 25:3-5' as (book, chapter, verse, end chapter, end verse) spans."""
    named = _REFERENCE.search(re.sub(r"\s+", " ", citation))
    if named:  # what stands before the reference is a gloss: (ἔννοια, *ennoia*, G1771; 1 Peter 4:1
        citation = re.sub(r"\s+", " ", citation)[named.start():]
    spans, book, chapter = [], None, None
    for piece in re.split(r"[;,]", re.sub(r"\s+", " ", citation.replace("–", "-"))):
        piece = re.sub(r"^(?:cf\.|see|and|also)\s+", "", piece.strip().rstrip("."), flags=re.I)
        piece = re.sub(r"(?<=\d)[a-c]\b", "", piece)
        if not piece:
            continue
        if re.fullmatch(r"\d+(?:-\d+)?", piece) and book:
            piece = f"{book} {chapter}:{piece}"
        elif re.match(r"\d+:", piece) and book:
            piece = f"{book} {piece}"
        ref = bible_refs.parse_reference(piece)
        book, chapter = ref.book, ref.end_chapter or ref.chapter
        last = ref.verse_end or ref.verse or 999
        spans.append((ref.book, ref.chapter, ref.verse or 1, chapter, last))
    return spans


def _passage(verses: dict[Verse, str], spans, widen: int = 0) -> list[str]:
    words = []
    for book, chapter, verse, end_chapter, end_verse in spans:
        for c in range(chapter, end_chapter + 1):
            last = min(end_verse + widen, 176) if c == end_chapter else 176
            for v in range(max(1, verse - widen) if c == chapter else 1, last + 1):
                words += _words(verses.get((book, c, v), ""))
    return words


def _where_else(fragments, spans, verses: dict[Verse, str]) -> str | None:
    """The verse nearby, or anywhere in the chapter, that holds the whole quotation."""
    book, chapter, verse, *_ = spans[0]
    size = sum(map(len, fragments))
    places = sorted(((c, v) for (b, c, v) in verses if b == book and abs(c - chapter) <= 1),
                    key=lambda cv: (abs(cv[0] - chapter), abs(cv[1] - verse)))
    for length in (0, 1, 2):
        for c, v in places:
            if size >= 4 and _in_order(fragments, _passage(verses, [(book, c, v, c, v + length)]), fold=True):
                return f"{book} {c}:{v}" + (f"-{v + length}" if length else "")
    return None


def _difference(fragments, source: list[str]) -> str:
    """What the author wrote against what the text has, word by word, where they part."""
    quoted = [w for words in fragments for w in words]
    match = difflib.SequenceMatcher(None, [w.lower() for w in quoted], [w.lower() for w in source], autojunk=False)
    blocks = [b for b in match.get_matching_blocks() if b.size]
    if not blocks:
        return "none of these words are in the verse"
    parts = []
    for op, a, b, c, d in match.get_opcodes():
        if op == "equal" or (op == "insert" and (a in (0, len(quoted)) or
                                                 a in _breaks(fragments))):
            continue
        parts.append(f"quoted {' '.join(quoted[a:b]) or '(nothing)'!r}, text has "
                     f"{' '.join(source[c:d][:12]) or '(nothing)'!r}")
    return "; ".join(parts[:4]) or "the parts are not in this order in the text"


def _breaks(fragments) -> set[int]:
    ends, total = set(), 0
    for words in fragments:
        total += len(words)
        ends.add(total)
    return ends


def compare(quoted: str, citation: str, version: str, texts: Texts) -> tuple[str, str]:
    """('ok', '') or the kind of finding and what to say about it."""
    try:
        spans = cited_verses(citation)
    except ValueError as e:
        return "unchecked", str(e)
    verses = texts.verses(version)
    if not verses:
        return "unchecked", f"the {version} text is not on this machine"
    fragments = _fragments(quoted)
    source = _passage(verses, spans)
    if not source:
        if not {book for book, *_ in verses} & {span[0] for span in spans}:
            return "unchecked", f"the {version} here does not include {spans[0][0]}"
        return "verse", f"the {version} has no such verse"
    if not fragments:
        return "ok", ""
    if _in_order(fragments, source, fold=True):
        inside = [words[1:] for words in fragments if words[1:]]
        if _in_order(inside, source, fold=False):
            return "ok", ""
        text = {w.lower(): w for w in source}
        odd = [w for words in inside for w in words if w not in source and w.lower() in text]
        return "capitals", ", ".join(f"{w} for {text[w.lower()]}" for w in dict.fromkeys(odd)) or "capitals differ"
    if place := _where_else(fragments, spans, verses):
        return "verse", f"the words are at {place}"
    for other in ("ESV", "BSB", "WEB", "NIV", "NASB", "KJV", "NKJV", "CSB", "ASV"):
        if other != version and _in_order(fragments, _passage(texts.verses(other), spans), fold=True):
            return "version", f"these are the words of the {other}"
    return "words", _difference(fragments, source)


def _blank(hit: re.Match) -> str:
    return re.sub(r"[^\n]", " ", hit[0])


def _named_before(text: str, start: int, end: int) -> list[str]:
    """Every verse the paragraph names before a quotation, nearest first.

    "Verse 12" does not say which chapter it means, so it stands for that verse of each chapter lately
    named; the quotation has to match one of them whole. "28:19" takes the book last named.
    """
    lately = list(dict.fromkeys(filter(None, map(_chapter, _REFERENCE.findall(re.sub(r"\s+", " ", text[:start]))[::-1]))))[:8]
    named = []
    for pointer in _POINTER.findall(re.sub(r"\s+", " ", text[start:end])):
        number = pointer.split()[-1]
        if pointer[:5].lower() == "verse":
            named += [f"{chapter}:{number}" for chapter in reversed(lately)]
        elif pointer == number:
            named += [f"{lately[0].rsplit(' ', 1)[0]} {number}"] if lately else []
        elif chapter := _chapter(pointer):
            lately = [chapter] + [c for c in lately if c != chapter]
            named.append(_numbered(pointer))
    return named[::-1]


def _numbered(reference: str) -> str:
    return re.sub(r"^(First|Second|Third)\b", lambda m: {"First": "1", "Second": "2", "Third": "3"}[m[0]], reference)


def _chapter(reference: str) -> str | None:
    """'First Kings 6:1' as '1 Kings 6', or None when a capitalised word is no book: 'Chapter 3'."""
    try:
        cited_verses(_numbered(reference))
    except ValueError:
        return None
    return re.match(r".*? \d+(?=\D|$)", _numbered(reference))[0]


def _quote_before(text: str, end: int) -> tuple[int, str] | None:
    """The quotation whose closing mark is just before `end`, as (where it opens, its words)."""
    closing = re.search(r"([\"”])[*_]*[,.;:]?\s*$", text[:end])
    if not closing:
        return None
    paragraph = max(text.rfind("\n\n", 0, closing.start()), 0)
    opens = text.rfind("“" if closing[1] == "”" else '"', paragraph, closing.start())
    return (opens, text[opens + 1:closing.start()]) if opens >= 0 else None


def quotations(text: str) -> list[tuple[int, str, list[str], str]]:
    """(offset, words quoted, citations, version) for every labelled quotation in a page. There is one
    citation, or for "..." (ESV) every reference named before it in the paragraph, nearest first."""
    text = _TAG.sub(_blank, _WRONG_ON_PURPOSE.sub(_blank, text))
    found, blocks = [], []
    for hit in _BLOCK.finditer(text):
        blocks.append((hit.start(), hit.end()))
        body = re.sub(r"\n[ \t]*>[ \t]?", "\n", hit[4])
        found.append((hit.start(), body, [hit[2]], hit[3]))
    for hit in _CITATION.finditer(text):
        if _NOT_THE_TEXT.search(hit[0]) or any(a <= hit.start() < b for a, b in blocks):
            continue
        if inside := re.match(r"[\"“]([^\"”]+)[\"”],?\s*(.+)", hit[1], re.S):
            found.append((hit.start(), inside[1], [inside[2]], hit[2]))
        elif quote := _quote_before(text, hit.start()):
            found.append((quote[0], quote[1], [hit[1]], hit[2]))
    for hit in _BARE.finditer(text):
        if any(a <= hit.start() < b for a, b in blocks) or not (quote := _quote_before(text, hit.start())):
            continue
        paragraph = max(text.rfind("\n\n", 0, quote[0]), 0)
        if named := _named_before(text, paragraph, quote[0]):
            found.append((quote[0], quote[1], named, hit[1]))
    return sorted(found, key=lambda q: q[0])


def fathers_quoted(text: str) -> list[tuple[int, str, str]]:
    """(offset, words quoted, citation) for every quotation followed by an early writing's title and place."""
    text = _TAG.sub(_blank, _WRONG_ON_PURPOSE.sub(_blank, text))
    return [(*quote, hit[1]) for hit in _FATHER.finditer(text) if (quote := _quote_before(text, hit.start()))]


def check_study(slug: str, text: str, texts: Texts) -> tuple[collections.Counter, list[Finding]]:
    counts, findings = collections.Counter(), []
    for offset, quoted, citation in fathers_quoted(text):
        if answer := texts.fathers.compare(quoted, citation):
            kind, edition, detail = answer
            counts[kind] += 1
            if kind != "ok":
                findings.append(Finding(slug, text.count("\n", 0, offset) + 1, kind, re.sub(r"\s+", " ", citation), edition,
                                        re.sub(r"\s+", " ", quoted).strip()[:160], detail))
    for offset, quoted, citations, version in quotations(text):
        answers = [(citation, *compare(quoted, citation, version, texts)) for citation in citations]
        citation, kind, detail = next((a for a in answers if a[1] == "ok"), answers[0])
        counts[kind] += 1
        if kind != "ok":
            findings.append(Finding(slug, text.count("\n", 0, offset) + 1, kind, re.sub(r"\s+", " ", citation), version,
                                    re.sub(r"\s+", " ", quoted).strip()[:160], detail))
    return counts, findings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("study", nargs="?", help="one study, by path, file name or title")
    ap.add_argument("--drafts", action="store_true", help="include drafts")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    corpus = dict(claims.studies())
    if args.study:
        slug = library._find(corpus, args.study)
        corpus = {slug: corpus[slug]}
    elif not args.drafts:
        corpus = {s: t for s, t in corpus.items() if library._field(t, "draft") != "true"}
    texts, counts, findings = Texts(), collections.Counter(), []
    for slug, text in corpus.items():
        seen, problems = check_study(slug, text, texts)
        counts += seen
        findings += problems
    if args.json:
        print(json.dumps({"studies": len(corpus), "counts": counts, "findings": [asdict(f) for f in findings]},
                         ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f.study}:{f.line}  [{f.kind}] {f.reference} ({f.version})\n    \"{f.quoted}\"\n    {f.detail}")
        print(f"\n{sum(counts.values())} quotations in {len(corpus)} studies: "
              + ", ".join(f"{n} {kind}" for kind, n in counts.most_common()))
    return 1 if set(counts) - {"ok", "unchecked"} else 0


if __name__ == "__main__":
    sys.exit(main())
