"""Our own dictionary: one entry for each dictionary word of the Hebrew and Greek Bible, over the sources it was
made from, which stay as they are in `dictionary`, `word_senses` and `word_ids`. Where several words share a
Strong's number each has its own entry, so a meaning belongs to the verses its word stands in.

    uv run python master_dictionary.py            # writes `entries` and `imagery` into out/bible-text.db; build.py does too
    uv run python master_dictionary.py H6767      # that number's entries

The author's decisions come from references/word-meanings.toml (word_review.py) and references/word-imagery.toml.
A meaning nobody has judged is the pop-up lexicon's, or for one of several words under a number, STEPBible's or BDB's.
"""
import argparse
import json
import re
import sqlite3
import tomllib
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree

import export_popups as popups
import query
import word_meanings

IMAGERY = Path(__file__).resolve().parents[1] / "word-imagery.toml"
LEXICAL_INDEX = popups.LEXICONS.parents[1] / "hebrew-lexicon" / "LexicalIndex.xml"
# Where BDB's family is that of another reading of the word, and why.
NOT_THE_ROOT_OF = {"H1222": "BDB reads Job 36:19 as “in distress”; our entry is the other reading, gold"}
LONGEST_ROOT = 5      # a longer "gloss" is a phrase of a verse
# Neither table names a work: export_open_edition.py's WITHOUT_A_WORK says on what terms they go out.
TABLES = """
DROP TABLE IF EXISTS entries;
CREATE TABLE entries (              -- this project's own dictionary, a row for each dictionary word
    word_id TEXT PRIMARY KEY,       -- as word_ids and dictionary have it: 'H6767d', 'G26'
    number TEXT NOT NULL,           -- the Strong's number it shares with any others: 'H6767'
    headword TEXT NOT NULL, transliteration TEXT, language TEXT, part_of_speech TEXT,
    meaning TEXT NOT NULL,
    meaning_from TEXT NOT NULL,     -- 'author' | 'step' | 'bdb': who the meaning is taken from
    reason TEXT,                    -- why the author settled on it, in plain English
    sharing TEXT,                   -- how the unlike words that share its number are related, where the author has said
    root TEXT,                      -- the word it comes from, as BDB arranges its families ('H5130b' for the sieve)
                                    -- or Strong's derives a Greek word; NULL where that is no word of the Bible
    root_meaning TEXT,              -- what BDB says that root means: "to move to and fro"
    uses INTEGER NOT NULL,          -- in the Hebrew Bible or the Greek New Testament
    septuagint_uses INTEGER         -- Greek words only
);
CREATE INDEX idx_entries_number ON entries(number);
DROP TABLE IF EXISTS imagery;
CREATE TABLE imagery (              -- what the word or the passage does in Hebrew or Greek that English cannot show,
                                    -- each one accepted by the author
    mark_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,             -- 'sound' | 'look' | 'picture' | 'wordplay' | 'name'
    note TEXT NOT NULL,             -- the line a reader sees
    certainty TEXT NOT NULL,        -- 'certain' | 'probable' | 'doubtful'
    who_says TEXT NOT NULL,         -- 'BDB', 'Strong''s', 'Abbott-Smith', or 'the author'
    words TEXT NOT NULL,            -- '|H8247|H8245|'
    places TEXT                     -- '|Jer 1:11|Jer 1:12|' for a play in one passage; NULL: true of the word anywhere
);
"""


def imagery() -> dict[str, dict]:
    return tomllib.loads(IMAGERY.read_text(encoding="utf-8")) if IMAGERY.exists() else {}


def roots(conn) -> dict[str, tuple[str, str]]:
    """word id -> (its root's word id, what the root means). A root shows the picture a word grew from; what the word
    means is settled by its use. Names are left out, since what a name comes from is often a guess."""
    ns = {"o": "http://openscriptures.github.com/morphhb/namespace"}
    article = {r["word_id"]: r["entry"] or "" for r in conn.execute("SELECT word_id, entry FROM dictionary WHERE work_id='bdb'")}
    index, sharing = {}, defaultdict(list)
    for entry in ElementTree.parse(LEXICAL_INDEX).getroot().iterfind(".//o:entry", ns):
        xref, etym = entry.find("o:xref", ns), entry.find("o:etym", ns)
        word = f"H{xref.get('strong')}{xref.get('aug') or ''}" if xref is not None and xref.get("strong") else None
        index[entry.get("id")] = (word, entry.findtext("o:w", "", ns), entry.findtext("o:pos", "", ns),
                                  entry.findtext("o:def", "", ns), etym)
        if word:
            sharing[article.get(word)].append(entry.findtext("o:def", "", ns))
    found = {}
    for word, form, kind, _, etym in index.values():
        root = index.get((etym.text or "").strip()) if etym is not None and etym.get("type") == "sub" else None
        if not word or word in NOT_THE_ROOT_OF or not root or not root[0] or root[0] == word or kind == "Np" or root[2] not in {"V", "N", "A"}:
            continue
        # One article can serve two of the index's words: "bind, pledge" is also its "travail". What it says first is the root's.
        text = article.get(root[0], "")
        meaning = min((d for d in sharing[text] if d in text), key=text.index, default=root[3]) if text else root[3]
        if meaning and len(meaning.split()) <= LONGEST_ROOT and not (root[2] == "V" and meaning.endswith("ing")) and grew_from(form, root[1]):
            meaning = meaning.replace("shew", "show")
            found[word] = (root[0], meaning if root[2] != "V" or meaning.startswith("to ") else f"to {meaning}")
    return found


