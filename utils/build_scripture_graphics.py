"""Draw the plates for scripture/translations.md in the Larkin hand.

    python3 utils/build_scripture_graphics.py            # both
    python3 utils/build_scripture_graphics.py nt-three-lines

Both redraw Ken Johnson's (Bible Facts) diagrams of text transmission with his own spoken dates,
because the shape is a useful map of a disagreement. They are his framing, and the plate says so:
the line he argues for is drawn heavy, and a claim the page disputes is dashed with the page's
reason beside it. If the page's verdict on a claim changes, change it here and re-run.
"""

import sys
from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT, BLUE,
                        BLUE_TINT, EARTH_TINT, HALO, text, svg_open, heading, credit, node, arrow, rows_svg,
                        key_solid_dashed)
from lib.pictos import pict

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "scripture"
LEAF = "#4f6b2f"


def _finish(body, h, title, desc):
    h += 18
    return "\n".join(svg_open(h, title, desc) + body + [credit(h), "</svg>"]) + "\n"


def scroll_len(cx, y, length, colour):
    """A scroll drawn to the length his label claims for the text: fullest, smallest, fuller still."""
    x0, x1 = cx - length / 2, cx + length / 2
    return [f'<rect x="{x0:.1f}" y="{y}" width="{length:.1f}" height="22" fill="{CARD}" stroke="{colour}" stroke-width="1.4"/>',
            f'<rect x="{x0 - 6:.1f}" y="{y - 4}" width="8" height="30" rx="4" fill="#8a6440" stroke="{INK}" stroke-width="1"/>',
            f'<rect x="{x1 - 2:.1f}" y="{y - 4}" width="8" height="30" rx="4" fill="#8a6440" stroke="{INK}" stroke-width="1"/>',
            *[f'<path d="M{x0 + 8:.1f} {y + 7 + 5 * k} H{x1 - 8:.1f}" stroke="{MUTED}" stroke-width="1"/>'
              for k in range(3)]]


def three_lines(title, subtitle, source, lines, note_rows, desc, tail=None):
    out = heading(title, subtitle)
    y = 112
    out.append(f'<rect x="40" y="{y}" width="{W - 80}" height="30" rx="5" fill="{GOLD_TINT}" stroke="{GOLD_EDGE}" '
               f'stroke-dasharray="5 4"/>')
    out.append(text(W / 2, y + 20, "His framing and his spoken dates, redrawn: a map of a disagreement", 13, "middle",
                    italic=True, fill=GOLD_EDGE))
    y += 48
    s, h = node(W / 2 - 170, y, 340, source, icon="scroll", icon_size=40, stroke=INK, sw=2)
    out += s
    y += h
    cw, gap = 206, 16
    xs = [28 + i * (cw + gap) for i in range(3)]
    fork = y + 26
    out.append(f'<path d="M{W / 2} {y} V{fork}" stroke="{INK}" stroke-width="2"/>')
    tops = fork + 22
    bottoms = []
    for (label, colour, favoured, nodes, extra), x in zip(lines, xs):
        cx = x + cw / 2
        width = 6 if favoured else 2
        out.append(f'<path d="M{W / 2} {fork} H{cx} V{tops + 22}" stroke="{colour}" stroke-width="{width}" fill="none"/>')
        out.append(f'<rect x="{x}" y="{tops + 24}" width="{cw}" height="34" rx="5" fill="{colour}"/>')
        for k, part in enumerate(label.split("|")):
            out.append(text(cx, tops + 37 + 14 * k, part, 11.5 if "|" in label else 12.5, "middle", "bold", fill=PAPER))
        yy = tops + 24 + 34 + 14
        for rows, dashed in nodes:
            s, h = node(x, yy, cw, rows, dashed=dashed, stroke=RED if dashed else colour, sw=2 if favoured else 1.4)
            out += s
            yy += h
            out += arrow(cx, yy + 2, cx, yy + 16, colour=colour, width=width / 1.5 + 0.6, head=8)
            yy += 18
        yy -= 18
        if extra:
            yy = extra(cx, yy + 12, colour, out)
        if favoured:
            out.append(text(cx, tops + 16, "the line he argues for", 12, "middle", italic=True, fill=colour, extra=HALO))
        bottoms.append(yy)
    y = max(bottoms) + 26
    out += key_solid_dashed(W / 2 - 230, y, "His claim", "A claim this page disputes")
    y += 42
    lines_, nh = rows_svg(W / 2, y, note_rows, W - 90, "middle")
    out += lines_
    y += nh + 20
    if tail:
        y = tail(y, out)
    return _finish(out, y, title, desc)


