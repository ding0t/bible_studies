"""Shared drawing hand for the Larkin-style charts: parchment, ink, ruled border, ribbons, cards.

Used by utils/build_tribulation_graphics.py and utils/build_last_things_graphics.py, so every chart
in last-things/ reads as one set. The confidence code lives here too: card(..., dashed=True) is an
event placed by inference, a solid card is one the text dates.
"""

import math

SERIF = "Georgia, 'Times New Roman', serif"
INK = "#3b2f1e"
MUTED = "#6b5a3e"
PAPER = "#faf6ec"
CARD = "#fffdf7"
RED = "#8b1e1e"
RED_TINT = "#f1dcd4"
GOLD = "#e8c46a"
GOLD_EDGE = "#a67c3d"
GOLD_TINT = "#f6ecd0"
BLUE = "#2f4f7f"
BLUE_TINT = "#e3e9f2"
EARTH_TINT = "#efe4d0"
CLOUD = "#ffffff"

W = 720
HALO = f'stroke="{PAPER}" stroke-width="5" stroke-linejoin="round" paint-order="stroke"'


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, size=15, anchor="start", weight=None, fill=INK, italic=False, spacing=None,
         extra=""):
    attrs = [f'x="{x:.1f}"', f'y="{y:.1f}"', f'font-size="{size}"', f'fill="{fill}"']
    if anchor != "start":
        attrs.append(f'text-anchor="{anchor}"')
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if italic:
        attrs.append('font-style="italic"')
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    if extra:
        attrs.append(extra)
    return f'<text {" ".join(attrs)}>{esc(s)}</text>'


def svg_open(h, title, desc):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" font-family="{SERIF}" '
        f'role="img" aria-labelledby="t d">',
        f'<title id="t">{esc(title)}</title>',
        f'<desc id="d">{esc(desc)}</desc>',
        f'<rect width="{W}" height="{h}" fill="{PAPER}"/>',
        # Larkin's charts sit inside a ruled double border.
        f'<rect x="8" y="8" width="{W - 16}" height="{h - 16}" fill="none" stroke="{INK}" stroke-width="2.5"/>',
        f'<rect x="14" y="14" width="{W - 28}" height="{h - 28}" fill="none" stroke="{INK}" stroke-width="0.8"/>',
    ]


def heading(title, subtitle, y=50, size=26, sub_size=15):
    return [
        text(W / 2, y, title.upper(), size, "middle", "bold", spacing="2"),
        text(W / 2, y + 28, subtitle, sub_size, "middle", fill=MUTED, italic=True),
        f'<path d="M{W / 2 - 150} {y + 42} H{W / 2 + 150}" stroke="{INK}" stroke-width="0.8"/>',
        f'<circle cx="{W / 2}" cy="{y + 42}" r="3" fill="{INK}"/>',
    ]


def banner(cx, y, w, label, fill=INK, ink=PAPER, size=14):
    """A ribbon with swallow-tailed ends, Larkin's label for an age or a realm."""
    h, n = 26, 10
    x0, x1 = cx - w / 2, cx + w / 2
    d = (f"M{x0 - n} {y} H{x1 + n} L{x1} {y + h / 2} L{x1 + n} {y + h} H{x0 - n} "
         f"L{x0} {y + h / 2} Z")
    return [f'<path d="{d}" fill="{fill}"/>',
            text(cx, y + h / 2 + size * 0.36, label, size, "middle", "bold", fill=ink, spacing="1.5")]


