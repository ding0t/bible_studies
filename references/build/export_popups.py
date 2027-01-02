"""Emit the data behind the site's verse and word pop-ups to docs/content/assets/popups/.

Committed rather than generated in CI, for the same reason as export_links.py: bible-text.db is a
gitignored build artifact the deploy workflow cannot rebuild. Re-run by hand when the data changes.

Everything written here ships to every reader's browser, so every source is `open` tier:

- verses/<Book>.json   the site's reading translation (sources.toml [reading_translation], the BSB
                       since 2026-10-28), the whole book, with its footnotes and the strongest few
                       OpenBible.info cross-references per verse (CC BY). Whole books rather than
                       only the verses the site cites: a reader opening context around a cited
                       verse needs its neighbours, and a new study should not need a re-export.
                       `t` names the translation, so nothing downstream hard-codes one; a verse
                       the reading text omits (Matthew 17:21) comes from the fallback and is
                       listed in `f`, so it can be labelled rather than shown as though printed.
- words/<H|G><nn>.json  one file per hundred Strong's numbers. Transliteration, part of speech and
                       gloss from STEPBible's TBESH/TBESG (CC BY); occurrence counts, where the
                       word occurs and its commonest contextual renderings from MACULA (CC BY
                       4.0) and the LXX lemmas.
                       TBESH's "Meaning" column is left out: its header says it derives from Online
                       Bible's abridged BDB and asks that permission be sought, which CC BY alone
                       does not settle.
- forms/<hex>.json     every inflected form in the Hebrew Bible (OSHB morphhb, CC BY), the Greek NT
                       (MACULA) and the LXX lemmas, keyed by form_key and sharded by first two letters,
                       mapped to its Strong's number. This is what lets ὑψωθῆναι open G5312 and a
                       quoted Hebrew sentence open word by word, with no tag in the study.
- parse/<hex>.json     the same keys, mapped to the form's morphology code where one parsing covers
                       nearly all its occurrences, and grammar.json, STEPBible's plain-English
                       reading of each code (TEGMC/TEHMC, CC BY): "a male PERSON that is having
                       something done to them". A form with two common parsings gets none, since
                       the card cannot know which the page means.
- original/<Book>/<chapter>.json  each verse in the language it was written in, numbered as the
                       reading translation numbers it: the Berean Interlinear's words (public domain),
                       the text the BSB translates, each with its Strong's number, transliteration,
                       the BSB's English for it and where that English sits in the BSB verse, plus
                       MACULA's parsing code (CC BY 4.0) for grammar.json. An Old Testament chapter
                       also carries Brenton's Septuagint, a New Testament one Salkinson-Ginsburg's
                       Hebrew translation. See export_originals.
- A name's entry also says who it is: each individual STEPBible's TIPNR files under the number
  (CC BY), with STEP's one-line description, parents, spouses and children, and the id of the
  person in this site's family tree where genealogy_check.py matches one. A Greek name points at
  its Hebrew original (TBESG's "the Greek of"), and the Hebrew name back, so Jesse's card counts
  both testaments.

Counts come from the data, never from a study's sentence, so a pop-up stays right when a study's
claim is wrong.

Usage: uv run python export_popups.py
"""
import difflib
import json
import re
import shutil
import tomllib
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import genealogy_check
import query
import source_catalog
import versification

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "docs" / "content" / "assets" / "popups"
LEXICONS = REPO / "references" / "open-data" / "stepbible-data" / "Lexicons"
MORPHOLOGY = REPO / "references" / "open-data" / "stepbible-data" / "Morphology codes"
PEOPLE_PER_NAME = 4
FAMILY_SHOWN = 6
CROSSREFS_PER_VERSE = 5
RENDERINGS = 5
EVERY_OCCURRENCE = 20
VERSES_OF_A_WORD = 6
TOP_BOOKS = 5

POS = {
    "N": "noun", "V": "verb", "A": "adjective", "Adv": "adverb", "Conj": "conjunction",
    "Prep": "preposition", "Part": "particle", "Intj": "interjection", "Art": "article",
    "PerP": "pronoun", "DemP": "pronoun", "RelP": "pronoun", "IntP": "pronoun", "Intg": "interrogative",
    "Neg": "negative", "Cond": "conditional", "ImpP": "pronoun", "RecP": "pronoun", "RefP": "pronoun",
    "PosP": "pronoun", "IndP": "pronoun", "Cor": "correlative",
}
# The Greek lexicon writes the smaller words its own way, and an unclear one as "A / G:ADV".
POS_GREEK = {
    "a": "adjective", "adv": "adverb", "conj": "conjunction", "cond": "conditional", "prep": "preposition",
    "prt": "particle", "inj": "interjection", "t": "article", "v": "verb",
} | dict.fromkeys("cdfikpqrsx", "pronoun")
LANGUAGE = {"H": "Hebrew", "A": "Aramaic", "G": "Greek", "N": "name"}


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def export_verses(conn) -> int:
    reading = source_catalog.reading_translation()
    meta = {"code": reading["code"], "name": reading["name"], "licence": reading["licence"],
            "fallback": {"code": reading["fallback_code"], "name": reading["fallback_name"],
                         "note": reading["fallback_note"]}}
    books: dict[str, dict] = defaultdict(lambda: {"t": meta, "v": defaultdict(dict), "f": [],
                                                  "n": {}, "x": {}})
    for row in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id=? ORDER BY book, chapter, verse",
            (reading["work_id"],)):
        books[row["book"]]["v"][str(row["chapter"])][str(row["verse"])] = row["text"].strip()
    for row in conn.execute(
            "SELECT book, chapter, verse, text FROM verses WHERE work_id=? ORDER BY book, chapter, verse",
            (reading["fallback_work_id"],)):
        chapter = books[row["book"]]["v"][str(row["chapter"])]
        if str(row["verse"]) not in chapter:
            chapter[str(row["verse"])] = row["text"].strip()
            books[row["book"]]["f"].append(f"{row['chapter']}:{row['verse']}")
    for row in conn.execute(
            "SELECT book, chapter, verse, text FROM notes WHERE work_id=? ORDER BY rowid",
            (reading["work_id"],)):
        books[row["book"]]["n"].setdefault(f"{row['chapter']}:{row['verse']}", []).append(row["text"])

    ranked = conn.execute(
        """SELECT from_book, from_chapter, from_verse, to_book, to_chapter,
                  to_verse_start, to_chapter_end, to_verse_end, votes
           FROM cross_references WHERE work_id='openbible-crossrefs' AND votes > 0
           ORDER BY from_book, from_chapter, from_verse, votes DESC""")
    for r in ranked:
        key = f"{r['from_chapter']}:{r['from_verse']}"
        refs = books[r["from_book"]]["x"].setdefault(key, [])
        if len(refs) < CROSSREFS_PER_VERSE:
            target = [r["to_book"], r["to_chapter"], r["to_verse_start"]]
            if r["to_chapter_end"] != r["to_chapter"]:
                target += [r["to_verse_end"], r["to_chapter_end"]]
            else:
                target.append(r["to_verse_end"] if r["to_verse_end"] != r["to_verse_start"] else None)
            refs.append(target)

    for book, data in books.items():
        dump(OUT / "verses" / f"{book}.json", data)
    return len(books)


