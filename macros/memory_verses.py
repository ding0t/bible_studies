"""Printable memory verse cards, as the macro `{{ memory_verses() }}`.

`{{ memory_verses() }}` renders every verse in docs/data/memory-verses.json;
`{{ memory_verses("foundations") }}` renders one set. The JSON is written by
references/build/export_memory_verses.py from docs/data/memory-verses.toml.

Each deck is a run of A4 sheets of eight 95 x 67.5 mm cards, in two layouts the reader picks
between on the page (CSS only, no script):

- cards       one-sided. Each card carries everything: the original words with transliteration
              and gloss beneath each, then the English.
- flashcards  double-sided. Each sheet of fronts (reference, theme, a first-letter cue) is followed
              by its sheet of backs (everything else), columns swapped so that flipping on the long
              edge puts each back behind its front.

Sizes in the stylesheet are in sheet-relative units, so the on-screen sheet is an exact scale
model of the printed one. Empty places on the last sheet become blank ruled cards to write a
verse of your own on. A passage too long for one card (Ephesians 3:16-19) takes four places, a
190 x 135 mm half sheet, so it still cuts on the same lines.
"""

from __future__ import annotations

import re
from html import escape

from macros._data import data_json, log

_CARDS_PER_SHEET = 8
# Past this length (_length) a dense2 card overflows; the verse takes a 2 x 2 large card instead.
_LARGE = 48
# Days after learning a verse to say it again -- widening gaps, the spacing that fixes a memory.
_REVIEW_DAYS = (1, 2, 4, 7, 14, 30)
_FONTS = ("https://fonts.googleapis.com/css2?family=Noto+Serif+Hebrew:wght@400;600"
          "&family=Noto+Serif:ital,wght@0,400;0,600;1,400&display=swap")
# Cut lines on the sheet, in mm: two columns and four rows of 95 x 67.5 mm, inside a 10 mm margin
# with 17 mm at the foot for the attribution line. Must match .mv-grid in memory-verses.css.
_CUTS_X = (10, 105, 200)
_CUTS_Y = (10, 77.5, 145, 212.5, 280)

_data: dict = {"verses": [], "sources": {}, "reading": ""}


def _notice() -> str:
    reading = _data["reading"]
    licence = _data["sources"].get(reading, "").split(", ")[-1]
    return (f"ESV® © 2001 Crossway, used by permission · {reading} {licence} · "
            "TAHOT/TAGNT STEPBible.org CC BY")


def memory_verses(wanted: str | None = None) -> str:
    _data.update({"verses": [], "sources": {}, "reading": ""})
    _data.update(data_json("memory-verses.json", "references/build/export_memory_verses.py"))
    verses = [v for v in _data["verses"] if not wanted or v["set"] == wanted]
    if not verses:
        log.warning("memory_verses: a page asks for set %r, which has no verses", wanted)
    # The deck's radio buttons are named from this, so two decks on one page need two names.
    return render_deck(verses, f"mv-{wanted}" if wanted else "mv1")


def first_letters(text: str) -> str:
    """'In the beginning, God created' -> 'I t b, G c': the cue to recite from."""
    return re.sub(r"([A-Za-z])[A-Za-z’'-]*", r"\1", text)


def render_deck(verses: list[dict], deck_id: str) -> str:
    sheets = _paginate(verses)
    cards = "".join(_sheet("", [_full(v, n) for n, v in _numbered(sheets, i)], i, len(sheets))
                    for i in range(len(sheets)))
    flash = "".join(
        _sheet("mv-front", [_front(v, n) for n, v in _numbered(sheets, i)], i, len(sheets), "fronts")
        + _sheet("mv-back", [_full(v, n) for n, v in _numbered(sheets, i)], i, len(sheets), "backs")
        for i in range(len(sheets)))
    # The font link sits inside the deck: as a macro's output, the HTML must open on a block element,
    # or Markdown wraps a leading <link> in a paragraph of its own.
    return f"""
<div class="mv-deck" data-no-popups>
  <link rel="stylesheet" href="{_FONTS}">
  <form class="mv-controls" aria-label="Card layout">
    <fieldset>
      <legend>Print as</legend>
      <label><input type="radio" name="{deck_id}-layout" value="cards" class="mv-opt-cards" checked> Cards <small>one-sided</small></label>
      <label><input type="radio" name="{deck_id}-layout" value="flash" class="mv-opt-flash"> Flashcards <small>double-sided, flip on long edge</small></label>
    </fieldset>
    <fieldset>
      <legend>Show</legend>
      <label><input type="checkbox" class="mv-opt-gloss" checked> Word glosses</label>
      <label><input type="checkbox" class="mv-opt-second" checked> {escape(_data["reading"])} alongside ESV</label>
    </fieldset>
    <button type="button" class="md-button md-button--primary" onclick="window.print()">Print</button>
  </form>
  <div class="mv-cards">{cards}</div>
  <div class="mv-flash">{flash}</div>
</div>
"""


