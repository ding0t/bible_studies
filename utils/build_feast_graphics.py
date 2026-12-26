"""Draw the feasts graphics: the year wheel for feasts.md and one medallion per feast study.

The wheel and the medallions share one set of pictograms and one status code, so a reader who
meets the Passover doorway on the overview sees the same doorway at the top of passover.md. Run
from the repo root after changing a pictogram or a status:

    python3 utils/build_feast_graphics.py

Status follows feasts.md, "The spring feasts and the first coming" and "The fall feasts and the
second coming": the four spring feasts are fulfilled, the Day of Atonement is half (the sacrifice
finished, Israel's national day ahead), Trumpets and Tabernacles await His return. The moon phases
are the calendar's own symbol: every month in Leviticus 23 began at the new moon.
"""

import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "content" / "assets" / "img" / "feasts"

INK = "#3b2f1e"
MUTED = "#6b5a3e"
PAPER = "#faf6ec"
GOLD = "#e8c46a"
GOLD_EDGE = "#a67c3d"
BLOOD = "#8b1e1e"
LEAF = "#5e7d3a"
BREAD = "#e9cf98"
HORN = "#c9a46a"

SEASONS = [
    # (first month index, month count, name, note, fill)
    (0, 3, "Spring", "barley, then wheat harvest", "#dfe8c4"),
    (3, 3, "Summer", "dry season: grapes and figs", "#f2deb0"),
    (6, 2, "Autumn", "ingathering, early rain", "#ecd2b8"),
    (8, 4, "Winter", "the rains; the grain grows", "#d6e0e4"),
]

MONTHS = [
    ("ניסן", "Nisan", "Mar–Apr"),
    ("אייר", "Iyyar", "Apr–May"),
    ("סיון", "Sivan", "May–Jun"),
    ("תמוז", "Tammuz", "Jun–Jul"),
    ("אב", "Av", "Jul–Aug"),
    ("אלול", "Elul", "Aug–Sep"),
    ("תשרי", "Tishri", "Sep–Oct"),
    ("חשון", "Heshvan", "Oct–Nov"),
    ("כסלו", "Kislev", "Nov–Dec"),
    ("טבת", "Tevet", "Dec–Jan"),
    ("שבט", "Shevat", "Jan–Feb"),
    ("אדר", "Adar", "Feb–Mar"),
]

# slug, name lines, month index, day of its tick, status, when, the text that carries the status,
# placement angle. Leviticus dates Firstfruits and Weeks by count, not by day of the month.
FEASTS = [
    ("passover", ["Passover"], 0, 14, "full", "Nisan 14", "1 Cor 5:7", 140),
    ("unleavened-bread", ["Unleavened", "Bread"], 0, 15, "full", "Nisan 15–21", "1 Cor 5:8", 170),
    ("firstfruits", ["Firstfruits"], 0, 17, "full", "after the Sabbath", "1 Cor 15:20", 200),
    ("weeks", ["Weeks"], 2, 6, "full", "the fiftieth day", "Acts 2:1", 230),
    ("trumpets", ["Trumpets"], 6, 1, "new", "Tishri 1", "1 Thess 4:16?", 330),
    ("day-of-atonement", ["Atonement"], 6, 10, "half", "Tishri 10", "Heb 9:12; Zech 12:10?", 0),
    ("tabernacles", ["Tabernacles"], 6, 15, "new", "Tishri 15–21", "Zech 14:16", 30),
]

STATUS_WORDS = {
    "full": "Fulfilled at His first coming",
    "half": "Sacrifice done; Israel's day ahead",
    "new": "Awaiting His return",
}


