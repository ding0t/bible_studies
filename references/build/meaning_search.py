"""Find Hebrew and Greek words by what someone means, in their own words: "someone who has lost their husband".

    uv run python meaning_search.py "to look after the weak"
    uv run python meaning_search.py --measure     # how often the right word is among the first ten (meaning-tests.toml)
    uv run python meaning_search.py --export      # -> docs/content/assets/ask/words.* and assets/close/, with LM Studio running;
                                                  # run it last, after export_dictionary.py, for what has been settled since

What the model reads for a word is each of its senses in the United Bible Societies' dictionaries, and what the author
settled: the meaning with its reason, and the senses of a fuller entry. The page (app/src/utils/meaningSearch.js) compares
a phrase with the numbers; the phrase itself is read by the Worker's /ask, as the home page's questions are. The lookup
bible_words_by_meaning (dictionary_lookup.py) and the connector's words_by_meaning (app/src/connector/dictionary.js) answer from the same files.

The UBS explanations help the matching and are never shown. For God and for spirits even the matching goes without them,
because one calls God's Spirit a force.
"""
import argparse
import json
import math
import re
import tomllib
from pathlib import Path

import numpy as np

import close_words
import export_dictionary
import export_popups as popups
import query
import question_search
import word_fields
import word_meanings

TESTS = Path(__file__).parents[1] / "meaning-tests.toml"
OUT = question_search.OUT
SIZE = 256           # of the model's 768 numbers: a third of the download, and it finds as many
RARE = 0.02          # what a sense seldom used gives up to a main one
COMMON = 0.02        # what a word gains for each tenfold more it is used
NOTHING_NEAR = 0.63  # every test phrase has a word nearer than this, and most of those off the subject have none
SHOWN = 10


class Words:
    def __init__(self, conn):
        self.meaning = {n: "; ".join(e["meaning"] for e in {e["meaning"]: e for rows in groups for e in rows}.values())
                        for n, groups in popups.by_meaning(conn).items()}
        # A line of the search is for one dictionary word; word_meanings.py asks by number, so `at` and `meaning` know both.
        entries = popups.apart(conn)
        self.meaning |= {word: rows[0]["meaning"] for word, rows in entries.items()}
        explained = {r["sense_id"]: r["definition"] or "" for r in conn.execute("SELECT sense_id, definition FROM word_senses")}
        spirits = list(word_fields.SUBJECTS).index("God, angels and spirits")
        uses = {word: sum(r["uses"] or 0 for r in rows) for word, rows in entries.items()}
        self.weight = {n: COMMON * math.log10(1 + uses[n]) for n in entries}
        # (word, the English to show for it, what its place in the order gains, what the model reads: one text, or two whose
        # numbers are added)
        self.rows: list[tuple[str, str, float, list[str]]] = []
        self.at: dict[tuple[str, str], int] = {}      # (word, UBS sense) -> its row
        names = {i for i, name in enumerate(word_fields.SUBJECTS) if name.startswith("Names")}
        known = word_fields.senses(conn)
        for number in entries:
            for sense in known.get(number, []):
                about = word_fields.subject(number[0], sense["code"]) if sense["code"] else None
                if not sense["english"] or about in names:
                    continue
                field, english = sense["field"] or "", sense["english"]
                read = [f"title: {english.split(',')[0]} | text: {english}. {field}"]
                if about != spirits:
                    read.append(f"title: {english} | text: {explained[sense['id']]} {field}")
                rare = sense["uses"] * word_fields.MAIN < known[number][0]["uses"]
                self.at[number, sense["id"]] = len(self.rows)
                self.at.setdefault((re.match(r"[HG]\d+", number)[0], sense["id"]), len(self.rows))
                self.rows.append((number, english.replace(" > ", " → "), round(self.weight[number] - RARE * rare, 3), read))
        settled_on = popups.decisions()
        told = set()
        for number, rows in entries.items():
            settled = settled_on.get(re.match(r"[HG]\d+", number)[0], {})
            reason = next((r["reason"] for r in rows if r["reason"]), None)
            if settled.get("decision") == "accept" and reason and reason not in told:      # a description two words share is the commoner's
                told.add(reason)
                gain = round(self.weight[number], 3)
                parts = [reason[:600]]
                if settled.get("senses"):     # a fuller entry is read a part at a time too, or its long parts drown the definition
                    parts += [*reason.split("\n"), *settled["senses"]]
                self.rows += [(number, "", gain, [f"title: {self.meaning[number]} | text: {part}"]) for part in parts]
        like = word_meanings.Likeness(prefix="", model=question_search.MODEL)
        like.learn({text for *_, texts in self.rows for text in texts})
        if not like.available:
            raise SystemExit("The embedding model is not running, and some words have changed since it last read them.")
        vectors = np.array([np.sum([like.cache[t] for t in texts], axis=0)[:SIZE] for *_, texts in self.rows])
        self.packed = question_search.packed(vectors / np.linalg.norm(vectors, axis=1, keepdims=True))
        self.vectors = question_search.unpacked(self.packed)       # as the page reads them

    def ranked(self, phrase: str) -> list[tuple[float, str, str]]:
        """(nearness, word, the sense that is nearest), a line for each word."""
        asked = np.array(question_search.vector(phrase))[:SIZE]
        best: dict[str, tuple[float, str, str]] = {}
        for (number, english, gain, _), near in zip(self.rows, (self.vectors @ (asked / np.linalg.norm(asked))).tolist()):
            near += gain
            if near > best.get(number, (-1,))[0]:
                best[number] = (near, number, english)
        return sorted(best.values(), key=lambda found: (-found[0], found[1]))


