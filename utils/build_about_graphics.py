"""Draw the data-sources graphic for docs/content/about/about-our-datasets.md.

A relationship graphic: the three licence tiers, the two databases they feed, the one query layer
over both, and what reaches a published page. Solid is ingested and queried; dashed is held and
read by hand. Every count is read at draw time -- works, verses and the tiers from bible-text.db,
the study-Bible works from study-notes.db, the tool count from mcp_server.py -- so the graphic
cannot drift from the data it describes. Both databases must be present. Run from the repo root:

    python3 utils/build_about_graphics.py
"""

import re
import sqlite3
import sys
from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD_EDGE, GOLD_TINT, BLUE,
                        BLUE_TINT, text, svg_open, heading, arrow_head, credit)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "references" / "build"))
import source_catalog as cat  # noqa: E402

OUT = ROOT / "docs" / "content" / "assets" / "img" / "about"

LEAF = "#4f6b2f"
LEAF_TINT = "#e4ead6"

# x, colour, tint for the three tier columns.
COL_W = 212
COL_X = [28, 28 + COL_W + 14, 28 + 2 * (COL_W + 14)]


def counts():
    bt = cat.database("bible-text")["resolved_path"]
    sn = cat.database("study-notes")["resolved_path"]
    for p in (bt, sn):
        if not p.exists():
            sys.exit(f"missing {p}: build it first (see references/README.md)")
    c = sqlite3.connect(f"file:{bt}?mode=ro", uri=True)
    one = lambda q: c.execute(q).fetchone()[0]  # noqa: E731
    n = {
        "works": one("select count(*) from works"),
        "verses": one("select count(*) from verses"),
        "english_open": one("select count(*) from works where license_tier='open' "
                            "and language in ('en','eng')"),
        "dss": one("select count(*) from works where source_id='dss'"),
        "xrefs": one("select count(*) from cross_references"),
    }
    s = sqlite3.connect(f"file:{sn}?immutable=1", uri=True)
    n["study_works"] = s.execute("select count(*) from works").fetchone()[0]
    src = (ROOT / "references" / "build" / "mcp_server.py").read_text(encoding="utf-8")
    n["tools"] = len(re.findall(r"@mcp\.tool\([^)]*\)\s*\ndef ", src))
    return n


# --- pictograms, each drawn in a 24-unit box from its top-left corner ---------------------------

def _g(x, y, body, stroke=INK):
    return (f'<g transform="translate({x:.1f} {y:.1f})" fill="none" stroke="{stroke}" '
            f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">{body}</g>')


def icon(kind, x, y, stroke=INK):
    shapes = {
        # a scroll: the sheet and its two rolled ends
        "scroll": '<rect x="5" y="3" width="14" height="18" rx="1"/><circle cx="5" cy="5" r="2.5"/>'
                  '<circle cx="19" cy="19" r="2.5"/><path d="M8 9 H16 M8 13 H16 M8 17 H13"/>',
        # a torn fragment, for the scrolls from the caves
        "fragment": '<path d="M4 5 L10 3 L13 6 L19 4 L20 12 L17 15 L19 21 L9 20 L6 16 L3 13 Z"/>'
                    '<path d="M8 9 H15 M7 13 H14"/>',
        # an open book
        "book": '<path d="M12 6 C9 4 5 4 2 5 V20 C5 19 9 19 12 21 C15 19 19 19 22 20 V5 '
                'C19 4 15 4 12 6 Z"/><path d="M12 6 V21"/>',
        # a closed study Bible, with its ribbon
        "studybible": '<rect x="4" y="2" width="16" height="20" rx="1.5"/><path d="M8 2 V22"/>'
                      '<path d="M15 22 V25 L17 23.5 L19 25 V22" />',
        # a tag, for word data: parsing, lemma, Strong's
        "tag": '<path d="M3 12 L11 4 H21 V14 L13 22 Z"/><circle cx="16.5" cy="8.5" r="1.8"/>',
        # two chain links, for cross-references
        "link": '<rect x="2" y="9" width="12" height="7" rx="3.5" transform="rotate(-30 8 12.5)"/>'
                '<rect x="10" y="9" width="12" height="7" rx="3.5" transform="rotate(-30 16 12.5)"/>',
        # two lines of text joined word to word, for alignment
        "align": '<path d="M2 6 H22 M2 18 H22"/><path d="M5 6 L8 18 M12 6 L11 18 M19 6 L16 18" '
                 'stroke-dasharray="2 2"/>',
        # a database: a cylinder
        "db": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5 V19 C3 21 21 21 21 19 V5"/>'
              '<path d="M3 12 C3 14 21 14 21 12"/>',
        # a padlock
        "lock": '<rect x="5" y="11" width="14" height="10" rx="1.5"/><path d="M8 11 V8 a4 4 0 0 1 8 0 V11"/>',
        # a plug, for the MCP server an agent connects to
        "plug": '<path d="M8 2 V7 M16 2 V7"/><rect x="5" y="7" width="14" height="7" rx="2"/>'
                '<path d="M12 14 V18 C12 21 16 21 18 21 H22"/>',
        # a terminal prompt, for the CLI
        "terminal": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 10 L9 13 L6 16 M11 16 H16"/>',
        # a quill, for a study being written
        "quill": '<path d="M21 3 C13 4 7 10 5 19 L4 22"/><path d="M21 3 C20 11 14 16 6 17"/>'
                 '<path d="M9 13 L14 8"/>',
        # a page with a pop-up card over it
        "popup": '<rect x="2" y="3" width="16" height="18" rx="1.5"/><path d="M5 8 H15 M5 12 H11"/>'
                 '<rect x="10" y="12" width="12" height="9" rx="1.5" fill="' + PAPER + '"/>'
                 '<path d="M13 15.5 H19 M13 18 H17"/>',
        # a lamp, for the church fathers read by hand
        "lamp": '<path d="M3 15 C3 19 17 19 19 15 L22 13 L17 13 C15 12 5 12 3 15 Z"/>'
                '<path d="M20 13 C21 10 19 8 19 6 C18 8 17 10 18 13"/>',
        # a notebook, for unvetted teaching notes
        "notes": '<rect x="5" y="2" width="15" height="20" rx="1.5"/><path d="M3 6 H7 M3 11 H7 M3 16 H7"/>'
                 '<path d="M10 8 H17 M10 12 H17 M10 16 H14"/>',
    }
    return _g(x, y, shapes[kind], stroke)


# --- building blocks ----------------------------------------------------------------------------

def item(x, y, w, kind, lines, colour, dashed=False):
    """A source in a tier column: pictogram on the left, a bold name, then up to two lines."""
    h = 12 + 16 * len(lines)
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="5" fill="{CARD}" '
           f'stroke="{colour}" stroke-width="1.3"{dash}/>',
           icon(kind, x + 7, y + (h - 24) / 2, colour)]
    ty = y + 19
    for i, ln in enumerate(lines):
        out.append(text(x + 38, ty, ln, 13, weight="bold" if i == 0 else None,
                        fill=INK if i == 0 else MUTED))
        ty += 16
    return out, h


