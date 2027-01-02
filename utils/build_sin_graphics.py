"""Draw the sin plates: four-states and ruined-and-made-new for sin/the-knowledge-of-good-and-evil.md, and
nine-marks for sin/the-pattern-of-the-first-sin.md.

    python3 utils/build_sin_graphics.py

four-states is a sequence plate: one human figure drawn four times at one size, as God made us,
as we are born since Adam, in Christ, and glorified, so the eye compares what has changed in the
same person. The corruption is drawn as dark threads running through the figure. That is this
site's drawing of Scripture's pictures (leaven through the dough, a stain that will not wash out),
and the key says so. Jesus is named on the plate in words and is not drawn.

ruined-and-made-new is a relationship plate: six of Scripture's pictures of what sin has done to us, each
beside the same thing as God makes it new. Every row names the people the words were first said to, and a
dashed note says that reading the six together of everyone born of Adam is the study's own step.

nine-marks is a relationship plate: the nine marks of the first sin in the words of Genesis 3, each beside
something God has said that answers it. The serpent runs down the first six, which are the lie at work, and
stops where the last three begin. The pairing is the study's, so the arrows are dashed.
"""

import math
from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT,
                        BLUE, BLUE_TINT, EARTH_TINT, text, svg_open, heading, credit, closing,
                        node, arrow, rows_svg, rows_height, wrap, banner)

OUT = Path(__file__).resolve().parent.parent / "docs" / "content" / "assets" / "img" / "sin"

LEAF = "#6f8a55"       # foliage, living
LEAF_DARK = "#4d5f3d"
DUSK = "#4a4038"       # the sky of the fallen panel
THREAD = "#5a1414"     # the corruption
ROBE = "#fffdf7"
ROBE_FALLEN = "#b5a48c"
WATER = "#8fb3cf"

SCENE_W, SCENE_H = 196, 232
FX, FY, FH = SCENE_W / 2, 218, 182   # the figure: centre, feet, height; the same in every panel


def body_path():
    """One robed person, no face, the same outline in all four panels."""
    x, y, h = FX, FY, FH
    def p(dx, dy):
        return f"{x + h * dx:.1f} {y - h * dy:.1f}"
    return (f"M{p(-.19, 0)} L{p(-.135, .42)} L{p(-.20, .40)} Q{p(-.19, .66)} {p(-.13, .72)} "
            f"Q{p(-.04, .745)} {p(-.035, .80)} H{x + h * .035:.1f} Q{p(.04, .745)} {p(.13, .72)} "
            f"Q{p(.19, .66)} {p(.20, .40)} L{p(.135, .42)} L{p(.19, 0)} Z")


def person(pid, robe, threads=None, edge=INK):
    """The figure, with the corruption's threads clipped inside it. threads: None, 'all' or 'some'."""
    r = FH * .095
    hx, hy = FX, FY - FH * .88
    out = [f'<defs><clipPath id="{pid}"><path d="{body_path()}"/>'
           f'<circle cx="{hx}" cy="{hy:.1f}" r="{r:.1f}"/></clipPath></defs>',
           f'<path d="{body_path()}" fill="{robe}" stroke="{edge}" stroke-width="1.8"/>',
           f'<circle cx="{hx}" cy="{hy:.1f}" r="{r:.1f}" fill="{robe}" stroke="{edge}" stroke-width="1.8"/>',
           # the sleeves' inner edge and two folds, so it reads as a robe
           f'<path d="M{FX - FH * .135:.1f} {FY - FH * .42:.1f} L{FX - FH * .115:.1f} {FY - FH * .58:.1f} '
           f'M{FX + FH * .135:.1f} {FY - FH * .42:.1f} L{FX + FH * .115:.1f} {FY - FH * .58:.1f} '
           f'M{FX - FH * .06:.1f} {FY - 6} L{FX - FH * .04:.1f} {FY - FH * .36:.1f} '
           f'M{FX + FH * .07:.1f} {FY - 6} L{FX + FH * .045:.1f} {FY - FH * .32:.1f}" stroke="{edge}" '
           f'stroke-width="1.1" fill="none" stroke-linecap="round" opacity="0.55"/>']
    if threads:
        cx, cy = FX, FY - FH * .57     # they spread from the heart (Mark 7:21)
        ends = [(-34, 100), (-20, 102), (-6, 104), (10, 104), (24, 102), (36, 98), (-26, 52), (26, 54),
                (-34, 24), (34, 22), (-24, -24), (24, -24), (-9, -76), (9, -78), (0, -84)]
        if threads == "some":
            ends = [(-32, 100), (10, 104), (34, 22), (-34, 24)]
        width = 2.6 if threads == "all" else 1.3
        g = []
        for i, (dx, dy) in enumerate(ends):
            bend = 13 if i % 2 else -13
            mx, my = cx + dx * .5 + bend, cy + dy * .5
            g.append(f'<path d="M{cx} {cy:.1f} Q{mx:.1f} {my:.1f} {cx + dx} {cy + dy:.1f}"/>')
            if threads == "all":
                g.append(f'<path d="M{(cx + mx) / 2:.1f} {(cy + my) / 2:.1f} q{-bend} {dy * .12:.1f} '
                         f'{-bend * 1.6:.1f} {dy * .32:.1f}" stroke-width="1.4"/>')
        out.append(f'<g clip-path="url(#{pid})" fill="none" stroke="{THREAD}" stroke-width="{width}" '
                   f'stroke-linecap="round">{"".join(g)}</g>')
        out.append(f'<circle cx="{cx}" cy="{cy:.1f}" r="{6 if threads == "all" else 3}" fill="{THREAD}"/>')
    return out


