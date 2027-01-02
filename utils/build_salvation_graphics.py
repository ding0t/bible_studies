"""Draw the salvation plates: two-debts-to-scale for salvation/the-unforgiving-servant.md,
three-tenses for salvation/justified-sanctified-glorified.md, and how-the-clay-answers for
salvation/the-potter-and-the-clay.md.

    python3 utils/build_salvation_graphics.py

two-debts-to-scale is a pattern plate of Matthew 18:24, 28, drawn to the sources' own measures. The
upper grid is ten thousand talents, one square a talent; the lower grid is one of those squares
opened out, six thousand denarii, one dot a denarius, with the fellow servant's hundred denarii as
its first row. Solid is what a source states (Festus for the Attic talent, Josephus for the tax of
Herod's heirs, Matthew 20:2 for a day's wage); dashed is reckoned from those, or the Hebrew
reckoning that doubles the sum.

three-tenses is a sequence plate with a relationship grid on it: time runs down through five stations
(before time, the cross, faith, your life, Christ's appearing), the left column marks when each of the
three words falls, and the Father, the Son and the Spirit each have a column of what the text says
they do at that station. Solid is a text that says it; dashed is the study's reading (Romans 8:30's
past tense as a certain future).

how-the-clay-answers is a relationship plate: the four times clay speaks to its Maker, one row each, with
the vessel drawn in the state its own verse gives (upside down, Isaiah 29:16; smashed, Jeremiah 19:10-11;
going back to dust, Job 10:9; on the wheel, Jeremiah 18:4) beside what the clay says and what Scripture
gives next. Solid is in the same book; dashed sets one prophet's words beside another's, the study's reading.
The wheel, the vessel and the smashed flask are the comic's own props, so the two read as one set.
"""

import random
from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT,
                        BLUE, BLUE_TINT, text, svg_open, heading, credit, closing, node, banner,
                        arrow, arrow_path, key_solid_dashed, esc)
from lib.pictos import pict
from lib import comic

OUT = Path(__file__).resolve().parent.parent / "docs" / "content" / "assets" / "img" / "salvation"

# The measures, each from its source; every figure on the plate is computed from these.
TALENTS = 10_000             # Matthew 18:24, μυρίων ταλάντων
FELLOW_DEBT = 100            # Matthew 18:28, ἑκατὸν δηνάρια
DENARII_PER_TALENT = 6_000   # Festus, De verborum significatu s.v. Talentorum: "Atticum est sex milium denarium"
WORKING_DAYS = 312           # a denarius a day (Matthew 20:2), six days a week
ANTIPAS_TRIBUTE = 200        # Josephus, Antiquities 17.11.4: Perea and Galilee, yearly
HEIRS_TRIBUTE = 200 + 100 + 600  # the same chapter: Antipas, Philip, Archelaus
HEBREW_TALENT_DRACHMAS = 3_000 * 4  # Exodus 38:25-26 (3,000 shekels); Antiquities 3.8.2 (four drachmae)

COLS = 100                   # both grids are a hundred across, so a row of the lower grid is 100 denarii
CELL = 6
DOT = "#a89f8c"  # a denarius: plain silver-grey, quieter than the red row


def grid(x, y, rows, kind):
    """A grid of COLS x rows cells drawn with one pattern, so 10,000 squares cost one rect."""
    pid = f"p-{kind}"
    if kind == "talent":
        tile = (f'<rect x="0.5" y="0.5" width="{CELL - 1}" height="{CELL - 1}" fill="{GOLD_TINT}" '
                f'stroke="{GOLD_EDGE}" stroke-width="0.9"/>')
    else:
        tile = f'<circle cx="{CELL / 2}" cy="{CELL / 2}" r="{CELL / 2 - 1}" fill="{DOT}"/>'
    return [f'<defs><pattern id="{pid}" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse" '
            f'x="{x}" y="{y}">{tile}</pattern></defs>',
            f'<rect x="{x}" y="{y}" width="{COLS * CELL}" height="{rows * CELL}" fill="url(#{pid})" '
            f'stroke="{INK}" stroke-width="1.2"/>']