def tier_column(x, y, title, rule, colour, tint, items):
    out = [f'<rect x="{x}" y="{y}" width="{COL_W}" height="34" rx="5" fill="{colour}"/>',
           text(x + COL_W / 2, y + 22, title.upper(), 13.5, "middle", "bold", fill=PAPER, spacing="1.2"),
           text(x + COL_W / 2, y + 52, rule, 13, "middle", fill=colour, italic=True)]
    cy = y + 64
    for kind, lines, dashed in items:
        svg, h = item(x, cy, COL_W, kind, lines, colour, dashed)
        out += svg
        cy += h + 8
    return out, cy


def down_arrow(x, y0, y1, colour=INK, dashed=False):
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    return [f'<path d="M{x:.1f} {y0:.1f} V{y1 - 7:.1f}" stroke="{colour}" stroke-width="1.8"{dash}/>',
            arrow_head(x, y1, 90, 9, colour)]


def box(x, y, w, h, kind, lines, colour=INK, fill=CARD, dashed=False, extra_icon=None):
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" rx="6" fill="{fill}" '
           f'stroke="{colour}" stroke-width="1.6"{dash}/>',
           icon(kind, x + 10, y + 12, colour)]
    if extra_icon:
        out.append(icon(extra_icon, x + 30, y + 22, colour))
    ty = y + 25
    for i, ln in enumerate(lines):
        out.append(text(x + 62, ty, ln, 14.5 if i == 0 else 13, weight="bold" if i == 0 else None,
                        fill=INK if i == 0 else MUTED))
        ty += 18 if i == 0 else 16
    return out


# --- the graphic --------------------------------------------------------------------------------