def tree(x, y, s=1.0, leaf=LEAF, fruit=RED, bare=False):
    """A tree with its foot on y; bare once it is out of reach."""
    out = [f'<path d="M{x - 4 * s:.1f} {y} q{2 * s:.1f} {-26 * s:.1f} 0 {-44 * s:.1f} h{8 * s:.1f} '
           f'q{-2 * s:.1f} {18 * s:.1f} 0 {44 * s:.1f} Z" fill="{GOLD_EDGE}"/>']
    if bare:
        out.append(f'<path d="M{x} {y - 40 * s:.1f} l{-16 * s:.1f} {-24 * s:.1f} M{x} {y - 40 * s:.1f} '
                   f'l{15 * s:.1f} {-26 * s:.1f} M{x} {y - 40 * s:.1f} v{-32 * s:.1f}" stroke="{GOLD_EDGE}" '
                   f'stroke-width="{3 * s:.1f}" fill="none" stroke-linecap="round"/>')
        return out
    for dx, dy, r in [(-15, -54, 17), (15, -54, 17), (0, -70, 19), (0, -50, 17)]:
        out.append(f'<circle cx="{x + dx * s:.1f}" cy="{y + dy * s:.1f}" r="{r * s:.1f}" fill="{leaf}"/>')
    for dx, dy in [(-18, -52), (-4, -72), (12, -62), (18, -46), (-3, -48)]:
        out.append(f'<circle cx="{x + dx * s:.1f}" cy="{y + dy * s:.1f}" r="{3.2 * s:.1f}" fill="{fruit}"/>')
    return out


def rays(cx, cy, r0, r1, n, colour, width=1.4):
    from math import cos, sin, pi
    return [f'<path d="M{cx + r0 * cos(a):.1f} {cy + r0 * sin(a):.1f} L{cx + r1 * cos(a):.1f} '
            f'{cy + r1 * sin(a):.1f}" stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>'
            for a in (2 * pi * i / n for i in range(n))]


def scene(i, x, y):
    """One panel's picture in its own frame, clipped to it."""
    ground = {0: "#dfe6cd", 1: "#8c7a63", 2: "#e6e3cc", 3: GOLD_TINT}[i]
    sky = {0: "#eef3ee", 1: DUSK, 2: BLUE_TINT, 3: "#fff8e2"}[i]
    g = [f'<rect width="{SCENE_W}" height="{SCENE_H}" fill="{sky}"/>',
         f'<path d="M0 198 Q{SCENE_W / 2} 184 {SCENE_W} 198 V{SCENE_H} H0 Z" fill="{ground}"/>']
    if i == 0:
        g += tree(28, 200, .86) + tree(168, 200, .86, leaf="#86a06a", fruit=GOLD)
        g += person("p0", ROBE)
    elif i == 1:
        g += tree(26, 200, .95, bare=True) + tree(170, 200, .95, bare=True)
        g += person("p1", ROBE_FALLEN, "all", edge="#1f1812")
    elif i == 2:
        # light from above: the Spirit given (Ezekiel 36:27); no person of the Godhead is drawn
        g.append(f'<path d="M{FX - 26} 0 H{FX + 26} L{FX + 74} 206 H{FX - 74} Z" fill="{GOLD}" opacity="0.38"/>')
        g += person("p2", ROBE, "some")
    else:
        g += rays(FX, FY - FH * .55, 92, 150, 36, GOLD)
        g.append(f'<circle cx="{FX}" cy="{FY - FH * .55:.1f}" r="90" fill="{GOLD}" opacity="0.28"/>')
        g += tree(28, 202, .86) + tree(168, 202, .86)          # the tree of life on either side (Revelation 22:2)
        g.append(f'<path d="M0 222 q24 -7 49 0 t49 0 t49 0 t49 0 V{SCENE_H} H0 Z" fill="{WATER}"/>')
        g += person("p3", "#ffffff", edge=GOLD_EDGE)
    return ([f'<g transform="translate({x} {y})"><clipPath id="s{i}"><rect width="{SCENE_W}" '
             f'height="{SCENE_H}" rx="5"/></clipPath><g clip-path="url(#s{i})">'] + g +
            [f'</g><rect width="{SCENE_W}" height="{SCENE_H}" rx="5" fill="none" stroke="{INK}" '
             f'stroke-width="1.6"/></g>'])


STATES = [
    ("1 · As God made us", "No sin within: temptation comes from outside", [
        ("“God made mankind upright”", "quote"), ("Ecclesiastes 7:29", "ref"),
        ("“And God looked upon all that He had made, and indeed, it was very good.”", "quote"),
        ("Genesis 1:31", "ref")]),
    ("2 · As we are born since Adam", "Sin runs through the whole", [
        ("“every inclination of his heart is evil from his youth”", "quote"),
        ("Genesis 8:21", "ref"),
        ("“we were by nature children of wrath”", "quote"), ("Ephesians 2:3", "ref"),
        ("Still made in God’s likeness (James 3:9)", "muted")]),
    ("3 · In Christ", "Washed and made new, and the flesh still fights", [
        ("“if anyone is in Christ, he is a new creation”", "quote"), ("2 Corinthians 5:17", "ref"),
        ("“the flesh craves what is contrary to the Spirit”", "quote"), ("Galatians 5:17", "ref"),
        ("Sin “shall not be your master” (Romans 6:14)", "muted")]),
    ("4 · Glorified", "Sin is gone, and the body is made new", [
        ("“we will be like Him, for we will see Him as He is”", "quote"), ("1 John 3:2", "ref"),
        ("“the dead will be raised imperishable, and we will be changed”", "quote"),
        ("1 Corinthians 15:52", "ref")]),
]

STEPS = [
    [("Adam disobeys", "title"),
     ("“through the disobedience of the one man the many were made sinners” (Romans 5:19)", "body")],
    [("God sends His Son Jesus, and you are born of the Spirit", "title"),
     ("He took our flesh “yet was without sin” (Hebrews 4:15). His blood “cleanses us from all sin” "
      "(1 John 1:7), and “spirit is born of the Spirit” (John 3:6).", "body")],
    [("Christ appears", "title"),
     ("He “will transform our lowly bodies to be like His glorious body” (Philippians 3:21)", "body")],
]


