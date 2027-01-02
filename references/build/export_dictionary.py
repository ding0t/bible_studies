"""Write the Dictionary page's data (docs/content/dictionary.md) from the master dictionary and its sources.

    uv run python export_dictionary.py     # after master_dictionary.py and export_popups.py

assets/dictionary/index.json is a line for each number, for searching, with a part for each unlike word that shares it. assets/dictionary/<H67>.json holds what stands
behind each entry: how the BSB translates it and where, what the lexicons say, the Greek or Hebrew that answers to it in
the Septuagint, and its relations. The rest of an entry is its word card's own file (assets/popups/words). UBS and
unfoldingWord wording is CC BY-SA and stays out of both: ubs.json (word_fields.py) has UBS's, for searching by more English and
by subject.

In each group: e the English, d the lexicons, x the words of the other Bible with the times matched (and, for Greek, the times
in the New Testament), f its relations, h 1 where other words grew from it.

assets/dictionary/studies/<H26>.json is what the text shows about each word (word_studies.py), by the same groups:
    u  every use: {book: "1:1b0 1:21b0"}, chapter:verse, then its place in `e` as a letter ("-" for none), then in `s`
    s  verb stems or voices; k  the verses the cross-references lean on most; z  what stands out, in sentences
    by, to  who does it and to what; had, does  what is done to it and what it does; of  how many uses name a doer
    c, a  words that keep it company, and that answer it in the next line of a poem: [..., verses, the first of them]
    w  other words with the same English; n  where the New Testament quotes it: [there, here, number, word, meaning]
assets/dictionary/articles/<H26>.json has the lexicons' full articles, their references marked {Ps 23:6} and in English
numbering.
"""
import re
import shutil
from collections import Counter, defaultdict

import export_popups as popups
import query
import versification
import word_fields
import word_meanings
import word_studies

OUT = popups.REPO / "docs" / "content" / "assets" / "dictionary"
RENDERINGS = 12
SEARCHED = 5
VERSES = 4
ANSWERING = 8
RELATED = 14


def shard(number: str) -> str:
    return f"{number[0]}{int(number[1:]) // 100:02d}"


def renderings(uses: list[tuple], known: set[str], verb: bool, names: set[str]) -> tuple[list[list], list[int | None]]:
    """[(English, (book, chapter, verse))] -> [English, times, its first verses], commonest first; and which each use has."""
    form: dict[str, str | None] = {}
    counts: Counter = Counter()
    verses: dict[str, dict] = defaultdict(dict)
    for english, place in uses:
        phrase = english.lower()
        if phrase not in form:
            form[phrase] = next((p for p, _ in word_meanings.common(Counter([phrase]), 1, known, verb)), None)
        if form[phrase]:
            counts[form[phrase]] += 1
            verses[form[phrase]][place] = None
    shown = {p: i for i, (p, _) in enumerate(counts.most_common(RENDERINGS))}
    return ([[" ".join(x.capitalize() if x in names else x for x in p.split()), counts[p], [list(v) for v in list(verses[p])[:VERSES]]]
             for p in shown], [shown.get(form.get(english.lower())) for english, _ in uses])


def entry(uses: list[tuple], step: str | None, others: list[tuple[str, str | None]], answering: Counter, related: list[str],
          brief: dict[str, list], known: set[str], verb: bool, new: dict[str, int]) -> tuple[dict, list[int | None]]:
    names = word_meanings._names([(None, english) for english, _ in uses])
    said, given = renderings(uses, known, verb, names)
    found = {
        "e": said,
        "d": [[who, says] for who, says in [("STEPBible", step), *others] if says],
        "x": [[n, *brief[n], times, *([new[n]] if new.get(n) else [])] for n, times in answering.most_common(ANSWERING) if n in brief],
        "f": [[n, *brief[n]] for n in dict.fromkeys(related) if n in brief][:RELATED],
    }
    return {k: v for k, v in found.items() if v}, given


def worth_showing(answering: Counter, kind: str, cards: dict) -> Counter:
    """The pairs of the two Bibles are matched by machine: one meeting among many is mostly a slip, and so is "praise"
    answering to "the"."""
    small = {"article", "conditional", "conjunction", "particle", "preposition", "pronoun"}
    kept = Counter({n: times for n, times in answering.items()
                    if n in cards and (kind in small or cards[n]["p"] not in small)})
    return Counter({n: times for n, times in kept.items() if times > 1}) or Counter(dict(kept.most_common(2)))