def data_sources(n):
    out = []
    out += heading("Where the data comes from", "Three licence tiers, two databases, one way in")

    top = 118
    open_items = [
        ("scroll", ["Hebrew & Greek texts", "WLC, UHB, SBLGNT, UGNT,", "Brenton LXX, Tischendorf"], False),
        ("tag", ["Word data", "MACULA: parsing, syntax,", "domains; Strong's numbers"], False),
        ("book", [f"{n['english_open']} English versions", "BSB (the default), WEB,", "ASV, YLT, KJV, JPS 1917"], False),
        ("link", ["Cross-references", f"{n['xrefs']:,}: OpenBible.info,", "WEB translators' notes"], False),
        ("align", ["Word alignment", "English to the original,", "unfoldingWord ULT"], False),
    ]
    restricted_items = [
        ("fragment", ["Dead Sea Scrolls", f"{n['dss']} scrolls, CC BY-NC"], False),
        ("scroll", ["Other witnesses", "Byzantine and TR Greek,", "Samaritan Pentateuch"], False),
        ("book", ["A few English versions", "LITV, MKJV, AKJV"], False),
        ("tag", ["Held, not ingested", "BHSA syntax trees,", "Mounce's dictionary"], True),
    ]
    quotation_items = [
        ("studybible", [f"{n['study_works']} study Bibles & texts", "ESV, NIV, NKJV, CSB,", "NASB, LSB, NLT, NA28"], False),
        ("book", ["TWOT discussion", "cited by root number;", "its ids and glosses are open"], False),
        ("book", ["Bible Knowledge", "Commentary: read by hand,", "not ingested"], True),
    ]
    cols = [
        ("Open", "quoted at any length", LEAF, LEAF_TINT, open_items),
        ("Restricted", "used, flagged non-commercial", GOLD_EDGE, GOLD_TINT, restricted_items),
        ("Quotation-only", "a sentence or two, attributed", RED, RED_TINT, quotation_items),
    ]
    bottoms = []
    for x, (title, rule, colour, tint, items) in zip(COL_X, cols):
        svg, b = tier_column(x, top, title, rule, colour, tint, items)
        out += svg
        bottoms.append(b)

    # The two databases. Open and restricted feed bible-text.db; quotation-only feeds study-notes.db.
    db_y = max(bottoms) + 34
    left_w = COL_X[1] + COL_W - COL_X[0]
    for x, b, c in ((COL_X[0] + COL_W / 2, bottoms[0], LEAF), (COL_X[1] + COL_W / 2, bottoms[1], GOLD_EDGE)):
        out += down_arrow(x, b, db_y, c)
    out += down_arrow(COL_X[2] + COL_W / 2, bottoms[2], db_y, RED)
    out += box(COL_X[0], db_y, left_w, 74, "db",
               ["bible-text.db", "in the public repository, rebuilt from source by build.py",
                f"{n['works']} works · {n['verses']:,} verses · every row re-derivable"],
               INK, BLUE_TINT)
    out += box(COL_X[2], db_y, COL_W, 74, "db",
               ["study-notes.db", "on local storage,", "never committed"],
               RED, RED_TINT, extra_icon="lock")

    # One way in: the MCP server and the CLI over both databases.
    q_y = db_y + 74 + 34
    out += down_arrow(COL_X[0] + left_w / 2, db_y + 74, q_y, INK)
    out += down_arrow(COL_X[2] + COL_W / 2, db_y + 74, q_y, RED)
    q_h = 100
    out.append(f'<rect x="28" y="{q_y}" width="{W - 56}" height="{q_h}" rx="6" fill="{GOLD_TINT}" '
               f'stroke="{INK}" stroke-width="1.8"/>')
    out.append(icon("plug", 40, q_y + 14))
    out.append(text(74, q_y + 28, f"MCP server: {n['tools']} lookup tools for the agent", 15, weight="bold"))
    out.append(text(74, q_y + 47, "passage_brief · bible_trace · study_verse · research_batch_run ·", 13, fill=MUTED))
    out.append(text(74, q_y + 63, "source_profile · evidence_check · and the rest", 13, fill=MUTED))
    out.append(icon("terminal", 40, q_y + q_h - 30))
    out.append(text(74, q_y + q_h - 13, "query.py: the same lookups from the command line, for anyone", 13))

    # What reaches a page. Pop-ups read bible-text.db directly, and only its open tier ships to
    # the browser, so their route runs down the left margin, clear of the query layer.
    o_y = q_y + q_h + 30
    o_w = (W - 56 - 14) / 2
    out += box(28, o_y, o_w, 74, "popup",
               ["Pop-ups on every page", "verse and word cards, built", "from the open tier only"], LEAF)
    out.append(f'<path d="M40 {db_y + 74} V{db_y + 82} H21 V{o_y - 14} H46 V{o_y - 7}" fill="none" '
               f'stroke="{LEAF}" stroke-width="1.6"/>')
    out.append(arrow_head(46, o_y, 90, 9, LEAF))
    out.append(text(54, o_y - 18, "export_popups.py", 12, fill=LEAF, italic=True))
    sx = 28 + o_w + 14
    out += down_arrow(sx + o_w / 2, q_y + q_h, o_y, INK)
    out += box(sx, o_y, o_w, 74, "quill",
               ["A study", "every language claim resolves", "to a row; quotations checked"], INK)

    # Kept beside the databases and read by hand.
    side_y = o_y + 74 + 30
    out.append(text(W / 2, side_y + 4, "Also held: read by hand, never queried", 13,
                    "middle", fill=MUTED, italic=True))
    half = (W - 56 - 14) / 2
    out += box(28, side_y + 16, half, 56, "lamp",
               ["Church fathers", "translations and original-language editions"], MUTED, CARD, dashed=True)
    out += box(28 + half + 14, side_y + 16, half, 56, "notes",
               ["Teaching notes", "unvetted leads, never cited in a study"], MUTED, CARD, dashed=True)

    # Key.
    k_y = side_y + 16 + 56 + 26
    out.append(f'<rect x="28" y="{k_y}" width="120" height="24" rx="5" fill="{CARD}" stroke="{INK}" stroke-width="1.3"/>')
    out.append(text(88, k_y + 16.5, "ingested, queried", 12.5, "middle"))
    out.append(f'<rect x="160" y="{k_y}" width="160" height="24" rx="5" fill="{CARD}" stroke="{INK}" '
               f'stroke-width="1.3" stroke-dasharray="5 4"/>')
    out.append(text(240, k_y + 16.5, "held, read by hand", 12.5, "middle"))
    out.append(text(336, k_y + 16.5, "Colour is the licence tier.", 12.5, fill=MUTED, italic=True))

    h = k_y + 64
    out.append(credit(h))
    desc = (
        "How this site's data is organised. Three licence tiers sit across the top. Open, quoted at "
        f"any length: the Hebrew and Greek texts (WLC, SBLGNT, Brenton LXX, UHB, UGNT, Tischendorf); "
        f"word data (MACULA parsing, syntax and semantic domains, Strong's numbers, TWOT ids); "
        f"{n['english_open']} English versions with the BSB as the default; {n['xrefs']:,} "
        "cross-references from OpenBible.info and the WEB translators' notes; and unfoldingWord's "
        f"word alignment. Restricted, used and flagged non-commercial: {n['dss']} Dead Sea Scrolls, "
        "the Byzantine and Textus Receptus Greek, the Samaritan Pentateuch, a few English versions, "
        "and, held but not ingested, BHSA and Mounce. Quotation-only, a sentence or two with "
        f"attribution: {n['study_works']} study Bibles and texts (ESV, NIV, NKJV, CSB, NASB, LSB, "
        "NLT, NA28), TWOT's discussion prose, and the Bible Knowledge Commentary, read by hand. "
        f"Open and restricted sources feed bible-text.db, in the public repository, {n['works']} "
        f"works and {n['verses']:,} verses rebuilt from source. Quotation-only sources feed "
        "study-notes.db, on local storage and never committed. The church fathers and unvetted "
        f"teaching notes are kept beside them and read by hand. An MCP server with {n['tools']} "
        "lookup tools, and the query.py command line, read both databases. What reaches a page: a "
        "study whose every language claim resolves to a row, and verse and word pop-ups built from "
        "the open tier only by export_popups.py."
    )
    return "\n".join(svg_open(h, "Where the data comes from", desc) + out + ["</svg>"]) + "\n"


