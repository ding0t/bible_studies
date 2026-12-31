"""Find what a word or a passage does in Hebrew or Greek that English cannot show, for the author to judge.

    uv run python word_imagery.py            # writes out/imagery-review.json, for word_review.py's imagery page
    uv run python word_imagery.py --known    # which well-known wordplays the search finds

Sound and look come from the lexicons, which say in passing that a word is made from a sound or named from a colour or
a shape. Wordplay comes from BDB's notes and from a search for unlike words with like consonants standing close
together. The search only suggests: Hebrew has few consonants, and many of its pairs are chance.
"""
import argparse
import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import export_popups as popups
import query
import versification
import word_meanings

OUT = Path(__file__).with_name("out") / "imagery-review.json"
LEXICONS = {"bdb": "BDB", "strongs-hebrew": "Strong's", "abbott-smith": "Abbott-Smith"}
MADE_FROM_SOUND = re.compile(r"onomat(?:op\w*|ip\w*)?\b|[Ff]ormed from the sound", re.I)
_NAMED = r"\((?P<said>(?:so called |named |perh(?:aps|\.) |prob(?:ably|\.) |appar\. )*(?:fr\.|from)\s?[^();]{0,45}?"
NAMED_FOR_SOUND = re.compile(_NAMED + r"\b(?:sound|cry|hiss|hissing|whizzing|tinkling|rustling|gurgling)\b[^();]{0,25})"
                             r"|\((?P<as>as (?:rattling|clanging|hissing|tinkling|whirring|buzzing|chirping))", re.I)
NAMED_FOR_LOOK = re.compile(_NAMED + r"(?:colou?r|redness|whiteness|stripes|\bshape\b|\bform\b|\bdun red\b)[^();]{0,45})"
                            r"|\((?P<as>as (?:round|white|red|curved|pointed|black|hairy)\b[^();]{0,25})", re.I)
# BDB's own account of a word: a mole "as digger", rust "as filth", children "as going with quick, tripping steps".
PICTURE = re.compile(r"\((?:(?:lit|prop|perh|prob)\.? |perhaps |so called )*(?P<said>as (?!in\b|if\b|above|below|also\b|an? impl)"
                     r"[^()\u0590-\u05ff]{3,60}|(?:fr\.|from) (?:the )?(?:idea|notion|sense) of [^()\u0590-\u05ff]{3,60})\)")
# The same brackets say where a form or a loan comes from, or which verse to compare.
NOT_A_PICTURE = re.compile(r"isms?\b|loan|pred\.|altern|transl|appos|\badj|father of|foregoing|kingdom|result of|\bvb|subst|adv\.|accus|"
                           r"usual|\bopp|LXX|Aram|Ezr|\d|^as [A-Z]\w*\b(?! )|‖|acc\.|\bAs\.|\bBab|well\b|\bobj|cogn|ct\.|city|place of dia")
