"""What each word is about, and more English to find it by, from the United Bible Societies' two dictionaries.

    uv run python word_fields.py     # checks that every field has one subject, and says how many words each has

export_dictionary.py writes the result to assets/dictionary/ubs.json. It is CC BY-SA 4.0 and stays in that file alone, so
the rest of the dictionary keeps its own licence. Only the English words for a sense and the name of its field are taken.
The explanations are left behind: the one for God's Spirit calls Him a force.

The two dictionaries sort words into different fields, about 390 and 670 of them, so SUBJECTS is our own short list over both.
"""
import re
from collections import Counter, defaultdict
from functools import lru_cache

import export_popups as popups
import query

CREDIT = ("UBS Dictionary of Biblical Hebrew and UBS Dictionary of the Greek New Testament, © United Bible Societies, CC BY-SA 4.0. "
          "Adapted: some field names are reworded, and the fields are grouped under subjects of this site's own.")

# subject -> the Hebrew fields and the Greek ones it covers, by the start of their codes. The longest start wins.
SUBJECTS = {
    "God, angels and spirits": ("001001001 001001004 003001004 003001012 003001017001", "012"),
    "Worship, priests and prophets": ("001001003008 001001003010 001003001001005 001003001001009 001003002002 002001001011 002001001034 "
                                      "002001001069 002002002011 002003002003 002003002022 002003003009 002004001009009 002004001009010 "
                                      "002004001009012", "051 053"),
    "People and families": ("001001 003001016 003001017", "009 010 011 087"),
    "The body, life and death": ("001001005 001003001002 001003002013 002001001003 002001001004 002001001005 002001001007 002001001018 "
                                 "002001001022 002001001028 002001001048 002001001054 002001001058 002001001062 002002002003", "008 023 052"),
    "Feelings and attitudes": ("002001002 002004001001001 002004002001", "025"),
    "Right and wrong": ("002001001006 002001001032 002001002007 002001002008 002001002016 002001002027 002001003007 002001003012 "
                        "002001003017 002001003019 002003003014 002003003015 002003003016 002003003018", "041 066 072 073 088"),
    "Mind and understanding": ("002001002010 002001002029 002004 002004002", "026 027 028 029 030 031 032"),
    "Speaking and sound": ("002004001009", "033"),
    "Seeing, hearing and touch": ("002004001", "024"),
    "Animals": ("001001002 001003002011", "004 044"),
    "Plants and farming": ("001002008 001003001003002 002002001014", "003 043"),
    "Sky, land, water and weather": ("001002 001003002003", "001 014"),
    "Stone, metal and other materials": ("001002006002 001002006003 001002006008 001002006009 001002006010 001002006013 001002006014 001002006015 "
                                         "001002006016 001003001001008 001003002005", "002"),
    "Food and drink": ("001003001003 002001001016 002001001026 002001001027 002004001001002 002004001001003", "005"),
    "Clothing, tools and things made": ("001003 002003001006 002003001017 002003001019", "006 046 047 048 049"),
    "Buildings, towns and roads": ("001003002 002002001005", "007 045"),
    "Movement and place": ("002002001 003002005", "015 016 017 054 080 082 083 084 085"),
    "Time": ("002001001045 002001001076 002002002010 003002006", "067 068"),
    "Number, size and amount": ("002001001010 002001001020 002001001025 002001001030 002001001033 002001001036 002001001038 002001001040 "
                                "002001001041 002001001042 002001001043 002001001044 002001001049 002001001052 002001001057 002001001067 "
                                "002001001073", "059 060 061 063 078 081 086"),
    "What things are like": ("002001 002001001 002001003", "058 064 065 070 074 075 077 079"),
    "Power and rule": ("001001003005 001001003007 002001001066 002001001072 002003002007 002003002024", "036 037 076"),
    "War and violence": ("001001003002 001001003013 001003001001019 001003002004 002001001024 002002001019 002003001007 002003002006", "019 020 039 055"),
    "Help, safety and danger": ("002001002023 002003002004 002003002012 002003003019 002003003022", "021 022 035"),
    "Courts and punishment": ("001001003014 001003002008 002003002005 002003002008 002003002015 002004002006", "038 056"),
    "Owning, giving and trading": ("002001001047 002001001053 002003002010 002003002014 002003002019 002003002020", "057"),
    "Joining and parting": ("002003 002003001 002003002", "018 034 040 062"),
    "Being, doing and happening": ("002002002 002002003 002003003", "013 042 050"),
    "Names of people and places": ("003001", "093"),
    "Small words": ("003002", "069 071 089 090 091 092"),
}
# Names that say something else to most readers, or that set God among the gods.
REWORDED = {
    "Deities": "God, and the gods of the nations", "Supernatural Beings": "God, angels and spirits", "Names of Deities": "Names of God and of gods",
    "Names of Supernatural Beings": "Names of spirits", "Titles for Deities": "Titles for God and for gods", "Body Parts": "Parts of a person",
    "Cult Objects": "Objects used in worship", "Cultic Sites": "Places of worship", "Copulate": "Lie with", "Ingest": "Eat and drink", "Beings": "Living beings",
    "Non-Ingest": "Fast", "Chastise": "Punish and correct", "Litigate": "Go to law", "Utter": "Make a sound",
}
MAIN = 4      # a sense with a quarter of the commonest one's verses is one of the word's main senses


