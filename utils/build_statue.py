# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "contourpy", "shapely"]
# ///
"""Sculpt Nebuchadnezzar's image (Daniel 2:31-33) for the Daniel's kingdoms chart.

    uv run utils/build_statue.py && python3 utils/build_chart_sprites.py

The figure is a solid model (distance functions), lit as polished metal because Daniel calls it "of
exceeding brightness", then traced into flat vector bands, so it prints sharp at any size and needs no
filter or gradient. Writes docs/data/chart-statue.svg, a fragment build_chart_sprites.py wraps in the
`statue` symbol. Committed, because CI does not run Python.

Its units are 120 wide and 320 tall, and DanielKingdoms.jsx rules a line from each part's height
(PART_Y): head to 60, chest and arms to 122, middle and thighs to 205, legs to 270, feet to 300.
From the text: the metals, the ten toes, iron and clay in pieces that do not blend (Daniel 2:43), and a
stern face for "its appearance was frightening". The kilt, the cap of hair and the pose are the
drawing's own; no crown or emblem is given, so none is drawn. The comic on Daniel 2 draws the
same figure (prop_statue in lib/comic.py), so rebuild it too: python3 utils/build_comics.py.
"""

from pathlib import Path

import numpy as np
from contourpy import contour_generator
from shapely.geometry import Polygon

OUT = Path(__file__).resolve().parent.parent / "docs" / "data" / "chart-statue.svg"
PX = 5  # samples to a unit
F = np.float32


def length(*v): return np.sqrt(sum(c * c for c in v))


def ell(p, c, r):
    q = [(p[i] - c[i]) / r[i] for i in range(3)]
    k0 = length(*q); k1 = length(*[q[i] / r[i] for i in range(3)])
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def cap(p, a, b, ra, rb=None):
    rb = ra if rb is None else rb
    a = np.array(a, F); b = np.array(b, F); ab = b - a
    h = np.clip(sum((p[i] - a[i]) * ab[i] for i in range(3)) / float(ab @ ab), 0, 1)
    return length(*[p[i] - a[i] - ab[i] * h for i in range(3)]) - (ra + (rb - ra) * h)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k): return -smin(-a, -b, k)


def groove(y, at, depth=0.55, w=0.6): return depth * np.exp(-((y - at) / w) ** 2)


def head(p):
    x, y, z = p; m = (np.abs(x), y, z)
    d = ell(m, (0, 23, -1), (13.2, 14.5, 15.5))
    d = smin(d, ell(m, (0, 33.5, 2.5), (10.6, 12.5, 11.5)), 5)
    d = smin(d, ell(m, (0, 43, 9), (4.8, 3.2, 4.2)), 4)                 # chin
    d = smin(d, ell(m, (7.6, 31, 8.2), (3.6, 3, 3.6)), 3.5)             # cheekbone
    d = smax(d, -ell(m, (5.6, 26.6, 14.6), (4.3, 2.7, 3.8)), 2.2)       # eye socket
    d = smin(d, cap(m, (1.4, 25.0, 14.0), (9.8, 21.9, 10.6), 1.75, 1.25), 1.6)  # brow, drawn down
    d = smin(d, ell(m, (5.5, 27, 10.6), (3.1, 1.75, 2.1)), 0.5)         # eye
    d = smax(d, -cap(m, (2.7, 27.3, 13.5), (8.3, 27.2, 11.4), 0.32), 0.3)
    d = smin(d, cap(m, (0, 24.5, 13.6), (0, 32.6, 17.2), 1.35, 2.0), 1.8)     # nose
    d = smin(d, ell(m, (2.0, 33.2, 15), (1.5, 1.3, 1.8)), 1.0)
    d = smin(d, ell(m, (0, 37.3, 13.0), (4.6, 0.95, 1.8)), 0.9)
    d = smin(d, ell(m, (0, 39.3, 12.8), (3.7, 1.25, 1.9)), 0.9)
    d = smax(d, -cap(m, (0, 38.2, 14.6), (4.9, 39.3, 12.8), 0.45), 0.5)
    d = smin(d, ell(m, (13.0, 28.6, -0.5), (1.9, 4.4, 2.8)), 0.8)           # ear
    # a close cap of hair, scored
    hair = ell(m, (0, 21.3, -2.2), (14.4, 14.4, 16.4))
    line = 14.6 + 0.045 * m[0] ** 2 + 5.5 / (1 + np.exp(-(m[0] - 11.6) * 2.2))
    ang = np.arctan2(x, z + 6)
    hair = hair + 0.2 * np.cos(ang * 24) * np.clip((y - 8.5) / 4, 0, 1)
    hair = smax(hair, (y - line) * 0.7, 0.9)
    d = np.minimum(d, hair)
    return smin(d, cap(m, (0, 42, -1), (0, 60, -1), 7.6, 8.6), 3)