PLAY = re.compile(r"paronomasia|word-?play|play (?:up)?on (?!a |the |stringed|cymb)", re.I)
# Where the note is about something else, and what.
NOT_THIS_WORD = {
    ("sound", "H2194"): "BDB says it of an Arabic cousin, a camel's roar",
    ("sound", "H785"): "BDB reports a guess about the root of another word",
    ("sound", "H20839"): "the word for writing names",
    ("look", "H5347"): "Strong's note is on the body and no picture in the word",
    ("look", "H1115"): "BDB is on the grammatical form",
    ("wordplay", "H7342"): "the play is in Sirach", ("wordplay", "H7346"): "the play is in Sirach",
    ("wordplay", "H3867"): "the same play as Levi's, which has it", ("wordplay", "H8034"): "BDB's note does not say what the play is",
    ("wordplay", "H4943"): "BDB suspects a copyist's slip",
    **{("picture", n): why for n, why in {
        "H5063": "BDB says where the word is used", "H5801": "a note on grammar", "H8460": "a note on related languages", "H8479": "a note on related languages",
        "H6922": "says whom it is used of", "H7819": "says where it is used", "H4753": "says what it was for", "H5158": "a note on the leaf",
        "H7067": "says how it is used of God", "H3950": "an example", "H1321": "an example", "H8449": "an example", "H6201": "a note on the action",
        "H5039": "a definition", "H4885": "a definition", "H5914": "a definition"}.items()},
    ("wordplay", "H2167"): "playing an instrument", ("wordplay", "H3658"): "playing an instrument",
    ("wordplay", "G832"): "playing an instrument", ("wordplay", "H5059"): "playing an instrument",
}
NEAR_WORDS = 14            # a play is heard only while the first word is still in the ear
SHOWN = {"wordplay": 70, "name": 80}
TOGETHER = 12              # a pair that meets oftener than this is an idiom
NAMING = {"H8034", "H7121", "H7121a", "H7121b"}     # "name" and "to call": a name being explained
CONTENT = {"noun", "verb", "adjective", "name"}
# Plays the commentaries agree on, to measure the search by: the words and where they meet.
KNOWN = {
    "almond / watching": ("H8247", "H8245", "Jer 1:12"), "summer fruit / end": ("H7019", "H7093", "Amos 8:2"),
    "justice / bloodshed": ("H4941", "H4939", "Isa 5:7"), "righteousness / cry": ("H6666", "H6818", "Isa 5:7"),
    "naked / crafty": ("H6174", "H6175", "Gen 3:1"), "man / ground": ("H120", "H127", "Gen 2:7"),
    "Babel / confuse": ("H894", "H1101", "Gen 11:9"), "Ekron / uprooted": ("H6138", "H6131", "Zeph 2:4"),
    "Isaac / laugh": ("H3327", "H6711", "Gen 21:6"), "Achzib / deceit": ("H392", "H391", "Mic 1:14"),
    "Gaza / forsaken": ("H5804", "H5800", "Zeph 2:4"), "flask / ruin": ("H1228", "H1238", "Jer 19:7"),
}
ALWAYS = [{a, b} for a, b, _ in KNOWN.values()]
# The lexicons only say that there is a play. What it is, with the words it is on and where, was drafted from each note
# and its verse, for the author to judge like the rest.
PLAYS = {
    "H85": (["H85", "H1995"], ["Gen 17:5"], "Abraham is explained by its sound: av hamon, “father of a multitude”."),
    "H389": (["H389", "H393"], ["Job 19:13"], "Akh zaru, “wholly estranged”, sounds like akhzar, “cruel”."),
    "H391": (["H391", "H392"], ["Mic 1:14"], "The houses of Akhziv will prove akhzav, “deceptive”."),
    "H539": (["H539"], ["Isa 7:9"], "“Believe” and “be established” are one verb here, aman: without the first there is no second."),
    "H639": (["H639"], ["Prov 30:33"], "Aph is “nose”, and appayim, the same word in the dual, is “anger”: wringing the one draws blood, and the other strife."),
    "H1537": (["H1537", "H1556"], ["Josh 5:9"], "Gilgal sounds like galal, “to roll”: there the LORD rolled away the reproach of Egypt."),
    "H2623": (["H2623", "H2624"], ["Job 39:13"], "Chasidah is “stork” and also “kindly”, so the verse may be asking whether the ostrich’s wing is a kind one."),
    "H2866": (["H7200", "H3372"], ["Job 6:21"], "Tiru, “you see”, and tirau, “you are afraid”, sound alike."),
    "H3034": (["H3034", "H3063"], ["Gen 49:8"], "Judah, Yehudah, is echoed in yodukha, “they shall praise you”."),
    "H3157": (["H3157", "H2232"], ["Hos 2:22", "Hos 2:23"], "Jezreel means “God sows”, and in the next verse the LORD sows her in the land."),
    "H3190": (["H3190", "H7451"], ["Mic 7:3"], "They do evil “well”: the verb is yatav, “to be good”, set against ra, “evil”."),
    "H3327": (["H3327", "H6711"], ["Gen 17:17", "Gen 17:19", "Gen 18:12", "Gen 21:6"], "Isaac, Yitschaq, means “he laughs”: Abraham laughed, Sarah laughed, and at his birth she said God had made her laugh."),
    "H3423": (["H3423"], ["Jer 49:1", "Jer 49:2"], "Yarash is both “inherit” and “dispossess”: Israel, who seems to have no heir, will dispossess those who dispossessed him."),
    "H3878": (["H3878", "H3867"], ["Gen 29:34", "Num 18:2"], "Levi sounds like lavah, “to join”: Leah hopes her husband will be joined to her, and the Levites are joined to Aaron."),
    "H4263": (["H4263", "H4261"], ["Ezek 24:21"], "Machmad, “desire”, and machmal, “compassion”, sound alike."),
    "H4484": (["H4484", "H4483"], ["Dan 5:26"], "Mene is explained by menah, “numbered”: God has numbered the days of the kingdom."),
    "H4487": (["H4487", "H4507"], ["Isa 65:11", "Isa 65:12"], "They pour out wine to Meni, “Destiny”, and the LORD answers with manah: He will destine them for the sword."),
    "H4853b": (["H4853"], ["Jer 23:33"], "Massa is both “oracle” and “burden”. BDB follows the reading in which those who ask for the LORD’s massa are told that they are the massa."),
    "H5112": (["H5112", "H4997"], ["Ps 56:8"], "Nodi, “my wandering”, and nodekha, “Your bottle”, sound alike."),
    "H5375": (["H5375"], ["Gen 40:13", "Gen 40:19"], "To “lift up the head” restores the cupbearer. For the baker the same words are his death."),
    "H5391a": (["H5391"], ["Hab 2:7"], "Nashakh is “to bite” and also “to charge interest”: the creditors who rise up are biters."),
    "H5647": (["H5647"], ["Isa 43:23", "Isa 43:24"], "One verb, avad, “to serve”, turns round: the LORD did not burden Israel with offerings, and they have burdened Him with sins."),
    "H5892b": (["H5892", "H5895"], ["Judg 10:4"], "Ayarim is both “donkeys” and “towns” here. BDB wonders whether the second is a copyist’s slip."),
    "H6131a": (["H6131", "H6138"], ["Zeph 2:4"], "Eqron teaqer: Ekron will be uprooted, and the verb sounds like the name."),
    "H6419": (["H6419"], ["1Sam 2:25"], "To mediate and to pray are one verb, palal: God may mediate between men, and who will pray for one who sins against the LORD?"),
    "H6974": (["H6974", "H7093"], ["Ezek 7:6"], "Qets, “the end”, and heqits, “has awakened”, sound alike."),
    "H7723": (["H7723"], ["Job 15:31"], "Shav is both “falsehood” and “emptiness”: trust in the one is paid with the other."),
    "H7926": (["H7926", "H7927"], ["Gen 48:22"], "Shekhem is “shoulder”, here a portion of land, and also the name of the city Shechem."),
    "G2699": (["G2699", "G4061"], ["Phil 3:2", "Phil 3:3"], "Paul calls the false circumcision katatomē, “mutilation”, against peritomē, “circumcision”, in the next verse."),
}
# Drafted for the author like the plays: word -> (line, verses).
PICTURES = {
    "H5299a": ("The sieve is named for the motion of sifting: its root is nuph, “to move to and fro”. In Isaiah 30:28 the verb"
               " and the noun stand together, to sift the nations in a sieve.", ["Isa 30:28"]),
}
ENDINGS = str.maketrans("ךםןףץ", "כמנפצ")


