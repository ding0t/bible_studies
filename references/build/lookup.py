#!/usr/bin/env python3
"""The one way to make a reference lookup.

The MCP server, a batch, a study's recorded evidence and the command line all call through here,
so a request means the same thing and fails the same way wherever it is made:

    prepare()  reads the arguments: any book name or code, `reference="Rom 8:28-30"` in place of
               book/chapter/verse, and either word for a thing that has two (translation or work_id,
               strongs or strongs_id). What it cannot read is refused with what the lookup takes.
    execute()  runs one prepared request and says how it went: ok, error or unavailable. An empty
               answer to a good request carries a note; a reference no Bible has is an error.
    fit()      shortens an answer too long to be read, and says what was left out.

No query lives here: every entry in REGISTRY is a function in the library module that owns the data.
Add a lookup by writing that function and one line below.

Command line:
    uv run python lookup.py                                    every lookup and its arguments
    uv run python lookup.py bible_passage "Rom 8:28-30"
    uv run python lookup.py study_verse "John 6:34" --work-id ESV
    uv run python lookup.py bible_concordance --strongs G932 --count-only
    uv run python lookup.py --batch requests.json              or - for standard input
It prints JSON and exits 0 found, 1 nothing found, 2 bad request, 3 source unavailable or too slow.
"""
from __future__ import annotations

import difflib
import functools
import inspect
import json
import sqlite3
import sys
import time
import types
import typing
from dataclasses import dataclass, field

import bible_refs
import dictionary_lookup
import edersheim
import fathers
import library
import query
import source_catalog
import study_gaps
import study_notes_query
import study_structure
import twot_lookup
import word_study

# How often SQLite runs the progress handler, in VM instructions. Low enough that a long scan is
# interrupted promptly, high enough that the callback is not a measurable cost on fast queries.
_PROGRESS_INTERVAL = 2000
DEFAULT_BUDGET_SECONDS = 30.0


@dataclass(frozen=True)
class Spec:
    """One lookup: its library function, and the database whose connection it takes first."""
    fn: typing.Callable
    source: str  # 'bible-text' | 'study-notes' | 'none'
    # Parameters a caller may not set, each with the reason.
    hidden: dict = field(default_factory=dict)