def torso(p):
    x, y, z = p; m = (np.abs(x), y, z)
    d = ell(m, (0, 84, -1), (29, 35, 16.5))
    d = smin(d, ell(m, (0, 118, 0), (23.5, 26, 14)), 10)
    d = smin(d, cap(m, (5, 53, -3), (31, 63.5, -2), 5, 7.5), 7)          # trapezius
    d = smin(d, ell(m, (13.5, 77, 9.8), (15.5, 11, 7)), 4.5)          # chest
    d = smax(d, -cap(m, (0, 66, 19.8), (0, 122, 17.6), 1.5), 3)          # breastbone, midline
    for yy, rx in ((97, 7.2), (108, 7.4), (119, 7.2)):
        d = smin(d, ell(m, (6.6, yy, 9.2), (rx, 6.2, 5.3)), 3.4)
    d = smin(d, cap(m, (3, 60, 9), (27, 61.5, 5), 1.6, 1.3), 2.5)        # collar bone
    d = smin(d, ell(m, (24, 90, 1), (6.5, 17, 9)), 9)
    return d


def hips(p):
    m = (np.abs(p[0]), p[1], p[2])
    return ell(m, (0, 140, 0), (27.5, 22, 15.5))


def kilt(p):
    x, y, z = p
    t = np.clip((y - 134) / 52, 0, 1.15)
    rx, rz = 26.5 + 6.5 * t, 16 + 4 * t
    q = np.sqrt((x / rx) ** 2 + (z / rz) ** 2)
    ang = np.arctan2(x / rx, z / rz)
    pleat = 0.75 * np.abs(np.sin(ang * 11)) * np.clip((y - 137) / 8, 0, 1)
    d = (q - 1) * rz * 0.9 - pleat
    hem = 186 - 0.006 * x * x
    d = smax(d, np.maximum(134 - y, y - hem), 0.8)
    belt = smax((q - 1) * rz * 0.9 - 1.9, np.abs(y - 136) - 4.2, 1.2)
    belt = belt + groove(y, 133.6, 0.5, 0.5) + groove(y, 138.4, 0.5, 0.5)
    band = smax((q - 1) * rz * 0.9 - 1.3, np.abs(y - (hem - 2.6)) - 2.0, 0.7)
    return np.minimum(np.minimum(d, belt), band)


def arms(p):
    x, y, z = p; m = (np.abs(x), y, z)
    d = ell(m, (38, 69, -1), (9.6, 12, 10.5))
    d = smin(d, cap(m, (40.5, 74, -2), (43.2, 104, -2), 7.4, 6.2), 5)
    d = smin(d, ell(m, (41.6, 88, 2), (6.2, 13, 6.4)), 3.5)              # biceps
    d = smin(d, cap(m, (43.6, 108, -1), (43.4, 146, 4), 6.6, 4.5), 3.5)
    d = smin(d, ell(m, (45, 116, 0.5), (6, 13, 6.2)), 3.5)
    d = smin(d, ell(m, (43, 155, 5.2), (6.4, 8, 7)), 3)              # fist
    for i, yy in enumerate((150.6, 154.3, 157.9, 161.2)):
        d = smin(d, cap(m, (39.4, yy, 10.2), (47.0, yy - 0.5, 9.6), 2.0, 1.8), 0.7)
    d = smin(d, cap(m, (38.2, 149, 8), (39.4, 157.5, 12), 2.0, 1.8), 0.7)
    return d


