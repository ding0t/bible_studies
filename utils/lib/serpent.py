"""The serpent of Genesis 3, drawn one way for the plates and the comics.

Genesis calls it a nachash (H5175), the ordinary Hebrew word for a snake (Exodus 4:3; Numbers 21:6), and crafty
(3:1). So it is a snake with a raised head and a watching eye. It has no legs or wings: some infer legs from the
curse, "on your belly will you go" (3:14), and the text does not say so. The dragon of Revelation 12:9 is John's
vision of who spoke, and is not drawn here.
"""

import math

from lib.larkin import GOLD, GOLD_EDGE, RED

SERPENT = "#66763a"
SERPENT_EDGE = "#2b3316"
SERPENT_BELLY = "#d9c68a"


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