REGISTRY: dict[str, Spec] = {
    # bible-text.db
    "bible_word": Spec(query.lookup_word_annotated, "bible-text"),
    "bible_concordance": Spec(query.lookup_concordance, "bible-text"),
    "bible_word_study": Spec(word_study.lookup_word_study, "bible-text"),
    "bible_dictionary": Spec(dictionary_lookup.lookup_dictionary, "bible-text"),
    "bible_words_by_meaning": Spec(dictionary_lookup.lookup_words_by_meaning, "bible-text"),
    "bible_search": Spec(query.lookup_search, "bible-text"),
    "bible_domain": Spec(query.lookup_domain, "bible-text"),
    "bible_verse": Spec(query.lookup_verse, "bible-text"),
    "bible_syntax": Spec(query.lookup_syntax, "bible-text"),
    "bible_passage": Spec(query.lookup_passage, "bible-text"),
    "bible_crossref": Spec(query.lookup_crossref, "bible-text"),
    "bible_parallel": Spec(query.lookup_parallel, "bible-text"),
    "bible_links": Spec(query.lookup_links, "bible-text"),
    "bible_interlinear": Spec(query.lookup_interlinear, "bible-text"),
    "bible_alignment_diff": Spec(query.lookup_alignment_diff, "bible-text",
                                 {"tally": "alignment_ranking.py's running total, not a request"}),
    "bible_grammar": Spec(query.lookup_grammar, "bible-text"),
    "bible_translation_notes": Spec(query.lookup_translation_notes, "bible-text"),
    "bible_variants": Spec(query.lookup_variants, "bible-text"),
    "dss_text": Spec(query.lookup_dss_text, "bible-text"),
    "bible_trace": Spec(query.lookup_trace, "bible-text"),
    "bible_align": Spec(query.lookup_alignment, "bible-text"),
    "bible_section": Spec(query.lookup_section, "bible-text"),
    "bible_names": Spec(query.lookup_names, "bible-text"),
    "bible_lists": Spec(query.lookup_lists, "bible-text"),
    "bible_works": Spec(query.list_works, "bible-text"),
    "fathers_search": Spec(fathers.lookup_search, "bible-text"),
    "fathers_read": Spec(fathers.lookup_read, "bible-text"),
    "fathers_on_passage": Spec(fathers.lookup_on_passage, "bible-text"),
    "review_gaps": Spec(study_gaps.lookup_gaps, "bible-text"),
    # study-notes.db
    "study_verse": Spec(study_notes_query.lookup_verse, "study-notes"),
    "study_search": Spec(study_notes_query.lookup_search, "study-notes"),
    "study_esv_tags": Spec(study_notes_query.lookup_esv_tags, "study-notes"),
    "study_note": Spec(study_notes_query.lookup_note, "study-notes"),
    "study_intro": Spec(study_notes_query.lookup_intro, "study-notes"),
    "study_article": Spec(study_notes_query.lookup_article, "study-notes"),
    "study_works": Spec(study_notes_query.list_works, "study-notes",
                        {"with_counts": "scans both large tables; from study_notes_query.py only"}),
    "study_status": Spec(study_notes_query.availability, "none"),
    # files: the TWOT root map, Edersheim's Appendix IX, sources.toml, the studies themselves
    "twot_root": Spec(twot_lookup.lookup_root, "none"),
    "twot_strongs": Spec(twot_lookup.lookup_strongs, "none"),
    "twot_lemma": Spec(twot_lookup.lookup_lemma, "none"),
    "edersheim_messianic": Spec(edersheim.lookup_edersheim, "none"),
    "source_profile": Spec(source_catalog.lookup_profile, "none"),
    "read_structure": Spec(study_structure.lookup_structure, "none"),
    "library_search": Spec(library.lookup_library_search, "none"),
    "library_study": Spec(library.lookup_library_study, "none"),
}


# ---------------------------------------------------------------------------
# Reading a request
# ---------------------------------------------------------------------------

# Names for one argument. A caller may use any of a group; the lookup receives the one it declares.
_SYNONYMS = (
    ("translation", "work_id", "work", "version"),
    ("strongs", "strongs_id", "strong", "strongs_number"),
    ("chapter", "start_chapter"),
    ("verse", "verse_start", "start_verse"),
    ("verse_end", "end_verse", "to_verse"),
    ("term", "phrase", "query", "search", "text"),
    ("from_scheme", "scheme"),
    ("study_path", "path", "study"),
    ("limit", "max_results"),
)
_REFERENCE_NAMES = ("reference", "ref", "passage")
_SCHEME_NAMES = {"hebrew": "masoretic", "mt": "masoretic", "greek": "lxx", "septuagint": "lxx",
                 "vulgate": "latin"}


@functools.cache
def _parameters(fn: typing.Callable, hidden: tuple[str, ...] = ()) -> dict[str, inspect.Parameter]:
    return {name: p for name, p in inspect.signature(fn).parameters.items()
            if name != "conn" and name not in hidden}


_UNIONS = (typing.Union, types.UnionType)


@functools.cache
def _types(fn: typing.Callable) -> dict[str, tuple]:
    hints = typing.get_type_hints(inspect.unwrap(fn))
    return {name: tuple(t for t in (typing.get_args(hint) if typing.get_origin(hint) in _UNIONS else (hint,))
                        if t is not type(None)) for name, hint in hints.items()}


def signature(name: str) -> str:
    """'book, chapter, verse, [translation]' -- the optional ones in brackets."""
    spec = REGISTRY[name]
    return ", ".join(p if v.default is inspect.Parameter.empty else f"[{p}]"
                     for p, v in _parameters(spec.fn, tuple(spec.hidden)).items())