def icon(slug):
    """Each pictogram is drawn in a 64-unit box centred on the origin."""
    if slug == "passover":
        return f"""
      <rect x="-14" y="-16" width="28" height="40" fill="{PAPER}" stroke="{INK}" stroke-width="1.5"/>
      <rect x="-20" y="-24" width="40" height="8" rx="1" fill="{BLOOD}"/>
      <rect x="-20" y="-16" width="6" height="40" fill="{BLOOD}"/>
      <rect x="14" y="-16" width="6" height="40" fill="{BLOOD}"/>
      <line x1="-26" y1="24.5" x2="26" y2="24.5" stroke="{INK}" stroke-width="2"/>
      <path d="M-4 -30 q4 -4 8 0" fill="none" stroke="{LEAF}" stroke-width="2"/>"""
    if slug == "unleavened-bread":
        dots = "".join(
            f'<circle cx="{x}" cy="{y}" r="1.4" fill="{INK}"/>'
            for y in (-12, -4, 4, 12)
            for x in range(-16 + (4 if y in (-12, 12) else 0), 17 - (4 if y in (-12, 12) else 0), 5)
        )
        return f"""
      <circle r="24" fill="{BREAD}" stroke="{INK}" stroke-width="1.5"/>
      <path d="M-18 -8 h36 M-20 0 h40 M-18 8 h36" stroke="#b9894a" stroke-width="2" opacity=".55"/>
      {dots}"""
    if slug == "firstfruits":
        tips = [(-15, -20), (-8, -25), (0, -27), (8, -25), (15, -20)]
        stalks = "".join(f'<path d="M0 26 L{x * 0.25:.1f} 8 L{x} {y}" fill="none" stroke="#b08d3a" stroke-width="2"/>' for x, y in tips)
        heads = "".join(
            f'<ellipse cx="{x}" cy="{y - 4}" rx="3" ry="7" transform="rotate({x * 1.6:.0f} {x} {y - 4})" fill="#d9b350" stroke="#8a6a24" stroke-width="1"/>'
            for x, y in tips
        )
        return f"""
      {stalks}{heads}
      <rect x="-6" y="6" width="12" height="5" rx="1.5" fill="{BLOOD}"/>"""
    if slug == "weeks":
        loaf = (
            '<ellipse rx="15" ry="10" fill="#d8a95e" stroke="{ink}" stroke-width="1.5"/>'
            '<path d="M-8 -5 l4 9 M-1 -7 l4 10 M6 -5 l3 8" stroke="#8a5a24" stroke-width="1.6" fill="none"/>'
        ).format(ink=INK)
        return f"""
      <g transform="translate(-11 2) rotate(-18)">{loaf}</g>
      <g transform="translate(12 6) rotate(14)">{loaf}</g>
      <path d="M-22 18 h44" stroke="{INK}" stroke-width="1.5"/>"""
    if slug == "trumpets":
        return f"""
      <g transform="translate(-3 5) scale(.9)">
      <path d="M-26 14 C -14 18, 2 14, 12 -2 C 16 -9, 18 -16, 24 -22 L 28 -14 C 22 -10, 20 -2, 16 6 C 6 22, -12 24, -26 18 Z"
            fill="{HORN}" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>
      <path d="M-26 14 v4" stroke="{INK}" stroke-width="3"/>
      <path d="M-6 17 q2 -5 0 -9 M4 13 q3 -5 1 -10" stroke="#9c7a44" stroke-width="1.2" fill="none"/>
      </g>
      <path d="M24 -24 q4 5 0 10 M28 -28 q7 8 0 18" fill="none" stroke="{INK}" stroke-width="1.6" stroke-linecap="round"/>"""
    if slug == "day-of-atonement":
        return f"""
      <path d="M-20 0 C -24 -10, -16 -22, -3 -24 C -10 -16, -10 -8, -4 0 Z" fill="#f6e3a8" stroke="{INK}" stroke-width="1.3"/>
      <path d="M20 0 C 24 -10, 16 -22, 3 -24 C 10 -16, 10 -8, 4 0 Z" fill="#f6e3a8" stroke="{INK}" stroke-width="1.3"/>
      <rect x="-25" y="0" width="50" height="6" rx="1" fill="#f6e3a8" stroke="{INK}" stroke-width="1.3"/>
      <rect x="-22" y="6" width="44" height="18" fill="#c99a3c" stroke="{INK}" stroke-width="1.3"/>
      <circle cx="-6" cy="3" r="1.8" fill="{BLOOD}"/><circle cx="0" cy="3" r="1.8" fill="{BLOOD}"/><circle cx="6" cy="3" r="1.8" fill="{BLOOD}"/>"""
    if slug == "tabernacles":
        leaves = "".join(
            f'<ellipse cx="{x}" cy="{-12 + (3 if i % 2 else 0)}" rx="7" ry="3" transform="rotate({(-25 if i % 2 else 25)} {x} {-12 + (3 if i % 2 else 0)})" fill="{LEAF}"/>'
            for i, x in enumerate(range(-22, 23, 6))
        )
        return f"""
      <path d="M-20 -8 V24 M20 -8 V24 M-20 24 H20" stroke="#7a5a32" stroke-width="3" fill="none"/>
      <path d="M-20 4 H20" stroke="#7a5a32" stroke-width="1.5" opacity=".6"/>
      {leaves}
      <path d="M0 -30 l2.4 5 5.4 .8 -3.9 3.8 .9 5.4 -4.8 -2.6 -4.8 2.6 .9 -5.4 -3.9 -3.8 5.4 -.8z" fill="{GOLD}" stroke="{INK}" stroke-width=".8"/>"""
    raise ValueError(slug)


def medallion(slug, status, r, cx=0, cy=0, uid=""):
    """A moon-phase disc behind the pictogram: full, half (left lit), or new (an outline)."""
    scale = r / 36
    if status == "full":
        disc = f'<circle r="{r}" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="2.5"/>'
    elif status == "half":
        disc = (
            f'<circle r="{r}" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="2.5" stroke-dasharray="6 4"/>'
            f'<path d="M0 {-r} A{r} {r} 0 0 0 0 {r} Z" fill="{GOLD}"/>'
            f'<path d="M0 {-r} A{r} {r} 0 0 0 0 {r}" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.5"/>'
        )
    else:
        disc = f'<circle r="{r}" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="2.5" stroke-dasharray="6 4"/>'
    return f"""<g transform="translate({cx:.1f} {cy:.1f})">
    {disc}
    <g transform="scale({scale:.3f})">{icon(slug)}
    </g>
  </g>"""