_HEBREW_REF = re.compile(r"\b([1-3]?[A-Z][a-z]+) (\d+):(\d+)")
_GREEK_REF = re.compile(r"\b([1-3]?[A-Z][a-z]+)\. ?(\d+):(\d+)")
# Abbott-Smith's names for the New Testament's books. His Old Testament references mix two numberings, so they stay as text.
_NEW = {"Mat": "Matt", "Mrk": "Mark", "Luk": "Luke", "Jhn": "John", "Act": "Acts", "Rom": "Rom", "1Co": "1Cor", "2Co": "2Cor", "Gal": "Gal",
        "Eph": "Eph", "Php": "Phil", "Col": "Col", "1Th": "1Thess", "2Th": "2Thess", "1Ti": "1Tim", "2Ti": "2Tim", "Tit": "Titus", "Phm": "Phlm",
        "Heb": "Heb", "Jas": "Jas", "1Pe": "1Pet", "2Pe": "2Pet", "1Jn": "1John", "2Jn": "2John", "3Jn": "3John", "Jud": "Jude", "Rev": "Rev"}


def article(text: str, hebrew: bool, english: dict[tuple, tuple]) -> str:
    def marked(m: re.Match) -> str:
        book = m[1] if hebrew else _NEW.get(m[1])
        if book not in query._BOOK_ORDER:
            return m[0]
        place = (book, int(m[2]), int(m[3]))
        return "{{{} {}:{}}}".format(*(english.get(place, place) if hebrew else place))
    return (_HEBREW_REF if hebrew else _GREEK_REF).sub(marked, text)


class Studies:
    """word_studies' findings, put into the shape the page reads."""

    def __init__(self, conn, brief: dict[str, list]):
        self.entries = {r["word_id"]: r for r in conn.execute("SELECT * FROM entries")}
        self.hebrew = word_studies.Text(conn, popups.HEBREW, self.entries)
        self.greek = word_studies.Text(conn, word_studies.GREEK, self.entries)
        self.brief = brief
        self.weight = word_studies.weight_of_verses(conn)
        self.quoted = word_studies.quoted(conn, self.hebrew, self.greek)
        self.deeds, self.together, self.answers, self.forms, self.size = {}, {}, {}, {}, {}
        for text in (self.hebrew, self.greek):
            self.deeds |= text.deeds()
            together, answers = text.company()
            self.together |= together
            self.answers |= answers
            self.forms |= word_studies.forms(text)
            self.size[text] = Counter(w["place"][0] for w in text.words)
        self.same: dict[tuple[str, str], Counter] = defaultdict(Counter)    # (H or G, English) -> the words it stands for

    def named(self, word_id: str) -> list:
        e = self.entries[word_id]
        return [re.match(r"[HG]\d+", word_id)[0], e["headword"], e["meaning"]]

    def spoken(self, word_id: str) -> str:
        e = self.entries[word_id]
        # The page shows what stands in braces as the word itself, opening its entry.
        return f"{{{re.match(r'[HG][0-9]+', word_id)[0]} {e['headword']}}} ({e['transliteration'].replace('.', '')}), “{e['meaning']}”"

    def merged(self, ids: list[str], kind: str) -> Counter:
        return sum((self.deeds.get(i, {}).get(kind, Counter()) for i in ids), Counter())

    def of(self, ids: list[str], uses: list[tuple], given: list[int | None], evidence: dict, answering: Counter) -> dict:
        """uses: [(English place, own place, word id)] in the Bible's order, beside each one's rendering."""
        greek = ids[0][0] == "G"
        waiting = {key: list(self.forms[key]) for i in ids for key in {(i, own) for _, own, w in uses if w == i} if key in self.forms}
        had = [waiting[w, own].pop(0) if waiting.get((w, own)) else None for _, own, w in uses]
        order = [form for form, _ in Counter(f for f in had if f).most_common()]
        if order == ["Active"]:
            order = []
        lines = defaultdict(list)
        for (place, _, _), said, form in zip(uses, given, had):
            lines[place[0]].append(f"{place[1]}:{place[2]}{'-' if said is None else chr(97 + said)}{order.index(form) if form in order[:10] else ''}")
        leaning = []
        for said in [*range(4), None]:
            of = [p for (p, _, _), g in zip(uses, given) if (said is None or g == said) and p not in leaning]
            if of and len(leaning) < 4 and len(uses) > 8:
                leaning.append(max(of, key=lambda p: self.weight[p]))
        dull = {"H1961", "G1510", "G1096", "G2192"}      # to be, to become, to have
        deeds = {kind: [[*self.named(w), n] for w, n in self.merged(ids, kind).most_common(word_studies.SHOWN + 4)
                        if (n > 1 or len(uses) < 30) and w not in dull][:word_studies.SHOWN] for kind in ("by", "to", "had", "does")}
        near = {"c": next(filter(None, (self.together.get(i) for i in ids)), []), "a": next(filter(None, (self.answers.get(i) for i in ids)), [])}
        quotations = [q for i in ids for q in self.quoted.get(i, [])]
        shared = []
        for english, times, _ in evidence.get("e", [])[:4]:
            others = [[n, *self.brief[n], k] for n, k in self.same[ids[0][0], english].most_common() if n != re.match(r"[HG]\d+", ids[0])[0] and k > 3]
            if times > 2 and others:
                shared.append([english, others[:word_studies.SHOWN]])
        text = self.greek if greek else self.hebrew
        doers = defaultdict(Counter)
        for i in ids:
            for key, who in self.deeds.get(i, {}).items():
                if isinstance(key, tuple):      # ("named", stem): whether the doer is God
                    doers[key] += who
        found = {
            "u": {book: " ".join(refs) for book, refs in lines.items()},
            "s": order[:10], "k": [list(p) for p in leaning],
            "z": word_studies.first_look([p for p, _, _ in uses], self.size[text], self.spoken, doers, near["c"], near["a"],
                                         [(self.lead(n), k) for n, k in answering.most_common() if self.lead(n)], quotations, greek),
            **deeds, "of": sum(sum(who.values()) for who in doers.values()),
            **{kind: [[*self.named(w), n, list(place)] for w, n, place in near[kind]] for kind in near},
            "w": shared, "n": [[list(there), list(here), *self.named(w)] for there, here, w in quotations[:12]],
        }
        return {k: v for k, v in found.items() if v}

    def lead(self, number: str) -> str | None:
        return number if number in self.entries else next((f"{number}{x}" for x in "abcdefgh" if f"{number}{x}" in self.entries), None)