def nt_three_lines():
    lengths = {"Byzantine": 150, "Alexandrian": 86, "Hebrew": 176}

    def scroll_for(key):
        def draw(cx, y, colour, out):
            out += scroll_len(cx, y, lengths[key], colour)
            return y + 30
        return draw

    lines = [
        ("BYZANTINE LINE", BLUE, True, [
            ([("Greek, “Lucianic”", "title"), ("c. AD 150", "ref"),
              ("Lucian of Antioch died in 312, and the recension's attribution is itself debated", "muted")], True),
            ([("Received Text", "title"), ("printed AD 1400s", "ref")], False),
            ([("“Fullest text”", "title"), ("the KJV, AD 1611", "ref")], False)], scroll_for("Byzantine")),
        ("ALEXANDRIAN LINE", GOLD_EDGE, False, [
            ([("Greek, “abridged”", "title"), ("c. AD 100-200", "ref"),
              ("“Abridged” assumes the disputed direction: the mainstream reads the Byzantine as later and fuller",
               "muted")], True),
            ([("Critical Text", "title"), ("printed AD 1880s", "ref")], False),
            ([("“Smallest text”", "title")], False)], scroll_for("Alexandrian")),
        ("HEBREW AND ARAMAIC|LINE", LEAF, False, [
            ([("Text c. AD 200", "title"), ("manuscripts AD 500-1500", "ref")], False),
            ([("Copied from Greek in the Middle Ages", "title"), ("most of it, as he concedes", "ref")], False),
            ([("“Received Text plus”", "title"), ("readings back-translation does not explain", "muted")], False)],
         scroll_for("Hebrew")),
    ]
    return three_lines(
        "Three New Testament Lines", "As Ken Johnson frames the transmission",
        [("The New Testament", "title"), ("written c. AD 45-96", "ref")], lines,
        [("The scrolls are drawn to his labels, fullest, smallest and “plus”. A shorter text is not "
          "automatically earlier, and a longer one is not either: his own caution.", "muted")],
        "Ken Johnson's three lines of New Testament transmission, redrawn with his spoken dates. From the New "
        "Testament (c. AD 45-96): the Byzantine line, which he argues for, drawn heavy, through a Lucianic "
        "Greek text he dates c. AD 150 (dashed: Lucian died in 312 and the attribution is debated), the "
        "Received Text printed in the 1400s and the fullest text, the KJV of 1611; the Alexandrian line, "
        "through an abridged Greek text c. AD 100-200 (dashed: abridged assumes the disputed direction), the "
        "Critical Text printed in the 1880s and the smallest text; and the Hebrew and Aramaic line, a text "
        "c. AD 200 in manuscripts of AD 500-1500, mostly copied from Greek in the Middle Ages, which he calls "
        "Received Text plus.")


def grades(agrees, dates, dates_note=None):
    """His two axes as two marks: agrees with the New Testament's quotations; genealogies sound."""
    def draw(cx, y, colour, out):
        for k, (label, ok) in enumerate((("agrees with Paul", agrees), ("dates sound", dates))):
            gy = y + k * 26
            fill = LEAF if ok else RED
            out.append(f'<circle cx="{cx - 60}" cy="{gy + 8}" r="9" fill="{fill}"/>')
            mark = (f'<path d="M{cx - 64} {gy + 8} L{cx - 61} {gy + 12} L{cx - 55} {gy + 4}" stroke="{PAPER}" '
                    f'stroke-width="2.2" fill="none"/>' if ok else
                    f'<path d="M{cx - 64} {gy + 4} L{cx - 56} {gy + 12} M{cx - 56} {gy + 4} L{cx - 64} {gy + 12}" '
                    f'stroke="{PAPER}" stroke-width="2.2"/>')
            out.append(mark)
            out.append(text(cx - 44, gy + 13, label, 12.5, weight="bold", fill=fill))
        y += 52
        if dates_note:
            s, h = node(cx - 100, y, 200, [(dates_note, "muted")], dashed=True, stroke=RED, pad=7)
            out += s
            y += h
        return y
    return draw