# STEPBible's own ids, "H3448" or the disambiguated "H5660G": the language, then the number.
_STEP_STRONGS = re.compile(r"([HG])(\d{1,4})")


_NOT_THE_WORD = re.compile(r"= a (Name|Part|Spelling) of")
_CONSONANTS = re.compile("[^א-ת]")


def is_the_word(cols: list[str], headword: str, kind: str) -> bool:
    """Whether a row of STEPBible's Hebrew lexicon is the word Strong numbered. Rows of one number are in
    letter order, so a name built on a word can stand before it: H6965's first row is "(Leb)-kamai", its second
    "to arise". Such a row is marked as a name or part of another word, or is glossed like one, or has other
    letters or another part of speech than Strong's headword."""
    return (not _NOT_THE_WORD.search(cols[1])
            and not re.match(r"[(A-Z]", cols[6])
            and _CONSONANTS.sub("", cols[3].split(",")[0]) == _CONSONANTS.sub("", headword)
            and cols[5].partition(":")[2][:1].lower() == kind[:1])


def strongs_headwords(conn) -> dict[int, tuple[str, str]]:
    """Strong's own headword and part of speech for each Hebrew number that is an ordinary word."""
    return {int(r["word_id"][1:]): (r["headword"], r["part_of_speech"]) for r in conn.execute(
        "SELECT word_id, headword, part_of_speech FROM dictionary WHERE work_id='strongs-hebrew'"
        " AND part_of_speech IS NOT NULL AND part_of_speech NOT LIKE '%n-pr%'") if r["word_id"][1:].isdigit()}


def same_english(a: str, b: str) -> bool:
    """city and cities, praise and praised: the shorter word but for its last letter begins the longer."""
    short, long = sorted((a, b), key=len)
    return (a == b or (len(short) > 3 and long.startswith(short[:-1]))
            or (len(short) == 3 and long in {short + ending for ending in ("s", "es", "ed", "ing")}))


# MACULA glosses each word in its own verse, so a participle can come back as "he" or a
# construct noun as "of". Those say nothing about the word.
FUNCTION_WORDS = {"he", "she", "it", "they", "him", "her", "them", "i", "you", "we", "the", "a",
                  "an", "of", "to", "and", "in", "that", "which", "who", "is", "be", "was", "his"}
# English too common to show which word a translation means.
SAYS_NOTHING = FUNCTION_WORDS | {"as", "me", "my", "your", "their", "its", "our", "us", "have", "has", "had", "will",
                                 "shall", "not", "are", "were", "with", "from", "for", "on", "by", "at", "up"}


def translated_as(conn) -> dict[str, Counter]:
    """How the BSB translates each Strong's number, as counts of its English words, and of its uses under ""."""
    found: dict[str, Counter] = defaultdict(Counter)
    for r in conn.execute("SELECT work_id, strongs_id, english FROM interlinear_words WHERE english IS NOT NULL"):
        number = query.parse_strongs_id(r["strongs_id"])
        if number:
            words = set(re.findall("[a-z]+", r["english"].lower())) - SAYS_NOTHING
            if words:
                found[f"{'G' if r['work_id'] == 'berean-greek' else 'H'}{number[0]}"].update(words | {""})
    return found


def agreement(gloss: str, english: Counter) -> int:
    """How many uses of a word are translated by a word of this gloss."""
    words = set(re.findall("[a-z]+", re.sub(r"\(.*?\)", "", gloss).lower())) - SAYS_NOTHING
    return max((sum(n for e, n in english.items() if same_english(w, e)) for w in words), default=0)


# Two words can share a spelling and a number: H5892 lists "excitement" before "city". The row taken by its
# place gives way only where the translation all but never agrees with it and plainly agrees with another, in
# a share of its uses and in more than a couple of them.
NEVER, PLAINLY, ENOUGH = 0.05, 0.25, 3


def read_lexicon(path: Path, prefix: str, headwords: dict[int, tuple[str, str]] | None = None,
                 english: dict[str, Counter] | None = None) -> dict[int, dict]:
    """One entry per Strong's number: the first row that is_the_word, else the first, unless the way the word is
    translated shows it is another. Later rows for the same
    number are STEPBible's disambiguated sub-senses (usually proper names sharing the number). Where a
    number has no plain row at all -- H1350 is only H1350a "to redeem" and H1350b "redemption" -- the first
    lettered sense stands for it."""
    rows: dict[int, list[list[str]]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) >= 7 and re.fullmatch(rf"{prefix}\d{{4}}[a-zA-Z]?", cols[0]):
            rows[int(cols[0][1:5])].append(cols)
    entries: dict[int, dict] = {}
    for number, found in rows.items():
        known = (headwords or {}).get(number)
        cols = found[0]
        # Canaanite and the Nile are names in the lexicon's own marking and Strong's nouns: the name stays.
        if known and not (cols[5].startswith("N") and _CONSONANTS.sub("", cols[3]) == _CONSONANTS.sub("", known[0])):
            cols = next((r for r in found if is_the_word(r, *known)), cols)
        uses = (english or {}).get(f"{prefix}{number}", Counter())
        if agreement(cols[6], uses) < NEVER * uses[""]:
            others = [r for r in found if not _NOT_THE_WORD.search(r[1])
                      and (cols[5].startswith("N") or not re.search(r"^[A-Z]|\(", r[6]))]
            best = max(others, key=lambda r: agreement(r[6], uses), default=cols)
            if agreement(best[6], uses) >= max(ENOUGH, PLAINLY * uses[""]):
                cols = best
        lang, _, rest = cols[5].partition(":")
        kind = rest.split("-")[0]
        entries[number] = {
            "l": cols[3].strip(),
            "t": cols[4].strip(),
            "p": "name" if lang == "N" else POS.get(kind) or POS_GREEK.get(re.split(r"\s*[/+]", kind.lower())[0], kind.lower()),
            "lang": LANGUAGE.get(lang, ""),
            "g": plain_gloss(cols[6]),
        }
        # "G2421 = the Greek of  H3448": the Greek spelling of a Hebrew word, nearly always a name.
        if "the Greek of" in cols[1] and (target := _STEP_STRONGS.match(cols[2].strip())):
            entries[number]["e"] = f"{target[1]}{int(target[2])}"
    return entries


def plain_gloss(gloss: str) -> str:
    """STEPBible writes a sense as "word: sense" ("tree: wood", "to redeem: redeem"). Keep both
    halves unless the second only repeats the first."""
    head, _, sense = (part.strip() for part in gloss.replace("to to ", "to ").partition(":"))
    return head if not sense or sense.lower() in head.lower() else f"{head}, {sense}"



