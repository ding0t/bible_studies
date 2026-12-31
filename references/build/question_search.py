"""Find the studies that treat a reader's question. It points to the studies and writes no answer. The home
page's question box runs on what --export writes; app/src/utils/questionSearch.js does the reading there.

    uv run python question_search.py "Can I lose my salvation?"
    uv run python question_search.py --measure      # how often the right study comes up, on the author's own questions
    uv run python question_search.py --export       # the studies' numbers -> docs/content/assets/ask/; run it after adding or
                                                    # changing a study, with LM Studio running

word_review.py serves it at /ask. A question is read by the local embedding model and kept nowhere.

--measure asks the studies' own `questions:`, where the right study is known, and the plainly worded ones in
references/question-tests.toml. On 2026-12-31, with EmbeddingGemma 2, a right study was among the first three for 97% of
the 133 and 94% of the 48. The site's own search box, which also matches words like "can" and "my", managed 11% of the 133.
"""
import argparse
import json
import re
import tomllib
import urllib.request
from pathlib import Path

import numpy as np
from markdown.extensions.toc import slugify

import query
import related_studies
import word_meanings

SETTINGS = json.loads((Path(__file__).parents[2] / "app/src/utils/questionSearch.json").read_text(encoding="utf-8"))
MODEL = SETTINGS["localModel"]             # the one Cloudflare runs: another model's numbers cannot be compared with its
NOTHING_NEAR = SETTINGS["nothingNear"]
ABOUT = SETTINGS["aboutWeight"]
TESTS = Path(__file__).parents[1] / "question-tests.toml"
OUT = related_studies.CONTENT_DIR / "assets" / "ask"
STEPS = 7                  # each number is written as one of -7 to 7, so two fit in a byte
SPREAD = 2.6               # standard deviations the steps cover

SHOWN = 5
PART = 1500                # characters the model reads at a time
LONGEST = 6000             # of one section
# Of the plainly worded questions none falls below 0.51; of 15 on other subjects, all but bread, losing weight and training
# a puppy stay below 0.48.
# Standing sections: every study has them, so they draw plain questions without being about them.
_APART = re.compile(r"References|Questions|Discussion|Be transformed|Memory verse|Prayer$|Lessons about Jesus|Types & Prophecy|Takeaway", re.I)


class Section:
    def __init__(self, study: related_studies.Study, heading: str, text: str):
        named = re.search(r"\{[^}]*#([\w-]+)[^}]*\}", heading)
        self.heading = related_studies.plain(re.sub(r"\{[^}]*\}", "", heading))
        self.anchor = named[1] if named else slugify(self.heading, "-")
        self.study, self.text = study, text
        self.read = f"title: {study.title}, {self.heading or study.title} | text: {text}"


def sections(found: dict[str, related_studies.Study]) -> list[Section]:
    out = []
    for study in found.values():
        out.append(Section(study, "", study.about))
        out += [Section(study, "", question) for question in study.questions]
        for part in re.split(r"^#{2,3} ", study.said(), flags=re.M):
            heading, _, text = part.partition("\n")
            text = related_studies.plain(text)
            if len(text) > 120 and not _APART.match(heading):
                out += [Section(study, "" if heading.startswith("# ") else heading, text[i:i + PART])
                        for i in range(0, min(len(text), LONGEST), PART)]
    return out