def skeleton(headword: str) -> str:
    """The consonants a hearer catches: no vowel letters inside the word, and no silent ending."""
    letters = re.sub("[^א-ת]", "", unicodedata.normalize("NFD", headword)).translate(ENDINGS)
    letters = letters[:1] + re.sub("[וי]", "", letters[1:])
    return letters[:-1] if len(letters) > 2 and letters[-1] in "הא" else letters


def shared(a: str, b: str) -> int:
    """The longest run of consonants the two have in the same order, gaps allowed."""
    row = [0] * (len(b) + 1)
    for x in a:
        last = 0
        for i, y in enumerate(b, 1):
            last, row[i] = row[i], last + 1 if x == y else max(row[i], row[i - 1])
    return row[-1]


def snippet(text: str, at: re.Match, before: int = 70, after: int = 110) -> str:
    start, end = max(0, at.start() - before), at.end() + after
    return ("…" if start else "") + re.sub(r"\s+", " ", text[start:end]).strip() + ("…" if end < len(text) else "")


def sureness(source: str, near: str) -> str:
    # "rd." is a reading BDB puts in the text's place.
    if "?" in near or re.search(r"\bperh|\bposs|doubtful|dub\.|txt\. err|\(rd\.", near):
        return "doubtful"
    return "probable" if source == "strongs-hebrew" or re.search(r"\bprob|\bappar", near) else "certain"