def _typed(name: str, value, kinds: tuple):
    if isinstance(value, str) and str not in kinds:
        text = value.strip()
        if int in kinds and text.lstrip("-").isdigit():
            return int(text)
        if float in kinds:
            try:
                return float(text)
            except ValueError:
                pass
        if bool in kinds and text.lower() in ("true", "false"):
            return text.lower() == "true"
        if int in kinds or float in kinds or bool in kinds:
            wanted = "true or false" if bool in kinds else "a number"
            raise ValueError(f"{name} must be {wanted}, not {value!r}")
    if int in kinds and isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _place(args: dict, name: str, value, taken: dict, given_as: str) -> None:
    if taken.get(name) is not None and taken[name] != value:
        raise ValueError(f"{given_as} and {name} disagree ({value!r}, {taken[name]!r}); give one")
    taken[name] = value


def _apply_reference(tool: str, text: str, taken: dict, params: dict) -> None:
    """Spread one reference over whichever of book, chapter and verse this lookup takes."""
    if "book" not in params:
        raise ValueError(f"{tool} does not take a reference")
    ref = bible_refs.parse_reference(text)
    first = "verse_start" if "verse_start" in params else "verse"
    parts = {"book": ref.book, "chapter": ref.chapter, first: ref.verse,
             "end_chapter": ref.end_chapter, "verse_end": ref.verse_end}
    for name, value in parts.items():
        if value is None or (name == "verse_end" and value == ref.verse and not ref.end_chapter):
            continue
        if name not in params:
            if name in ("verse_end", "end_chapter"):
                other = "bible_passage reads a range" if name == "verse_end" else "ask one chapter at a time"
                raise ValueError(f"{tool} takes one {'verse' if name == 'verse_end' else 'chapter'}, "
                                 f"not {text!r}; {other}")
            continue  # study_intro takes a book: "Matt 5" still names it
        _place(taken, name, value, taken, f"reference {text!r}")


def prepare(tool: str, args: dict, fn: typing.Callable | None = None) -> dict:
    """The arguments as the lookup declares them, or ValueError saying what it takes.

    `fn` is for the MCP tools that are not lookups (passage_brief), so they read a passage the
    same way.
    """
    if fn is None:
        spec = REGISTRY[tool]
        fn, params = spec.fn, _parameters(spec.fn, tuple(spec.hidden))
    else:
        params = _parameters(fn)
    takes = ", ".join(p if v.default is inspect.Parameter.empty else f"[{p}]" for p, v in params.items())
    given = {k: v for k, v in args.items() if v is not None}
    taken: dict = {}
    reference = None
    for name, value in given.items():
        if name in params:
            _place(taken, name, value, taken, name)
            continue
        if name in _REFERENCE_NAMES:
            reference = value
            continue
        target = next((other for group in _SYNONYMS if name in group for other in group
                       if other in params), None)
        if target is None:
            more = "; bible_passage reads a range" if name in ("verse_end", "end_verse") else ""
            raise ValueError(f"{tool} does not take {name!r}. It takes: {takes or 'nothing'}{more}")
        _place(taken, target, value, taken, name)

    # "Rom 8:28" in the book argument, and "28-30" in the verse one, are both unmistakable.
    if reference is None and "chapter" not in taken and isinstance(taken.get("book"), str) \
            and "book" in params and not bible_refs.find_book(taken["book"]) \
            and any(c.isdigit() for c in taken["book"][1:]):
        reference = taken.pop("book")
    first = "verse_start" if "verse_start" in params else "verse"
    if isinstance(taken.get(first), str) and "-" in taken[first].strip("- "):
        if "verse_end" not in params:
            raise ValueError(f"{tool} takes one verse, not {taken[first]!r}; bible_passage reads a range")
        taken[first], taken["verse_end"] = (part.strip() for part in taken[first].split("-", 1))
    if reference is not None:
        _apply_reference(tool, reference, taken, params)

    kinds = _types(fn)
    taken = {name: _typed(name, value, kinds.get(name, ())) for name, value in taken.items()}
    if isinstance(taken.get("book"), str) and taken["book"]:
        taken["book"] = bible_refs.resolve_book(taken["book"])
    if isinstance(taken.get("from_scheme"), str):
        scheme = taken["from_scheme"].lower()
        taken["from_scheme"] = _SCHEME_NAMES.get(scheme, scheme)
    missing = [n for n, p in params.items() if p.default is inspect.Parameter.empty and n not in taken]
    if missing:
        hint = " (or reference='Rom 8:28')" if {"book", "chapter", "verse"} & set(missing) else ""
        raise ValueError(f"{tool} needs {', '.join(missing)}{hint}. It takes: {takes}")
    if taken.get(first) and taken.get("verse_end") and not taken.get("end_chapter") \
            and taken["verse_end"] < taken[first]:
        raise ValueError(f"verse_end {taken['verse_end']} is before verse {taken[first]}")
    return {name: taken[name] for name in params if name in taken}