def callout(n, x, y, r=11, fill=PAPER):
    return [f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="1.6"/>',
            text(x, y + 4.5, str(n), 13, "middle", "bold")]


def two_debts_to_scale():
    years_big = round(TALENTS * DENARII_PER_TALENT / WORKING_DAYS, -3)
    months_small = FELLOW_DEBT / WORKING_DAYS * 12
    ratio = TALENTS * DENARII_PER_TALENT // FELLOW_DEBT
    talent_years = DENARII_PER_TALENT / WORKING_DAYS
    antipas_years = TALENTS // ANTIPAS_TRIBUTE
    heirs_years = TALENTS / HEIRS_TRIBUTE

    gx = (W - COLS * CELL) // 2
    out = []
    y = 40
    out += heading("Two debts, to scale", "Matthew 18:24, 28, reckoned from Festus, Josephus and Matthew 20:2",
                   y=y)
    y += 82

    # Upper grid: ten thousand talents.
    out.append(text(gx, y, f"The servant's debt: {TALENTS:,} talents", 17, weight="bold"))
    out.append(text(gx + COLS * CELL, y, "one square = one talent", 13, "end", fill=MUTED, italic=True))
    y += 12
    rows_big = TALENTS // COLS
    top = y
    out += grid(gx, top, rows_big, "talent")
    # Antipas' year: the bottom rows, coloured.
    a_rows = ANTIPAS_TRIBUTE // COLS
    ay = top + (rows_big - a_rows) * CELL
    out.append(f'<rect x="{gx}" y="{ay}" width="{COLS * CELL}" height="{a_rows * CELL}" fill="{BLUE}" '
               f'fill-opacity="0.55" stroke="{BLUE}" stroke-width="1.2"/>')
    # The three heirs' year: an outline round the bottom nine rows.
    h_rows = HEIRS_TRIBUTE // COLS
    hy = top + (rows_big - h_rows) * CELL
    out.append(f'<rect x="{gx - 3}" y="{hy - 1}" width="{COLS * CELL + 6}" height="{h_rows * CELL + 4}" '
               f'fill="none" stroke="{BLUE}" stroke-width="2"/>')
    # One talent, top left, in red.
    out.append(f'<rect x="{gx}" y="{top}" width="{CELL}" height="{CELL}" fill="{RED}"/>')
    out += callout(1, gx + 22, top + 18, fill=RED_TINT)
    out.append(f'<path d="M{gx + CELL} {top + CELL} L{gx + 14} {top + 11}" stroke="{RED}" stroke-width="1.5"/>')
    out += callout(2, gx + COLS * CELL - 20, ay - 18)
    out += callout(3, gx + COLS * CELL - 20, hy - 18)
    out += callout(4, gx + COLS * CELL / 2, top + rows_big * CELL / 2 - 40)
    y = top + rows_big * CELL + 18

    keys = [
        (1, f"One talent: {DENARII_PER_TALENT:,} denarii. \"The Attic is six thousand denarii\" "
            f"(Festus, De verborum significatu). At a denarius a day, about {talent_years:.0f} years of work.",
         False),
        (2, f"{ANTIPAS_TRIBUTE} talents: one year of the tax Galilee and Perea paid Antipas, who ruled "
            f"Galilee when Jesus told the story (Josephus, Antiquities 17.11.4). The whole grid is "
            f"{antipas_years} such years.", False),
        (3, f"{HEIRS_TRIBUTE} talents: one year of every tax paid to all three of Herod's heirs "
            f"(the same chapter). The debt is more than {int(heirs_years)} years of it.", False),
        (4, f"{TALENTS:,} talents: {TALENTS * DENARII_PER_TALENT:,} denarii, about {years_big:,.0f} "
            f"years of a labourer's days at {WORKING_DAYS} a year.", True),
    ]
    for n, line, dashed in keys:
        svg, h = node(gx + 26, y, COLS * CELL - 26, [(line, "body")], dashed=dashed, pad=7)
        out += svg
        out += callout(n, gx + 8, y + h / 2, fill=RED_TINT if n == 1 else PAPER)
        y += h + 8

    # The zoom: one talent opened out.
    y += 22
    out.append(f'<path d="M{gx + CELL / 2} {top + CELL} C{gx - 30} {top + 300} {gx - 30} {y - 60} '
               f'{gx} {y - 8}" fill="none" stroke="{RED}" stroke-width="1.5" stroke-dasharray="5 4"/>')
    out.append(text(gx, y, "Square 1 enlarged a hundred times: one talent", 17, weight="bold"))
    out.append(text(gx + COLS * CELL, y, "one dot = one denarius, a day's wage", 13, "end", fill=MUTED,
                    italic=True))
    y += 12
    rows_small = DENARII_PER_TALENT // COLS
    ztop = y
    out += grid(gx, ztop, rows_small, "denarius")
    out.append(f'<rect x="{gx}" y="{ztop}" width="{COLS * CELL}" height="{CELL}" fill="{RED}"/>')
    out += callout(5, gx + COLS * CELL / 2, ztop + 22, fill=RED_TINT)
    y = ztop + rows_small * CELL + 18
    svg, h = node(gx + 26, y, COLS * CELL - 26,
                  [(f"The fellow servant's debt: {FELLOW_DEBT} denarii, the first row of this one square. "
                    f"About {months_small:.0f} months of work (Matthew 18:28; 20:2).", "body")], pad=7)
    out += svg
    out += callout(5, gx + 8, y + h / 2, fill=RED_TINT)
    y += h + 24

    # The ratio and the Hebrew reckoning.
    svg, h = node(gx, y, COLS * CELL,
                  [(f"One debt is {ratio:,} times the other.", "red"),
                   ("Drawn at one scale, the hundred denarii is a sixtieth of one square among ten "
                    "thousand.", "body")], pad=10, centre=True)
    out += svg
    y += h + 10
    svg, h = node(gx, y, COLS * CELL,
                  [("By the Hebrew reckoning the sum doubles: a talent of 3,000 shekels (Exodus 38:25-26) "
                    f"at four drachmae a shekel (Antiquities 3.8.2) is {HEBREW_TALENT_DRACHMAS:,} drachmas.",
                    "muted")], dashed=True, pad=8, centre=True)
    out += svg
    y += h + 18
    out += key_solid_dashed(gx + 60, y, solid="Stated in a source", dashed="Reckoned from the sources")
    y += 62

    svg, h = closing(y, "“Should not you have had mercy on your fellow servant, as I had mercy on you?”",
                     "Matthew 18:33 (ESV)")
    out += svg
    y += h + 40

    desc = (f"Two grids to one scale. The upper grid is the servant's debt of {TALENTS:,} talents, a "
            f"hundred squares by a hundred, one square a talent. (1) One square, in red: one talent is "
            f"{DENARII_PER_TALENT:,} denarii (Festus), about {talent_years:.0f} years of work. (2) The bottom "
            f"two rows, in blue: {ANTIPAS_TRIBUTE} talents, one year of the tax Galilee and Perea paid "
            f"Antipas (Josephus, Antiquities 17.11.4); the whole grid is {antipas_years} such years. (3) The "
            f"bottom nine rows, outlined: {HEIRS_TRIBUTE} talents, one year of the tax paid to all three of "
            f"Herod's heirs. (4) The whole debt: {TALENTS * DENARII_PER_TALENT:,} denarii, about "
            f"{years_big:,.0f} years of work at {WORKING_DAYS} days a year. The lower grid opens out the "
            f"red square: {DENARII_PER_TALENT:,} dots, one denarius each. (5) Its first row, in red, is the "
            f"fellow servant's debt of {FELLOW_DEBT} denarii, about {months_small:.0f} months of work. One "
            f"debt is {ratio:,} times the other. Dashed: by the Hebrew reckoning, a talent of 3,000 "
            f"shekels at four drachmae, the sum doubles. Closing verse: Matthew 18:33.")
    return "\n".join(svg_open(y, "Two debts, to scale: ten thousand talents and a hundred denarii", desc)
                     + out + [credit(y), "</svg>"]) + "\n"