def _paginate(verses: list[dict]) -> list[list[dict]]:
    """Fill sheets in order by places used. A large card spans both columns, so any mix whose
    places add up to eight fits the 2 x 4 grid."""
    sheets: list[list[dict]] = [[]]
    used = 0
    for verse in verses:
        cost = _places(verse)
        if used + cost > _CARDS_PER_SHEET:
            sheets.append([])
            used = 0
        sheets[-1].append(verse)
        used += cost
    return sheets


def _numbered(sheets: list[list[dict]], i: int):
    """(card number, verse or None) for every card on sheet i, padding with blanks."""
    start = sum(len(s) + _CARDS_PER_SHEET - sum(map(_places, s)) for s in sheets[:i])
    sheet = sheets[i] + [None] * (_CARDS_PER_SHEET - sum(map(_places, sheets[i])))
    return [(start + k + 1, v) for k, v in enumerate(sheet)]


def _sheet(kind: str, cards: list[str], index: int, total: int, side: str = "") -> str:
    ticks = "".join(f'<i class="mv-tick mv-tick-x" style="--at:{x}"></i>' for x in _CUTS_X)
    ticks += "".join(f'<i class="mv-tick mv-tick-y" style="--at:{y}"></i>' for y in _CUTS_Y)
    label = f"Sheet {index + 1} of {total}" + (f" · {side}" if side else "")
    return f"""<section class="mv-sheet {kind}" aria-label="{label}">
  {ticks}<span class="mv-scissors" aria-hidden="true">✂</span>
  <div class="mv-grid">{''.join(cards)}</div>
  <footer class="mv-sheet-foot"><span>{label}</span><span>{_notice()}</span></footer>
</section>"""


def _full(verse: dict | None, number: int) -> str:
    if verse is None:
        return _blank(number)
    hebrew = verse["language"] == "hebrew"
    words = "".join(
        f'<span class="mv-word"><span class="mv-orig">{escape(w["w"])}</span>'
        f'<span class="mv-translit">{_translit(w)}</span>'
        f'<span class="mv-gloss">{escape(w["g"])}</span></span>'
        for w in verse["words"])
    return f"""<article class="mv-card mv-full{_size(verse)}{_density(verse)}">
  <header class="mv-head"><b>{escape(verse["ref"])}</b><span>{escape(verse["theme"])}</span></header>
  <div class="mv-words" dir="{'rtl' if hebrew else 'ltr'}" lang="{'he' if hebrew else 'grc'}">{words}</div>
  {_english(verse["translations"])}
  <span class="mv-num">{number}</span>
</article>"""


def _front(verse: dict | None, number: int) -> str:
    if verse is None:
        return _blank(number)
    cue_source = verse["translations"].get("ESV") or verse["translations"][_data["reading"]]
    incipit = verse["words"][0]
    hebrew = verse["language"] == "hebrew"
    boxes = "".join(f"<span><i></i>{d}</span>" for d in _REVIEW_DAYS)
    return f"""<article class="mv-card mv-prompt{_size(verse)}">
  <span class="mv-theme">{escape(verse["theme"])}</span>
  <b class="mv-ref">{escape(verse["ref"])}</b>
  <span class="mv-incipit" lang="{'he' if hebrew else 'grc'}">{escape(incipit["w"])}
    <small>{_translit(incipit)} …</small></span>
  <p class="mv-cue">{escape(first_letters(cue_source))}</p>
  <div class="mv-review" title="Tick a box each time you recite it: days after learning">{boxes}<em>days</em></div>
  <span class="mv-num">{number}</span>
</article>"""


def _blank(number: int) -> str:
    return f"""<article class="mv-card mv-blank">
  <header class="mv-head"><b>Reference</b><span>Theme</span></header>
  <div class="mv-lines"></div>
  <span class="mv-num">{number}</span>
</article>"""


def _translit(word: dict) -> str:
    return "·".join(f"<b>{escape(s)}</b>" if i == word["s"] else escape(s) for i, s in enumerate(word["t"]))


def _english(translations: dict) -> str:
    code = _data["reading"]
    esv, second = translations.get("ESV"), translations.get(code)
    if esv and second and _same(esv, second):
        return f'<p class="mv-en">{escape(esv)} <cite>ESV · {escape(code)}</cite></p>'
    out = f'<p class="mv-en">{escape(esv)} <cite>ESV</cite></p>' if esv else ""
    if second:
        out += f'<p class="mv-en{" mv-en-second" if esv else ""}">{escape(second)} <cite>{escape(code)}</cite></p>'
    return out


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()) == " ".join(b.split())


def _length(verse: dict) -> float:
    return len(verse["words"]) + sum(len(t) for t in verse["translations"].values()) / 25


def _places(verse: dict) -> int:
    return 4 if _length(verse) > _LARGE else 1


def _size(verse: dict) -> str:
    return " mv-large" if _places(verse) == 4 else ""


def _density(verse: dict) -> str:
    """Long verses step the type down so they still fit their card. A large card holds about five
    times as much as a small one: four places, with one header and wider lines."""
    size = _length(verse) / (5 if _places(verse) == 4 else 1)
    return " mv-dense2" if size > 34 else " mv-dense1" if size > 22 else ""
