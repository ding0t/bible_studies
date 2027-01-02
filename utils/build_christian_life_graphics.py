"""Draw the Christian Life plates: though-the-fig-tree for christian-life/even-if-he-does-not.md.

    python3 utils/build_christian_life_graphics.py

though-the-fig-tree is an imagery plate of Habakkuk 3:16-18: the six losses of verse 17 on one hillside,
numbered in the order Habakkuk names them, with the prophet standing among them. Everything numbered is in
the text. Where each thing stood is not, so the key says the arrangement is the plate's. The vine and the
olive keep their leaves because the verse says only that they have no fruit. Habakkuk wears the dress the
comics reserve for him (utils/lib/comic.py), and no light or figure stands for God: his joy is given in words.
"""

import math
from pathlib import Path

from lib.comic import figure, prop_bare_tree, prop_stall
from lib.larkin import W, PAPER, INK, MUTED, RED, GOLD, text, svg_open, heading, credit

OUT = Path(__file__).resolve().parent.parent / "docs" / "content" / "assets" / "img" / "christian-life"

X0, X1, TOP, BOT = 30, 690, 108, 618
HORIZON = 300
FAR, MID, NEAR = "#a3956f", "#b7a277", "#c4ad7d"
SOIL, FURROW = "#9a7a52", "#6f5436"
OLIVE_LEAF, OLIVE_DARK, OLIVE_LITE = "#7f8a66", "#5d6849", "#a3ab88"
VINE_LEAF, VINE_DARK = "#8a8a4a", "#5f5f30"
WOOD, WOOD_DARK = "#7a5c3c", "#43301d"
ROCK, ROCK_DARK, ROCK_LITE = "#a79b88", "#5e5547", "#c4bbad"

LOSSES = [   # (callout x, y, the words of Habakkuk 3:17 in the BSB)
    (56, 312, "“the fig tree does not bud”"),
    (362, 440, "“no fruit is on the vines”"),
    (664, 232, "“the olive crop fails”"),
    (262, 330, "“the fields produce no food”"),
    (482, 318, "“the sheep are cut off from the fold”"),
    (664, 440, "“no cattle are in the stalls”"),
]


def callout(n, x, y, r=11, fill=PAPER):
    return [f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>',
            text(x, y + r * .42, str(n), r * 1.2, "middle", "bold")]


def olive(x, y, s):
    """An olive in leaf with no olives on it: a split, twisted trunk and a silver-green crown."""
    out = [f'<g transform="translate({x} {y}) scale({s})">', '<ellipse cx="0" cy="2" rx="60" ry="7" fill="#00000026"/>',
           f'<path d="M-20 2 Q-8 -14 -14 -34 Q-18 -56 -36 -74 L-26 -80 Q-8 -66 -3 -50 Q4 -70 24 -86 L34 -78 Q14 -58 13 -36 '
           f'Q12 -14 24 2 Q8 -4 2 2 Q-6 -5 -20 2 Z" fill="#7d6d58" stroke="#43382b" stroke-width="1.6"/>',
           '<path d="M-6 -4 Q2 -24 -4 -46 M8 -6 Q4 -24 10 -44 M-12 -20 Q-10 -36 -20 -54" fill="none" stroke="#43382b" stroke-width="1.2"/>']
    for cx, cy, r in ((-46, -92, 27), (44, -96, 28), (-16, -112, 31), (20, -122, 30), (-64, -74, 18), (66, -76, 19), (0, -92, 26)):
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{r * 1.1:.1f}" ry="{r * .8:.1f}" fill="{OLIVE_DARK}"/>')
        for k in range(26):      # narrow leaves, turned by the golden angle so no two clusters repeat
            a, d = k * 2.39996, r * math.sqrt((k + .5) / 26)
            lx, ly = cx + 1.1 * d * math.cos(a), cy + .82 * d * math.sin(a)
            out.append(f'<ellipse cx="{lx:.1f}" cy="{ly:.1f}" rx="6" ry="1.9" fill="{(OLIVE_LEAF, OLIVE_LITE)[k % 3 == 0]}" '
                       f'transform="rotate({(k * 47) % 180} {lx:.1f} {ly:.1f})"/>')
    return out + ['</g>']