# ---------------------------------------------------------------------------
# Running it
# ---------------------------------------------------------------------------

class Deadline:
    """Wall-clock budget for one request or a whole batch."""

    def __init__(self, budget_seconds: float):
        self.budget = max(0.0, float(budget_seconds))
        self.started = time.monotonic()

    @property
    def remaining(self) -> float:
        return self.budget - (time.monotonic() - self.started)

    @property
    def expired(self) -> bool:
        return self.remaining <= 0


@dataclass
class Connections:
    """One connection per database, opened on first use and shared by every request in a batch."""
    deadline: Deadline
    _open: dict = field(default_factory=dict)
    _failed: dict = field(default_factory=dict)

    def get(self, source: str):
        """(conn, unavailable_dict). Exactly one is not None; 'none' yields (None, None)."""
        if source == "none":
            return None, None
        if source in self._failed:
            return None, self._failed[source]
        if source in self._open:
            return self._open[source], None
        try:
            conn = query.connect() if source == "bible-text" else study_notes_query.connect()
        except study_notes_query.SourceUnavailable as e:
            self._failed[source] = e.as_dict()
            return None, self._failed[source]
        except FileNotFoundError as e:
            self._failed[source] = {
                "available": False,
                "reason": str(e),
                "remedy": "From references/build: `uv run python fetch_open_edition.py` downloads the open texts; "
                          "`uv run python build.py` builds every text.",
            }
            return None, self._failed[source]
        conn.set_progress_handler(lambda: 1 if self.deadline.expired else 0, _PROGRESS_INTERVAL)
        self._open[source] = conn
        return conn, None

    def close(self):
        for conn in self._open.values():
            conn.set_progress_handler(None, 0)
            conn.close()
        self._open.clear()


# The parts of an answer that hold findings, as against the echo of the question.
_FINDINGS = ("text", "morphology", "verses", "matches", "words", "rows", "connections", "leads",
             "links_from", "links_to", "sections", "parallels", "parallel_to", "individuals",
             "unlinked_places", "entries", "readings", "lines", "fragments", "notes", "about",
             "mentioned_in", "studies")


def is_empty(value) -> bool:
    """Whether an answer found nothing."""
    if isinstance(value, dict):
        findings = [value[k] for k in _FINDINGS if k in value]
        return bool(findings) and not any(findings)
    return value is None or value == []


def execute(tool: str, args: dict, connections: Connections) -> dict:
    """Run one prepared request. Never raises for anything the caller or a source got wrong."""
    spec = REGISTRY[tool]
    deadline = connections.deadline
    conn, unavailable = connections.get(spec.source)
    if unavailable is not None:
        return {"status": "unavailable", "tool": tool, "source": spec.source, **unavailable}
    started = time.monotonic()
    try:
        value = spec.fn(conn, **args) if conn is not None else spec.fn(**args)
        record = {"status": "ok", "tool": tool, "result": value}
        if is_empty(value) and not (isinstance(value, dict) and value.get("warning")):
            problem = _no_such_reference(tool, args, connections)
            if problem:
                record = {"status": "error", "tool": tool, "error": problem}
            else:
                record["note"] = "Nothing recorded for this. The request was read correctly."
        if spec.source == "bible-text" and is_empty(value) and record["status"] == "ok" \
                and (left_out := query.edition_note(conn)):
            # beside any warning too, which would blame the reader's spelling
            record["note"] = f"{record.get('note', '')} {left_out}".strip()
    except sqlite3.OperationalError as e:
        # The progress handler aborts with "interrupted" when the budget runs out.
        timed_out = "interrupt" in str(e).lower()
        record = {"status": "timed_out" if timed_out else "error", "tool": tool,
                  "error": f"exceeded the budget of {deadline.budget}s" if timed_out else str(e)}
    except study_notes_query.SourceUnavailable as e:
        record = {"status": "unavailable", "tool": tool, **e.as_dict()}
    except FileNotFoundError as e:
        record = {"status": "unavailable", "tool": tool, "available": False, "reason": str(e),
                  "remedy": "Check the path; external files need $BIBLE_MEDIA_ROOT mounted."}
    except (ValueError, TypeError, KeyError) as e:
        record = {"status": "error", "tool": tool, "error": str(e)}
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return record