# three-tenses: every cell is (rows, dashed). Rows quote the ESV, checked against study-notes.db
# for the study; the references are the study's own.
STATIONS = [
    ("Before time", "Ephesians 1:4"),
    ("At the cross", "Romans 4:25"),
    ("When you believe", "Romans 5:1"),
    ("Through your life", "Romans 6:22"),
    ("When Christ appears", "Colossians 3:4"),
]
PERSONS = [("The Father", "radiance"), ("The Son", "cross"), ("The Spirit", "dove")]
CELLS = [
    [[("Chose you, “that we should be holy”", "body"), ("Ephesians 1:4", "ref")],
     [("“He chose us in him”", "quote"), ("Ephesians 1:4", "ref")],
     [("Foreknown by the Father, “in the sanctification of the Spirit”", "body"),
      ("1 Peter 1:2", "ref")]],
    [[("“Did not spare his own Son but gave him up for us all”", "quote"), ("Romans 8:32", "ref")],
     [("“Delivered up for our trespasses and raised for our justification”", "quote"),
      ("Romans 4:25", "ref")],
     None],
    [[("“It is God who justifies”", "quote"), ("Romans 8:33", "ref")],
     [("“Justified in Christ”, “sanctified in Christ Jesus”", "quote"),
      ("Galatians 2:17; 1 Corinthians 1:2", "ref")],
     [("“By the Spirit of our God”; “the Spirit of adoption”", "quote"),
      ("1 Corinthians 6:11; Romans 8:15", "ref")]],
    [[("Disciplines you, “that we may share his holiness”", "body"), ("Hebrews 12:10", "ref")],
     [("He is “he who sanctifies”", "body"), ("Hebrews 2:11", "ref")],
     [("“By the Spirit you put to death the deeds of the body”", "quote"), ("Romans 8:13", "ref")]],
    [[("“He who raised Christ Jesus… will also give life to your mortal bodies”", "quote"),
      ("Romans 8:11", "ref")],
     [("“Will transform our lowly body to be like his glorious body”", "quote"),
      ("Philippians 3:21", "ref")],
     [("“Through his Spirit who dwells in you”: the firstfruits now", "body"),
      ("Romans 8:11, 23", "ref")]],
]
# What the left column marks at each station: (label, gloss, reference, colour, tint)
WORDS = {
    2: [("JUSTIFIED", "once: the verdict", "Romans 5:1", RED, RED_TINT),
        ("SANCTIFIED", "once: set apart", "1 Corinthians 6:11", BLUE, BLUE_TINT)],
    3: [("SANCTIFIED", "growing: made holy", "Romans 6:22", BLUE, BLUE_TINT)],
    4: [("GLORIFIED", "once: body and all", "Colossians 3:4", GOLD_EDGE, GOLD_TINT)],
}
ADOPTION = [("Declared His child", "“The Spirit of adoption… ‘Abba! Father!’”", "Romans 8:15"),
            ("Raised as His child", "“He disciplines us for our good”", "Hebrews 12:10"),
            ("Revealed as His child", "“The revealing of the sons of God”", "Romans 8:19, 23")]