# --- plates that replaced mermaid flowcharts on the about/ and resources/ pages -------------------
# Drawn with larkin.py's diagram kit and lib/pictos.py. None of these reads a database, so they can be
# redrawn without the databases present: python3 utils/build_about_graphics.py one-build

from lib.larkin import (GOLD, node, arrow, arrow_path, closing, rows_svg, key_solid_dashed, banner)  # noqa: E402
from lib.pictos import pict  # noqa: E402

RESOURCES_OUT = ROOT / "docs" / "content" / "assets" / "img" / "resources"


def _finish(body, h, title, desc):
    return "\n".join(svg_open(h, title, desc) + body + [credit(h), "</svg>"]) + "\n"


def _stage(y, label, sub=None, colour=INK):
    out = [f'<rect x="28" y="{y}" width="{W - 56}" height="28" rx="5" fill="{colour}"/>',
           text(W / 2, y + 19, label.upper(), 13, "middle", "bold", fill=PAPER, spacing="1.3")]
    if sub:
        out.append(text(W / 2, y + 46, sub, 13, "middle", italic=True, fill=colour))
        return out, 58
    return out, 38


def how_a_study_gets_made():
    out = heading("How a Study Gets Made", "Exegesis first: what the text meant, then and there")
    y = 112
    x, w = 130, 420
    steps = [
        ("question", [("A passage or a question", "title")], INK, None),
        ("map_context", [("Historical and literary context", "title"), ("author, audience, occasion, genre", "body")], INK, "ctx"),
        ("hebrew_letter", [("Word study in the original language", "title"),
                           ("grounded in local lexical data", "body")], INK, None),
        ("chain_link", [("Cross-references and translation comparison", "title")], INK, None),
        ("books", [("Commentaries, consulted last", "title"), ("to check the reading, never to form it", "body")],
         MUTED, None),
    ]
    tops = {}
    for i, (icon, rows, stroke, tag) in enumerate(steps):
        s, h = node(x, y, w, rows, icon=icon, icon_size=38, stroke=stroke)
        out += s
        if tag:
            tops[tag] = y + h / 2
        if i == 1:
            ex_top = y
        if i == 3:
            ex_bot = y + h
        y += h
        out += arrow(x + w / 2, y + 2, x + w / 2, y + 22)
        y += 24
    # the review: a diamond, every line against Scripture
    dy = y + 58
    cx = x + w / 2
    out.append(f'<path d="M{cx} {dy - 58} L{cx + 150} {dy} L{cx} {dy + 58} L{cx - 150} {dy} Z" fill="{GOLD_TINT}" '
               f'stroke="{GOLD_EDGE}" stroke-width="2"/>')
    out.append(pict("check_review", cx, dy - 24, 30))
    out.append(text(cx, dy + 8, "Human review", 15, "middle", "bold"))
    out.append(text(cx, dy + 26, "every line, against Scripture", 13, "middle", italic=True))
    # the loop back when it does not hold up
    out += arrow_path([(cx - 150, dy), (64, dy), (64, tops["ctx"]), (x - 3, tops["ctx"])], colour=RED, width=2)
    out.append(text(72, dy - 8, "does not hold up:", 12.5, fill=RED, italic=True))
    out.append(text(72, dy + 8, "back to the text", 12.5, fill=RED, italic=True))
    y = dy + 58
    out += arrow(cx, y + 2, cx, y + 34, width=2)
    out.append(text(cx + 10, y + 22, "verified and owned", 12.5, fill=MUTED, italic=True))
    y += 38
    s, h = node(x + 60, y, w - 120, [("Published", "title"), ("the-way.lewy.au", "ref")], icon="browser", icon_size=38,
                stroke=GOLD_EDGE, sw=2)
    out += s
    # the bracket for the exegesis
    bx = x + w + 14
    out.append(f'<path d="M{bx} {ex_top + 4} H{bx + 10} V{ex_bot - 4} H{bx}" fill="none" stroke="{BLUE}" stroke-width="2"/>')
    mid = (ex_top + ex_bot) / 2
    out.append(text(bx + 18, mid - 6, "exegesis", 13.5, weight="bold", fill=BLUE))
    out.append(text(bx + 18, mid + 12, "what it meant", 12, italic=True, fill=MUTED))
    y += h + 50
    c, ch = closing(y, "“Do your best to present yourself to God as one approved, a worker who has no need to be "
                       "ashamed, rightly handling the word of truth.”", "2 Timothy 2:15, ESV")
    out += c
    h = y + ch + 40
    return _finish(out, h, "How a study gets made",
                   "A passage or question goes through historical and literary context (author, audience, "
                   "occasion, genre), a word study in the original language grounded in local lexical data, and "
                   "cross-references and translation comparison; those three are the exegesis. Commentaries come "
                   "last, to check the reading and never to form it. Then human review checks every line against "
                   "Scripture: what does not hold up goes back to the context step, and what is verified and owned "
                   "is published.")


