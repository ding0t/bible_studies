"""The words that lie closest to each word, and its opposites, for the Dictionary page's "Close words compared".

Run by meaning_search.py --export, which has the numbers the model gave each sense. Writes assets/close/<H26>.json,
by the ids of popups.apart, so unlike words that share a number each have their own:
    c  close words, the closest first: [number, verses they share, the first of them or 0, 1 where UBS lists it, its part]
    o  opposites, from UBS
    p  the part of the Bible where the word is most at home, as an index into PARTS, or -1
A Hebrew word's synonyms come from the UBS dictionary where it lists them. It lists none for Greek. The rest are the words
nearest in meaning that UBS puts under the same subject, of the same part of speech and language.
"""
import html
import json
import re
import shutil
from collections import defaultdict

import export_popups as popups
import query
import versification
import word_fields

OUT = popups.REPO / "docs" / "content" / "assets" / "close"
UBS = popups.REPO / "references" / "open-data" / "bible-source-files" / "ubs"
PARTS = {      # in the order of PARTS in app/src/components/WordStudy.jsx
    "H": ["Gen Exod Lev Num Deut", "Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth", "Job Ps Prov Eccl Song",
          "Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal"],
    "G": ["Matt Mark Luke John", "Acts", "Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm",
          "Heb Jas 1Pet 2Pet 1John 2John 3John Jude", "Rev"],
}
NEAR = 0.86          # below this the model's neighbours are about the same subject and mean something else
LISTED_NEAR = 0.78   # UBS lists lead beside gold: a word it lists is kept down to here
SHOWN = 6
OPPOSITES = 6
AT_HOME = 1.5        # times its share of the whole, for a part to be called a word's home
ENOUGH = 5           # uses, before its spread says anything


def plain(lemma: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(lemma)).strip()


def listed(conn) -> dict[str, dict[str, list[tuple[str, list[str]]]]]:
    """Synonyms and opposites by UBS sense: sense id -> {"LEXSynonyms": [numbers of each word], ...}."""
    entries = json.loads((UBS / "UBSHebrewDic-v0.9.4-en.JSON").read_text(encoding="utf-8-sig"))
    numbers = defaultdict(list)
    for entry in entries:
        numbers[plain(entry["Lemma"])] += [f"H{int(code[1:])}" for code in entry["StrongCodes"] or [] if re.fullmatch(r"H\d+", code)]
    return {f"H{meaning['LEXID']}": {kind: [numbers[plain(lemma)] for lemma in meaning[kind] or [] if numbers.get(plain(lemma))]
                               for kind in ("LEXSynonyms", "LEXAntonyms")}
            for entry in entries for form in entry["BaseForms"] or [] for meaning in form["LEXMeanings"] or []}


def verses(conn, entry_of: dict[str, str]) -> dict[str, dict[tuple, int]]:
    """entry -> {verse: times}, by the English numbering, in the order of the books."""
    english, found = versification.hebrew_in_english(conn), defaultdict(lambda: defaultdict(int))
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id IN (?, 'macula-greek-sblgnt') AND word_id IS NOT NULL",
                          (popups.HEBREW,)):
        place = (r["book"], r["chapter"], r["verse"])
        if r["word_id"] in entry_of:
            found[entry_of[r["word_id"]]][english.get(place, place) if r["word_id"][0] == "H" else place] += 1
    return found


def at_home(places: dict[tuple, int], initial: str, size: list[float]) -> int:
    counts = [sum(n for place, n in places.items() if place[0] in part.split()) for part in PARTS[initial]]
    if sum(counts) < ENOUGH:
        return -1
    rates = [n / sum(counts) / share for n, share in zip(counts, size)]
    return rates.index(max(rates)) if max(rates) >= AT_HOME else -1


