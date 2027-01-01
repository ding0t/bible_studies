"""What the text itself shows about a word, worked out from the tagged Bible for the Dictionary page: every verse it
stands in, its verb forms, who does it and to what, the words beside it, the word that answers it in the next line of a
poem, the other words with the same English, and where the New Testament quotes it. export_dictionary.py writes them.

Counts are of the Hebrew and the critical Greek text. A place is an English one, [book, chapter, verse].
"""
import math
import re
from collections import Counter, defaultdict

import bible_refs
import export_popups as popups
import query
import versification

GREEK = "macula-greek-sblgnt"
CONTENT = {"noun", "verb", "adjective", "adverb", "name"}
THINGS = {"noun", "adj", "num"}      # what can do an action or have it done: a pronoun is followed to its noun
GOD = {"H3068", "H3069", "H3050", "H136a", "H136", "H430", "H433", "H410a", "H410", "G2316"}
# MACULA's letters are those of the Open Scriptures Hebrew Bible, one for each stem.
STEMS = {"q": "Qal", "N": "Niphal", "p": "Piel", "P": "Pual", "h": "Hiphil", "H": "Hophal", "t": "Hithpael", "o": "Polel",
         "O": "Polal", "r": "Hithpolel", "m": "Poel", "M": "Poal", "k": "Palel", "K": "Pulal", "Q": "Qal passive", "l": "Pilpel",
         "L": "Polpal", "f": "Hithpalpel", "D": "Nithpael", "j": "Pealal", "i": "Pilel", "u": "Hothpaal", "c": "Tiphil",
         "v": "Hishtaphel", "w": "Nithpalel", "y": "Nithpoel", "z": "Hithpoel"}
STEMS_ARAMAIC = {"q": "Peal", "Q": "Peil", "u": "Hithpeel", "p": "Pael", "P": "Ithpaal", "M": "Hithpaal", "a": "Aphel",
                 "h": "Haphel", "s": "Saphel", "e": "Shaphel", "H": "Hophal", "i": "Ithpeel", "t": "Hishtaphel", "v": "Ishtaphel",
                 "w": "Hithaphel", "o": "Polel", "z": "Ithpoel", "r": "Hithpolel", "f": "Hithpalpel", "b": "Hephal", "c": "Tiphel",
                 "m": "Poel", "l": "Palpel", "L": "Ithpalpel", "O": "Ithpolel", "G": "Ittaphal"}
VOICES = {"A": "Active", "M": "Middle", "P": "Passive", "E": "Middle or passive", "D": "Middle in form", "O": "Passive in form",
          "N": "Middle or passive in form"}
# In these the subject has the action done to it, so the "doer" the tagging names is not one.
DONE_TO = {"Pual", "Hophal", "Qal passive", "Polal", "Poal", "Pulal", "Polpal", "Hothpaal", "Peil", "Passive"}
UNSURE = DONE_TO | {"Niphal", "Hithpael", "Nithpael", "Middle", "Middle or passive"}     # sometimes the one, sometimes the other
# (noun, verb) the tagging makes doer and deed by mistake, and why.
NOT_ITS_DEED = {("H2617a", "H3034"): "Psalm 107:8: \"let them give thanks to the LORD for His loving devotion\""}
DULL = {"H3605"}          # "all" keeps company with everything
SHOWN = 8
LIFT = 3                   # how many times oftener than chance two words must meet
MEET = 3                   # and in how many verses at least
QUOTED_AT_ONCE = 3      # verses: a longer passage set against another would pair verses that do not answer
ATNAH = "\u0591"          # the accent that halves a verse
QUOTED = "('quotation-greek', 'quotation-crosslang', 'quotation-hebrew')"


def _verb_form(work: str, code: str, language: str) -> str | None:
    if code[:1] != "V":
        return None
    if work == GREEK:
        parts = code.split("-")
        return VOICES.get(parts[1][-2]) if len(parts) > 1 and len(parts[1]) > 2 else None
    return (STEMS_ARAMAIC if language == "Aramaic" else STEMS).get(code[1:2])