def legs(p):
    x, y, z = p; m = (np.abs(x), y, z)
    d = cap(m, (15.5, 160, 0), (15.2, 208, 1), 14.2, 9.6)
    d = smin(d, ell(m, (15.2, 212.5, 5.2), (6.4, 7.2, 6.4)), 3)          # knee
    d = smin(d, ell(m, (11.2, 201, 5), (5, 9, 6)), 4)
    d = smin(d, ell(m, (19.6, 199, 4.6), (4.8, 10, 6)), 4)
    d = smin(d, cap(m, (15.2, 216, 0), (15.2, 270, 0), 8.6, 5.0), 4)
    d = smin(d, ell(m, (18.4, 233, -2), (7.0, 17, 8.5)), 4)              # calf
    d = smin(d, ell(m, (11.0, 236, -2), (6.2, 17, 8)), 4)
    d = smin(d, cap(m, (15, 220, 7.8), (15, 266, 4.4), 1.9, 1.3), 3.5)   # shin
    d = smin(d, ell(m, (20.2, 270, 0), (2.3, 3, 3)), 2)
    d = smin(d, ell(m, (10.2, 268.4, 0), (2.3, 3, 3)), 2)
    return d + groove(y, 205.5, 0.7, 0.7)

TOES = [(8.6, 295.2, 21, 3.4), (14.6, 296.6, 21, 2.6), (19.5, 295.8, 20, 2.45), (24.0, 294.2, 18.6, 2.3), (28.0, 291.8, 16.6, 2.15)]


def feet(p):
    x, y, z = p; m = (np.abs(x), y, z)
    d = cap(m, (15.2, 268, 0), (15.4, 275, 3), 5.4, 6.6)
    d = smin(d, cap(m, (15.0, 275, 4), (12.4, 288, 14), 6.6, 5.7), 4)
    d = smin(d, cap(m, (16.4, 276, 3), (22.2, 287, 12), 6.0, 5.4), 4)
    for tx, ty, tz, r in TOES:
        d = smin(d, cap(m, (tx * 0.9 + 1.4, ty - 8, tz - 7), (tx, ty, tz), r * 1.05, r), 1.1)
        d = smax(d, -ell(m, (tx, ty - 0.7, tz + r + 0.25), (r * 0.62, r * 0.6, 0.75)), 0.25)  # nail
    return d

PARTS = [head, torso, hips, kilt, arms, legs, feet]
RNG = np.random.default_rng(2)
SEEDS = np.stack([RNG.uniform(3, 31, 26), RNG.uniform(270, 299, 26)])
CLAY = RNG.permutation(26) % 2 == 0


def mix(p):
    """Voronoi cells on the feet, so iron and clay meet in pieces that never blend (Daniel 2:43)."""
    x, y = p[0], p[1]
    sx = np.where(x < 0, -x * 1.0 + 1.7, x)
    d = np.sqrt((sx[None] - SEEDS[0][:, None]) ** 2 + ((y[None] - SEEDS[1][:, None]) * 1.0) ** 2)
    o = np.argsort(d, axis=0)
    d1, d2 = np.take_along_axis(d, o[:2], 0)
    return CLAY[o[0]] ^ (x < 0), d2 - d1


def scene(p):
    hd, to, hi, ki, ar, le, fe = (f(p) for f in PARTS)
    up = np.clip((104 - p[1]) / 22, 0, 1)
    body = smin(to, hi, 6) + groove(p[1], 122.5, 0.6, 0.6)
    joined = smin(body, ar, 7)
    body = body + (joined - body) * up
    le = np.where(p[1] < 270, le, le + (p[1] - 270) * 0.5)
    lf = np.minimum(le, fe + np.maximum(269 - p[1], 0) * 0.6) + groove(p[1], 270, 0.5, 0.6)
    return hd, body, ki, ar, lf