def pictured(entries: dict[str, sqlite3.Row], word: str, said: str) -> str:
    """'Mole, “as digger”. Its root is chaphar, “to dig”.'"""
    e = entries[word]
    said = re.split(r"[;,?] (?:cf|v|so|poet|Syr|NH|only)\b| v\. ", re.sub(r"^(?:fr\.|from)", "from", said))[0].strip(" ?,;")
    root = entries.get(e["root"])
    tail = f" Its root is {root['transliteration'].replace('.', '')}, “{e['root_meaning']}”." if root else ""
    meaning = e["meaning"].split(";")[0]
    return f"{meaning[0].upper()}{meaning[1:]}, “{said}”.{tail}"


def standing_in(conn, number: str, places: list[str]) -> str | None:
    """Which of a number's words those English verses have."""
    english = versification.hebrew_in_english(conn)
    wanted = {(b, int(c), int(v)) for b, c, v in (re.split("[ :]", p) for p in places)}
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id IN ('macula-hebrew-wlc',"
                          " 'macula-greek-sblgnt') AND (word_id=? OR word_id GLOB ?)", (number, number + "[a-z]")):
        at = (r["book"], r["chapter"], r["verse"])
        if english.get(at, at) in wanted:
            return r["word_id"]
    return None


def from_lexicons(conn, entries: dict[str, sqlite3.Row]) -> list[dict]:
    found: dict[tuple[str, str], dict] = {}
    english = versification.hebrew_in_english(conn)
    by_number = defaultdict(list)
    for e in entries.values():
        by_number[e["number"]].append(e["word_id"])
    for r in conn.execute("SELECT * FROM dictionary WHERE work_id IN ('bdb', 'strongs-hebrew', 'abbott-smith')"
                          " AND entry IS NOT NULL ORDER BY work_id"):
        numbered = re.match(r"[HG]\d+", r["word_id"])
        if not numbered:
            continue
        number = numbered[0]
        # Strong's gives one article to a number, so it is the word's own only where the number has one word.
        word = r["word_id"] if r["word_id"] in entries else by_number[number][0] if len(by_number[number]) == 1 else None
        if not word:
            continue
        text = r["entry"].split("\n")[0] if r["work_id"] == "bdb" else r["entry"]
        for kind, pattern in (("sound", MADE_FROM_SOUND), ("sound", NAMED_FOR_SOUND), ("look", NAMED_FOR_LOOK),
                              ("picture", PICTURE), ("wordplay", PLAY)):
            body = r["entry"] if kind == "wordplay" else text
            at = pattern.search(body)
            if kind == "picture" and (r["work_id"] != "bdb" or entries[word]["part_of_speech"] == "name"
                                      or (at and NOT_A_PICTURE.search(at["said"]))):
                continue
            if not at or (kind, number) in NOT_THIS_WORD or (kind, word) in found:
                continue
            near = body[max(0, at.start() - 30):at.end()] + body[at.end():at.end() + 35].split(")")[0]
            picture = at.groupdict().get("said")
            said = at.groupdict().get("said") or at.groupdict().get("as")
            said = said and re.sub(r"^(?:so called |named |perh(?:aps|\.) |prob(?:ably|\.) |appar\. )*(?:fr\.|from|as)\s?"
                                   r"(?:its |the |their )?(?:general )?", "", said)
            said = said and re.split(r"\n|, cf|,? acc\.|, or because", said)[0].replace("emptyIng", "emptying").replace(" or as ", " or ").strip(" ,?.")
            said = said and re.sub(r"\bcolor\b", "colour", said)
            note = {"sound": "The word mirrors the sound it describes (onomatopoeia)." if pattern is MADE_FROM_SOUND
                    else f"Named for its sound: {said}.", "look": f"Named for how it looks: {said}.", "picture": "",
                    "wordplay": "There is a wordplay on this word here."}[kind]
            places = None
            if kind == "picture":
                note, places = PICTURES.get(word) or (pictured(entries, word, picture), None)
            if kind == "wordplay":
                refs = [(m.start(), m[0]) for m in re.finditer(r"[1-3]?[A-Z][a-z]+ \d+:\d+", body)]
                if refs:
                    book, chapter, verse = re.split("[ :]", min(refs, key=lambda m: abs(m[0] - at.start()))[1])
                    own = (book, int(chapter), int(verse))
                    places = ["{} {}:{}".format(*(english.get(own, own) if number[0] == "H" else own))]
            words = [word]
            if kind == "wordplay" and word in PLAYS:
                numbers, places, note = PLAYS[word]
                words = [standing_in(conn, n, places) or (word if n == number else by_number[n][0]) for n in numbers]
            found[kind, word] = {
                "kind": kind, "words": words, "places": places, "note": note, "who": LEXICONS[r["work_id"]],
                "certainty": sureness(r["work_id"], near), "evidence": snippet(body, at)}
    # A picture the author has named comes first.
    # BDB prints one note under a verb and again under each word made from it: the commonest of them keeps it.
    once: dict[tuple, dict] = {}
    for mark in sorted(found.values(), key=lambda m: (m["words"][0] not in PICTURES, -entries[m["words"][0]]["uses"])):
        once.setdefault((mark["kind"], mark["evidence"].strip("…")[-60:]), mark)
    return list(once.values())


