"""Draw the plates for last-things/ezekiels-temple.md, in the Larkin hand of utils/lib/larkin.py.

    python3 utils/build_ezekiel_temple_graphics.py                     # all of them
    python3 utils/build_ezekiel_temple_graphics.py route-of-the-glory

route-of-the-glory is a relationship plate: the glory's departure (Ezekiel 8-11) and return
(Ezekiel 43-44) drawn on one west-to-east profile of the temple, the city and the mountain east of
it, with the road Jesus walked beneath. Ezekiel's stages are solid because the text states them; the
Jesus panel is dashed because its link to Ezekiel is a pattern no New Testament writer draws.

ezekiels-river is an imagery plate of Ezekiel 47:1-12, every detail numbered against its verse, with
the depth strip (ankle, knee, waist, swimming, at each thousand cubits) and Revelation 22:1-2 beside it.

The rest answer the author's question "why so much detail?" and set the house beside the others:
house-measured (the plan from GATE_RUN, HOUSE_RUN and the axis runs, with their sums asserted),
going-in (the steps and who comes how near), holy-and-common (the land in rings down to the inner
room), abominations-answered (Ezekiel 8 beside the plan), who-builds-it (verse counts read from
bible-text.db), houses-at-one-scale, two-cities (Ezekiel 48 beside Revelation 21), and
dwellings-across-the-ages (every house on the eight days, its dates read from docs/data/chronology.json).
The measures follow the Hebrew. Where its own figures disagree (40:49's 11 against 41:13's 100; 42:16-19's
"reeds" against 40:5-41:14 and 42:20), the plates say which is drawn and why, and draw the reading dashed.
"""

import datetime
import json
import math
import sys
from pathlib import Path

from lib.pictos import pict
from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT, BLUE,
                        BLUE_TINT, EARTH_TINT, HALO, text, svg_open, heading, arrow_head, credit, width_of,
                        wrap, arrow, closing, node, key_solid_dashed, rows_height)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "last-things"

WATER = "#5b7fa6"
WATER_DEEP = "#2f557f"
SALT = "#f4f1e6"
LEAF = "#5f7d3a"
LEAF_DARK = "#3f5a24"
SKY_TOP = "#f3e6c4"
SKY_LOW = "#fbf3df"
HILL = "#d9c59b"
HILL_DARK = "#b9a173"
DEAD_SEA = "#7fa3b8"


def lines_at(x, y, rows, size=13, lh=17, anchor="start", **kw):
    return [text(x, y + i * lh, r, size, anchor, **kw) for i, r in enumerate(rows)]


def callout(n, x, y, r=11, fill=INK, ink=PAPER):
    return [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{PAPER}" stroke-width="1.5"/>',
            text(x, y + r * 0.42, str(n), r * 1.15, "middle", "bold", fill=ink)]


def person(cx, base, s=1.0, fill=INK):
    """A stick figure standing on (cx, base)."""
    return (f'<g stroke="{fill}" stroke-width="{2 * s:.1f}" fill="none" stroke-linecap="round">'
            f'<circle cx="{cx}" cy="{base - 26 * s:.1f}" r="{5 * s:.1f}" fill="{fill}"/>'
            f'<path d="M{cx} {base - 21 * s:.1f} V{base - 9 * s:.1f} M{cx - 7 * s:.1f} {base - 17 * s:.1f} '
            f'H{cx + 7 * s:.1f} M{cx} {base - 9 * s:.1f} L{cx - 5 * s:.1f} {base} M{cx} {base - 9 * s:.1f} '
            f'L{cx + 5 * s:.1f} {base}"/></g>')


def wave(x0, x1, y, amp=3, period=16, colour="#ffffff", width=1.4, opacity=0.6):
    d, x = [f"M{x0:.1f} {y:.1f}"], x0
    while x + period <= x1:
        d.append(f"q{period / 4} {-amp} {period / 2} 0 t{period / 2} 0")
        x += period
    return (f'<path d="{" ".join(d)}" fill="none" stroke="{colour}" stroke-width="{width}" '
            f'opacity="{opacity}"/>')


def tree(cx, base, h=34, s=1.0):
    return (f'<path d="M{cx} {base} V{base - h * 0.45 * s:.1f}" stroke="#6b4a2a" stroke-width="{2.4 * s:.1f}"/>'
            f'<circle cx="{cx}" cy="{base - h * 0.62 * s:.1f}" r="{h * 0.3 * s:.1f}" fill="{LEAF}" '
            f'stroke="{LEAF_DARK}" stroke-width="1"/>'
            f'<circle cx="{cx - h * 0.16 * s:.1f}" cy="{base - h * 0.5 * s:.1f}" r="{h * 0.2 * s:.1f}" fill="{LEAF}"/>'
            f'<circle cx="{cx + h * 0.17 * s:.1f}" cy="{base - h * 0.52 * s:.1f}" r="{h * 0.21 * s:.1f}" fill="{LEAF}"/>'
            f'<circle cx="{cx + 3 * s:.1f}" cy="{base - h * 0.66 * s:.1f}" r="{2.2 * s:.1f}" fill="#c4471c"/>'
            f'<circle cx="{cx - 6 * s:.1f}" cy="{base - h * 0.55 * s:.1f}" r="{2.2 * s:.1f}" fill="#c4471c"/>')


def temple(x, base, s=1.0, fill=CARD):
    """The house in profile: a raised hall with its porch to the east (right)."""
    w, hh = 74 * s, 46 * s
    return [f'<rect x="{x:.1f}" y="{base - hh:.1f}" width="{w:.1f}" height="{hh:.1f}" fill="{fill}" stroke="{INK}" stroke-width="1.6"/>',
            f'<rect x="{x + w:.1f}" y="{base - hh * 0.72:.1f}" width="{14 * s:.1f}" height="{hh * 0.72:.1f}" fill="{fill}" stroke="{INK}" stroke-width="1.4"/>',
            f'<path d="M{x - 4 * s:.1f} {base - hh:.1f} H{x + w + 4 * s:.1f}" stroke="{INK}" stroke-width="2"/>']


def gate(x, base, shut=False, s=1.0):
    gw, gh = 34 * s, 40 * s
    out = [f'<rect x="{x - gw / 2:.1f}" y="{base - gh:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.5"/>',
           f'<path d="M{x - gw / 2 + 7 * s:.1f} {base} V{base - gh + 16 * s:.1f} a{gw / 2 - 7 * s:.1f} {gw / 2 - 7 * s:.1f} 0 0 1 {gw - 14 * s:.1f} 0 V{base}" '
           f'fill="{INK if shut else PAPER}" stroke="{INK}" stroke-width="1.2"/>']
    if shut:
        out.append(f'<path d="M{x - 8 * s:.1f} {base - 12 * s:.1f} H{x + 8 * s:.1f}" stroke="{GOLD}" stroke-width="2.5"/>')
    return out


# ---------------------------------------------------------------------------------------------
# 1. The route of the glory

ROUTE_OUT = [  # Ezekiel 8-11: (stop label, reference, x on the profile)
    ("From the cherub to the threshold", "Ezekiel 9:3; 10:4", 150),
    ("Out to the east gate", "Ezekiel 10:18-19", 265),
    ("Stood on the mountain east of the city", "Ezekiel 11:22-23", 560),
]
ROUTE_IN = [  # Ezekiel 43-44
    ("Comes from the east, “like the sound of many waters”", "Ezekiel 43:2", 655),
    ("Enters by the gate facing east", "Ezekiel 43:4", 265),
    ("Fills the house: “the place of my throne”", "Ezekiel 43:5-7", 150),
    ("The east gate shut: “the LORD… has entered by it”", "Ezekiel 44:1-2", 265),
]
JESUS_ROAD = [
    ("Comes down the Mount of Olives and weeps over the city", "Luke 19:37, 41-44"),
    ("“Your house is left to you desolate… until you say…”", "Matthew 23:38-39"),
    ("Leaves the temple and sits on the Mount of Olives", "Matthew 24:1-3"),
    ("Taken up from “the mount called Olivet”", "Acts 1:9-12"),
    ("“His feet shall stand on the Mount of Olives”", "Zechariah 14:4"),
]


def profile(y0, scale=1.0, label=True):
    """Temple, east gate, city wall, the Kidron, the mountain: west (left) to east (right)."""
    g = y0
    out = [f'<path d="M30 {g} H330 Q370 {g} 400 {g + 26 * scale:.1f} Q430 {g + 40 * scale:.1f} 460 {g + 26 * scale:.1f} '
           f'Q520 {g - 70 * scale:.1f} 570 {g - 82 * scale:.1f} Q630 {g - 76 * scale:.1f} 690 {g - 30 * scale:.1f} V{g + 60 * scale:.1f} H30 Z" '
           f'fill="{HILL}" stroke="{HILL_DARK}" stroke-width="1.4"/>']
    for x in range(150, 690, 24):  # olive trees on the slope
        if 470 < x < 680:
            yy = g - 70 * scale * (1 - abs(x - 570) / 130) if abs(x - 570) < 130 else g
            out.append(f'<circle cx="{x}" cy="{yy - 5:.1f}" r="5" fill="#8a9a5b" opacity="0.8"/>')
    out += temple(113, g, 1.0)
    out += gate(265, g)
    out.append(f'<rect x="322" y="{g - 30}" width="14" height="30" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.2"/>')
    if label:
        out.append(text(150, g + 22, "the house", 12, "middle", italic=True, fill=MUTED))
        out.append(text(265, g + 22, "east gate", 12, "middle", italic=True, fill=MUTED))
        out.append(text(329, g + 22, "city wall", 11.5, "middle", italic=True, fill=MUTED))
        out.append(text(430, g + 56 * scale, "Kidron", 11.5, "middle", italic=True, fill=MUTED))
        out.append(text(468, g - 52 * scale, "the mountain east of the city", 12, "end", italic=True, fill=INK))
        out.append(text(468, g - 52 * scale + 15, "named in Zechariah 14:4:", 11.5, "end", italic=True, fill=MUTED))
        out.append(text(468, g - 52 * scale + 29, "the Mount of Olives", 11.5, "end", italic=True, fill=MUTED))
    out.append(text(40, g + 48 * scale, "WEST", 11, weight="bold", fill=MUTED, spacing="2"))
    out.append(text(680, g + 48 * scale, "EAST", 11, "end", weight="bold", fill=MUTED, spacing="2"))
    return out


def route_of_the_glory():
    h = 1500
    out = svg_open(
        h,
        "The route of the glory",
        "A plate in three parts on one west-to-east profile of the temple, its east gate, the city wall, "
        "the Kidron valley and the mountain east of the city. Above, Ezekiel 8-11, drawn solid: the glory "
        "goes from the cherub to the threshold (Ezekiel 9:3; 10:4), out to the east gate (Ezekiel "
        "10:18-19), and stands on the mountain east of the city (Ezekiel 11:22-23). In the middle, "
        "Ezekiel 43-44, drawn solid: the glory comes from the east with a sound like many waters "
        "(Ezekiel 43:2), enters by the east gate (Ezekiel 43:4), fills the house, the place of the LORD's "
        "throne (Ezekiel 43:5-7), and the east gate is shut because the LORD has entered by it (Ezekiel "
        "44:1-2). Zechariah 14:4 names the mountain: the Mount of Olives. Below, in a dashed frame "
        "because no New Testament writer draws the link, the road Jesus walked: down the Mount of Olives "
        "weeping over the city (Luke 19:37, 41-44), 'your house is left to you desolate' (Matthew "
        "23:38-39), out of the temple to the Mount of Olives (Matthew 24:1-3), taken up from Olivet (Acts "
        "1:9-12), and his feet standing on the Mount of Olives (Zechariah 14:4). The plate closes with "
        "Ezekiel 43:7.",
    )
    out.append('<defs><linearGradient id="rg-sky" x1="0" y1="0" x2="0" y2="1">'
               f'<stop offset="0" stop-color="{SKY_TOP}"/><stop offset="1" stop-color="{SKY_LOW}"/></linearGradient>'
               '<radialGradient id="rg-glow" cx="0.5" cy="0.5" r="0.5">'
               '<stop offset="0" stop-color="#fff6d0" stop-opacity="1"/>'
               f'<stop offset="0.5" stop-color="{GOLD}" stop-opacity="0.75"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    out += heading("The Route of the Glory", "Ezekiel 8-11 and 43-44, and the road Jesus walked")

    def panel(y, label, hh, dashed=False):
        dash = ' stroke-dasharray="7 5"' if dashed else ""
        return [text(30, y - 10, label, 13, weight="bold", fill=MUTED, spacing="1.5"),
                f'<rect x="30" y="{y}" width="660" height="{hh}" rx="4" fill="url(#rg-sky)" stroke="{INK}" stroke-width="1.8"{dash}/>']

    def glow(x, y, r=16):
        return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#rg-glow)"/>'

    # A. The glory goes out.
    ay = 130
    out += panel(ay, "EZEKIEL 8-11 · THE GLORY GOES OUT (592 BC)", 250)
    g = ay + 200
    out += profile(g)
    path = [(150, g - 70), (265, g - 80), (560, g - 150)]
    out.append(f'<path d="M{path[0][0]} {path[0][1]} Q205 {g - 120} {path[1][0]} {path[1][1]} '
               f'Q420 {g - 175} {path[2][0]} {path[2][1]}" fill="none" stroke="{GOLD_EDGE}" stroke-width="3.5"/>')
    out.append(arrow_head(path[2][0], path[2][1], -8, 12, GOLD_EDGE))
    for i, (x, y) in enumerate(path):
        out.append(glow(x, y, 18))
        out += callout(i + 1, x, y - 24)

    # B. The glory comes back.
    by = ay + 300
    out += panel(by, "EZEKIEL 43-44 · THE GLORY COMES BACK (573 BC)", 250)
    g2 = by + 200
    out += profile(g2)
    out.append(f'<path d="M680 {g2 - 150} Q600 {g2 - 190} 470 {g2 - 130} Q360 {g2 - 82} 285 {g2 - 72}" '
               f'fill="none" stroke="{GOLD_EDGE}" stroke-width="3.5"/>')
    out.append(f'<path d="M245 {g2 - 66} Q205 {g2 - 64} 170 {g2 - 60}" fill="none" stroke="{GOLD_EDGE}" stroke-width="3.5"/>')
    out.append(arrow_head(170, g2 - 60, 180, 12, GOLD_EDGE))
    for k in range(3):  # "the sound of many waters"
        out.append(f'<path d="M{652 - k * 10} {g2 - 182 + k * 6} q-8 10 0 20" fill="none" stroke="{BLUE}" '
                   f'stroke-width="1.4" opacity="{0.8 - k * 0.2:.1f}"/>')
    out.append(f'<rect x="113" y="{g2 - 46}" width="88" height="46" fill="{GOLD}" opacity="0.35"/>')
    out.append(glow(150, g2 - 60, 34))
    out += gate(265, g2, shut=True)
    for i, (x, y) in enumerate([(655, g2 - 150), (265, g2 - 78), (150, g2 - 60), (265, g2 - 2)]):
        out += callout(i + 4, x + (22 if i == 3 else 0), y - (24 if i < 3 else 30))

    # Key for A and B.
    ky = by + 286
    rows = [(n + 1, s, r) for n, (s, r, _) in enumerate(ROUTE_OUT)] + \
           [(n + 4, s, r) for n, (s, r, _) in enumerate(ROUTE_IN)]
    for i, (n, s, ref) in enumerate(rows):
        y = ky + i * 23
        out += callout(n, 44, y - 4, r=9)
        out.append(text(62, y, s, 13))
        out.append(text(690, y, ref, 12, "end", italic=True, fill=MUTED))

    # C. The road Jesus walked: a pattern, so dashed.
    cy = ky + len(rows) * 23 + 46
    out += panel(cy, "A PATTERN · THE ROAD JESUS WALKED", 240, dashed=True)
    g3 = cy + 190
    out += profile(g3, scale=0.8, label=False)
    stops = [(505, g3 - 34), (165, g3 - 58), (548, g3 - 62), (600, g3 - 160), (612, g3 - 64)]
    out.append(f'<path d="M{stops[0][0]} {stops[0][1]} Q330 {g3 - 110} {stops[1][0]} {stops[1][1]}" fill="none" '
               f'stroke="{BLUE}" stroke-width="2.4" stroke-dasharray="6 4"/>')
    out.append(arrow_head(stops[1][0], stops[1][1], 170, 10, BLUE))
    out.append(f'<path d="M190 {g3 - 70} Q380 {g3 - 170} {stops[2][0] - 6} {stops[2][1] - 6}" fill="none" '
               f'stroke="{BLUE}" stroke-width="2.4" stroke-dasharray="6 4"/>')
    out.append(arrow_head(stops[2][0] - 6, stops[2][1] - 6, 45, 10, BLUE))
    out.append(f'<path d="M{stops[2][0] + 10} {stops[2][1] - 12} L{stops[3][0]} {stops[3][1] + 10}" stroke="{BLUE}" '
               f'stroke-width="2.4" stroke-dasharray="6 4"/>')
    out.append(arrow_head(stops[3][0], stops[3][1] + 10, -70, 10, BLUE))
    out.append(f'<path d="M{stops[3][0] + 14} {stops[3][1] + 6} Q650 {g3 - 120} {stops[4][0] + 2} {stops[4][1] - 6}" '
               f'fill="none" stroke="{BLUE}" stroke-width="2.4" stroke-dasharray="2 5"/>')
    out.append(arrow_head(stops[4][0] + 2, stops[4][1] - 6, 110, 10, BLUE))
    for i, (x, y) in enumerate(stops):
        out += callout(chr(65 + i), x + (16 if i in (2, 4) else 0), y - 18, fill=BLUE)
    ky2 = cy + 268
    for i, (s, ref) in enumerate(JESUS_ROAD):
        y = ky2 + i * 23
        out += callout(chr(65 + i), 44, y - 4, r=9, fill=BLUE)
        out.append(text(62, y, s, 13))
        out.append(text(690, y, ref, 12, "end", italic=True, fill=MUTED))
    ny = ky2 + len(JESUS_ROAD) * 23 + 6
    out.append(f'<path d="M34 {ny - 4} h22" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    out += lines_at(62, ny, ["Dashed: the events are stated; their link to Ezekiel 11:23 and 43:2 is a pattern no",
                             "New Testament writer draws. E is still to come."], 12.5, italic=True, fill=MUTED)

    # Close on the theology.
    fy = ny + 62
    out.append(f'<path d="M{W / 2 - 150} {fy - 26} H{W / 2 + 150}" stroke="{INK}" stroke-width="0.8"/>')
    out += lines_at(W / 2, fy, ["“This is the place of my throne and the place of the soles of my feet,",
                                "where I will dwell in the midst of the people of Israel forever.”"],
                    15, 20, anchor="middle", italic=True)
    out.append(text(W / 2, fy + 46, "Ezekiel 43:7, ESV", 12.5, "middle", fill=MUTED))
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 2. Ezekiel's river