def three_tenses():
    out = []
    y = 40
    out += heading("Justified, sanctified, glorified",
                   "One salvation in three tenses: from the Father, in Christ, by the Spirit", y=y)
    y += 78

    x0, w0 = 30, 168            # the stations and the three words
    cw, gap = 156, 7            # the three persons
    cx = [x0 + w0 + 12 + i * (cw + gap) for i in range(3)]
    spine = x0 + 14

    # Column heads: the image Scripture gives each person, never a face.
    for (name, icon), x in zip(PERSONS, cx):
        out.append(pict(icon, x + cw / 2, y + 22, 40))
        out.append(text(x + cw / 2, y + 62, name.upper(), 14, "middle", "bold", spacing="1.5"))
    out.append(text(x0 + w0 / 2, y + 30, "WHEN", 14, "middle", "bold", spacing="1.5"))
    out.append(text(x0 + w0 / 2, y + 48, "and the three words", 13, "middle", fill=MUTED, italic=True))
    y += 78

    top = y
    row_mid = {}
    for i, (station, sref) in enumerate(STATIONS):
        # Height of the row is its tallest card, or the word markers if taller.
        built = []
        hmax = 0
        for j, rows in enumerate(CELLS[i]):
            if rows is None:
                built.append(None)
                continue
            svg, h = node(cx[j], y + 8, cw, rows, pad=8)
            built.append((svg, h))
            hmax = max(hmax, h)
        markers = WORDS.get(i, [])
        mh = 40 + 58 * len(markers)
        rh = max(hmax + 16, mh)
        if i % 2 == 0:
            out.append(f'<rect x="{x0 - 6}" y="{y}" width="{W - 2 * x0 + 12}" height="{rh}" '
                       f'fill="{GOLD_TINT}" fill-opacity="0.45"/>')
        for b in built:
            if b:
                out += b[0]
        # The station on the spine.
        out.append(f'<circle cx="{spine}" cy="{y + 18}" r="6" fill="{INK}"/>')
        out.append(text(spine + 14, y + 23, station, 14 if len(station) < 18 else 13, weight="bold"))
        my = y + 40
        for label, gloss, ref, colour, tint in markers:
            out.append(f'<rect x="{spine + 14}" y="{my}" width="{w0 - 30}" height="52" rx="5" '
                       f'fill="{tint}" stroke="{colour}" stroke-width="1.6"/>')
            out.append(text(spine + 22, my + 18, label, 13.5, weight="bold", fill=colour, spacing="1"))
            out.append(text(spine + 22, my + 33, gloss, 12.5))
            out.append(text(spine + 22, my + 46, ref, 11, fill=MUTED, italic=True))
            my += 58
        row_mid[i] = (y, rh)
        y += rh

    # The spine runs down the whole of time.
    out.append(f'<path d="M{spine} {top + 10} V{y - 6}" stroke="{INK}" stroke-width="2.2"/>')
    out.append(f'<path d="M{spine - 7} {y - 14} L{spine} {y} L{spine + 7} {y - 14} Z" fill="{INK}"/>')

    # The growing holiness: a wedge down the life row, narrow at faith, full at the appearing.
    ly, lh = row_mid[3]
    gx = spine + 2
    out.append(f'<path d="M{gx} {ly + 26} L{gx + 1} {ly + 26} L{gx + 9} {ly + lh} L{gx} {ly + lh} Z" '
               f'fill="{BLUE}" fill-opacity="0.75"/>')

    # Romans 8:30: glorified written in the same past tense as justified. A reading, so dashed.
    jy = row_mid[2][0] + 40 + 26
    gy = row_mid[4][0] + 40 + 26
    rx = x0 + 4
    out += arrow_path([(spine + 14, jy), (rx, jy), (rx, gy), (spine + 14, gy)], colour=GOLD_EDGE,
                      dashed=True, width=1.6, head=8)
    my = (jy + gy) / 2
    out.append(f'<g transform="translate({rx - 6} {my}) rotate(-90)">'
               + text(0, 0, "Romans 8:30: written as done", 11.5, "middle", fill=GOLD_EDGE, italic=True,
                      extra=f'stroke="{PAPER}" stroke-width="4" paint-order="stroke"') + '</g>')
    y += 34

    # Adoption: the Father's thread through all three.
    out += banner(W / 2, y, 330, "ADOPTED: THE FATHER'S THREAD", fill=INK)
    y += 42
    aw, ag = 200, 26
    ax0 = (W - (3 * aw + 2 * ag)) / 2
    hs = []
    for k, (title, quote, ref) in enumerate(ADOPTION):
        svg, h = node(ax0 + k * (aw + ag), y, aw, [(title, "title"), (quote, "quote"), (ref, "ref")],
                      pad=9, min_h=96, centre=True, stroke=GOLD_EDGE, sw=1.8)
        out += svg
        hs.append(h)
        if k:
            ax = ax0 + k * (aw + ag)
            out += arrow(ax - ag + 3, y + 48, ax - 3, y + 48, colour=GOLD_EDGE, head=8)
    y += max(hs) + 16
    out.append(text(W / 2, y + 4, "υἱοθεσία (huiothesia), adoption as sons: Romans 8:15 at faith, Romans 8:23 at the end",
                    12.5, "middle", fill=MUTED, italic=True))
    y += 30
    out += key_solid_dashed(150, y, "Stated in the text", "The study's reading of a text")
    y += 64
    svg, h = closing(y, "“Those whom he called he also justified, and those whom he justified he also glorified.”",
                     "Romans 8:30 (ESV)")
    out += svg
    y += h + 40

    desc = ("A chart of one salvation in three tenses. Time runs down through five stations: before time, "
            "at the cross, when you believe, through your life, and when Christ appears. The left column marks "
            "the three words: justified, once, when you believe (Romans 5:1); sanctified, once, set apart when "
            "you believe (1 Corinthians 6:11), and then growing through your life (Romans 6:22); glorified, "
            "once, body and all, when Christ appears (Colossians 3:4). A dashed arrow joins justified to "
            "glorified: Romans 8:30 writes the future glory in the same past tense. Three columns give what "
            "the Father, the Son and the Spirit do at each station. Before time: the Father chose you to be "
            "holy (Ephesians 1:4), in the Son (Ephesians 1:4), foreknown, in the sanctification of the Spirit "
            "(1 Peter 1:2). At the cross: the Father did not spare His Son (Romans 8:32); the Son was "
            "delivered up and raised for our justification (Romans 4:25). When you believe: it is God who "
            "justifies (Romans 8:33); justified in Christ and sanctified in Christ Jesus (Galatians 2:17; "
            "1 Corinthians 1:2); by the Spirit of our God, the Spirit of adoption (1 Corinthians 6:11; Romans "
            "8:15). Through your life: the Father disciplines you to share His holiness (Hebrews 12:10); the "
            "Son is he who sanctifies (Hebrews 2:11); by the Spirit you put to death the deeds of "
            "the body (Romans 8:13). When Christ appears: the Father gives life to your mortal bodies (Romans "
            "8:11); the Son will transform our lowly body to be like His glorious body (Philippians 3:21); through His "
            "Spirit, the firstfruits now (Romans 8:11, 23). Below, adoption as the Father's thread: declared His "
            "child (Romans 8:15), raised as His child (Hebrews 12:10), revealed as His child (Romans 8:19, 23). "
            "Closing verse: Romans 8:30.")
    return "\n".join(svg_open(y, "Justified, sanctified, glorified: one salvation in three tenses", desc)
                     + out + [credit(y), "</svg>"]) + "\n"