def one_build():
    out = heading("One Build", "How a study becomes a page, and the timeline reads it")
    y = 112
    lx, rx, cw = 40, 380, 300
    a, ah = node(lx, y, cw, [("Study markdown", "title"), ("title, category, zadok_year, gregorian_year", "muted")],
                 icon="quill", icon_size=38)
    b, bh = node(rx, y, cw, [("Genealogy JSON files", "title"), ("docs/data/genealogy/", "muted")],
                 icon="database", icon_size=38)
    out += a + b
    top_h = max(ah, bh)
    y += top_h
    # the tools' lane on the right; the pages' lane on the left
    ev_y = y + 70
    out += arrow_path([(lx + cw - 40, y), (lx + cw - 40, ev_y + 20), (rx - 3, ev_y + 20)])
    out.append(text(lx + cw - 32, y + 26, "build-events.js", 12.5, fill=MUTED, italic=True))
    out.append(text(lx + cw - 32, y + 42, "scans the frontmatter", 12, fill=MUTED, italic=True))
    e, eh = node(rx, ev_y, cw, [("events.json", "title"), ("the seam between the prose and the tools", "muted")],
                 icon="page", icon_size=34)
    out += e
    y2 = ev_y + eh
    out += arrow(rx + cw / 2, y2 + 2, rx + cw / 2, y2 + 30)
    y2 += 32
    g, gh = node(rx, y2, cw, [("esbuild bundles", "title"), ("timeline.js and the other tools", "muted")],
                 icon="gear", icon_size=34)
    out += g
    gmid = y2 + gh / 2
    out += arrow_path([(rx + cw - 30, y), (rx + cw - 30, y + 18), (rx + cw + 14, y + 18), (rx + cw + 14, gmid),
                       (rx + cw + 3, gmid)])
    y2 += gh
    out += arrow(rx + cw / 2, y2 + 2, rx + cw / 2, y2 + 46)
    out.append(text(rx + cw / 2 - 10, y2 + 22, "written into", 12, "end", fill=MUTED, italic=True))
    out.append(text(rx + cw / 2 - 10, y2 + 37, "docs/content/assets/js", 12, "end", fill=MUTED, italic=True))
    y2 += 48
    t, th = node(rx, y2, cw, [("Tool bundles", "title"), ("ordinary site assets", "muted")], icon="page", icon_size=34)
    out += t
    y2 += th
    # mkdocs: the one build both lanes feed
    my = y2 + 50
    out += arrow_path([(rx + cw / 2, y2), (rx + cw / 2, y2 + 24), (W / 2 + 40, y2 + 24), (W / 2 + 40, my - 3)])
    m, mh = node(W / 2 - 200, my, 400, [("mkdocs build", "title"), ("every page, both tools included: one idea of where "
                                                                   "the site root is", "body")],
                 icon="gear", icon_size=40, stroke=GOLD_EDGE, fill=GOLD_TINT, sw=2)
    out += m
    out += arrow_path([(lx + 40, y), (lx + 40, my + mh / 2), (W / 2 - 203, my + mh / 2)])
    out.append(text(lx + 48, my - 8, "mkdocs build", 12, fill=MUTED, italic=True))
    y = my + mh
    out += arrow(W / 2, y + 2, W / 2, y + 26)
    y += 28
    s, sh = node(W / 2 - 200, y, 400, [("the site", "title"), ("served at the root of the-way.lewy.au", "muted")],
                 icon="browser", icon_size=40)
    out += s
    y += sh
    out += arrow(W / 2, y + 2, W / 2, y + 26)
    y += 28
    d, dh = node(W / 2 - 200, y, 400, [("Cloudflare Workers", "title"), ("deployed on every push to main", "muted")],
                 icon="cloud_server", icon_size=40)
    out += d
    y += dh + 30
    hist, hh = node(60, y, W - 120, [("Before August 2026: two builds", "title"),
                                    ("The tools were a separate Astro project stitched into mkdocs' output, with its own "
                                     "idea of the site root. When the site moved to its own domain every tool asset "
                                     "404'd silently.", "body")], dashed=True, stroke=MUTED)
    out += hist
    y += hh + 40
    h = y
    return _finish(out, h, "One build",
                   "Study markdown carries title, category, zadok_year and gregorian_year. build-events.js scans "
                   "that frontmatter into events.json, which with the genealogy JSON files feeds the esbuild "
                   "bundles; they are written into docs/content/assets/js as ordinary site assets. mkdocs build "
                   "takes the markdown and those assets together, so every page and both tools come from one "
                   "build, and the site is deployed to Cloudflare Workers. A dashed note recalls the two builds "
                   "before August 2026.")


