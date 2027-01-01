"""Audit the pop-up dictionary's Hebrew meanings and propose a better one, with its reason, where one is wrong,
incomplete or worded as no translation words it.

    uv run python word_meanings.py            # write the proposals -> out/word-review.json
    uv run python word_meanings.py H2131      # print the evidence for one word
    uv run python word_meanings.py --readings # put ../word-readings.toml beside the proposals, without the audit
    uv run python word_review.py              # judge them in the browser -> ../word-meanings.toml

Nothing here changes the site. export_popups.py applies what the author has accepted in word-meanings.toml, and a
word decided there is not proposed again unless the entry it was decided on has changed.

The witnesses, and what each is worth:

- words of one spelling   which dictionary word each use is (word_ids, settled between two taggings), so a number
                          two words share is counted word by word. This decides.
- the translations        the BSB, unfoldingWord's literal text and MACULA's glosses, by how many uses agree. They
                          follow one another, so together they are one witness.
- the UBS dictionary      its editors' sense for each verse.
- the Septuagint          the Greek chosen before Christ, by that Greek word's meaning in Abbott-Smith.
- the root                the meanings of words from the same root. A hint only: a word is defined by its use, and
                          words of one root part company.
- likeness of meaning     a local embedding model, to tell a synonym from another word. It ranks and it supports; it
                          never carries a proposal alone. Without the model the audit runs on the rest and says so.

A word used three or four times leaves too little to count, and an interlinear can tie a phrase's wording to the wrong
word of it. For those, word-readings.toml holds a meaning reasoned from every use in its verse, with what is inferred
said apart. It is shown beside the proposal for the author to take or leave.
"""
import argparse
import json
import re
import sqlite3
import tomllib
import urllib.error
import urllib.request
from array import array
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree

import export_popups as popups
import query

OUT = Path(__file__).parent / "out" / "word-review.json"
READINGS = Path(__file__).parent.parent / "word-readings.toml"
CACHE = Path(__file__).parent / "out" / "word-embeddings.db"

MODEL = "text-embedding-embeddinggemma-300m-qat"
MODEL_URL = "http://127.0.0.1:1234/v1/embeddings"
PREFIX = "task: sentence similarity | query: "

LEAST_USES = 3
AGREES = 0.05      # a meaning fewer of a word's uses than this are translated by is suspect
ANOTHER = 0.1      # another word of the same spelling is worth naming from this share of the uses
SHOWN = 6

Uses = list[tuple]


def content(text: str | None) -> set[str]:
    return set(re.findall("[a-z]+", re.sub(r"\(.*?\)", "", (text or "").lower()))) - popups.SAYS_NOTHING


def says(meaning: str, english: str) -> bool:
    return any(popups.same_english(IRREGULAR.get(a, a), IRREGULAR.get(b, b))
               for a in content(meaning) for b in content(english))


def share(meaning: str, phrases: Counter) -> float:
    total = sum(phrases.values())
    return sum(n for p, n in phrases.items() if says(meaning, p)) / total if total else 0.0


# ------------------------------------------------------------------------------------------------
# The witnesses

