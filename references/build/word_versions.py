"""How the English versions we hold take each Hebrew word, as a check on the meanings put to the author.

    uv run python word_versions.py     # out/word-versions.json, which word_review.py shows on each card

Few of them are tagged word by word, so this learns which English word goes with which Hebrew one, from every
verse of the Old Testament at once (IBM's first alignment model), and takes each version's likeliest word in each verse.
Against the BSB's and the ESV's own tags it is right about three times in four, and little more than half the time for a
word used once or twice, so read the vote and not a single verse. The versions of one family share one vote: the KJV and
its revisions would otherwise outvote everyone.

The modern versions are in study-notes.db, which stays on this computer. Only single words and counts are written here, to
out/, which is not committed.
"""
import json
import re
from collections import Counter, defaultdict

import numpy as np

import query
import study_notes_query
import versification
import word_meanings

OUT = word_meanings.OUT.with_name("word-versions.json")
OPEN = {"Geneva": "scrollmapper-Geneva1599", "KJV": "scrollmapper-KJV", "DRC": "scrollmapper-DRC", "YLT": "scrollmapper-YLT",
        "Darby": "scrollmapper-Darby", "ASV": "scrollmapper-ASV", "Rotherham": "scrollmapper-Rotherham", "JPS": "ebible-engjps",
        "BBE": "scrollmapper-BBE", "LITV": "scrollmapper-LITV", "WEB": "ebible-eng-web", "LEB": "scrollmapper-LEB",
        "BSB": "berean-bsb", "ULT": "uw-ult"}
MODERN = {"NASB": "nasb-1995", "ESV": "esv-study-bible", "LSB": "lsb-2021", "NIV": "niv-cultural-backgrounds-study-bible",
          "NKJV": "nkjv-cultural-backgrounds-study-bible", "CSB": "csb-ancient-faith-study-bible", "NLT": "nlt-life-application-study-bible"}
# Versions that revise one another. Any not named here stands alone.
FAMILIES = (("Geneva", "KJV", "NKJV", "LITV"), ("ASV", "WEB", "NASB", "LSB", "ULT"))
SHARE = {name: 1 / len(family) for family in FAMILIES for name in family}
COMMON_HEBREW = 6000     # a word in more verses than this is a particle, and would claim any English word
ROUNDS = 5
SURE = .3                # a version's word is taken where this much of it is explained by the Hebrew one
SHOWN, LEAST_SHARE = 8, .03
STOP = set("""the a an and of to in for with on at by from as is are was were be been am i you he she it they we me him her them us my your
his its their our thy thee thou ye shall will would may have has had do did does not no nor or but that this these those which who whom
whose what when then there here so if into unto upon than also all any one let o oh yea even because hath hast doth didst art wilt shalt
mine thine himself themselves yourself myself itself about through between came how where while until till now yet such very more most
other another own same being can could should might must god""".split())
Ref = tuple[str, int, int]


def stem(word: str) -> str:
    for end, left in (("iness", "y"), ("ies", "y"), ("ied", "y"), ("sses", "ss"), ("ing", ""), ("eth", ""), ("edst", ""), ("ed", ""), ("es", ""), ("s", "")):
        if word.endswith(end) and len(word) - len(end) >= 3:
            word = word[:-len(end)] + left
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "sl":
        word = word[:-1]
    return word.rstrip("e") if len(word) > 3 else word


def texts(conn, versions: dict[str, str], modern: dict[str, str]):
    """(version, verse in English numbering, its text)"""
    latin = {(r["book"], r["chapter"], r["verse"]): (r["english_book"], r["english_chapter"], r["english_verse"]) for r in conn.execute(
        "SELECT * FROM verse_map WHERE work_id='scrollmapper-DRC' AND verse IS NOT NULL")}
    sources = [(conn, versions)]
    try:
        sources += [(study_notes_query.connect(), modern)] if modern else []
    except study_notes_query.SourceUnavailable as missing:
        print(f"without the modern versions: {missing}")
    for source, named in sources:
        for name, work in named.items():
            for r in source.execute("SELECT book, chapter, verse, text FROM verses WHERE work_id=?", (work,)):
                at = (r[0], r[1], r[2])
                yield name, latin.get(at, at) if name == "DRC" else at, r[3] or ""