def _no_such_reference(tool: str, args: dict, connections: Connections) -> str | None:
    if not (args.get("book") and args.get("chapter")):
        return None
    conn, unavailable = connections.get("bible-text")
    if unavailable is not None:
        return None
    return query.missing_reference(conn, args["book"], args["chapter"],
                                   args.get("verse") or args.get("verse_start"),
                                   args.get("from_scheme") or "english")


def call(tool: str, args: dict, budget_seconds: float = DEFAULT_BUDGET_SECONDS) -> dict:
    """One lookup, start to finish: {"status", "tool", "result" or "error", ...}."""
    if tool not in REGISTRY:
        close = difflib.get_close_matches(tool, REGISTRY, n=3)
        return {"status": "error", "tool": tool, "error": f"unknown lookup {tool!r}"
                + (f"; did you mean {' or '.join(close)}?" if close else "; run lookup.py for the list")}
    try:
        prepared = prepare(tool, args)
    except ValueError as e:
        return {"status": "error", "tool": tool, "error": str(e)}
    connections = Connections(Deadline(budget_seconds))
    try:
        return execute(tool, prepared, connections)
    finally:
        connections.close()


# ---------------------------------------------------------------------------
# Writing the answer
# ---------------------------------------------------------------------------

def dumps(value) -> str:
    """Compact JSON, one list row or one result to a line. Indenting it cost a third to a half of
    every answer, in the month's logs, for a reader that does not need it."""
    def compact(v) -> str:
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"), default=str)

    if isinstance(value, list) and value:
        return "[" + ",\n".join(compact(v) for v in value) + "]"
    if isinstance(value, dict) and isinstance(value.get("results"), dict):
        rows = ",\n".join(f"{compact(k)}:{compact(v)}" for k, v in value["results"].items())
        rest = {k: v for k, v in value.items() if k != "results"}
        return '{"results":{\n' + rows + "\n}" + ("," + compact(rest)[1:] if rest else "}")
    return compact(value)


def _shorten(value, room: int):
    """(value cut to about `room` characters, what was cut) by dropping rows off its longest list."""
    if isinstance(value, dict):
        lists = {k: len(dumps(v)) for k, v in value.items() if isinstance(v, list)}
        if not lists:
            return value, None
        longest = max(lists, key=lists.get)
        rows, note = _shorten(value[longest], room - (len(dumps(value)) - lists[longest]))
        return {**value, longest: rows}, note and f"{longest}: {note}"
    if not isinstance(value, list):
        return value, None
    kept, used = [], 0
    for row in value:
        used += len(dumps(row)) + 2
        if used > room and kept:
            break
        kept.append(row)
    if len(kept) == len(value):
        return value, None
    sources: dict = {}
    for row in value:
        if isinstance(row, dict) and row.get("work_id"):
            sources[row["work_id"]] = sources.get(row["work_id"], 0) + 1
    by_source = f" ({', '.join(f'{w} {n}' for w, n in list(sources.items())[:6])})" if sources else ""
    return kept, f"first {len(kept)} of {len(value)}{by_source}"


NARROW = "narrow it with book, work_id, verse_end or limit, or use count_only for a frequency"