class Witnesses:
    def __init__(self, conn):
        self.conn = conn
        lexicon = next(popups.LEXICONS.glob("TBESH*.txt"))
        self.was = popups.read_lexicon(lexicon, "H")
        self.now = popups.read_lexicon(lexicon, "H", popups.strongs_headwords(conn), popups.translated_as(conn))
        self.now[popups.GOD]["g"] = "God"
        self.step = self._step_rows(lexicon)
        self.bdb = {r["word_id"]: r["gloss"] for r in conn.execute(
            "SELECT word_id, gloss FROM dictionary WHERE work_id='bdb' AND gloss IS NOT NULL")}
        self.greek = {r["word_id"]: r["gloss"] for r in conn.execute(
            "SELECT word_id, gloss FROM dictionary WHERE work_id='abbott-smith' AND gloss IS NOT NULL")}
        self.verbs = {r["word_id"] for r in conn.execute(
            "SELECT word_id FROM dictionary WHERE work_id='bdb' AND part_of_speech LIKE 'V%'")}
        self.known = {word for r in conn.execute(
            "SELECT gloss AS g FROM dictionary WHERE gloss IS NOT NULL UNION SELECT glosses FROM word_senses")
            for word in re.findall("[a-z]+", (r["g"] or "").lower())}
        self.actions = {word for r in conn.execute("SELECT glosses AS g FROM word_senses WHERE glosses IS NOT NULL")
                        for word in re.findall(r"\bto (\w+)", r["g"].lower())}
        self.uses = self._uses()
        self.literal = self._literal()
        self.senses = self._senses()
        self.family = self._families()

    @staticmethod
    def _step_rows(path: Path) -> dict[str, str]:
        rows: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 7 and re.fullmatch(r"H\d{4}[a-z]?", cols[0]) and not popups._NOT_THE_WORD.search(cols[1]):
                rows.setdefault(f"H{int(cols[0][1:5])}{cols[0][5:]}", popups.plain_gloss(cols[6]))
        return rows

    def _uses(self) -> dict[int, Uses]:
        """number -> [(word id, English, Septuagint word id, book, chapter, verse, MACULA gloss, Hebrew place)]. The tagged text
        is in Hebrew numbering and the BSB's in English, so a word's uses are paired by their order in the book."""
        tagged, english = defaultdict(list), defaultdict(list)
        for r in self.conn.execute(
                "SELECT w.word_id, w.lxx_word_id, w.book, w.chapter, w.verse, m.gloss FROM word_ids w JOIN morphology m USING"
                " (work_id, book, chapter, verse, word_position) WHERE w.work_id='macula-hebrew-wlc' AND w.word_id"
                " IS NOT NULL ORDER BY w.book, w.chapter, w.verse, w.word_position"):
            tagged[int(re.sub(r"\D", "", r["word_id"])), r["book"]].append(r)
        for r in self.conn.execute(
                "SELECT book, chapter, verse, strongs_id, english FROM interlinear_words WHERE work_id='berean-wlc'"
                " ORDER BY book, chapter, verse, word_position"):
            number = query.parse_strongs_id(r["strongs_id"])
            if number:
                english[number[0], r["book"]].append(r)
        out: dict[int, Uses] = defaultdict(list)
        for (number, book), words in tagged.items():
            lines = english.get((number, book), [])
            # Where the two texts divide a word differently the counts part, and order still pairs a book's uses
            # if they are all one word.
            paired = len(lines) == len(words) or len({w["word_id"] for w in words}) == 1
            for at, w in enumerate(words):
                line = lines[at] if paired and at < len(lines) else None
                out[number].append((w["word_id"], line and line["english"], w["lxx_word_id"], book,
                                    line and line["chapter"], line and line["verse"],
                                    (w["gloss"] or "").replace(".", " ").strip("[]"), (book, w["chapter"], w["verse"])))
        return out

    def _literal(self) -> dict[int, Counter]:
        found: dict[int, Counter] = defaultdict(Counter)
        for r in self.conn.execute("SELECT english, strong FROM word_alignment WHERE work_id='uw-ult'"):
            for number in re.findall(r"H(\d+)", r["strong"] or ""):
                found[int(number)][r["english"].lower()] += 1
        return found

    def _senses(self) -> dict[int, dict[str, set]]:
        """number -> {sense: the verses listed under it}. An entry covers every word of its spelling, so evidence()
        counts only the verses a word stands in."""
        found: dict[int, dict[str, set]] = defaultdict(lambda: defaultdict(set))
        for r in self.conn.execute(
                "SELECT s.numbers, s.glosses, u.book, u.chapter, u.verse FROM word_senses s JOIN sense_uses u"
                " USING (sense_id) WHERE s.work_id='ubs-hebrew' AND s.glosses IS NOT NULL"):
            for number in set(re.findall(r"H(\d+)", r["numbers"])):
                found[int(number)][r["glosses"]].add((r["book"], r["chapter"], r["verse"]))
        return found

    @staticmethod
    def _families() -> dict[str, list[tuple[str, str, str]]]:
        """word id -> the other words of its root, as (word id, Hebrew, meaning)."""
        ns = {"o": "http://openscriptures.github.com/morphhb/namespace"}
        entries, parent = {}, {}
        path = popups.LEXICONS.parents[1] / "hebrew-lexicon" / "LexicalIndex.xml"
        for entry in ElementTree.parse(path).getroot().iterfind(".//o:entry", ns):
            xref, etym = entry.find("o:xref", ns), entry.find("o:etym", ns)
            if xref is not None and xref.get("strong"):
                word_id = f"H{xref.get('strong')}{xref.get('aug') or ''}"
                entries[entry.get("id")] = (word_id, entry.findtext("o:w", "", ns), entry.findtext("o:def", "", ns))
                if etym is not None and etym.get("type") == "sub" and etym.text:
                    parent[entry.get("id")] = etym.text.strip()
        groups = defaultdict(list)
        for key, word in entries.items():
            groups[parent.get(key, key)].append(word)
        return {word[0]: [w for w in group if w[0] != word[0] and w[2]] for group in groups.values() for word in group}


