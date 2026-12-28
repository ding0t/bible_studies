"""Finding an exact wording in verses or notes, for query.lookup_search and
study_notes_query.lookup_search.

Case, punctuation, curly quotes, accents, breathings and Hebrew vowel points are ignored, and only
whole words match, so "the son" does not find "the sons". A trailing * matches a word's beginning:
"reign*" finds reigned and reigning. A Hebrew word is matched with its prefixes, as it is written:
יהוה does not find ליהוה, so count a Hebrew word with a concordance and use this for a wording.
"""
import re
import unicodedata

_WORD = re.compile(r"\w+(?:'\w+)*")


# Written inside a Hebrew word by some editions: morphhb-wlc divides prefixes with a slash
# (בְּ/רֵאשִׁית), the scrolls with a geresh, and an editor's marks fall mid-word too. Left in, they split
# the word, and "in the beginning" was found nowhere in Genesis 1:1.
_INSIDE_HEBREW = re.compile(r"(?<=[א-ת])[/׳\[\]#?]+(?=[א-ת])")
# Hebrew accents, meteg and the accent-like points: how a word is chanted, where vowels say which it is.
_HEBREW_ACCENTS = re.compile("[\u0591-\u05af\u05bd]")


def letters(text: str) -> str:
    """The text without accents, breathings, vowel points or invisible joiners, in one case."""
    return "".join(c for c in unicodedata.normalize("NFD", text or "")
                   if unicodedata.category(c) not in ("Mn", "Cf")).casefold()


def spelling(word: str) -> str:
    """A word with its vowels but no Hebrew accents, and its marks in one order: sources store the
    points of שָׁלוֹם in different orders, and TWOT writes an accent in חֶ֫סֶד."""
    return _HEBREW_ACCENTS.sub("", unicodedata.normalize("NFD", word or "")).casefold()


def words(text: str) -> str:
    """The text as plain words with a space either side of each: ' in the beginning '."""
    text = letters((text or "").replace("’", "'").replace("ʼ", "'"))
    text = _INSIDE_HEBREW.sub("", text)
    return f" {' '.join(_WORD.findall(text))} "


class Phrase:
    def __init__(self, phrase: str):
        parts = [(words(part).strip(), part.endswith("*")) for part in (phrase or "").split()]
        parts = [(word, prefix) for word, prefix in parts if word]
        if not parts:
            raise ValueError("give a phrase to search for")
        body = " ".join(re.escape(word) + (r"[\w']*" if prefix else "") for word, prefix in parts)
        self._pattern = re.compile(rf"(?<= ){body}(?= )")
        plain = [run for run in re.findall(r"[a-z]+", " ".join(w for w, _ in parts))]
        ascii_only = all(w.isascii() for w, _ in parts)
        # A SQL prefilter, so only likely rows are read as words. English only: SQLite's LIKE does
        # not ignore accents or points.
        self.like = f"%{max(plain, key=len)}%" if plain and ascii_only else "%"

    def count(self, text: str) -> int:
        return len(self._pattern.findall(words(text)))


def summarise(phrase: str, work_id: str, matches: list[dict], limit: int, order) -> dict:
    """The answer both searches give: totals first, then up to `limit` matching rows."""
    matches.sort(key=lambda m: (order(m["book"]), m["chapter"], m.get("verse", m.get("verse_start", 0))))
    by_book: dict[str, int] = {}
    for match in matches:
        by_book[match["book"]] = by_book.get(match["book"], 0) + match["count"]
    result = {"phrase": phrase, "work_id": work_id, "occurrences": sum(by_book.values()),
              "found_in": len(matches), "by_book": by_book, "matches": matches[:limit]}
    if len(matches) > limit:
        result["truncated"] = f"showing {limit} of {len(matches)}; raise limit or name a book"
    return result