def four_states():
    out, y = heading("One nature, four states", "What happened to us, and what God does about it", y=50), 116
    left, tx = 40, 40 + SCENE_W + 24
    tw = W - 40 - tx
    for i, (title, where, rows) in enumerate(STATES):
        out += scene(i, left, y)
        head = [(title, "big"), (where, "red")]
        h = rows_height(head, tw) + 8 + rows_height(rows, tw) + 7
        ty = y + max(0, (SCENE_H - h) / 2)
        svg, hh = rows_svg(tx, ty, head, tw)
        out += svg
        ry = ty + hh + 8
        for row in rows:
            svg, rh = rows_svg(tx, ry, [row], tw)
            out += svg
            ry += rh + (7 if row[1] == "ref" else 0)
        y += SCENE_H
        if i < len(STEPS):
            fill = [RED_TINT, GOLD_TINT, GOLD_TINT][i]
            cx = left + SCENE_W / 2
            card, ch = node(left + 40, y + 22, W - 80 - 40, STEPS[i], fill=fill)
            out += arrow(left + 18, y + 4, left + 18, y + ch + 40, colour=RED if i == 0 else GOLD_EDGE,
                         width=4, head=14)
            out += card
            y += ch + 44
    y += 30
    note = [("The threads are our drawing of the corruption. Scripture’s own pictures are leaven through the "
             "dough (1 Corinthians 5:6), a stain no soap removes (Jeremiah 2:22) and cloth gone to ruin "
             "(Jeremiah 13:7). They spread here from the heart, as Jesus said evil does (Mark 7:21).", "muted")]
    svg, nh = node(40, y, W - 80, note, dashed=True)
    out += svg
    y += nh + 54
    c, ch = closing(y, "“Create in me a clean heart, O God, and renew a right spirit within me.”", "Psalm 51:10")
    out += c
    y += ch + 8
    out.append(text(W / 2, y + 6, "Scripture quotations: BSB", 12, "middle", fill=MUTED))
    y += 52
    desc = ("One robed figure, without a face, drawn four times at the same size. 1, as God made us: a clean "
            "figure between two fruiting trees; no sin within, and temptation comes from outside (Ecclesiastes 7:29; "
            "Genesis 1:31). Then Adam disobeys (Romans 5:19). 2, as we are born since Adam: the same figure "
            "under a dark sky with dark threads running from the heart through every part; sin runs through the "
            "whole (Genesis 8:21; Ephesians 2:3), and the person is still made in God's likeness (James 3:9). "
            "Then God sends His Son Jesus, who took our flesh yet was without sin (Hebrews 4:15), whose blood "
            "cleanses us from all sin (1 John 1:7), and you are born of the Spirit (John 3:6). 3, in Christ: "
            "the figure is clean in a shaft of light, with a few thin threads left; washed and made new, and "
            "the flesh still fights (2 Corinthians 5:17; Galatians 5:17; Romans 6:14). Then Christ appears "
            "(Philippians 3:21). 4, glorified: the figure shines with no thread left, between the trees of life "
            "beside the river; sin is gone and the body is made new (1 John 3:2; 1 Corinthians 15:52). A dashed "
            "note says that the threads are this site's drawing, and that Scripture's own pictures are leaven, a "
            "stain and ruined cloth. Closing verse: Psalm 51:10.")
    return "\n".join(svg_open(round(y), "One nature, four states: as made, fallen, in Christ, glorified", desc)
                     + out + [credit(round(y)), "</svg>"]) + "\n"


# --- ruined-and-made-new -------------------------------------------------------------------------

PW, PH = 308, 150            # one picture; the pair in a row is always the same size
CLAY, CLAY_DARK = "#b9764a", "#7d4a2b"
DOUGH, DOUGH_EDGE = "#ecd9ae", "#a98a52"
STONE, STONE_LIGHT, STONE_DARK = "#8f8c86", "#aeaba4", "#55524d"
CRIMSON = "#a3202c"