DEPTHS = [  # (cubits, depth word, verse, water level as a share of a standing figure's height)
    (1000, "ankle-deep", "Ezekiel 47:3", 0.08),
    (2000, "knee-deep", "Ezekiel 47:4", 0.3),
    (3000, "waist-deep", "Ezekiel 47:4", 0.55),
    (4000, "deep enough to swim in", "Ezekiel 47:5", 1.25),
]
RIVER_KEY = [
    ("“water was issuing from below the threshold of the temple toward the east”", "Ezekiel 47:1"),
    ("A thousand cubits: “it was ankle-deep”", "Ezekiel 47:3"),
    ("Two thousand: “it was knee-deep”", "Ezekiel 47:4"),
    ("Three thousand: “it was waist-deep”", "Ezekiel 47:4"),
    ("Four thousand: “deep enough to swim in, a river that could not be passed through”", "Ezekiel 47:5"),
    ("“very many trees on the one side and on the other” · “their leaves for healing”", "Ezekiel 47:7, 12"),
    ("“goes down into the Arabah, and enters the sea… the water will become fresh”", "Ezekiel 47:8"),
    ("“Fishermen will stand beside the sea. From Engedi to Eneglaim”", "Ezekiel 47:10"),
    ("“its swamps and marshes will not become fresh; they are to be left for salt”", "Ezekiel 47:11"),
]


def ezekiels_river():
    h = 1560
    out = svg_open(
        h,
        "Ezekiel's river",
        "An illustrated plate of Ezekiel 47:1-12. Above, a scene from the temple on its mountain down to "
        "the Dead Sea, with numbered callouts: 1, water issues from below the threshold toward the east "
        "(Ezekiel 47:1); 2 to 5, at each thousand cubits the river is ankle-deep, knee-deep, waist-deep, "
        "and then deep enough to swim in, a river that cannot be crossed (Ezekiel 47:3-5); 6, very many "
        "trees on both banks, with fruit every month and leaves for healing (Ezekiel 47:7, 12); 7, the "
        "river goes down into the Arabah and the sea becomes fresh (Ezekiel 47:8); 8, fishermen spread "
        "nets from Engedi to Eneglaim (Ezekiel 47:10); 9, the swamps and marshes are left for salt "
        "(Ezekiel 47:11). A dashed note says the river's course is not mapped and Eneglaim's site is not "
        "known. Below, a strip shows the four depths on a standing figure at 1,000, 2,000, 3,000 and "
        "4,000 cubits. Beside it, Revelation 22:1-2: the river of the water of life from the throne of "
        "God and of the Lamb, the tree of life on either side, and no sea (Revelation 21:1). The plate "
        "closes with Ezekiel 47:9: everything will live where the river goes.",
    )
    out.append('<defs>'
               '<linearGradient id="er-sky" x1="0" y1="0" x2="0" y2="1">'
               '<stop offset="0" stop-color="#f6d995"/><stop offset="0.55" stop-color="#fbeccb"/>'
               f'<stop offset="1" stop-color="{SKY_LOW}"/></linearGradient>'
               '<linearGradient id="er-water" x1="0" y1="0" x2="1" y2="1">'
               f'<stop offset="0" stop-color="#8fb3d1"/><stop offset="1" stop-color="{WATER_DEEP}"/></linearGradient>'
               '<linearGradient id="er-sea" x1="0" y1="0" x2="0" y2="1">'
               f'<stop offset="0" stop-color="{DEAD_SEA}"/><stop offset="1" stop-color="{WATER_DEEP}"/></linearGradient>'
               '<radialGradient id="er-glow" cx="0.5" cy="0.5" r="0.5">'
               '<stop offset="0" stop-color="#fff8dc" stop-opacity="1"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient>'
               '<clipPath id="er-scene"><rect x="30" y="130" width="660" height="520" rx="4"/></clipPath>'
               '</defs>')
    out += heading("Ezekiel’s River", "Ezekiel 47:1-12, from the threshold to the sea")

    x0, x1, top, bot = 30, 690, 130, 650
    out.append('<g clip-path="url(#er-scene)">')
    out.append(f'<rect x="{x0}" y="{top}" width="{x1 - x0}" height="{bot - top}" fill="url(#er-sky)"/>')
    # The mountain the house stands on (Ezekiel 40:2), falling east to the Arabah.
    out.append(f'<path d="M30 300 Q110 230 200 250 Q300 280 380 380 Q470 470 560 500 Q630 520 690 520 V650 H30 Z" '
               f'fill="{HILL}" stroke="{HILL_DARK}" stroke-width="1.5"/>')
    out.append(f'<path d="M30 360 Q160 330 260 380 Q360 440 460 520 Q540 570 690 580 V650 H30 Z" '
               f'fill="{HILL_DARK}" opacity="0.45"/>')
    out.append(f'<circle cx="150" cy="210" r="90" fill="url(#er-glow)"/>')
    out += temple(108, 252, 1.0)
    # The sea, healed, with the marshes left for salt along its southern edge.
    out.append(f'<path d="M470 560 Q560 528 690 530 V650 H440 Q440 600 470 560 Z" fill="url(#er-sea)"/>')
    for yy in (560, 580, 602, 624):
        out.append(wave(470 if yy > 570 else 520, 688, yy, colour="#ffffff", opacity=0.45))
    out.append(f'<path d="M440 650 Q450 615 476 600 Q470 630 500 650 Z" fill="{SALT}" stroke="#d8d0b8" stroke-width="1"/>')
    for sx, sy in [(452, 636), (466, 624), (480, 642), (458, 646)]:
        out.append(f'<circle cx="{sx}" cy="{sy}" r="1.6" fill="#c9bfa4"/>')
    # The river: a thread at the threshold, widening at each thousand cubits.
    river = [(190, 250, 2), (240, 290, 6), (300, 345, 12), (360, 400, 20), (420, 470, 32), (480, 548, 44)]
    for (ax, ay, aw), (bx, by, bw) in zip(river, river[1:]):
        out.append(f'<path d="M{ax} {ay} Q{(ax + bx) / 2 + 12} {(ay + by) / 2 - 10} {bx} {by}" '
                   f'stroke="url(#er-water)" stroke-width="{(aw + bw) / 2}" stroke-linecap="round" fill="none"/>')
    for (ax, ay, aw), (bx, by, bw) in zip(river[2:], river[3:]):
        out.append(wave(ax + 4, bx - 6, (ay + by) / 2 - 4, amp=2, period=12, opacity=0.5))
    # Trees on both banks (Ezekiel 47:7, 12).
    for tx, ty in [(250, 268), (232, 318), (318, 322), (290, 372), (372, 378), (350, 428), (432, 444),
                   (400, 492), (500, 520), (446, 520)]:
        out.append(tree(tx, ty, 30, 1.0))
    # Fishermen and their nets on the shore (Ezekiel 47:10).
    for fx in (560, 612, 664):
        out.append(person(fx, 532, 0.8))
        out.append(f'<path d="M{fx + 6} 520 l14 14 M{fx + 6} 520 l-2 18" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<path d="M572 538 q20 18 40 0 M624 538 q20 18 40 0" fill="none" stroke="{INK}" stroke-width="1" '
               f'stroke-dasharray="2 2"/>')
    for fx, fy in [(540, 600), (600, 590), (650, 612), (510, 622)]:
        out.append(f'<path d="M{fx} {fy} q8 -5 16 0 q-8 5 -16 0 Z M{fx + 16} {fy} l6 -4 v8 Z" fill="#e6eef4"/>')
    out.append(text(612, 494, "Engedi … Eneglaim", 12.5, "middle", italic=True, fill=INK, extra=HALO))
    out.append(text(560, 642, "the sea", 12, "middle", italic=True, fill=PAPER))
    out.append('</g>')
    out.append(f'<rect x="{x0}" y="{top}" width="{x1 - x0}" height="{bot - top}" rx="4" fill="none" stroke="{INK}" stroke-width="2"/>')
    for n, x, y in [(1, 196, 226), (2, 248, 270), (3, 312, 324), (4, 378, 384), (5, 452, 448), (6, 214, 330),
                    (7, 520, 494), (8, 540, 470), (9, 470, 600)]:
        out += callout(n, x, y)

    ky = bot + 32
    for i, (q, ref) in enumerate(RIVER_KEY):
        y = ky + i * 23
        out += callout(i + 1, 44, y - 4, r=9)
        out.append(text(62, y, q, 12.5))
        out.append(text(x1, y, ref, 12, "end", italic=True, fill=MUTED))
    ny = ky + len(RIVER_KEY) * 23 + 2
    out.append(f'<path d="M34 {ny - 4} h22" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    out += lines_at(62, ny, ["Not stated: the river's course between the house and the Arabah. Eneglaim's site is",
                             "not known (the best proposed site scores 120 of 1000 in OpenBible.info)."], 12.5,
                    italic=True, fill=MUTED)

    # The depth strip: Scripture measures the rise, so the strip shows it.
    sy = ny + 66
    out.append(text(30, sy - 12, "THE RISE · A THOUSAND CUBITS AT A TIME", 13, weight="bold", fill=MUTED, spacing="1.5"))
    cw, sh = 165, 150
    for i, (cubits, word, ref, level) in enumerate(DEPTHS):
        cx = 30 + i * cw
        out.append(f'<rect x="{cx}" y="{sy}" width="{cw}" height="{sh}" fill="{SKY_LOW}" stroke="{INK}" stroke-width="1.2"/>')
        base = sy + sh - 22
        fig = 64
        wl = base - fig * min(level, 1.0) if level <= 1 else sy + 62
        out.append(f'<rect x="{cx + 1}" y="{wl:.1f}" width="{cw - 2}" height="{sy + sh - wl - 1:.1f}" fill="{WATER}" opacity="0.55"/>')
        out.append(wave(cx + 6, cx + cw - 6, wl, colour="#ffffff", opacity=0.8))
        if level <= 1:
            out.append(person(cx + cw / 2, base, 2.4))
        else:  # swimming: the figure lies on the surface
            out.append(f'<g transform="rotate(-80 {cx + cw / 2} {wl + 14:.1f})">{person(cx + cw / 2, wl + 40, 2.0)}</g>')
        out.append(text(cx + cw / 2, sy + 18, f"{cubits:,} cubits", 13, "middle", "bold"))
        out.append(text(cx + cw / 2, sy + sh + 18, word, 12.5, "middle"))
        out.append(text(cx + cw / 2, sy + sh + 34, ref, 11.5, "middle", italic=True, fill=MUTED))
    out.append(text(W / 2, sy + sh + 56, "No tributary is named. The water rises from the threshold alone.", 12.5,
                    "middle", italic=True, fill=MUTED))

    # Revelation's river beside Ezekiel's.
    ry = sy + sh + 100
    out.append(text(30, ry - 12, "THE SECOND WITNESS · REVELATION 22:1-2", 13, weight="bold", fill=MUTED, spacing="1.5"))
    rh = 190
    out.append(f'<rect x="30" y="{ry}" width="660" height="{rh}" rx="4" fill="{GOLD_TINT}" stroke="{INK}" stroke-width="1.8"/>')
    tx = 160
    out.append(f'<circle cx="{tx}" cy="{ry + 50}" r="46" fill="url(#er-glow)"/>')
    out.append(f'<path d="M{tx - 22} {ry + 66} V{ry + 30} Q{tx} {ry + 16} {tx + 22} {ry + 30} V{ry + 66} Z" '
               f'fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>')
    out.append(f'<path d="M{tx} {ry + 66} Q{tx + 6} {ry + 120} {tx} {ry + rh - 4}" stroke="#a9cbe6" stroke-width="14" fill="none"/>')
    out.append(tree(tx - 34, ry + 150, 46, 1.0))
    out.append(tree(tx + 36, ry + 150, 46, 1.0))
    out += lines_at(260, ry + 34, [
        "“the river of the water of life, bright as crystal,",
        "flowing from the throne of God and of the Lamb”",
    ], 13, 17, italic=True)
    out.append(text(260, ry + 72, "Revelation 22:1", 12, italic=True, fill=MUTED))
    out += lines_at(260, ry + 102, [
        "“on either side of the river, the tree of life… The leaves",
        "of the tree were for the healing of the nations”",
    ], 13, 17, italic=True)
    out.append(text(260, ry + 140, "Revelation 22:2", 12, italic=True, fill=MUTED))
    out.append(text(260, ry + 170, "No sea is drawn: “the sea was no more” (Revelation 21:1).", 12.5, fill=INK))

    fy = ry + rh + 56
    out.append(f'<path d="M{W / 2 - 150} {fy - 26} H{W / 2 + 150}" stroke="{INK}" stroke-width="0.8"/>')
    out += lines_at(W / 2, fy, ["“And wherever the river goes, every living creature that swarms will live…",
                                "so everything will live where the river goes.”"], 15, 20, anchor="middle", italic=True)
    out.append(text(W / 2, fy + 46, "Ezekiel 47:9, ESV", 12.5, "middle", fill=MUTED))
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)



# ---------------------------------------------------------------------------------------------
# 3. The house measured: the ground plan of Ezekiel 40-42, to its measures

# Every length below is Ezekiel's, in his long cubit (Ezekiel 40:5; 43:13). The plan is laid out
# from them, so a corrected measure is one edit here and the plan, the sums and the key all move.
GATE_RUN = [  # along a gate from its outer face (Ezekiel 40:6-9): (cubits, part)
    (6, "threshold"), (6, "room"), (5, "space"), (6, "room"), (5, "space"), (6, "room"),
    (6, "threshold"), (8, "vestibule"), (2, "jambs"),
]
HOUSE_RUN = [  # west to east along the axis (Ezekiel 40:48-49; 41:1-9, 13)
    (5, "outer wall", "41:9"), (4, "side rooms", "41:5"), (6, "wall", "41:5"),
    (20, "Most Holy Place", "41:4"), (2, "jambs", "41:3"), (40, "nave", "41:2"),
    (6, "jambs", "41:1"), (12, "vestibule*", "40:49"), (5, "jambs", "40:48"),
]
HOUSE_ACROSS = [  # north to south across the house and its yard (Ezekiel 41:5-11, 14)
    (20, "yard", "41:10"), (5, "free space", "41:11"), (5, "wall", "41:9"), (4, "rooms", "41:5"),
    (6, "wall", "41:5"), (20, "nave", "41:2"), (6, "wall", "41:5"), (4, "rooms", "41:5"),
    (5, "wall", "41:9"), (5, "free space", "41:11"), (20, "yard", "41:10"),
]
AXIS_EW = [  # the whole compound, west to east (Ezekiel 40:15, 19, 47; 41:13; 42:16-20)
    (100, "building and yard", "41:12-13"), (100, "the house", "41:13"),
    (100, "inner court", "40:47"), (50, "inner gate", "40:33"), (100, "outer court", "40:19"),
    (50, "east gate", "40:15"),
]
AXIS_NS = [  # north to south (Ezekiel 40:19-29, 36, 47)
    (50, "north gate", "40:21"), (100, "court", "40:23"), (50, "inner gate", "40:36"),
    (100, "inner court", "40:47"), (50, "inner gate", "40:29"), (100, "court", "40:27"),
    (50, "south gate", "40:25"),
]

PLAN_TOUR = [  # (what Ezekiel is shown, reference, callout position in cubits from the NW corner)
    ("The east gate: seven steps, three side rooms a side, 50 by 25", "Ezekiel 40:6-16", (478, 214)),
    ("The outer court, its pavement and thirty chambers", "Ezekiel 40:17-19", (420, 70)),
    ("The north and south gates, the same size", "Ezekiel 40:20-27", (285, 22)),
    ("The inner gates: eight steps, vestibules toward the outer court", "Ezekiel 40:28-37", (332, 222)),
    ("Eight tables for the offerings at the north inner gate", "Ezekiel 40:38-43", (215, 132)),
    ("The inner court, a hundred square, and the altar before the house", "Ezekiel 40:47; 43:13-17", (272, 286)),
    ("The vestibule, the nave, and “This is the Most Holy Place”", "Ezekiel 40:48-41:4", (150, 212)),
    ("The building on the west, 70 by 90 inside its walls", "Ezekiel 41:12", (40, 190)),
    ("The priests’ holy chambers, north and south of the yard", "Ezekiel 42:1-14", (150, 140)),
    ("The wall, 500 square, “a separation between the holy and the common”", "Ezekiel 42:15-20", (500, 470)),
    ("The east gate shut: “the LORD… has entered by it”", "Ezekiel 44:1-2", (514, 284)),
    ("The kitchens in the four corners, 40 by 30", "Ezekiel 46:21-24", (58, 456)),
]

STONE = "#d8c8a6"      # walls on the plan
COURT = "#f3ead6"      # the outer court's floor
PAVE = "#e6d7b6"       # the lower pavement
INNER = "#f6ecd0"      # the inner court
HOLY = "#e8c46a"       # the Most Holy Place, in the plate's gold


def gate_plan(to_xy, steps, shut=False, vestibule_first=False):
    """A gatehouse 50 by 25 cubits (Ezekiel 40:13, 15). to_xy maps (u along, v across) to the
    plate; u runs from the face its steps climb to (u = 0) to its far face (u = 50). The outer
    gates have their vestibule at the inner end (Ezekiel 40:9); the inner gates' vestibules face
    the outer court (Ezekiel 40:31), so theirs comes first."""
    out = []

    def rect(u0, u1, v0, v1, fill, stroke=INK, sw=1.0, dash=""):
        (xa, ya), (xb, yb) = to_xy(u0, v0), to_xy(u1, v1)
        x, y, w, h = min(xa, xb), min(ya, yb), abs(xb - xa), abs(yb - ya)
        return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" '
                f'stroke="{stroke}" stroke-width="{sw}"{dash}/>')

    out.append(rect(0, 50, -12.5, 12.5, STONE, sw=1.3))
    out.append(rect(0, 50, -6.5, 6.5, CARD, stroke="none"))
    u = 0
    for length, part in (GATE_RUN[::-1] if vestibule_first else GATE_RUN):
        if part == "room":
            out.append(rect(u, u + length, -12.5, -6.5, CARD, sw=0.8))
            out.append(rect(u, u + length, 6.5, 12.5, CARD, sw=0.8))
        if part == "vestibule":
            out.append(rect(u, u + length, -10.5, 10.5, CARD, sw=0.8))
        u += length
    for k in range(steps):  # the steps climb to the face at u = 0
        (xa, ya), (xb, yb) = to_xy(-1.4 * (k + 1), -5.5), to_xy(-1.4 * (k + 1), 5.5)
        out.append(f'<path d="M{xa:.1f} {ya:.1f} L{xb:.1f} {yb:.1f}" stroke="{INK}" stroke-width="0.8"/>')
    if shut:
        (xa, ya), (xb, yb) = to_xy(3, -6.5), to_xy(3, 6.5)
        out.append(f'<path d="M{xa:.1f} {ya:.1f} L{xb:.1f} {yb:.1f}" stroke="{GOLD_EDGE}" stroke-width="4"/>')
    return out