class Text:
    """One tagged Testament: its words in order, and what each is joined to."""

    def __init__(self, conn, work: str, entries: dict):
        self.work, self.entries = work, entries
        english = versification.hebrew_in_english(conn) if work == popups.HEBREW else {}
        self.poetry = poetic_chapters() if work == popups.HEBREW else set()
        self.node, self.words, self.verses = {}, [], defaultdict(list)
        half: dict[tuple, int] = {}
        for r in conn.execute(
                "SELECT m.book, m.chapter, m.verse, m.node_id, m.morph_code, m.word_class, m.frame, m.referent, m.surface_form,"
                " w.word_id, w.lxx_word_id FROM morphology m LEFT JOIN word_ids w USING (work_id, book, chapter, verse, word_position)"
                " WHERE m.work_id=? ORDER BY m.rowid", (work,)):
            own = (r["book"], r["chapter"], r["verse"])
            word = {"id": r["word_id"] if r["word_id"] in entries else None, "class": r["word_class"], "frame": r["frame"],
                    "own": own, "referent": r["referent"], "code": r["morph_code"] or "", "place": english.get(own, own), "half": half.get(own, 0),
                    "lxx": r["lxx_word_id"]}
            if ATNAH in (r["surface_form"] or ""):
                half[own] = 1
            if r["node_id"]:
                self.node[r["node_id"].lstrip("n")] = word
            if word["id"]:
                self.words.append(word)
                self.verses[own].append(word)
        self.whole = {own for own in half}      # verses that have two halves

    def named(self, node: str, hops: int = 4) -> str | None:
        """The noun a node is, or stands for."""
        word = self.node.get(node.lstrip("n"))
        if not word:
            return None
        if word["id"] and word["class"] in THINGS:
            return word["id"]
        ahead = re.split(r"[;\s]+", word["referent"] or "")[0]
        return self.named(ahead, hops - 1) if ahead and hops else None

    def deeds(self) -> dict[str, dict]:
        """verb -> who does it and what it is done to; noun -> what is done to it and what it does. Each a Counter."""
        found: dict[str, dict] = defaultdict(lambda: defaultdict(Counter))
        for word in self.words:
            if not word["frame"] or word["class"] != "verb":
                continue
            roles = defaultdict(set)
            for role, nodes in re.findall(r"(A[01]):([^A]+)", word["frame"]):
                roles[role] |= {self.named(n) for n in re.split(r"[;\s]+", nodes) if n} - {None}
            form = _verb_form(self.work, word["code"], self.entries[word["id"]]["language"])
            if form in DONE_TO:
                roles["A0"] = set()
            for doer in sorted(roles["A0"]):     # a set's own order changes each run, and with it the order of a tie
                found[word["id"]]["by"][doer] += 1
                if (doer, word["id"]) not in NOT_ITS_DEED:
                    found[doer]["does"][word["id"]] += 1
            if roles["A0"]:
                found[word["id"]]["named", form][bool(roles["A0"] & GOD)] += 1
            for thing in sorted(roles["A1"]):
                found[word["id"]]["to"][thing] += 1
                found[thing]["had"][word["id"]] += 1
        return found

    def company(self) -> tuple[dict[str, list], dict[str, list]]:
        """The content words that meet each word in a verse, and in the other half of a line of poetry, much oftener than
        chance would have it: [(word, verses, the first of them)]."""
        def paired(groups: list[tuple[tuple, set, set]]) -> dict[str, list]:
            seen, met = Counter(), defaultdict(list)
            for place, a, b in groups:
                seen.update(a | b)
                for x in a:
                    for y in b:
                        if x != y:
                            met[tuple(sorted((x, y)))].append(place)
            out = defaultdict(list)
            for (x, y), places in met.items():
                places = list(dict.fromkeys(places))
                chance = seen[x] * seen[y] / len(groups)
                if len(places) >= MEET and len(places) >= LIFT * chance:
                    sure = len(places) * math.log(len(places) / chance) - (len(places) - chance)
                    out[x].append((sure, y, places))
                    out[y].append((sure, x, places))
            return {x: [(y, len(p), p[0]) for _, y, p in sorted(found, key=lambda f: (-f[0], f[1]))[:SHOWN]] for x, found in out.items()}

        together, answered = [], []
        for own, words in self.verses.items():
            meant = [w for w in words if self.entries[w["id"]]["part_of_speech"] in CONTENT - {"name"} and w["id"] not in DULL]
            ids = {w["id"] for w in meant}
            together.append((words[0]["place"], ids, ids))
            if own in self.whole and words[0]["place"][:2] in self.poetry:
                first, second = ({w["id"] for w in meant if w["half"] == n} for n in (0, 1))
                # Only like answers like: a noun a noun, a verb a verb.
                for kind in ("noun", "verb", "adjective"):
                    of = [{i for i in ids if self.entries[i]["part_of_speech"] == kind} for ids in (first, second)]
                    answered.append((words[0]["place"], *of))
        return paired(together), paired(answered)