def export(words: Words) -> None:
    popups.dump(OUT / "words.json", {"from": word_fields.CREDIT, "nothingNear": NOTHING_NEAR, "size": SIZE,
                                       "senses": [[number, english, gain] for number, english, gain, _ in words.rows]})
    (OUT / "words.bin").write_bytes(words.packed.tobytes())
    # For the connector, which has 10 ms to answer in: what it would else work out for every sense, and a line to read for each
    # of the few it shows. A row is 1 / the length of its numbers, its gain, and where its line ends. The credit stands before the first line.
    cards = {}
    for number, *card in json.loads((export_dictionary.OUT / "index.json").read_text(encoding="utf-8")):
        cards[number] = [number, *card]
        for letters, *word in card[7] if len(card) > 7 else []:
            cards[number + (letters.replace("-", "")[:1] or "-")] = [number, *word]
    lines = [json.dumps([number, *cards[number][1:5], english], ensure_ascii=False, separators=(",", ":")).encode() for number, english, *_ in words.rows]
    lines[0] = f"{word_fields.CREDIT}\n".encode() + lines[0]
    steps = np.stack([words.packed >> 4, words.packed & 15]).astype(float) - 8
    rows = np.zeros(len(lines), dtype=[("scale", "<f4"), ("gain", "<f4"), ("end", "<u4")])
    rows["scale"] = 1 / np.sqrt((steps ** 2).sum(axis=(0, 2)))
    rows["gain"] = [gain for _, _, gain, _ in words.rows]
    rows["end"] = np.cumsum([len(line) for line in lines])
    (OUT / "words-rows.bin").write_bytes(rows.tobytes())
    (OUT / "words-lines.txt").write_bytes(b"".join(lines))
    print(f"{len(words.rows)} senses of {len({r[0] for r in words.rows})} words, {len(words.packed.tobytes()) / 1e6:.1f} MB")


def measure(words: Words) -> None:
    tests, ranks = tomllib.loads(TESTS.read_text(encoding="utf-8")), []
    for phrase, right in tests["phrases"].items():
        found = words.ranked(phrase)
        ranks.append(next(i for i, (_, number, _) in enumerate(found, 1) if re.match(r"[HG]\d+", number)[0] in right))
        if ranks[-1] > SHOWN:
            print(f"  {phrase}: came {ranks[-1]}, after {', '.join(words.meaning[n] for _, n, _ in found[:3])}")
    print(f"{len(ranks)} phrases: " + ", ".join(f"{sum(r <= n for r in ranks)} in the first {n}" for n in (1, 5, 10)))
    print("nearest answer to each:", sorted(round(words.ranked(p)[0][0], 2) for p in tests["phrases"])[:6])
    print("off topic:", sorted(((round(words.ranked(p)[0][0], 2), p) for p in tests["off_topic"]["phrases"]), reverse=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phrase", nargs="?")
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if not (args.phrase or args.measure or args.export):
        parser.print_usage()
        return
    conn = query.connect()
    words = Words(conn)
    if args.measure:
        measure(words)
    if args.export:
        export(words)
        close_words.export(conn, words)
    for near, number, english in words.ranked(args.phrase)[:10] if args.phrase else []:
        print(f"{near:.2f} {number} {words.meaning[number]}" + (f" ({english})" if english else ""))


if __name__ == "__main__":
    main()