def clean_gloss(gloss: str) -> str:
    gloss = re.sub(r"[\[\]<>]", "", gloss).replace(".", " ").replace("_", " ")
    return re.sub(r"\s+", " ", gloss).strip().lower()


HEBREW = "macula-hebrew-wlc"


def usage(conn, work_id: str) -> tuple[Counter, dict[int, Counter], dict[int, list]]:
    """Occurrences and contextual glosses per Strong's number, by the dictionary word each is (word_ids), and one
    form of a Greek word (G2258, "was") by that form's own number. MACULA's own numbers cannot be counted for Hebrew:
    it files 161 of the 165 uses of הלל "praise" under lettered ids. bible_concordance's OSHB count is the one that agrees.

    Also returns where each word occurs, one entry per verse in canonical order, in the English numbering."""
    plain: Counter = Counter()
    lettered: Counter = Counter()
    glosses = {True: defaultdict(Counter), False: defaultdict(Counter)}
    places = {True: defaultdict(dict), False: defaultdict(dict)}
    rows = conn.execute(
        "SELECT m.strongs_id, w.word_id, m.gloss, book, chapter, verse FROM morphology m "
        "LEFT JOIN word_ids w USING (work_id, book, chapter, verse, word_position) "
        "WHERE work_id=? AND m.strongs_id != '' ORDER BY m.rowid", (work_id,)).fetchall()
    words = {row["word_id"] for row in rows} if work_id == query.GREEK else set()
    moved = versification.hebrew_in_english(conn) if work_id == HEBREW else {}
    counted = []
    for row in rows:
        numbers = {row["strongs_id"]}
        if work_id == HEBREW:
            numbers = {re.sub(r"\D", "", row["word_id"] or "")}
        elif words:
            numbers = {row["word_id"], *(f"G{int(n)}" for n in numbers if n.isdigit() and f"G{int(n)}" not in words)}
        counted += [(number.lstrip("G"), row) for number in numbers if number]
    for number, row in counted:
        parsed = query.parse_strongs_id(number)
        if not parsed:
            continue
        number, is_plain = parsed[0], not parsed[1]
        (plain if is_plain else lettered)[number] += 1
        if row["gloss"]:
            glosses[is_plain][number][clean_gloss(row["gloss"])] += 1
        place = (row["book"], row["chapter"], row["verse"])
        places[is_plain][number][moved.get(place, place)] = None
    counts = Counter({n: plain[n] or lettered[n] for n in plain.keys() | lettered.keys()})
    chosen = {n: glosses[True][n] if plain[n] else glosses[False][n] for n in counts}
    where = {n: list(places[bool(plain[n])][n]) for n in counts}
    return counts, defaultdict(Counter, chosen), defaultdict(list, where)


def spread(verses: list) -> dict:
    """A rare word lists every verse it is in -- the list a study's "only here" claim can be
    checked against. A common word gives the books it is concentrated in instead."""
    if len(verses) <= EVERY_OCCURRENCE:
        return {"o": [list(v) for v in verses]}
    return {"b": [[b, n] for b, n in Counter(b for b, _, _ in verses).most_common(TOP_BOOKS)]}


def individuals(conn) -> dict[str, list[dict]]:
    """Each TIPNR individual under its plain Strong's number, most often named first. STEP
    disambiguates by letter -- H5660G and H5660H are two men called Abdi -- and a page tags only
    the number, so the card lists them all rather than pick one."""
    in_tree = {}
    for person_id, person in genealogy_check.site_people().items():
        name_id, _ = genealogy_check.match(conn, person)
        if name_id:
            in_tree.setdefault(name_id, person_id)
    verses = Counter(dict(conn.execute(
        "SELECT name_id, COUNT(*) FROM name_references GROUP BY name_id").fetchall()))

    def names(value: str | None) -> list[str]:
        found = [re.sub(r"@[^(]*", "", part).replace("_", " ").strip()
                 for part in (value or "").split(",") if part.strip()]
        if len(found) > FAMILY_SHOWN:
            return found[:FAMILY_SHOWN] + [f"{len(found) - FAMILY_SHOWN} more"]
        return found

    found: dict[str, list] = defaultdict(list)
    for row in conn.execute(
            "SELECT name_id, kind, name, strongs, description, parents, partners, offspring, "
            "group_or_area, brief FROM proper_names WHERE strongs IS NOT NULL"):
        parsed = _STEP_STRONGS.match(row["strongs"])
        if not parsed:
            continue
        person = {"n": row["name"], "k": row["kind"],
                  "d": row["brief"] or row["description"] or row["group_or_area"] or ""}
        for field, key in (("parents", "pa"), ("partners", "sp"), ("offspring", "ch")):
            if row[field] and row["kind"] != "place":
                person[key] = names(row[field])
        if row["name_id"] in in_tree:
            person["id"] = in_tree[row["name_id"]]
        found[f"{parsed[1]}{int(parsed[2])}"].append((verses[row["name_id"]], person))
    return {number: [p for _, p in sorted(people, key=lambda x: -x[0])]
            for number, people in found.items()}


# STEPBible heads the divine name יְהֹוָה and transliterates it ye.ho.vah: the minority pointing (46
# times in the WLC, against 5,677 for יְהוָה) read as though its vowels were the name's own, which
# is how "Jehovah" was coined (docs/content/hebrew/pronunciation.md). The card prints the name as
# the text does and says how it is read, as the word cards do.
DIVINE_NAME = {
    3068: {"l": "יְהוָה", "t": "Yahweh (read Adonai)"},
    3069: {"l": "יְהוִה", "t": "Yahweh (read Elohim)"},
}
# STEPBible's row for אֵל as God is marked as a name of H3068, so is_the_word passes it over for "god".
GOD = 410
# STEPBible files ὕψιστος "Most High" as "the Greek of" H3068, yet its own entry says the LXX uses it
# "chiefly for עֶלְיוֹן"; kept, the YHWH card called it "the Greek spelling" of the name.
NOT_THE_GREEK_OF = {5310}


# Meanings the author has settled, with the reason for each: word_meanings.py proposes, word_review.py records.
DECISIONS = Path(__file__).resolve().parents[1] / "word-meanings.toml"


def decisions() -> dict[str, dict]:
    return tomllib.loads(DECISIONS.read_text(encoding="utf-8")) if DECISIONS.exists() else {}


READINGS = Path(__file__).resolve().parents[1] / "word-readings.toml"
_OPEN = re.compile(r"contested|uncertain|unsettled|not settled|not certain|unclear|unknown|not known|not described|disputed|debated|questions|guess|differ"
                   r"|divided?\b|perhaps|weighs|is open|\bsome (read|take|say)|\bmany (keep|read|take)|may be (one|a different) word|(^|\. )(Open|Contested)\b", re.I)
# What a note says to the author about the wording itself.
_OF_THE_WORDING = re.compile(r"draft|counted|wording|stronger than|TWOT|fits all|belongs? in the meaning|by itself|on its own|alone|too light|left out|sentence is|proposal|entry|\bours?\b|\bwe\b", re.I)