def data_pipeline():
    out = heading("The Data Pipeline", "Local tooling that produces content; none of it is deployed")
    y = 112
    lx, rx, cw = 40, 380, 300
    st, sh = _stage(y, "Text pipeline", "references/build/", BLUE)
    out += st
    y += sh
    a, ah = node(lx, y, cw, [("Open-data submodules", "title"),
                             ("MACULA Greek and Hebrew, morphhb, SBLGNT, Strong's, STEPBible", "muted")],
                 icon="scroll", icon_size=36)
    b, bh = node(rx, y, cw, [("eBible.org", "title"), ("WEB, Brenton LXX, Tischendorf", "muted")],
                 icon="open_book", icon_size=36)
    out += a + b
    y += max(ah, bh)
    db_y = y + 40
    out += arrow_path([(lx + cw / 2, y), (lx + cw / 2, db_y + 20), (W / 2 - 160 - 3, db_y + 20)])
    out += arrow_path([(rx + cw / 2, y), (rx + cw / 2, db_y + 20), (W / 2 + 160 + 3, db_y + 20)])
    d, dh = node(W / 2 - 160, db_y, 320, [("bible-text.db", "title"), ("open plus restricted-nc", "muted")],
                 icon="database", icon_size=38, stroke=BLUE, fill=BLUE_TINT, sw=2)
    out += d
    y = db_y + dh
    out += arrow(W / 2, y + 2, W / 2, y + 24)
    y += 26
    q, qh = node(W / 2 - 160, y, 320, [("query.py", "title"), ("word, concordance, domain, verse lookup", "muted")],
                 icon="terminal_icon" if False else "magnifier", icon_size=34)
    out += q
    y += qh + 30
    st, sh = _stage(y, "External, cached", "outside the database, or outside the repo", RED)
    out += st
    y += sh
    rows = [
        ("scroll", [("Sefaria-Export", "title"), ("Mishnah, Talmud", "muted")],
         "page", [("sefaria.py cache", "title"), ("fetch and cache, no database", "muted")], False),
        ("books", [("Commercial study Bibles", "title"), ("ESV Study Bible, Cultural Backgrounds Study Bible", "muted")],
         "database", [("study-notes.db", "title"), ("quotation-only, stored outside this repo", "muted")], True),
    ]
    for li, lrows, ri, rrows, lock in rows:
        l, lh = node(lx, y, cw, lrows, icon=li, icon_size=34)
        r, rh = node(rx, y, cw, rrows, icon=ri, icon_size=34, stroke=RED if lock else INK,
                     fill=RED_TINT if lock else CARD)
        hh = max(lh, rh)
        out += l + r
        out += arrow(lx + cw + 3, y + hh / 2, rx - 3, y + hh / 2)
        if lock:
            out.append(icon("lock", rx + cw - 32, y + 8, RED))
        y += hh + 14
    y += 16
    st, sh = _stage(y, "Generated pages", "written into docs/content/, inside marked blocks only", GOLD_EDGE)
    out += st
    y += sh
    s, h = node(W / 2 - 170, y, 340, [("Study markdown", "title"), ("primary_passage, bible_references", "muted")],
                icon="quill", icon_size=34)
    out += s
    y += h
    fork = y + 20
    out.append(f'<path d="M{W / 2} {y} V{fork} M{lx + cw / 2} {fork} H{rx + cw / 2}" stroke="{INK}" stroke-width="1.8" fill="none"/>')
    y = fork + 24
    for x, script, result in ((lx, "commentary_index.py", ("Bible commentaries", "every chapter linked to the studies that treat it")),
                              (rx, "section_index.py", ("Nav landing pages", "one for every directory"))):
        out += arrow(x + cw / 2, fork, x + cw / 2, y - 2)
        g, gh = node(x, y, cw, [(script, "title")], icon="gear", icon_size=30)
        out += g
        out += arrow(x + cw / 2, y + gh + 2, x + cw / 2, y + gh + 22)
        r, rh = node(x, y + gh + 24, cw, [(result[0], "title"), (result[1], "muted")], icon="browser", icon_size=34)
        out += r
        last = y + gh + 24 + rh
    h = last + 56
    return _finish(out, h, "The data pipeline",
                   "Three stages of local tooling. The text pipeline: open-data submodules (MACULA Greek and Hebrew, "
                   "morphhb, SBLGNT, Strong's, STEPBible) and eBible.org (WEB, Brenton LXX, Tischendorf) build "
                   "bible-text.db, open plus restricted-nc, which query.py reads. External and cached: Sefaria-Export "
                   "goes to the sefaria.py fetch-and-cache with no database; commercial study Bibles go to "
                   "study-notes.db, quotation-only and stored outside this repo. Generated pages: study markdown's "
                   "primary_passage and bible_references feed commentary_index.py, which writes the Bible "
                   "commentaries, and section_index.py, which writes the nav landing pages.")


def five_kinds_of_link():
    out = heading("Kinds of Link, Kept Apart", "What each rests on decides what it can carry")
    y = 112
    st, sh = _stage(y, "Textual fact", "the same language on both sides: anyone can check it", INK)
    out += st
    y += sh
    cw = 316
    xs = [28 + 8, W - 28 - 8 - cw]
    fact = [
        ("scroll", [("quotation-greek", "title"), ("the Greek New Testament quoting the Greek Old Testament", "body")]),
        ("hebrew_letter", [("inner-biblical", "title"), ("the Hebrew Old Testament quoting itself", "body")]),
        ("chain_link", [("quotation-crosslang", "title"), ("the Greek New Testament read against the Hebrew Old "
                                                          "Testament", "body")]),
        ("magnifier", [("allusion-lemma", "title"), ("shared rare vocabulary; no shared phrasing needed", "body")]),
    ]
    hs = [node(0, 0, cw, r, icon=i, icon_size=36)[1] for i, r in fact]
    r1, r2 = max(hs[:2]), max(hs[2:])
    for k, (i, r) in enumerate(fact):
        s, _ = node(xs[k % 2], y + (0 if k < 2 else r1 + 12), cw, r, icon=i, icon_size=36, min_h=r1 if k < 2 else r2)
        out += s
    y += r1 + 12 + r2
    out += arrow(W / 2, y + 4, W / 2, y + 30, width=2.2)
    y += 34
    s, h = node(W / 2 - 170, y, 340, [("What a study may lean on", "title")], icon="anchor", icon_size=36,
                stroke=GOLD_EDGE, fill=GOLD_TINT, sw=2)
    out += s
    y += h + 36
    st, sh = _stage(y, "Someone's judgement", "useful, but not the same thing", MUTED)
    out += st
    y += sh
    judged = [
        ("open_book", [("quotation-hebrew", "title"), ("a 19th-century Hebrew New Testament matching the Hebrew Old "
                                                       "Testament: a translator's judgement, labelled a candidate", "body")]),
        ("books", [("cross-references", "title"), ("crowd-assembled and inherited lists", "body")]),
    ]
    hs = [node(0, 0, cw, r, icon=i, icon_size=36)[1] for i, r in judged]
    for k, (i, r) in enumerate(judged):
        s, _ = node(xs[k], y, cw, r, icon=i, icon_size=36, dashed=True, min_h=max(hs))
        out += s
    y += max(hs)
    out += arrow(W / 2, y + 4, W / 2, y + 30, width=2.2, dashed=True)
    y += 34
    s, h = node(W / 2 - 170, y, 340, [("Leads worth chasing", "title")], icon="magnifier", icon_size=36, dashed=True)
    out += s
    y += h + 30
    out += key_solid_dashed(W / 2 - 220, y, "Checkable on the page", "A judgement: a lead, not proof")
    y += 46
    note, nh = rows_svg(W / 2, y, [("Each kind is stored on its own and never added into one relevance score.",
                                    "muted")], W - 120, "middle")
    out += note
    y += nh + 34
    return _finish(out, y + 20, "Kinds of link, kept apart",
                   "Two groups of link, never summed into one score. Textual fact, the same language on both "
                   "sides: quotation-greek (the Greek New Testament quoting the Greek Old Testament), inner-biblical "
                   "(the Hebrew Old Testament quoting itself), quotation-crosslang (the Greek New Testament read "
                   "against the Hebrew), and allusion-lemma (shared rare vocabulary). These are what a study may "
                   "lean on. Someone's judgement, drawn dashed: quotation-hebrew (a 19th-century Hebrew New "
                   "Testament matching the Hebrew Old Testament) and inherited, crowd-assembled cross-references. "
                   "These are leads worth chasing.")