def ot_three_lines():
    lines = [
        ("SEPTUAGINT LINE", GOLD_EDGE, False, [
            ([("Greek, the LXX", "title"), ("c. 200 BC", "ref")], False),
            ([("Corrupted AD 350s", "title"), ("published AD 1800s", "ref")], False)],
         grades(True, False)),
        ("MASORETIC LINE", BLUE, False, [
            ([("The Masoretic Text", "title"), ("c. AD 700 (his slide says ~700 BC; the spoken date is the one to read)",
                                                 "ref")], False),
            ([("Corrupted AD 700s", "title"), ("published AD 1800s", "ref")], False)],
         grades(False, True)),
        ("THE SCROLLS", LEAF, True, [
            ([("The Dead Sea Scrolls", "title"), ("c. 200 BC", "ref")], False),
            ([("“Uncorrupted” but fragmentary", "title"), ("published AD 1990s", "ref"),
              ("brackets mark 31.8% of words; 67% have a reconstructed or uncertain letter", "muted")], True)],
         grades(True, True, "“Dates sound” rests on one verse of Genesis 5 and none of Genesis 11")),
    ]

    def tail(y, out):
        s, h = node(40, y, W - 80, [
            ("What checks out here", "title"),
            ("Genesis 5:3: Brenton's Septuagint reads 230 years to Seth's birth where the Hebrew reads 130. "
             "Genesis 5:13: 4Q2 preserves a damaged Kenan; the eight hundred and forty after it is the editor's "
             "bracketed reconstruction, following the Masoretic against the Septuagint's 740.",
             "body")], icon="magnifier", icon_size=34, stroke=LEAF)
        out += s
        return y + h + 20

    return three_lines(
        "Three Old Testament Lines", "As Ken Johnson grades them, on two axes",
        [("The Hebrew Old Testament", "title"), ("c. 1500-400 BC", "ref")], lines,
        [("He grades each witness on whether it agrees with the New Testament's quotations and whether its "
          "genealogical numbers are sound.", "muted")],
        "Ken Johnson's three Old Testament witnesses descending from the Hebrew (c. 1500-400 BC), each graded "
        "on two axes. The Septuagint (c. 200 BC; corrupted in the AD 350s, published in the 1800s): agrees with "
        "Paul, dates unsound. The Masoretic Text (c. AD 700; corrupted in the 700s, published in the 1800s): "
        "disagrees with Paul, dates sound. The Dead Sea Scrolls, the line he prefers, drawn heavy (c. 200 BC; "
        "published in the 1990s): agrees with Paul and dates sound, with dashed cautions that the scrolls are "
        "fragmentary (the editors' brackets mark 31.8% of their words, and 67% carry at least one reconstructed or "
        "uncertain letter), and the dates verdict rests on one verse of "
        "Genesis 5 and none of Genesis 11. What checks out: at Genesis 5:3 the Septuagint has 230 to the "
        "Hebrew's 130, and at Genesis 5:13 4Q2 preserves only a damaged Kenan, its 840 (against the Septuagint's "
        "740) an editor's bracketed reconstruction that follows the Masoretic.",
        tail)


CHARTS = {"nt-three-lines": nt_three_lines, "ot-three-lines": ot_three_lines}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or CHARTS:
        (OUT / f"{name}.svg").write_text(CHARTS[name](), encoding="utf-8")
        print(f"wrote {name}.svg")


if __name__ == "__main__":
    main()