def poetic_chapters() -> set[tuple[str, int]]:
    """English chapters set mostly as lines of poetry in the BSB."""
    found = set()
    for path in (popups.REPO / "docs" / "content" / "assets" / "layout").glob("*.json"):
        for chapter, marks in popups.json.loads(path.read_text(encoding="utf-8"))["c"].items():
            kinds = Counter(mark[2][0] for mark in marks if mark[2] in {"p", "m", "q1", "q2"})
            if kinds["q"] > kinds["p"] + kinds["m"]:
                found.add((path.stem, int(chapter)))
    return found


def forms(text: Text) -> dict[tuple, list]:
    """(word, its own place) -> the stem (Hebrew) or voice (Greek) of each use of the verb there, in order."""
    found = defaultdict(list)
    for word in text.words:
        if word["class"] == "verb":
            found[word["id"], word["own"]].append(_verb_form(text.work, word["code"], text.entries[word["id"]]["language"]))
    return found


def quoted(conn, hebrew: Text, greek: Text) -> dict[str, list]:
    """word -> [(Old Testament place, New Testament place, the word that answers it there)], both ways: where the New
    Testament quotes a verse and has the very Greek the Septuagint puts for the Hebrew word."""
    old, new = defaultdict(set), defaultdict(set)
    for w in hebrew.words:
        if w["lxx"]:
            old[w["place"]].add((w["id"], w["lxx"]))
    for w in greek.words:
        new[w["place"]].add(w["id"])
    # "I desire mercy, not sacrifice" is too few words for scripture_links' rule, and stands in STEPBible's list of quotations.
    listed = conn.execute(
        "SELECT n.book, n.chapter, n.verse, n.end_verse, o.book, o.chapter, o.verse, o.end_verse FROM reference_lists n JOIN reference_lists o"
        " USING (list_id, entry) WHERE list_id='ot-quotations' AND n.role='quoting' AND o.role='quoted' AND n.chapter=n.end_chapter"
        " AND o.chapter=o.end_chapter AND n.end_verse - n.verse < ? AND o.end_verse - o.verse < ? ORDER BY entry", (QUOTED_AT_ONCE, QUOTED_AT_ONCE))
    found = defaultdict(list)
    links = list(conn.execute("SELECT from_book, from_chapter, from_verse, to_book, to_english_chapter, to_english_verse FROM"
                          f" scripture_links WHERE strong=1 AND link_type IN {QUOTED} ORDER BY longest_run DESC, alignment DESC, rowid"))
    links += [(a, b, v, c, d, w) for a, b, v1, v2, c, d, w1, w2 in listed for v in range(v1, v2 + 1) for w in range(w1, w2 + 1)]
    for r in links:
        there, here = (r[3], r[4], r[5]), (r[0], r[1], r[2])
        for h, g in sorted(old[there]):
            if g in new[here] and all(e[i]["part_of_speech"] in CONTENT for e, i in ((hebrew.entries, h), (greek.entries, g))):
                found[h].append((there, here, g))
                found[g].append((there, here, h))
    # Deuteronomy says some things three times. The New Testament's one saying is set beside the closest of them.
    for word, quotations in found.items():
        nearest = {}
        for q in quotations:
            nearest.setdefault((q[1], q[2]), q)
        found[word] = list(nearest.values())
    return {w: sorted(set(q), key=lambda q: (_order(q[1]), _order(q[0]), q[2])) for w, q in found.items()}