def cloud(cx, cy, w, fill=CLOUD, stroke=GOLD_EDGE):
    """A row of overlapping puffs; the flat base sits on cy."""
    n = max(3, int(w // 34))
    r = w / (n * 1.55)
    parts = []
    for i in range(n):
        x = cx - w / 2 + r + i * (w - 2 * r) / (n - 1)
        rr = r * (1.25 if i % 2 else 1.0)
        parts.append(f'<circle cx="{x:.1f}" cy="{cy - rr:.1f}" r="{rr:.1f}"/>')
    return [f'<g fill="{fill}" stroke="{stroke}" stroke-width="1.2">{"".join(parts)}</g>',
            f'<rect x="{cx - w / 2 + r * 0.6:.1f}" y="{cy - r * 0.9:.1f}" width="{w - r * 1.2:.1f}" '
            f'height="{r * 0.9:.1f}" fill="{fill}"/>',
            f'<path d="M{cx - w / 2 + r * 0.3:.1f} {cy} H{cx + w / 2 - r * 0.3:.1f}" stroke="{stroke}" stroke-width="1.2"/>']


def arrow_head(x, y, angle_deg, size=9, fill=INK):
    a = math.radians(angle_deg)
    p1 = (x - size * math.cos(a - 0.45), y - size * math.sin(a - 0.45))
    p2 = (x - size * math.cos(a + 0.45), y - size * math.sin(a + 0.45))
    return (f'<path d="M{x:.1f} {y:.1f} L{p1[0]:.1f} {p1[1]:.1f} L{p2[0]:.1f} {p2[1]:.1f} Z" '
            f'fill="{fill}"/>')


LINE = 17


def card(x, y, w, lines, ref, dashed=False, stroke=INK, fill=CARD, size=14):
    """An event: first line bold, then the rest, then the reference in italic. Returns (svg, height)."""
    h = 10 + LINE * len(lines) + (LINE if ref else 0)
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="5" fill="{fill}" '
           f'stroke="{stroke}" stroke-width="1.4"{dash}/>']
    ty = y + 4 + LINE * 0.85
    for i, ln in enumerate(lines):
        out.append(text(x + 8, ty, ln, size, weight="bold" if i == 0 else None))
        ty += LINE
    if ref:
        out.append(text(x + 8, ty, ref, size - 1.5, fill=MUTED, italic=True))
    return out, h


def legend_row(x, y, span=True, dashed="Placed by its order"):
    # `dashed` names what a dashed card means on this plate: one that also places a thing by
    # inference (the rapture before the week) has to say so.
    out = []
    c, _ = card(x, y, 150, ["The text dates it"], "", size=13)
    out += c
    w = max(210, 7 * len(dashed) + 16)
    c, _ = card(x + 175, y, w, [dashed], "", dashed=True, size=13)
    out += c
    if not span:
        return out
    bx = x + 175 + w + 27
    out.append(f'<path d="M{bx} {y + 2} V{y + 26}" stroke="{RED}" stroke-width="3"/>')
    out.append(f'<path d="M{bx - 6} {y + 2} H{bx + 6} M{bx - 6} {y + 26} H{bx + 6}" stroke="{RED}" stroke-width="1.5"/>')
    out.append(text(bx + 14, y + 19, "A span the text counts", 13))
    return out


def credit(h):
    return text(W - 24, h - 22, "After the manner of Clarence Larkin · the-way.lewy.au", 11,
                "end", fill=MUTED, italic=True)




# --- wrapped text, nodes and arrows: the diagram kit for the Larkin hand -------------------------
# The relationship and sequence plates that replaced the mermaid flowcharts are built from these, so
# every node across the site measures, wraps and marks its confidence the same way.

def width_of(s, size, bold=False):
    """Georgia's average advance, measured: ~0.5 em roman, ~0.56 em bold."""
    return len(s) * size * (0.56 if bold else 0.5)


def wrap(s, size, width, bold=False):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if width_of(trial, size, bold) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    return lines + [cur] if cur else lines


# row kinds for node(): (size, weight, italic, fill, line height)
ROW = {
    "title": (15, "bold", False, INK, 19),
    "body": (13.5, None, False, INK, 17),
    "quote": (13.5, None, True, INK, 17),
    "muted": (13, None, False, MUTED, 16),
    "ref": (12.5, None, True, MUTED, 16),
    "red": (14, "bold", False, RED, 18),
    "big": (18, "bold", False, INK, 22),
    "say": (16.5, None, True, INK, 20.5),   # a quotation that is the point of its card, not a caption
    "gap": (1, None, False, INK, 9),        # space between two groups in one card: give it a blank string
}


def rows_height(rows, width):
    h = 0
    for s, kind in rows:
        size, weight, _, _, lh = ROW[kind]
        h += lh * len(wrap(s, size, width, bool(weight)))
    return h


def rows_svg(x, y, rows, width, anchor="start"):
    """Wrapped rows from a top edge y; returns (svg, height)."""
    out, ty = [], y
    for s, kind in rows:
        size, weight, italic, fill, lh = ROW[kind]
        for ln in wrap(s, size, width, bool(weight)):
            out.append(text(x, ty + lh * 0.78, ln, size, anchor, weight, fill, italic))
            ty += lh
    return out, ty - y


def node(x, y, w, rows, icon=None, icon_size=40, dashed=False, stroke=INK, fill=CARD, pad=10,
         min_h=0, centre=False, sw=1.4):
    """A card of wrapped rows with an optional pictogram on its left. Returns (svg, height).

    rows: [(text, kind)], kind from ROW. Dashed is the plate's inference mark."""
    from lib.pictos import pict  # pictos imports this module's inks
    tx = x + pad + (icon_size + 8 if icon else 0)
    tw = x + w - pad - tx
    inner = rows_height(rows, tw)
    h = max(min_h, inner + 2 * pad, (icon_size + 2 * pad) if icon else 0)
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="5" fill="{fill}" '
           f'stroke="{stroke}" stroke-width="{sw}"{dash}/>']
    if icon:
        out.append(pict(icon, x + pad + icon_size / 2, y + h / 2, icon_size))
    ty = y + (h - inner) / 2
    if centre:
        svg, _ = rows_svg(tx + tw / 2, ty, rows, tw, "middle")
    else:
        svg, _ = rows_svg(tx, ty, rows, tw)
    return out + svg, h