def main() -> None:
    conn = query.connect()
    imagery = popups.imagery_of(conn)
    w = word_meanings.Witnesses(conn)
    by_number = popups.by_meaning(conn)
    cards = {}
    for path in (popups.OUT / "words").glob("*.json"):
        cards |= {path.name[0] + n: card for n, card in popups.json.loads(path.read_text(encoding="utf-8")).items()}
    brief = {n: [cards[n]["l"], cards[n]["g"]] for n in by_number}
    sources = {e["root"] for groups in by_number.values() for rows in groups for e in rows if e["root"]}
    new = {n: card["c"]["nt"] for n, card in cards.items() if card["c"].get("nt")}      # times in the New Testament

    greek_uses, hebrew_behind = defaultdict(list), defaultdict(Counter)
    for r in conn.execute("SELECT strongs_id, english, book, chapter, verse FROM interlinear_words WHERE work_id='berean-greek'"
                          " ORDER BY chapter, verse, word_position"):
        parsed = query.parse_strongs_id(r["strongs_id"])
        if parsed:
            greek_uses[f"G{parsed[0]}"].append((r["english"] or "", (r["book"], r["chapter"], r["verse"])))
    for uses in greek_uses.values():
        uses.sort(key=lambda use: query._BOOK_ORDER[use[1][0]])
    for r in conn.execute("SELECT word_id, lxx_word_id, count(*) n FROM word_ids WHERE work_id=? AND word_id IS NOT NULL"
                          " AND lxx_word_id IS NOT NULL GROUP BY 1, 2", (popups.HEBREW,)):
        hebrew_behind[r["lxx_word_id"]][re.match(r"H\d+", r["word_id"])[0]] += r["n"]
    strongs = {r["word_id"]: r["entry"].split(";")[0] for r in conn.execute(
        "SELECT word_id, entry FROM dictionary WHERE work_id='strongs-greek' AND entry IS NOT NULL")}
    kin = defaultdict(list)
    for number, origin in strongs.items():
        for source in re.findall(r"\bG?(\d{1,4})\b", origin):
            kin[number].append(f"G{source}")
            kin[f"G{source}"].append(number)

    english = versification.hebrew_in_english(conn)
    written = {(r["work_id"], r["word_id"]): r["entry"] for r in conn.execute(
        "SELECT work_id, word_id, entry FROM dictionary WHERE work_id IN ('bdb', 'abbott-smith') AND entry IS NOT NULL")}
    studies = Studies(conn, brief)
    # The cards have the author's meanings on them by now; this is what STEPBible itself says.
    step_greek = popups.read_lexicon(next(popups.LEXICONS.glob("TBESG*.txt")), "G", english=popups.translated_as(conn))
    shards: dict[str, dict] = defaultdict(dict)
    articles: dict[str, dict] = defaultdict(dict)
    waiting = []      # what the word studies need, once every word's English is known
    for number, groups in by_number.items():
        found = {}
        kind = groups[0][0]["part_of_speech"]
        if number[0] == "H":
            uses = sorted((u for u in w.uses[int(number[1:])]), key=lambda u: query._BOOK_ORDER[u[3]])
            for rows in groups:
                ids = {e["word_id"]: None for e in rows}
                own = [u for u in uses if u[0] in ids]
                step = next(filter(None, map(w.step.get, ids)), None) or (w.step.get(number) if len(groups) == 1 else None)
                related = [m[0] for i in ids for other in w.family.get(i, []) if (m := re.match(r"H\d+", other[0]))]
                greek = Counter(u[2] for u in own if u[2])
                letters, greek = popups.letters_of(rows), worth_showing(greek, kind, cards)
                placed = [((u[3], u[4], u[5]) if u[4] else english.get(u[7], u[7]), u[7], u[0]) for u in own]
                found[letters], given = entry(
                    [(u[1] or "", place) for u, (place, _, _) in zip(own, placed)], step,
                    [("BDB", next(filter(None, map(w.bdb.get, ids)), None))], greek,
                    [r for r in related if r != number], brief, w.known, any(i in w.verbs for i in ids), new)
                if ids.keys() & sources:
                    found[letters]["h"] = 1
                waiting.append((number, letters, list(ids), placed, given, found[letters], greek))
                if text := next(filter(None, (written.get(("bdb", i)) for i in ids)), None):
                    articles[shard(number)].setdefault(number, {})[letters] = ["BDB", article(text, True, english)]
        else:
            hebrew = worth_showing(hebrew_behind[number], kind, cards)
            found["-"], given = entry(greek_uses[number], step_greek[int(number[1:])]["g"], [("Abbott-Smith", w.greek.get(number))], hebrew,
                                      [k for k in kin[number] if k != number], brief, w.known, kind == "verb", new)
            if number in sources:
                found["-"]["h"] = 1
            waiting.append((number, "-", [number], [(p, p, number) for _, p in greek_uses[number]], given, found["-"], hebrew))
            if text := written.get(("abbott-smith", number)):
                articles[shard(number)][number] = {"-": ["Abbott-Smith", article(text, False, {})]}
        shards[shard(number)][number] = found
        if kind in word_studies.CONTENT - {"name", "adverb"}:
            for evidence in found.values():
                for said, times, _ in evidence.get("e", []):
                    studies.same[number[0], said][number] += times

    shown: dict[str, dict] = defaultdict(dict)
    for number, letters, ids, placed, given, evidence, answering in waiting:
        if placed:
            shown[shard(number)].setdefault(number, {})[letters] = studies.of(ids, placed, given, evidence, answering)

    index = []
    for number, groups in sorted(by_number.items(), key=lambda pair: (pair[0][0], int(pair[0][1:]))):
        card, words = cards[number], [e for rows in groups for e in rows]
        extra = "; ".join(dict.fromkeys(e["meaning"] for e in words if e["meaning"] not in card["g"]))
        index.append([number, card["l"], card["t"].replace(".", ""), card["g"],
                      sum(e["uses"] for e in words) or words[0]["septuagint_uses"], extra,
                      "".join(sorted({kind[0] for kind, *_ in imagery.get(number, [])})), "; ".join(dict.fromkeys(
                          english for found in shards[shard(number)][number].values()
                          for english, times, _ in found.get("e", [])[:SEARCHED] if times > 1 and english not in card["g"])),
                      *([[[m[0], m[1], m[6].replace(".", ""), m[2], m[3],
                          "; ".join(english for english, times, _ in shards[shard(number)][number].get(m[0], {}).get("e", [])[:SEARCHED]
                                    if times > 1 and english not in m[2]),
                          "".join(sorted({kind[0] for kind, *_, letters in imagery.get(number, []) if not letters or set(letters) & set(m[0])}))]
                         for m in card["m"]]] if card.get("m") else [])])

    shutil.rmtree(OUT, ignore_errors=True)
    popups.dump(OUT / "index.json", index)
    for name, data in shards.items():
        popups.dump(OUT / f"{name}.json", data)
    for name, data in shown.items():
        popups.dump(OUT / "studies" / f"{name}.json", data)
    for name, data in articles.items():
        popups.dump(OUT / "articles" / f"{name}.json", data)
    popups.dump(OUT / "ubs.json", word_fields.export(conn, set(popups.apart(conn))))
    # How long each book is, so that a word's share of one can be weighed.
    popups.dump(OUT / "books.json", {"H": studies.size[studies.hebrew], "G": studies.size[studies.greek]})
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    print(f"wrote {len(index)} words in {len(shards)} files to {OUT.relative_to(popups.REPO)} ({size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()