def label(name: str) -> str:
    if name in REWORDED:
        return REWORDED[name]
    name = re.sub(r" \[.*?\]", "", name).replace("Spacial", "Spatial")
    if name.startswith("Non-"):
        return f"{name[4:]}: the opposite"
    if len(name) > 60:      # a heading that goes on to list its words
        name = name.split(":")[0]
    words = name.split(" ")
    return " ".join([words[0], *(w if w in {"God", "Christ", "Jesus", "Jewish", "Christian"} else w[:1].lower() + w[1:] for w in words[1:])])


@lru_cache(maxsize=None)
def subject(language: str, code: str) -> int | None:
    """The place of its subject in SUBJECTS."""
    starts = [(len(start), i) for i, pair in enumerate(SUBJECTS.values()) for start in pair["HG".index(language)].split() if code.startswith(start)]
    return max(starts)[1] if starts else None


def senses(conn) -> dict[str, list[dict]]:
    """number -> its senses, the commonest first. UBS keeps words with the same letters in one entry under all their
    numbers, so there a sense goes to the numbers that stand in at least half of its verses. Words sharing a number are
    told apart in the same way, each under its own id as well (popups.apart)."""
    alone = {r["word_id"]: word for word, rows in popups.apart(conn).items() if not word[1:].isdigit() for r in rows}
    stands, verses = defaultdict(set), defaultdict(set)
    for r in conn.execute("SELECT DISTINCT word_id, book, chapter, verse FROM word_ids WHERE work_id = ? AND word_id IS NOT NULL", (popups.HEBREW,)):
        for word in {re.match(r"H\d+", r["word_id"])[0], alone.get(r["word_id"])} - {None}:
            stands[word].add((r["book"], r["chapter"], r["verse"]))
    sharing = defaultdict(list)
    for word in dict.fromkeys(alone.values()):
        sharing[word[:-1]].append(word)
    for r in conn.execute("SELECT DISTINCT strongs_id, book, chapter, verse FROM interlinear_words WHERE work_id = 'berean-greek'"):
        if parsed := query.parse_strongs_id(r["strongs_id"]):
            stands[f"G{parsed[0]}"].add((r["book"], r["chapter"], r["verse"]))
    for r in conn.execute("SELECT sense_id, book, chapter, verse FROM sense_uses"):
        verses[r["sense_id"]].add((r["book"], r["chapter"], r["verse"]))
    found = defaultdict(list)
    for r in conn.execute("SELECT sense_id, numbers, glosses, field, field_code FROM word_senses ORDER BY sense_id"):
        numbers, used = sorted(set(filter(None, r["numbers"].split("|")))), verses[r["sense_id"]]
        for number in numbers:
            here = len(used & stands[number])
            if len(numbers) == 1 or here * 2 >= len(used):
                # The codes of one block are the three headings themselves, and carry another list's names.
                code = r["field_code"] if r["field_code"] and (number[0] == "G" or len(r["field_code"]) > 3) else None
                sense = {"id": r["sense_id"], "english": r["glosses"], "field": r["field"], "code": code, "uses": here if len(numbers) > 1 else len(used)}
                found[number].append(sense)
                own = {word: len(used & stands[word]) for word in sharing[number]}
                for word in [w for w, n in own.items() if n and n * 2 >= here] or [max(own, key=own.get)] if own else []:
                    found[word].append(sense | {"uses": own[word]})
    for each in found.values():
        each.sort(key=lambda s: -s["uses"])
    return found


def export(conn, numbers: set[str]) -> dict:
    """`fields`: [code, name, subject]. `words`: number -> [[field or -1, English, 1 for a main sense]], one line a
    field, with a semicolon between its senses."""
    fields, places, words = [], {}, {}
    for number, each in senses(conn).items():
        if number not in numbers:
            continue
        lines: dict[int, list] = {}
        for sense in each:
            place = -1
            if sense["code"]:
                key = number[0] + sense["code"]
                if key not in places:
                    places[key] = len(fields)
                    fields.append([key, label(sense["field"]), subject(number[0], sense["code"])])
                place = places[key]
            named = place >= 0 and list(SUBJECTS)[fields[place][2]].startswith("Names")
            line = lines.setdefault(place, [place, [], 0])
            known = {word for said in line[1] for word in said.split(", ")}
            fresh = [] if named else [g for g in (sense["english"] or "").replace(" > ", " → ").split(", ") if g and g not in known]
            line[1] += [", ".join(fresh)] if fresh else []
            line[2] |= int(sense["uses"] * MAIN >= each[0]["uses"])
        words[number] = [[place, "; ".join(english), main] for place, english, main in lines.values()]
    return {"from": CREDIT, "subjects": list(SUBJECTS), "fields": fields, "words": words}


def main() -> int:
    conn = query.connect()
    data = export(conn, set(popups.by_meaning(conn)))
    lost = [f for f in data["fields"] if f[2] is None]
    count = Counter((n[0], data["fields"][f][2]) for n, lines in data["words"].items() for f in {line[0] for line in lines if line[0] >= 0})
    for i, name in enumerate(data["subjects"]):
        print(f"{name}: {count['H', i]} Hebrew, {count['G', i]} Greek")
    print(f"{len(data['words'])} words, {len(data['fields'])} fields", *[f"no subject: {f}" for f in lost], sep="\n")
    return bool(lost)


if __name__ == "__main__":
    raise SystemExit(main())