def doubts() -> dict[str, str]:
    """What is not certain about a word, from the note the author read beside the meaning they accepted."""
    readings, found = tomllib.loads(READINGS.read_text(encoding="utf-8")), {}
    for word, settled in decisions().items():
        reading = readings.get(word, {})
        if settled["decision"] == "accept" and reading.get("meaning") == settled["meaning"] and reading.get("inferred"):
            kept = " ".join(s for s in re.split(r"(?<=[.”]) (?=[“A-Z])", reading["inferred"]) if not _OF_THE_WORDING.search(s))
            if _OPEN.search(kept):
                found[word] = kept
    return found


def settle(cards: dict[int, dict], language: str = "H") -> None:
    """Put the accepted meanings on their entries, each with the reason a reader can open."""
    doubt = doubts()
    for word, settled in decisions().items():
        if word[0] == language and settled["decision"] == "accept":
            # Words sharing a number can mean the same, and a reader needs it said once.
            meaning = "; ".join(dict.fromkeys(settled["meaning"].split("; ")))
            cards[int(word[1:])].update({"g": meaning} | ({"y": settled["reason"]} if "reason" in settled else {}) | ({"d": doubt[word]} if word in doubt else {}))


def lexicons(conn) -> tuple[dict[int, dict], dict[int, dict], dict[str, Counter]]:
    """Every Hebrew and Greek word's card as the lexicons give it, corrected and with the author's own meanings."""
    english = translated_as(conn)
    hebrew = read_lexicon(next(LEXICONS.glob("TBESH*.txt")), "H", strongs_headwords(conn), english)
    greek = read_lexicon(next(LEXICONS.glob("TBESG*.txt")), "G", english=english)
    for number, fix in DIVINE_NAME.items():
        hebrew[number].update(fix)
    hebrew[GOD]["g"] = "God"
    settle(hebrew)
    settle(greek, "G")
    for number in NOT_THE_GREEK_OF:
        greek[number].pop("e", None)
    return hebrew, greek, english


def senses_of(conn) -> dict[str, list]:
    """[name, where it is so] for each sense of the words written up in full."""
    import word_senses     # it reads the decisions from here
    short = {word: senses.card for word, senses in word_senses.load(conn).items()}
    return {word: short.get(word) or [word_senses.named(sense) for sense in settled["senses"]]
            for word, settled in decisions().items() if settled["decision"] == "accept" and settled.get("senses")}


def words_of(conn) -> dict[str, list]:
    """Where unlike words share a number, each one from the master dictionary, the commonest first, as
    [letters, Hebrew, meaning, uses, verses if few, root, sound, why it has that meaning]: a card opened at Psalm 150:5 can then say "cymbals" for H6767
    and at Job 41:7 "fishing spear"."""
    heads = headwords(conn)
    several = {n: groups for n, groups in by_meaning(conn).items() if len(groups) > 1}
    group_of = {r["word_id"]: (n, i) for n, groups in several.items() for i, rows in enumerate(groups) for r in rows}
    moved, places = versification.hebrew_in_english(conn), defaultdict(dict)
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id=? ORDER BY rowid", (HEBREW,)):
        if r["word_id"] in group_of:
            at = (r["book"], r["chapter"], r["verse"])
            places[group_of[r["word_id"]]][moved.get(at, at)] = None
    return {n: [[letters_of(rows), rows[0]["headword"], rows[0]["meaning"], sum(r["uses"] for r in rows),
                 [list(p) for p in places[n, i]] if len(places[n, i]) <= VERSES_OF_A_WORD else [], root_of(rows, heads), rows[0]["transliteration"], next((r["reason"] for r in rows if r["reason"]), 0)]
                for i, rows in enumerate(groups)] for n, groups in several.items()}


def apart(conn) -> dict[str, list]:
    """The Dictionary's entries: id -> its rows. Words that share a number and mean different things each have their own,
    named by its first letter: H6767d is cymbals."""
    return {number if len(groups) == 1 else number + (letters_of(rows).replace("-", "")[:1] or "-"): rows
            for number, groups in by_meaning(conn).items() for rows in groups}


def by_meaning(conn) -> dict[str, list[list]]:
    """Strong's number -> its entries, those that mean the same together, the commonest meaning first. MACULA leaves
    some uses of a word without its letter, and a noun and adjective can both be "evil"."""
    found: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in conn.execute("SELECT * FROM entries ORDER BY uses DESC, word_id"):
        found[r["number"]][r["meaning"]].append(r)
    return {n: sorted(groups.values(), key=lambda rows: -sum(r["uses"] for r in rows)) for n, groups in found.items()}


def headwords(conn) -> dict[str, tuple[str, str]]:
    return {r["word_id"]: (r["headword"], r["transliteration"]) for r in conn.execute("SELECT * FROM entries")}


def root_of(rows: list, heads: dict[str, tuple[str, str]]) -> list | int:
    """[the root's number, its word, its sound, its meaning] of the first of these that has one, or 0."""
    row = next((r for r in rows if r["root"] in heads), None)
    return [re.match(r"[HG]\d+", row["root"])[0], *heads[row["root"]], row["root_meaning"]] if row else 0


def letters_of(rows: list) -> str:
    return "".join(letter_of(r["word_id"]) for r in rows)


def letter_of(word_id: str) -> str:
    return re.sub(r"^[HG]\d+", "", word_id) or "-"


def imagery_of(conn) -> dict[str, list]:
    """Strong's number -> what the word does that English cannot show, as [kind, line, certainty, who says so, verses, the
    letters of the words under the number it is about, or none for all of them]."""
    found = defaultdict(list)
    for r in conn.execute("SELECT * FROM imagery ORDER BY mark_id"):
        words = r["words"].strip("|").split("|")
        for number in dict.fromkeys(re.match(r"[HG]\d+", w)[0] for w in words):
            found[number].append([r["kind"], r["note"], r["certainty"], r["who_says"],
                                  r["places"].strip("|").split("|") if r["places"] else [],
                                  "" if number in words else "".join(letter_of(w) for w in words if re.match(r"[HG]\d+", w)[0] == number)])
    return found