def export(conn, words) -> None:
    entries = popups.apart(conn)
    kind = {n: (rows[0]["language"], rows[0]["part_of_speech"]) for n, rows in entries.items()}
    of_number = defaultdict(list)
    for n in entries:
        of_number[re.match(r"[HG]\d+", n)[0]].append(n)
    spirits, ubs, stands = list(word_fields.SUBJECTS).index("God, angels and spirits"), listed(conn), verses(conn, {r["word_id"]: n for n, rows in entries.items() for r in rows})
    senses = {n: [s for s in each if s["code"] and s["english"] and s["uses"] * word_fields.MAIN >= each[0]["uses"]
                  and word_fields.subject(n[0], s["code"]) != spirits
                  and not list(word_fields.SUBJECTS)[word_fields.subject(n[0], s["code"])].startswith("Names")]
              for n, each in word_fields.senses(conn).items() if n in entries}
    fields = defaultdict(list)
    for number, each in senses.items():
        for sense in each:
            fields[number[0], sense["code"]].append((number, words.at[number, sense["id"]]))
    lengths = {}
    for initial, parts in PARTS.items():
        size = [sum(n for number, places in stands.items() if number[0] == initial for place, n in places.items() if place[0] in part.split())
                for part in parts]
        lengths[initial] = [n / sum(size) for n in size]
    home = {n: at_home(stands[n], n[0], lengths[n[0]]) for n in senses}

    def meant(number: str, code: str) -> str | None:
        """UBS names a number. Of unlike words sharing it, the one meant has a sense under the same subject."""
        those = of_number.get(number, [])
        return next((n for n in those if any(s["code"] == code for s in senses.get(n, []))), those[0] if those else None)

    def chosen(number: str, which: str) -> list[str]:
        # UBS gives a word's letters alone, so one shared by several words ("head" and "poison") cannot be followed.
        alike = [meant(those[0], s["code"]) for s in senses[number] for those in ubs.get(s["id"], {}).get(which, []) if len(set(those)) == 1]
        return [n for n in dict.fromkeys(alike) if n and n != number and kind[n][0] == kind[number][0]]

    def nearness(number: str, other: str) -> float:
        rows = [[words.at[n, sense["id"]] for sense in senses.get(n, [])] for n in (number, other)]
        return float((words.vectors[rows[0]] @ words.vectors[rows[1]].T).max()) if all(rows) else 0

    shards = defaultdict(dict)
    for number, each in senses.items():
        near: dict[str, float] = {}
        for sense in each:
            own = words.vectors[words.at[number, sense["id"]]]
            for other, at in fields[number[0], sense["code"]]:
                if other != number and kind[other] == kind[number]:
                    near[other] = max(near.get(other, 0), float(own @ words.vectors[at]))
        score_of = {n: nearness(number, n) for n in chosen(number, "LEXSynonyms")}
        first = sorted((n for n, score in score_of.items() if score >= LISTED_NEAR), key=lambda n: -score_of[n])
        rest = [n for n, score in sorted(near.items(), key=lambda pair: (-pair[1], pair[0])) if score >= NEAR and n not in first]
        against = chosen(number, "LEXAntonyms")
        close = [n for n in [*first, *rest] if n not in against][:SHOWN]
        found = {"p": home[number]}
        if close:
            found["c"] = []
            for other in close:
                both = [list(place) for place in stands[number] if place in stands[other]]
                both.sort(key=lambda place: (query._BOOK_ORDER[place[0]], *place[1:]))
                found["c"].append([other, len(both), both[0] if both else 0, int(other in first), home.get(other, -1)])
        if against:
            found["o"] = against[:OPPOSITES]
        if len(found) > 1:
            shards[f"{number[0]}{int(re.search(r"\d+", number)[0]) // 100:02d}"][number] = found
    shutil.rmtree(OUT, ignore_errors=True)
    popups.dump(OUT / "from.json", word_fields.CREDIT)
    for name, data in shards.items():
        popups.dump(OUT / f"{name}.json", data)
    print(f"{sum(map(len, shards.values()))} words with close words or opposites, {sum(p.stat().st_size for p in OUT.glob('*')) / 1e6:.1f} MB")