def sum_strip(x, y, w, segs, total, ref, title, colours=None, h=26):
    """One run of measures drawn end to end, with their sum: the plan's arithmetic made visible."""
    out = [text(x, y - 10, title, 12.5, weight="bold", fill=MUTED, spacing="1")]
    whole = sum(s[0] for s in segs)
    assert whole == total, f"{title}: {whole} != {total}"
    cx, last_label_end = x, {0: -999, 1: -999}
    for i, seg in enumerate(segs):
        length, label = seg[0], seg[1]
        sw = w * length / whole
        fill = (colours or {}).get(label, CARD if i % 2 == 0 else EARTH_TINT)
        dash = ' stroke-dasharray="4 3"' if label.endswith("*") else ""   # a starred part is a reading
        out.append(f'<rect x="{cx:.1f}" y="{y}" width="{sw:.1f}" height="{h}" fill="{fill}" stroke="{INK}" stroke-width="0.9"{dash}/>')
        out.append(text(cx + sw / 2, y + h / 2 + 4.5, str(length), 12.5 if sw > 17 else 10.5, "middle", "bold"))
        lw = width_of(label, 11)
        tier = 0 if cx + sw / 2 - lw / 2 > last_label_end[0] + 4 else 1
        ly = y + h + 14 + tier * 13
        if tier:
            out.append(f'<path d="M{cx + sw / 2:.1f} {y + h} V{ly - 10}" stroke="{MUTED}" stroke-width="0.6"/>')
        out.append(text(cx + sw / 2, ly, label, 11, "middle", italic=True, fill=MUTED))
        last_label_end[tier] = cx + sw / 2 + lw / 2
        cx += sw
    out.append(text(x + w + 8, y + h / 2 + 5, f"= {total}", 15, weight="bold", fill=GOLD_EDGE))
    out.append(text(x + w + 8, y + h / 2 + 20, ref, 10.5, italic=True, fill=MUTED))
    return out


