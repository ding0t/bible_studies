"""Find published studies that treat the same Scripture and do not link to each other, for the author to judge.

    uv run python related_studies.py            # writes out/related-review.json, judged at word_review.py's /related page
    uv run python related_studies.py --write    # puts the accepted links into the studies, under "On this site"

A pair is suggested on two measures: the passages both list in their frontmatter, a rarely treated one counting for more
and a main passage for most; and the likeness of what they say, from a local embedding model. A pair with no passage in
common is never suggested, whatever the model finds. BAR was set on the links the author had already made (770 pairs of
170 studies, 2026-12-31): at the bar half the pairs were linked already, and above it two in three. It is a threshold
and not a top few, so a run on the same studies gives the same list.
"""
import argparse
import json
import math
import posixpath
import re
import tomllib
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import yaml

import bible_refs
import query
import word_meanings
from book_map import NUM_TO_OSIS
from commentary_index import CONTENT_DIR, SUBJECT_DIRS, parse_reference, split_compound
from study_gaps import cited_verses

OUT = Path(__file__).with_name("out") / "related-review.json"
DECISIONS = Path(__file__).resolve().parents[1] / "related-studies.toml"
BAR = 10.25
SHARED, LIKE = 3, 10       # the weights the bar was set with
NAMED = 3                  # passages named in a drafted line
SECTION = 1500             # characters of a section the model reads
START, END = "<!-- related-studies:auto-start -->", "<!-- related-studies:auto-end -->"
_BLOCK = re.compile(rf"\n*{re.escape(START)}.*?{re.escape(END)}\n*", re.S)
_HERE = re.compile(r"^(#{2,3}) On this site[^\n]*\n.*?(?=^#{1,3} |\Z)", re.M | re.S)
_SOURCES = re.compile(r"^## (?:References|Sources|Further [Rr]eading)[^\n]*\n.*?(?=^## |\Z)", re.M | re.S)
_LINK = re.compile(r"\]\(([^)#\s]+\.md)")


class Study:
    def __init__(self, path: str, front: dict, body: str, longest: dict[tuple, int]):
        self.path, self.title, self.about = path, front["title"], front.get("description", "")
        self.questions = front.get("questions") or []
        # A link written by --write is a decision already made, and says nothing of what the study treats.
        self.body = _BLOCK.sub("\n", body)
        self.links = {posixpath.normpath(posixpath.join(posixpath.dirname(path), to)) for to in _LINK.findall(self.body)}
        self.main, self.verses = set(), set()
        for raw, main in ([(r, True) for r in split_compound(front.get("primary_passage") or "")]
                          + [(r, False) for r in front.get("bible_references") or []]):
            if parsed := parse_reference(raw):
                chapter = (NUM_TO_OSIS[parsed[0]], parsed[1])
                found = {(*chapter, v) for v in cited_verses(parsed[2]) or range(1, longest.get(chapter, 1) + 1)}
                self.verses |= found
                self.main |= found if main else set()
        self.chapters = len({v[:2] for v in self.verses})
        self.vector: list[float] = []

    def said(self) -> str:
        """Its text without its sources and its list of other studies."""
        return _SOURCES.sub("", _HERE.sub("", self.body))

    def sections(self) -> list[str]:
        """What it says, a section at a time, without the links it makes: their titles would answer the question."""
        text = re.sub(r"\[[^\]]*\]\([^)]*\.md[^)]*\)", " ", self.said())
        parts = [plain(p)[:SECTION] for p in re.split(r"^## ", text, flags=re.M)
                 if not re.match("References|Discussion|Key Takeaways|Questions", p)]
        return [p for p in parts if len(p) > 200] or [plain(self.title + ". " + self.about)]


