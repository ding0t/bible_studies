"""Draw the salvation plates: two-debts-to-scale for salvation/the-unforgiving-servant.md.

    python3 utils/build_salvation_graphics.py

two-debts-to-scale is a pattern plate of Matthew 18:24, 28, drawn to the sources' own measures. The
upper grid is ten thousand talents, one square a talent; the lower grid is one of those squares
opened out, six thousand denarii, one dot a denarius, with the fellow servant's hundred denarii as
its first row. Solid is what a source states (Festus for the Attic talent, Josephus for the tax of
Herod's heirs, Matthew 20:2 for a day's wage); dashed is reckoned from those, or the Hebrew
reckoning that doubles the sum.
"""

from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD_EDGE, GOLD_TINT, BLUE,
                        BLUE_TINT, text, svg_open, heading, credit, closing, node,
                        key_solid_dashed, esc)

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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("two-debts-to-scale", two_debts_to_scale)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print(f"wrote {OUT / name}.svg")


if __name__ == "__main__":
    main()