def grew_from(word: str, root: str) -> bool:
    """Whether the root's consonants stand in the word in order. A weak letter, an n and the second of a pair often
    drop out: חַג from חגג, אֱמֶת from אמן."""
    word, root = (re.sub("[^א-ת]", "", w).translate(str.maketrans("ךםןףץ", "כמנפצ")) for w in (word, root))
    left = iter(word)
    return all(letter in left for letter in re.sub(r"(.)\1", r"\1", re.sub("[אהוינ]", "", root)))


def sounds() -> dict[str, list[tuple[str, str]]]:
    """word id, or its number alone -> each [headword, transliteration] STEPBible has for it."""
    found = defaultdict(list)
    for line in next(popups.LEXICONS.glob("TBESH*.txt")).read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) >= 7 and (m := re.fullmatch(r"H0*(\d+)([a-z]?)", cols[0])):
            for key in {f"H{m[1]}{m[2]}", f"H{m[1]}"}:
                found[key].append((cols[3].strip(), cols[4].strip()))
    return found


def sound_of(word_id: str, number: str, headword: str, card: dict, known: dict) -> str:
    """How this word sounds. Words that share a number need not sound alike: תַּן is tan, and תַּנִּין tannin."""
    def spelling(word: str) -> str:
        return re.sub("[^\u05b0-\u05bc\u05c1\u05c2א-ת]", "", word)
    said = [(card["l"], card["t"]), *known[word_id], *known[number]]
    return next((t for form, t in said if spelling(form) == spelling(headword)), (known[word_id] or said)[0][1])


def described(settled: dict, word_id: str) -> tuple[str, str | None]:
    """A word's own description, or the one written for all that share its number, and how they are related."""
    return settled.get("reasons", {}).get(word_id) or settled["reason"], settled.get("between")


def rows(conn) -> list[tuple]:
    hebrew, greek, _ = popups.lexicons(conn)
    w = word_meanings.Witnesses(conn)
    named = {r["word_id"]: r for r in conn.execute("SELECT * FROM dictionary WHERE work_id='bdb'")}
    decided = {word: d for word, d in popups.decisions().items() if d["decision"] == "accept"}
    root_of, known = roots(conn), sounds()
    counts = {work: Counter(dict(conn.execute("SELECT word_id, count(*) FROM word_ids WHERE work_id=? AND word_id IS"
                                              " NOT NULL GROUP BY word_id", (work,)).fetchall()))
              for work in ("macula-hebrew-wlc", "macula-greek-sblgnt", "lxx-lemmas")}
    out = []
    sharing = defaultdict(list)
    for word_id in counts["macula-hebrew-wlc"]:
        sharing[query.parse_strongs_id(word_id[1:])[0]].append(word_id)
    for number, words in sorted(sharing.items()):
        card = hebrew.get(number)
        if not card:
            continue
        settled = decided.get(f"H{number}")
        for word_id in sorted(words):
            own = named.get(word_id)
            meaning, source = card["g"], "step"
            if settled and (len(words) == 1 or word_id in settled.get("words", {})):
                meaning, source = settled.get("words", {}).get(word_id, settled["meaning"]), "author"
            elif len(words) > 1 and card["p"] != "name":
                step, bdb = w.step.get(word_id), w.bdb.get(word_id)
                meaning, source = (step, "step") if step else (bdb, "bdb") if bdb else (card["g"], "step")
            headword = own["headword"] if own else card["l"]
            out.append((word_id, f"H{number}", headword, sound_of(word_id, f"H{number}", headword, card, known), card["lang"], card["p"],
                        meaning, source, *(described(settled, word_id) if source == "author" else (None, None)), *root_of.get(word_id, (None, None)),
                        counts["macula-hebrew-wlc"][word_id], None))
    # Strong's derives a Greek word from one other, or from the parts of a compound; only the first is a root to show.
    source = {r["word_id"]: m[1] for r in conn.execute("SELECT word_id, entry FROM dictionary WHERE work_id='strongs-greek'"
                                                       " AND entry IS NOT NULL")
              if (m := re.match(r"from G(\d+) \([^)]*\);", r["entry"]))}
    for number, card in sorted(greek.items()):
        word_id = f"G{number}"
        parent = greek.get(int(source.get(word_id, 0)))
        root = (f"G{int(source[word_id])}", parent["g"]) if parent and card["p"] != "name" else (None, None)
        uses, septuagint = counts["macula-greek-sblgnt"][word_id], counts["lxx-lemmas"][word_id]
        if uses or septuagint:
            out.append((word_id, word_id, card["l"], card["t"], card["lang"], card["p"], card["g"],
                        *(("author", decided[word_id]["reason"], None) if word_id in decided else ("step", None, None)), *root, uses, septuagint))
    return out


def write(conn) -> tuple[int, int]:
    conn.row_factory = sqlite3.Row
    made = rows(conn)
    marks = [(mark, m["kind"], m["note"], m["certainty"], m["who_says"], "|" + "|".join(m["words"]) + "|",
              "|" + "|".join(m["places"]) + "|" if m.get("places") else None)
             for mark, m in imagery().items() if m["decision"] == "accept"]
    conn.executescript("BEGIN;" + TABLES)
    conn.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", made)
    conn.executemany("INSERT INTO imagery VALUES (?,?,?,?,?,?,?)", marks)
    conn.commit()
    return len(made), len(marks)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("number", nargs="?")
    args = parser.parse_args()
    if args.number:
        conn = query.connect()
        print(json.dumps([dict(r) for r in conn.execute("SELECT * FROM entries WHERE number=? OR word_id=?",
                                                        (args.number, args.number))], ensure_ascii=False, indent=1))
        return
    conn = sqlite3.connect(query.DB_PATH)
    print("{} entries, {} imagery marks".format(*write(conn)))


if __name__ == "__main__":
    main()