# Matthew 1:23 (SBLGNT) against Isaiah 7:14 (Brenton's Septuagint), word for word as the aligner pairs
# them, accents and case removed. A None is a word one side has and the other does not.
ALIGN = [("ιδου", "ιδου"), ("η", "η"), ("παρθενος", "παρθενος"), ("εν", "εν"), ("γαστρι", "γαστρι"),
         ("εξει", "ληψεται"), ("και", "και"), ("τεξεται", "τεξεται"), ("υιον", "υιον"), ("και", "και"),
         ("καλεσουσιν", "καλεσεις"), ("το", "το"), ("ονομα", "ονομα"), ("αυτου", "αυτου"),
         ("εμμανουηλ", "εμμανουηλ")]


def _shingles(words):
    return {tuple(words[i:i + 4]) for i in range(len(words) - 3)}


def how_the_matching_works():
    out = heading("How the Matching Works", "Worked on Matthew 1:23 and Isaiah 7:14 in the Septuagint")
    y = 112
    st, sh = _stage(y, "1 · Prepare the texts", "both in the same language; accents and case removed", BLUE)
    out += st
    y += sh
    rows = [("Matthew 1:23 · SBLGNT", "Ἰδοὺ ἡ παρθένος ἐν γαστρὶ ἕξει καὶ τέξεται υἱόν, καὶ καλέσουσιν τὸ ὄνομα αὐτοῦ Ἐμμανουήλ"),
            ("Isaiah 7:14 · Brenton LXX", "… ἰδοὺ ἡ παρθένος ἐν γαστρὶ λήψεται, καὶ τέξεται υἱὸν, καὶ καλέσεις τὸ ὄνομα αὐτοῦ Ἐμμανουήλ")]
    for ref, gk in rows:
        s, h = node(40, y, W - 80, [(ref, "title"), (gk, "body")], icon="scroll", icon_size=30)
        out += s
        y += h + 8
    out.append(text(W / 2, y + 16, "normalised: ιδου η παρθενος εν γαστρι … (no accents, no capitals)", 13, "middle",
                    italic=True, fill=MUTED))
    y += 34
    st, sh = _stage(y, "2 · Find candidates and score them", "every four-word sequence indexed; a pair must share two",
                    INK)
    out += st
    y += sh
    mt = [a for a, _ in ALIGN]
    lxx = [b for _, b in ALIGN]
    shared = _shingles(mt) & _shingles(lxx)
    # the alignment: two rows of word tiles in two bands, matched pairs joined, edits in red
    tile_w, gap = 72, 4
    per = 8
    for band in range(2):
        chunk = ALIGN[band * per:(band + 1) * per]
        x0 = (W - len(chunk) * (tile_w + gap)) / 2
        for k, (a, b) in enumerate(chunk):
            x = x0 + k * (tile_w + gap)
            same = a == b
            fill = CARD if same else RED_TINT
            stroke = INK if same else RED
            for row, wd in ((0, a), (1, b)):
                ty = y + row * 52
                out.append(f'<rect x="{x:.1f}" y="{ty}" width="{tile_w}" height="26" rx="4" fill="{fill}" '
                           f'stroke="{stroke}" stroke-width="1.2"/>')
                out.append(text(x + tile_w / 2, ty + 18, wd, 12.5 if len(wd) < 9 else 11, "middle"))
            out.append(f'<path d="M{x + tile_w / 2:.1f} {y + 26} V{y + 52}" stroke="{INK if same else RED}" '
                       f'stroke-width="{1.6 if same else 1.2}"{"" if same else " stroke-dasharray=\"3 3\""}/>')
        if band == 0:
            out.append(text(x0 - 8, y + 18, "Mt", 12, "end", "bold", fill=MUTED))
            out.append(text(x0 - 8, y + 70, "LXX", 12, "end", "bold", fill=MUTED))
        y += 96
    run = 0
    best = 0
    for a, b in ALIGN:
        run = run + 1 if a == b else 0
        best = max(best, run)
    edits = sum(a != b for a, b in ALIGN)
    lines, nh = rows_svg(W / 2, y - 8, [
        (f"Shared four-word sequences: {len(shared)}. Longest identical run: {best} words. Edits: {edits}, "
         "the verbs Matthew changes.", "body"),
        ("A count of unbroken runs stops at the first edit. Local alignment (Smith-Waterman) allows for them and "
         "finds the whole quotation.", "muted")], W - 100, "middle")
    out += lines
    y += nh + 14
    st, sh = _stage(y, "3 · Corroborate", "checked against lists with no connection to the method", GOLD_EDGE)
    out += st
    y += sh
    a, ah = node(40, y, 300, [("Outside lists", "title"), ("a crowd-voted set and the WEB translators' footnotes", "body")],
                 icon="books", icon_size=36)
    out += a
    b, bh = node(W - 40 - 300, y, 300, [("A graded, typed link", "title"),
                                         ("quotation-greek, its scores stored side by side, never summed", "body")],
                 icon="chain_link", icon_size=36, stroke=GOLD_EDGE, fill=GOLD_TINT, sw=2)
    out += b
    mid = y + max(ah, bh) / 2
    out += arrow(343, mid, W - 40 - 303, mid)
    y += max(ah, bh) + 40
    return _finish(out, y + 20, "How the matching works",
                   "The method worked on Matthew 1:23 against Isaiah 7:14 in Brenton's Septuagint. 1, prepare: both "
                   "texts in Greek, accents and case removed. 2, find and score: every four-word sequence is "
                   f"indexed and the pair shares {len(shared)}; aligned word for word, the longest identical run is "
                   f"{best} words and there are {edits} edits (exei for lēpsetai, kalesousin for kaleseis), which "
                   "local alignment allows for. 3, corroborate: the link is checked against outside lists and "
                   "stored as a graded, typed link.")