def vine_row(x0, x1, y, s):
    """A row of staked vines, in leaf and with no clusters."""
    out, n = [], 4
    step = (x1 - x0) / (n - 1)
    for k in range(n):
        x = x0 + k * step
        out.append(f'<path d="M{x:.1f} {y} V{y - 52 * s:.1f}" stroke="{WOOD_DARK}" stroke-width="{4 * s:.1f}"/>')
        out.append(f'<path d="M{x + 5 * s:.1f} {y} q{-9 * s:.1f} {-14 * s:.1f} {1 * s:.1f} {-26 * s:.1f} t{-3 * s:.1f} {-20 * s:.1f}" '
                   f'fill="none" stroke="{WOOD}" stroke-width="{4.5 * s:.1f}" stroke-linecap="round"/>')
    for wire in (46, 30):
        d = f"M{x0 - 8} {y - wire * s:.1f} " + " ".join(f"q{step / 2:.1f} {5 * s:.1f} {step:.1f} 0" for _ in range(n - 1))
        out.append(f'<path d="{d}" fill="none" stroke="{WOOD}" stroke-width="{2.6 * s:.1f}"/>')
        for k in range(11):
            lx, ly = x0 - 4 + k * (x1 - x0 + 8) / 10, y - wire * s + (3 if k % 2 else -3) * s
            out.append(f'<path d="M0 -7 L4 -3 L9 -3 L6 2 L7 7 L0 5 L-7 7 L-6 2 L-9 -3 L-4 -3 Z" fill="{(VINE_LEAF, VINE_DARK)[k % 3 == 1]}" '
                       f'stroke="{VINE_DARK}" stroke-width="0.6" transform="translate({lx:.1f} {ly:.1f}) rotate({(k * 53) % 70 - 35}) scale({s * .95:.2f})"/>')
    return out


def fold(cx, cy, s):
    """A dry-stone sheepfold with its gateway open and nothing inside."""
    rx, ry = 74 * s, 21 * s
    out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{rx:.1f}" ry="{ry:.1f}" fill="#8f7b55"/>']
    def course(a0, a1, n, rows):
        for row in range(rows):
            for k in range(n):
                a = math.radians(a0 + (a1 - a0) * (k + (row % 2) * .5) / n)
                px, py = cx + rx * math.cos(a), cy + ry * math.sin(a) - row * 7.5 * s
                out.append(f'<ellipse cx="{px:.1f}" cy="{py:.1f}" rx="{(7.6 - (k * 5 % 3) * .7) * s:.1f}" ry="{4.6 * s:.1f}" '
                           f'fill="{(ROCK, ROCK_LITE, "#968a77")[(k + row) % 3]}" stroke="{ROCK_DARK}" stroke-width="0.8"/>')
    course(182, 358, 17, 3)     # the far wall, then the near wall with the gateway left open
    course(2, 74, 7, 3)
    course(108, 178, 7, 3)
    return out


