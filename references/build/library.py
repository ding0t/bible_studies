#!/usr/bin/env python3
"""Find and read the studies already written: library_search and library_study.

It reads the pages each time it is asked, so there is no index to rebuild. It looks under
docs/content, or in the folder $BIBLE_STUDIES_DIR names: any folder of markdown studies works, and
the frontmatter and headings this site uses add to the answer where they are present.

    uv run python lookup.py library_search humility
    uv run python lookup.py library_search --reference "Rom 8:28"
    uv run python lookup.py library_search --strongs G5011 --reference "Phil 2"
    uv run python lookup.py library_study humility
"""
from __future__ import annotations

import difflib
import posixpath
import re
import unicodedata

import cross_study_claims as claims
from bible_refs import book_number, takes_book

_LINK = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")
_POINT = re.compile(r"\*\*In one sentence:?\*\*:?\s*(.+?)(?=\n\s*\n|\Z)", re.S)
_VERSES = re.compile(r":(\d+(?:\s*[-–]\s*\d+)?(?:,\s*\d+(?:\s*[-–]\s*\d+)?)*)(?!:)")


def _plain(text: str) -> str:
    """Markdown and HTML as a reader sees them."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*+|`", "", text)).strip()


def _fold(text: str) -> str:
    """Lower case, without accents or vowel points, so 'ταπεινος' finds ταπεινός."""
    bare = (c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return "".join(bare).lower().replace("ς", "σ").replace("’", "'")


def _field(text: str, name: str) -> str | None:
    found = re.search(rf'^{name}:\s*"?(.*?)"?\s*$', claims._frontmatter(text), re.M)
    return found.group(1) if found and found.group(1) else None


def _title(slug: str, text: str) -> str:
    heading = re.search(r"^# (.+)", claims.body_of(text), re.M)
    return _field(text, "title") or (_plain(heading.group(1)) if heading else slug)


def _summary(slug: str, text: str) -> dict[str, object]:
    point = _POINT.search(text)
    return {
        "study": slug,
        "title": _title(slug, text),
        "draft": _field(text, "draft") == "true",
        "point": _plain(point.group(1)) if point else _field(text, "description"),
        "main_passage": _field(text, "primary_passage"),
    }


def _names_passage(sentence: str, pattern: re.Pattern, first: int | None, last: int | None,
                   whole_chapter: bool = False) -> bool:
    """Whether a sentence names these verses. One naming the chapter alone counts if whole_chapter."""
    for hit in pattern.finditer(sentence):
        verses = _VERSES.match(sentence, hit.end())
        if first is None or (verses is None and whole_chapter):
            return True
        if verses is None:
            continue
        for span in verses.group(1).split(","):
            ends = [int(n) for n in re.findall(r"\d+", span)]
            if ends[0] <= last and first <= ends[-1]:
                return True
    return False


@takes_book
def lookup_library_search(term: str | None = None, book: str | None = None, chapter: int | None = None,
                          verse: int | None = None, verse_end: int | None = None, strongs: str | None = None,
                          limit: int = 10) -> dict[str, object]:
    """The studies that cover a topic, a passage or a Hebrew or Greek word, and where they do.

    `term` finds sentences holding every word given, in any order; a * ends a word that may run on
    (humbl* finds humble and humbled). It matches words and not meanings. `strongs` finds the
    studies that tag that word. A passage finds the studies about it (role primary), citing it in
    their frontmatter (cited) or only naming it in the text (prose). Given together, a study must
    meet all of them, and term and strongs must meet in one sentence.
    """
    if not (term or strongs or book):
        raise ValueError("library_search needs a term, a passage or a Strong's number")
    if book and chapter is None:
        raise ValueError("library_search needs a chapter with the book")
    words = [re.compile(rf"(?<!\w){re.escape(w.rstrip('*'))}{'' if w.endswith('*') else r'(?!\w)'}")
             for w in _fold(term or "").split() if w.strip("*")]
    if term and not words:
        raise ValueError(f"nothing to search for in {term!r}")
    number = re.fullmatch(r"([GH])0*(\d+)[a-z]?", (strongs or "").strip(), re.IGNORECASE)
    if strongs and not number:
        raise ValueError(f"{strongs!r} is not a Strong's number like G5011 or H6031")
    tagged = number and re.compile(rf"\b{number[1].upper()}0*{number[2]}(?!\d)")
    pattern = book and claims._chapter_pattern(book_number(book), chapter)
    last = verse_end or verse

    found = []
    for slug, text in claims.studies():
        role = None
        if book:
            for name, field in (("primary", "primary_passage"), ("cited", "bible_references")):
                if role is None and any(claims.parse_chapter(ref) == (book_number(book), chapter)
                                        and _names_passage(ref, pattern, verse, last, whole_chapter=True)
                                        for ref in claims.frontmatter_refs(text, field)):
                    role = name
        where, named = [], False
        title = _title(slug, text)
        for heading, raw in claims.sentences(text):
            # the title, the point and the outline are given or repeated elsewhere
            if heading == "Study outline" or raw == title or raw.startswith("**In one sentence"):
                continue
            in_passage = bool(book) and _names_passage(raw, pattern, verse, last)
            named = named or in_passage
            if (words or tagged) and not (all(w.search(_fold(_plain(raw))) for w in words)
                                          and (not tagged or tagged.search(raw))):
                continue
            if words or tagged or in_passage:
                where.append({"section": _plain(heading), "sentence": _plain(raw)[:300]})
        if book and role is None and not named:
            continue
        summary = _summary(slug, text)
        about = _fold(" ".join([str(summary["title"]), str(summary["point"]), _field(text, "tags") or ""]))
        central = bool(words) and all(w.search(about) for w in words)
        if not (where or central or (role and not words and not tagged)):
            continue
        if book:
            summary["role"] = role or "prose"
        if words:
            summary["in_title_point_or_tags"] = central
        found.append(summary | {"mentions": len(where), "where": where[:2]})
    found.sort(key=lambda s: (claims.ROLE_ORDER[s.get("role", "primary")], not s.get("in_title_point_or_tags"),
                              -s["mentions"], s["study"]))
    return {"found": len(found), "studies": found[:limit]}


def _find(corpus: dict[str, str], study: str) -> str:
    wanted = study.strip().removeprefix("docs/content/").strip("/").removesuffix(".md").lower()
    names = {slug: (slug.removesuffix(".md"), slug.removesuffix(".md").removesuffix("/index").split("/")[-1],
                    _title(slug, text).lower()) for slug, text in corpus.items()}
    for position, name_given in enumerate((wanted, wanted.replace(" ", "-"), wanted)):
        same = [slug for slug, name in names.items() if name[position] == name_given]
        if len(same) == 1:
            return same[0]
        if same:
            raise ValueError(f"{study!r} is the name of {len(same)} studies: {', '.join(same)}")
    known = {n: slug for slug, name in names.items() for n in name[1:]}
    near = [known[n] for n in difflib.get_close_matches(wanted, known, n=3, cutoff=0.5)]
    raise ValueError(f"no study called {study!r}" + (f"; closest: {', '.join(dict.fromkeys(near))}" if near else ""))


def lookup_library_study(study_path: str) -> dict[str, object]:
    """One study at a glance: its point, key takeaways, outline and passages, and the studies it is tied to.

    Named by its path under the studies folder, its file name or its title. `links` are the studies
    it links to and those that link to it; `same_passage` are the others written on a chapter of
    its main passage, linked or not. A draft is marked everywhere it appears.
    """
    corpus = dict(claims.studies())
    slug = _find(corpus, study_path)
    text = corpus[slug]

    def linked(page: str) -> set[str]:
        return {posixpath.normpath(posixpath.join(posixpath.dirname(page), to)) for to in _LINK.findall(corpus[page])}

    def named(slugs) -> list[dict]:
        return [{"study": s, "title": _title(s, corpus[s])}
                | ({"draft": True} if _field(corpus[s], "draft") == "true" else {}) for s in sorted(slugs)]

    takeaways: dict[str, str] = {}
    outline, inside, part = [], False, None
    fenced = False
    for line in claims.body_of(text).split("\n"):
        fenced ^= line.lstrip().startswith("```")
        heading = None if fenced else re.match(r"(#{2,3}) (.+)", line)
        if heading:
            level, title = len(heading[1]), _plain(re.sub(r"\{[^}]*\}\s*$", "", heading[2]))
            inside = title.lower() == "key takeaways" if level == 2 else inside
            part = title if inside and level == 3 else None
            if level == 2:
                outline.append({"section": title, "parts": []})
            elif outline:
                outline[-1]["parts"].append(title)
        elif part and line.strip():
            takeaways[part] = f"{takeaways.get(part, '')} {_plain(line.lstrip('> '))}".strip()

    chapters = {claims.parse_chapter(r) for r in claims.frontmatter_refs(text, "primary_passage")} - {None}
    return _summary(slug, text) | {
        "tags": re.findall(r'"([^"]+)"', _field(text, "tags") or ""),
        "takeaways": takeaways,
        "outline": [s if s["parts"] else {"section": s["section"]} for s in outline],
        "passages": claims.frontmatter_refs(text, "bible_references"),
        "links": {"to": named((linked(slug) & corpus.keys()) - {slug}),
                  "from": named(s for s in corpus if s != slug and slug in linked(s))},
        "same_passage": named(s for s, other in corpus.items() if s != slug and chapters & {
            claims.parse_chapter(r) for r in claims.frontmatter_refs(other, "primary_passage")}),
    }