LEVELS = [
    ("browser", "Level 0", "Read the site", "the studies and the verse and word pop-ups", "no licence tier", "free"),
    ("database", "Level 1", "Open data and an agent", "word studies, cross-references, 33 English versions, the "
                                                      "Septuagint, the church fathers", "open", "free"),
    ("scroll", "Level 2", "Restricted data", "the Dead Sea Scrolls, Byzantine and TR Greek, the Samaritan Pentateuch",
     "restricted, non-commercial", "free"),
    ("books", "Level 3", "Commercial sources", "the ESV on tap, translators' footnotes, study-Bible notes",
     "quotation-only", "your purchases"),
]


def four_levels():
    out = heading("Choose Your Depth", "Four levels, each one optional, each adding to the last")
    y = 112
    step_h, rise = 104, 0
    n = len(LEVELS)
    base_y = y + n * (step_h + 14)
    w = 440
    for i, (icon_, lvl, title, adds, tier, cost) in enumerate(LEVELS):
        x = 40 + i * 64
        top = base_y - (i + 1) * (step_h + 14)
        colour = (INK, LEAF, GOLD_EDGE, RED)[i]
        out.append(f'<rect x="{x}" y="{top}" width="{w}" height="{step_h}" rx="6" fill="{CARD}" stroke="{colour}" stroke-width="1.8"/>')
        out.append(f'<rect x="{x}" y="{top}" width="88" height="{step_h}" rx="6" fill="{colour}"/>')
        out.append(pict(icon_, x + 44, top + 40, 38))
        out.append(text(x + 44, top + 84, lvl.upper(), 12, "middle", "bold", fill=PAPER, spacing="1"))
        rows, _ = rows_svg(x + 100, top + 10, [(title, "title"), (adds, "body"), (f"{tier} · {cost}", "ref")], w - 112)
        out += rows
        if i:
            out.append(f'<path d="M{x + w / 2} {top + step_h + 2} V{top + step_h + 12}" stroke="{colour}" stroke-width="2"/>')
    y = base_y + 10
    note, nh = rows_svg(W / 2, y, [("Levels 1 and 2 arrive together when you clone: the data ships as git submodules. "
                                    "Level 3 is the only one that needs money or a hand-built extractor.", "muted")],
                        W - 100, "middle")
    out += note
    y += nh + 34
    return _finish(out, y + 20, "Choose your depth",
                   "Four levels drawn as steps. Level 0: read the site, with the verse and word pop-ups; free. Level "
                   "1: the open submodules and an agent, for word studies, cross-references, 33 English versions, the "
                   "Septuagint and the church fathers; open tier, free. Level 2: the restricted submodules, for the "
                   "Dead Sea Scrolls, the Byzantine and Textus Receptus Greek and the Samaritan Pentateuch; "
                   "restricted, non-commercial, free. Level 3: commercial Bibles and commentaries, for the ESV, "
                   "translators' footnotes and study-Bible notes; quotation-only, your purchases.")


PLATES = {
    "how-a-study-gets-made": (how_a_study_gets_made, OUT),
    "one-build": (one_build, OUT),
    "data-pipeline": (data_pipeline, OUT),
    "kinds-of-link": (five_kinds_of_link, OUT),
    "how-the-matching-works": (how_the_matching_works, OUT),
    "choose-your-depth": (four_levels, RESOURCES_OUT),
}


def main():
    # data-sources reads both databases; the other plates need neither, so they can be drawn alone.
    names = sys.argv[1:] or ["data-sources", *PLATES]
    for name in names:
        if name == "data-sources":
            draw, out_dir = (lambda: data_sources(counts())), OUT
        else:
            draw, out_dir = PLATES[name]
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{name}.svg"
        path.write_text(draw(), encoding="utf-8")
        print("wrote", path)


if __name__ == "__main__":
    main()