def _order(place: tuple) -> tuple:
    return (query._BOOK_ORDER[place[0]], *place[1:])


def weight_of_verses(conn) -> Counter:
    """How much the cross-references lean on each verse, whether they lead from it or to it."""
    found = Counter()
    for end in ("from_book, from_chapter, from_verse", "to_book, to_chapter, to_verse_start"):
        for r in conn.execute(f"SELECT {end}, sum(max(votes, 0)) FROM cross_references WHERE work_id='openbible-crossrefs' GROUP BY 1, 2, 3"):
            found[r[0], r[1], r[2]] += r[3]
    return found


# ------------------------------------------------------------------------------------------------
# What stands out

def first_look(uses: list[tuple], size: dict[str, int], brief, deeds: dict, together: list, answers: list, septuagint: list,
               quotations: list, greek: bool) -> list[str]:
    """The plainest things the counts say of a word, at most four, each a sentence that can be checked on the page."""
    lines = []
    total = len(uses)
    books = Counter(place[0] for place in uses)
    if total >= 10:
        book, n = books.most_common(1)[0]
        usual = size[book] / sum(size.values())
        if n == total:
            lines.append(f"All {n} of its uses are in {book_name(book)}.")
        elif n / total >= 0.25 and n / total >= 3 * usual:
            lines.append(f"{n} of its {total:,} uses are in {book_name(book)}.")
    for (_, form), who in sorted(((k, v) for k, v in deeds.items() if isinstance(k, tuple)), key=lambda pair: -sum(pair[1].values())):
        known = sum(who.values())
        if form not in UNSURE and known >= 8 and who[True] >= 0.75 * known:
            when = "" if greek or not form else f"In the {form}, "
            told = f"the one who does it is God in {who[True]} of the {known} places that name the doer."
            if who[True] == known:
                told = f"the one who does it is always God: {known} times, wherever the doer is named."
            lines.append(when + told if when else told[0].upper() + told[1:])
            break
    if together and (together[0][1] >= 10 or together[0][1] >= 0.2 * total):
        lines.append(f"Its closest companion is {brief(together[0][0])}: they share {together[0][1]} verses.")
    if answers and answers[0][1] >= 8 and (not together or answers[0][0] != together[0][0]):
        lines.append(f"In poetry the word that most often answers it in the next line is {brief(answers[0][0])}.")
    if not greek and septuagint and septuagint[0][1] >= 5 and septuagint[0][1] >= 0.5 * total:
        lines.append(f"The Septuagint nearly always puts it into Greek as {brief(septuagint[0][0])}."
                     if septuagint[0][1] >= 0.85 * total else f"The Septuagint’s usual Greek for it is {brief(septuagint[0][0])}.")
    if quotations and len(lines) < 4:
        there, here = quotations[0][0], quotations[0][1]
        lines.append(f"{book_name(here[0], 1)} {here[1]}:{here[2]} takes up {book_name(there[0], 1)} {there[1]}:{there[2]}, "
                     + (f"where it answers to the Hebrew {brief(quotations[0][2])}." if greek else "where this word stands."))
    return lines[:4]


def book_name(book: str, one_chapter: bool = False) -> str:
    return ("Psalm" if one_chapter else "Psalms") if book == "Ps" else bible_refs._NAMES[book]
