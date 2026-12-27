"""Pictures for the step-by-step last days (docs/content/timeline.md, #last-days).

The same plates and the same rules as week70_art.py: 240 x 180, one function to a scene, nothing drawn
that the text does not give, no faces, and light in place of a form for the One on the throne. An event
finds its plate by id, or by the `picture` field in docs/data/chronology.json when the two differ.
`bema_seat` is named apart from the `bema` event because the week's printed sheet draws any plate that
carries an event's id, and the Bema's bar runs the full width of that sheet with no room above it.

Run through build_chart_sprites.py.
"""

import math

from . import comic
from .week70_art import BLOOD, GOLD, GOLD_DK, _seven_heads, _sky, angel


def _glow(gid, cx, cy, r, colour="#fffbe6", strength=0.95):
    return (f'<defs><radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}"><stop offset="0" stop-color="{colour}" stop-opacity="{strength}"/>'
            f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/></radialGradient></defs><rect width="240" height="180" fill="url(#{gid})"/>')


def _people(entries):
    """entries: (role, x, y, scale, face, keyword arguments), drawn far to near."""
    out = []
    for k, (role, x, y, s, face, kw) in enumerate(sorted(entries, key=lambda e: e[2])):
        body, _ = comic.figure(role, x, y, s, face, **{"tone": k, **kw})
        out.append(body)
    return "".join(out)


def _walled_city(x, y, s, stone="#d9c49a", edge="#7d6a45", lit="#fff3c4"):
    """A small walled city on its hill: a gate, towers and a few roofs. (x, y) is the middle of its foot."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})" stroke="{edge}" stroke-width="1.2">']
    for bx, bw, bh in ((-34, 18, 40), (-14, 20, 50), (8, 16, 44), (24, 18, 38)):
        out.append(f'<rect x="{bx}" y="{-bh}" width="{bw}" height="{bh}" fill="{stone}"/><rect x="{bx + bw / 2 - 2}" y="{-bh + 7}" width="4" height="7" fill="{lit}" stroke="none"/>')
    out.append(f'<path d="M-52 0 V-26 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h6 v4 h6 v-4 h8 V0 Z" fill="{stone}"/>')
    out.append(f'<path d="M-9 0 V-13 A9 9 0 0 1 9 -13 V0 Z" fill="{lit}"/></g>')
    return "".join(out)


def bride_returns():
    """Revelation 19:14: the armies of heaven, in fine linen, white and pure, following Him on white horses out of the opened heaven.
    He leads, in the robe dipped in blood (19:13), so the picture follows Him from among the riders."""
    import build_tribulation_graphics as plate

    out = _sky("ld-ride-sky", "#24407f", "#b9d2ef")
    out.append(_glow("ld-ride-open", 0.12, 0.1, 0.62, "#fff3c4", 1))
    for k in range(13):
        a = math.radians(-14 + k * 9)
        out.append(f'<path d="M20 14 L{20 + 260 * math.cos(a):.1f} {14 + 260 * math.sin(a):.1f}" stroke="#fff" stroke-width="3" opacity="0.16"/>')
    out.append('<path d="M0 172 Q60 160 124 167 T240 158 V180 H0 Z" fill="#6f7a54"/>')
    # The host behind, small and pale as it comes out of the light.
    for x, y, sc in ((2, 14, 0.13), (30, 10, 0.12), (56, 20, 0.14), (8, 32, 0.17), (42, 36, 0.18), (78, 34, 0.17), (104, 26, 0.14)):
        body, _ = plate.rider(x + plate.SEAT[0] * sc, y + plate.SEAT[1] * sc, "#fffaf0", s=sc * 1.1, arm=(30,))
        out.append(f'<g opacity="0.8">{plate.horse(x, y, "#f7f2e4", "#a89f8c", sc)}{body}</g>')

    def ride(x, y, sc, linen):
        horse = plate.horse(x, y, "#fbf8ee", "#8a8070", sc)
        rx, ry, s = x + plate.SEAT[0] * sc, y + plate.SEAT[1] * sc, sc * 1.12
        # The same rider a little larger in a darker linen first, so white stands clear of white.
        edge, _ = plate.rider(rx, ry, "#8d8068", s=s * 1.07, arm=(24,))
        body, _ = plate.rider(rx, ry, linen, s=s, arm=(24,))
        head = f'<circle cx="{rx + 8 * s:.1f}" cy="{ry - 50 * s:.1f}" r="{8.5 * s:.1f}" fill="#b98a62" stroke="#6d4a30" stroke-width="0.7"/>'
        hood = f'<path d="M{rx + 13 * s:.1f} {ry - 59 * s:.1f} C{rx - 2 * s:.1f} {ry - 66 * s:.1f} {rx - 8 * s:.1f} {ry - 50 * s:.1f} {rx - 4 * s:.1f} {ry - 36 * s:.1f} L{rx + 5 * s:.1f} {ry - 40 * s:.1f} C{rx + 2 * s:.1f} {ry - 50 * s:.1f} {rx + 6 * s:.1f} {ry - 57 * s:.1f} {rx + 13 * s:.1f} {ry - 59 * s:.1f} Z" fill="{linen}" stroke="#8d8068" stroke-width="0.6"/>'
        return horse + edge + body + head + hood

    # He goes before them: His robe is the one garment that is not white.
    sc = 0.4
    x, y = 164, 62
    rx, ry = x + plate.SEAT[0] * sc, y + plate.SEAT[1] * sc
    lord, _ = plate.rider(rx, ry, "#7a1a1a", s=sc * 1.15, arm=(40,))
    out.append(f'<circle cx="{rx + 4:.1f}" cy="{ry - 14:.1f}" r="34" fill="#fff6d6" opacity="0.55"/>')
    out.append(plate.horse(x, y, "#ffffff", "#8a8070", sc) + lord)
    for k in range(4):
        out.append(f'<ellipse cx="{rx + 3.7:.1f}" cy="{ry - 27.6 - k * 1.7:.1f}" rx="{4 - k * 0.2:.1f}" ry="1.1" fill="none" stroke="{GOLD}" stroke-width="1"/>')
    for x, y, sc, linen in ((88, 62, 0.36, "#fffdf6"), (20, 62, 0.4, "#fffaf0"), (98, 104, 0.5, "#fffdf6"), (6, 106, 0.56, "#fffdf6")):
        out.append(ride(x, y, sc, linen))
    return "".join(out)


def satan_bound():
    """Revelation 20:1-3: an angel from heaven with the key of the bottomless pit and a great chain; the dragon bound in the pit."""
    out = _sky("ld-bound-sky", "#8fa3c0", "#f2dcb0")
    out.append('<path d="M0 84 Q60 74 120 82 T240 78 V180 H0 Z" fill="#a08a62"/>')
    # The pit, dark to its foot, and the dragon in it.
    out.append('<ellipse cx="146" cy="96" rx="78" ry="15" fill="#6d5a3c"/><path d="M72 96 L84 180 H208 L220 96 Z" fill="#17111a"/><ellipse cx="146" cy="96" rx="74" ry="12" fill="#241a26"/>')
    out.append(f'<path d="M104 176 C96 154 128 146 150 154 C178 162 196 156 192 172" stroke="{BLOOD}" stroke-width="15" fill="none" stroke-linecap="round"/>')
    out.append(_seven_heads(150, 158, 0.86, BLOOD, "#2a0c0c", False, rise=2))
    # The chain, from the angel's hand down round him.
    for k in range(11):
        t = k / 10
        cx, cy = 76 + 32 * t, 68 + 92 * t
        out.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="5.4" ry="3" transform="rotate({44 if k % 2 else -8} {cx:.1f} {cy:.1f})" fill="none" stroke="#d9d9e0" stroke-width="2.1"/>')
    for k in range(13):
        out.append(f'<ellipse cx="{102 + k * 7.6:.1f}" cy="{160 + 4 * math.sin(k):.1f}" rx="4.8" ry="2.7" fill="none" stroke="#d9d9e0" stroke-width="2"/>')
    out.append(angel(46, 116, 0.86, 1, pose="point"))
    # The key (20:1).
    out.append(f'<g transform="translate(20 72) rotate(14)" fill="none" stroke="{GOLD_DK}" stroke-width="4.4"><circle cx="0" cy="0" r="5"/><path d="M0 5 V24 M0 17 h7 M0 23 h7"/></g>'
               f'<g transform="translate(20 72) rotate(14)" fill="none" stroke="{GOLD}" stroke-width="2.4"><circle cx="0" cy="0" r="5"/><path d="M0 5 V24 M0 17 h7 M0 23 h7"/></g>')
    return "".join(out)


def satan_released():
    """Revelation 20:7-9: a multitude like the sand of the sea round the camp of the saints and the beloved city, and fire from heaven."""
    out = _sky("ld-gog-sky", "#2c2130", "#d98a4a")
    out.append('<path d="M0 118 Q64 92 120 84 Q176 92 240 118 V180 H0 Z" fill="#8a744c"/>')
    out.append(_walled_city(120, 92, 0.62))
    for x in (74, 90, 152, 168):
        out.append(f'<path d="M{x - 9} 104 L{x} 90 L{x + 9} 104 Z" fill="#f1e6cc" stroke="#7d6a45" stroke-width="1"/>')
    # Fire, falling on those who surround it.
    for x, w in ((18, 8), (48, 7), (194, 7), (224, 8)):
        out.append(f'<path d="M{x - w} 0 C{x + 4} 30 {x - 9} 62 {x} 130 C{x + 12} 66 {x + 3} 34 {x + w} 0 Z" fill="#f59a3a" opacity="0.92"/>'
                   f'<path d="M{x - w / 2.5:.1f} 0 C{x + 2} 34 {x - 4} 66 {x} 122 C{x + 6} 66 {x + 2} 34 {x + w / 2.5:.1f} 0 Z" fill="#ffe9a0"/>')
    # The multitude, past counting.
    for row, y in enumerate((126, 140, 156, 174)):
        for k in range(26 - row * 3):
            x = 4 + k * 240 / (25 - row * 3) + (row % 2) * 4
            r = 2.3 + row * 0.75
            out.append(f'<path d="M{x - r * 1.5:.1f} {y + r * 4:.1f} Q{x:.1f} {y - r:.1f} {x + r * 1.5:.1f} {y + r * 4:.1f} Z" fill="{("#3a2c2e", "#4a352c", "#2c2430")[(k + row) % 3]}"/>'
                       f'<circle cx="{x:.1f}" cy="{y - r:.1f}" r="{r:.1f}" fill="#241a1c"/>')
    return "".join(out)


def kingdom_temple():
    """Ezekiel 40:2; 43:1-5; 47:1: a house on a very high mountain, the glory of the LORD coming in by the east gate, water from under the threshold."""
    out = _sky("ld-temple-sky", "#8fb0d6", "#fbe6b0")
    out.append(_glow("ld-temple-glory", 0.94, 0.3, 0.6))
    out.append('<path d="M0 180 L52 104 Q84 88 170 92 L240 150 V180 Z" fill="#93a468"/><path d="M0 180 L52 104 Q70 94 96 92 L60 180 Z" fill="#7b8c55"/>')
    # The outer wall, the gate toward the east, and the house.
    out.append('<path d="M54 106 V78 H176 V106 Z" fill="#e9dcb8" stroke="#8a7650" stroke-width="1.4"/><path d="M56 78 h120" stroke="#8a7650" stroke-width="3" stroke-dasharray="6 4"/>')
    out.append('<path d="M82 80 V40 H128 V80 Z" fill="#f6ecd0" stroke="#8a7650" stroke-width="1.4"/><path d="M78 40 H132 L128 33 H82 Z" fill="#e0b24a" stroke="#9c7a2e" stroke-width="1.2"/>'
               '<rect x="116" y="54" width="10" height="26" fill="#fff6cf" stroke="#9c7a2e" stroke-width="1.2"/><path d="M90 50 V72 M98 50 V72 M106 50 V72" stroke="#c9b78c" stroke-width="2"/>')
    out.append('<path d="M156 106 V70 H180 V106 Z" fill="#f0e3bf" stroke="#8a7650" stroke-width="1.4"/><path d="M162 106 V88 A6 6 0 0 1 174 88 V106 Z" fill="#fffbe6" stroke="#9c7a2e" stroke-width="1"/>')
    # The glory from the east, "and the earth shone with his glory" (43:2).
    for k in range(9):
        a = math.radians(152 + k * 7)
        out.append(f'<path d="M238 40 L{238 + 130 * math.cos(a):.1f} {40 + 130 * math.sin(a):.1f}" stroke="#fffbe6" stroke-width="5" opacity="0.34"/>')
    # The river, going down toward the east and growing as it goes (47:1-5).
    out.append('<path d="M121 80 C128 96 150 104 164 112 C186 124 178 138 200 150 C214 158 226 166 236 180 H176 C176 160 164 150 158 138 C152 124 134 112 118 80 Z" fill="#5d9fc9" stroke="#3b7ba4" stroke-width="1"/>'
               '<path d="M132 98 C150 112 166 122 172 138 C178 154 194 160 204 178" stroke="#e8f6fb" stroke-width="1.6" fill="none" opacity="0.8"/>')
    for x, y, s in ((206, 142, 0.9), (226, 154, 1.0), (146, 146, 0.9), (156, 166, 1.1)):
        out.append(f'<path d="M{x} {y} v{-12 * s:.1f}" stroke="#5b4632" stroke-width="2.4"/><circle cx="{x}" cy="{y - 17 * s:.1f}" r="{8 * s:.1f}" fill="#5c8a4a" stroke="#3d6233" stroke-width="1"/>')
    return "".join(out)


def _booth(x, y, s=1.0):
    """A booth of leafy branches (Leviticus 23:40-42)."""
    out = [f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.3f})"><path d="M-22 0 V-32 M22 0 V-32 M-22 -32 H22" stroke="#5b4632" stroke-width="3" fill="none"/><path d="M-20 0 V-30 H20 V0 Z" fill="#4a3a26" opacity="0.35"/>']
    for k in range(11):
        bx = -27 + k * 5.4
        out.append(f'<path d="M{bx:.1f} -30 q-6 -10 2 -16 q8 6 3 16 Z" fill="{("#5c8a4a", "#7aa35c", "#4c7540")[k % 3]}" stroke="#34552c" stroke-width="0.7"/>')
    out.append("</g>")
    return "".join(out)


def nations_booths():
    """Zechariah 14:16; Isaiah 2:3: people from the nations going up to Jerusalem with palm branches, booths beside the road."""
    out = list(comic.SCENES["hills"](240, 180, "day", "ld-booths-sky"))
    out.append(_glow("ld-booths-glow", 0.72, 0.28, 0.42))
    out.append('<path d="M104 128 Q150 62 176 60 Q206 62 240 116 V180 H84 Z" fill="#a9b073"/><path d="M96 180 C130 150 118 128 150 112 C172 100 166 84 176 68" stroke="#e8d9ae" stroke-width="13" fill="none" stroke-linecap="round"/>')
    out.append(_walled_city(178, 66, 0.72))
    out.append(_booth(222, 130, 0.72) + _booth(38, 146, 1.0) + _booth(206, 168, 0.95))
    out.append(_people([
        ("man", 168, 96, 0.3, 1, dict(stance="walk", pose="raise", holds="palm")),
        ("woman", 154, 108, 0.34, 1, dict(stance="walk")),
        ("man", 140, 122, 0.42, 1, dict(stance="walk", pose="raise", holds="palm")),
        ("woman", 116, 142, 0.52, 1, dict(stance="walk", pose="raise", holds="palm")),
        ("child", 132, 146, 0.44, 1, dict(stance="walk")),
        ("man", 88, 168, 0.66, 1, dict(stance="walk", pose="raise", holds="palm")),
        ("woman", 118, 172, 0.66, 1, dict(stance="walk")),
    ]))
    return "".join(out)


def marriage_supper():
    """Isaiah 25:6; Matthew 26:29: a table for all peoples, wine and rich food, and the King with the cup He promised to drink new."""
    out = list(comic.SCENES["hills"](240, 180, "dawn", "ld-supper-sky"))
    out.append(_glow("ld-supper-glow", 0.5, 0.4, 0.6))
    out.append(_people([("jesus", 120, 118, 0.84, 1, dict(pose="raise", holds="supper_cup", tone=0))]))
    out.append(_people([(("man", "woman")[k % 2], x, 124, 0.56, 1 if x < 120 else -1, dict(stance="sit", pose=("praise", "open", "heart")[k % 3], tone=k))
                        for k, x in enumerate((18, 44, 70, 170, 196, 222))]))
    out.append('<path d="M8 120 L232 120 L240 136 L0 136 Z" fill="#fffdf7" stroke="#cdbf9e" stroke-width="1.2"/><rect x="0" y="136" width="240" height="16" fill="#f4ecd6" stroke="#cdbf9e" stroke-width="1"/>')
    for x in range(20, 230, 25):
        out.append(f'<path d="M{x - 4} 121 h8 l-1.5 9 h-5 Z" fill="{GOLD}" stroke="{GOLD_DK}" stroke-width="0.8"/><ellipse cx="{x + 13}" cy="128" rx="7" ry="3.2" fill="#c98f4a" stroke="#7a5426" stroke-width="0.8"/>'
                   f'<circle cx="{x + 11}" cy="124.5" r="2" fill="#6b2d5b"/><circle cx="{x + 14.5}" cy="124.5" r="2" fill="#6b2d5b"/>')
    out.append(_people([(("woman", "man")[k % 2], x, 178, 0.56, 1 if x < 120 else -1, dict(stance="sit", pose="fold", tone=k + 1)) for k, x in enumerate((48, 96, 146, 194))]))
    return "".join(out)


def new_jerusalem():
    """Revelation 21:10-21: the holy city coming down out of heaven, radiant as jasper, its wall on twelve foundations of twelve stones, gates of pearl; John on a high mountain."""
    out = _sky("ld-city-sky", "#5f86c4", "#fdeec2")
    out.append(_glow("ld-city-glow", 0.6, 0.34, 0.66))
    for k in range(18):
        a = math.radians(k * 20 + 6)
        out.append(f'<path d="M146 62 L{146 + 190 * math.cos(a):.1f} {62 + 190 * math.sin(a):.1f}" stroke="#fff" stroke-width="4" opacity="0.2"/>')
    # "The city lies foursquare" (21:16): a cube, seen from a corner.
    out.append('<path d="M82 40 L146 58 V120 L82 100 Z" fill="#cfeadf" stroke="#5f9a86" stroke-width="1.4"/><path d="M146 58 L210 40 V100 L146 120 Z" fill="#e9f7ee" stroke="#5f9a86" stroke-width="1.4"/>'
               '<path d="M82 40 L146 24 L210 40 L146 58 Z" fill="#fffdf0" stroke="#5f9a86" stroke-width="1.4"/>')
    # Twelve foundations, each its own stone (21:19-20).
    stones = ("#4f9a6f", "#2f5fae", "#a9c4d8", "#2e8b57", "#a5482f", "#b02a30", "#e0c24a", "#7fc4b8", "#e6a93a", "#8fae3e", "#6a4fae", "#8a4aa8")
    for k, colour in enumerate(stones):
        y = 1.35 * k
        out.append(f'<path d="M82 {100 + y:.2f} L146 {120 + y:.2f} L210 {100 + y:.2f}" stroke="{colour}" stroke-width="1.7" fill="none"/>')
    # Three gates to a side, each a single pearl (21:13, 21).
    for k in range(3):
        for x, slope in ((94 + k * 20, 1), (158 + k * 20, -1)):
            y = 100 + (x - 82) * 20 / 64 if slope == 1 else 120 - (x - 146) * 20 / 64
            out.append(f'<path d="M{x - 4} {y - 1 - slope:.1f} v-13 a4 4 0 0 1 8 0 v{13 + 2 * slope * 1.2:.1f} Z" fill="#fff" stroke="#b9a7b8" stroke-width="1"/>')
    for x, y, s in ((62, 148, 0.5), (232, 146, 0.5), (146, 164, 0.5)):
        out.append(comic.PROPS["cloud"](x, y, s))
    out.append('<path d="M0 180 V132 Q22 116 40 124 Q62 138 78 180 Z" fill="#7d7a5c"/><path d="M0 180 V166 Q120 150 240 168 V180 Z" fill="#8fae62"/>')
    out.append(_people([("john", 30, 126, 0.5, 1, dict(pose="look_up", tone=0))]))
    return "".join(out)


def eighth_day():
    """Leviticus 23:36, 39; Revelation 22:5: seven days counted, and an eighth that opens on light with no night in it."""
    out = _sky("ld-eighth-sky", "#26305a", "#6d6a92")
    out.append('<defs><linearGradient id="ld-eighth-open" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff6cf"/><stop offset="1" stop-color="#ffe08a"/></linearGradient></defs>')
    out.append('<path d="M150 0 H240 V180 H150 Z" fill="url(#ld-eighth-open)"/>')
    for k in range(9):
        a = math.radians(-64 + k * 16)
        out.append(f'<path d="M240 92 L{240 - 116 * math.cos(a):.1f} {92 + 116 * math.sin(a):.1f}" stroke="#fff" stroke-width="7" opacity="0.4"/>')
    # Seven days as seven arches, evening and morning, each opening nearer the light.
    for k in range(7):
        x, h = 6 + k * 20.4, 46 + k * 7
        out.append(f'<path d="M{x:.1f} 146 V{146 - h + 8} a8.4 8.4 0 0 1 16.8 0 V146 Z" fill="{GOLD}" fill-opacity="{0.12 + k * 0.11:.2f}" stroke="#f3e3b0" stroke-width="1.6"/>')
    out.append(f'<path d="M154 146 V46 a26 26 0 0 1 52 0 V146" fill="#fffdf2" stroke="{GOLD_DK}" stroke-width="2.4"/>')
    out.append('<path d="M0 146 H240 V180 H0 Z" fill="#5b7a4c"/><path d="M150 146 H240 V180 H128 Z" fill="#9cc06a"/>')
    out.append(_people([("robed", 164, 162, 0.56, 1, dict(stance="walk", pose="praise")), ("robed", 184, 158, 0.52, 1, dict(stance="walk")), ("robed", 142, 170, 0.6, 1, dict(stance="walk", pose="raise", holds="palm")), ("robed", 112, 174, 0.6, 1, dict(stance="walk"))]))
    return "".join(out)


ART = {
    "bride_returns": ("riders in white linen on white horses coming down out of the opened heaven, following the Lord, who rides ahead in a robe dipped in blood (Revelation 19:13-14)", bride_returns),
    "satan_bound": ("an angel holding a key and a great chain, and the seven-headed dragon chained in a dark pit (Revelation 20:1-3)", satan_bound),
    "satan_released": ("a multitude like sand surrounding tents and a walled city on a hill, with fire falling from heaven on them (Revelation 20:8-9)", satan_released),
    "kingdom_temple": ("a temple on a high mountain with light coming from the east toward its gate and a river flowing out from its threshold, trees on the banks (Ezekiel 40:2; 43:1-5; 47:1-7)", kingdom_temple),
    "nations_booths": ("people of the nations going up a road to Jerusalem carrying palm branches, with booths of leafy branches beside the way (Zechariah 14:16)", nations_booths),
    "marriage_supper": ("a long table on a hillside spread with golden cups, bread and grapes, people of the nations seated round it, and Jesus standing with a cup raised (Isaiah 25:6; Matthew 26:29)", marriage_supper),
    "new_jerusalem": ("a shining foursquare city with pearl gates and twelve coloured foundations coming down out of heaven, and John watching from a high mountain (Revelation 21:10-21)", new_jerusalem),
    "eighth_day": ("seven arches under a night sky, each brighter than the last, and an eighth standing open on light with people in white walking in (Leviticus 23:36; Revelation 22:5)", eighth_day),
}