def line(d, colour=INK, width=1.8, opacity=1):
    return (f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity="{opacity}"/>')


def shape(d, fill, edge=INK, width=1.8):
    return f'<path d="{d}" fill="{fill}" stroke="{edge}" stroke-width="{width}" stroke-linejoin="round"/>'


def wheel():
    return [shape("M144 124 H164 L172 150 H136 Z", "#8d7350"),
            f'<ellipse cx="154" cy="122" rx="86" ry="12" fill="#a88c63" stroke="{INK}" stroke-width="1.8"/>',
            f'<ellipse cx="154" cy="120" rx="70" ry="8" fill="none" stroke="{INK}" stroke-width="0.8" opacity="0.5"/>']


def pot(new):
    if new:
        return wheel() + [
            shape("M124 120 Q88 84 128 56 Q136 48 130 34 H178 Q172 48 180 56 Q220 84 184 120 Z", CLAY),
            f'<ellipse cx="154" cy="34" rx="24" ry="5.5" fill="{CLAY_DARK}" stroke="{INK}" stroke-width="1.6"/>',
            line("M112 76 Q154 88 196 76", GOLD, 3.2), line("M109 86 Q154 98 199 86", GOLD, 1.6),
            line("M120 100 Q112 84 126 68", "#e0a47c", 3, .8)]
    return wheel() + [
        shape("M104 120 Q80 104 98 88 Q92 70 116 72 Q118 54 142 64 Q160 46 178 68 Q206 60 204 84 "
              "Q232 94 208 120 Z", CLAY),
        shape("M116 74 Q132 92 158 80 Q180 92 200 78 Q182 68 176 70 Q158 52 142 66 Q122 58 116 74 Z",
              CLAY_DARK, width=1.4),
        line("M150 82 L142 96 L152 104 L146 119", INK, 1.8), line("M186 88 L194 100 L188 110", INK, 1.5),
        line("M108 92 Q118 102 112 116", CLAY_DARK, 2)]


def bread(new):
    if new:
        out = []
        for i, (cx, cy) in enumerate([(150, 116), (158, 98), (152, 80)]):
            out += [f'<ellipse cx="{cx}" cy="{cy + 5}" rx="84" ry="15" fill="{DOUGH_EDGE}"/>',
                    f'<ellipse cx="{cx}" cy="{cy}" rx="84" ry="15" fill="#f3e6c4" stroke="{DOUGH_EDGE}" '
                    f'stroke-width="1.6"/>']
        for dx, dy in [(-56, 1), (-34, -6), (-32, 6), (-10, -1), (12, -8), (14, 6), (36, -3), (56, 3)]:
            out.append(f'<ellipse cx="{152 + dx}" cy="{80 + dy}" rx="2.6" ry="1.5" fill="{DOUGH_EDGE}"/>')
        return out
    # a risen loaf cut open, holed from edge to edge
    loaf = "M62 124 Q44 84 84 62 Q112 30 158 36 Q212 28 232 64 Q268 86 246 124 Z"
    holes = [(78, 104, 7), (92, 82, 6), (104, 108, 8), (112, 64, 7), (124, 88, 10), (138, 112, 6), (144, 56, 8),
             (154, 84, 7), (166, 106, 9), (174, 62, 9), (188, 86, 7), (200, 110, 7), (206, 64, 7), (218, 90, 9),
             (234, 108, 7), (84, 120, 4), (120, 118, 4), (186, 118, 4), (98, 96, 4), (140, 74, 4), (204, 78, 4),
             (72, 88, 4), (238, 88, 4), (160, 46, 4), (126, 50, 4)]
    return ([shape(loaf, DOUGH, "#8a6a35", 5)] +
            [f'<ellipse cx="{x}" cy="{y}" rx="{r_}" ry="{r_ * .72:.1f}" fill="#c3a56a" stroke="#8a6a35" '
             f'stroke-width="0.9"/>' for x, y, r_ in holes])


def cloth(new):
    d = "M84 26 Q154 36 224 26 L230 122 Q212 130 194 122 Q176 114 158 123 Q140 131 120 122 Q100 115 78 123 Z"
    out = [line("M0 20 Q154 36 308 20", "#7a6a4f", 2)]
    fill = "#ffffff" if new else "#e2d3b6"
    out.append(shape(d, fill, "#7f8ea3" if new else INK))
    folds = ("M112 34 Q106 78 112 116 M154 36 Q160 80 156 120 M194 34 Q200 76 196 118")
    if new:
        out.append(line(folds, "#a9b9cc", 1.3))
        for x, y in [(26, 52), (48, 92), (30, 128), (62, 62), (258, 48), (284, 84), (254, 112), (282, 132), (50, 30)]:
            out.append(line(f"M{x - 5} {y} H{x + 5} M{x - 2.5} {y - 4.3} L{x + 2.5} {y + 4.3} "
                            f"M{x - 2.5} {y + 4.3} L{x + 2.5} {y - 4.3}", "#ffffff", 1.6))
    else:
        out.append('<path d="M128 52 Q148 40 166 54 Q190 52 186 72 Q202 88 180 96 Q168 112 150 100 Q126 106 126 86 '
                   f'Q110 68 128 52 Z" fill="{CRIMSON}" opacity="0.88"/>')
        out.append(f'<circle cx="202" cy="58" r="6" fill="{CRIMSON}" opacity="0.8"/>'
                   f'<circle cx="108" cy="104" r="5" fill="{CRIMSON}" opacity="0.8"/>'
                   f'<circle cx="206" cy="108" r="4" fill="{CRIMSON}" opacity="0.8"/>')
        out.append(line(folds, INK, 1, .45))
        # the abundance of soap, used and no help
        out.append('<rect x="246" y="116" width="42" height="19" rx="6" fill="#f2ead6" stroke="#3b2f1e" '
                   'stroke-width="1.6"/>')
        out += [f'<circle cx="{x}" cy="{y}" r="{r_}" fill="#ffffff" stroke="#8b8268" stroke-width="1"/>'
                for x, y, r_ in [(250, 110, 6), (262, 106, 8), (275, 110, 5), (268, 95, 4), (284, 102, 3)]]
    for x in (92, 216):
        out.append(f'<rect x="{x - 3}" y="17" width="6" height="18" rx="2" fill="{GOLD_EDGE}" stroke="{INK}" '
                   f'stroke-width="1"/>')
    return out


def orchard(new):
    if new:
        # an oak (Isaiah 61:3): a thick trunk, a broad crown and acorns
        out = [shape("M138 134 Q147 112 144 84 H164 Q161 112 172 134 Z", "#7a5a34", "#3b2f1e", 1.4)]
        out += [f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="{c}"/>' for x, y, a, b, c in [
            (104, 74, 34, 22, "#5f7f49"), (204, 74, 34, 22, "#5f7f49"), (126, 50, 36, 27, LEAF),
            (182, 50, 36, 27, LEAF), (154, 36, 38, 27, LEAF), (154, 72, 44, 23, LEAF)]]
        for x, y in [(98, 76), (122, 52), (144, 74), (160, 38), (184, 58), (208, 74)]:
            out.append(f'<ellipse cx="{x}" cy="{y + 4}" rx="3" ry="4.6" fill="#c79a4b"/>'
                       f'<path d="M{x - 4} {y + 1} q4 -5 8 0 Z" fill="#5b4a33"/>')
        return out
    out = [line("M154 84 L112 50 M154 84 L198 48 M154 92 L154 34 M128 63 L104 72 M180 62 L210 74 M154 58 L136 32 "
                "M154 56 L174 28", "#5b4a33", 5)]
    out.append(shape("M146 132 Q150 106 148 82 H160 Q158 108 163 132 Z", "#5b4a33", "#3b2f1e", 1.2))
    for x, y in [(120, 57), (188, 56), (154, 46), (142, 41), (168, 37), (112, 69), (202, 70)]:      # thorns
        out.append(line(f"M{x} {y} l-7 -6 M{x} {y} l7 -7", "#5b4a33", 1.8))
    for x, y in [(104, 82), (210, 84), (112, 60), (198, 58), (136, 42), (174, 38), (128, 74)]:
        out.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{THREAD}"/>'
                   f'<path d="M{x - 3} {y - 1} q3 4 6 0" stroke="#1f1008" stroke-width="1.2" fill="none"/>')
    out += [f'<ellipse cx="{x}" cy="{y}" rx="7" ry="4.5" fill="{THREAD}"/>' for x, y in [(118, 134), (196, 136), (216, 131)]]
    return out