def sdf(p): return np.minimum.reduce(scene(p))


def light():
    """Tone and metal for every sample: (tone, material, xs, ys), material -1 where there is no figure."""
    xs = np.arange(-59, 59, 1 / PX, dtype=F); ys = np.arange(4, 303, 1 / PX, dtype=F)
    X, Y = np.meshgrid(xs, ys); shape = X.shape
    X, Y = X.ravel(), Y.ravel(); Z = np.full_like(X, 34)
    live = np.arange(X.size); hit = np.zeros(X.size, bool)
    for _ in range(70):
        d = sdf((X[live], Y[live], Z[live]))
        done = d < 0.02
        hit[live[done]] = True
        Z[live] -= np.where(done, 0, d * 0.8)
        live = live[~done & (Z[live] > -24)]
        if not live.size: break
    P = np.flatnonzero(hit); p = np.stack([X[P], Y[P], Z[P]])
    e = 0.12
    n = np.stack([sdf((p[0] + e * (i == 0), p[1] + e * (i == 1), p[2] + e * (i == 2))) - sdf((p[0] - e * (i == 0), p[1] - e * (i == 1), p[2] - e * (i == 2))) for i in range(3)])
    n /= np.linalg.norm(n, axis=0) + 1e-9
    L = np.array([-0.46, -0.62, 0.64], F); L /= np.linalg.norm(L)
    ao = np.ones(P.size, F)
    for h, w in ((1.2, .5), (3, .34), (6.5, .22)):
        ao -= w * np.clip(h - sdf(p + n * h), 0, h) / h
    sh = np.ones(P.size, F); t = np.full(P.size, 1.2, F)
    for _ in range(22):
        d = sdf(p + n * 0.4 + L[:, None] * t)
        sh = np.minimum(sh, np.clip(9 * d / t, 0, 1)); t += np.clip(d, 0.8, 5)
    # material: 0 gold 1 silver 2 bronze 3 iron 4 clay
    parts = np.stack(scene(p)); who = parts.argmin(0)
    mat = np.select([who == 0, who == 3, who == 2], [0, 1, 2], -1)
    mat = np.where(who == 1, np.where(p[1] < 122.5, 1, 2), mat)
    clay, crack = mix(p)
    mat = np.where(who == 4, np.where(p[1] < 205.5, 2, np.where((p[1] > 272) & clay, 4, 3)), mat)
    diff = np.clip((n * L[:, None]).sum(0), 0, 1)
    r = np.stack([2 * n[2] * n[0], 2 * n[2] * n[1], 2 * n[2] ** 2 - 1])   # what the metal mirrors
    env = 0.5 - 0.5 * np.tanh(3.2 * (r[1] + 0.12 + 0.25 * r[0]))          # bright sky over a dark ground
    env += 0.35 * np.exp(-((r[1] - 0.75) / 0.22) ** 2)                    # light thrown back off the ground
    H = L + np.array([0, 0, 1], F); H /= np.linalg.norm(H)
    s = np.clip((n * H[:, None]).sum(0), 0, 1)
    rim = np.clip(n[0], 0, 1) ** 3 * (1 - n[2]) * 0.5
    metal = 0.10 + 0.40 * diff * (0.35 + 0.65 * sh) + 0.27 * env + 0.34 * s ** 26 * (0.3 + 0.7 * sh) + rim
    dull = 0.22 + 0.62 * diff * (0.45 + 0.55 * sh)
    tone = np.where(mat == 4, dull, metal) * np.clip(0.22 + 0.78 * ao, 0, 1.05)
    tone = np.where((who == 4) & (p[1] > 272), tone * np.clip(0.35 + crack / 0.9, 0.35, 1), tone)
    T = np.zeros(X.size, F); T[P] = np.clip(tone, 0, 1.2); M = np.full(X.size, -1); M[P] = mat
    return T.reshape(shape), M.reshape(shape), xs + 60, ys