def plain(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|[*`>#|]", "", text)).strip()


def studies(conn) -> dict[str, Study]:
    longest = {(r[0], r[1]): r[2] for r in conn.execute(
        "SELECT book, chapter, max(verse) FROM verses WHERE work_id=? GROUP BY 1, 2", (query.DEFAULT_TRANSLATION_WORK_ID,))}
    found = {}
    for section in SUBJECT_DIRS:
        for file in sorted((CONTENT_DIR / section).rglob("*.md")):
            parts = file.read_text(encoding="utf-8").split("---\n", 2)
            if file.name == "index.md" or len(parts) < 3:
                continue
            front = yaml.safe_load(parts[1]) or {}
            if front.get("title") and not front.get("draft"):
                path = file.relative_to(CONTENT_DIR).as_posix()
                found[path] = Study(path, front, parts[2], longest)
    return found


def runs(verses: set[tuple]) -> list[list[tuple]]:
    """Verses that follow one another, as passages."""
    out: list[list[tuple]] = []
    for v in sorted(verses, key=lambda v: (query._BOOK_ORDER[v[0]], *v[1:])):
        if out and out[-1][-1][:2] == v[:2] and v[2] == out[-1][-1][2] + 1:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def named(run: list[tuple]) -> str:
    (book, chapter, first), last = run[0], run[-1][2]
    name = "Psalm" if book == "Ps" else bible_refs._NAMES[book]
    return f"{name} {chapter}:{first}" + (f"-{last}" if last > first else "")


def suggest(found: dict[str, Study], like: word_meanings.Likeness, decided: dict[str, dict]) -> list[dict]:
    """Pairs over the bar, and every pair already decided, so that a decision can still be seen and undone."""
    parts = {path: s.sections() for path, s in found.items()}
    like.learn({p for ps in parts.values() for p in ps})
    if not like.available:
        raise SystemExit("The embedding model is not running, and some studies have changed since it last read them.")
    for path, s in found.items():
        total = [sum(x) for x in zip(*(like.cache[p] for p in parts[path]))]
        size = math.sqrt(sum(x * x for x in total))
        s.vector = [x / size for x in total]
    treated = Counter(v for s in found.values() for v in s.verses)
    rare = {v: math.log(len(found) / n) for v, n in treated.items()}
    out = []
    for a, b in combinations(found.values(), 2):
        weighed = []
        for run in runs(a.verses & b.verses):
            in_a, in_b = (any(v in s.main for v in run) for s in (a, b))
            weighed.append((max(rare[v] for v in run) * (1 + (in_a or in_b) + 2 * (in_a and in_b)), run))
        shared = sum(w for w, _ in weighed) / math.sqrt((5 + a.chapters) * (5 + b.chapters))
        score = SHARED * math.sqrt(shared) + LIKE * sum(x * y for x, y in zip(a.vector, b.vector))
        one_way = (b.path in a.links) != (a.path in b.links)
        settled = key(a.path, b.path) in decided
        if not weighed or (score < BAR and not settled) or (b.path in a.links and a.path in b.links):
            continue
        weighed.sort(key=lambda pair: -pair[0])
        passages = [named(run) for _, run in weighed]
        out.append({"id": key(a.path, b.path), "score": round(score, 2), "kind": "back" if one_way else "new", "passages": passages,
                    "pages": [{"path": s.path, "title": s.title, "about": s.about, "links": other.path in s.links,
                               "line": "" if other.path in s.links else drafted(passages)} for s, other in ((a, b), (b, a))]})
    return sorted(out, key=lambda m: (-m["score"], m["id"]))


def key(a: str, b: str) -> str:
    return "--".join(p.removesuffix(".md").replace("/", "__") for p in (a, b))


def drafted(passages: list[str]) -> str:
    some = passages[:NAMED]
    return "it also treats " + (", ".join(some[:-1]) + " and " + some[-1] if len(some) > 1 else some[0]) + "."


def decisions() -> dict[str, dict]:
    return tomllib.loads(DECISIONS.read_text(encoding="utf-8")) if DECISIONS.exists() else {}


def with_links(text: str, path: str, links: list[tuple[str, str, str]]) -> str:
    """A study's text with these (path, title, line) at the end of its "On this site" list, or in one of its own."""
    text = _BLOCK.sub("\n\n", text).rstrip("\n") + "\n" if _BLOCK.search(text) else text
    if not links:
        return text
    items = "\n".join(f"- [{title}]({posixpath.relpath(to, posixpath.dirname(path))}) — {line}" for to, title, line in links)
    listed, sources = _HERE.search(text), _SOURCES.search(text)
    heading = "" if listed else "### On this site\n\n" if sources else "## On this site\n\n"
    at = (listed or sources).end() if listed or sources else len(text)
    after = text[at:].lstrip("\n")
    return f"{text[:at].rstrip()}\n\n{START}\n\n{heading}{items}\n\n{END}\n" + (f"\n{after}" if after else "")


def write(content: Path = CONTENT_DIR) -> list[str]:
    links = defaultdict(list)
    for d in decisions().values():
        if d["decision"] == "accept":
            (a, b), (on_a, on_b) = d["pages"], d["lines"]
            for page, to, line in ((a, b, on_a), (b, a, on_b)):
                if line:
                    links[page].append((to, line))
    pages = {page for page in links} | {f.relative_to(content).as_posix() for s in SUBJECT_DIRS for f in (content / s).rglob("*.md")
                                        if START in f.read_text(encoding="utf-8")}
    title = {}
    for page in pages | {to for found in links.values() for to, _ in found}:
        if not (content / page).exists():
            raise SystemExit(f"{page} is named in {DECISIONS.name} and is not there: correct its name, or undo the link.")
        front = yaml.safe_load((content / page).read_text(encoding="utf-8").split("---\n", 2)[1])
        if front.get("draft"):
            raise SystemExit(f"{page} is a draft, and a published study must not link to one.")
        title[page] = front["title"]
    changed = []
    for page in sorted(pages):
        old = (content / page).read_text(encoding="utf-8")
        new = with_links(old, page, [(to, title[to], line) for to, line in sorted(links[page])])
        if new != old:
            (content / page).write_text(new, encoding="utf-8")
            changed.append(page)
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    if parser.parse_args().write:
        changed = write()
        print(f"{len(changed)} studies changed", *changed, sep="\n  ")
        return
    pairs = suggest(studies(query.connect()), word_meanings.Likeness(), decisions())
    OUT.write_text(json.dumps({"pairs": pairs}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(pairs)} to judge: {dict(Counter(p['kind'] for p in pairs))}")


if __name__ == "__main__":
    main()