HEART = ("M154 128 C118 102 96 82 98 56 C100 30 138 24 154 52 C170 24 208 30 210 56 C212 82 190 102 154 128 Z")


def heart(new):
    if new:
        return (rays(154, 76, 72, 96, 28, GOLD, 2) +
                [shape(HEART, "#b93a3a", "#6e1717", 2),
                 line("M114 58 Q116 42 130 42", "#eba79b", 5, .9)])
    return ['<clipPath id="stone"><path d="' + HEART + '"/></clipPath>', f'<path d="{HEART}" fill="{STONE}"/>',
            '<g clip-path="url(#stone)">'
            f'<path d="M90 20 L140 30 L126 66 L98 72 Z M170 84 L214 62 L200 110 L166 124 Z" fill="{STONE_LIGHT}"/>'
            f'<path d="M126 66 L154 88 L140 132 L100 92 L98 72 Z M172 30 L214 30 L206 64 L176 58 Z" fill="#7b7872"/></g>',
            line("M154 52 L146 68 L160 80 L150 98 L157 112", STONE_DARK, 3),
            line("M126 66 L146 68 M160 80 L190 74", STONE_DARK, 1.6), shape(HEART, "none", STONE_DARK, 2.4)]


def figure_at(pid, cx, feet, s, *args, **kw):
    return ([f'<g transform="translate({cx - FX * s:.1f} {feet - FY * s:.1f}) scale({s})">'] +
            person(pid, *args, **kw) + ["</g>"])


def birth(new):
    if new:
        # the wind Jesus compares the Spirit's birth to (John 3:8); God Himself is not drawn
        out = [f'<path d="M132 0 H176 L214 136 H94 Z" fill="{GOLD}" opacity="0.4"/>']
        out += figure_at("b3", 154, 138, .66, "#ffffff", edge=GOLD_EDGE)
        for d in ["M14 50 H84 q16 0 16 -13 q0 -10 -11 -10 q-9 0 -9 8", "M8 72 H96", "M26 94 H80 q14 0 14 11 q0 9 -9 9",
                  "M208 44 H262 q15 0 15 -12 q0 -9 -10 -9", "M214 68 H298", "M210 92 H270 q13 0 13 11 q0 8 -8 8"]:
            out.append(line(d, BLUE, 2.6, .6))
        return out
    return (figure_at("b1", 128, 138, .66, ROBE_FALLEN, "all", edge="#1f1812") +
            figure_at("b2", 202, 138, .40, ROBE_FALLEN, "all", edge="#1f1812"))


# (drawing, title, who it was first said to, (our side: quotation, reference), (God's side: quotation, reference))
PAIRS = [
    (pot, "Ruined, and formed again", "said of the house of Israel",
     ("“became flawed in his hand”", "Jeremiah 18:4"),
     ("“so he formed it into another vessel”", "Jeremiah 18:4")),
    (bread, "Leavened, and a new batch", "said to the church at Corinth",
     ("“a little leaven works through the whole batch of dough”", "1 Corinthians 5:6"),
     ("“a new unleavened batch, as you really are”", "1 Corinthians 5:7")),
    (cloth, "Stained, and washed white", "said to Jerusalem and Judah",
     ("“the stain of your guilt is still before Me”", "Jeremiah 2:22"),
     ("“they will be as white as snow”", "Isaiah 1:18")),
    (orchard, "A bad tree, and a good one", "said of false prophets, and of Zion’s mourners",
     ("“a bad tree cannot bear good fruit”", "Matthew 7:18"),
     ("“oaks of righteousness, the planting of the LORD”", "Isaiah 61:3")),
    (heart, "Stone, and a living heart", "promised to the house of Israel",
     ("“your heart of stone”", "Ezekiel 36:26"),
     ("“I will give you a new heart”", "Ezekiel 36:26")),
    (birth, "Born of flesh, and born of the Spirit", "said to Nicodemus",
     ("“Flesh is born of flesh”", "John 3:6"),
     ("“spirit is born of the Spirit”", "John 3:6")),
]


def ruined_and_made_new():
    lx, rx = 36, W - 36 - PW
    out = heading("Ruined, and made new", "Six pictures from Scripture, and God’s answer to each", y=50)
    y = 112
    out += banner(lx + PW / 2, y, PW - 60, "What we are since Adam", fill=THREAD)
    out += banner(rx + PW / 2, y, PW - 60, "What God makes", fill=GOLD_EDGE)
    y += 44
    for i, (draw, title, said, ours, his) in enumerate(PAIRS):
        out.append(text(lx, y + 16, f"{i + 1} · {title}", 17, weight="bold"))
        out.append(text(W - 36, y + 16, said, 13, "end", fill=MUTED, italic=True))
        y += 26
        for side, (x, sky, ground) in enumerate([(lx, "#ddd2c0", "#b9a88c"), (rx, "#dfeaf0", "#e6e0bf")]):
            cid = f"r{i}{side}"
            out += [f'<g transform="translate({x} {y})"><clipPath id="{cid}"><rect width="{PW}" height="{PH}" rx="5"/>'
                    f'</clipPath><g clip-path="url(#{cid})"><rect width="{PW}" height="{PH}" fill="{sky}"/>'
                    f'<path d="M0 126 Q154 118 {PW} 126 V{PH} H0 Z" fill="{ground}"/>']
            out += draw(bool(side))
            out.append(f'</g><rect width="{PW}" height="{PH}" rx="5" fill="none" stroke="{INK}" stroke-width="1.6"/></g>')
        out += arrow(lx + PW + 4, y + PH / 2, rx - 4, y + PH / 2, colour=GOLD_EDGE, width=4, head=14)
        y += PH + 6
        deepest = 0
        for x, (quote, ref) in [(lx, ours), (rx, his)]:
            svg, h = rows_svg(x, y, [(quote, "quote"), (ref, "ref")], PW)
            out += svg
            deepest = max(deepest, h)
        y += deepest + 20
    note, nh = node(36, y, W - 72, [
        ("Each picture was first said to the people named beside it. Reading the six together, of everyone born of "
         "Adam (Romans 5:19) and of everyone in Christ, is this study’s reading. In pictures 3 and 4 God’s answer "
         "comes from another passage.", "muted")], dashed=True)
    out += note
    y += nh + 52
    c, ch = closing(y, "“The old has passed away. Behold, the new has come!”", "2 Corinthians 5:17")
    out += c
    y += ch + 8
    out.append(text(W / 2, y + 6, "Scripture quotations: BSB", 12, "middle", fill=MUTED))
    y += 52
    return "\n".join(svg_open(round(y), "Ruined, and made new: six pictures of sin and of what God does", PAIRS_DESC)
                     + out + [credit(round(y)), "</svg>"]) + "\n"