class Search:
    def __init__(self):
        self.studies = related_studies.studies(query.connect())
        self.sections = sections(self.studies)
        like = word_meanings.Likeness(prefix="", model=MODEL)
        like.learn({s.read for s in self.sections})
        if not like.available:
            raise SystemExit("The embedding model is not running, and some studies have changed since it last read them.")
        self.packed = packed(np.array([like.cache[s.read] for s in self.sections]))
        self.vectors = unpacked(self.packed)      # as the page reads them

    def ranked(self, question: str, unseen: bool = False) -> list[tuple[float, Section]]:
        """The nearest section of every study, nearest first. What the study says it is about, its first section, counts too.
        unseen: as if no study listed this very question, so that measuring with it is fair."""
        best: dict[str, tuple[float, Section]] = {}
        about: dict[str, float] = {}
        for section, near in zip(self.sections, (self.vectors @ np.array(vector(question))).tolist()):
            if unseen and section.text == question:
                continue
            path = section.study.path
            about.setdefault(path, near)
            if near > best.get(path, (-1,))[0]:
                best[path] = (near, section)
        weighed = [((1 - ABOUT) * near + ABOUT * about[path], section) for path, (near, section) in best.items()]
        return sorted(weighed, key=lambda pair: (-pair[0], pair[1].study.path))

    def answer(self, question: str) -> list[dict]:
        ranked = self.ranked(question)
        if ranked[0][0] < NOTHING_NEAR:
            return []
        return [{"path": s.study.path, "title": s.study.title, "about": s.study.about, "heading": s.heading,
                 "anchor": s.anchor if s.heading else "", "near": round(near, 2)}
                for near, s in ranked[:SHOWN] if near >= NOTHING_NEAR]


def vector(question: str) -> list[float]:
    """Asked of the model directly: the store that keeps the studies' vectors must never hold a reader's question."""
    request = urllib.request.Request(word_meanings.MODEL_URL, json.dumps(
        {"model": MODEL, "input": [SETTINGS["questionPrefix"] + question]}).encode(),
        {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        found = json.load(reply)["data"][0]["embedding"]
    size = sum(x * x for x in found) ** 0.5
    return [x / size for x in found]


def packed(vectors: np.ndarray) -> np.ndarray:
    steps = np.clip(np.round(vectors * STEPS / (SPREAD * vectors.std())), -STEPS, STEPS).astype(np.int16) + 8
    return (steps[:, ::2] << 4 | steps[:, 1::2]).astype(np.uint8)


def unpacked(data: np.ndarray) -> np.ndarray:
    steps = np.stack([data >> 4, data & 15], axis=2).reshape(len(data), -1).astype(float) - 8
    return steps / np.linalg.norm(steps, axis=1, keepdims=True)


def export(search: Search) -> None:
    order = {path: i for i, path in enumerate(search.studies)}
    index = {"studies": [[f"/{s.path.removesuffix('.md')}/", s.title, s.about] for s in search.studies.values()],
             "sections": [[order[s.study.path], s.heading, s.anchor if s.heading else ""] for s in search.sections]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "studies.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "studies.bin").write_bytes(search.packed.tobytes())
    print(f"{len(order)} studies in {len(search.sections)} parts, {sum(f.stat().st_size for f in OUT.iterdir()) / 1e6:.1f} MB")


def measure(search: Search) -> None:
    own = []
    for path in search.studies:
        own += [(question, [path]) for question in search.studies[path].questions]
    tests = tomllib.loads(TESTS.read_text(encoding="utf-8"))
    plain = [(question, [f"{study}.md" for study in right]) for question, right in tests["questions"].items()]
    for name, asked in (("the studies' own", own), ("plainly worded", plain)):
        ranks = []
        for question, right in asked:
            order = [s.study.path for _, s in search.ranked(question, unseen=True)]
            ranks.append(min(order.index(path) for path in right) + 1)
            if ranks[-1] > 3:
                print(f"  {question}  came {ranks[-1]}, after {order[0]}")
        print(f"{len(ranks)} {name}: " + ", ".join(f"{sum(r <= n for r in ranks) / len(ranks):.0%} in the first {n}" for n in (1, 3, 5)))
        print(f"  refused: {[q for q, _ in asked if not search.answer(q)]}")
    print("off topic, yet answered:", [q for q in tests["off_topic"]["questions"] if search.answer(q)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question", nargs="?")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.measure:
        measure(Search())
    elif args.export:
        export(Search())
    elif args.question:
        for hit in Search().answer(args.question) or [{"near": "", "title": "No study here is near that question.", "heading": ""}]:
            print(hit["near"], hit["title"], f"> {hit['heading']}" if hit["heading"] else "")
    else:
        parser.print_usage()


if __name__ == "__main__":
    main()