def from_verses(conn, entries: dict[str, sqlite3.Row], like) -> list[dict]:
    english = versification.hebrew_in_english(conn)
    family = {w: {k[0] for k in kin} for w, kin in word_meanings.Witnesses._families().items()}
    bones = {w: skeleton(e["headword"]) for w, e in entries.items() if w[0] == "H" and e["part_of_speech"] in CONTENT}
    # Strong's says which word each comes from. A verb beside its own noun is Hebrew's habit, and seldom a play.
    source = {r["word_id"]: set(re.findall(r"(?<!compare )\b\d{1,4}\b", r["entry"].split(";")[0]))
              for r in conn.execute("SELECT word_id, entry FROM dictionary WHERE work_id='strongs-hebrew'")}

    def related(a: str, b: str) -> bool:
        a, b = entries[a]["number"], entries[b]["number"]
        one, two = source.get(a, set()), source.get(b, set())
        return a[1:] in two or b[1:] in one or bool(one & two)

    names = {w for w in bones if entries[w]["part_of_speech"] == "name"}
    text = defaultdict(list)
    for r in conn.execute("SELECT word_id, book, chapter, verse FROM word_ids WHERE work_id='macula-hebrew-wlc' AND"
                          " word_id IS NOT NULL ORDER BY book, chapter, verse, word_position"):
        text[r["book"]].append((r["word_id"], (r["book"], r["chapter"], r["verse"])))
    naming = {at for words in text.values() for w, at in words if w in NAMING}
    best: dict[tuple[str, str], tuple[float, int, list]] = {}
    met: Counter = Counter()
    for words in text.values():
        for i, (a, at_a) in enumerate(words):
            if a not in bones or len(bones[a]) < 2:
                continue
            for gap, (b, at_b) in enumerate(words[i + 1:i + 1 + NEAR_WORDS], 1):
                if b not in bones or b == a or len(bones[b]) < 2 or entries[a]["number"] == entries[b]["number"]:
                    continue
                x, y = bones[a], bones[b]
                same, longest = shared(x, y), max(len(x), len(y))
                called = len({a, b} & names) == 1 and (at_a in naming or at_b in naming)
                if not (x == y or (called and same == min(len(x), len(y)) and same >= 2) or (longest >= 3 and same == longest - 1 and same >= 2 and x[0] == y[0])):
                    continue
                pair = tuple(sorted((a, b)))
                met[pair] += 1
                # The rarer the two words, the less likely they met by chance.
                rare = 0.5 * sum(-math.log(entries[w]["uses"] / 300000) for w in pair)
                score = rare + (9 if x == y else 0) + 2 * same - gap / 2 + (4 if same >= 3 else 0) + (8 if called else 0)
                if pair not in best or score > best[pair][0]:
                    best[pair] = (score, gap, [at_a, at_b])
    out = []
    for (a, b), (score, gap, places) in best.items():
        # Words that keep company everywhere are an idiom or one family (sacrifice a sacrifice).
        if met[a, b] > TOGETHER:
            continue
        kin = b in family.get(a, ()) or a in family.get(b, ())
        plain = not {a, b} & names
        if plain and related(a, b) and {entries[w]["number"] for w in (a, b)} not in ALWAYS:
            continue
        if kin and (word_meanings.says(entries[a]["meaning"], entries[b]["meaning"])
                    or (like(entries[a]["meaning"], entries[b]["meaning"]) or 0) > 0.6):
            continue
        if "name" in {entries[a]["part_of_speech"]} & {entries[b]["part_of_speech"]}:
            continue
        name = "name" in (entries[a]["part_of_speech"], entries[b]["part_of_speech"])
        said = [f"{entries[w]['transliteration'].replace('.', '')} “{entries[w]['meaning'].split(';')[0]}”" for w in (a, b)]
        where = list(dict.fromkeys("{} {}:{}".format(*english.get(p, p)) for p in places))
        out.append({"kind": "name" if name else "wordplay", "words": [a, b], "places": where, "score": round(score, 1),
                    "note": f"{said[0][0].upper() + said[0][1:]} and {said[1]} sound alike.", "who": "the search",
                    "certainty": "doubtful", "evidence": f"{gap} words apart; the two meet {met[a, b]} time"
                    + ("s" if met[a, b] > 1 else "") + (". One root" if kin else "")})
    return sorted(out, key=lambda m: -m["score"])