def arrow(x1, y1, x2, y2, colour=INK, dashed=False, width=1.8, head=9):
    """A straight arrow, head at (x2, y2)."""
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    k = head * 0.8 / max(1e-6, math.hypot(x2 - x1, y2 - y1))
    ex, ey = x2 - (x2 - x1) * k, y2 - (y2 - y1) * k
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    return [f'<path d="M{x1:.1f} {y1:.1f} L{ex:.1f} {ey:.1f}" stroke="{colour}" stroke-width="{width}" '
            f'fill="none"{dash}/>', arrow_head(x2, y2, ang, head, colour)]


def arrow_path(pts, colour=INK, dashed=False, width=1.8, head=9):
    """An elbowed arrow through the points, head on the last."""
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    ang = math.degrees(math.atan2(yb - ya, xb - xa))
    k = head * 0.8 / max(1e-6, math.hypot(xb - xa, yb - ya))
    end = (xb - (xb - xa) * k, yb - (yb - ya) * k)
    d = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in list(pts[:-1]) + [end])
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    return [f'<path d="{d}" stroke="{colour}" stroke-width="{width}" fill="none" '
            f'stroke-linejoin="round"{dash}/>', arrow_head(xb, yb, ang, head, colour)]


def closing(y, line, ref, size=16):
    """The plate's last line: what the scene shows about God, in the text's words."""
    out = [f'<path d="M{W / 2 - 150} {y - 24} H{W / 2 + 150}" stroke="{GOLD_EDGE}" stroke-width="0.8"/>']
    ty = y
    for ln in wrap(line, size, W - 120):
        out.append(text(W / 2, ty, ln, size, "middle", italic=True))
        ty += size + 6
    out.append(text(W / 2, ty, ref, 13, "middle", fill=MUTED, italic=True))
    return out, ty + 13 - y


def key_solid_dashed(x, y, solid="Stated in the text", dashed="Inferred, or a reading"):
    """The confidence key every diagram carries: solid is stated, dashed is inference."""
    out = [f'<rect x="{x}" y="{y}" width="34" height="18" rx="3" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>',
           text(x + 42, y + 14, solid, 13)]
    x2 = x + 50 + width_of(solid, 13) + 24
    out += [f'<rect x="{x2}" y="{y}" width="34" height="18" rx="3" fill="{CARD}" stroke="{INK}" '
            f'stroke-width="1.4" stroke-dasharray="5 4"/>', text(x2 + 42, y + 14, dashed, 13)]
    return out