def polar(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def annulus(cx, cy, r0, r1, a0, a1):
    large = 1 if (a1 - a0) % 360 > 180 else 0
    x0, y0 = polar(cx, cy, r1, a0)
    x1, y1 = polar(cx, cy, r1, a1)
    x2, y2 = polar(cx, cy, r0, a1)
    x3, y3 = polar(cx, cy, r0, a0)
    return (
        f"M{x0:.1f} {y0:.1f} A{r1} {r1} 0 {large} 1 {x1:.1f} {y1:.1f} "
        f"L{x2:.1f} {y2:.1f} A{r0} {r0} 0 {large} 0 {x3:.1f} {y3:.1f} Z"
    )


def arc_path(cx, cy, r, a0, a1, clockwise=True):
    large = 1 if (a1 - a0) % 360 > 180 else 0
    if clockwise:
        x0, y0 = polar(cx, cy, r, a0)
        x1, y1 = polar(cx, cy, r, a1)
        return f"M{x0:.1f} {y0:.1f} A{r} {r} 0 {large} 1 {x1:.1f} {y1:.1f}"
    x0, y0 = polar(cx, cy, r, a1)
    x1, y1 = polar(cx, cy, r, a0)
    return f"M{x0:.1f} {y0:.1f} A{r} {r} 0 {large} 0 {x1:.1f} {y1:.1f}"


# Nisan sits at the left (180 degrees) and the year runs clockwise, so the spring feasts sit on the
# left, the summer harvest across the top, the seventh month on the right and winter underneath.
def month_start(i):
    return 165 + 30 * i


def day_angle(month, day):
    return month_start(month) + (day - 0.5)


def wheel():
    W, H = 900, 1000
    cx, cy = 450, 520
    r_core, r_month, r_season, r_orbit, r_med = 98, 205, 250, 330, 42
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif" role="img" aria-labelledby="t d">',
        '<title id="t">The appointed times of the LORD through Israel\'s year</title>',
        '<desc id="d">A wheel of the Hebrew year, beginning with Nisan on the left and running clockwise: '
        "twelve months with their Hebrew names and approximate Gregorian months, ringed by the seasons. "
        "Around the outside, each of the seven feasts of Leviticus 23 is drawn as a moon with its picture, "
        "joined by a line to its day. The spring feasts are full gold moons, fulfilled at Christ's first coming: "
        "Passover, a blood-marked doorway (1 Corinthians 5:7); Unleavened Bread, a pierced flat loaf (1 Corinthians 5:8); "
        "Firstfruits, a barley sheaf (1 Corinthians 15:20); Weeks, two loaves (Acts 2:1). "
        "The seventh-month feasts await His return: Trumpets, a ram's horn, an outlined moon; "
        "the Day of Atonement, the mercy seat with blood, a half moon because the sacrifice is finished "
        "(Hebrews 9:12) and Israel's national day is ahead (Zechariah 12:10); Tabernacles, a booth of branches "
        "under a star, an outlined moon (Zechariah 14:16). A solid line joins the fulfilled feasts; a dashed line "
        "runs across the summer harvest to the feasts still to come.</desc>",
        f'<rect width="{W}" height="{H}" fill="{PAPER}"/>',
        f'<text x="{cx}" y="52" text-anchor="middle" font-size="30" font-weight="bold" fill="{INK}">The appointed times of the LORD</text>',
        f'<text x="{cx}" y="84" text-anchor="middle" font-size="18" font-style="italic" fill="{MUTED}">Leviticus 23 · Israel\'s year, from “the beginning of months” (Exodus 12:2)</text>',
        f'<text x="34" y="150" font-size="20" font-weight="bold" fill="#7a5a14">Spring</text>',
        f'<text x="34" y="174" font-size="16" fill="{MUTED}">fulfilled at His first coming</text>',
        f'<text x="{W - 34}" y="150" text-anchor="end" font-size="20" font-weight="bold" fill="#7a5a14">The seventh month</text>',
        f'<text x="{W - 34}" y="174" text-anchor="end" font-size="16" fill="{MUTED}">awaiting His return</text>',
    ]

    defs = ["<defs>"]
    for i, (first, count, name, note, fill) in enumerate(SEASONS):
        a0 = month_start(first) + 1
        a1 = month_start(first + count) - 1
        out.append(f'<path d="{annulus(cx, cy, r_month + 2, r_season, a0, a1)}" fill="{fill}" stroke="{PAPER}" stroke-width="2"/>')
        mid = (a0 + a1) / 2 % 360
        bottom = 0 < mid < 180
        rr = (r_month + r_season) / 2 + (6 if bottom else -6)
        defs.append(f'<path id="season{i}" d="{arc_path(cx, cy, rr, a0, a1, clockwise=not bottom)}"/>')
        out.append(
            f'<text font-size="15" fill="{INK}"><textPath href="#season{i}" startOffset="50%" text-anchor="middle">'
            f'<tspan font-weight="bold">{name}</tspan> · {note}</textPath></text>'
        )
    defs.append("</defs>")
    out.insert(2, "".join(defs))

    seventh = 6
    for i, (heb, eng, greg) in enumerate(MONTHS):
        a0, a1 = month_start(i), month_start(i + 1)
        fill = "#f1e3c2" if i in (0, 2, seventh) else "#f7efdc"
        out.append(f'<path d="{annulus(cx, cy, r_core + 6, r_month, a0, a1)}" fill="{fill}" stroke="{GOLD_EDGE}" stroke-width="1"/>')
        mx, my = polar(cx, cy, 158, a0 + 15)
        out.append(f'<text x="{mx:.1f}" y="{my - 14:.1f}" text-anchor="middle" font-size="19" fill="{INK}" direction="rtl">{heb}</text>')
        out.append(f'<text x="{mx:.1f}" y="{my + 6:.1f}" text-anchor="middle" font-size="14" font-weight="bold" fill="{INK}">{i + 1} · {eng}</text>')
        out.append(f'<text x="{mx:.1f}" y="{my + 23:.1f}" text-anchor="middle" font-size="12" fill="{MUTED}">{greg}</text>')

    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r_core}" fill="#efe2c4" stroke="{GOLD_EDGE}" stroke-width="1.5"/>')
    out.append(f'<text x="{cx}" y="{cy - 22}" text-anchor="middle" font-size="26" fill="{INK}" direction="rtl">מועדי יהוה</text>')
    out.append(f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" font-size="15" fill="{INK}">moʿade YHWH</text>')
    out.append(f'<text x="{cx}" y="{cy + 26}" text-anchor="middle" font-size="13" font-style="italic" fill="{MUTED}">“the appointed feasts</text>')
    out.append(f'<text x="{cx}" y="{cy + 41}" text-anchor="middle" font-size="13" font-style="italic" fill="{MUTED}">of the LORD”</text>')
    out.append(f'<text x="{cx}" y="{cy + 59}" text-anchor="middle" font-size="13" fill="{MUTED}">Leviticus 23:2</text>')

    by_slug = {f[0]: f for f in FEASTS}
    first_angle, weeks_angle = by_slug["passover"][-1], by_slug["weeks"][-1]
    trumpets_angle, booths_angle = by_slug["trumpets"][-1], by_slug["tabernacles"][-1]
    out.append(f'<path d="{arc_path(cx, cy, r_orbit, first_angle, weeks_angle)}" fill="none" stroke="{GOLD_EDGE}" stroke-width="4"/>')
    out.append(f'<path d="{arc_path(cx, cy, r_orbit, weeks_angle, trumpets_angle + 360)}" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.5" stroke-dasharray="3 7" stroke-linecap="round"/>')
    out.append(f'<path d="{arc_path(cx, cy, r_orbit, trumpets_angle, booths_angle + 360)}" fill="none" stroke="{GOLD_EDGE}" stroke-width="2.5" stroke-dasharray="10 6"/>')
    defs_summer = arc_path(cx, cy, r_orbit + 14, weeks_angle + 13, trumpets_angle - 13)
    out.append(f'<path id="summer" d="{defs_summer}" fill="none"/>')
    out.append(
        f'<text font-size="15" font-style="italic" fill="{MUTED}"><textPath href="#summer" startOffset="50%" text-anchor="middle">'
        "the summer harvest · gleanings left for the poor (Lev 23:22)</textPath></text>"
    )

    for slug, lines, month, day, status, when, ref, ang in FEASTS:
        tx, ty = polar(cx, cy, r_season + 3, day_angle(month, day))
        mx, my = polar(cx, cy, r_orbit, ang)
        ex, ey = polar(cx, cy, r_orbit - r_med, ang)
        out.append(f'<line x1="{tx:.1f}" y1="{ty:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{MUTED}" stroke-width="1.3"/>')
        out.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="3.5" fill="{INK}"/>')
        out.append(medallion(slug, status, r_med, mx, my))
        ly = my + r_med + 20
        halo = f'paint-order="stroke" stroke="{PAPER}" stroke-width="5" stroke-linejoin="round"'
        for k, line in enumerate(lines):
            out.append(f'<text x="{mx:.1f}" y="{ly + 19 * k:.1f}" text-anchor="middle" font-size="17" font-weight="bold" fill="{INK}" {halo}>{line}</text>')
        ly += 19 * len(lines) - 2
        out.append(f'<text x="{mx:.1f}" y="{ly:.1f}" text-anchor="middle" font-size="13" fill="{MUTED}" {halo}>{when}</text>')
        out.append(f'<text x="{mx:.1f}" y="{ly + 16:.1f}" text-anchor="middle" font-size="13" font-style="italic" fill="{MUTED}" {halo}>{ref}</text>')

    ly = H - 78
    out.append(f'<line x1="40" y1="{ly - 34}" x2="{W - 40}" y2="{ly - 34}" stroke="{GOLD_EDGE}" stroke-width="1"/>')
    for k, status in enumerate(("full", "half", "new")):
        x = (60, 335, 660)[k]
        out.append(f'<g transform="translate({x} {ly})">' + medallion_legend(status) + "</g>")
        out.append(f'<text x="{x + 30}" y="{ly + 6}" font-size="15" fill="{INK}">{STATUS_WORDS[status]}</text>')
    out.append(
        f'<text x="{cx}" y="{H - 24}" text-anchor="middle" font-size="13" font-style="italic" fill="{MUTED}">'
        "Every month began at the new moon. A full moon marks a feast the New Testament ties to His first coming; "
        "a “?” marks a link that is inferred.</text>"
    )
    out.append("</svg>")
    return "\n".join(out)


def medallion_legend(status):
    r = 18
    if status == "full":
        return f'<circle r="{r}" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="2"/>'
    if status == "half":
        return (
            f'<circle r="{r}" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="2" stroke-dasharray="4 3"/>'
            f'<path d="M0 {-r} A{r} {r} 0 0 0 0 {r} Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="2"/>'
        )
    return f'<circle r="{r}" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="2" stroke-dasharray="4 3"/>'


def badge(slug, lines, status):
    name = " ".join(lines)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-50 -50 100 100" role="img" aria-labelledby="t">
  <title id="t">{name}: {STATUS_WORDS[status].lower()}</title>
  {medallion(slug, status, 46)}
</svg>
"""


# ---------------------------------------------------------------------------------------------
# Plates that replaced mermaid flowcharts in last-supper-four-cups.md, day-of-atonement.md and
# weeks.md, drawn with larkin.py's diagram kit and lib/pictos.py's pictograms.
# ---------------------------------------------------------------------------------------------

from lib.larkin import (W as LW_, CARD, RED, RED_TINT, GOLD_TINT, BLUE, BLUE_TINT, EARTH_TINT, text, svg_open,  # noqa: E402
                        heading, banner, credit, node, arrow, closing, key_solid_dashed, rows_svg)
from lib.pictos import pict  # noqa: E402


def _finish(body, h, title, desc):
    return "\n".join(svg_open(h, title, desc) + body + [credit(h), "</svg>"])


def cup_order():
    out = heading("Where the Vow Falls", "The cups in the three accounts of the Last Supper")
    y = 112
    x0, lab_w = 28, 150
    cols = ["Before the bread", "The bread", "After the bread"]
    cw = (LW_ - 2 * x0 - lab_w - 2 * 8) / 3
    cx = [x0 + lab_w + 8 + i * (cw + 8) for i in range(3)]
    for c, label in zip(cx, cols):
        out.append(f'<rect x="{c:.1f}" y="{y}" width="{cw:.1f}" height="28" rx="4" fill="{INK}"/>')
        out.append(text(c + cw / 2, y + 19, label.upper(), 11.5, "middle", "bold", fill=PAPER, spacing="0.8"))
    out.append(text(cx[2] + cw, y + 44, "Luke and Paul: “after supper”,", 12, "end", italic=True, fill=MUTED))
    out.append(text(cx[2] + cw, y + 60, "μετὰ τὸ δειπνῆσαι (meta to deipnēsai)", 12, "end", italic=True,
                    fill=MUTED))
    y += 74
    rows = [
        ("Matthew 26:26-29", "Mark 14:22-26", "one cup",
         [None,
          ("matzah", [("Bread", "title"), ("“this is my body”", "quote")], False),
          ("goblet", [("One cup", "title"), ("“this is my blood of the new covenant”", "quote"),
                      ("Matthew 26:28, WEB", "ref")], True)]),
        ("Luke 22:14-20", "", "two cups",
         [("goblet", [("First cup", "title"), ("“I will not drink at all again from the fruit of the vine”", "quote"),
                      ("Luke 22:17-18, WEB", "ref")], True),
          ("matzah", [("Bread", "title"), ("Luke 22:19", "ref")], False),
          ("goblet", [("Second cup", "title"), ("“This cup is the new covenant in my blood”", "quote"),
                      ("Luke 22:20, WEB", "ref")], False)]),
        ("1 Corinthians 11:23-26", "", "one cup",
         [None,
          ("matzah", [("Bread", "title"), ("1 Corinthians 11:23-24", "ref")], False),
          ("goblet", [("Cup, after supper", "title"), ("“This cup is the new covenant in my blood”", "quote"),
                      ("no vow narrated", "muted"), ("1 Corinthians 11:25, WEB", "ref")], False)]),
    ]
    for ref1, ref2, count, cells in rows:
        built = []
        rh = 0
        for c, cell in zip(cx, cells):
            if cell is None:
                built.append(None)
                continue
            icon, r, vow = cell
            s, h = node(c, y + 56, cw, r, pad=8, stroke=RED if vow else INK, sw=2 if vow else 1.4,
                        fill="#fbf1ec" if vow else CARD)
            built.append((c, icon, s, h, vow))
            rh = max(rh, h)
        rh += 56
        out.append(f'<rect x="{x0}" y="{y - 6}" width="{LW_ - 2 * x0}" height="{rh + 12}" rx="6" fill="{EARTH_TINT}" opacity="0.5"/>')
        out.append(text(x0 + 10, y + 22, ref1, 13.5, weight="bold"))
        if ref2:
            out.append(text(x0 + 10, y + 40, ref2, 13.5, weight="bold"))
        out.append(text(x0 + 10, y + (60 if ref2 else 42), count, 12.5, italic=True, fill=MUTED))
        for i, b in enumerate(built):
            if b is None:
                out.append(f'<path d="M{cx[i] + 20:.1f} {y + rh / 2:.1f} H{cx[i] + cw - 20:.1f}" stroke="{MUTED}" '
                           f'stroke-width="1" stroke-dasharray="2 4"/>')
                continue
            c, icon, s, h, vow = b
            out.append(pict(icon, c + cw / 2, y + 26, 40))
            if vow:
                out.append(pict("seal_vow", c + cw / 2 - 34, y + 22, 24))
                out.append(text(c + cw / 2 - 50, y + 26, "THE VOW", 11.5, "end", "bold", fill=RED))
            out += s
        y += rh + 22
    y += 4
    out.append(pict("seal_vow", LW_ / 2 - 150, y + 6, 22))
    out.append(text(LW_ / 2 - 134, y + 11, "the vow: “I will not drink … until”", 13, fill=RED, italic=True))
    y += 34
    note, nh = rows_svg(LW_ / 2, y, [
        ("Matthew and Mark attach the vow to the cup He has just called His blood. Luke attaches it to a first "
         "cup, before the bread, and Paul agrees with Luke that the covenant cup came after supper.", "muted")],
        LW_ - 120, "middle")
    out += note
    y += nh + 40
    c, ch = closing(y, "“I will not drink of this fruit of the vine from now on, until that day when I drink it "
                       "anew with you in my Father’s Kingdom.”", "Matthew 26:29, WEB")
    out += c
    h = y + ch + 40
    return _finish(out, h, "Where the vow falls",
                   "Three rows, one for each account, and three columns: before the bread, the bread, and after "
                   "the bread or after supper (meta to deipnēsai). Matthew 26:26-29 and Mark 14:22-26 narrate "
                   "bread and then one cup, my blood of the new covenant, and the vow attaches to it. Luke "
                   "22:14-20 narrates two cups: the first, before the bread, carries the vow (22:17-18); the "
                   "second, after supper, is the new covenant in my blood (22:20). 1 Corinthians 11:23-26 "
                   "narrates bread and then the cup after supper, the new covenant in my blood, with no vow.")


FOUR_CUPS = [
    # (cup, its place in the Seder, the promise of Exodus 6:6-7 (WEB), the New Testament, state)
    ("Cup 1", "the Kiddush", "“I will bring you out from under the burdens of the Egyptians”",
     [("“who delivered us out of the power of darkness”", "quote"), ("Colossians 1:13, WEB", "ref")], "kept"),
    ("Cup 2", "after the telling (Maggid)", "“I will rid you out of their bondage”",
     [("“Being made free from sin, you became bondservants of righteousness”", "quote"), ("Romans 6:18, WEB", "ref")],
     "kept"),
    ("Cup 3", "after the meal:|the cup of blessing", "“I will redeem you with an outstretched arm”",
     [("“In him we have our redemption through his blood”", "quote"), ("Ephesians 1:7 · 1 Peter 1:18-19, WEB", "ref"),
      ("THE CUP HE HANDS THEM", "red")], "handed"),
    ("Cup 4", "with the Hallel", "“I will take you to myself for a people”",
     [("No New Testament writer reports it kept: believers still “waiting for adoption, the redemption of our "
       "body”", "body"), ("Romans 8:23 · Revelation 21:3, WEB", "ref"), ("THE CUP HE DEFERS", "red")], "deferred"),
]


def four_cups():
    out = heading("Four Cups, Four Promises", "The Seder's cups, Exodus 6:6-7, and what His blood secures")
    y = 112
    xc, cupw = 28, 110
    xp, pw = xc + cupw + 10, 230
    xn = xp + pw + 22
    nw = LW_ - 28 - xn
    out.append(text(xc + cupw / 2, y, "THE CUP", 12, "middle", "bold", spacing="1.2"))
    out.append(text(xp + pw / 2, y, "GOD'S PROMISE · EXODUS 6:6-7", 12, "middle", "bold", spacing="1.2"))
    out.append(text(xn + nw / 2, y, "WHAT HIS BLOOD SECURES", 12, "middle", "bold", spacing="1.2"))
    y += 16
    for cup, when, promise, nt, state in FOUR_CUPS:
        p, ph = node(xp, y, pw, [(promise, "quote")], fill=GOLD_TINT, stroke=GOLD_EDGE)
        n, nh = node(xn, y, nw, nt, dashed=(state == "deferred"),
                     stroke=RED if state != "kept" else INK, sw=2 if state == "handed" else 1.4)
        rh = max(ph, nh, 110)
        # the cup: full and gold for the three kept, empty and dashed for the one deferred
        cx = xc + cupw / 2
        if state == "deferred":
            out.append(f'<g transform="translate({cx} {y + 40}) scale(1.05)" opacity="0.9">'
                       f'<path d="M-14 -20 H14 Q14 0 2 4 V14 H10 V20 H-10 V14 H-2 V4 Q-14 0 -14 -20 Z" fill="{PAPER}" '
                       f'stroke="{GOLD_EDGE}" stroke-width="1.6" stroke-dasharray="3 2"/></g>')
        else:
            if state == "handed":
                out.append(f'<circle cx="{cx}" cy="{y + 40}" r="34" fill="{GOLD}" opacity="0.35"/>')
            out.append(pict("goblet", cx, y + 40, 50))
        out.append(text(cx, y + 86, cup, 14, "middle", "bold"))
        for k, part in enumerate(when.split("|")):
            out.append(text(cx, y + 102 + 14 * k, part, 11, "middle", italic=True, fill=MUTED))
        out.append(f'<g transform="translate(0 {(rh - ph) / 2:.1f})">' + "".join(p) + "</g>")
        out.append(f'<g transform="translate(0 {(rh - nh) / 2:.1f})">' + "".join(n) + "</g>")
        out += arrow(xp + pw + 3, y + rh / 2, xn - 3, y + rh / 2)
        y += rh + 18
    y += 10
    out.append(text(LW_ / 2, y, "Three promises the New Testament says His blood has kept; the fourth He holds back", 13.5,
                    "middle", italic=True))
    out.append(text(LW_ / 2, y + 18, "for “that day” in His Father's kingdom (Matthew 26:29).", 13.5, "middle", italic=True))
    y += 60
    c, ch = closing(y, "“Behold, God’s dwelling is with people; and he will dwell with them, and they will be his "
                       "people”", "Revelation 21:3, WEB")
    out += c
    h = y + ch + 40
    return _finish(out, h, "Four cups, four promises",
                   "Each of the Seder's four cups carries one promise of Exodus 6:6-7, set beside what the New "
                   "Testament says Christ's blood secures. Cup 1, the Kiddush: I will bring you out; delivered "
                   "out of the power of darkness (Colossians 1:13). Cup 2, after the telling: I will rid you out "
                   "of their bondage; made free from sin (Romans 6:18). Cup 3, after the meal, the cup of "
                   "blessing and the cup He hands them: I will redeem you with an outstretched arm; redemption "
                   "through his blood (Ephesians 1:7; 1 Peter 1:18-19). Cup 4, with the Hallel, the cup He "
                   "defers, drawn empty: I will take you to myself for a people; no New Testament writer reports "
                   "it kept, and believers still wait for adoption (Romans 8:23; Revelation 21:3).")


ATONEMENT = [
    # (Leviticus pictogram, Leviticus rows, Hebrews pictogram, Hebrews rows)
    ("bull", [("A bull for his own sin", "title"), ("“a sin offering for himself”", "quote"), ("Leviticus 16:6", "ref")],
     "high_priest", [("A high priest without sin", "title"), ("“holy, innocent, unstained”; “He has no need … first "
                                                             "for his own sins”", "quote"), ("Hebrews 7:26-27", "ref")]),
    ("mercy_seat", [("The LORD's goat: blood on the mercy seat", "title"), ("“bring its blood inside the veil”", "quote"),
                    ("Leviticus 16:15", "ref")],
     "radiance", [("His own blood, in heaven itself", "title"), ("“by means of his own blood”", "quote"),
                  ("Hebrews 9:12, 24", "ref")]),
    ("goat", [("The live goat carries the sins away", "title"), ("“The goat shall bear all their iniquities on "
                                                               "itself”", "quote"), ("Leviticus 16:20-22", "ref")],
     "cross", [("Sin put away", "title"), ("“to put away sin by the sacrifice of himself”", "quote"),
               ("Hebrews 9:26", "ref")]),
    ("high_priest", [("He comes out to the people", "title"), ("“until he comes out”", "quote"),
                     ("Leviticus 16:17-18", "ref")],
     "cloud", [("He will appear a second time", "title"), ("“not to deal with sin but to save those who are eagerly "
                                                          "waiting for him”", "quote"), ("Hebrews 9:28", "ref")]),
    ("flames", [("Bodies burned outside the camp", "title"), ("“carried outside the camp”", "quote"),
                ("Leviticus 16:27", "ref")],
     "gate", [("He suffered outside the gate", "title"), ("“in order to sanctify the people through his own blood”",
                                                          "quote"), ("Hebrews 13:12", "ref")]),
]


def year_ring(cx, cy, r=18):
    """A year turning on itself: the day came round again (Leviticus 16:34)."""
    return [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="80 20"/>',
            f'<path d="M{cx + r - 5} {cy - 12} L{cx + r + 1} {cy - 4} L{cx + r + 6} {cy - 13}" fill="none" stroke="{INK}" stroke-width="2"/>']


def once_for_all():
    out = heading("Once a Year, Once for All", "The Day of Atonement and the Hebrews that answers it")
    y = 112
    cw = 300
    lx, rx = 28, LW_ - 28 - cw
    out += year_ring(lx + 24, y + 6)
    out.append(text(lx + 52, y + 2, "LEVITICUS 16", 14, weight="bold", spacing="1.5"))
    out.append(text(lx + 52, y + 19, "“once in the year” · 16:34", 12.5, italic=True, fill=MUTED))
    out.append(f'<circle cx="{rx + 24}" cy="{y + 6}" r="18" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="2"/>')
    out.append(text(rx + 24, y + 11, "1", 15, "middle", "bold"))
    out.append(text(rx + 52, y + 2, "HEBREWS", 14, weight="bold", spacing="1.5"))
    out.append(text(rx + 52, y + 19, "ἐφάπαξ (ephapax), “once for all” · 9:12", 12.5, italic=True, fill=MUTED))
    y += 44
    for i, (lic, lrows, ric, rrows) in enumerate(ATONEMENT):
        l, lh = node(lx, y, cw, lrows, icon=lic, icon_size=40)
        r, rh = node(rx, y, cw, rrows, icon=ric, icon_size=40, stroke=GOLD_EDGE, fill=GOLD_TINT)
        hh = max(lh, rh)
        out.append(f'<g transform="translate(0 {(hh - lh) / 2:.1f})">' + "".join(l) + "</g>")
        out.append(f'<g transform="translate(0 {(hh - rh) / 2:.1f})">' + "".join(r) + "</g>")
        mid = y + hh / 2
        out.append(f'<path d="M{lx + cw + 6} {mid} H{rx - 6}" stroke="{GOLD_EDGE}" stroke-width="1.4" stroke-dasharray="3 3"/>')
        out.append(f'<circle cx="{LW_ / 2}" cy="{mid}" r="11" fill="{PAPER}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>')
        out.append(text(LW_ / 2, mid + 4.5, str(i + 1), 12, "middle", "bold", fill=GOLD_EDGE))
        y += hh
        if i < len(ATONEMENT) - 1:
            out += arrow(lx + cw / 2, y + 2, lx + cw / 2, y + 18)
        y += 20
    y += 4
    note, nh = rows_svg(LW_ / 2, y, [("The Leviticus column follows the order of the day; the Hebrews column pairs "
                                      "each step with the verse that answers it.", "muted")], LW_ - 120, "middle")
    out += note
    y += nh + 40
    c, ch = closing(y, "“we have been sanctified through the offering of the body of Jesus Christ once for all.”",
                    "Hebrews 10:10, ESV")
    out += c
    h = y + ch + 40
    return _finish(out, h, "Once a year, once for all",
                   "Five steps of the Day of Atonement, in order, each paired with the verse in Hebrews that "
                   "answers it. A bull for the high priest's own sin (Leviticus 16:6) and a high priest holy, "
                   "with no need to offer for his own sins (Hebrews 7:26-27). The LORD's goat's blood on the "
                   "mercy seat (16:15) and His own blood in heaven itself (9:12, 24). The live goat bearing the "
                   "iniquities away (16:20-22) and sin put away by His sacrifice (9:26). The priest coming out "
                   "(16:17-18) and Christ appearing a second time (9:28). The bodies burned outside the camp "
                   "(16:27) and Jesus suffering outside the gate (13:12). The day came once a year (16:34); "
                   "His offering was once for all (9:12; 10:10).")


def fifty_days():
    out = heading("The Count of Fifty Days", "Leviticus 23 and Acts 1-2 on one calendar")
    y = 108
    lines, nh = rows_svg(LW_ / 2, y, [("“You shall count seven full weeks … fifty days to the day after the seventh "
                                       "Sabbath.”", "quote"), ("Leviticus 23:15-16, ESV", "ref")], LW_ - 120, "middle")
    out += lines
    y += nh + 18
    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    gx, cell = 118, 66
    for k, d in enumerate(days):
        out.append(text(gx + k * cell + cell / 2, y + 6, d, 12, "middle", "bold", fill=MUTED))
    y += 16
    top = y
    for wk in range(8):
        out.append(text(gx - 12, top + wk * cell + cell / 2 + 5, f"week {wk + 1}" if wk < 7 else "", 12, "end",
                        fill=MUTED, italic=True))
    for n in range(1, 51):
        wk, dd = divmod(n - 1, 7)
        x, yy = gx + dd * cell, top + wk * cell
        if n == 1:
            fill = GOLD
        elif n <= 40:
            fill = GOLD_TINT
        elif n < 50:
            fill = BLUE_TINT
        else:
            fill = RED_TINT
        dash = ' stroke-dasharray="4 3"' if n == 40 else ""
        out.append(f'<rect x="{x + 3}" y="{yy + 3}" width="{cell - 6}" height="{cell - 6}" rx="5" fill="{fill}" '
                   f'stroke="{INK if n in (1, 50) else MUTED}" stroke-width="{2 if n in (1, 50) else 0.8}"{dash}/>')
        out.append(text(x + 10, yy + 18, str(n), 11.5, fill=MUTED if n not in (1, 50) else INK,
                        weight="bold" if n in (1, 50) else None))
    # the marked days
    out.append(pict("sheaf", gx + cell / 2 - 9, top + cell / 2 + 8, 26))
    out.append(pict("tomb_open", gx + cell / 2 + 15, top + cell / 2 + 12, 22))
    out.append(pict("cloud", gx + 4 * cell + cell / 2, top + 5 * cell + cell / 2 + 6, 30))
    out.append(pict("two_loaves", gx + cell / 2 - 8, top + 7 * cell + cell / 2 + 8, 26))
    out.append(pict("dove", gx + cell / 2 + 16, top + 7 * cell + cell / 2 + 2, 24))
    # the key to the right of week 8
    ky = top + 7 * cell + 4
    kx = gx + cell + 18
    key = [
        (GOLD, INK, False, "Day 1 · Firstfruits, the sheaf waved · Jesus raised “on the first day of the week”"),
        (GOLD_TINT, MUTED, False, "Days 1-40 · “appearing to them during forty days” (Acts 1:3)"),
        (GOLD_TINT, MUTED, True, "About day 40 · the ascension (Acts 1:9): the day is not given"),
        (BLUE_TINT, MUTED, False, "Days 41-49 · waiting, “not many days from now” (Acts 1:5)"),
        (RED_TINT, INK, False, "Day 50 · two loaves waved (Leviticus 23:17); the Spirit poured out (Acts 2:1-4)"),
    ]
    for i, (fill, stroke, dashed, label) in enumerate(key):
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        yy = ky + i * 22
        out.append(f'<rect x="{kx}" y="{yy}" width="16" height="16" rx="3" fill="{fill}" stroke="{stroke}"{dash}/>')
        out.append(text(kx + 24, yy + 12.5, label, 11.5))
    y = ky + len(key) * 22 + 24
    note, nh = rows_svg(LW_ / 2, y, [("The count is drawn from the Sunday He rose, as the study reads Leviticus "
                                      "23:15's “day after the Sabbath”. Πεντηκοστή (pentēkostē), Pentecost, means "
                                      "“fiftieth”.", "muted")], LW_ - 110, "middle")
    out += note
    y += nh + 40
    c, ch = closing(y, "“When the day of Pentecost arrived, they were all together in one place.”", "Acts 2:1, ESV")
    out += c
    h = y + ch + 40
    return _finish(out, h, "The count of fifty days",
                   "Leviticus 23:15-16's seven full weeks and fiftieth day drawn as a calendar of fifty days "
                   "from a Sunday. Day 1: the sheaf of firstfruits waved, and Jesus raised on the first day of "
                   "the week. Days 1 to 40: He appeared to them during forty days (Acts 1:3). About day 40, "
                   "dashed because the day is not given: the ascension (Acts 1:9). Days 41 to 49: waiting, not "
                   "many days (Acts 1:5). Day 50: two loaves of new wheat waved (Leviticus 23:17), and the Holy "
                   "Spirit poured out on the day of Pentecost (Acts 2:1-4).")


PLATES = {"cup-order": cup_order, "four-cups-four-promises": four_cups,
          "once-a-year-once-for-all": once_for_all, "fifty-days": fifty_days}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "feasts-year-wheel.svg").write_text(wheel() + "\n", encoding="utf-8")
    for slug, lines, _month, _day, status, _when, _ref, _ang in FEASTS:
        (OUT / f"{slug}.svg").write_text(badge(slug, lines, status), encoding="utf-8")
    for name, draw in PLATES.items():
        (OUT / f"{name}.svg").write_text(draw() + "\n", encoding="utf-8")
    print(f"wrote {len(FEASTS) + 1 + len(PLATES)} files to {OUT}")


if __name__ == "__main__":
    main()