def clay_picture(kind, cid):
    """One state of the clay in a 168 x 132 window; the ground line is at y = 112."""
    sky, ground = {"over": ("#d9d3c6", "#b9a88c"), "smashed": ("#b9b2ae", "#a89a80"),
                   "dust": ("#dcd6c8", "#cbb98c"), "light": ("#f6ead0", "#dccb98")}[kind]
    out = [f'<clipPath id="{cid}"><rect width="168" height="132" rx="5"/></clipPath><g clip-path="url(#{cid})">'
           f'<rect width="168" height="132" fill="{sky}"/><path d="M0 104 Q84 97 168 104 V132 H0 Z" fill="{ground}"/>']
    vessel = comic._vessel()
    if kind == "over":
        # The vessel stood on its mouth: "You have turned things upside down" (Isaiah 29:16).
        out.append(f'<g transform="translate(84 116) scale(1.9 -1.9) translate(0 61)">{vessel}</g>')
    elif kind == "smashed":
        out.append(comic.prop_flask_smashed(80, 104, 1.32))
    elif kind == "dust":
        # Going back to dust from one side: whole on the left, grains on the right (Job 10:9).
        out.append(f'<clipPath id="{cid}d"><path d="M0 0 H96 L90 20 L99 34 L88 50 L98 66 L86 82 L95 98 L84 132 H0 Z"/></clipPath>'
                   f'<g clip-path="url(#{cid}d)"><g transform="translate(84 165) scale(1.9)">{vessel}</g></g>')
        rnd = random.Random(10)  # seeded, so the plate is the same on every run
        for k in range(120):
            # falling grains: close to the break at the top, spreading as they drop
            v = rnd.random()
            gx, gy = 93 + abs(rnd.gauss(0, 5 + 15 * v)), 50 + 64 * v
            out.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="{rnd.uniform(0.7, 2.1):.1f}" fill="{comic.CLAY if k % 3 else comic.CLAY_DARK}"/>')
        out.append(f'<path d="M84 116 Q112 98 146 116 Z" fill="{comic.CLAY}" stroke="{comic.CLAY_DARK}" stroke-width="1"/>')
    else:
        out.append(comic.prop_wheel_light(84, 120, 1.42))
    return "".join(out) + (f'</g><rect width="168" height="132" rx="5" fill="none" stroke="{INK}" stroke-width="1.6"/>')