def key(mark: dict) -> str:
    place = "-" + re.sub(r"[ :]", "-", mark["places"][0]) if mark["places"] and len(mark["words"]) > 1 else ""
    return "-".join([mark["kind"], *mark["words"]]) + place


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--known", action="store_true")
    args = parser.parse_args()
    conn = query.connect()
    entries = {r["word_id"]: r for r in conn.execute("SELECT * FROM entries")}
    like = word_meanings.Likeness()
    pairs = from_verses(conn, entries, like)
    if args.known:
        for title, (a, b, place) in KNOWN.items():
            own = next((m["kind"] for m in pairs if {re.sub("[a-z]$", "", w) for w in m["words"]} == {a, b}), None)
            among = [m for m in pairs if m["kind"] == own]
            rank = next((i for i, m in enumerate(among, 1) if {re.sub("[a-z]$", "", w) for w in m["words"]} == {a, b}), None)
            print(f"{title}: " + (f"{own} {rank} of {len(among)}, {among[rank - 1]['places']}" if rank else "not found"))
        return
    pairs.sort(key=lambda m: {entries[w]["number"] for w in m["words"]} not in ALWAYS)     # these are always put up
    noted = from_lexicons(conn, entries)
    held = [set(m["words"]) for m in noted if len(m["words"]) > 1]
    pairs = [p for p in pairs if set(p["words"]) not in held]
    marks = noted + [m for kind in ("wordplay", "name") for m in
                                            [p for p in pairs if p["kind"] == kind][:SHOWN[kind]]]
    for m in marks:
        m["id"] = key(m)
        m["entries"] = [{k: entries[w][k] for k in ("word_id", "headword", "transliteration", "meaning", "uses")} for w in m["words"]]
        m["text"] = []
        for place in m["places"] or []:
            book, verse = place.split(" ")
            r = conn.execute("SELECT text FROM verses WHERE work_id=? AND book=? AND chapter=? AND verse=?",
                             (query.DEFAULT_TRANSLATION_WORK_ID, book, *verse.split(":"))).fetchone()
            if r:
                m["text"].append([place, r["text"]])
    OUT.write_text(json.dumps({"marks": marks}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(marks)} to judge: {dict(Counter((m['kind'], m['who']) for m in marks))}")


if __name__ == "__main__":
    main()