def though_the_fig_tree():
    h = 946
    out = svg_open(h, "Though the fig tree does not bud",
        "An illustrated plate of Habakkuk 3:16-18. On one dry hillside under a heavy sky stand the six losses of verse 17, "
        "numbered in Habakkuk's order: 1, a fig tree with no bud on it; 2, a row of vines in leaf with no grapes; 3, an olive "
        "tree in leaf with no olives; 4, ploughed fields with nothing growing; 5, a stone sheepfold with its gateway open and no "
        "sheep; 6, a cattle shed with three empty stalls. In the middle of them stands 7, the prophet Habakkuk, with both arms "
        "raised. The key quotes each line, and says that he trembled where he stood (3:16). A dashed line notes that Habakkuk "
        "does not say where each thing stood. At the foot: 'yet I will exult in the LORD; I will rejoice in the God of my "
        "salvation!' (Habakkuk 3:18, BSB).")
    out.append('<defs>'
        '<linearGradient id="ff-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4b4a52"/>'
        '<stop offset="0.6" stop-color="#94806f"/><stop offset="1" stop-color="#dcb88a"/></linearGradient>'
        f'<linearGradient id="ff-ground" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{NEAR}"/>'
        f'<stop offset="1" stop-color="#94794f"/></linearGradient>'
        f'<clipPath id="ff-scene"><rect x="{X0}" y="{TOP}" width="{X1 - X0}" height="{BOT - TOP}" rx="4"/></clipPath>'
        f'<clipPath id="ff-field"><path d="M150 398 Q250 330 392 336 L412 388 Q300 392 176 428 Z"/></clipPath></defs>')
    out += heading("Though the Fig Tree Does Not Bud", "Six losses, and a man rejoicing among them · Habakkuk 3:16-18")
    out.append('<g clip-path="url(#ff-scene)">')
    out.append(f'<rect x="{X0}" y="{TOP}" width="660" height="260" fill="url(#ff-sky)"/>')
    for cx, cy, rx, ry, o in ((150, 142, 190, 26, .5), (420, 126, 230, 24, .55), (620, 172, 170, 20, .4), (270, 190, 200, 15, .3), (90, 222, 130, 10, .22)):
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#35343c" opacity="{o}"/>')
    out.append(f'<path d="M30 {HORIZON + 4} Q120 246 230 280 T430 268 T690 252 V420 H30 Z" fill="{FAR}"/>'
               f'<path d="M30 326 Q190 284 350 310 T690 294 V470 H30 Z" fill="{MID}"/>'
               f'<path d="M30 424 Q210 380 400 394 T690 378 V620 H30 Z" fill="url(#ff-ground)"/>')
    # 4. The fields: ploughed and bare.
    out.append(f'<path d="M150 398 Q250 330 392 336 L412 388 Q300 392 176 428 Z" fill="{SOIL}" stroke="{FURROW}" stroke-width="1.2"/>'
               '<g clip-path="url(#ff-field)">')
    for k in range(13):
        out.append(f'<path d="M{140 + k * 23} 436 Q{205 + k * 17} 372 {262 + k * 12} 326" fill="none" stroke="{FURROW}" stroke-width="2.6" opacity="0.75"/>'
                   f'<path d="M{145 + k * 23} 436 Q{209 + k * 17} 372 {265 + k * 12} 326" fill="none" stroke="#c09c6e" stroke-width="1.3" opacity="0.7"/>')
    out.append('</g>')
    out += fold(482, 372, .92)                       # 5
    out += olive(604, 400, 1.02)                     # 3
    for k in range(18):                              # cracked ground: atmosphere
        px, py = 60 + (k * 97) % 600, 470 + (k * 41) % 138
        out.append(f'<path d="M{px} {py} l12 4 l7 -5 m-7 5 l5 8 l13 2" fill="none" stroke="#6e5635" stroke-width="1" opacity="0.5"/>')
    out.append(prop_bare_tree(126, 548, 1.4))        # 1
    out += vine_row(238, 342, 506, 1.2)              # 2
    out.append(prop_stall(588, 562, 0.96))           # 6
    out.append('<ellipse cx="424" cy="596" rx="46" ry="7" fill="#00000030"/>')
    out.append(figure("habakkuk", 424, 594, 1.55, face=1, pose="praise")[0])
    out.append('</g>')
    out.append(f'<rect x="{X0}" y="{TOP}" width="660" height="{BOT - TOP}" rx="4" fill="none" stroke="{INK}" stroke-width="2"/>')
    for n, (x, y, _) in enumerate(LOSSES, 1):
        out += callout(n, x, y)
    out += callout(7, 478, 540, fill=GOLD)

    y = BOT + 34
    for n, (_, _, words) in enumerate(LOSSES, 1):
        col, row = (n - 1) // 3, (n - 1) % 3
        kx = 46 + col * 318
        out += callout(n, kx, y + row * 27 - 5, r=10)
        out.append(text(kx + 18, y + row * 27, words, 15))
    y += 3 * 27 + 8
    out += callout(7, 46, y - 5, r=10, fill=GOLD)
    out.append(text(64, y, "Habakkuk, who has just said, “I trembled where I stood”", 15))
    out.append(text(X1, y, "Habakkuk 3:16", 13, "end", italic=True, fill=MUTED))
    y += 26
    out.append(f'<path d="M36 {y - 5} h22" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    out.append(text(64, y, "Not stated: where each one stood. Verse 17 lists them in this order.", 13.5, italic=True, fill=MUTED))
    y += 44
    out.append(text(W / 2, y, "NOTHING IS GIVEN BACK BEFORE HE REJOICES", 14, "middle", "bold", fill=RED, spacing="1.2"))
    out.append(text(W / 2, y + 38, "“yet I will exult in the LORD;", 21, "middle", "bold"))
    out.append(text(W / 2, y + 66, "I will rejoice in the God of my salvation!”", 21, "middle", "bold"))
    out.append(text(W / 2, y + 90, "Habakkuk 3:18 (BSB)", 13.5, "middle", italic=True, fill=MUTED))
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "though-the-fig-tree.svg"
    path.write_text(though_the_fig_tree() + "\n", encoding="utf-8")
    print(f"wrote {path.name} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