PAIRS_DESC = (
    "Six pairs of pictures. On the left is what we are since Adam, on the right what God makes, with an arrow from "
    "left to right. 1: a slumped, cracked pot on the potter's wheel, which became flawed in his hand, and a sound "
    "pot on the same wheel, formed into another vessel (Jeremiah 18:4, said of the house of Israel). 2: a risen loaf "
    "cut open with holes from edge to edge, since a little leaven works through the whole batch of dough, and a stack "
    "of flat unleavened bread, a new unleavened batch (1 Corinthians 5:6-7, said to the church at Corinth). 3: a cloth "
    "on a line with a crimson stain and used soap beside it, the stain of your guilt is still before Me (Jeremiah "
    "2:22), and a white cloth among snowflakes, as white as snow (Isaiah 1:18), said to Jerusalem and Judah. 4: a "
    "thorny bare tree with dark fruit, a bad tree cannot bear good fruit (Matthew 7:18, said of false prophets), and "
    "a broad green oak with acorns, oaks of righteousness, the planting of the LORD (Isaiah 61:3, said of the mourners "
    "in Zion). 5: "
    "a cracked grey heart of stone, and a living red heart with light around it, I will give you a new heart (Ezekiel "
    "36:26, promised to the house of Israel). 6: a parent and child with the same dark threads running through both, "
    "flesh is born of flesh, and one clean figure in light and wind, spirit is born of the Spirit (John 3:6, said to "
    "Nicodemus). A dashed note says that reading the six together of everyone born of Adam and everyone in Christ is "
    "this study's reading, and that in pictures 3 and 4 God's answer comes from another passage. Closing verse: "
    "2 Corinthians 5:17.")


# --- nine-marks ----------------------------------------------------------------------------------

SERPENT = "#66763a"
SERPENT_EDGE = "#2b3316"
SERPENT_BELLY = "#d9c68a"


def fruit_icon():
    return (f'<circle cx="0" cy="4" r="15" fill="{RED}" stroke="{INK}" stroke-width="1.8"/>'
            f'<path d="M0 -10 Q1 -18 6 -21" stroke="{INK}" stroke-width="2.4" fill="none"/>'
            f'<path d="M3 -14 Q14 -24 20 -14 Q12 -8 3 -14 Z" fill="{LEAF}" stroke="{LEAF_DARK}" stroke-width="1.4"/>')