def house_measured():
    S, PX, PY = 1.1, 85, 150                     # 500 cubits on 550 units; north is up, east right

    def P(x, y):
        return PX + x * S, PY + y * S

    def R(x0, y0, x1, y1, fill, stroke=INK, sw=1.0, dashed=False, rx=0):
        (a, b), (c, d) = P(x0, y0), P(x1, y1)
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        return (f'<rect x="{a:.1f}" y="{b:.1f}" width="{c - a:.1f}" height="{d - b:.1f}" rx="{rx}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')

    h = 1870
    out = svg_open(
        h,
        "The house measured",
        "A ground plan of Ezekiel's temple drawn to the measures of Ezekiel 40-42, north up and east to "
        "the right. An outer wall 500 cubits square (Ezekiel 42:15-20) with a gate of 50 by 25 cubits on "
        "the east, north and south, each with seven steps and three side rooms a side (Ezekiel 40:6-27); "
        "the outer court with its pavement and thirty chambers, their arrangement not stated (Ezekiel "
        "40:17-18); the inner court 100 cubits square with three inner gates of eight steps facing the "
        "outer court (Ezekiel 40:28-37, 47); eight tables at the north inner gate (Ezekiel 40:38-43); the "
        "altar in the middle of the inner court with its steps to the east (Ezekiel 43:13-17); the house, "
        "100 cubits long, with vestibule, nave and Most Holy Place (Ezekiel 40:48-41:14); the building to "
        "the west (Ezekiel 41:12); the priests' chambers (Ezekiel 42:1-14); the kitchens in the four corners "
        "(Ezekiel 46:21-24); and the shut east gate (Ezekiel 44:1-2). A gold line runs from the east gate "
        "to the Most Holy Place, the way the glory entered (Ezekiel 43:4). Below, five strips add the "
        "measures end to end: west to east 100, 100, 100, 50, 100 and 50 make 500; north to south 50, 100, "
        "50, 100, 50, 100 and 50 make 500; the house's length and breadth each make 100; and a gate's parts "
        "make 50. The vestibule is drawn 12 cubits deep, dashed: the Hebrew of Ezekiel 40:49 reads 11, which "
        "leaves the house a cubit short of the 100 the Hebrew gives in 41:13, and the Septuagint reads 12. "
        "The Hebrew does not count the steps up to the vestibule, so they are drawn as a flight.",
    )
    out += heading("The House Measured", "Ezekiel 40-42, drawn to its measures")

    # The walled square and its floors.
    out.append(R(0, 0, 500, 500, COURT, sw=0))
    for band in ((6, 6, 494, 50), (6, 450, 494, 494), (450, 6, 494, 494)):   # the lower pavement
        out.append(R(*band, PAVE, stroke="none"))
    out.append(R(6, 50, 450, 450, COURT, stroke=MUTED, sw=0.7, dashed=True))
    # Thirty chambers face the pavement (Ezekiel 40:17): the count is stated, the arrangement is not.
    along = (52, 88, 124, 160, 196, 290, 326, 362, 398, 434)
    spots = [(x, 16) for x in along] + [(x, 472) for x in along] + [(468, y - 4) for y in along]
    assert len(spots) == 30, len(spots)
    for x, y in spots:
        out.append(R(x, y, x + 14, y + 12, CARD, stroke=MUTED, sw=0.7, dashed=True))
    # The kitchens: "in each corner of the court" (Ezekiel 46:21-22), 40 by 30.
    for x, y in ((6, 6), (454, 6), (6, 464), (454, 464)):
        out.append(R(x, y, x + 40, y + 30, EARTH_TINT, sw=1.1))
        cx, cy = P(x + 20, y + 15)
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="none" stroke="{RED}" stroke-width="1.2"/>')
    # The wall: one reed thick and one reed high (Ezekiel 40:5).
    out.append(f'<rect x="{PX + 3 * S:.1f}" y="{PY + 3 * S:.1f}" width="{494 * S:.1f}" height="{494 * S:.1f}" '
               f'fill="none" stroke="{STONE}" stroke-width="{6 * S:.1f}"/>')
    out.append(R(0, 0, 500, 500, "none", sw=1.8))
    out.append(R(6, 6, 494, 494, "none", sw=0.8))

    # The priests' holy chambers (Ezekiel 42:1-14): 100 by 50, placed as most plans place them.
    for y0 in (150, 300):
        out.append(R(100, y0, 200, y0 + 50, EARTH_TINT, stroke=INK, sw=1, dashed=True))
        out.append(R(100, y0 + (40 if y0 == 150 else 0), 200, y0 + (50 if y0 == 150 else 10), CARD, stroke=MUTED, sw=0.6, dashed=True))
    out.append(R(100, 150, 112, 175, "#e9d3c4", stroke=MUTED, sw=0.6, dashed=True))   # Ezekiel 46:19-20

    # The inner court, a hundred cubits square (Ezekiel 40:47), and its gates.
    out.append(R(200, 200, 300, 300, INNER, sw=1.6))
    # The yard around the house (Ezekiel 41:10-14) and the building to the west (Ezekiel 41:12).
    out.append(R(80, 200, 200, 300, "#efe6cf", sw=1.2))
    out.append(R(0, 200, 80, 300, STONE, sw=1.2))
    out.append(R(5, 205, 75, 295, CARD, stroke=INK, sw=0.8))

    # The house (Ezekiel 40:48-41:14), from its own runs of measures.
    out.append(R(100, 220, 200, 280, "#e9dfc6", stroke=MUTED, sw=0.6))          # the platform
    out.append(R(100, 225, 200, 275, STONE, sw=1.3))
    xw = 100
    for length, part, _ in HOUSE_RUN:
        if part == "side rooms":
            out.append(R(xw, 230, xw + length, 270, CARD, stroke=INK, sw=0.6))
        if part in ("Most Holy Place", "nave", "vestibule*"):
            fill = HOLY if part == "Most Holy Place" else CARD
            out.append(R(xw, 240, xw + length, 260, fill, sw=0.9, dashed=part.endswith("*")))
        xw += length
    out.append(R(105, 230, 183, 234, CARD, stroke=INK, sw=0.6))
    out.append(R(105, 266, 183, 270, CARD, stroke=INK, sw=0.6))
    for y in (238, 262):                              # the pillars by the jambs (Ezekiel 40:49)
        cx, cy = P(201.5, y)
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.2" fill="{INK}"/>')
    out.append(R(202, 244, 212, 256, PAVE, stroke=INK, sw=0.6, dashed=True))   # "by steps", uncounted (40:49)
    tx, ty = P(139, 250)                              # the table before the LORD (Ezekiel 41:22)
    out.append(f'<rect x="{tx:.1f}" y="{ty - 1.5:.1f}" width="2.4" height="3" fill="{GOLD_EDGE}"/>')

    # The altar (Ezekiel 43:13-17): a 12-cubit hearth on a 14-cubit ledge, its steps to the east.
    out.append(R(241, 241, 259, 259, CARD, stroke=MUTED, sw=0.7, dashed=True))
    out.append(R(243, 243, 257, 257, STONE, sw=1))
    out.append(R(244, 244, 256, 256, "#c86a3a", sw=0.8))
    for k in range(4):
        (xa, ya), (xb, yb) = P(260 + k * 1.6, 247), P(260 + k * 1.6, 253)
        out.append(f'<path d="M{xa:.1f} {ya:.1f} V{yb:.1f}" stroke="{INK}" stroke-width="0.7"/>')

    # The six gates: three outer with seven steps, three inner with eight.
    out += gate_plan(lambda u, v: P(500 - u, 250 + v), 7, shut=True)                 # east
    out += gate_plan(lambda u, v: P(250 + v, u), 7)                                  # north
    out += gate_plan(lambda u, v: P(250 + v, 500 - u), 7)                            # south
    # The inner gates climb eight steps from the outer court (Ezekiel 40:31, 34, 37).
    out += gate_plan(lambda u, v: P(350 - u, 250 + v), 8, vestibule_first=True)       # east
    out += gate_plan(lambda u, v: P(250 + v, 150 + u), 8, vestibule_first=True)       # north
    out += gate_plan(lambda u, v: P(250 + v, 350 - u), 8, vestibule_first=True)       # south
    # Eight tables at the north inner gate (Ezekiel 40:39-41).
    for k in range(4):
        for x in (232 - k * 5, 264 + k * 5):
            out.append(R(x, 140, x + 3.5, 146, CARD, stroke=INK, sw=0.6))

    # The way the glory came in (Ezekiel 43:1-5): one line from beyond the east gate to the inner room.
    (ga, gb), (gc, gd) = P(548, 250), P(126, 250)
    out.append(f'<path d="M{ga:.1f} {gb:.1f} H{gc:.1f}" stroke="{GOLD_EDGE}" stroke-width="2" '
               f'stroke-dasharray="1 0" opacity="0.85"/>')
    out.append(arrow_head(gc, gd, 180, 9, GOLD_EDGE))
    out.append(text(PX + 506 * S, PY + 229 * S, "the glory", 11.5, italic=True, fill=GOLD_EDGE))
    out.append(text(PX + 506 * S, PY + 229 * S + 12, "43:4", 10.5, italic=True, fill=MUTED))
    # The people: in by the north gate, out by the south, or the reverse (Ezekiel 46:9).
    for y0, y1 in ((-24, 2), (498, 524)):
        (a, b), (c, d) = P(214, y0), P(214, y1)
        out += arrow(a, b, c, d, BLUE, width=1.6, head=8)
    out.append(text(PX + 208 * S, PY - 14, "the people in by one, out by the other · 46:9", 11, "end",
                    italic=True, fill=BLUE))

    # Compass and labels.
    out.append(text(PX + 250 * S, PY - 30, "NORTH", 11, "middle", "bold", fill=MUTED, spacing="2"))
    out.append(text(PX - 12, PY + 250 * S, "WEST", 11, "middle", "bold", fill=MUTED, spacing="2",
                    extra=f'transform="rotate(-90 {PX - 12} {PY + 250 * S})"'))
    out.append(text(PX + 500 * S + 52, PY + 330 * S, "EAST", 11, "middle", "bold", fill=MUTED, spacing="2",
                    extra=f'transform="rotate(90 {PX + 500 * S + 52} {PY + 330 * S})"'))
    for n, (_, _, (x, y)) in enumerate(PLAN_TOUR, 1):
        cx, cy = P(x, y)
        out += callout(n, cx, cy, r=9.5)

    # A scale bar in cubits.
    sy = PY + 500 * S + 26
    bx = PX + 400 * S
    out.append(f'<path d="M{bx} {sy} H{bx + 100 * S}" stroke="{INK}" stroke-width="2"/>')
    for k in range(0, 101, 50):
        out.append(f'<path d="M{bx + k * S:.1f} {sy - 4} V{sy + 4}" stroke="{INK}" stroke-width="1"/>')
    out.append(text(bx - 8, sy + 4, "100 long cubits, about 52 metres", 11.5, "end", italic=True, fill=MUTED))

    # The key, in the order of the tour.
    ky = sy + 36
    for i, (label, ref, _) in enumerate(PLAN_TOUR):
        y = ky + i * 21
        out += callout(i + 1, 44, y - 4, r=8.5)
        out.append(text(60, y, label, 12.5))
        out.append(text(W - 30, y, ref, 11.5, "end", italic=True, fill=MUTED))
    ny = ky + len(PLAN_TOUR) * 21 + 4
    out.append(f'<path d="M34 {ny - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ny, [
        "Dashed: not stated. The text counts thirty chambers and gives no arrangement; the priests’",
        "chambers and their kitchen are placed as most plans place them; the altar’s base is a reading.",
    ], 12, 15, italic=True, fill=MUTED)

    # The sums: every run of measures closes.
    py0 = ny + 66
    out.append(text(30, py0 - 14, "THE MEASURES CLOSE · EVERY RUN ADDS UP", 13, weight="bold", fill=MUTED, spacing="1.5"))
    out.append(f'<rect x="30" y="{py0}" width="660" height="560" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
    gold = {"the house": GOLD_TINT, "Most Holy Place": HOLY, "inner court": INNER, "nave": GOLD_TINT,
            "vestibule*": GOLD_TINT}
    sx, sw = 48, 548
    out += sum_strip(sx, py0 + 36, sw, AXIS_EW, 500, "42:16-20", "WEST TO EAST · THE WHOLE SQUARE", gold)
    out += sum_strip(sx, py0 + 128, sw, AXIS_NS, 500, "42:16-20", "NORTH TO SOUTH · THE WHOLE SQUARE", gold)
    out += sum_strip(sx, py0 + 220, sw, [(a, b) for a, b, _ in HOUSE_RUN], 100, "41:13",
                     "THE HOUSE · WEST TO EAST", gold)
    out += sum_strip(sx, py0 + 324, sw, [(a, b) for a, b, _ in HOUSE_ACROSS], 100, "41:14",
                     "THE HOUSE AND ITS YARD · NORTH TO SOUTH", gold)
    out += sum_strip(sx, py0 + 416, sw, GATE_RUN, 50, "40:15", "ONE GATE · OUTER FACE TO INNER", {})
    out += lines_at(48, py0 + 498, [
        "Ezekiel gives the parts in one place and the whole in another, and they agree. A reader with the",
        "text and a reed can check every line of it (Ezekiel 43:10-11). *The vestibule, dashed: the Hebrew",
        "of 40:49 reads 11 cubits, which leaves this run a cubit short of the 100 the Hebrew gives in 41:13;",
        "the Septuagint’s 12 closes it. The Hebrew gives the steps up to it no number.",
    ], 12.5, 16, italic=True)

    # A second reading of the wall, which changes its size six times over.
    ry = py0 + 584
    out.append(f'<path d="M34 {ry - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ry, [
        "Contested: the Hebrew of Ezekiel 42:16-19 reads “500 reeds”, 3,000 cubits a side, and the Targum",
        "agrees. Drawn in cubits: 42:20 and 45:2 give “500” with no unit; the wall is the reed-thick wall of",
        "40:5 that the gates stand in; and the Hebrew’s measures from it close at 500 cubits. The Septuagint",
        "reads cubits.",
    ], 12, 15, italic=True, fill=MUTED)

    fy = ry + 106
    c, _ = closing(fy, "“Describe to the house of Israel the temple, that they may be ashamed of their "
                       "iniquities; and they shall measure the plan.”", "Ezekiel 43:10, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)

# ---------------------------------------------------------------------------------------------
# 4. Going up and going in: the steps, and who comes how near

REACH = [  # (who, how far, in cubits along the axis from the west wall; the words; the reference; dashed tip)
    ("The people of the land", 352, "bow “at the entrance of that gate”; in by the north, out by the south",
     "Ezekiel 46:3, 9", False),
    ("The Levites", 336, "keep the gates and slaughter for the people; “not come near to me”",
     "Ezekiel 44:11-13", True),
    ("The prince", 300, "eats in the shut gate; worships “at the threshold” of the inner gate",
     "Ezekiel 44:3; 46:2", False),
    ("The sons of Zadok", 139, "in linen in the inner court; “approach my table”",
     "Ezekiel 44:15-17", False),
    ("Ezekiel", 137, "brought to the nave; the guide alone goes into the inner room",
     "Ezekiel 41:1-4", False),
    ("The glory of the LORD", 115, "from the east, by the east gate; “the glory of the LORD filled the temple”",
     "Ezekiel 43:2-5", False),
]


def going_in():
    h = 1240
    out = svg_open(
        h,
        "Going up and going in",
        "A section along the east-west axis of Ezekiel's temple, west on the left. From the ground "
        "outside, seven steps climb to the outer gate (Ezekiel 40:22, 26), eight more to the inner gate "
        "(Ezekiel 40:31, 34, 37), and a flight to the vestibule of the house that the Hebrew does not count "
        "(Ezekiel 40:49; the Septuagint and the ESV give ten). The text gives no heights, so each counted "
        "step is drawn alike and the last flight's height is a guess. The altar is drawn to its stated heights (Ezekiel "
        "43:13-15); no height is given for the house's walls. Below, six bars on the same axis show how "
        "far each party comes: the people of the land to the entrance of the inner east gate (Ezekiel "
        "46:3, 9); the Levites at the gates (Ezekiel 44:11-13); the prince to the threshold of the inner "
        "gate (Ezekiel 44:3; 46:2); the sons of Zadok to the table before the LORD (Ezekiel 44:15-17); "
        "Ezekiel to the nave, while his guide alone enters the inner room (Ezekiel 41:1-4); and the glory "
        "of the LORD, which fills the house (Ezekiel 43:2-5). No high priest appears in Ezekiel 40-48. "
        "The plate closes with Ezekiel 44:23.",
    )
    out += heading("Going Up and Going In", "Ezekiel 40-46: seven steps, eight, a flight, and who comes how near")

    def X(c):                                    # cubits from the west wall to plate units
        return 52 + (c - 92) * 1.32

    def at(c):                                   # the floor level at cubit c, in steps climbed
        if c > 507: return 0
        if c > 500: return 507 - c
        if c > 358: return 7
        if c > 350: return 7 + 358 - c
        if c > 212: return 15
        if c > 200: return 15 + (212 - c) * 10 / 12
        return 25

    top, base = 140, 470
    out.append(text(30, top - 12, "A SECTION, WEST TO EAST", 13, weight="bold", fill=MUTED, spacing="1.5"))
    out.append(f'<rect x="30" y="{top}" width="660" height="{base - top + 30}" rx="4" fill="url(#gi-sky)" '
               f'stroke="{INK}" stroke-width="1.6"/>')
    out.insert(len(out) - 2, '<defs><linearGradient id="gi-sky" x1="0" y1="0" x2="0" y2="1">'
               '<stop offset="0" stop-color="#f6e6bf"/><stop offset="1" stop-color="#fbf4e2"/></linearGradient>'
               '<radialGradient id="gi-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fff6d0"/>'
               f'<stop offset="0.6" stop-color="{GOLD}" stop-opacity="0.6"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    step = 6.2                                   # plate units a step: drawn alike, heights not given

    def Y(c):
        return base - at(c) * step

    # The ground, climbing in three flights.
    pts, c = [], 540
    while c >= 96:
        pts.append((X(c), Y(c)))
        c -= 0.5
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    out.append(f'<path d="{d} L{X(96):.1f} {base + 30} L{X(540):.1f} {base + 30} Z" fill="{HILL}" '
               f'stroke="{HILL_DARK}" stroke-width="1.4"/>')
    # Steps as risers, so the count can be checked by eye.
    for c0, c1, n in ((507, 500, 7), (358, 350, 8)):
        for k in range(n + 1):
            cx = c0 - (c0 - c1) * k / n
            out.append(f'<path d="M{X(cx):.1f} {Y(cx + 0.01):.1f} V{Y(cx - 0.01):.1f}" stroke="{INK}" stroke-width="0.6"/>')
        mid = (c0 + c1) / 2
        out.append(text(X(mid), Y(mid) + 30, f"{n}", 15, "middle", "bold", fill=INK, extra=HALO))
    out.append(f'<path d="M{X(212):.1f} {Y(212.01):.1f} L{X(200):.1f} {Y(199.99):.1f}" stroke="{INK}" '
               f'stroke-width="1.6" stroke-dasharray="4 3"/>')
    out.append(text(X(206), Y(206) + 30, "steps · 40:49", 11.5, "middle", italic=True, fill=INK, extra=HALO))
    out.append(text(X(206), Y(206) + 44, "not counted", 11.5, "middle", italic=True, fill=INK, extra=HALO))
    # Gates and the house in outline: their plans are measured, their heights are not.
    for c0, c1, lab in ((450, 500, "outer east gate"), (300, 350, "inner east gate")):
        y = Y(c0 + 1)
        out.append(f'<rect x="{X(c0):.1f}" y="{y - 62:.1f}" width="{X(c1) - X(c0):.1f}" height="62" fill="{CARD}" '
                   f'stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4" opacity="0.92"/>')
        out.append(text((X(c0) + X(c1)) / 2, y - 68, lab, 11.5, "middle", italic=True, fill=MUTED))
    out.append(f'<rect x="{X(450) + 3:.1f}" y="{Y(451) - 40:.1f}" width="6" height="40" fill="{GOLD_EDGE}"/>')
    out.append(text(X(475), Y(451) + 18, "shut · 44:2", 11, "middle", italic=True, fill=GOLD_EDGE, extra=HALO))
    yh = Y(150)
    out.append(f'<rect x="{X(100):.1f}" y="{yh - 120:.1f}" width="{X(200) - X(100):.1f}" height="120" fill="{CARD}" '
               f'stroke="{INK}" stroke-width="1.3" stroke-dasharray="5 4"/>')
    for c0, c1, lab in ((115, 135, "Most Holy"), (137, 177, "nave"), (183, 195, "vest.")):
        out.append(f'<rect x="{X(c0):.1f}" y="{yh - 100:.1f}" width="{X(c1) - X(c0):.1f}" height="100" '
                   f'fill="{HOLY if c0 == 115 else PAPER}" stroke="{INK}" stroke-width="0.8"/>')
        if c0 == 115:
            mx, my = (X(c0) + X(c1)) / 2 + 4, yh - 50
            out.append(text(mx, my, "Most Holy", 11, "middle", italic=True,
                            extra=f'transform="rotate(-90 {mx:.1f} {my:.1f})"'))
        else:
            out.append(text((X(c0) + X(c1)) / 2, yh - 84, lab, 11, "middle", italic=True))
    out.append(f'<circle cx="{X(125):.1f}" cy="{yh - 50:.1f}" r="34" fill="url(#gi-glow)"/>')
    out.append(f'<rect x="{X(139):.1f}" y="{yh - 20:.1f}" width="{X(141) - X(139):.1f}" height="20" fill="{GOLD_EDGE}"/>')
    out.append(text(X(146), yh - 6, "table · 41:22", 10.5, italic=True, fill=MUTED))
    out.append(text((X(100) + X(200)) / 2, yh - 128, "the house: no height given", 11.5, "middle", italic=True, fill=MUTED))
    # The altar, to its stated heights (Ezekiel 43:13-15): base 1, then 2, 4 and the hearth's 4.
    ya, k = Y(250), 3.2
    for w, h0, h1 in ((18, 0, 1), (16, 1, 3), (14, 3, 7), (12, 7, 11)):
        out.append(f'<rect x="{X(250 - w / 2):.1f}" y="{ya - h1 * k:.1f}" width="{X(250 + w / 2) - X(250 - w / 2):.1f}" '
                   f'height="{(h1 - h0) * k:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="0.8"/>')
    for dx in (-5.5, 5.5):
        out.append(f'<path d="M{X(250 + dx):.1f} {ya - 11 * k:.1f} v-5" stroke="{INK}" stroke-width="2"/>')
    out.append(text(X(250), ya - 11 * k - 12, "altar · 43:13-15", 11, "middle", italic=True, fill=MUTED, extra=HALO))
    out.append(text(X(400), Y(400) + 22, "outer court", 12, "middle", italic=True))
    out.append(text(X(262), Y(262) + 22, "inner court", 12, "middle", italic=True))
    out.append(text(X(519), Y(519) + 22, "outside", 12, "middle", italic=True))
    # The glory comes from the east (Ezekiel 43:2) along the line of the gates.
    gy = top + 34
    out.append(f'<path d="M{X(540):.1f} {gy} C{X(470):.1f} {gy} {X(300):.1f} {gy + 20} {X(205):.1f} {yh - 70:.1f}" '
               f'fill="none" stroke="{GOLD_EDGE}" stroke-width="2.4"/>')
    out.append(arrow_head(X(203), yh - 68, 200, 10, GOLD_EDGE))
    out.append(text(X(538), gy - 8, "the glory, from the east · 43:2-4", 11.5, "end", italic=True, fill=GOLD_EDGE))
    out.append(text(36, base + 22, "WEST", 11, weight="bold", fill=MUTED, spacing="2"))
    out.append(text(684, base + 22, "EAST", 11, "end", weight="bold", fill=MUTED, spacing="2"))

    ny = base + 52
    out.append(f'<path d="M34 {ny - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ny, [
        "Dashed: heights not stated. The gates’ steps are counted, 7 and 8, so each is drawn alike; the Hebrew",
        "gives the vestibule “steps” with no number (the Septuagint has ten). Only the altar is given heights.",
    ], 12, 15, italic=True, fill=MUTED)

    # Who comes how near, on the same axis.
    ry = ny + 64
    out.append(text(30, ry - 12, "WHO COMES HOW NEAR · ON THE SAME AXIS", 13, weight="bold", fill=MUTED, spacing="1.5"))
    rh = 66
    panel_h = len(REACH) * rh + 20
    out.append(f'<rect x="30" y="{ry}" width="660" height="{panel_h}" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
    marks = [(450, "outer gate"), (350, "inner gate"), (250, "altar"), (200, "the house"), (137, "table"), (115, "Most Holy")]
    for c, lab in marks:
        out.append(f'<path d="M{X(c):.1f} {ry + 6} V{ry + panel_h - 6}" stroke="{MUTED}" stroke-width="0.7" stroke-dasharray="2 4"/>')
    for i, (who, reach, words, ref, dashed) in enumerate(REACH):
        y = ry + 26 + i * rh
        glory = who.startswith("The glory")
        col = GOLD_EDGE if glory else (BLUE if who == "Ezekiel" else INK)
        x0, x1 = X(reach), X(540)
        out.append(f'<rect x="{x0:.1f}" y="{y + 14}" width="{x1 - x0:.1f}" height="9" rx="4" '
                   f'fill="{GOLD if glory else (BLUE_TINT if who == "Ezekiel" else EARTH_TINT)}" stroke="{col}" '
                   f'stroke-width="1.2"{" stroke-dasharray=\"4 3\"" if dashed else ""}/>')
        out.append(f'<circle cx="{x0:.1f}" cy="{y + 18.5}" r="5" fill="{col}"/>')
        if who == "Ezekiel":       # the guide goes on alone (Ezekiel 41:3)
            out.append(f'<path d="M{x0:.1f} {y + 18.5} H{X(115):.1f}" stroke="{BLUE}" stroke-width="2" stroke-dasharray="2 3"/>')
            out.append(f'<circle cx="{X(115):.1f}" cy="{y + 18.5}" r="3.5" fill="none" stroke="{BLUE}" stroke-width="1.4"/>')
        out.append(text(44, y + 8, who, 13.5, weight="bold", fill=col, extra=HALO))
        out.append(text(44 + width_of(who, 13.5, True) + 10, y + 8, ref, 11.5, italic=True, fill=MUTED, extra=HALO))
        out.append(text(44, y + 40, words, 12, fill=INK, extra=HALO))
    for k, (c, lab) in enumerate(marks):
        out.append(text(X(c), ry + panel_h + 14 + (12 if lab == "table" else 0), lab, 10.5, "middle",
                        italic=True, fill=MUTED))
    ny2 = ry + panel_h + 48
    out += lines_at(W / 2, ny2, [
        "No high priest appears in Ezekiel 40-48, and no one but the guide is said to enter the inner room.",
        "The priests change out of their linen before they go out to the people (Ezekiel 44:19).",
    ], 12.5, 16, anchor="middle", italic=True)
    c, _ = closing(ny2 + 74, "“They shall teach my people the difference between the holy and the common, and "
                             "show them how to distinguish between the unclean and the clean.”",
                   "Ezekiel 44:23, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)

# ---------------------------------------------------------------------------------------------
# 5. Holy and common: from the land to the Most Holy Place

TRIBES_NORTH = ["Dan", "Asher", "Naphtali", "Manasseh", "Ephraim", "Reuben", "Judah"]    # Ezekiel 48:1-7
TRIBES_SOUTH = ["Benjamin", "Simeon", "Issachar", "Zebulun", "Gad"]                     # Ezekiel 48:23-27
COMMON = "#f4efe2"
HOLY_TINT = "#f3dfa6"


def zoom_lines(a, b, side="down", colour=MUTED):
    """Two lines from a small box a=(x, y, w, h) to the frame b it opens into, on b's top edge
    (side "down"), its right edge ("left") or its left edge ("right")."""
    (ax, ay, aw, ah), (bx, by, bw, bh) = a, b
    if side == "down":
        p1, q1, p2, q2 = (ax, ay + ah), (bx, by), (ax + aw, ay + ah), (bx + bw, by)
    elif side == "left":
        p1, q1, p2, q2 = (ax, ay), (bx + bw, by), (ax, ay + ah), (bx + bw, by + bh)
    else:
        p1, q1, p2, q2 = (ax + aw, ay), (bx, by), (ax + aw, ay + ah), (bx, by + bh)
    return [f'<path d="M{p1[0]:.1f} {p1[1]:.1f} L{q1[0]:.1f} {q1[1]:.1f} M{p2[0]:.1f} {p2[1]:.1f} L{q2[0]:.1f} {q2[1]:.1f}" '
            f'stroke="{colour}" stroke-width="0.8" stroke-dasharray="3 3"/>',
            f'<rect x="{ax:.1f}" y="{ay:.1f}" width="{aw:.1f}" height="{ah:.1f}" fill="none" stroke="{RED}" stroke-width="1.6"/>']


def frame_title(x, y, title, sub, ref):
    return [text(x, y, title, 13, weight="bold", spacing="1"),
            text(x, y + 15, sub, 11.5, italic=True, fill=MUTED),
            text(x, y + 29, ref, 11, italic=True, fill=MUTED)]


def holy_and_common():
    h = 1500
    out = svg_open(
        h,
        "Holy and common",
        "Five frames, each opening into the next. First, the land in thirteen strips from north to south: "
        "Dan, Asher, Naphtali, Manasseh, Ephraim, Reuben and Judah (Ezekiel 48:1-7); the portion set apart "
        "for the LORD; then Benjamin, Simeon, Issachar, Zebulun and Gad (Ezekiel 48:23-27). Second, the "
        "portion: a square of 25,000 cubits (Ezekiel 48:20) between the prince's lands on the west and east "
        "(Ezekiel 48:21-22), holding the Levites' strip, holy to the LORD (Ezekiel 48:13-14), the priests' "
        "strip, 'a most holy place', with the sanctuary in its midst (Ezekiel 48:10-12), and the city's "
        "strip 'for common use', with the city 4,500 cubits square in its midst (Ezekiel 48:15-18). Third, "
        "the sanctuary, 500 cubits square with 50 cubits of open space (Ezekiel 45:2), the whole mountaintop "
        "most holy (Ezekiel 43:12). Fourth, the inner court and the house. Fifth, the inner room, twenty "
        "cubits square: 'This is the Most Holy Place' (Ezekiel 41:4). A strip below sets the five sizes on "
        "one scale of tens. The order of the priests' and Levites' strips is not stated and is drawn as "
        "most plans draw it.",
    )
    out += heading("Holy and Common", "Ezekiel 41-48: a land drawn in rings, closing on one room")

    # Frame A: the land, north at the top (Ezekiel 47:13-48:29).
    ax, ay, aw, ah = 40, 160, 170, 520
    out += frame_title(ax, ay - 38, "THE LAND", "Ezekiel 47:13-48:29", "")
    names = TRIBES_NORTH + ["PORTION"] + TRIBES_SOUTH
    sh = ah / len(names)
    coast = lambda y: ax + 10 + 14 * math.sin((y - ay) / 90.0)
    out.append(f'<rect x="{ax - 6}" y="{ay}" width="{aw + 12}" height="{ah}" fill="{BLUE_TINT}" stroke="none"/>')
    portion_box = None
    for i, name in enumerate(names):
        y0 = ay + i * sh
        pts = [(coast(y0), y0), (ax + aw, y0), (ax + aw, y0 + sh), (coast(y0 + sh), y0 + sh)]
        fill = HOLY_TINT if name == "PORTION" else (EARTH_TINT if i % 2 else COMMON)
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"
        out.append(f'<path d="{d}" fill="{fill}" stroke="{INK}" stroke-width="0.8"'
                   f'{"" if name == "PORTION" else " stroke-dasharray=\"4 3\""}/>')
        label = "the portion" if name == "PORTION" else name
        out.append(text(ax + aw / 2 + 10, y0 + sh / 2 + 4.5, label, 12, "middle",
                        "bold" if name == "PORTION" else None, fill=GOLD_EDGE if name == "PORTION" else INK))
        if name == "PORTION":
            portion_box = (ax + 44, y0 + 2, 70, sh - 4)
    out.append(text(ax + 2, ay + ah + 18, "the Great Sea", 11, italic=True, fill=BLUE))
    out.append(text(ax + aw, ay + ah + 18, "Jordan", 11, "end", italic=True, fill=BLUE))
    out.append(text(ax + aw / 2, ay + ah + 36, "Strips drawn equal: “divide equally”", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ax + aw / 2, ay + ah + 50, "(Ezekiel 47:14); their widths are not given", 11, "middle", italic=True, fill=MUTED))

    # Frame B: the portion, 25,000 cubits square, and the prince's land (Ezekiel 45:1-8; 48:8-22).
    bx, by, bw = 250, 160, 430
    out += frame_title(bx, by - 38, "THE PORTION · 25,000 CUBITS SQUARE", "about 13 km a side · Ezekiel 45:1-8; 48:8-22", "")
    sq = 300 / 25000                                   # plate units a cubit inside the square
    qx, qy = bx + (bw - 300) / 2, by + 12
    strips = [(10000, "LEVITES", "holy to the LORD · 48:13-14", HOLY_TINT, True),
              (10000, "PRIESTS", "“a most holy place” · 48:10-12", GOLD, False),
              (5000, "CITY", "“for common use” · 48:15", COMMON, False)]
    out.append(f'<rect x="{bx}" y="{qy}" width="{qx - bx:.1f}" height="300" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="0.8" stroke-dasharray="4 3"/>')
    out.append(f'<rect x="{qx + 300:.1f}" y="{qy}" width="{bx + bw - qx - 300:.1f}" height="300" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="0.8" stroke-dasharray="4 3"/>')
    for xx in (bx + (qx - bx) / 2, qx + 300 + (bx + bw - qx - 300) / 2):
        out.append(text(xx, qy + 146, "the", 11.5, "middle", italic=True))
        out.append(text(xx, qy + 160, "prince", 11.5, "middle", italic=True))
        out.append(text(xx, qy + 174, "48:21", 10.5, "middle", italic=True, fill=MUTED))
    yy = qy
    sanctuary_box = None
    for cubits, name, words, fill, dashed in strips:
        hh = cubits * sq
        out.append(f'<rect x="{qx:.1f}" y="{yy:.1f}" width="300" height="{hh:.1f}" fill="{fill}" stroke="{INK}" '
                   f'stroke-width="1.2"{" stroke-dasharray=\"5 4\"" if dashed else ""}/>')
        if name == "PRIESTS":
            s5 = 600 * sq * 3                       # the 600-cubit plot, enlarged three times to be seen
            cx, cy = qx + 150, yy + hh / 2
            sanctuary_box = (cx - s5 / 2, cy - s5 / 2, s5, s5)
            out.append(f'<rect x="{cx - s5 / 2:.1f}" y="{cy - s5 / 2:.1f}" width="{s5:.1f}" height="{s5:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1"/>')
            out.append(text(qx + 10, yy + 18, name, 12.5, weight="bold"))
            out.append(text(qx + 10, yy + 33, words, 11, italic=True, fill=INK))
            out.append(text(cx + s5 / 2 + 6, cy + 4, "sanctuary, ×3", 10.5, italic=True, fill=INK))
        elif name == "CITY":
            c = 4500 * sq
            cx, cy = qx + 150, yy + hh / 2
            out.append(f'<rect x="{cx - c / 2 - 3:.1f}" y="{cy - c / 2 - 3:.1f}" width="{c + 6:.1f}" height="{c + 6:.1f}" fill="#e7dcc2" stroke="none"/>')
            out.append(f'<rect x="{cx - c / 2:.1f}" y="{cy - c / 2:.1f}" width="{c:.1f}" height="{c:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1.2"/>')
            out.append(text(cx, cy + 4, "city", 10.5, "middle", italic=True))
            out.append(text(qx + 8, yy + 16, "CITY", 11.5, weight="bold"))
            out.append(text(qx + 8, yy + 30, "farmland · 48:18", 10.5, italic=True, fill=MUTED))
            out.append(text(qx + 292, yy + 16, words, 11, "end", italic=True))
            out.append(text(qx + 292, yy + 30, "4,500 square · 48:16", 10.5, "end", italic=True, fill=MUTED))
        else:
            out.append(text(qx + 10, yy + 18, name, 12.5, weight="bold"))
            out.append(text(qx + 10, yy + 33, words, 11, italic=True))
        yy += hh
    out.append(f'<rect x="{qx:.1f}" y="{qy}" width="300" height="300" fill="none" stroke="{INK}" stroke-width="1.8"/>')
    out.append(f'<path d="M{qx:.1f} {qy + 316} H{qx + 300:.1f}" stroke="{INK}" stroke-width="1"/>')
    out.append(text(qx + 150, qy + 330, "25,000 cubits · Ezekiel 48:20", 11, "middle", italic=True, fill=MUTED))
    out += zoom_lines(portion_box, (bx, qy, bw, 300), "right")
    out += lines_at(bx, qy + 360, [
        "The house is not in the city. It stands in the",
        "priests’ strip, and the city lies apart in the",
        "strip “for common use” (Ezekiel 48:10, 15).",
    ], 12.5, 16, italic=True)

    # Frames C, D and E: the sanctuary, the house, the inner room.
    fy, fw, fh = 800, 200, 200
    fx = [480, 260, 40]                     # the zoom snakes back: sanctuary, house, inner room
    titles = [("THE SANCTUARY", "500 square, 50 open around", "Ezekiel 42:20; 45:2"),
              ("THE HOUSE", "inner court 100, house 100", "Ezekiel 40:47; 41:13"),
              ("THE INNER ROOM", "20 by 20 cubits", "Ezekiel 41:4")]
    for x, (t, sub, ref) in zip(fx, titles):
        out += frame_title(x, fy - 40, t, sub, ref)
        out.append(f'<rect x="{x}" y="{fy}" width="{fw}" height="{fh}" fill="{GOLD}" stroke="{INK}" stroke-width="1.4"/>')
    # C: 600 cubits across the frame.
    k = fw / 600
    x0, y0 = fx[0] + 50 * k, fy + 50 * k
    out.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{500 * k:.1f}" height="{500 * k:.1f}" fill="{HOLY_TINT}" stroke="{INK}" stroke-width="1.2"/>')
    inner_c = (x0 + 200 * k, y0 + 200 * k, 100 * k, 100 * k)
    out.append(f'<rect x="{inner_c[0]:.1f}" y="{inner_c[1]:.1f}" width="{inner_c[2]:.1f}" height="{inner_c[3]:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="0.8"/>')
    out.append(f'<rect x="{x0 + 100 * k:.1f}" y="{y0 + 225 * k:.1f}" width="{100 * k:.1f}" height="{50 * k:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="0.8"/>')
    out.append(text(fx[0] + fw / 2, fy + fh - 6, "open space · 45:2", 10.5, "middle", italic=True))
    # D: the inner court and the house, 220 cubits across.
    k2 = fw / 220
    ox = fx[1] - 90 * k2                   # cubit 90 sits on the frame's left edge
    oy = fy + fh / 2 - 250 * k2
    clip = f'<clipPath id="hc-d"><rect x="{fx[1]}" y="{fy}" width="{fw}" height="{fh}"/></clipPath>'
    out.append(f'<defs>{clip}</defs><g clip-path="url(#hc-d)">')
    out.append(f'<rect x="{fx[1]}" y="{fy}" width="{fw}" height="{fh}" fill="{HOLY_TINT}"/>')
    out.append(f'<rect x="{ox + 200 * k2:.1f}" y="{oy + 200 * k2:.1f}" width="{100 * k2:.1f}" height="{100 * k2:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1"/>')
    out.append(f'<rect x="{ox + 100 * k2:.1f}" y="{oy + 225 * k2:.1f}" width="{100 * k2:.1f}" height="{50 * k2:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="1"/>')
    room_e = None
    xw = 100
    for length, part, _ in HOUSE_RUN:
        if part in ("Most Holy Place", "nave", "vestibule*"):
            out.append(f'<rect x="{ox + xw * k2:.1f}" y="{oy + 240 * k2:.1f}" width="{length * k2:.1f}" height="{20 * k2:.1f}" '
                       f'fill="{GOLD if part == "Most Holy Place" else PAPER}" stroke="{INK}" stroke-width="0.8"/>')
            if part == "Most Holy Place":
                room_e = (ox + xw * k2, oy + 240 * k2, length * k2, 20 * k2)
        xw += length
    out.append(f'<rect x="{ox + 244 * k2:.1f}" y="{oy + 244 * k2:.1f}" width="{12 * k2:.1f}" height="{12 * k2:.1f}" fill="#c86a3a" stroke="{INK}" stroke-width="0.6"/>')
    out.append('</g>')
    out.append(f'<rect x="{fx[1]}" y="{fy}" width="{fw}" height="{fh}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    out.append(text(ox + 250 * k2, oy + 214 * k2, "inner court", 10.5, "middle", italic=True))
    # E: the inner room alone, and the glory in it.
    out.append(f'<defs><radialGradient id="hc-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fffbe8"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    out.append(f'<rect x="{fx[2] + 10}" y="{fy + 10}" width="{fw - 20}" height="{fh - 20}" fill="{GOLD}" stroke="{INK}" stroke-width="2"/>')
    out.append(f'<circle cx="{fx[2] + fw / 2}" cy="{fy + fh / 2}" r="80" fill="url(#hc-glow)"/>')
    out += lines_at(fx[2] + fw / 2, fy + fh / 2 - 6, ["“This is the", "Most Holy Place”"], 13, 17, "middle", italic=True)
    out.append(text(fx[2] + fw / 2, fy + fh - 20, "no ark, no veil, no mercy seat", 10.5, "middle", italic=True))
    out += zoom_lines(sanctuary_box, (fx[0], fy, fw, fh), "down")
    out += zoom_lines(inner_c, (fx[1], fy, fw, fh), "left")
    out += zoom_lines(room_e, (fx[2], fy, fw, fh), "left")

    # One scale of tens for the five sizes.
    ly = fy + fh + 70
    out.append(text(30, ly - 16, "FIVE SIZES ON ONE SCALE OF TENS", 13, weight="bold", fill=MUTED, spacing="1.5"))
    lx0, lx1 = 60, 660
    lo, hi = math.log10(10), math.log10(100000)
    LX = lambda c: lx0 + (math.log10(c) - lo) / (hi - lo) * (lx1 - lx0)
    out.append(f'<path d="M{lx0} {ly + 30} H{lx1}" stroke="{INK}" stroke-width="1.4"/>')
    for p10 in (10, 100, 1000, 10000, 100000):
        out.append(f'<path d="M{LX(p10):.1f} {ly + 25} V{ly + 35}" stroke="{INK}" stroke-width="1"/>')
        out.append(text(LX(p10), ly + 50, f"{p10:,}", 11, "middle", fill=MUTED))
    sizes = [(20, "inner room", GOLD), (100, "inner court", GOLD), (500, "sanctuary", GOLD),
             (4500, "city", COMMON), (25000, "portion", HOLY_TINT)]
    for i, (c, lab, fill) in enumerate(sizes):
        x = LX(c)
        s_ = 9 + i * 3
        out.append(f'<rect x="{x - s_ / 2:.1f}" y="{ly + 30 - s_ / 2:.1f}" width="{s_}" height="{s_}" fill="{fill}" stroke="{INK}"/>')
        out.append(text(x, ly + 8 - (i % 2) * 0, f"{lab} {c:,}", 11.5, "middle", "bold" if c == 20 else None))
    out.append(text(lx1, ly + 66, "cubits a side; each step to the right is ten times wider", 11, "end", italic=True, fill=MUTED))

    # The key: three kinds of ground, in Ezekiel's own words.
    ky = ly + 104
    keys = [(COMMON, "common", "“for common use”, the city’s strip", "Ezekiel 48:15"),
            (HOLY_TINT, "holy", "the Levites’ portion, “holy to the LORD”", "Ezekiel 48:13-14"),
            (GOLD, "most holy", "the priests’ strip, and “the whole territory on the top of the mountain”", "Ezekiel 43:12; 48:12")]
    for i, (fill, name, words, ref) in enumerate(keys):
        y = ky + i * 24
        out.append(f'<rect x="40" y="{y - 13}" width="30" height="17" fill="{fill}" stroke="{INK}"/>')
        out.append(text(80, y, name, 13, weight="bold"))
        out.append(text(160, y, words, 12.5))
        out.append(text(W - 30, y, ref, 11.5, "end", italic=True, fill=MUTED))
    out.append(text(W / 2, ky + 88, "The wall of Ezekiel 42:20 stands where the rings meet: “a separation between the holy and the common.”",
                    12.5, "middle", italic=True))
    ny = ky + 120
    out.append(f'<path d="M34 {ny - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ny, [
        "Dashed: not stated. The tribes’ widths, the prince’s lands, and the order of the Levites’ and priests’",
        "strips. The portion “for the LORD” of 45:1 and 48:9 is 10,000 broad in the Hebrew, the priests’ strip",
        "of 48:10, and is drawn so; the ESV reads 20,000. Either way the square is 10,000 + 10,000 + 5,000.",
    ], 12, 15, italic=True, fill=MUTED)
    c, _ = closing(ky + 210, "“This is the law of the temple: the whole territory on the top of the mountain all "
                             "around shall be most holy.”", "Ezekiel 43:12, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)

# ---------------------------------------------------------------------------------------------
# 6. The abominations answered: Ezekiel 8's tour of the first temple beside the plan of 40-46

ABOMINATIONS = [  # (map number or None, what Ezekiel saw, ref, the plan's answer, ref, stated link?)
    (1, "“The seat of the image of jealousy” at the north gate of the inner court",
     "Ezekiel 8:3, 5",
     "At the north inner gate: the tables where the burnt, sin and guilt offerings are slaughtered",
     "Ezekiel 40:38-43", False),
    (2, "Every form of creeping things and loathsome beasts “engraved on the wall all around”",
     "Ezekiel 8:10-12",
     "“On all the walls all around, inside and outside, was a measured pattern”: cherubim and palm trees",
     "Ezekiel 41:17-20", False),
    (4, "About twenty-five men, “their backs to the temple… worshiping the sun toward the east”",
     "Ezekiel 8:16",
     "The glory comes “from the east” by the east gate, and that gate is shut",
     "Ezekiel 43:2-4; 44:1-2", False),
    (5, "The kings’ threshold by My threshold, “with only a wall between me and them”",
     "Ezekiel 43:7-8",
     "“Let them put away… the dead bodies of their kings far from me”: a wall 500 square, the prince’s land apart",
     "Ezekiel 43:9; 42:20; 45:7-8", True),
    (None, "Foreigners “uncircumcised in heart and flesh” admitted to the sanctuary",
     "Ezekiel 44:6-8",
     "“No foreigner, uncircumcised in heart and flesh… shall enter my sanctuary”",
     "Ezekiel 44:9", True),
    (None, "Levites who “went far from me, going astray… after their idols”",
     "Ezekiel 44:10, 12",
     "Levites keep the gates; only the sons of Zadok “come near to me”",
     "Ezekiel 44:11-15", True),
]
EZEKIEL_8_STOPS = [  # (n, label, ref, (x, y) on the sketch)
    (1, "the image of jealousy", "8:3, 5", (318, 186)),
    (2, "the room of pictures", "8:7-12", (300, 214)),
    (3, "women weeping for Tammuz", "8:14", (404, 200)),
    (4, "twenty-five men facing the sun", "8:16", (418, 262)),
    (5, "the kings’ threshold", "43:8", (330, 418)),
]


def abominations_answered():
    h = 1310
    out = svg_open(
        h,
        "The abominations answered",
        "Above, a sketch of Solomon's temple as Ezekiel toured it in 592 BC. The house, sixty cubits by "
        "twenty with its vestibule (1 Kings 6:2-3), is drawn solid; its courts and the king's house beside "
        "it are dashed, because their measures are not given. Five places are numbered: the image of "
        "jealousy at the north inner gate (Ezekiel 8:3, 5); the room of pictures with the seventy elders "
        "(Ezekiel 8:7-12); women weeping for Tammuz at the north gate (Ezekiel 8:14); twenty-five men "
        "between the porch and the altar with their backs to the temple, worshiping the sun (Ezekiel 8:16); "
        "and the kings' threshold by the LORD's threshold (Ezekiel 43:8). Below, six rows set each "
        "defilement beside the part of Ezekiel's plan that answers it. Three links are Ezekiel's own and "
        "drawn solid: the kings' dead put far away (Ezekiel 43:7-9), no foreigner in the sanctuary "
        "(Ezekiel 44:6-9), and the Levites set at the gates while the sons of Zadok come near (Ezekiel "
        "44:10-15). Three are pairings this site draws, dashed: the north inner gate, the carved walls, and "
        "the east gate the glory enters. The plate closes with Ezekiel 43:9.",
    )
    out += heading("The Abominations Answered", "Ezekiel 8, the first temple’s defilements, and the plan of 40-46")

    # The sketch of the first temple (592 BC).
    top = 130
    out.append(text(30, top - 10, "EZEKIEL 8 · THE FIRST TEMPLE, TOURED IN VISION (592 BC)", 13, weight="bold",
                    fill=MUTED, spacing="1.2"))
    out.append(f'<rect x="30" y="{top}" width="660" height="330" rx="4" fill="{SKY_LOW}" stroke="{INK}" stroke-width="1.6"/>')
    out.append(f'<rect x="120" y="{top + 24}" width="420" height="250" fill="{COURT}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="6 4"/>')
    out.append(text(130, top + 42, "outer court · not measured", 11, italic=True, fill=MUTED))
    out.append(f'<rect x="200" y="{top + 70}" width="290" height="160" fill="{INNER}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="6 4"/>')
    out.append(text(210, top + 222, "inner court · 1 Kings 6:36", 11, italic=True, fill=MUTED))
    # The house, 60 by 20 inside, with a vestibule 10 deep (1 Kings 6:2-3), facing east.
    k = 2.6
    hx, hy = 222, top + 150 - 10 * k
    out.append(f'<rect x="{hx}" y="{hy:.1f}" width="{70 * k:.1f}" height="{20 * k:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="1.4"/>')
    out.append(f'<rect x="{hx + 2}" y="{hy + 2:.1f}" width="{20 * k - 2:.1f}" height="{20 * k - 4:.1f}" fill="{HOLY}" stroke="{INK}" stroke-width="0.7"/>')
    out.append(f'<rect x="{hx + 20 * k + 2:.1f}" y="{hy + 2:.1f}" width="{40 * k - 4:.1f}" height="{20 * k - 4:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="0.7"/>')
    out.append(text(hx + 40 * k, hy + 10 * k + 4, "the house", 11, "middle", italic=True))
    out.append(text(hx + 35 * k, hy + 20 * k + 14, "60 by 20, a vestibule 10 deep · 1 Kings 6:2-3", 10.5, "middle", italic=True, fill=MUTED))
    ax_ = hx + 70 * k + 58
    out.append(f'<rect x="{ax_ - 12:.1f}" y="{top + 138}" width="24" height="24" fill="#c86a3a" stroke="{INK}"/>')
    out.append(text(ax_, top + 176, "altar", 11, "middle", italic=True))
    for gx, gy, lab in ((345, top + 70, "north inner gate"), (345, top + 24, "north gate")):
        out.append(f'<rect x="{gx - 12}" y="{gy - 6}" width="24" height="12" fill="{EARTH_TINT}" stroke="{INK}"/>')
    out.append(f'<rect x="{490 - 6}" y="{top + 138}" width="12" height="24" fill="{EARTH_TINT}" stroke="{INK}"/>')
    out.append(f'<rect x="{540 - 6}" y="{top + 138}" width="12" height="24" fill="{EARTH_TINT}" stroke="{INK}"/>')
    # The king's house and the royal dead, wall to wall with the house (Ezekiel 43:7-8).
    out.append(f'<rect x="200" y="{top + 286}" width="290" height="34" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.1" stroke-dasharray="6 4"/>')
    out.append(text(345, top + 308, "the king’s house · placed here as a reading", 11, "middle", italic=True, fill=MUTED))
    # The men facing the sun, backs to the house (Ezekiel 8:16), with the sun to the east.
    for i in range(5):     # between the porch and the altar, facing east (Ezekiel 8:16)
        out.append(person(hx + 70 * k + 12 + i * 7, top + 156 + (i % 2) * 8, 0.42))
    out.append(f'<circle cx="640" cy="{top + 70}" r="18" fill="{GOLD}" stroke="{GOLD_EDGE}"/>')
    for a in range(0, 360, 30):
        r0, r1 = 22, 30
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        out.append(f'<path d="M{640 + r0 * ca:.1f} {top + 70 + r0 * sa:.1f} L{640 + r1 * ca:.1f} {top + 70 + r1 * sa:.1f}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>')
    out.append(text(640, top + 118, "east", 11, "middle", italic=True, fill=MUTED))
    for n, lab, ref, (x, y) in EZEKIEL_8_STOPS:
        out += callout(n, x, y + top - 130)
    ky = top + 350
    for i, (n, lab, ref, _) in enumerate(EZEKIEL_8_STOPS):
        col, row = i % 3, i // 3
        x = 44 + col * 216
        y = ky + row * 20
        out += callout(n, x, y - 4, r=8)
        out.append(text(x + 14, y, f"{lab} · {ref}", 11.5))

    # The rows: each defilement beside its answer.
    ry = ky + 64
    out.append(text(30, ry - 12, "WHAT EZEKIEL SAW · WHAT THE PLAN DOES", 13, weight="bold", fill=MUTED, spacing="1.5"))
    lw, gap = 300, 60
    y = ry
    for n, saw, ref1, plan, ref2, stated in ABOMINATIONS:
        left = [(saw, "body"), (ref1, "ref")]
        right = [(plan, "body"), (ref2, "ref")]
        lh = max(rows_height(left, lw - 20 - (26 if n else 0)), rows_height(right, lw - 20)) + 20
        c1, _ = node(30, y, lw, left, min_h=lh, fill=RED_TINT, stroke=INK)
        c2, _ = node(30 + lw + gap, y, lw, right, min_h=lh, fill=GOLD_TINT, dashed=not stated)
        out += c1 + c2
        if n:
            out += callout(n, 30 + lw - 16, y + 14, r=9)
        out += arrow(30 + lw + 6, y + lh / 2, 30 + lw + gap - 6, y + lh / 2, GOLD_EDGE, dashed=not stated, width=2)
        y += lh + 12
    out += key_solid_dashed(40, y + 8, "Ezekiel draws the link himself", "A pairing this site draws")
    out.append(text(W / 2, y + 52, "Ezekiel 8:14, the women weeping for Tammuz, is left without a pairing.",
                    12.5, "middle", italic=True, fill=MUTED))
    c, _ = closing(y + 110, "“Now let them put away their whoring and the dead bodies of their kings far from me, "
                            "and I will dwell in their midst forever.”", "Ezekiel 43:9, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 7. Who builds it: how much of each house is written down

BUILD_RANGES = [  # (house, [(book, ch, v, ch_end, v_end, kind)], who builds it, the words, ref, colour key)
    ("The tabernacle", [("Exod", 25, 8, 27, 19, "given"), ("Exod", 30, 1, 30, 10, "given"),
                        ("Exod", 30, 17, 30, 21, "given"), ("Exod", 36, 8, 38, 20, "built")],
     "Bezalel and the people, to the pattern", "“Exactly as I show you… so you shall make it”", "Exodus 25:9", "people"),
    ("Solomon’s temple", [("1Kgs", 6, 2, 6, 36, "given"), ("1Kgs", 7, 13, 7, 51, "given"),
                          ("2Chr", 3, 1, 4, 22, "retold")],
     "Solomon, to the plan David was given", "“in writing from the hand of the LORD”", "1 Chronicles 28:19", "people"),
    ("The second temple", [("Ezra", 6, 3, 6, 4, "given")],
     "the returned exiles, under a king’s decree", "“Its height shall be sixty cubits”", "Ezra 6:3", "king"),
    ("Ezekiel’s temple", [("Ezek", 40, 5, 42, 20, "given"), ("Ezek", 43, 13, 43, 17, "given"),
                          ("Ezek", 46, 19, 46, 24, "given")],
     "people, written down for them to build", "“keep its complete design… and carry them out”",
     "Ezekiel 43:11, BSB", "people"),
    ("The temple John measures", [("Rev", 11, 1, 11, 2, "given")],
     "measured, with no measures recorded", "“Rise and measure the temple of God”", "Revelation 11:1", "king"),
    ("The new Jerusalem", [("Rev", 21, 10, 21, 21, "given"), ("Rev", 22, 1, 22, 2, "given")],
     "God, and it comes down finished", "“coming down out of heaven from God”", "Revelation 21:2", "god"),
]


def count_verses(conn, book, c0, v0, c1, v1):
    return conn.execute(
        "SELECT count(*) FROM verses WHERE work_id='berean-bsb' AND book=? AND "
        "(chapter*1000+verse) BETWEEN ? AND ?", (book, c0 * 1000 + v0, c1 * 1000 + v1)).fetchone()[0]


def who_builds_it():
    import sqlite3
    sys.path.insert(0, str(ROOT / "references" / "build"))
    import source_catalog as cat
    db = cat.database("bible-text")["resolved_path"]
    if not db.exists():
        sys.exit(f"missing {db}: build it first (see references/README.md)")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = []
    for house, ranges, who, words, ref, key in BUILD_RANGES:
        given = sum(count_verses(conn, b, c0, v0, c1, v1) for b, c0, v0, c1, v1, k in ranges if k == "given")
        again = sum(count_verses(conn, b, c0, v0, c1, v1) for b, c0, v0, c1, v1, k in ranges if k != "given")
        how = next((k for *_, k in ranges if k != "given"), "")
        rows.append((house, given, again, how, who, words, ref, key, ranges))
    biggest = max(r[1] + r[2] for r in rows)

    rh = 92
    h = 250 + len(rows) * rh + 190
    out = svg_open(
        h,
        "Who builds it",
        "A bar for each house God's people are given or shown, its length the number of verses that "
        "describe its structure: "
        + "; ".join(f"{r[0]}, {r[1]} verses" + (f" and {r[2]} more describing it {'as built' if r[3] == 'built' else 'again'}" if r[2] else "") for r in rows)
        + ". The tabernacle, Solomon's temple and Ezekiel's temple are built by people to a pattern God "
        "gives (Exodus 25:9; 1 Chronicles 28:19; Ezekiel 43:11), and they carry the most measure. The "
        "second temple's measures come from Cyrus's decree (Ezra 6:3). John is told to measure a temple and "
        "records no measures (Revelation 11:1). The new Jerusalem comes down out of heaven from God "
        "(Revelation 21:2), whose designer and builder is God (Hebrews 11:10). Counts are of the verses "
        "cited, in the Berean Standard Bible's versification.",
    )
    out += heading("Who Builds It", "How much of each house is written down, and for whose hands")
    keys = {"people": (GOLD, GOLD_EDGE, "built by people to a pattern God gives"),
            "king": (EARTH_TINT, MUTED, "a king’s decree, or measured with no measures given"),
            "god": (BLUE_TINT, BLUE, "built by God and brought down finished")}
    bx0, bx1 = 40, 470
    per = (bx1 - bx0) / biggest
    y = 150
    for house, given, again, how, who, words, ref, key, ranges in rows:
        fill, edge, _ = keys[key]
        out.append(text(40, y, house, 15, weight="bold"))
        out.append(text(40 + width_of(house, 15, True) + 10, y, f"· {who}", 12.5, italic=True, fill=MUTED))
        by = y + 10
        out.append(f'<rect x="{bx0}" y="{by}" width="{max(given * per, 3):.1f}" height="20" fill="{fill}" stroke="{edge}" stroke-width="1.3"/>')
        if again:
            out.append(f'<rect x="{bx0 + given * per:.1f}" y="{by}" width="{again * per:.1f}" height="20" fill="{fill}" '
                       f'opacity="0.45" stroke="{edge}" stroke-width="1" stroke-dasharray="4 3"/>')
        total = given + again
        lab = f"{given} verses" + (f" + {again} {'as built' if how == 'built' else 'retold'}" if again else "")
        out.append(text(bx0 + total * per + 8, by + 15, lab, 13, weight="bold", fill=edge))
        out.append(text(40, by + 40, f"{words} · {ref}", 12.5, italic=True))
        cite = "; ".join(f"{b} {c0}:{v0}-{(str(c1) + ':') if c1 != c0 else ''}{v1}" for b, c0, v0, c1, v1, _ in ranges)
        out.append(text(40, by + 56, cite.replace("Exod", "Exodus").replace("1Kgs", "1 Kings").replace("2Chr", "2 Chronicles")
                        .replace("Ezek", "Ezekiel").replace("Rev", "Revelation"), 10.5, fill=MUTED))
        y += rh
    ky = y + 4
    for i, (k_, (fill, edge, lab)) in enumerate(keys.items()):
        yy = ky + i * 22
        out.append(f'<rect x="40" y="{yy - 12}" width="30" height="15" fill="{fill}" stroke="{edge}"/>')
        out.append(text(80, yy, lab, 12.5))
    out.append(f'<rect x="40" y="{ky + 54}" width="30" height="15" fill="{GOLD}" opacity="0.45" stroke="{GOLD_EDGE}" stroke-dasharray="4 3"/>')
    out.append(text(80, ky + 66, "the same house described again, as built or as retold", 12.5))
    ny = ky + 100
    out.append(f'<path d="M34 {ny - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ny, [
        "A reading of the counts: the houses people are told to build carry the most measure, because",
        "hands have to work from it. Ezekiel’s stands with Moses’ tabernacle. The city God builds comes",
        "down finished, and John is shown what it is like more than how to make it.",
    ], 12.5, 16, italic=True, fill=MUTED)
    c, _ = closing(ny + 96, "“For he was looking forward to the city that has foundations, whose designer and "
                            "builder is God.”", "Hebrews 11:10, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)

# ---------------------------------------------------------------------------------------------
# Shared small drawings for the comparison plates

LONG_CUBIT_M = 0.52      # a cubit and a handbreadth (Ezekiel 40:5): a modern estimate, about 52 cm
STADION_M = 185          # the stadion of Revelation 21:16: about 185 m, as on The New Jerusalem page


def cube(cx, base, s, fill=GOLD, edge=GOLD_EDGE, dashed_height=False, glow=False):
    """An oblique cube of side s standing on (cx, base); dashed_height for a room whose height is not given."""
    d = s * 0.45
    x0, y0 = cx - (s + d) / 2, base
    dash = ' stroke-dasharray="4 3"' if dashed_height else ""
    front = f'M{x0:.1f} {y0:.1f} h{s:.1f} v{-s:.1f} h{-s:.1f} Z'
    top = f'M{x0:.1f} {y0 - s:.1f} l{d:.1f} {-d:.1f} h{s:.1f} l{-d:.1f} {d:.1f} Z'
    side = f'M{x0 + s:.1f} {y0:.1f} l{d:.1f} {-d:.1f} v{-s:.1f} l{-d:.1f} {d:.1f} Z'
    out = []
    if glow:
        out.append(f'<circle cx="{cx:.1f}" cy="{base - s / 2:.1f}" r="{s * 0.95:.1f}" fill="url(#hs-glow)"/>')
    if dashed_height:     # the floor is stated; the walls are not
        floor = f'M{x0:.1f} {y0:.1f} h{s:.1f} l{d:.1f} {-d:.1f} h{-s:.1f} Z'
        out.append(f'<path d="{floor}" fill="{fill}" stroke="{edge}" stroke-width="1.4"/>')
        out.append(f'<path d="{front} {top} {side}" fill="none" stroke="{edge}" stroke-width="1.1"{dash}/>')
    else:
        out += [f'<path d="{side}" fill="{fill}" stroke="{edge}" stroke-width="1.2" opacity="0.8"/>',
                f'<path d="{top}" fill="#f3dc9c" stroke="{edge}" stroke-width="1.2"/>',
                f'<path d="{front}" fill="{fill}" stroke="{edge}" stroke-width="1.4"/>']
    return out


# ---------------------------------------------------------------------------------------------
# 8. The houses at one scale: tabernacle, Solomon, the second temple, Ezekiel, and the city's cube

HOUSES = [  # (name, interior length, breadth, Most Holy Place side, vestibule depth, height, refs, dashed parts)
    ("The tabernacle", 30, 10, 10, 0, "10", "Exodus 26:15-33", "breadth and the veil’s place inferred from the frames and clasps"),
    ("Solomon’s temple", 60, 20, 20, 10, "30", "1 Kings 6:2-3, 16-20", "wall thickness not given"),
    ("Ezekiel’s temple", 60, 20, 20, 12, "not given", "Ezekiel 40:48-41:4", "vestibule 12 by 41:13’s total; 40:49 has 11"),
]


def houses_at_one_scale():
    h = 1610
    out = svg_open(
        h,
        "The houses at one scale",
        "Three panels. First, footprints at one scale: Ezekiel's sanctuary, 500 cubits square (Ezekiel "
        "42:20), beside the tabernacle's court of 100 by 50 cubits (Exodus 27:18), Solomon's house of 60 by "
        "20 with its vestibule (1 Kings 6:2-3), whose courts are not measured, and the second temple, 60 "
        "cubits broad by Cyrus's decree with no length given (Ezra 6:3). A note gives the Mishnah's Temple "
        "Mount, also 500 cubits square (Middot 2:1). Second, the three houses at a larger scale, lined up "
        "at their Most Holy Places: the tabernacle's tent, 30 by 10 with an inner room of 10; Solomon's, 60 "
        "by 20 with an inner room of 20 and side rooms; Ezekiel's, with an inner room of 20, its nave of 40 "
        "and a vestibule of 12, the whole 100 by 50 with its walls and side rooms. Third, the Most Holy "
        "Place from tent to city: a cube of 10 (inferred), Solomon's cube of 20 (1 Kings 6:20), Ezekiel's "
        "square of 20 with no height given (Ezekiel 41:4), and the new Jerusalem, 12,000 stadia with length, "
        "width and height equal (Revelation 21:16), drawn far below its true size. The plate closes with "
        "Revelation 21:22.",
    )
    out.append(f'<defs><radialGradient id="hs-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fff7d6"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    out += heading("The Houses at One Scale", "From the tent to the city: the dwelling God gave measures for")

    # A. Footprints at one scale.
    top = 140
    out.append(text(30, top - 12, "1 · FOOTPRINTS AT ONE SCALE", 13, weight="bold", fill=MUTED, spacing="1.5"))
    out.append(f'<rect x="30" y="{top}" width="660" height="520" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
    k = 0.86
    ex, ey = 46, top + 20
    out.append(f'<rect x="{ex}" y="{ey}" width="{500 * k:.1f}" height="{500 * k:.1f}" fill="{COURT}" stroke="{INK}" stroke-width="1.6"/>')
    out.append(f'<rect x="{ex + 200 * k:.1f}" y="{ey + 200 * k:.1f}" width="{100 * k:.1f}" height="{100 * k:.1f}" fill="{INNER}" stroke="{INK}"/>')
    out.append(f'<rect x="{ex + 100 * k:.1f}" y="{ey + 225 * k:.1f}" width="{100 * k:.1f}" height="{50 * k:.1f}" fill="{STONE}" stroke="{INK}"/>')
    out.append(f'<rect x="{ex + 115 * k:.1f}" y="{ey + 240 * k:.1f}" width="{20 * k:.1f}" height="{20 * k:.1f}" fill="{HOLY}" stroke="{INK}" stroke-width="0.6"/>')
    out.append(f'<rect x="{ex}" y="{ey + 200 * k:.1f}" width="{80 * k:.1f}" height="{100 * k:.1f}" fill="{STONE}" stroke="{INK}"/>')
    for gx, gy, gw, gh in ((450, 237.5, 50, 25), (237.5, 0, 25, 50), (237.5, 450, 25, 50),
                           (300, 237.5, 50, 25), (237.5, 150, 25, 50), (237.5, 300, 25, 50)):
        out.append(f'<rect x="{ex + gx * k:.1f}" y="{ey + gy * k:.1f}" width="{gw * k:.1f}" height="{gh * k:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="0.8"/>')
    out.append(text(ex + 250 * k, ey + 500 * k + 18, "Ezekiel’s sanctuary · 500 by 500 · Ezekiel 42:20", 12, "middle", "bold"))
    # The others, at the same scale, in a column.
    cx0 = ex + 500 * k + 22
    yy = ey + 6
    out.append(text(cx0, yy + 6, "the tabernacle’s court", 11.5, weight="bold"))
    out.append(text(cx0, yy + 20, "100 by 50 · Exodus 27:18", 10.5, italic=True, fill=MUTED))
    out.append(f'<rect x="{cx0}" y="{yy + 28}" width="{100 * k:.1f}" height="{50 * k:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<rect x="{cx0 + 20 * k:.1f}" y="{yy + 28 + 20 * k:.1f}" width="{30 * k:.1f}" height="{10 * k:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="0.7"/>')
    yy += 28 + 50 * k + 28
    out.append(text(cx0, yy + 6, "Solomon’s house", 11.5, weight="bold"))
    out.append(text(cx0, yy + 20, "60 by 20, vestibule 10 · 1 Kings 6:2-3", 10.5, italic=True, fill=MUTED))
    out.append(f'<rect x="{cx0}" y="{yy + 28}" width="{70 * k:.1f}" height="{20 * k:.1f}" fill="{STONE}" stroke="{INK}" stroke-width="1.2"/>')
    out.append(f'<rect x="{cx0 - 8}" y="{yy + 24}" width="{70 * k + 16:.1f}" height="{20 * k + 8:.1f}" fill="none" stroke="{INK}" stroke-width="0.9" stroke-dasharray="4 3"/>')
    out.append(text(cx0, yy + 66, "its courts are not measured", 10.5, italic=True, fill=MUTED))
    yy += 92
    out.append(text(cx0, yy + 6, "the second temple", 11.5, weight="bold"))
    out.append(text(cx0, yy + 20, "60 broad, 60 high · Ezra 6:3", 10.5, italic=True, fill=MUTED))
    out.append(f'<rect x="{cx0}" y="{yy + 28}" width="{60 * k:.1f}" height="{24 * k:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="4 3"/>')
    out.append(text(cx0, yy + 66, "no length is given", 10.5, italic=True, fill=MUTED))
    yy += 92
    out.append(f'<path d="M{cx0} {yy} H{cx0 + 100 * k:.1f}" stroke="{INK}" stroke-width="2"/>')
    out.append(text(cx0, yy + 16, "100 cubits, about 52 m", 10.5, italic=True, fill=MUTED))
    out += lines_at(cx0, yy + 46, ["The Mishnah gives the", "Temple Mount of Herod’s", "day the same 500 by",
                                   "500 (Middot 2:1). It is", "a tradition, and later", "than Ezekiel."],
                    11, 14, italic=True, fill=MUTED)
    out.append(f'<path d="M{cx0 - 8} {yy + 34} V{yy + 120}" stroke="{INK}" stroke-width="1" stroke-dasharray="4 3"/>')
    out += lines_at(46, top + 492, [
        "The tabernacle’s whole court would fit in Ezekiel’s inner court twice over. On the Hebrew’s “500 reeds”",
        "(Ezekiel 42:16) the outer square would be 3,000 cubits a side, six times the width drawn here.",
    ], 11.5, 14, italic=True, fill=MUTED)
    # B. The houses themselves, lined up at the inner room.
    by = top + 570
    out.append(text(30, by - 12, "2 · THE HOUSES, LINED UP AT THE MOST HOLY PLACE", 13, weight="bold", fill=MUTED, spacing="1.5"))
    out.append(f'<rect x="30" y="{by}" width="660" height="370" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
    s3 = 4.0
    x0 = 70
    rows_y = [by + 30, by + 108, by + 222]
    for (name, length, breadth, mhp, vest, height, ref, note), ry in zip(HOUSES, rows_y):
        out.append(text(x0, ry, name, 13.5, weight="bold"))
        out.append(text(x0 + width_of(name, 13.5, True) + 10, ry, f"{ref} · height {height}", 11.5, italic=True, fill=MUTED))
        y0 = ry + 12
        dashed = name == "The tabernacle"
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        if name == "Ezekiel’s temple":   # walls and side rooms drawn from the same runs as the plan
            out.append(f'<rect x="{x0}" y="{y0}" width="{100 * s3 * 0.86:.1f}" height="{50 * s3 * 0.86 * 0.62:.1f}" fill="none"/>')
        total = length + vest
        out.append(f'<rect x="{x0}" y="{y0}" width="{mhp * s3:.1f}" height="{breadth * s3:.1f}" fill="{HOLY}" stroke="{INK}" stroke-width="1.2"{dash}/>')
        out.append(f'<rect x="{x0 + mhp * s3:.1f}" y="{y0}" width="{(length - mhp) * s3:.1f}" height="{breadth * s3:.1f}" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>')
        if vest:
            out.append(f'<rect x="{x0 + length * s3:.1f}" y="{y0}" width="{vest * s3:.1f}" height="{breadth * s3:.1f}" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.2"/>')
        out.append(text(x0 + mhp * s3 / 2, y0 + breadth * s3 / 2 + 4, f"{mhp}", 12, "middle", "bold"))
        out.append(text(x0 + (mhp + length) * s3 / 2, y0 + breadth * s3 / 2 + 4,
                        f"{length - mhp}" + (" · holy place" if breadth * s3 > 30 else ""), 11.5, "middle", italic=True))
        if vest:
            out.append(text(x0 + (length + vest / 2) * s3, y0 + breadth * s3 / 2 + 4, f"{vest}", 11.5, "middle", italic=True))
        out.append(text(x0 + total * s3 + 10, y0 + breadth * s3 / 2 + 4, note, 11, italic=True, fill=MUTED))
    out.append(f'<path d="M{x0} {by + 20} V{by + 336}" stroke="{GOLD_EDGE}" stroke-width="1" stroke-dasharray="2 3"/>')
    out.append(text(x0, by + 354, "the west wall of each inner room, aligned", 11, italic=True, fill=GOLD_EDGE))
    out.append(text(W - 46, by + 354, f"interiors only · 10 cubits = {10 * s3:.0f} units", 11, "end", italic=True, fill=MUTED))

    # C. The Most Holy Place from tent to city.
    cy = by + 410
    out.append(text(30, cy - 12, "3 · THE MOST HOLY PLACE, FROM TENT TO CITY", 13, weight="bold", fill=MUTED, spacing="1.5"))
    out.append(f'<rect x="30" y="{cy}" width="660" height="330" rx="4" fill="{GOLD_TINT}" stroke="{INK}" stroke-width="1.4"/>')
    base = cy + 206
    items = [(110, 10 * 3.4, False, "Tabernacle", "10 cubits a side", "a reconstruction"),
             (240, 20 * 3.4, False, "Solomon", "20 by 20 by 20", "1 Kings 6:20"),
             (380, 20 * 3.4, True, "Ezekiel", "20 by 20, no height", "Ezekiel 41:4"),
             (560, 124, False, "The new Jerusalem", "12,000 stadia, all equal", "Revelation 21:16")]
    for x, s_, dashed_h, name, size, ref in items:
        out += cube(x, base, s_, dashed_height=dashed_h, glow=name.startswith("The new"))
        if name == "Tabernacle":
            out.append(f'<path d="M{x - 30} {base + 4} h60" stroke="{INK}" stroke-width="1" stroke-dasharray="4 3"/>')
        out.append(text(x, base + 26, name, 13, "middle", "bold"))
        out.append(text(x, base + 42, size, 11.5, "middle", italic=True))
        out.append(text(x, base + 57, ref, 11, "middle", italic=True, fill=MUTED))
    nj_km = 12000 * STADION_M / 1000
    wider = round(12000 * STADION_M / (20 * LONG_CUBIT_M), -5)
    out.append(text(560, base + 74, f"drawn far below its size: about {nj_km:,.0f} km a side,", 11, "middle", italic=True, fill=RED))
    out.append(text(560, base + 88, f"some {wider:,.0f} times as wide as Solomon’s room", 11, "middle", italic=True, fill=RED))
    out.append(f'<path d="M34 {cy + 308} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out.append(text(60, cy + 312, "Dashed: inferred. The tabernacle’s room is reckoned from its frames; John does not name the inner room.",
                    11.5, italic=True, fill=MUTED))
    c, _ = closing(cy + 384, "“And I saw no temple in the city, for its temple is the Lord God the Almighty and the Lamb.”",
                   "Revelation 21:22, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 9. Two cities: Ezekiel 48:30-35 beside Revelation 21:9-22:5

EZEKIEL_GATES = {  # Ezekiel 48:31-34, each side's three in the order listed
    "north": ["Reuben", "Judah", "Levi"],
    "east": ["Joseph", "Benjamin", "Dan"],
    "south": ["Simeon", "Issachar", "Zebulun"],
    "west": ["Gad", "Asher", "Naphtali"],
}
TWO_CITIES = [  # (matter, Ezekiel, ref, John, ref, kept?)
    ("A very high mountain", "“set me down on a very high mountain”", "Ezekiel 40:2",
     "“a great, high mountain”", "Revelation 21:10", True),
    ("Twelve gates", "three a side, named for the tribes in order", "Ezekiel 48:31-34",
     "the tribes’ names, no order given", "Revelation 21:12-13", True),
    ("Measured", "a reed of six long cubits", "Ezekiel 40:3, 5",
     "“a measuring rod of gold”", "Revelation 21:15", True),
    ("River and trees", "from under the threshold to the sea", "Ezekiel 47:1-12",
     "from the throne, through the street", "Revelation 22:1-2", True),
    ("The presence", "“The LORD Is There”", "Ezekiel 48:35",
     "“his name will be on their foreheads”", "Revelation 22:4", True),
    ("Shape and size", "a square, 4,500 cubits a side", "Ezekiel 48:16",
     "a cube, 12,000 stadia", "Revelation 21:16", False),
    ("The temple", "in the priests’ strip, apart from the city", "Ezekiel 48:10, 15",
     "“I saw no temple in the city”", "Revelation 21:22", False),
    ("What the city is", "“for common use”", "Ezekiel 48:15",
     "“nothing unclean will ever enter it”", "Revelation 21:27", False),
    ("The sea", "fishermen spread their nets", "Ezekiel 47:10",
     "“the sea was no more”", "Revelation 21:1", False),
    ("Death", "priests may mourn a father or mother", "Ezekiel 44:25",
     "“death shall be no more”", "Revelation 21:4", False),
    ("Offerings", "sin offerings to make atonement", "Ezekiel 45:17",
     "none named; the Lamb its temple and its lamp", "Revelation 21:22-23", False),
    ("Foundations", "none named", "Ezekiel 48:30-35",
     "the twelve apostles’ names", "Revelation 21:14", False),
]


def city_plan(cx, cy, s, gates, label_sides=True, pearl=False, g=7):
    """A square city of side s with three gates a side. gates maps a side to three names, or None."""
    x0, y0 = cx - s / 2, cy - s / 2
    out = [f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{s:.1f}" height="{s:.1f}" fill="{CARD if not pearl else GOLD}" '
           f'stroke="{INK}" stroke-width="{4 if pearl else 2.2}"/>']
    for side, names in gates.items():
        for i in range(3):
            t = (i + 1) / 4
            if side == "north": gx, gy, ang = x0 + s * t, y0, 0
            elif side == "south": gx, gy, ang = x0 + s * t, y0 + s, 0
            elif side == "east": gx, gy, ang = x0 + s, y0 + s * t, 90
            else: gx, gy, ang = x0, y0 + s * t, 90
            if pearl:
                out.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="{g}" fill="#fbf7ee" stroke="{MUTED}" stroke-width="1.2"/>')
            else:
                out.append(f'<rect x="{gx - g:.1f}" y="{gy - g:.1f}" width="{2 * g}" height="{2 * g}" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.2"/>')
            if names:
                off = 20
                lx = gx + (off if side == "east" else -off if side == "west" else 0)
                ly = gy + (-12 if side == "north" else 22 if side == "south" else 4)
                anchor = "start" if side == "east" else "end" if side == "west" else "middle"
                if side in ("east", "west"):
                    out.append(text(lx, ly, names[i], 11, anchor, italic=True))
                else:
                    out.append(text(lx, ly, names[i], 11, anchor, italic=True))
    return out


def two_cities():
    h = 1540
    ratio = 12000 * STADION_M / (4500 * LONG_CUBIT_M)
    out = svg_open(
        h,
        "Two cities",
        "Above, two city plans side by side, not to one scale. Left, Ezekiel's city, 4,500 cubits square, "
        "with three gates a side named for the tribes: on the north Reuben, Judah and Levi; on the east "
        "Joseph, Benjamin and Dan; on the south Simeon, Issachar and Zebulun; on the west Gad, Asher and "
        "Naphtali (Ezekiel 48:30-34); its name, The LORD Is There (Ezekiel 48:35). Right, John's city, "
        "foursquare, with twelve gates of pearl, three a side, the tribes' names on them in no stated order "
        "(Revelation 21:12-13, 21), the throne of God and of the Lamb, the river and the tree of life "
        "(Revelation 22:1-2), and no temple (Revelation 21:22). In the middle, the two at one scale: "
        f"John's city is about {ratio:,.0f} times as wide as Ezekiel's, which shrinks to a dot. Below, a "
        "table of what John keeps from Ezekiel (the high mountain, the twelve gates, the measuring, the river "
        "and trees, the presence) and what he changes (a cube for a square, no temple, nothing common or "
        "unclean, no sea, no death, no offerings, the apostles' names on the foundations). The plate closes "
        "with Revelation 21:3.",
    )
    out += heading("Two Cities", "Ezekiel 48:30-35 beside Revelation 21:9-22:5")
    top = 150
    out.append(text(30, top - 14, "EZEKIEL’S CITY · EZEKIEL 48:30-35", 13, weight="bold", fill=MUTED, spacing="1.2"))
    out.append(text(380, top - 14, "JOHN’S CITY · REVELATION 21:9-22:5", 13, weight="bold", fill=MUTED, spacing="1.2"))
    s = 200
    ecx, ccx, cy = 195, 540, top + 160
    out.append(f'<rect x="{ecx - s / 2 - 34}" y="{cy - s / 2 - 30}" width="{s + 68}" height="{s + 64}" fill="{EARTH_TINT}" '
               f'stroke="{MUTED}" stroke-width="0.8" stroke-dasharray="4 3"/>')
    out += city_plan(ecx, cy, s, EZEKIEL_GATES)
    out += lines_at(ecx, cy - 6, ["“The LORD", "Is There”"], 14, 18, "middle", italic=True)
    out.append(text(ecx, cy + 34, "Ezekiel 48:35", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ecx, cy + s / 2 + 58, "open land, 250 cubits around · 48:17", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ecx, cy + s / 2 + 72, "no temple within: it stands in the priests’ strip", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ecx, cy + s / 2 + 86, "the order along each side is listed, its direction not stated", 11, "middle", italic=True, fill=MUTED))
    # John's city: the glory is its light (Revelation 21:23), the river runs from the throne.
    out.append(f'<defs><radialGradient id="tc-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fffbe8"/>'
               f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    out += city_plan(ccx, cy, s, {k: None for k in EZEKIEL_GATES}, pearl=True)
    out.append(f'<circle cx="{ccx}" cy="{cy - 30}" r="70" fill="url(#tc-glow)"/>')
    out.append(f'<path d="M{ccx - 14} {cy - 30} V{cy - 52} Q{ccx} {cy - 62} {ccx + 14} {cy - 52} V{cy - 30} Z" fill="#fff4cf" stroke="{GOLD_EDGE}" stroke-width="1.4"/>')
    out.append(f'<path d="M{ccx} {cy - 30} V{cy + s / 2 - 8}" stroke="#a9cbe6" stroke-width="10"/>')
    out.append(tree(ccx - 22, cy + 52, 30))
    out.append(tree(ccx + 22, cy + 52, 30))
    out.append(text(ccx, cy - 72, "the throne · 22:1", 11, "middle", italic=True, extra=HALO))
    out.append(text(ccx + 60, cy + 6, "no temple", 12, "middle", "bold", fill=RED, extra=HALO))
    out.append(text(ccx + 60, cy + 20, "21:22", 10.5, "middle", italic=True, fill=MUTED, extra=HALO))
    out.append(text(ccx, cy + s / 2 + 28, "gates of pearl, an angel at each · 21:12, 21", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ccx, cy + s / 2 + 44, "on the gates, the tribes’ names; order not given", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ccx, cy + s / 2 + 58, "east, north, south, west · 21:13", 11, "middle", italic=True, fill=MUTED))
    out.append(text(ccx, cy + s / 2 + 72, "length, width and height equal · 21:16", 11, "middle", italic=True, fill=MUTED))

    # One scale.
    sy = cy + s / 2 + 120
    out.append(text(30, sy - 12, "AT ONE SCALE", 13, weight="bold", fill=MUTED, spacing="1.5"))
    big = 250
    bx, byy = 60, sy + 10
    out.append(f'<rect x="{bx}" y="{byy}" width="{big}" height="{big}" fill="{GOLD}" opacity="0.85" stroke="{GOLD_EDGE}" stroke-width="2"/>')
    dot = big / ratio
    dx, dy = bx + big / 2, byy + big / 2
    out.append(f'<rect x="{dx - max(dot, 1.2) / 2:.2f}" y="{dy - max(dot, 1.2) / 2:.2f}" width="{max(dot, 1.2):.2f}" height="{max(dot, 1.2):.2f}" fill="{INK}"/>')
    out.append(f'<circle cx="{dx}" cy="{dy}" r="9" fill="none" stroke="{RED}" stroke-width="1.6"/>')
    out.append(f'<path d="M{dx + 9} {dy - 3} L470 {byy + 60}" stroke="{RED}" stroke-width="1" stroke-dasharray="3 3"/>')
    out.append(f'<circle cx="530" cy="{byy + 105}" r="70" fill="{CARD}" stroke="{RED}" stroke-width="1.6"/>')
    out += city_plan(530, byy + 105, 70, {k: None for k in EZEKIEL_GATES}, g=4)
    out.append(text(530, byy + 195, "Ezekiel’s city, magnified", 11.5, "middle", italic=True, fill=RED))
    out.append(text(bx + big / 2, byy + big + 20, f"John’s city, about {12000 * STADION_M / 1000:,.0f} km a side", 12, "middle", "bold"))
    out.append(text(bx + big / 2, byy + big + 36, f"Ezekiel’s, about {4500 * LONG_CUBIT_M / 1000:.1f} km: one in {ratio:,.0f} of the width", 11.5, "middle", italic=True, fill=MUTED))
    out += lines_at(390, byy + 228, [
        "Cubit about 52 cm, stadion about 185 m;",
        "both are modern estimates. Any value for",
        "either leaves the ratio near a thousand.",
    ], 11, 14, italic=True, fill=MUTED)

    # What John keeps, and what he changes.
    ty = byy + big + 84
    out.append(text(30, ty - 12, "WHAT JOHN KEEPS · WHAT JOHN CHANGES", 13, weight="bold", fill=MUTED, spacing="1.5"))
    cols = [44, 200, 450]
    out.append(text(cols[1], ty + 12, "EZEKIEL", 11.5, weight="bold", fill=MUTED, spacing="1"))
    out.append(text(cols[2], ty + 12, "JOHN", 11.5, weight="bold", fill=MUTED, spacing="1"))
    rh = 36
    for i, (matter, ez, r1, jo, r2, kept) in enumerate(TWO_CITIES):
        y = ty + 24 + i * rh
        if i == 5:
            out.append(f'<path d="M30 {y - 2} H690" stroke="{INK}" stroke-width="1"/>')
        out.append(f'<rect x="30" y="{y}" width="660" height="{rh}" fill="{GOLD_TINT if kept else RED_TINT}" opacity="{0.55 if i % 2 else 0.85}"/>')
        out.append(text(cols[0], y + 15, matter, 12.5, weight="bold"))
        out.append(text(cols[0], y + 29, "kept" if kept else "changed", 10.5, italic=True, fill=GOLD_EDGE if kept else RED))
        out.append(text(cols[1], y + 15, ez, 12))
        out.append(text(cols[1], y + 29, r1, 10.5, italic=True, fill=MUTED))
        out.append(text(cols[2], y + 15, jo, 12))
        out.append(text(cols[2], y + 29, r2, 10.5, italic=True, fill=MUTED))
    out.append(f'<rect x="30" y="{ty + 24}" width="660" height="{len(TWO_CITIES) * rh}" fill="none" stroke="{INK}" stroke-width="1.2"/>')
    fy = ty + 24 + len(TWO_CITIES) * rh + 64
    c, _ = closing(fy, "“Behold, the dwelling place of God is with man. He will dwell with them, and they will be "
                       "his people, and God himself will be with them as their God.”", "Revelation 21:3, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# 10. The dwellings across the eight days: each house on the site's chronology

CHRONOLOGY = ROOT / "docs" / "data" / "chronology.json"


def chronology_am():
    """id -> Anno Mundi year from docs/data/chronology.json (AM 3959 is AD 1; no year zero)."""
    data = json.loads(CHRONOLOGY.read_text(encoding="utf-8"))
    am = {}
    for key in ("genesis_markers", "milestones", "anchor_table"):
        for e in data[key]:
            if "am_year" in e and e["am_year"] is not None:
                am[e["id"]] = e["am_year"]
            elif e.get("gregorian_year") is not None:
                g = e["gregorian_year"]
                am[e["id"]] = g + 3959 if g < 0 else g + 3958
    am["eighth_day"] = data["eighth_day"]["am_start"]
    am["day7"] = next(d["am_start"] for d in data["millennial_days"] if d["is_millennial_reign"])
    return am


def ad(year):
    return year + 3958


def bc(year):
    return 3959 - year


def dwellings_across_the_ages():
    am = chronology_am()
    need = ["exodus_early_date", "anchor_01", "anchor_02", "anchor_11", "anchor_12", "anchor_13", "anchor_16",
            "anchor_18", "anchor_28", "anchor_29", "anchor_36", "anchor_37", "anchor_41", "day7", "eighth_day"]
    missing = [n for n in need if n not in am]
    assert not missing, f"chronology.json no longer has {missing}"
    tabernacle_up = am["exodus_early_date"] + 1           # "in the first month in the second year" (Exodus 40:17)
    glory_leaves = am["anchor_11"] + 5                    # the sixth year of Jehoiachin's exile (Ezekiel 8:1)
    temple_falls_70 = ad(70)                              # AD 70, not in the anchor table
    today = ad(datetime.date.today().year)

    top, band = 214, 128
    y_of = lambda a: top + a / 1000 * band               # noqa: E731
    h = top + 8 * band + 760
    lanes = [["The", "presence"], ["The", "tabernacle"], ["Solomon’s", "temple"], ["The second", "temple"],
             ["His body"], ["The church"], ["A temple", "defiled"], ["Ezekiel’s", "temple"], ["The new", "Jerusalem"]]
    lx0, lw = 128, 62
    LX = lambda i: lx0 + i * lw + lw / 2                 # noqa: E731

    out = svg_open(
        h,
        "The dwellings across the eight days",
        "A chart of God's dwellings on this site's chronology, time running down through seven thousand-year "
        "days and an eighth. Nine lanes. The presence: in Eden (Genesis 3:8); filling the tabernacle from "
        f"{bc(tabernacle_up)} BC (Exodus 40:34) and Solomon's temple from {bc(am['anchor_02'])} BC (2 Chronicles "
        f"7:1); leaving in {bc(glory_leaves)} BC (Ezekiel 10-11); absent from the second temple; dwelling among "
        "us in Jesus (John 1:14); dwelling in His people by the Spirit (1 Corinthians 3:16); filling Ezekiel's "
        "temple in the thousand years (Ezekiel 43:5); and in the new Jerusalem, whose light is the glory of "
        f"God (Revelation 21:23). The tabernacle from {bc(tabernacle_up)} BC to {bc(am['anchor_02'])} BC. "
        f"Solomon's temple from {bc(am['anchor_01'])} BC to its burning in {bc(am['anchor_12'])} BC. The second "
        f"temple from {bc(am['anchor_16'])} BC, finished {bc(am['anchor_18'])} BC, defiled {bc(am['anchor_28'])} BC, "
        f"rebuilt by Herod from {bc(am['anchor_36'])} BC, destroyed AD 70. Jesus' body, the temple He would "
        "raise (John 2:19-21). The church, God's temple now. A temple defiled in the tribulation (2 "
        "Thessalonians 2:4; Revelation 11:1-2), undated. Ezekiel's temple, seen in "
        f"{bc(am['anchor_13'])} BC and built in the seventh day, the thousand years. The new Jerusalem in the "
        "eighth day, with no temple and no end. Which day each millennium is, is this site's reading.",
    )
    out += heading("The Dwellings Across the Eight Days", "Every house God filled, or will fill, on one line of time", size=22)

    # Lane headers.
    for i, words in enumerate(lanes):
        x = LX(i)
        icon_y = top - 64
        if i == 0:
            out.append(pict("radiance", x, icon_y, 30))
        elif i == 1:
            out.append(pict("tent_stars", x, icon_y, 30))
        elif i in (2, 3, 6):
            out.append(pict("temple", x, icon_y, 30))
        elif i == 4:
            out.append(pict("cross", x, icon_y, 30))
        elif i == 5:
            out.append(pict("people", x, icon_y, 30))
        elif i == 7:
            out.append(f'<rect x="{x - 14}" y="{icon_y - 14}" width="28" height="28" fill="{COURT}" stroke="{INK}"/>'
                       f'<rect x="{x - 5}" y="{icon_y - 5}" width="10" height="10" fill="{INNER}" stroke="{INK}" stroke-width="0.8"/>'
                       f'<path d="M{x - 12} {icon_y} H{x + 14}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>')
        else:
            out += cube(x, icon_y + 13, 22, glow=False)
        for j, wd in enumerate(words):
            out.append(text(x, top - 30 + j * 12, wd, 10, "middle", "bold"))

    # The eight days.
    for d in range(8):
        y = y_of(d * 1000)
        fill = GOLD_TINT if d == 6 else (BLUE_TINT if d == 7 else (EARTH_TINT if d % 2 == 0 else PAPER))
        hh = band if d < 7 else band + 30
        out.append(f'<rect x="24" y="{y:.1f}" width="{W - 48}" height="{hh}" fill="{fill}" opacity="0.55"/>')
        out.append(f'<path d="M24 {y:.1f} H{W - 24}" stroke="{INK}" stroke-width="0.6"/>')
        out.append(text(32, y + 22, f"DAY {d + 1}", 16, weight="bold", spacing="1", fill=GOLD_EDGE if d >= 6 else INK))
        if d < 7:
            a0, a1 = d * 1000, d * 1000 + 1000
            lab0 = f"{bc(a0)} BC" if a0 < 3959 else f"AD {a0 - 3958}"
            lab1 = f"{bc(a1)} BC" if a1 < 3959 else f"AD {a1 - 3958}"
            out.append(text(32, y + 38, f"AM {a0:,}–{a1:,}", 10.5, fill=MUTED))
            out.append(text(32, y + 51, f"{lab0} –", 10.5, fill=MUTED))
            out.append(text(32, y + 64, lab1, 10.5, fill=MUTED))
        if d == 6:
            out.append(text(32, y + 82, "the thousand", 10.5, italic=True))
            out.append(text(32, y + 95, "years · Rev 20", 10.5, italic=True))
        if d == 7:
            out.append(text(32, y + 38, "the new", 10.5, italic=True))
            out.append(text(32, y + 51, "creation", 10.5, italic=True))
            out.append(text(32, y + 64, "Rev 21:1", 10.5, italic=True, fill=MUTED))
    for i in range(len(lanes) + 1):
        x = lx0 + i * lw
        out.append(f'<path d="M{x} {top - 8} V{y_of(8000) + 30:.1f}" stroke="{MUTED}" stroke-width="0.4" stroke-dasharray="2 4"/>')

    def bar(i, a0, a1, fill, edge=INK, dashed=False, w=16, label=None, open_end=False, opacity=1):
        x = LX(i) - w / 2
        y0, y1 = y_of(a0), y_of(a1)
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        res = [f'<rect x="{x:.1f}" y="{y0:.1f}" width="{w}" height="{max(y1 - y0, 2.5):.1f}" fill="{fill}" stroke="{edge}" '
               f'stroke-width="1.1" opacity="{opacity}"{dash}/>']
        if open_end:
            res.append(arrow_head(LX(i), y1 + 10, 90, 12, edge))
        return res

    def note(i, a, s_, colour=INK, dy=4, side=1, size=10):
        x = LX(i) + side * 11
        return text(x, y_of(a) + dy, s_, size, "start" if side > 0 else "end", fill=colour, italic=True, extra=HALO)

    # The presence (lane 0).
    out.append(f'<circle cx="{LX(0)}" cy="{y_of(0) + 8:.1f}" r="6" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-dasharray="2 2"/>')
    out.append(note(0, 0, "Eden", dy=12))
    out.append(note(0, 0, "Gen 3:8", MUTED, dy=24, size=9))
    out += bar(0, tabernacle_up, glory_leaves, GOLD, GOLD_EDGE)
    out += bar(0, am["anchor_37"], am["anchor_41"], GOLD, GOLD_EDGE)
    out += bar(0, am["anchor_41"], today, GOLD, GOLD_EDGE, opacity=0.5)
    out += bar(0, today, am["day7"] - 12, GOLD, GOLD_EDGE, dashed=True, opacity=0.35)
    out += bar(0, am["day7"], am["eighth_day"], GOLD, GOLD_EDGE)
    out += bar(0, am["eighth_day"], am["eighth_day"] + 900, GOLD, GOLD_EDGE, open_end=True)
    out.append(f'<path d="M{LX(0)} {y_of(glory_leaves):.1f} V{y_of(am["anchor_37"]):.1f}" stroke="{RED}" stroke-width="1" stroke-dasharray="1 3"/>')
    out.append(text(LX(0) + 4, y_of((glory_leaves + am["anchor_37"]) / 2) - 18, "the glory", 9.5, fill=RED, italic=True, extra=HALO))
    out.append(text(LX(0) + 4, y_of((glory_leaves + am["anchor_37"]) / 2) - 7, "gone, 592 BC", 9.5, fill=RED, italic=True, extra=HALO))
    # Lane 1: the tabernacle.
    out += bar(1, tabernacle_up, am["anchor_02"], STONE)
    out.append(note(1, tabernacle_up, f"{bc(tabernacle_up)} BC"))
    # Lane 2: Solomon's temple.
    out += bar(2, am["anchor_01"], am["anchor_12"], STONE)
    out.append(note(2, am["anchor_01"], f"{bc(am['anchor_01'])} BC"))
    out.append(note(2, am["anchor_12"], f"{bc(am['anchor_12'])} BC", RED))
    # Lane 3: the second temple, rebuilt by Herod.
    out += bar(3, am["anchor_16"], temple_falls_70, CARD)
    out += bar(3, am["anchor_36"], temple_falls_70, STONE)
    out.append(f'<path d="M{LX(3) - 10} {y_of(am["anchor_28"]):.1f} h20" stroke="{RED}" stroke-width="2.4"/>')
    out.append(note(3, am["anchor_16"], f"{bc(am['anchor_16'])} BC"))
    out.append(note(3, am["anchor_28"], f"defiled {bc(am['anchor_28'])} BC", RED))
    out.append(note(3, am["anchor_36"], "Herod", dy=-2))
    out.append(note(3, temple_falls_70, "AD 70", RED, dy=12))
    # Lane 4: the temple of His body (John 2:19-21).
    out += bar(4, am["anchor_37"], am["anchor_41"], GOLD, GOLD_EDGE)
    out.append(note(4, am["anchor_37"], "John 2:21", dy=-3))
    # Lane 5: the church, God's temple now (1 Corinthians 3:16).
    out += bar(5, am["anchor_41"], today, BLUE_TINT, BLUE)
    out += bar(5, today, am["day7"] - 12, BLUE_TINT, BLUE, dashed=True, opacity=0.5)
    out.append(note(5, am["anchor_41"] + 300, "1 Cor 3:16"))
    # Lane 6: the temple defiled in the tribulation: placed by order, not dated.
    # Drawn on the day 6/7 boundary because it comes before His return; no date is given (Mark 13:32).
    yb = y_of(am["day7"])
    out.append(f'<rect x="{LX(6) - 9}" y="{yb - 9:.1f}" width="18" height="18" fill="{RED_TINT}" stroke="{RED}" '
               f'stroke-width="1.2" stroke-dasharray="3 2" transform="rotate(45 {LX(6)} {yb:.1f})"/>')
    for j, w_ in enumerate(("undated:", "before His", "return")):
        out.append(text(LX(6), yb + 26 + j * 11, w_, 9.5, "middle", fill=RED, italic=True))
    # Lane 7: Ezekiel's temple: seen in 573 BC, built in the seventh day.
    out.append(f'<circle cx="{LX(7)}" cy="{y_of(am["anchor_13"]):.1f}" r="6" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
    out.append(note(7, am["anchor_13"], f"seen {bc(am['anchor_13'])} BC", side=-1))
    out.append(f'<path d="M{LX(7)} {y_of(am["anchor_13"]) + 7:.1f} V{y_of(am["day7"]) - 12:.1f}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    out.append(arrow_head(LX(7), y_of(am["day7"]) - 4, 90, 10, INK))
    out += bar(7, am["day7"], am["eighth_day"], STONE, INK, w=22)
    out.append(f'<circle cx="{LX(7)}" cy="{y_of(am["day7"] + 500):.1f}" r="9" fill="url(#dw-glow)"/>')
    out.append(note(7, am["day7"] + 420, "Ezek 43:5", side=-1))
    # Lane 8: the new Jerusalem, with no end.
    out += bar(8, am["eighth_day"], am["eighth_day"] + 900, GOLD, GOLD_EDGE, w=22, open_end=True)
    out += cube(LX(8), y_of(am["eighth_day"] + 450), 16)
    out.append(note(8, am["eighth_day"] + 150, "Rev 21:2", side=-1))
    out.insert(1, f'<defs><radialGradient id="dw-glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#fffbe8"/>'
                  f'<stop offset="1" stop-color="{GOLD}" stop-opacity="0"/></radialGradient></defs>')
    # Today.
    out.append(f'<path d="M24 {y_of(today):.1f} H{W - 24}" stroke="{RED}" stroke-width="1" stroke-dasharray="6 3"/>')
    out.append(text(W - 28, y_of(today) - 4, f"today · AD {datetime.date.today().year}", 10.5, "end", "bold", fill=RED, extra=HALO))

    # The crowded centuries, enlarged: 1500 BC to AD 100 on a horizontal line.
    zy = y_of(8000) + 84
    z0, z1 = bc(1500), ad(100)
    ZX = lambda a: 150 + (a - z0) / (z1 - z0) * 530          # noqa: E731
    out.append(text(30, zy - 14, "DAYS 3 AND 4 ENLARGED · 1500 BC TO AD 100", 13, weight="bold", fill=MUTED, spacing="1.5"))
    zrows = [("The presence", 0), ("The tabernacle", 1), ("Solomon’s temple", 2), ("The second temple", 3), ("His body", 4)]
    zh = 34
    out.append(f'<rect x="30" y="{zy}" width="660" height="{len(zrows) * zh + 44}" rx="4" fill="{CARD}" stroke="{INK}" stroke-width="1.2"/>')
    for yr in range(1400, -1, -200):
        a_ = bc(yr) if yr else ad(1)
        out.append(f'<path d="M{ZX(a_):.1f} {zy + 6} V{zy + len(zrows) * zh + 10}" stroke="{MUTED}" stroke-width="0.4" stroke-dasharray="2 3"/>')
        out.append(text(ZX(a_), zy + len(zrows) * zh + 26, f"{yr} BC" if yr else "AD 1", 10, "middle", fill=MUTED))
    for name, i in zrows:
        y = zy + 14 + i * zh
        out.append(text(40, y + 11, name, 11.5, weight="bold"))

    def zbar(i, a0, a1, fill, edge=INK, opacity=1):
        y = zy + 14 + i * zh
        return f'<rect x="{ZX(a0):.1f}" y="{y}" width="{max(ZX(a1) - ZX(a0), 2):.1f}" height="14" fill="{fill}" stroke="{edge}" stroke-width="1" opacity="{opacity}"/>'

    def zlab(i, a, s_, colour=INK, anchor="middle", dy=-3):
        return text(ZX(a), zy + 14 + i * zh + dy, s_, 9.5, anchor, fill=colour, italic=True, extra=HALO)

    out.append(zbar(0, tabernacle_up, glory_leaves, GOLD, GOLD_EDGE))
    out.append(zbar(0, am["anchor_37"], am["anchor_41"], GOLD, GOLD_EDGE))
    out.append(zbar(0, am["anchor_41"], ad(100), GOLD, GOLD_EDGE, 0.5))
    out.append(f'<path d="M{ZX(glory_leaves):.1f} {zy + 21} H{ZX(am["anchor_37"]):.1f}" stroke="{RED}" stroke-width="1" stroke-dasharray="1 3"/>')
    out.append(zlab(0, (glory_leaves + am["anchor_37"]) / 2, "no verse says the glory filled the second temple", RED, dy=26))
    out.append(zlab(0, glory_leaves, f"leaves {bc(glory_leaves)} BC", RED, "end", dy=11))
    out.append(zbar(1, tabernacle_up, am["anchor_02"], STONE))
    out.append(zlab(1, tabernacle_up, f"{bc(tabernacle_up)} BC", anchor="end", dy=11))
    out.append(zbar(2, am["anchor_01"], am["anchor_12"], STONE))
    out.append(zlab(2, am["anchor_01"], f"{bc(am['anchor_01'])} BC", anchor="end", dy=11))
    out.append(zlab(2, am["anchor_12"], f"burned {bc(am['anchor_12'])}", RED, anchor="start", dy=11))
    out.append(f'<circle cx="{ZX(am["anchor_13"]):.1f}" cy="{zy + 14 + 2 * zh + 25}" r="4" fill="{CARD}" stroke="{INK}"/>')
    out.append(zlab(2, am["anchor_13"] - 8, f"Ezekiel’s vision, {bc(am['anchor_13'])} BC", anchor="end", dy=29))
    out.append(zbar(3, am["anchor_16"], temple_falls_70, CARD))
    out.append(zbar(3, am["anchor_36"], temple_falls_70, STONE))
    out.append(f'<path d="M{ZX(am["anchor_28"]):.1f} {zy + 14 + 3 * zh - 2} v18" stroke="{RED}" stroke-width="2"/>')
    out.append(zlab(3, am["anchor_16"], f"{bc(am['anchor_16'])} BC", anchor="end", dy=11))
    out.append(zlab(3, am["anchor_28"], f"defiled {bc(am['anchor_28'])}", RED, dy=-4))
    out.append(zlab(3, am["anchor_36"], "Herod", anchor="end", dy=27))
    out.append(zlab(3, temple_falls_70, "AD 70", RED, anchor="start", dy=27))
    out.append(zbar(4, am["anchor_37"], am["anchor_41"], GOLD, GOLD_EDGE))
    out.append(zlab(4, am["anchor_37"], "“the temple of his body” · John 2:21", anchor="end", dy=11))

    # The key below.
    ky = zy + len(zrows) * zh + 44 + 50
    rows = [
        ("The presence", "Exodus 40:34; 2 Chronicles 7:1; Ezekiel 11:23; John 1:14; Ezekiel 43:5; Revelation 21:23", False),
        ("No glory in the second temple", "no verse says it filled; b. Yoma 21b lists the Presence as lacking", False),
        ("The tabernacle", f"erected {bc(tabernacle_up)} BC (Exodus 40:17), brought into the temple (1 Kings 8:4)", False),
        ("Solomon’s temple", f"begun {bc(am['anchor_01'])} BC (1 Kings 6:1), burned {bc(am['anchor_12'])} BC (2 Kings 25:9)", False),
        ("The second temple", f"{bc(am['anchor_16'])}-{bc(am['anchor_18'])} BC (Ezra 3:10; 6:15); Herod's from {bc(am['anchor_36'])} BC (John 2:20)", False),
        ("His body, and the church", "John 2:19-21; 1 Corinthians 3:16; Ephesians 2:21-22", False),
        ("A temple defiled", "2 Thessalonians 2:4; Revelation 11:1-2; placed by order, not dated", True),
        ("Ezekiel’s temple", f"seen {bc(am['anchor_13'])} BC (Ezekiel 40:1); the thousand years (Revelation 20:4-6)", True),
        ("The new Jerusalem", "Revelation 21:1-3, 22: no temple, and no end", False),
    ]
    out.append(text(30, ky - 14, "THE LANES", 13, weight="bold", fill=MUTED, spacing="1.5"))
    for i, (name, words, dashed) in enumerate(rows):
        y = ky + 8 + i * 20
        out.append(text(40, y, name, 12, weight="bold"))
        out.append(text(250, y, words, 11, italic=dashed, fill=MUTED if dashed else INK))
    ny = ky + 8 + len(rows) * 20 + 12
    out.append(f'<path d="M34 {ny - 4} h20" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    out += lines_at(60, ny, [
        "Dashed: a reading. Dates follow this site's chronology (Masoretic, Exodus 1446 BC). Matching days to",
        "millennia is the site's reading of the week; the year 6000 is no date for His return (Mark 13:32).",
    ], 11.5, 15, italic=True, fill=MUTED)
    c, _ = closing(ny + 80, "“My dwelling place shall be with them, and I will be their God, and they shall be my people.”",
                   "Ezekiel 37:27, ESV", 15)
    out += c
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


CHARTS = {
    "route-of-the-glory": route_of_the_glory,
    "ezekiels-river": ezekiels_river,
    "house-measured": house_measured,
    "going-in": going_in,
    "holy-and-common": holy_and_common,
    "abominations-answered": abominations_answered,
    "who-builds-it": who_builds_it,
    "houses-at-one-scale": houses_at_one_scale,
    "two-cities": two_cities,
    "dwellings-across-the-ages": dwellings_across_the_ages,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or CHARTS:
        (OUT / f"{name}.svg").write_text(CHARTS[name]() + "\n", encoding="utf-8")
        print(f"wrote {name}.svg")


if __name__ == "__main__":
    main()