def learn(conn, versions: dict[str, str] = OPEN, modern: dict[str, str] = MODERN) -> dict[tuple[str, Ref], dict[str, str]]:
    """(dictionary word, verse) -> {version: its English word}"""
    english = versification.hebrew_in_english(conn)
    hebrew = defaultdict(list)
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id='macula-hebrew-wlc' AND word_id IS NOT NULL"):
        at = (r["book"], r["chapter"], r["verse"])
        hebrew[english.get(at, at)].append(r["word_id"])
    spread = Counter(w for words in hebrew.values() for w in set(words))
    numbered = {w: i + 1 for i, (w, n) in enumerate(spread.items()) if n <= COMMON_HEBREW}     # 0: owed to no Hebrew word
    stems: dict[str, int] = {}
    printed, verses = defaultdict(Counter), []
    for version, at, text in texts(conn, versions, modern):
        ours = [w for w in hebrew.get(at, ()) if w in numbered]
        theirs = []
        for word in re.findall("[a-z]+", re.sub("['’]s?", "", text.lower())):
            if word not in STOP and len(word) > 1:
                printed[stem(word)][word] += 1
                theirs.append(stems.setdefault(stem(word), len(stems)))
        if ours and theirs:
            verses.append((version, at, ours, theirs))
    # One row for each pairing of an English word with a Hebrew word of its verse.
    heb = np.concatenate([np.tile([*(numbered[w] for w in ours), 0], len(theirs)) for _, _, ours, theirs in verses]).astype(np.int64)
    eng = np.concatenate([np.repeat(theirs, len(ours) + 1) for _, _, ours, theirs in verses]).astype(np.int64)
    each = np.repeat(np.arange(sum(len(v[3]) for v in verses)), np.concatenate([[len(v[2]) + 1] * len(v[3]) for v in verses]))
    pairs, pair = np.unique(heb * len(stems) + eng, return_inverse=True)
    of = pairs // len(stems)
    chance = 1 / np.bincount(of)[of]
    for _ in range(ROUNDS):
        weight = chance[pair]
        weight /= np.bincount(each, weight)[each]
        count = np.bincount(pair, weight)
        chance = count / (np.bincount(of, count) + .5)[of]
    weight = chance[pair]
    weight /= np.bincount(each, weight)[each]
    name, found, at_row = [printed[s].most_common(1)[0][0] for s in stems], defaultdict(dict), 0
    for version, at, ours, theirs in verses:
        block = weight[at_row:at_row + len(theirs) * (len(ours) + 1)].reshape(len(theirs), -1)
        at_row += block.size
        for column, word in enumerate(ours):
            best = int(block[:, column].argmax())
            if block[best, column] >= SURE:
                found[word, at].setdefault(version, name[theirs[best]])
    return found


def votes(said: list[dict[str, str]]) -> list[tuple[str, float, int]]:
    """(English word, its votes, how many versions have it), the forms of one word together."""
    times, by = Counter(), defaultdict(set)
    cast = Counter()
    for verse in said:
        for version, word in verse.items():
            cast[word] += SHARE.get(version, 1)
            by[word].add(version)
    for word, n in cast.most_common():
        form = next((t for t in times if stem(t) == stem(word) or word_meanings.says(t, word)), word)
        times[form] += n
        by[form] |= by[word]
    return [(word, n, len(by[word])) for word, n in times.most_common()]


def share(meaning: str, found: list[tuple[str, float, int]], like: word_meanings.Likeness, close: float) -> float:
    """How much of what the versions say the meaning says too, in the same word or one near enough."""
    parts = [p.strip() for p in re.split("[,:]", meaning)]
    same = sum(n for word, n, _ in found if word_meanings.says(meaning, word) or any((like(p, word) or 0) >= close for p in parts))
    return same / (sum(n for _, n, _ in found) or 1)


def main() -> None:
    review = json.loads(word_meanings.OUT.read_text(encoding="utf-8"))
    said = defaultdict(list)
    for (word, _), versions in learn(query.connect()).items():
        said[word].append(versions)
        if word[-1].isalpha():
            said[re.match(r"[A-Z]\d+", word)[0]].append(versions)
    like, close, found = word_meanings.Likeness(), review["close"], {}
    for w in review["words"]:
        if votes_ := votes(said[w["id"]]):
            total = sum(n for _, n, _ in votes_)
            found[w["id"]] = {"said": [(word, round(n / total, 2), v) for word, n, v in votes_[:SHOWN] if n / total >= LEAST_SHARE]}
    # A number shared by two words is only as well supported as the worse of its parts.
    parts = {w["id"]: [(meaning.strip(), votes([v for i in ids for v in said[i]])) for meaning, ids in
                       zip(w["reading"]["meaning"].split(";"), w["reading"].get("ids", [[i] for i in w["ids"]]))]
             for w in review["words"] if "reading" in w and w["id"] in found}
    like.learn({p.strip() for of in parts.values() for meaning, _ in of for p in re.split("[,:]", meaning)}
               | {word for of in parts.values() for _, counted in of for word, _, _ in counted})
    for w in review["words"]:
        if w["id"] in parts:
            # The page drops the share once the wording it was counted for has changed.
            found[w["id"]] |= {"for": w["reading"]["meaning"], "agree": round(min(share(m, v, like, close) for m, v in parts[w["id"]]), 2)}
    OUT.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    print(f"{len(found)} words, as {len(OPEN) + len(MODERN)} versions take them")


if __name__ == "__main__":
    main()