# kind, the clay, who, what it says [(quote, ref)], what comes next (lead, quote, ref), dashed
ANSWERS = [
    ("over", "The clay that judges", "Israel, in Isaiah 29 and 45",
     [("“He has no understanding”", "Isaiah 29:16"), ("“What are you making?”", "Isaiah 45:9")],
     ("God teaches it.", "“the wayward in spirit will come to understanding, and those who grumble will accept instruction.”",
      "Isaiah 29:24"), False),
    ("smashed", "The clay that refuses", "Judah, warned at the potter’s house",
     [("“It is hopeless. We will follow our own plans”", "Jeremiah 18:12")],
     ("It is broken.", "“like one shatters a potter’s jar that can never again be repaired.”", "Jeremiah 19:11"), False),
    ("dust", "The clay that hurts", "Job, in his grief",
     [("“Your hands shaped me and altogether formed me. Would You now turn and destroy me?”", "Job 10:8")],
     ("God answers him.", "“My servant Job”", "Job 38:1; 42:7"), False),
    ("light", "The clay that prays", "Israel, after judgment",
     [("“You are our Father; we are the clay, and You are the potter”", "Isaiah 64:8")],
     ("The Potter reworks the clay that turns.", "“so he formed it into another vessel”", "Jeremiah 18:4, 8"), True),
]