def fit(records: dict[str, dict], room: int) -> list[str]:
    """Shorten the longest results until the set fits `room` characters; the ids of those cut.

    A batch used to run past what a session can show (112 of 374 in the month's logs) because of
    one or two huge answers, and all of it went to a file. The small answers now always arrive
    whole, and each cut one says how much of it is there.
    """
    sizes = {rid: len(dumps(r)) for rid, r in records.items()}
    share, left, over = room, room, dict(sizes)
    while over:
        share = left // len(over)
        small = {rid: n for rid, n in over.items() if n <= share}
        if not small:
            break
        left -= sum(small.values())
        over = {rid: n for rid, n in over.items() if rid not in small}
    cut = []
    for rid in over:
        value, note = _shorten(records[rid].get("result"), share - 200)
        if note:
            records[rid] = {**records[rid], "result": value, "shortened": f"{note}; {NARROW}"}
            cut.append(rid)
    return cut


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

EXIT_FOUND, EXIT_NOTHING, EXIT_BAD_REQUEST, EXIT_UNAVAILABLE = 0, 1, 2, 3


def _read_command(tool: str, words: list[str]) -> dict:
    """`"Rom 8:28" --translation WEB --count-only` as arguments."""
    args: dict = {}
    loose: list[str] = []
    position = 0
    while position < len(words):
        word = words[position]
        position += 1
        if not word.startswith("--"):
            loose.append(word)
            continue
        name, equals, value = word[2:].partition("=")
        name = name.replace("-", "_")
        if not equals:
            spec = REGISTRY[tool]
            if bool in _types(spec.fn).get(name, ()):
                value = "true"
            elif position < len(words):
                value = words[position]
                position += 1
            else:
                raise ValueError(f"--{name} needs a value")
        args[name] = value
    if loose:
        params = _parameters(REGISTRY[tool].fn, tuple(REGISTRY[tool].hidden))
        text = " ".join(loose)
        is_passage = {"book", "chapter"} <= set(params) and any(c.isdigit() for c in text[1:])
        args["reference" if is_passage else next(iter(params), "argument")] = text
    return args


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        for name in REGISTRY:
            print(f"  {name:24} {signature(name)}")
        print("\n  passage_brief.py gathers the standard set for one passage.")
        return EXIT_FOUND
    if argv[0] == "--batch":
        import research_batch
        if len(argv) != 2:
            print("--batch needs a JSON file, or - for standard input", file=sys.stderr)
            return EXIT_BAD_REQUEST
        with (sys.stdin if argv[1] == "-" else open(argv[1], encoding="utf-8")) as f:
            payload = json.load(f)
        requests = payload.get("requests") if isinstance(payload, dict) else payload
        budget = payload.get("budget_seconds") if isinstance(payload, dict) else None
        out = research_batch.run_batch(requests, budget or DEFAULT_BUDGET_SECONDS)
        print(dumps(out))
        statuses = set((out.get("summary") or {}).get("by_status", {"error": 1}))
        return (EXIT_BAD_REQUEST if "error" in statuses
                else EXIT_UNAVAILABLE if statuses - {"ok"} else EXIT_FOUND)
    tool, words = argv[0], argv[1:]
    if tool in REGISTRY and ("-h" in words or "--help" in words):
        print(f"{tool}: {signature(tool)}\n\n{inspect.getdoc(REGISTRY[tool].fn)}")
        return EXIT_FOUND
    try:
        record = call(tool, _read_command(tool, words) if tool in REGISTRY else {})
    except ValueError as e:
        record = {"status": "error", "error": str(e)}
    if record["status"] == "ok":
        print(dumps(record["result"]))
        if record.get("note"):
            print(record["note"], file=sys.stderr)
        return EXIT_NOTHING if is_empty(record["result"]) else EXIT_FOUND
    print(record.get("error") or f"{record['reason']}\n{record['remedy']}", file=sys.stderr)
    return EXIT_BAD_REQUEST if record["status"] == "error" else EXIT_UNAVAILABLE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
