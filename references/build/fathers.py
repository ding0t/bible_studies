"""Look things up in the early church writings that fathers_text.py put in bible-text.db.

    uv run python lookup.py fathers_read "Irenaeus, Against Heresies 3.3.4"
    uv run python lookup.py fathers_search "thousand years"
    uv run python lookup.py fathers_on_passage "John 1:14"

A father is a reader of Scripture, however early. These answer "who read it this way, and when?".
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata

from bible_refs import takes_book

GREEK = "fathers-lake-grc"
_HOW = {"quoted": 0, "compared": 1, "discussed": 2}
_MAX_SECTIONS = 40

# app/src/connector/fathers.js reads a citation by the same rules; tests on both sides use fathers_citations.json.
_SMALL = set("a an and at by epistle epistles for in letter letters of on saint st the to".split())
_NUMBER_WORDS = {"first": "1", "second": "2", "i": "1", "ii": "2"}
_KINDS = {"vis": "Vision", "man": "Mandate", "com": "Mandate", "sim": "Similitude", "par": "Similitude"}
_UNNUMBERED = {"pref": (0, "preface"), "append": (-1, "appendix")}  # and the numbers they are read as
_PLACE_WORDS = {"book", "bk", "chapter", "chap", "ch", "section", "sect"}
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def fold(text: str) -> str:
    bare = (c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return "".join(bare).lower().replace("ς", "σ").replace("\N{RIGHT SINGLE QUOTATION MARK}", "'")


def _tokens(text: str) -> list[str]:
    # "H.E." and "A.H." are Eusebius's and Irenaeus's titles; other single letters may be Roman numerals
    return re.findall(r"[^\W_]+", re.sub(r"\b(h|a)\.\s*(e|h)\b", r"\1\2", fold(text)))


def _number(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    if not re.fullmatch(r"[ivxlc]+", token):
        return None
    values = [_ROMAN[c] for c in token]
    return sum(-v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values))


def _part(token: str) -> int | None:
    return next((n for start, (n, _) in _UNNUMBERED.items() if token.startswith(start)), _number(token))


def _name_words(tokens) -> list[str]:
    return [_NUMBER_WORDS.get(t, t) for t in tokens if t not in _SMALL]


def writings(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM father_writings ORDER BY position")]


def cite(writing: dict, chapter: str | None = None, section: str | None = None) -> str:
    alone = writing["title"] == "1 Clement" or writing["author"].startswith(("Unknown", "Hermas", "The church"))
    name = writing["title"] if alone else f"{writing['author'].split(' of ')[0]}, {writing['title']}"
    return " ".join(filter(None, [name, ".".join(filter(None, [chapter, section]))]))


def _matching(all_writings: list[dict], name: list[str]) -> list[dict]:
    def bag(w):
        return set(_name_words(_tokens(f"{w['author']} {w['title']} {w['names'].replace('|', ' ')}")))

    def known(token, words):
        return token in words or (len(token) > 2 and any(word.startswith(token) for word in words))

    found = [w for w in all_writings if name and all(known(t, bag(w)) for t in name)]
    if len(found) > 1:
        titled = [w for w in found if set(_name_words(_tokens(w["title"]))) <= set(name)]
        first = [w for w in found if w["main"] and all(known(t, set(_name_words(_tokens(w["author"])))) for t in name)]
        return next((only for only in (first, titled) if len(only) == 1), found)
    return found


def resolve(all_writings: list[dict], citation: str) -> tuple[dict, str | None, list[int], int | None]:
    """'Irenaeus, Adv. Haer. III.3.4' -> (the writing, None, [3, 3, 4], None). The second part is Hermas's Vision,
    Mandate or Similitude and the last the end of a range. ValueError says which writings a loose name could mean."""
    text = re.sub(r"[\u2010-\u2015]", "-", citation)
    end = re.search(r"\d\s*-\s*(\d+)\s*$", text)
    tokens = _tokens(text[:end.start(1)] if end else text)
    place: list[str] = []
    while tokens and (_part(tokens[-1]) is not None or tokens[-1] in _PLACE_WORDS
                      or (tokens[-1][:3] in _KINDS and place and len(tokens) > 1)):
        place.insert(0, tokens.pop())
    # "Hermas, Vis. 1.1" and "Apology 1, 66": what looked like the place may begin with part of the name
    for take in (0, 1):
        name = _name_words([*tokens, *place[:take]])
        found = _matching(all_writings, name)
        if len(found) == 1:
            place = place[take:]
            break
    else:
        found = _matching(all_writings, _name_words(tokens))
        if not found:
            raise ValueError(f"no writing here is called {citation!r}. Held: "
                             + "; ".join(cite(w) for w in all_writings))
        raise ValueError(f"{citation!r} could be " + "; ".join(cite(w) for w in found) + ". Give the title too.")
    kind = next((_KINDS[t[:3]] for t in place if t[:3] in _KINDS), None)
    numbers = [n for t in place if (n := _part(t)) is not None]
    return found[0], kind, numbers, int(end[1]) if end else None


def _named(found_in: list[dict]) -> list[dict]:
    """Each writing once, with what a reader must be told of it and how many of the finds are its own."""
    counts: dict[str, dict] = {}
    for w in found_in:
        row = counts.setdefault(w["writing"], {"writing": cite(w), "date": w["date"], "found": 0})
        row["found"] += 1
        if w["authorship"]:
            row["authorship"] = w["authorship"]
    return list(counts.values())


def _about(w: dict) -> dict:
    return {k: w[k] for k in ("author", "title", "date", "authorship", "link") if w[k]}


def _sections(conn, w: dict, kind: str | None, numbers: list[int], end: int | None):
    """(rows asked for, remark) or (None, contents) when no single chapter is named."""
    rows = conn.execute("SELECT chapter, section, heading, text, position FROM father_text "
                        "WHERE writing=? AND work_id=? ORDER BY position", (w["writing"], w["work_id"])).fetchall()
    chapters = list(dict.fromkeys((r["chapter"], r["heading"]) for r in rows))
    names = [c for c, _ in chapters]
    depth = 2 if any("." in c for c in names) else 1
    if any(" " in c and "." in c for c in names) and not kind and numbers:
        raise ValueError(f"cite {w['title']} by Vision, Mandate or Similitude, e.g. 'Hermas, Mandate 4.1'")
    unnumbered = dict(_UNNUMBERED.values())
    if numbers and unnumbered.get(numbers[0]) in names:
        depth = 1
    if len(numbers) < depth:
        if len(names) == 1:
            return rows, None
        start = f"{kind} {numbers[0]}." if kind and numbers else f"{numbers[0]}." if numbers else kind or ""
        return None, [(c, h) for c, h in chapters if c.startswith(start)] or chapters

    def label(parts):
        text = ".".join(unnumbered.get(n, str(n)) for n in parts)
        return f"{kind} {text}" if kind else text

    chapter, rest = label(numbers[:depth]), numbers[depth:]
    here = [r for r in rows if r["chapter"] == chapter]
    if not here:
        near = [c for c in names if depth == 1 or c.startswith(chapter.rpartition(".")[0] + ".")] or names
        raise ValueError(f"{cite(w)} has no {chapter}. It runs from {near[0]} to {near[-1]}")
    if not rest:
        if end:
            wanted = {label([*numbers[:depth - 1], n]) for n in range(numbers[depth - 1], end + 1)}
            here = [r for r in rows if r["chapter"] in wanted]
        return here, None
    numbered = [r for r in here if r["section"] and r["section"].isdigit()]
    if not numbered:
        return here, "This edition does not number the sections of this chapter, so all of it is given."
    asked = [r for r in numbered if rest[0] <= int(r["section"]) <= (end or rest[0])]
    if asked:
        return asked, None
    before = [r for r in numbered if int(r["section"]) < rest[0]]
    if not before or rest[0] > int(numbered[-1]["section"]) + 9:
        raise ValueError(f"{cite(w, chapter)} has sections {numbered[0]['section']} to {numbered[-1]['section']}")
    return before[-1:], (f"This edition prints no number {rest[0]} here. Those words are in or just after "
                         f"section {before[-1]['section']}, which is given.")


def lookup_read(conn: sqlite3.Connection, citation: str, notes: bool = False) -> dict[str, object]:
    """An early church writing by its usual citation, or its contents when no chapter is given.

    The Apostolic Fathers come with the Greek. `notes` adds the editors' footnotes, of 1885-1913.
    """
    w, kind, numbers, end = resolve(writings(conn), citation)
    rows, extra = _sections(conn, w, kind, numbers, end)
    about = _about(w)
    if rows is None:
        return {**about, "contents": [{"chapter": c, "heading": h} if h else {"chapter": c} for c, h in extra]}
    sections = []
    for r in rows[:_MAX_SECTIONS]:
        key = (w["writing"], r["chapter"], r["section"])
        section = {"citation": cite(w, r["chapter"], r["section"]), "text": r["text"]}
        if greek := conn.execute("SELECT text FROM father_text WHERE writing=? AND chapter=? AND section IS ? "
                                 "AND work_id=?", (*key, GREEK)).fetchone():
            section["greek"] = greek["text"]
        verses = conn.execute("SELECT DISTINCT book, bible_chapter, verse, verse_end, how FROM father_citations "
                              "WHERE writing=? AND chapter=? AND section IS ?", key).fetchall()
        if verses:
            section["verses"] = [verse_label(v) + ("" if v["how"] == "quoted" else f" ({v['how']})") for v in verses]
        if notes:
            section["notes"] = [n for (n,) in conn.execute(
                "SELECT text FROM father_notes WHERE writing=? AND chapter=? AND section IS ?", key)]
        sections.append(section)
    answer = {**about, "heading": rows[0]["heading"], "sections": sections, "edition": w["work_id"]}
    whole = conn.execute("SELECT DISTINCT book, bible_chapter, verse, verse_end, how FROM father_citations WHERE writing=? "
                         "AND chapter=? AND section IS NULL", (w["writing"], rows[0]["chapter"])).fetchall()
    if whole and rows[0]["section"]:
        answer["verses_in_this_chapter"] = [verse_label(v) for v in whole]
    if len(rows) > _MAX_SECTIONS:
        answer["more"] = f"{len(rows) - _MAX_SECTIONS} more sections: ask for a chapter at a time"
    if extra:
        answer["remark"] = extra
    return answer


def verse_label(r) -> str:
    text = f"{r['book']} {r['bible_chapter']}"
    if r["verse"]:
        text += f":{r['verse']}" + (f"-{r['verse_end']}" if r["verse_end"] else "")
    return text


def _excerpt(text: str, at: int, room: int = 320) -> str:
    start = max(0, at - room // 3)
    if start:
        start = text.find(" ", start) + 1
    stop = start + room
    piece = re.sub(r"\s+", " ", text[start:stop] if stop >= len(text) else text[start:stop].rsplit(" ", 1)[0])
    return ("\N{HORIZONTAL ELLIPSIS}" if start else "") + piece + ("\N{HORIZONTAL ELLIPSIS}" if stop < len(text) else "")


def lookup_search(conn: sqlite3.Connection, term: str, writing: str | None = None, limit: int = 10) -> dict[str, object]:
    """Sections of the early church writings that hold every word of `term`, in any order.

    Sections with the words together as a phrase come first, then the earlier writings. It matches words and not
    meanings; a * ends a word that may run on (baptis*). Greek words search the Greek of the Apostolic Fathers.
    `writing` narrows it to an author or a title.
    """
    words = [w for w in fold(term).split() if w.strip("*")]
    if not words:
        raise ValueError("fathers_search needs a word to look for")
    patterns = [re.compile(rf"(?<!\w){re.escape(w.rstrip('*'))}{'' if w.endswith('*') else r'(?!\w)'}") for w in words]
    phrase = re.compile(r"\W+".join(p.pattern for p in patterns))
    held = {w["writing"]: w for w in writings(conn)}
    if writing:
        named = _matching(list(held.values()), _name_words(_tokens(writing)))
        if not named:
            raise ValueError(f"no writing here is called {writing!r}")
        # the author alone means everything of theirs, not the one a citation would mean
        author = {w["author"] for w in named}
        only = set(_name_words(_tokens(writing))) <= set(_name_words(_tokens(" ".join(author))))
        held = {k: w for k, w in held.items() if w in named or (only and w["author"] in author)}
    greek = bool(re.search(r"[Ͱ-Ͽἀ-῿]", term))
    found = []
    for r in conn.execute("SELECT writing, chapter, section, heading, text FROM father_text WHERE "
                          + ("work_id=?" if greek else "work_id<>?") + " ORDER BY position", (GREEK,)):
        if r["writing"] not in held:
            continue
        folded = fold(r["text"])
        hits = [p.search(folded) for p in patterns]
        if not all(hits):
            continue
        together = phrase.search(folded)
        # folding a letter can change its length, so the place in the text is near and not exact
        at = int((together or hits[0]).start() * len(r["text"]) / max(1, len(folded)))
        w = held[r["writing"]]
        found.append((together is None, w, {"citation": cite(w, r["chapter"], r["section"]), "date": w["date"],
                                            "heading": r["heading"], "excerpt": _excerpt(r["text"], at)}))
    found.sort(key=lambda f: f[0])
    return {"found": len(found), "as_a_phrase": sum(not apart for apart, _, _ in found),
            "writings": _named([w for _, w, _ in found]), "matches": [row for _, _, row in found[:limit]]}


@takes_book
def lookup_on_passage(conn: sqlite3.Connection, book: str, chapter: int, verse: int | None = None,
                      verse_end: int | None = None, limit: int = 25) -> dict[str, object]:
    """Where the early church writings use a Bible passage, by the verses their editors' footnotes name.

    `how` is the editor's note: quoted (the note only names the verse), compared (it says to compare it), or
    discussed (the editor writes about something and mentions it, so it may not be the father's own use).
    """
    last = verse_end or verse
    rows = conn.execute(
        "SELECT c.*, t.heading FROM father_citations c JOIN father_writings w USING (writing) "
        "LEFT JOIN (SELECT writing, chapter, MAX(heading) AS heading FROM father_text WHERE work_id<>? "
        "GROUP BY writing, chapter) t ON t.writing=c.writing AND t.chapter=c.chapter "
        "WHERE c.book=? AND c.bible_chapter=? AND (? IS NULL OR c.verse IS NULL OR "
        "(c.verse<=? AND COALESCE(c.verse_end, c.verse)>=?)) ORDER BY w.position, c.rowid",
        (GREEK, book, chapter, verse, last, verse)).fetchall()
    held = {w["writing"]: w for w in writings(conn)}
    places: dict[tuple, dict] = {}
    for r in rows:
        w = held[r["writing"]]
        key = (r["writing"], r["chapter"], r["section"], verse_label(r))
        place = {"citation": cite(w, r["chapter"], r["section"]), "date": w["date"], "verse": verse_label(r), "how": r["how"],
                 "heading": r["heading"], "words": r["words"]}
        if key not in places or _HOW[r["how"]] < _HOW[places[key]["how"]]:
            places[key] = {k: v for k, v in place.items() if v}
    ranked = sorted(places.values(), key=lambda p: (_HOW[p["how"]], ":" not in p["verse"]))
    answer = {"found": len(ranked), "writings": _named([held[key[0]] for key in places]), "matches": ranked[:limit]}
    if not ranked:
        answer["warning"] = ("No editor's note here names this verse. That does not show that no father used it: "
                             "notes are fewest for Hermas and the short fragments. Try fathers_search with its words.")
    return answer