def how_the_clay_answers():
    out = ['<defs><radialGradient id="comic-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#f6e2a0" stop-opacity="0.9"/>'
           '<stop offset="1" stop-color="#f6e2a0" stop-opacity="0"/></radialGradient></defs>']
    out += heading("How the clay answers", "Four ways the clay speaks to its Maker", y=50)
    px, sx, nx, cw = 36, 218, 466, 218
    y = 112
    out += banner(sx + cw / 2, y, cw - 20, "What it says", fill=INK)
    out += banner(nx + cw / 2, y, cw - 20, "What comes next", fill=GOLD_EDGE)
    y += 36
    for i, (kind, title, who, said, (lead, quote, ref), dashed) in enumerate(ANSWERS):
        out.append(text(px, y + 16, title, 18, weight="bold"))
        out.append(text(W - 36, y + 16, who, 13.5, "end", fill=MUTED, italic=True))
        y += 28
        said_rows = [r for k, (q, rf) in enumerate(said) for r in ([("\u00a0", "gap")] if k else []) + [(q, "say"), (rf, "ref")]]
        next_rows = [(lead, "title"), (quote, "say"), (ref, "ref")]
        left, lh = node(sx, y, cw, said_rows, min_h=132)
        right, rh = node(nx, y, cw, next_rows, dashed=dashed, min_h=132, stroke=GOLD_EDGE)
        h = max(lh, rh)
        if lh != rh:
            left, _ = node(sx, y, cw, said_rows, min_h=h)
            right, _ = node(nx, y, cw, next_rows, dashed=dashed, min_h=h, stroke=GOLD_EDGE)
        out.append(f'<g transform="translate({px} {y + (h - 132) / 2:.1f})">{clay_picture(kind, f"clay{i}")}</g>')
        out += left + right + arrow(sx + cw + 4, y + h / 2, nx - 4, y + h / 2, colour=GOLD_EDGE, width=3, head=12, dashed=dashed)
        y += h + 22
        if i < len(ANSWERS) - 1:
            out.append(f'<path d="M{px} {y - 8} H{W - 36}" stroke="{GOLD_EDGE}" stroke-width="0.7" opacity="0.6"/>')
            y += 6
    y += 4
    out += key_solid_dashed(px, y, "Next in the same book", "Jeremiah’s wheel set beside Isaiah’s prayer: this study’s reading")
    y += 62
    c, ch = closing(y, "“Just like clay in the potter’s hand, so are you in My hand”", "Jeremiah 18:6")
    out += c
    y += ch + 8
    out.append(text(W / 2, y + 6, "Scripture quotations: BSB", 12, "middle", fill=MUTED))
    y += 48
    desc = ("Four rows. Each has a picture of a clay vessel, what the clay says to its Maker, and what comes next. "
            "1: The clay that judges, Israel in Isaiah 29 and 45, a vessel turned upside down. It says: He has no "
            "understanding (Isaiah 29:16) and What are you making? (Isaiah 45:9). God teaches it: the wayward in spirit will come "
            "to understanding, and those who grumble will accept instruction (Isaiah 29:24). "
            "2: The clay that refuses, Judah warned at the potter's house, a flask smashed to pieces. It says: It is hopeless. We "
            "will follow our own plans (Jeremiah 18:12). It is broken, like one shatters a potter's jar that can never again be "
            "repaired (Jeremiah 19:11). "
            "3: The clay that hurts, Job in his grief, a vessel crumbling to dust on one side. He says: Your hands shaped me and "
            "altogether formed me. Would You now turn and destroy me? (Job 10:8). God answers him: My servant Job "
            "(Job 38:1; 42:7). "
            "4: The clay that prays, Israel after judgment, a sound vessel on the wheel in gold light with no potter drawn. It says: "
            "You are our Father; we are the clay, and You are the potter (Isaiah 64:8). The Potter reworks the clay that turns: so "
            "he formed it into another vessel (Jeremiah 18:4, 8); this link is dashed, because setting Jeremiah's wheel beside "
            "Isaiah's prayer is this study's reading. Closing verse: Jeremiah 18:6.")
    return "\n".join(svg_open(round(y), "How the clay answers: four ways the clay speaks to its Maker", desc)
                     + out + [credit(round(y)), "</svg>"]) + "\n"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("two-debts-to-scale", two_debts_to_scale), ("three-tenses", three_tenses),
                     ("how-the-clay-answers", how_the_clay_answers)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print(f"wrote {OUT / name}.svg")


if __name__ == "__main__":
    main()
