"""Which sense of a word each verse has, for the words whose senses the author has accepted.

    uv run python word_senses.py     # checks references/word-senses.toml against the text and counts what it settles

The senses are the author's own (`senses` in word-meanings.toml). The verses come from two witnesses: the UBS dictionary's
editors, who put each verse under a sense of theirs, and the BSB's English for the word. word-senses.toml says which of our
senses each of theirs is, and lists the verses read one by one: where the two witnesses differ, or where UBS has one sense
for what we keep apart. A verse nothing settles says nothing, and its card keeps the word's whole meaning.
export_popups.py writes the result into each chapter's file.
"""
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

import export_popups
import query
import versification

FILE = Path(__file__).resolve().parents[1] / "word-senses.toml"
Verse = tuple[str, int, int]


def read() -> dict[str, dict]:
    return tomllib.loads(FILE.read_text(encoding="utf-8"))


def named(sense: str) -> list[str]:
    """[name, text] of a sense written "name: text". One without a colon is its own name."""
    name, colon, text = sense.partition(": ")
    return [name, text] if colon else [sense, ""]


class Senses:
    """One word's senses, and which of them a use has."""

    def __init__(self, conn, word: str, entry: dict, accepted: list[str]):
        if len(accepted) != len(entry["short"]):
            raise ValueError(f"{word} has {len(accepted)} accepted senses and {len(entry['short'])} short names")
        self.card = [[short, named(text)[1] or text] for short, text in zip(entry["short"], accepted)]
        self.ubs, self.verses = entry["ubs"], entry["read"]
        english, self.listed = versification.hebrew_in_english(conn), defaultdict(set)
        for r in conn.execute("SELECT u.book, u.chapter, u.verse, sense_id FROM word_senses s JOIN sense_uses u USING (sense_id) "
                              "WHERE s.work_id='ubs-hebrew' AND s.numbers LIKE ?", (f"%|{word}|%",)):
            at = (r["book"], r["chapter"], r["verse"])
            self.listed[english.get(at, at)].add(r["sense_id"])

    def at(self, verse: Verse, nth: int, rendered: str) -> list[int]:
        """The senses possible at the nth use in this verse, counted from 1 as the author's list is: none where it is not settled."""
        found = self.verses.get("{} {}:{}".format(*verse))
        if found is not None:
            return found[nth] if found and isinstance(found[0], list) else found
        out = set()
        for sense in self.listed[verse]:
            ours = self.ubs.get(sense, 0)
            if isinstance(ours, dict):
                ours = next((n for word, n in ours.items() if re.search(rf"\b{word}s?\b", rendered.lower())), 0)
            if not ours:
                return []
            out.add(ours)
        return sorted(out)


def load(conn) -> dict[str, Senses]:
    """The words with accepted senses and a place in word-senses.toml."""
    settled = export_popups.decisions()
    return {word: Senses(conn, word, entry, settled[word]["senses"]) for word, entry in read().items()
            if settled.get(word, {}).get("decision") == "accept" and settled[word].get("senses")}


def uses(conn, word: str) -> dict[Verse, list[str]]:
    """verse -> the BSB's English for each use in it"""
    out = defaultdict(list)
    for r in conn.execute("SELECT book, chapter, verse, english FROM interlinear_words WHERE work_id='berean-wlc' AND strongs_id=? "
                          "ORDER BY book, chapter, verse, word_position", (word[1:],)):
        out[r["book"], r["chapter"], r["verse"]].append(r["english"] or "")
    return out


def faults(conn, word: str, senses: Senses) -> list[str]:
    stands, out = {"{} {}:{}".format(*at): len(found) for at, found in uses(conn, word).items()}, []
    for verse, found in senses.verses.items():
        each = found if found and isinstance(found[0], list) else [found] * stands.get(verse, 0)
        if len(each) != stands.get(verse):
            out.append(f"{word} is {stands.get(verse, 0)} times in {verse}, and {len(each)} are listed")
        out += [f"{verse}: no sense {n}" for some in each for n in some if not 0 < n <= len(senses.card)]
    known = {r[0] for r in conn.execute("SELECT sense_id FROM word_senses WHERE numbers LIKE ?", (f"%|{word}|%",))}
    return out + [f"{word}: UBS has no {sense}" for sense in senses.ubs if sense not in known]


def main() -> int:
    conn, wrong = query.connect(), []
    for word, senses in load(conn).items():
        wrong += faults(conn, word, senses)
        found = [senses.at(at, i, text) for at, texts in uses(conn, word).items() for i, text in enumerate(texts)]
        counted = Counter(n for some in found if len(some) == 1 for n in some)
        print(f"{word}: {len(found)} uses, {sum(counted.values())} with one sense, {sum(len(f) > 1 for f in found)} with more than one possible, "
              f"{found.count([])} not settled; " + ", ".join(f"{senses.card[n - 1][0]} {counted[n]}" for n in range(1, len(senses.card) + 1)))
    print("\n".join(wrong) or "every verse and sense stands")
    return bool(wrong)


if __name__ == "__main__":
    raise SystemExit(main())