# ------------------------------------------------------------------------------------------------
# Likeness of meaning

class Likeness:
    def __init__(self, prefix: str = PREFIX, model: str = MODEL):
        self.prefix = prefix      # what the model is told the text is for
        self.model = model
        self.db = sqlite3.connect(CACHE)
        self.db.execute("CREATE TABLE IF NOT EXISTS meanings (text TEXT PRIMARY KEY, model TEXT, vector BLOB)")
        self.cache = {text: array("f", vector) for text, vector in self.db.execute(
            "SELECT text, vector FROM meanings WHERE model=?", (model,))}
        self.available = True

    def learn(self, texts: set[str]) -> None:
        missing = sorted(t for t in texts if t and t not in self.cache)
        if len(missing) > 500:
            print(f"reading {len(missing)} meanings into the embedding model", flush=True)
        try:
            for i in range(0, len(missing), 64):
                part = missing[i:i + 64]
                request = urllib.request.Request(MODEL_URL, json.dumps(
                    {"model": self.model, "input": [self.prefix + t for t in part]}).encode(), {"Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=120) as reply:
                    for text, found in zip(part, json.load(reply)["data"]):
                        size = sum(x * x for x in found["embedding"]) ** 0.5
                        self.cache[text] = array("f", (x / size for x in found["embedding"]))
                with self.db:
                    self.db.executemany("INSERT OR REPLACE INTO meanings VALUES (?,?,?)",
                                        [(t, self.model, self.cache[t].tobytes()) for t in part])
        except (urllib.error.URLError, TimeoutError):
            self.available = False

    def __call__(self, a: str, b: str) -> float | None:
        x, y = self.cache.get(a), self.cache.get(b)
        return sum(p * q for p, q in zip(x, y)) if x and y else None


# ------------------------------------------------------------------------------------------------
# One word

IRREGULAR = {
    "ate": "eat", "became": "become", "began": "begin", "begun": "begin", "bent": "bend", "bore": "bear", "born": "bear",
    "borne": "bear", "bought": "buy", "bound": "bind", "broke": "break", "broken": "break", "brought": "bring",
    "built": "build", "burnt": "burn", "came": "come", "caught": "catch", "chose": "choose", "chosen": "choose", "dealt": "deal",
    "did": "do", "done": "do", "drew": "draw", "drawn": "draw", "drove": "drive", "driven": "drive", "dug": "dig", "fallen": "fall",
    "fed": "feed", "fell": "fall", "fled": "flee", "forgot": "forget", "forgotten": "forget", "fought": "fight", "found": "find",
    "gave": "give", "given": "give", "gone": "go", "grew": "grow", "grown": "grow", "heard": "hear", "held": "hold", "hid": "hide",
    "hidden": "hide", "hung": "hang", "kept": "keep", "knew": "know", "known": "know", "laid": "lay", "led": "lead", "left": "leave",
    "lent": "lend", "lost": "lose", "made": "make", "met": "meet", "paid": "pay", "ran": "run", "risen": "rise", "rose": "rise",
    "said": "say", "sang": "sing", "sat": "sit", "saw": "see", "seen": "see", "sent": "send", "shaken": "shake", "shook": "shake",
    "slain": "slay", "slept": "sleep", "slew": "slay", "slung": "sling", "sold": "sell", "sought": "seek", "sown": "sow",
    "spoke": "speak", "spoken": "speak", "stole": "steal", "stolen": "steal", "stood": "stand", "struck": "strike", "swept": "sweep",
    "swore": "swear", "sworn": "swear", "taken": "take", "taught": "teach", "threw": "throw", "thrown": "throw", "told": "tell",
    "took": "take", "tore": "tear", "torn": "tear", "went": "go", "wept": "weep", "woven": "weave", "written": "write", "wrote": "write",
    "children": "child", "feet": "foot", "men": "man", "oxen": "ox", "teeth": "tooth", "women": "woman",
}
# Words that join a rendering to its sentence and are no part of the meaning.
JOINING = {"or", "into", "like", "may", "can", "could", "would", "should", "must", "also", "so", "now", "when", "then", "than", "over",
           "upon", "o", "do", "did", "does", "am", "been", "being", "own", "per", "but", "if", "no", "let", "against", "among",
           "those", "these", "this", "there", "any", "some", "one", "very", "himself", "themselves", "yourself", "yourselves", "myself"}


PLURAL_ONLY = {"news", "goods", "clothes", "riches", "ashes", "spices", "bowels", "always", "perhaps", "thus"}
PLURAL = (("s", ""), ("ies", "y"), ("es", ""))
VERBAL = (("ied", "y"), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"))


def plain_form(word: str, known: set[str], verb: bool) -> str:
    """The form a dictionary lists: practiced -> practice, donkeys -> donkey, where the dictionaries have it."""
    if word in PLURAL_ONLY:
        return word
    if word in IRREGULAR and (verb or word in {"children", "feet", "men", "oxen", "teeth", "women"}):
        return IRREGULAR[word]
    tries = []
    for ending, instead in PLURAL + (VERBAL if verb else ()):
        if word.endswith(ending) and len(word) - len(ending) >= 2 and not word.endswith("ss"):
            stem = word[:-len(ending)]
            tries += [stem + instead] + ([stem[:-1]] if not instead and len(stem) > 3 and stem[-1] == stem[-2] else [])
    return next((t for t in tries if t in known), word)


def common(phrases: Counter, limit: int = SHOWN, known: set[str] = frozenset(), verb: bool = False) -> list[tuple[str, int]]:
    """The commonest renderings in dictionary form: "the cities", "of the city" -> city 2."""
    merged: Counter = Counter()
    for phrase, n in phrases.items():
        words = re.findall("[a-z'’-]+", phrase.lower())
        while words and (words[0] in JOINING or not content(words[0])):
            words.pop(0)
        while words and (words[-1] in JOINING or not content(words[-1])) and not (verb and words[-1] == "up" and len(words) > 1):
            words.pop()
        if not words or len(words) > 3:
            continue
        at = 0 if verb else -1
        words[at] = plain_form(words[at], known, verb)
        merged[" ".join(words)] += n
    return merged.most_common(limit)


def _names(uses: Uses) -> set[str]:
    """Words the BSB never prints without a capital: Shaphan, Migdol."""
    seen = Counter(x for u in uses if u[1] for x in set(re.findall("[A-Za-z]+", u[1])))
    return {x.lower() for x, n in seen.items() if x[0].isupper() and n > 1 and not seen[x.lower()]
            and x.lower() not in {"behold", "therefore", "surely"}}


def evidence(number: int, w: Witnesses) -> dict:
    uses = w.uses[number]
    words = Counter(u[0] for u in uses)
    by_word = []
    for word_id, n in words.most_common():
        own = [u for u in uses if u[0] == word_id]
        verses = {u[7] for u in own}
        by_word.append({
            "names": _names(own), "actions": w.actions,
            "id": word_id, "uses": n, "verb": word_id in w.verbs, "known": w.known,
            "step": w.step.get(word_id) or (w.step.get(f"H{number}") if len(words) == 1 else None),
            "bdb": w.bdb.get(word_id),
            "english": Counter(u[1].lower() for u in own if u[1]),
            "gloss": Counter(u[6].lower() for u in own if u[6]),
            "greek": Counter(w.greek[u[2]] for u in own if u[2] and w.greek.get(u[2])),
            "root": w.family.get(word_id, []),
            "senses": {g: listed & verses for g, listed in w.senses.get(number, {}).items() if listed & verses},
            "places": [(u[3], u[4], u[5], u[1]) for u in own if u[1] and u[4]],
        })
    return {"number": number, "uses": len(uses), "words": by_word, "literal": w.literal.get(number, Counter()),
            "senses": sum((Counter({g: len(v) for g, v in x["senses"].items()}) for x in by_word), Counter()).most_common()}


def candidates(word: dict) -> list[str]:
    """Wordings for one dictionary word: the two lexicons', then the commonest translation of it."""
    out = [m if m.startswith(("to ", "be ")) or not word["verb"] else f"to {m}"
           for m in (word["step"], word["bdb"]) if m]
    top = next((p for p, n in common(word["english"], SHOWN, word["known"], word["verb"])
                if n >= 2 and (not word["verb"] or p.split()[0] in word["actions"])), None)
    if top:
        out.append("to " * word["verb"] + " ".join(x.capitalize() if x in word["names"] else x for x in top.split()))
    return list(dict.fromkeys(m.strip() for m in out))


def support(meaning: str, word: dict, found: dict, like: Likeness, close: float) -> dict[str, float]:
    """How far each witness agrees with a meaning, from 0 to 1."""
    def near(phrase: str) -> bool:
        return says(meaning, phrase) or (like(meaning, phrase) or 0) >= close

    def agree(phrases: Counter) -> float:
        total = sum(phrases.values())
        return sum(n for p, n in phrases.items() if near(p)) / total if total else 0.0

    listed = set().union(*word["senses"].values())
    under = set().union(*(verses for g, verses in word["senses"].items() if near(g)))
    top = " ".join(p for p, _ in common(word["english"], 3, word["known"], word["verb"]))
    return {
        "translations": max(share(meaning, word["english"]), share(meaning, word["gloss"])),
        "senses": len(under) / len(listed) if listed else 0.0, "greek": agree(word["greek"]),
        "root": float(any(near(m) for _, _, m in word["root"])),
        "likeness": like(meaning, top) or 0.0,
    }


WEIGHTS = {"translations": 3.0, "senses": 1.5, "greek": 1.0, "root": 0.25, "likeness": 0.5}


def score(s: dict[str, float]) -> float:
    return sum(WEIGHTS[k] * v for k, v in s.items())


def best_wording(word: dict, found: dict, like: Likeness, close: float) -> tuple[str, dict]:
    ranked = [(m, support(m, word, found, like, close)) for m in candidates(word)]
    return max(ranked, key=lambda pair: score(pair[1]), default=("", {}))


def described(phrases: Counter, word: dict, limit: int = 3) -> str:
    return ", ".join(f"“{p}” ({n})" for p, n in common(phrases, limit, word["known"], word["verb"]))


def reason_for(kind: str, current: str, found: dict, parts: list[tuple[dict, str, dict]]) -> str:
    """The case in plain English, for the reader of the card as much as for the author."""
    out = []
    total = found["uses"]
    first, meaning, s = parts[0]
    if len(found["words"]) > 1:
        split = ", ".join(f"“{p[1]}” in {p[0]['uses']}" for p in parts)
        split = " and ".join(split.rsplit(", ", 1))
        out.append(f"More than one Hebrew word shares this spelling and number. Of {total} uses it is {split}.")
    it = "the first" if len(parts) > 1 else "it"
    if first["english"]:
        out.append(f"The BSB translates {it} {described(first['english'], first)}.")
    if s.get("senses", 0) >= 0.3:
        listed = len(set().union(*first["senses"].values()))
        out.append(f"The UBS dictionary puts {it} under this meaning in {round(s['senses'] * listed)} of the {listed} verses"
                   " it lists.")
    if s.get("greek", 0) >= 0.3 and described(first["greek"], first, 2):
        out.append(f"The Septuagint's Greek for {it} means {described(first['greek'], first, 2)}.")
    if s.get("root"):
        kin = next((k for k in first["root"] if says(meaning, k[2])), None)
        if kin:
            out.append(f"{it.capitalize()} shares a root with {kin[1]}, “{kin[2]}”.")
    if kind == "wording" and any(x["english"] for x in found["words"]):
        out.append(f"The BSB says “{current}”, the lexicon's wording, in fewer than 1 use in 20.")
    return " ".join(out)


def judge(number: int, w: Witnesses, like: Likeness, close: float) -> dict | None:
    found = evidence(number, w)
    current = w.now[number]["g"]
    if found["uses"] < LEAST_USES or not found["words"] or w.now[number]["p"] == "name" or not content(current) or "[" in current:
        return None
    changed = w.was[number]["g"] != current
    named = [x for x in found["words"] if x["uses"] >= ANOTHER * found["uses"]] or found["words"][:1]
    parts = [(x, *best_wording(x, found, like, close)) for x in named[:4]]
    parts = [p for p in parts if p[1]]
    if not parts:
        return None
    every = sum((x["english"] for x in found["words"]), Counter())
    agrees = max(share(current, every), share(current, sum((x["gloss"] for x in found["words"]), Counter())))
    first, meaning, s = parts[0]
    now = support(current, first, found, like, close)
    # Another word's meaning, where the entry is not what either lexicon gives the word most uses are.
    def belongs(word: dict) -> float:
        own = [m for m in (word["step"], word["bdb"]) if m]
        return max((1.0 if content(m) & content(current) else like(current, m) or 0.0 for m in own), default=0.0)

    nearest = max(found["words"], key=belongs)     # of equals, the commoner: they stand in that order
    another = (nearest is not first and belongs(nearest) > belongs(first) and not says(current, meaning)
               and (like(current, meaning) or 0) < close)
    missing = [p for p in parts[1:] if not says(p[1], meaning) and (like(p[1], meaning) or 0) < close]
    if another:
        kind = "wrong"
    elif [p for p in missing if not says(current, p[1]) and (like(current, p[1]) or 0) < close]:
        kind = "incomplete"
    elif (agrees < AGREES and score(s) > score(now) and not says(meaning, current)
          and w.now[number]["p"] in {"noun", "verb", "adjective", "adverb"}):
        kind = "wording"
    elif changed:
        kind = "corrected"
    elif agrees < AGREES:
        kind = "check"
    else:
        return None
    if agrees >= AGREES and kind != "wrong" or kind in ("corrected", "check"):
        parts[0] = (first, current, now)
        s = now
    keep = [p[:2] for p in ([parts[0], *missing] if kind in ("wrong", "incomplete") else parts[:1])]
    proposal = "; ".join(dict.fromkeys(m for _, m in keep))
    agreeing = [k for k in ("translations", "senses", "greek") if s.get(k, 0) >= 0.3]
    clear = first["uses"] >= 0.6 * found["uses"] or len(keep) > 1
    sure = "strong" if len(agreeing) >= 2 and clear else "likely" if agreeing and clear else "unsure"
    if kind == "wording" and sure == "unsure":
        kind = "check"
    places = [p for part in keep for p in part[0]["places"][:: max(1, len(part[0]["places"]) // 2)][:2]]
    return {
        "id": f"H{number}", "hebrew": w.now[number]["l"], "say": w.now[number]["t"], "part": w.now[number]["p"],
        "uses": found["uses"], "live": w.was[number]["g"], "current": current, "kind": kind, "proposal": proposal,
        "ids": [p["id"] for p, _ in keep], "sure": sure, "reason": reason_for(kind, current, found, [(p, m, s if i == 0 else {}) for i, (p, m) in enumerate(keep)]),
        "agree": {k: round(v, 2) for k, v in s.items()}, "agreeBefore": {k: round(v, 2) for k, v in now.items()},
        "words": [{"id": x["id"], "uses": x["uses"], "step": x["step"], "bdb": x["bdb"], "english": common(x["english"], SHOWN, w.known, x["verb"]),
                   "greek": common(x["greek"], 4), "root": x["root"][:5]} for x in found["words"][:4]],
        "literal": common(found["literal"], 5, w.known, first["verb"]), "senses": [s for s in found["senses"] if s[1]][:5],
        "places": places,
    }


# ------------------------------------------------------------------------------------------------

def closeness(w: Witnesses, like: Likeness, numbers: list[int]) -> float:
    """The likeness above which two wordings are taken to mean the same: higher than 99 in 100 pairs of a word's
    meaning with another word's translation. Measured on this dictionary, so a change of model re-sets it."""
    tops = {n: (common(evidence(n, w)["words"][0]["english"], 1, w.known) or [("", 0)])[0][0] for n in numbers}
    others = numbers[len(numbers) // 2:] + numbers[:len(numbers) // 2]
    pairs = [like(w.now[a]["g"], tops[b]) for a, b in zip(numbers, others)
             if tops[b] and not says(w.now[a]["g"], tops[b])]
    pairs = sorted(p for p in pairs if p is not None)
    return pairs[int(len(pairs) * 0.99)] if pairs else 2.0


def texts_of(number: int, w: Witnesses) -> set[str]:
    found = evidence(number, w)
    out = {w.now[number]["g"], *(g for g, n in found["senses"] if n)}
    for word in found["words"]:
        out |= {*candidates(word), *word["greek"], *(m for _, _, m in word["root"])}
        out |= {p for p, _ in common(word["english"], 1, w.known)} | {" ".join(p for p, _ in common(word["english"], 3, word["known"], word["verb"]))}
    return out


def with_readings(words: list[dict]) -> list[dict]:
    read = tomllib.loads(READINGS.read_text(encoding="utf-8"))
    return [{k: v for k, v in w.items() if k != "reading"} | ({"reading": read[w["id"]]} if w["id"] in read else {}) for w in words]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("word", nargs="?", help="one Strong's number, to print its evidence")
    parser.add_argument("--readings", action="store_true", help="only refresh the readings in out/word-review.json")
    args = parser.parse_args()
    if args.readings:
        data = json.loads(OUT.read_text(encoding="utf-8"))
        data["words"] = with_readings(data["words"])
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
        print(f"{sum('reading' in w for w in data['words'])} words have a reading beside the proposal")
        return
    w, like = Witnesses(query.connect()), Likeness()
    numbers = [n for n in sorted(w.now) if len(w.uses.get(n, ())) >= LEAST_USES and w.now[n]["p"] != "name"]
    like.learn(set().union(*(texts_of(n, w) for n in numbers)))
    close = closeness(w, like, numbers)
    if args.word:
        print(json.dumps(judge(int(re.sub(r"\D", "", args.word)), w, like, close), ensure_ascii=False, indent=1))
        return
    decided = popups.decisions()
    found = [j for n in numbers if (j := judge(n, w, like, close))]
    open_ = [j for j in found if decided.get(j["id"], {}).get("was") != j["current"]]
    order = {"wrong": 0, "incomplete": 1, "check": 2, "wording": 3, "corrected": 4}
    found.sort(key=lambda j: (order[j["kind"]], -j["uses"]))
    OUT.write_text(json.dumps({"checked": len(numbers), "likeness": like.available, "close": round(close, 3),
                               "words": with_readings(found)}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(numbers)} words checked, {len(open_)} to judge {dict(Counter(j['kind'] for j in open_))}, "
          f"{len(found) - len(open_)} already decided; same meaning from {close:.2f}"
          + ("" if like.available else "; the embedding model did not answer, so synonyms are not told apart"))


if __name__ == "__main__":
    main()