RAMP = {0: ['#4a2c05','#8a5a0c','#c98f1b','#ecc04a','#fbe596','#fffbe2'],
        1: ['#2f363d','#626c76','#98a2ab','#c6cdd3','#e9edf0','#ffffff'],
        2: ['#2e1608','#64331a','#9c5a2c','#c98546','#ebb679','#ffeccb'],
        3: ['#101316','#2b3035','#4b525a','#737c85','#a8b1b9','#e3e8ec'],
        4: ['#4a332a','#7f5b4a','#a57c66','#c19c86','#d8bba8','#ead6c8']}
LEV = 12


def col(ramp, t):
    t = min(max(t, 0), 1) * (len(ramp) - 1); i = min(int(t), len(ramp) - 2); f = t - i
    a, b = ([int(c[k:k+2], 16) for k in (1, 3, 5)] for c in ramp[i:i+2])
    return '#' + ''.join(f'{round(u + (v - u) * f):02x}' for u, v in zip(a, b))


def blur(a, n=1):
    for _ in range(n):
        a = np.pad(a, 1, 'edge')
        a = (a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] + 4 * a[1:-1, 1:-1]) / 8
    return a


def region(field, xs, ys, level):
    lines = contour_generator(xs, ys, field).lines(level)
    polys = [Polygon(l) for l in lines if len(l) > 3 and np.allclose(l[0], l[-1])]
    polys = sorted((q.buffer(0) for q in polys), key=lambda q: -q.area)
    acc = Polygon()
    for q in polys: acc = acc.symmetric_difference(q)
    return acc


def d(g, tol, least):
    out = []
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.geom_type != 'Polygon' or q.area < least: continue
        q = q.simplify(tol)
        for ring in [q.exterior, *[r for r in q.interiors if Polygon(r).area > least]]:
            pts = [(round(x * 10), round(y * 10)) for x, y in ring.coords[:-1]]
            s = f'M{pts[0][0]} {pts[0][1]}l'; prev = pts[0]; seg = []
            for a in pts[1:]:
                dx, dy = a[0] - prev[0], a[1] - prev[1]; prev = a
                if dx or dy: seg.append(f'{dx}{"" if dy < 0 else " "}{dy}')
            s += seg[0] if seg else ''
            for v in seg[1:]: s += ('' if v[0] == '-' else ' ') + v
            out.append(s + 'z')
    return ''.join(out)


def main():
    T, M, xs, ys = light()
    out = []
    solid = region(blur((M >= 0).astype(float), 8), xs, ys, 0.5)
    out.append(f'<path d="{d(solid.buffer(0.35), 0.05, 0.3)}" fill="#1d1712"/>')
    for m in range(5):
        mask = M == m
        clip = region(blur(mask.astype(float), 4), xs, ys, 0.42).intersection(solid)
        # carry the tone past the edge of its own metal, so bands run to the seam
        full = np.where(mask, T, 0.0); have = mask.copy()
        for _ in range(8):
            fs = blur(np.where(have, full, 0)); ws = blur(have.astype(float))
            grow = ~have & (ws > 0); full = np.where(grow, fs / np.maximum(ws, 1e-6), full); have |= grow
        full = blur(full, 2)
        vals = T[mask]; lo, hi = np.quantile(vals, [0.02, 0.985])
        ramp = RAMP[m]
        out.append(f'<path d="{d(clip, 0.05, 0.15)}" fill="{col(ramp, 0.06)}"/>')
        for i in range(1, LEV):
            g = region(np.where(have, full, -1.0), xs, ys, lo + (hi - lo) * i / LEV)
            g = g.intersection(clip)
            p = d(g, 0.07, 0.35)
            if p: out.append(f'<path d="{p}" fill="{col(ramp, 0.06 + 0.94 * i / (LEV - 1))}"/>')
    body = '<g transform="scale(.1)" fill-rule="evenodd">' + ''.join(out) + '</g>'
    OUT.write_text(body + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: {len(body) // 1024} KB")


if __name__ == "__main__":
    main()