def export_words(conn) -> int:
    hebrew, greek, _ = lexicons(conn)
    several, marks, senses = words_of(conn), imagery_of(conn), senses_of(conn)
    heads = headwords(conn)
    sharing = {r["number"]: r["sharing"] for r in conn.execute("SELECT number, sharing FROM entries WHERE sharing IS NOT NULL")}
    root = {n: root_of(groups[0], heads) for n, groups in by_meaning(conn).items() if len(groups) == 1}
    ot, ot_glosses, ot_places = usage(conn, "macula-hebrew-wlc")
    nt, nt_glosses, nt_places = usage(conn, "macula-greek-sblgnt")
    lxx, _, _ = usage(conn, "lxx-lemmas")

    greek_of = defaultdict(list)
    for number, entry in greek.items():
        if "e" in entry:
            greek_of[int(entry["e"][1:])].append(number)
    who = individuals(conn)

    written = 0
    for prefix, lexicon in (("H", hebrew), ("G", greek)):
        shards: dict[int, dict] = defaultdict(dict)
        for number, entry in lexicon.items():
            # Both halves of a name's count: Jesse is 42 times in the OT as H3448, 5 in the NT as G2421.
            if prefix == "G" and "e" in entry:
                hebrew_number = int(entry["e"][1:])
                entry["x"] = [{"id": entry["e"], "ot": ot[hebrew_number]}]
                people = who.get(entry["e"], [])
            else:
                if prefix == "H" and greek_of.get(number):
                    entry["x"] = [{"id": f"G{g}", "nt": nt[g]} for g in greek_of[number]]
                people = who.get(f"{prefix}{number}", [])
            if entry["p"] == "name" and people:
                entry["w"] = people[:PEOPLE_PER_NAME]
                if len(people) > PEOPLE_PER_NAME:
                    entry["wn"] = len(people)
            if prefix == "H":
                entry["c"] = {"ot": ot[number]}
                renderings = ot_glosses[number]
                entry.update(spread(ot_places[number]))
            else:
                entry["c"] = {"nt": nt[number], "lxx": lxx[number]}
                renderings = nt_glosses[number]
                entry.update(spread(nt_places[number]))
            useful = ((g, n) for g, n in renderings.most_common() if g and g not in FUNCTION_WORDS)
            entry["r"] = [[g, n] for g, n in list(useful)[:RENDERINGS]]
            if f"{prefix}{number}" in several:
                entry["m"] = several[f"{prefix}{number}"]
                # One description for two or more of them stays the number's until the author has it sorted by word.
                whys = [m[7] for m in entry["m"] if m[7]]
                if len(whys) > 1 and len(set(whys)) == 1:
                    for m in entry["m"]:
                        m[7] = 0
                else:
                    entry.pop("y", None)
                if f"{prefix}{number}" in sharing:
                    entry["j"] = sharing[f"{prefix}{number}"]
            if root.get(f"{prefix}{number}"):
                entry["q"] = root[f"{prefix}{number}"]
            if f"{prefix}{number}" in marks:
                entry["i"] = marks[f"{prefix}{number}"]
            if f"{prefix}{number}" in senses:
                entry["s"] = senses[f"{prefix}{number}"]
            shards[number // 100][str(number)] = entry
        for shard, data in shards.items():
            dump(OUT / "words" / f"{prefix}{shard:02d}.json", data)
            written += 1
    return written


# form_key must stay identical to formKey in app/src/utils/scriptureRefs.js: the browser looks a
# page's word up by it. Greek keeps its breathings, acute, circumflex and iota subscript, because
# those are what tell ἦν "was" from ἥν "whom"; a grave is the same accent as an acute. Hebrew drops
# cantillation, meteg and maqaf and keeps its vowel points. bare_key drops every mark, for studies
# that quote an unaccented or unpointed text, and is consulted only when the full key misses.
_HEBREW_MARKS = re.compile("[֑-ֽ֯־׀׃;·ʼ’']")
_GREEK_MARKS = re.compile("[̀-ͯ]")
_GREEK_KEPT = {"́", "̓", "̔", "͂", "ͅ"}
_ALL_MARKS = re.compile("[̀-ְͯ-ׇ]")
# A form whose commonest number has less than this share of its occurrences is ambiguous: the
# browser links it only when the page has already tagged one of its numbers.
DOMINANT = 0.8
MAX_CANDIDATES = 4


def form_key(word: str) -> str:
    plain = unicodedata.normalize("NFD", word).replace("̀", "́")
    plain = _GREEK_MARKS.sub(lambda m: m[0] if m[0] in _GREEK_KEPT else "", _HEBREW_MARKS.sub("", plain))
    return unicodedata.normalize("NFC", plain).lower().replace("ς", "σ")


def bare_key(key: str) -> str:
    return unicodedata.normalize("NFC", _ALL_MARKS.sub("", unicodedata.normalize("NFD", key)))


def shard_of(key: str) -> str:
    """The first two letters, points dropped: one letter alone leaves the vav shard at 640 KB,
    since every "and" form starts with it."""
    return "".join(f"{ord(ch):04x}" for ch in bare_key(key)[:2])


def export_forms(conn, grammar: dict, used: dict) -> int:
    """A key takes its numbers from the first source that has it: the forms attested in the Hebrew
    Bible and the Greek NT, then the lexicons' dictionary forms (so δίδωμι or שָׁבַת named with no
    number still resolves), then the bare keys of both, then the Septuagint's lemmas, which carry
    no accents at all."""
    known = {
        "H": set(read_lexicon(next(LEXICONS.glob("TBESH*.txt")), "H")),
        "G": set(read_lexicon(next(LEXICONS.glob("TBESG*.txt")), "G")),
    }
    attested, lexicon, septuagint = (defaultdict(Counter) for _ in range(3))
    parsings: dict[tuple[str, str], Counter] = defaultdict(Counter)

    def add(tier: dict, prefix: str, word: str | None, strongs: str | None,
            morph: str | None = None) -> None:
        parsed = query.parse_strongs_id(strongs)
        if not word or not parsed or parsed[0] not in known[prefix]:
            return
        key = form_key(word.replace("/", ""))
        if sum(ch.isalpha() for ch in key) >= 2:
            tier[key][f"{prefix}{parsed[0]}"] += 1
            if morph:
                parsings[key, f"{prefix}{parsed[0]}"][morph] += 1

    for row in conn.execute(
            "SELECT surface_form, strongs_id, morph_code FROM morphology WHERE work_id='morphhb-wlc'"):
        add(attested, "H", row["surface_form"], row["strongs_id"], row["morph_code"])
    for row in query.greek_numbers(conn):
        add(attested, "G", row["surface_form"], (row["number"] or "").lstrip("G"), row["morph_code"])
    for row in conn.execute(
            "SELECT lemma, strongs_id FROM morphology WHERE work_id='lxx-lemmas'"):
        add(septuagint, "G", row["lemma"], row["strongs_id"])
    for prefix, glob in (("H", "TBESH*.txt"), ("G", "TBESG*.txt")):
        for number, entry in read_lexicon(next(LEXICONS.glob(glob)), prefix,
                                          strongs_headwords(conn) if prefix == "H" else None).items():
            add(lexicon, prefix, entry["l"], str(number))

    def bare(tier: dict) -> dict:
        stripped: dict[str, Counter] = defaultdict(Counter)
        for key, ids in tier.items():
            stripped[bare_key(key)].update(ids)
        return stripped

    forms: dict[str, Counter] = {}
    for tier in (attested, lexicon, bare(attested), bare(lexicon), septuagint):
        for key, ids in tier.items():
            forms.setdefault(key, ids)

    shards: dict[str, dict] = defaultdict(dict)
    parses: dict[str, dict] = defaultdict(dict)
    for key, ids in forms.items():
        total = sum(ids.values())
        ranked = ids.most_common()
        if ranked[0][1] / total >= DOMINANT:
            value = ranked[0][0]
            code = dominant_parsing(parsings.get((key, value)))
            explained = code and explain(code, value[0], grammar)
            if explained:
                parses[shard_of(key)][key] = code
                used.update(explained)
        else:
            value = [i for i, n in ranked[:MAX_CANDIDATES] if n / total >= 0.1]
        shards[shard_of(key)][key] = value
    for shard, data in shards.items():
        dump(OUT / "forms" / f"{shard}.json", dict(sorted(data.items())))
    for shard, data in parses.items():
        dump(OUT / "parse" / f"{shard}.json", dict(sorted(data.items())))
    return len(shards)


# OSHB morphemes that attach to a word rather than carry it: the prefixed preposition, conjunction,
# article and interrogative, and every suffix. A word's own number is its last morpheme not in this
# list, so וְאֵת is H853 and לְדָוִד H1732; עָלַי, all prefix and suffix, is its preposition.
_ATTACHED = ("R", "C", "Td", "Ti", "S")
_CRITICAL_SIGNS = re.compile("[⸀-⸅]")
_CANTILLATION = re.compile("[֑-֯׀]")
_STOPS = ".,;·:—()[]’'\""


def macula_hebrew(conn, book: str, chapter: int, verse: int, aramaic: set[int]) -> list[tuple]:
    """(number, OSHB code) for each word of a Hebrew verse, MACULA's morphemes rejoined into words
    (a word is its node id without the last digit). The code carries its language letter
    ("HC/To", "ANcmsd/Td"), as grammar.json is keyed."""
    grouped: dict[str, list] = {}
    for r in conn.execute(
            "SELECT node_id, strongs_id, morph_code FROM morphology WHERE work_id='macula-hebrew-wlc' "
            "AND book=? AND chapter=? AND verse=? AND node_id IS NOT NULL ORDER BY word_position",
            (book, chapter, verse)):
        grouped.setdefault(r["node_id"][:-1], []).append(r)
    words = []
    for parts in grouped.values():
        main = next((p for p in reversed(parts) if not (p["morph_code"] or "").startswith(_ATTACHED)),
                    parts[0])
        parsed = query.parse_strongs_id(main["strongs_id"])
        number = parsed[0] if parsed else None
        codes = [p["morph_code"] for p in parts]
        words.append((number, ("A" if number in aramaic else "H") + "/".join(codes) if all(codes) else None))
    return words


def hebrew_verses_of(conn, book: str) -> dict[tuple[int, int], list[tuple[int, int]]]:
    """The Hebrew verses each English verse of a book holds. A psalm's title goes to verse 1, where the
    BSB prints it; a Hebrew verse that holds two English ones is shown under both."""
    held: dict[tuple[int, int], list] = defaultdict(list)
    for r in conn.execute("SELECT DISTINCT chapter, verse FROM morphology WHERE work_id='macula-hebrew-wlc' "
                          "AND book=? ORDER BY chapter, verse", (book,)):
        hv = (r["chapter"], r["verse"])
        moved = versification.move(conn, book, *hv, "masoretic", "english")
        for place in moved.places or filter(None, [moved.printed]):
            held[place[1:]].append(hv)
    return held


def english_spans(text: str, words: list[list], english_order: list[int | None]) -> list[tuple[int, int] | None]:
    """Where each word's BSB English sits in the BSB verse. The tables list the English in the BSB's
    own order, so the phrases are found left to right from a moving cursor: the second "that" in
    John 3:16 is ἵνα's because ὥστε's was found first."""
    spans: list[tuple[int, int] | None] = [None] * len(words)
    cursor = 0
    lowered = text.lower()
    for i in sorted((i for i, o in enumerate(english_order) if o is not None), key=lambda i: english_order[i]):
        phrase = re.sub(r"\s+", " ", words[i][3].replace("[", "").replace("]", "")).strip()
        phrase = re.sub(r" (?=[,;:])", "", phrase)  # "Jeshaiah [, Shimei]" is printed "Jeshaiah, Shimei"
        at = text.find(phrase, cursor)
        if at < 0:
            at = lowered.find(phrase.lower(), cursor)
        if at >= 0:
            spans[i] = (at, at + len(phrase))
            cursor = at + len(phrase)
    return spans


def pair(numbers_a: list, numbers_b: list) -> dict[int, int]:
    """Index in a -> index in b, matching the two Strong's sequences."""
    matcher = difflib.SequenceMatcher(None, numbers_a, numbers_b, autojunk=False)
    return {block.a + i: block.b + i for block in matcher.get_matching_blocks() for i in range(block.size)}


QUOTED_PER_VERSE = 2
SHARED_RUN = 2


def septuagint_quoted(conn, book: str, chapter: int, verse: int, words: list[list]) -> list:
    """The Septuagint verses a New Testament verse quotes (scripture_links 'quotation-greek', the
    strong links only, strongest first), each with the words the two share marked: runs of at least
    two words in the same order, so a shared article alone marks nothing. A run marks the NT word's
    index into `words` and the Septuagint word's index into its text split on spaces.

    Each entry is [English reference, Septuagint number, text, Septuagint indices]; the NT indices
    of all of them are merged into the verse's last entry, [None, None, None, NT indices]."""
    nt_keys = [bare_key(form_key(w[0].strip(_STOPS))) for w in words]
    entries, nt_marked = [], set()
    for link in conn.execute(
            "SELECT to_book, to_chapter, to_verse, to_english_chapter, to_english_verse FROM scripture_links "
            "WHERE link_type='quotation-greek' AND strong=1 AND from_book=? AND from_chapter=? AND "
            "from_verse=? ORDER BY alignment DESC LIMIT ?", (book, chapter, verse, QUOTED_PER_VERSE)):
        if link["to_english_chapter"] is None:
            continue
        text = conn.execute("SELECT text FROM verses WHERE work_id='ebible-grcbrent' AND book=? AND "
                            "chapter=? AND verse=?", (link["to_book"], link["to_chapter"], link["to_verse"])).fetchone()
        if not text:
            continue
        lxx_keys = [bare_key(form_key(t.strip(_STOPS))) for t in text["text"].split()]
        lxx_marked = []
        matcher = difflib.SequenceMatcher(None, nt_keys, lxx_keys, autojunk=False)
        for block in matcher.get_matching_blocks():
            if block.size >= SHARED_RUN:
                nt_marked.update(range(block.a, block.a + block.size))
                lxx_marked += range(block.b, block.b + block.size)
        entries.append([f"{link['to_book']} {link['to_english_chapter']}:{link['to_english_verse']}",
                        f"{link['to_chapter']}:{link['to_verse']}", text["text"].strip(), lxx_marked])
    if entries:
        entries.append([None, None, None, sorted(nt_marked)])
    return entries


# The Berean Interlinear gives these two uses of one word each other's English: "from the four winds, O breath".
MISPLACED = {"Ezek": {("7307", 37, 9): (2, 3)}}


PLACINGS = REPO / "references" / "word-placings.toml"


def placings() -> tuple[dict, dict]:
    """word-placings.toml, by (book, chapter, verse, number): the letter of the word each verse has, and the number of
    the word it has instead."""
    def place(reference: str, number: str) -> tuple:
        book, at = reference.split()
        chapter, verse = at.split(":")
        return book, int(chapter), int(verse), number

    data = tomllib.loads(PLACINGS.read_text(encoding="utf-8"))
    placed = {place(ref, row["word"]): letter for row in data["placed"] for letter, refs in row["at"].items() for ref in refs}
    return placed, {place(row["at"], row["word"]): row["to"] for row in data["refiled"]}


def swap_english(rows: list, number: str, i: int, j: int) -> None:
    uses = [n for n, r in enumerate(rows) if r["strongs_id"] == number]
    a, b = dict(rows[uses[i]]), dict(rows[uses[j]])
    for field in ("english", "english_position"):
        a[field], b[field] = b[field], a[field]
    rows[uses[i]], rows[uses[j]] = a, b


def export_originals(conn, grammar: dict, used: dict) -> int:
    """original/<Book>/<chapter>.json: each verse in the language it was written in, word by word,
    for the verse card's Hebrew, Greek and word-by-word views and for linking the BSB's English to
    the word it renders. An Old Testament chapter also carries Brenton's Septuagint (`g`), a New
    Testament one Salkinson-Ginsburg's Hebrew translation (`s`).

    The words are the Berean Interlinear's (interlinear_words): the text the BSB translates, in the
    BSB's own numbering, so the card shows the Greek behind the English the reader is reading. Each
    word is [form, Strong's id, grammar code, BSB English, transliteration, start, end]: the code is
    MACULA's (OSHB or Robinson, which grammar.json reads in plain English), matched to the word by
    Strong's sequence; start and end place the English in the BSB verse. A Hebrew verse the Hebrew
    Bible numbers differently is split into its Hebrew verses, each labelled with its number.

    Where a number covers unlike words, `h` says which of them (a card's `m`) this verse has, unless it is the
    commonest: "" where the two tagged texts number the word differently, so nothing can be said. `u` says which of a
    word's senses (a card's `s`, counted from 1) each of its uses in the verse has, where word_senses.py settles it."""
    import word_senses     # it reads the decisions from here
    senses = word_senses.load(conn)
    aramaic = {n for n, e in read_lexicon(next(LEXICONS.glob("TBESH*.txt")), "H").items()
               if e["lang"] == "Aramaic"}
    several = {n: rows[0][0] for n, rows in words_of(conn).items()}
    standing = defaultdict(lambda: defaultdict(set))
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id=? AND word_id IS NOT NULL", (HEBREW,)):
        number = re.match(r"H\d+", r["word_id"])[0]
        if number in several:
            standing[r["book"], r["chapter"], r["verse"]][number].add(letter_of(r["word_id"]))
    placed, refiled = placings()
    files = 0
    books = [r[0] for r in conn.execute("SELECT DISTINCT book FROM interlinear_words")]
    for book in books:
        chapters: dict[int, dict] = defaultdict(lambda: {"v": {}})
        greek = conn.execute("SELECT 1 FROM interlinear_words WHERE book=? AND work_id='berean-greek' LIMIT 1",
                             (book,)).fetchone() is not None
        held = {} if greek else hebrew_verses_of(conn, book)
        verses = defaultdict(list)
        for r in conn.execute("SELECT chapter, verse, surface_form, strongs_id, morph_code, transliteration, "
                              "english, english_position FROM interlinear_words WHERE book=? "
                              "ORDER BY chapter, verse, word_position", (book,)):
            verses[(r["chapter"], r["verse"])].append(r)
        for (number, c, v), (i, j) in MISPLACED.get(book, {}).items():
            swap_english(verses[c, v], number, i, j)
        for (b, c, v, number), to in refiled.items():
            if b == book:
                verses[c, v] = [{**dict(r), "strongs_id": to[1:]} if r["strongs_id"] == number[1:] else r for r in verses[c, v]]
        bsb = {(r["chapter"], r["verse"]): r["text"].strip() for r in conn.execute(
            "SELECT chapter, verse, text FROM verses WHERE work_id='berean-bsb' AND book=?", (book,))}
        for (c, v), rows in verses.items():
            numbers = [int(r["strongs_id"]) if (r["strongs_id"] or "").isdigit() else None for r in rows]
            prefix = "G" if greek else "H"
            words = [[_CANTILLATION.sub("", r["surface_form"]), f"{prefix}{n}" if n else 0, 0,
                      r["english"] or 0, r["transliteration"] or 0] for r, n in zip(rows, numbers)]
            labels: list[str | None] = [None] * len(words)
            if greek:
                macula = conn.execute(
                    "SELECT surface_form, strongs_id, morph_code FROM morphology WHERE "
                    "work_id='macula-greek-sblgnt' AND book=? AND chapter=? AND verse=? ORDER BY word_position",
                    (book, c, v)).fetchall()
                text = conn.execute("SELECT text FROM verses WHERE work_id='sblgnt' AND book=? AND chapter=? "
                                    "AND verse=?", (book, c, v)).fetchone()
                tokens = _CRITICAL_SIGNS.sub("", text["text"]).split() if text else []
                if len(tokens) != len(macula):
                    tokens = []
                matched = pair(numbers, [(p[0] if (p := query.parse_strongs_id(m["strongs_id"])) else None)
                                         for m in macula])
                for i, j in matched.items():
                    words[i][2] = macula[j]["morph_code"] or 0
                    # The SBLGNT's punctuation, where the two texts have the same word here.
                    if tokens and bare_key(form_key(tokens[j].strip(_STOPS))) == bare_key(form_key(words[i][0])):
                        words[i][0] = words[i][0] + tokens[j][len(tokens[j].rstrip(".,;·:—")):]
            else:
                segments = held.get((c, v), [])
                hebrew = [(hv, w) for hv in segments for w in macula_hebrew(conn, book, *hv, aramaic)]
                matched = pair(numbers, [w[0] for _, w in hebrew])
                for i, j in matched.items():
                    words[i][2] = hebrew[j][1][1] or 0
                    labels[i] = f"{hebrew[j][0][0]}:{hebrew[j][0][1]}"
                # A word the match missed belongs to the Hebrew verse of the word before it.
                for i in range(1, len(labels)):
                    labels[i] = labels[i] or labels[i - 1]
                first = next((lab for lab in labels if lab), None)
                labels = [lab or first for lab in labels]
                here = {}
                for number in {w[1] for w in words if w[1] in several}:
                    letters = set().union(*(standing[(book, *hv)][number] for hv in segments)) or set(placed.get((book, c, v, number), ""))
                    if not letters or not letters <= set(several[number]):
                        here[number] = "".join(sorted(letters))
                for number in dict.fromkeys(w[1] for w in words if w[1] in senses):
                    found = [senses[number].at((book, c, v), i, w[3] or "") for i, w in enumerate(w for w in words if w[1] == number)]
                    if any(found):
                        chapters[c].setdefault("u", {}).setdefault(str(v), {})[number] = found
                if here:
                    chapters[c].setdefault("h", {})[str(v)] = dict(sorted(here.items()))
            for i, span in enumerate(english_spans(bsb.get((c, v), ""), words,
                                                   [r["english_position"] if r["english"] else None for r in rows])):
                if span:
                    words[i] += list(span)
            for word in words:
                if word[2] and (explained := explain(word[2], prefix, grammar)):
                    used.update(explained)
            distinct = list(dict.fromkeys(labels))
            if greek or distinct == [f"{c}:{v}"] or distinct == [None]:
                chapters[c]["v"][str(v)] = words
            else:
                chapters[c]["v"][str(v)] = {"p": [[label, [w for w, lab in zip(words, labels) if lab == label]]
                                                  for label in distinct]}
            if greek:
                text = conn.execute("SELECT text FROM verses WHERE work_id='ebible-hebsg' AND book=? AND "
                                    "chapter=? AND verse=?", (book, c, v)).fetchone()
                if text:
                    chapters[c].setdefault("s", {})[str(v)] = text["text"].strip()
                quoted = septuagint_quoted(conn, book, c, v, words)
                if quoted:
                    chapters[c].setdefault("q", {})[str(v)] = quoted
                continue
            # Brenton numbers a psalm's title as its verse 1, as the Hebrew does, so the Septuagint is
            # found from each Hebrew verse rather than from the English one.
            septuagint = []
            for hv in held.get((c, v), []):
                ref = versification.move(conn, book, *hv, "masoretic", "lxx").ref
                text = ref and conn.execute("SELECT text FROM verses WHERE work_id='ebible-grcbrent' AND "
                                            "book=? AND chapter=? AND verse=?", ref).fetchone()
                if text:
                    septuagint.append([f"{ref[1]}:{ref[2]}", text["text"].strip()])
            if len(septuagint) == 1 and septuagint[0][0] == f"{c}:{v}":
                chapters[c].setdefault("g", {})[str(v)] = septuagint[0][1]
            elif septuagint:
                chapters[c].setdefault("g", {})[str(v)] = {"p": septuagint}
        for c, data in chapters.items():
            dump(OUT / "original" / book / f"{c}.json", data)
            files += 1
    return files


def dominant_parsing(codes: Counter | None) -> str | None:
    if not codes:
        return None
    code, n = codes.most_common(1)[0]
    return code if n / sum(codes.values()) >= DOMINANT else None


def explain(code: str, prefix: str, grammar: dict) -> dict | None:
    """The grammar entries a code needs, keyed as the browser looks them up: the Greek code
    whole, a Hebrew one per segment with its language letter ("HC/Vqw3ms" is "HC" and "HVqw3ms").
    None if any part has no reading, so a card never explains half a word."""
    if prefix == "G":
        parts = [code]
    else:
        language, rest = code[0], code[1:]
        parts = [language + segment for segment in rest.split("/")]
    found = {part: grammar.get(part) for part in parts}
    return found if all(found.values()) else None


def tidy(text: str) -> str:
    """STEP's quoting and emphasis marks off, and its low comma (U+201A) made a comma."""
    text = text.replace("\u201a", ",").replace("_", "")
    return re.sub(r"\s+", " ", text).strip().strip('"').strip()


def read_grammar() -> dict[str, list[str]]:
    """STEPBible's plain-English reading of each morphology code: [label, meaning, example].

    A record is a code line with its Function= fields, three indented lines, then "$". OSHB writes
    a few codes STEP does not -- a proper noun without its gender ("HNp"), an infinitive without
    its state ("HVqc") -- so a Hebrew code missing outright takes the label its whole family
    shares ("Noun Proper name"), with no meaning or example, which would claim more than the
    code says."""
    grammar: dict[str, list[str]] = {}
    for path in (next(MORPHOLOGY.glob("TEGMC*.txt")), next(MORPHOLOGY.glob("TEHMC*.txt"))):
        code, lines = None, []
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("$"):
                if code and len(lines) >= 2:
                    clean = [tidy(l) for l in lines[:3]]
                    if len(clean) == 3:  # 'Example: "of, from": "of, to"' gives two; keep one
                        clean[2] = tidy(re.sub(r"^Example:\s*", "", clean[2]).split('": "')[0])
                    grammar.setdefault(code, (clean + [""] * 3)[:3])
                code, lines = None, []
            elif line and not line[0].isspace() and "\tFunction=" in line:
                code, lines = line.split("\t")[0].strip(), []
            elif code and line.strip():
                lines.append(line)
    # TEHMC's suffix examples are swapped between singular and plural ("Sp1bs", my, is glossed
    # "we, us, our"; "Sp1bp" "I, me, my"), so they are left off; the labels are right.
    for code, entry in grammar.items():
        if code[:2] in ("HS", "AS"):
            entry[2] = ""
    hebrew = [k for k in grammar if k[0] in "HA" and not k.startswith(("H:", "A:"))]

    class WithFamilies(dict):
        def get(self, key, default=None):
            if key in self:
                return self[key]
            if key[0] not in "HA":
                return default
            # OSHB's infinitive "Vqc" is STEP's "Vqcc" (the state written twice), and OSHB's
            # "common" gender STEP's "either" ("Sp1cs" is "Sp1bs").
            for spelling in (key + key[-1], key[:2] + key[2:].replace("c", "b")):
                if spelling in self:
                    return self[spelling]
            family = [self[k][0].split() for k in hebrew if k.startswith(key)]
            if not family:
                return default
            shared = []
            for words in zip(*family):
                if len(set(words)) > 1:
                    break
                shared.append(words[0])
            label = " ".join(shared).rstrip("(:;, ")
            if not label:
                return default
            self[key] = [label, "", ""]
            return self[key]

    return WithFamilies(grammar)


def main() -> int:
    conn = query.connect()
    # Clear only what this script writes. renderings.json beside them is alignment_ranking.py's and
    # committed; wiping the whole folder deleted it, and the pop-up loads it with a silent fallback.
    for owned in ("verses", "words", "forms", "parse", "original"):
        shutil.rmtree(OUT / owned, ignore_errors=True)
    books = export_verses(conn)
    shards = export_words(conn)
    grammar, used = read_grammar(), {}
    forms = export_forms(conn, grammar, used)
    chapters = export_originals(conn, grammar, used)
    dump(OUT / "grammar.json", dict(sorted(used.items())))
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    print(f"wrote {books} verse files, {shards} word files, {forms} form files and {chapters} "
          f"original-language chapters to "
          f"{OUT.relative_to(REPO)} ({size / 1_000_000:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