def leaf_icon():
    """A fig leaf: five lobes on a stem."""
    return (f'<path d="M0 22 V8 M0 10 C-8 14 -20 12 -19 3 C-14 4 -12 2 -12 -1 C-20 -3 -20 -14 -11 -15 C-9 -10 -6 -9 -4 -11 '
            f'C-7 -19 -2 -24 0 -24 C2 -24 7 -19 4 -11 C6 -9 9 -10 11 -15 C20 -14 20 -3 12 -1 C12 2 14 4 19 3 '
            f'C20 12 8 14 0 10 Z" fill="{LEAF}" stroke="{LEAF_DARK}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'<path d="M0 8 V-16 M0 4 L-12 5 M0 -2 L-12 -9 M0 4 L12 5 M0 -2 L12 -9" stroke="{LEAF_DARK}" stroke-width="1.1" fill="none"/>')


def scales_icon():
    return (f'<path d="M0 -20 V18 M-11 20 H11 M-18 -13 H18" stroke="{GOLD_EDGE}" stroke-width="2.8" fill="none" stroke-linecap="round"/>'
            f'<path d="M-18 -13 L-25 4 H-11 Z M18 -13 L11 4 H25 Z" fill="none" stroke="{INK}" stroke-width="1.2"/>'
            f'<path d="M-26 4 H-10 Q-12 12 -18 12 Q-24 12 -26 4 Z M10 4 H26 Q24 12 18 12 Q12 12 10 4 Z" fill="{GOLD}" stroke="{INK}" stroke-width="1.5"/>')


def pointing_icon():
    """A hand pointing away from itself."""
    return (f'<path d="M-24 -7 H-13 V13 H-24 Z" fill="{EARTH_TINT}" stroke="{INK}" stroke-width="1.6"/>'
            f'<path d="M-13 -6 L-2 -11 H2 L1 -5 H21 Q25 -5 25 -1.5 Q25 2 21 2 H6 Q10 3 9 6 Q9 8 7 8 Q8 13 3 13 H-6 L-13 11 Z" '
            f'fill="#c79a72" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>')


# (group, [(mark, its words in Genesis 3, reference, pictogram, lead-in, God's answer, reference)])
MARKS = [
    ("What the lie says about God", [
        ("It doubts His word", "“Did God really say...?”", "Genesis 3:1", "question",
         "Jesus answered,", "“It is written”", "Matthew 4:4"),
        ("It doubts His goodness", "“For God knows...”", "Genesis 3:5", "tree_garden",
         None, "“He withholds no good thing from those who walk with integrity”", "Psalm 84:11"),
        ("It denies His judgment", "“You will not surely die”", "Genesis 3:4", scales_icon,
         None, "“Turn from your evil ways! For why should you die...?”", "Ezekiel 33:11"),
    ]),
    ("What the lie offers you", [
        ("You will be like God", "“you will be like God”", "Genesis 3:5", "crown",
         None, "“when Christ appears, we will be like Him”", "1 John 3:2"),
        ("You will have secret knowledge", "“your eyes will be opened”", "Genesis 3:5", "eye",
         "Christ,", "“in whom are hidden all the treasures of wisdom and knowledge”", "Colossians 2:3"),
        ("It is good, and you can use it for good", "“good for food and pleasing to the eyes”", "Genesis 3:6", fruit_icon,
         None, "“obedience is better than sacrifice”", "1 Samuel 15:22"),
    ]),
    ("What the sin does next", [
        ("It spreads", "“She also gave some to her husband”", "Genesis 3:6", "people",
         None, "“through the obedience of the one man the many will be made righteous”", "Romans 5:19"),
        ("It hides", "“they hid themselves”", "Genesis 3:8", leaf_icon,
         "God called,", "“Where are you?”", "Genesis 3:9"),
        ("It blames", "“The woman whom You gave me”", "Genesis 3:12", pointing_icon,
         None, "“If we confess our sins, He is faithful and just to forgive us our sins”", "1 John 1:9"),
    ]),
]


def _smooth(points, step=3.0):
    """Points evenly spaced along a smooth curve (Catmull-Rom) through the given ones."""
    pts = [points[0]] + points + [points[-1]]
    dense = []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        for k in range(40):
            t = k / 40
            dense.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                               for a, b, c, d in zip(p0, p1, p2, p3)))
    dense.append(points[-1])
    out, left = [dense[0]], step
    for (x0, y0), (x1, y1) in zip(dense, dense[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        while d >= left > 0:
            x0, y0 = x0 + (x1 - x0) * left / d, y0 + (y1 - y0) * left / d
            out.append((x0, y0))
            d, left = math.hypot(x1 - x0, y1 - y0), step
        left -= d
    return out


def _poly(pts, fill, extra=""):
    return f'<path d="M{" L".join(f"{x:.1f} {y:.1f}" for x, y in pts)} Z" fill="{fill}"{extra}/>'


def serpent_body(points, neck=13, girth=23):
    """A scaled body along a curve: a slim neck, a full middle and a fine tail."""
    line_ = _smooth(points)
    n = len(line_)
    half, normal = [], []
    for i in range(n):
        f = i / (n - 1)
        w = neck + (girth - neck) * min(1, f / .22) if f < .66 else girth * (1 - ((f - .66) / .34) ** 1.5) + 1.2
        half.append(w / 2)
        (x0, y0), (x1, y1) = line_[max(0, i - 1)], line_[min(n - 1, i + 1)]
        d = math.hypot(x1 - x0, y1 - y0) or 1
        normal.append((-(y1 - y0) / d, (x1 - x0) / d))

    def at(i, across):
        i = max(0, min(n - 1, i))
        return line_[i][0] + normal[i][0] * half[i] * across, line_[i][1] + normal[i][1] * half[i] * across

    def ribbon(lo, hi):
        return [at(i, lo) for i in range(n)] + [at(i, hi) for i in reversed(range(n))]

    out = [_poly(ribbon(-1, 1), SERPENT, f' stroke="{SERPENT_EDGE}" stroke-width="2.4" stroke-linejoin="round"'),
           _poly(ribbon(.62, .97), SERPENT_BELLY)]
    plates = " ".join(f"M{at(i, .62)[0]:.1f} {at(i, .62)[1]:.1f} L{at(i, .97)[0]:.1f} {at(i, .97)[1]:.1f}" for i in range(2, n - 8, 2))
    out.append(f'<path d="{plates}" stroke="{SERPENT_EDGE}" stroke-width=".7" opacity=".7"/>')
    small, diamonds, hearts = [], [], []
    for i in range(3, n - 6, 2):
        for k, across in enumerate((-.78, -.42, -.06, .30) if (i // 2) % 2 else (-.60, -.24, .12, .46)):
            a, b, c, d = at(i - 2, across), at(i, across - .17), at(i + 2, across), at(i, across + .17)
            small.append("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in (a, b, c, d)) + " Z")
    for i in range(8, n - 10, 11):
        for bag, along, wide in ((diamonds, 5, .50), (hearts, 2.6, .24)):
            k = round(along)
            bag.append("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in
                                       (at(i - k, -.14), at(i, -.14 - wide), at(i + k, -.14), at(i, -.14 + wide))) + " Z")
    out.append(f'<path d="{" ".join(small)}" fill="none" stroke="{SERPENT_EDGE}" stroke-width=".6" opacity=".55"/>')
    out.append(f'<path d="{" ".join(diamonds)}" fill="{SERPENT_EDGE}"/>')
    out.append(f'<path d="{" ".join(hearts)}" fill="{GOLD_EDGE}"/>')
    out.append(_poly(ribbon(-1, -.66), SERPENT_EDGE, ' opacity=".38"'))
    return out


def serpent_head(x, y, tilt, s=1.0):
    """Seen from the side, pointing right, its neck joining at (x, y): a low brow over a slit eye, and the
    mouth drawn back at the corner. All of it is snake; nothing is added that Genesis does not say."""
    return [
        f'<g transform="translate({x} {y}) rotate({tilt}) scale({s})" stroke-linejoin="round" stroke-linecap="round">',
        f'<path d="M50 5 Q57 6 61 4 M61 4 Q65 1 69 1 M61 4 Q65 6 68 9" stroke="{RED}" stroke-width="1.7" fill="none"/>',
        f'<path d="M-4 5 C4 13 14 16 26 14 C38 13 47 10 51 5 L30 3 L8 2 Z" fill="{SERPENT_BELLY}" stroke="{SERPENT_EDGE}" stroke-width="2"/>',
        f'<path d="M-5 -7 C3 -11 8 -17 19 -17 C29 -17 35 -12 43 -8 C50 -5 54 -2 53 2 C52 5 47 6 41 6 C31 6 22 10 13 8 C6 7 0 8 -5 7 Z" '
        f'fill="{SERPENT}" stroke="{SERPENT_EDGE}" stroke-width="2.2"/>',
        f'<path d="M52 4 C44 8 35 5 25 8 C17 10.500 10 8 7 2" stroke="{SERPENT_EDGE}" stroke-width="1.7" fill="none"/>',
        f'<path d="M0 -6 L8 -11 L13 -6 L6 -1 Z M12 -13 L19 -14.500 L20 -9 L14 -7 Z M0 3 L6 1 L9 4" fill="{SERPENT_EDGE}" opacity=".55"/>',
        f'<ellipse cx="28.500" cy="-5" rx="5.400" ry="4.400" fill="{GOLD}" stroke="{SERPENT_EDGE}" stroke-width="1.3"/>',
        f'<path d="M29.500 -9 Q31.500 -5 29.500 -1 Q27.500 -5 29.500 -9 Z" fill="#14120a"/><circle cx="27" cy="-6.300" r=".9" fill="#fff"/>',
        f'<path d="M19 -11.500 Q28 -12 37 -5.500 L35 -4.500 Q28 -9 20 -8 Z" fill="{SERPENT_EDGE}"/>',
        f'<circle cx="46.500" cy="-2.500" r="1.200" fill="{SERPENT_EDGE}"/></g>']


def serpent(top, bottom):
    """Down the margin and in behind the cards, so that it is seen, lost and seen again; the tail in a coil."""
    pts = [(38, top + 1), (29, top - 1), (25, top + 12), (32, top + 30)]
    turns = 6
    end = bottom - 46
    y0 = top + 62
    for k in range(turns + 1):
        pts.append((97 if k % 2 == 0 else 37, y0 + (end - y0) * k / turns))
    pts += [(64, end + 36), (42, end + 42), (30, end + 25), (44, end + 12), (66, end + 22), (72, end + 42), (56, end + 56), (38, end + 58)]
    return serpent_body(pts), serpent_head(36, top + 1, 8, .84)


def nine_marks():
    lx, lw, rx = 100, 282, 420
    rw = W - 34 - rx
    out = heading("The nine marks", "The first sin in Genesis 3, and what God says to each mark", y=50)
    at_back = len(out)
    y, n, ys = 112, 0, []
    for g, (group, marks) in enumerate(MARKS):
        out += banner(lx + lw / 2, y, lw - 30, group, fill=THREAD, size=13)
        if g == 0:
            out += banner(rx + rw / 2, y, rw - 40, "What God says", fill=GOLD_EDGE, size=13)
        y += 40
        for mark, words, ref, icon, lead, answer, aref in marks:
            n += 1
            left = [(mark, "title"), (words, "quote"), (ref, "ref")]
            right = ([(lead, "body")] if lead else []) + [(answer, "quote"), (aref, "ref")]
            row = max(76, rows_height(left, lw - 76) + 24, rows_height(right, rw - 24) + 24)
            drawn = callable(icon)
            # A drawn icon takes the same room as a named one, so every mark's words start on one line.
            svg, _ = node(lx, y, lw, left, icon="question" if drawn else icon, icon_size=44, min_h=row, pad=12)
            if drawn:
                svg = [s for s in svg if not s.startswith("<g")]
                svg.append(f'<g transform="translate({lx + 34} {y + row / 2:.1f}) scale(.88)">{icon()}</g>')
            out += svg
            svg, _ = node(rx, y, rw, right, min_h=row, pad=12, stroke=GOLD_EDGE, fill=GOLD_TINT, sw=1.8)
            out += svg
            out += arrow(lx + lw + 5, y + row / 2, rx - 5, y + row / 2, colour=GOLD_EDGE, dashed=True, width=2.2, head=10)
            out.append(f'<circle cx="{lx}" cy="{y + 2:.1f}" r="12" fill="{INK}"/>')
            out.append(text(lx, y + 7, str(n), 14, "middle", "bold", fill=PAPER))
            ys.append((y, row))
            y += row + 14
        y += 12
    body, head = serpent(118, ys[5][0] + ys[5][1])
    # Behind every card, but in front of the page.
    out[at_back:at_back] = body
    out += head
    for k, (ry, row) in enumerate(ys[6:]):
        # The serpent has gone; what is left in the margin is the leaves they sewed (Genesis 3:7).
        out.append(f'<g transform="translate({[50, 62, 48][k]} {ry + row / 2:.1f}) rotate({[-24, 38, 150][k]}) scale(.72)" opacity=".8">{leaf_icon()}</g>')
    note, nh = node(36, y, W - 72, [
        ("The words on the left are Genesis 3. Setting these answers beside them is this study’s pairing, so the "
         "arrows are dashed. Ezekiel spoke to the house of Israel, and Samuel to Saul. Genesis calls the serpent "
         "a nachash, the ordinary Hebrew word for a snake. It names no fruit.", "muted")], dashed=True)
    out += note
    y += nh + 52
    c, ch = closing(y, "“the Son of God was revealed, to destroy the works of the devil”", "1 John 3:8")
    out += c
    y += ch + 8
    out.append(text(W / 2, y + 6, "Scripture quotations: BSB", 12, "middle", fill=MUTED))
    y += 52
    return "\n".join(svg_open(round(y), "The nine marks of the first sin, and what God says to each", marks_desc())
                     + out + [credit(round(y)), "</svg>"]) + "\n"


def marks_desc():
    """Built from MARKS, so the alt text cannot drift from the plate."""
    said, n = [], 0
    for group, marks in MARKS:
        said.append(f"{group}.")
        for mark, words, ref, _, lead, answer, aref in marks:
            n += 1
            said.append(f"{n}: {mark[0].lower() + mark[1:]}, {words} ({ref}); beside it, {lead + ' ' if lead else ''}{answer} ({aref}).")
    return ("Nine rows. On the left is each mark of the first sin in the words of Genesis 3, on the right something God "
            "has said that answers it, with a dashed arrow between them. A scaled serpent with a watching eye winds down beside marks 1 to 6, slipping behind the cards, and "
            "fallen fig leaves lie beside marks 7 to 9. " + " ".join(said) + " A dashed note says that the pairing is this "
            "study's own. Closing verse: 1 John 3:8, the Son of God was revealed to destroy the works of the devil.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("four-states", four_states), ("ruined-and-made-new", ruined_and_made_new),
                     ("nine-marks", nine_marks)]:
        (OUT / f"{name}.svg").write_text(fn(), encoding="utf-8")
        print(f"wrote {OUT / name}.svg")


if __name__ == "__main__":
    main()
