"""Draw the plates for the Olivet Discourse and the studies that read it, in the Larkin hand.

    python3 utils/build_olivet_graphics.py                  # all of them
    python3 utils/build_olivet_graphics.py four-watches     # one

These replaced the studies' mermaid flowcharts. Each follows the study it sits in; if the study
changes its reading, change the plate here and re-run from the repo root.

- three-questions.svg (olivet-discourse.md): Matthew 24:3's three questions, asked on the Mount of
  Olives across from the temple, and the three answers they get.
- watch-out.svg (olivet-discourse.md): Mark's βλέπετε spine, from "Do you see?" to "Stay awake".
- four-watches.svg (olivet-discourse.md): Mark 13:35's four watches of the night beside Mark 14-15,
  where the narrative walks through them in order. Gethsemane is dashed: Mark gives it no hour.
- thief-traced.svg (heaven-and-earth-will-pass-away.md): Jesus' thief saying and its four echoes.
- psalter-and-peter.svg (a-thousand-years-in-your-sight.md): Psalm 89 to 90, and 2 Peter 3:4 to 3:8.
- near-and-far.svg (immediately-after.md): the near answer (AD 70), the unseen valley, the far
  answer (Daniel's seventieth week) and what comes "immediately after".
- cross-to-new-creation.svg (immediately-after.md): the whole sequence on one line, with Daniel's
  count marked beside it.

Confidence code, as everywhere on the site: a solid outline is stated or dated by the text, a dashed
one is placed by inference or is the study's reading. Quotations are ESV, checked against
study-notes.db.
"""

import math
import sys
from pathlib import Path

from lib.larkin import (W, PAPER, INK, MUTED, CARD, RED, RED_TINT, GOLD, GOLD_EDGE, GOLD_TINT, BLUE,
                        BLUE_TINT, EARTH_TINT, text, svg_open, heading, banner, credit, node, arrow,
                        arrow_path, closing, key_solid_dashed, rows_svg, wrap, width_of)
from lib.pictos import pict, figure, NIGHT, STONE, STONE_EDGE, LEAF

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "last-things"

DUSK = "#e8b27a"
DAWN = "#f0d08a"


def finish(body, h, title, desc):
    return "\n".join(svg_open(h, title, desc) + body + [credit(h), "</svg>"])


def centred_quote(y, s, size=15, width=W - 110):
    out = []
    for ln in wrap(s, size, width):
        out.append(text(W / 2, y, ln, size, "middle", italic=True))
        y += size + 6
    return out, y


def hill_scene(x, y, w, h, gid):
    """The Mount of Olives in the foreground, the Kidron below, the temple on its platform across it."""
    out = [f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="#dfe7ef"/><stop offset="1" stop-color="{PAPER}"/></linearGradient>'
           f'<clipPath id="{gid}-c"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/></clipPath></defs>',
           f'<g clip-path="url(#{gid}-c)">',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{gid})"/>',
           # the far ridge and the temple mount
           f'<path d="M{x} {y + h * 0.62} Q{x + w * 0.5} {y + h * 0.5} {x + w} {y + h * 0.56} V{y + h} H{x} Z" fill="#e3d6b8"/>',
           f'<rect x="{x + w * 0.56}" y="{y + h * 0.46}" width="{w * 0.36}" height="{h * 0.2}" fill="{STONE}" stroke="{STONE_EDGE}" stroke-width="1.2"/>',
           pict("temple", x + w * 0.74, y + h * 0.46 - 32, 74),
           # the Kidron valley
           f'<path d="M{x} {y + h * 0.8} Q{x + w * 0.45} {y + h * 0.7} {x + w} {y + h * 0.84} V{y + h} H{x} Z" fill="#cdbf98"/>',
           # the Mount of Olives slope, nearest
           f'<path d="M{x} {y + h * 0.42} Q{x + w * 0.22} {y + h * 0.4} {x + w * 0.46} {y + h} H{x} Z" fill="#b9b07a"/>']
    for k, (tx, ty) in enumerate(((0.06, 0.52), (0.15, 0.48), (0.25, 0.58), (0.34, 0.76))):
        out.append(pict("olive_tree", x + w * tx, y + h * ty, 30))
    for k, fx in enumerate((0.09, 0.14, 0.19, 0.24)):
        out.append(figure(x + w * fx, y + h * 0.9 - k * 2, 22 if k else 26, INK if k == 0 else MUTED))
    out.append("</g>")
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    out.append(text(x + 12, y + 22, "The Mount of Olives", 13, weight="bold"))
    out.append(text(x + w - 12, y + h - 12, "the temple, across the Kidron", 13, "end", italic=True, fill=INK))
    return out


def week_bar(x, y, w, h=18, label=True):
    """Daniel's seventieth week as seven years, split at the midpoint (Daniel 9:27)."""
    out = []
    for k in range(7):
        out.append(f'<rect x="{x + k * w / 7:.1f}" y="{y}" width="{w / 7:.1f}" height="{h}" '
                   f'fill="{RED_TINT if k >= 3.5 else GOLD_TINT}" stroke="{INK}" stroke-width="0.9"/>')
    out.append(f'<rect x="{x + 3 * w / 7:.1f}" y="{y}" width="{w / 14:.1f}" height="{h}" fill="{RED_TINT}"/>')
    out.append(f'<path d="M{x + w / 2:.1f} {y - 5} V{y + h + 5}" stroke="{RED}" stroke-width="2.4"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    if label:
        out.append(text(x + w / 2, y + h + 16, "midpoint · Daniel 9:27", 11.5, "middle", fill=RED, italic=True))
    return out


# --------------------------------------------------------------------------------------------------

def three_questions():
    out = heading("Three Questions Asked as One", "On the Mount of Olives, Matthew 24:3")
    y = 112
    out += hill_scene(28, y, W - 56, 150, "tq-sky")
    y += 150 + 26
    q, y = centred_quote(y, "“Tell us, when will these things be, and what will be the sign of your "
                            "coming and of the end of the age?”")
    out += q
    out.append(text(W / 2, y, "Matthew 24:3, ESV", 12.5, "middle", fill=MUTED, italic=True))
    y += 26
    out += banner(W / 2, y, 360, "ASKED AS ONE · ANSWERED AS THREE")
    y += 50

    cols = [
        ("1", "When will these things be?", "the temple's stones", "temple_ruin",
         [("Already answered", "title"), ("at 24:1-2, before they asked: “there will not be left here one stone upon another”", "body"),
          ("Fulfilled in AD 70, when Rome took the city.", "body"),
          ("Luke 21:20-24 · Josephus, Jewish War 6-7", "ref")], False),
        ("2", "What is the sign of your coming?", "", "lightning",
         [("One sign: the coming itself", "title"),
          ("“as the lightning comes from the east and shines as far as the west”", "quote"),
          ("It needs no herald.", "body"), ("Matthew 24:27, 30", "ref")], False),
        ("3", "And of the end of the age?", "", None,
         [("The distress, then immediately the coming", "title"),
          ("The abomination of desolation, the great tribulation, then the Son of Man.", "body"),
          ("Matthew 24:15-31", "ref"),
          ("Daniel's seventieth week, by 24:15's own citation of Daniel", "muted"), ("Daniel 9:27", "ref")], False),
    ]
    cw, gap = 206, 15
    xs = [28 + i * (cw + gap) for i in range(3)]
    qh = 0
    qcards = []
    for (n, qtext, sub, _, _, _), x in zip(cols, xs):
        rows = [(qtext, "title")] + ([(sub, "ref")] if sub else [])
        svg, h = node(x, y, cw, rows, fill=BLUE_TINT, stroke=BLUE)
        qcards.append(svg)
        qh = max(qh, h)
    for svg, (n, *_), x in zip(qcards, cols, xs):
        out += svg
        out.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{BLUE}"/>')
        out.append(text(x, y + 5, n, 14, "middle", "bold", fill=PAPER))
    y += qh + 12
    for x in xs:
        out += arrow(x + cw / 2, y, x + cw / 2, y + 26)
    y += 34
    # the answer's picture, then its card
    for (n, _, _, icon, rows, dashed), x in zip(cols, xs):
        if icon:
            out.append(pict(icon, x + cw / 2, y + 30, 56))
        else:
            out += week_bar(x + 20, y + 14, cw - 40, 20)
    y += 70
    ah = 0
    for (n, _, _, icon, rows, dashed), x in zip(cols, xs):
        svg, h = node(x, y, cw, rows, dashed=dashed)
        out += svg
        ah = max(ah, h)
    y += ah + 26
    # the second answer's warning, given four times over
    x2 = xs[1] + cw / 2
    out.append(f'<path d="M{x2} {y - 26 + 4} V{y}" stroke="{RED}" stroke-width="1.6" stroke-dasharray="3 3"/>')
    svg, h = node(40, y, W - 80, [
        ("And, four times over, a warning against anyone offering a different sign", "red"),
        ("“See that no one leads you astray. For many will come in my name, saying, ‘I am the Christ’” "
         "(24:4-5) · false prophets (24:11) · “Look, here is the Christ!” “do not believe it” (24:23-26)", "body"),
        ("Matthew 24:4-5, 11, 23-26", "ref")], icon="eye", icon_size=44, stroke=RED, fill="#fbf1ec")
    out += svg
    y += h + 30
    out += key_solid_dashed(W / 2 - 200, y, "Stated in the text", "The study's reading")
    y += 40
    c, ch = closing(y + 20, "“Heaven and earth will pass away, but my words will not pass away.”",
                    "Matthew 24:35, ESV")
    out += c
    h = y + 20 + ch + 40
    return finish(out, h, "Three questions asked as one",
                  "On the Mount of Olives, across the Kidron from the temple, the disciples ask three "
                  "questions as one (Matthew 24:3). 1, when will these things be: already answered at "
                  "24:1-2 and fulfilled in AD 70 (Luke 21:20-24; Josephus). 2, the sign of your coming: "
                  "one sign, the coming itself, like lightning from east to west (24:27, 30). 3, the end of "
                  "the age: the distress, then immediately the coming (24:15-31), Daniel's seventieth week "
                  "(Daniel 9:27). A warning runs beside the second answer four times: anyone offering a "
                  "different sign (24:4-5, 11, 23-26).")


# --------------------------------------------------------------------------------------------------

WATCH = [
    # (pictogram, reference and Greek, ESV, what it guards against)
    ("temple", "Mark 13:2 · βλέπεις (blepeis), “you see”", "“Do you see these great buildings?”",
     "The play the spine starts from: seeing, said to one disciple, of the temple's stones."),
    ("eye", "Mark 13:5 · βλέπετε (blepete)", "“See that no one leads you astray.”",
     "Against deception: many will come in His name (13:6)."),
    ("eye", "Mark 13:9 · βλέπετε (blepete)", "“But be on your guard. For they will deliver you over to councils”",
     "Against persecution: councils, synagogues, governors and kings."),
    ("eye", "Mark 13:23 · βλέπετε (blepete)", "“But be on guard; I have told you all things beforehand.”",
     "Against false christs and false prophets with signs and wonders (13:21-22)."),
    ("eye", "Mark 13:33 · βλέπετε, ἀγρυπνεῖτε (blepete, agrypneite)", "“Be on guard, keep awake.”",
     "Against the unknown hour: “you do not know when the time will come.”"),
    ("eye_open_lamp", "Mark 13:37 · γρηγορεῖτε (grēgoreite)", "“And what I say to you I say to all: Stay awake.”",
     "The close, widened from the four on the mount to every reader."),
]


def watch_out():
    out = heading("Watch Out", "βλέπετε (blepete), the spine of Mark 13")
    y = 116
    sx, cx, cw = 92, 150, W - 150 - 32
    tops = []
    for k, (icon, ref, quote, note) in enumerate(WATCH):
        rows = [(ref, "title"), (quote, "quote"), (note, "muted")]
        stroke = GOLD_EDGE if k in (0, 5) else INK
        fill = GOLD_TINT if k in (0, 5) else CARD
        svg, h = node(cx, y, cw, rows, stroke=stroke, fill=fill)
        tops.append((y, h, icon, k))
        out += svg
        y += h + (44 if k == 0 else 16)
    # the spine: a cord through vertebrae, one at each command
    first, last = tops[0], tops[-1]
    out.insert(len(heading("", "")), f'<path d="M{sx} {first[0] + first[1] / 2} V{last[0] + last[1] / 2}" '
                                    f'stroke="{RED}" stroke-width="6" stroke-linecap="round"/>')
    for ty, h, icon, k in tops:
        mid = ty + h / 2
        out.append(f'<rect x="{sx - 32}" y="{mid - 26}" width="64" height="52" rx="14" fill="{PAPER}" '
                   f'stroke="{INK}" stroke-width="1.6"/>')
        out.append(pict(icon, sx, mid, 40))
        out.append(f'<path d="M{sx + 32} {mid} H{cx}" stroke="{INK}" stroke-width="1.2"/>')
    # the turn: you see the buildings; now watch out
    ty = tops[0][0] + tops[0][1] + 22
    out.append(text(cx + cw / 2, ty + 5, "You see the buildings. Now watch out.", 15, "middle", "bold", fill=RED,
                    italic=True))
    y += 6
    note, nh = rows_svg(W / 2, y, [
        ("All four βλέπετε are coded by Louw-Nida as “be on guard” (27.58), not ordinary seeing; the ESV "
         "renders them “see that”, “be on your guard” and “be on guard”.", "muted")], W - 120, "middle")
    out += note
    y += nh + 34
    c, ch = closing(y, "“Heaven and earth will pass away, but my words will not pass away.”", "Mark 13:31, ESV")
    out += c
    h = y + ch + 40
    return finish(out, h, "Watch out: the spine of Mark 13",
                  "Mark 13 hangs on one command. It opens with Jesus asking, Do you see (blepeis) these "
                  "great buildings? (13:2), and then commands blepete, be on guard, four times: against "
                  "deception (13:5), against persecution (13:9), against false christs and their signs "
                  "(13:23), and against the unknown hour (13:33, with agrypneite, keep awake). It closes, "
                  "What I say to you I say to all: Stay awake (13:37, grēgoreite).")


# --------------------------------------------------------------------------------------------------

WATCHES = [
    # (name, Greek, sky, event pictogram, rows, dashed)
    ("EVENING", "ὀψέ|opse", "sunset", "supper_table",
     [("Mark 14:17", "title"), ("“And when it was evening, he came with the twelve.”", "quote"),
      ("ὀψίας (opsias). The supper, and a betrayer at the table (14:18).", "muted")], False),
    ("MIDNIGHT", "μεσονύκτιον|mesonyktion", "moon", "olive_tree",
     [("Mark 14:32-41", "title"), ("“And he came and found them sleeping”", "quote"),
      ("Gethsemane, 14:37. Mark gives it no hour: placed here by its order.", "muted")], True),
    ("COCKCROW", "ἀλεκτοροφωνία|alektorophōnia", "stars", "rooster",
     [("Mark 14:72", "title"), ("“And immediately the rooster crowed a second time.”", "quote"),
      ("ἀλέκτωρ (alektōr). Peter has denied Him three times.", "muted")], False),
    ("MORNING", "πρωΐ|prōi", "sunrise", "curule",
     [("Mark 15:1", "title"), ("“And as soon as it was morning … they bound Jesus and … delivered him over to Pilate.”", "quote"),
      ("πρωΐ (prōi), the watch's own word.", "muted")], False),
]


def four_watches():
    out = heading("The Four Watches", "Named in Mark 13:35, walked through in Mark 14-15")
    x0, gap = 28, 8
    cw = (W - 2 * x0 - 3 * gap) / 4
    y = 112
    sky_h = 120
    out.append('<defs><linearGradient id="fw-sky" x1="0" y1="0" x2="1" y2="0">'
               f'<stop offset="0" stop-color="{DUSK}"/><stop offset="0.22" stop-color="#6a5a7a"/>'
               f'<stop offset="0.45" stop-color="{NIGHT}"/><stop offset="0.7" stop-color="#3c4566"/>'
               f'<stop offset="0.9" stop-color="#c8a27a"/><stop offset="1" stop-color="{DAWN}"/></linearGradient></defs>')
    out.append(f'<rect x="{x0}" y="{y}" width="{W - 2 * x0}" height="{sky_h}" rx="6" fill="url(#fw-sky)"/>')
    out.append(f'<path d="M{x0} {y + sky_h - 18} Q{W / 2} {y + sky_h - 30} {W - x0} {y + sky_h - 16} V{y + sky_h} H{x0} Z" fill="#3a3326" opacity="0.85"/>')
    for i, (name, greek, sky, *_rest) in enumerate(WATCHES):
        cx = x0 + i * (cw + gap) + cw / 2
        if i:
            out.append(f'<path d="M{cx - cw / 2 - gap / 2} {y + 6} V{y + sky_h - 6}" stroke="{PAPER}" stroke-width="0.8" stroke-dasharray="3 4" opacity="0.7"/>')
        light = i in (1, 2)
        ink = PAPER if light else INK
        out.append(text(cx, y + 24, name, 14, "middle", "bold", fill=ink, spacing="1.5"))
        gk, tr = greek.split("|")
        out.append(text(cx, y + 42, gk, 13, "middle", fill=ink))
        out.append(text(cx, y + 58, tr, 12, "middle", fill=ink, italic=True))
        if sky == "sunset":
            out.append(f'<circle cx="{cx}" cy="{y + sky_h - 22}" r="20" fill="#e8742a" opacity="0.9"/>')
        elif sky == "moon":
            out.append(f'<circle cx="{cx}" cy="{y + 82}" r="12" fill="{GOLD_TINT}"/>')
        elif sky == "stars":
            for sx, sy in ((-40, 72), (-12, 84), (18, 70), (44, 86), (-30, 94), (30, 96)):
                out.append(f'<circle cx="{cx + sx}" cy="{y + sy}" r="1.3" fill="#fff"/>')
        else:
            out.append(f'<path d="M{cx - 26} {y + sky_h - 16} A26 26 0 0 1 {cx + 26} {y + sky_h - 16} Z" fill="{GOLD}"/>')
            for a in range(-75, 80, 25):
                r = math.radians(a - 90)
                out.append(f'<path d="M{cx + 30 * math.cos(r):.1f} {y + sky_h - 16 + 30 * math.sin(r):.1f} '
                           f'L{cx + 42 * math.cos(r):.1f} {y + sky_h - 16 + 42 * math.sin(r):.1f}" stroke="{GOLD}" stroke-width="2"/>')
    y += sky_h + 14
    out.append(text(W / 2, y + 8, "“in the evening, or at midnight, or when the rooster crows, or in the morning”",
                    14, "middle", italic=True))
    out.append(text(W / 2, y + 26, "Mark 13:35, ESV: the four watches of the Roman night", 12.5, "middle",
                    fill=MUTED, italic=True))
    y += 44
    for i in range(4):
        cx = x0 + i * (cw + gap) + cw / 2
        out += arrow(cx, y, cx, y + 22)
    y += 30
    ch = 0
    cards = []
    for i, (name, greek, sky, icon, rows, dashed) in enumerate(WATCHES):
        x = x0 + i * (cw + gap)
        svg, h = node(x, y + 66, cw, rows, dashed=dashed, pad=9)
        cards.append((x, svg, h, icon, dashed))
        ch = max(ch, h)
    for x, svg, h, icon, dashed in cards:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        out.append(f'<rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="{66 + ch}" rx="6" fill="{CARD}" '
                   f'stroke="{INK}" stroke-width="1.4"{dash}/>')
        out.append(pict(icon, x + cw / 2, y + 34, 52))
        out += [s for s in svg[1:]]  # the column frame stands in for the card's own border
    y += 66 + ch + 28
    out += key_solid_dashed(W / 2 - 230, y, "The text names the hour", "Placed by its order alone")
    y += 46
    lines, y2 = centred_quote(y + 6, "“lest he come suddenly and find you asleep”", 15)
    out += lines
    out.append(text(W / 2, y2, "Mark 13:36, ESV", 12.5, "middle", fill=MUTED, italic=True))
    y = y2 + 44
    c, chh = closing(y, "“And what I say to you I say to all: Stay awake.”", "Mark 13:37, ESV")
    out += c
    h = y + chh + 40
    return finish(out, h, "The four watches, named and fulfilled",
                  "Mark 13:35 names the four watches of the night: evening (opse), midnight (mesonyktion), "
                  "cockcrow (alektorophōnia) and morning (prōi). Mark's own narrative then walks through all "
                  "four in order. Evening: he came with the twelve, and a betrayer at the table (14:17-18). "
                  "Midnight, dashed because Mark gives Gethsemane no hour: he found them sleeping (14:37). "
                  "Cockcrow: the rooster crowed a second time, and Peter had denied him three times (14:72). "
                  "Morning: they bound Jesus and delivered him over to Pilate (15:1). The plate closes on "
                  "Mark 13:36-37: lest he find you asleep; stay awake.")


# --------------------------------------------------------------------------------------------------

def thief_traced():
    out = heading("Like a Thief", "One saying of Jesus, and where it travelled")
    y = 112
    src_w = 500
    sx = (W - src_w) / 2
    svg, sh = node(sx, y, src_w, [
        ("Jesus · κλέπτης (kleptēs), “thief”, G2812", "title"),
        ("“if the master of the house had known in what part of the night the thief was coming, he would "
         "have stayed awake”", "quote"),
        ("Matthew 24:43 · Luke 12:39", "ref")], icon="house_night", icon_size=64, stroke=GOLD_EDGE,
        fill=GOLD_TINT, sw=2)
    out += svg
    y += sh
    hub = y + 30
    out.append(f'<path d="M{W / 2} {y} V{hub}" stroke="{INK}" stroke-width="1.8"/>')
    out.append(f'<circle cx="{W / 2}" cy="{hub}" r="4" fill="{INK}"/>')
    y = hub + 36
    groups = [("THE APOSTLES", "“the day of the Lord will come”"), ("CHRIST, IN REVELATION", "“I will come”")]
    cw = 316
    xs = [32, W - 32 - cw]
    for (label, sub), x in zip(groups, xs):
        out += banner(x + cw / 2, y, 220, label, size=13)
        out.append(text(x + cw / 2, y + 46, sub, 13.5, "middle", italic=True, fill=MUTED))
    y += 62
    cards = [
        ("letter", [("Paul · 1 Thessalonians 5:2, 4", "title"),
                    ("“the day of the Lord will come like a thief in the night”", "quote"),
                    ("Then: “But you are not in darkness, brothers, for that day to surprise you like a thief.”", "muted")]),
        ("lampstand7", [("Christ to Sardis · Revelation 3:3", "title"),
                        ("“If you will not wake up, I will come like a thief”", "quote"),
                        ("A church told to wake: “you will not know at what hour I will come against you.”", "muted")]),
        ("letter", [("Peter · 2 Peter 3:10", "title"),
                    ("“But the day of the Lord will come like a thief”", "quote"),
                    ("Then the heavens pass away and the earth is exposed.", "muted")]),
        ("bowl", [("In the bowls · Revelation 16:15", "title"),
                  ("“Behold, I am coming like a thief! Blessed is the one who stays awake”", "quote"),
                  ("Spoken between the sixth bowl and the seventh.", "muted")]),
    ]
    row_y = y
    hs = []
    for i, (icon, rows) in enumerate(cards):
        x = xs[i % 2]
        cy = row_y if i < 2 else row_y + max(hs[0], hs[1]) + 16
        svg, h = node(x, cy, cw, rows, icon=icon, icon_size=40)
        out += svg
        hs.append(h)
    for x in xs:
        out += arrow_path([(W / 2, hub), (x + cw / 2, hub), (x + cw / 2, hub + 30)])
    y = row_y + max(hs[0], hs[1]) + 16 + max(hs[2], hs[3]) + 30
    lines, nh = rows_svg(W / 2, y, [
        ("Jesus told the parable of Himself. The apostles carry it to the day of the Lord; Revelation hands "
         "it back to Him.", "muted")], W - 120, "middle")
    out += lines
    y += nh + 40
    c, ch = closing(y, "“Blessed is the one who stays awake, keeping his garments on”", "Revelation 16:15, ESV")
    out += c
    h = y + ch + 40
    return finish(out, h, "Like a thief: one saying traced",
                  "Jesus' saying about the thief who comes in the night (kleptēs, G2812; Matthew 24:43; "
                  "Luke 12:39) is picked up four times. The apostles apply it to the day of the Lord: Paul "
                  "(1 Thessalonians 5:2, 4, adding that believers are not in darkness for that day to "
                  "surprise them) and Peter (2 Peter 3:10). In Revelation Christ speaks it again of "
                  "Himself: to Sardis, If you will not wake up, I will come like a thief (3:3), and between "
                  "the sixth and seventh bowls, Behold, I am coming like a thief (16:15).")


# --------------------------------------------------------------------------------------------------

def balance(cx, cy):
    """A balance with one day on one pan and a thousand years on the other, level: 2 Peter 3:8."""
    out = [f'<path d="M{cx} {cy - 70} V{cy + 30} M{cx - 34} {cy + 30} H{cx + 34}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>',
           f'<path d="M{cx - 150} {cy - 62} H{cx + 150}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>',
           f'<circle cx="{cx}" cy="{cy - 66}" r="6" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.4"/>']
    for side, label, sub in ((-1, "one day", "ἡμέρα μία"), (1, "a thousand years", "χίλια ἔτη")):
        px = cx + side * 150
        out.append(f'<path d="M{px} {cy - 62} L{px - 44} {cy - 4} M{px} {cy - 62} L{px + 44} {cy - 4}" stroke="{MUTED}" stroke-width="1.2"/>')
        out.append(f'<path d="M{px - 52} {cy - 4} Q{px} {cy + 22} {px + 52} {cy - 4} Z" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="1.6"/>')
        out.append(text(px, cy + 44, label, 15, "middle", "bold"))
        out.append(text(px, cy + 62, sub, 13, "middle", italic=True, fill=MUTED))
    # one sun crossing for a day; a stack of a thousand years drawn as ten scrolls of a hundred
    out.append(f'<circle cx="{cx - 150}" cy="{cy - 20}" r="11" fill="#e8742a"/>')
    for k in range(10):
        out.append(f'<rect x="{cx + 150 - 30 + (k % 5) * 12}" y="{cy - 30 + (k // 5) * 11}" width="10" height="9" '
                   f'rx="1.5" fill="{CARD}" stroke="{INK}" stroke-width="0.9"/>')
    return out


def psalter_and_peter():
    out = heading("The Verse Peter Reached For", "The Psalter's complaint and answer, and Peter's")
    y = 116
    cw = 300
    xs = [40, W - 40 - cw]
    out.append(text(xs[0] + cw / 2, y, "THE COMPLAINT", 13.5, "middle", "bold", fill=RED, spacing="1.5"))
    out.append(text(xs[1] + cw / 2, y, "THE ANSWER", 13.5, "middle", "bold", fill=BLUE, spacing="1.5"))
    y += 16
    rows = [
        ("THE PSALTER", "the seam between Books III and IV",
         [("Psalm 89 · Book III closes", "title"), ("“How long, O LORD?”", "quote"), ("Psalm 89:46", "ref"),
          ("“Lord, where is your steadfast love of old”", "quote"), ("Psalm 89:49", "ref")],
         [("Psalm 90 · Book IV opens", "title"), ("“from everlasting to everlasting you are God”", "quote"),
          ("Psalm 90:2", "ref"), ("“For a thousand years in your sight are but as yesterday when it is past”", "quote"),
          ("Psalm 90:4", "ref")],
         "“Blessed be the LORD forever!” · Psalm 89:52", "scroll"),
        ("2 PETER 3", "the scoffers, and Peter's reply",
         [("2 Peter 3:4 · the scoffers", "title"), ("“Where is the promise of his coming?”", "quote"),
          ("2 Peter 3:4", "ref")],
         [("2 Peter 3:8 · Peter's answer", "title"),
          ("“with the Lord one day is as a thousand years, and a thousand years as one day”", "quote"),
          ("2 Peter 3:8", "ref")],
         "Peter quotes the Psalm's answer", "letter"),
    ]
    for label, sub, left, right, link, icon in rows:
        out += banner(W / 2, y, 200, label, size=13)
        out.append(text(W / 2, y + 44, sub, 13, "middle", italic=True, fill=MUTED))
        y += 58
        l, lh = node(xs[0], y, cw, left, icon="question", icon_size=34, stroke=RED)
        r, rh = node(xs[1], y, cw, right, icon="hourglass", icon_size=34, stroke=BLUE)
        out += l + r
        mid = y + max(lh, rh) / 2
        out += arrow(xs[0] + cw + 4, mid, xs[1] - 4, mid, width=2.2)
        out.append(pict(icon, W / 2, mid - 22, 26))
        hh = max(lh, rh)
        y += hh + 12
        lines, nh = rows_svg(W / 2, y, [(link, "ref")], W - 100, "middle")
        out += lines
        y += nh + 22
    out.append(text(W / 2, y + 4, "Peter repeats the Psalter's move: the delay is measured against the God who is", 13.5,
                    "middle", italic=True))
    out.append(text(W / 2, y + 22, "from everlasting to everlasting.", 13.5, "middle", italic=True))
    y += 60
    out += balance(W / 2, y + 70)
    y += 196
    c, ch = closing(y, "“The Lord is not slow to fulfill his promise as some count slowness, but is patient "
                       "toward you”", "2 Peter 3:9, ESV")
    out += c
    h = y + ch + 40
    return finish(out, h, "The verse Peter reached for",
                  "Two complaints and two answers in the same shape. In the Psalter, Book III closes on "
                  "Psalm 89's How long, O LORD? and Where is your steadfast love of old (89:46, 49); after "
                  "the doxology (89:52), Book IV opens with Psalm 90: from everlasting to everlasting you "
                  "are God, and a thousand years in your sight are as yesterday (90:2, 4). In 2 Peter 3 the "
                  "scoffers ask, Where is the promise of his coming? (3:4), and Peter answers with Psalm "
                  "90: one day is as a thousand years, and a thousand years as one day (3:8), drawn as a "
                  "balance held level.")


# --------------------------------------------------------------------------------------------------

def peaks(x, y, w, h):
    """Larkin's 'mountain peaks': the near answer, the valley the prophets did not see, the far answer."""
    out = ['<defs><linearGradient id="nf-sky" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="#e6ecf2"/><stop offset="1" stop-color="{PAPER}"/></linearGradient>'
           f'<clipPath id="nf-c"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6"/></clipPath></defs>',
           '<g clip-path="url(#nf-c)">',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#nf-sky)"/>']
    base = y + h - 28
    near = (x + w * 0.26, y + h * 0.34)
    far = (x + w * 0.74, y + h * 0.28)
    out.append(f'<path d="M{x} {base} L{near[0] - 120} {base} L{near[0]} {near[1]} L{near[0] + 90} {base - 70} '
               f'L{far[0] - 130} {base - 40} L{far[0]} {far[1]} L{far[0] + 150} {base} L{x + w} {base} V{y + h} H{x} Z" '
               f'fill="#c9b994" stroke="{STONE_EDGE}" stroke-width="1.6" stroke-linejoin="round"/>')
    # snow-lit caps
    out.append(f'<path d="M{near[0]} {near[1]} l-22 30 l12 -4 l10 8 l12 -10 l12 2 Z" fill="{CARD}"/>')
    out.append(f'<path d="M{far[0]} {far[1]} l-26 36 l14 -5 l12 9 l14 -12 l14 3 Z" fill="{CARD}"/>')
    # the valley, hidden from the prophet's line of sight
    vx = near[0] + 140
    out.append(f'<path d="M{near[0] + 70} {base - 52} Q{vx} {base + 20} {far[0] - 90} {base - 50}" fill="none" '
               f'stroke="{BLUE}" stroke-width="2" stroke-dasharray="6 4"/>')
    out.append("</g>")
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="none" stroke="{INK}" stroke-width="1.4"/>')
    out.append(pict("temple_ruin", near[0], near[1] - 26, 40))
    out.append(text(near[0], near[1] + 54, "AD 70", 16, "middle", "bold"))
    out.append(text(near[0], near[1] + 72, "the near answer", 13, "middle", italic=True))
    out += week_bar(far[0] - 50, far[1] - 30, 100, 14, label=False)
    out.append(text(far[0], far[1] + 58, "DANIEL'S 70TH WEEK", 14, "middle", "bold", spacing="1"))
    out.append(text(far[0], far[1] + 76, "the far answer", 13, "middle", italic=True))
    out.append(text(vx + 10, base - 4, "the valley unseen: the church age", 12.5, "middle", italic=True, fill=BLUE))
    return out, near, far


def near_and_far():
    out = heading("The Near Answer and the Far", "Matthew 24, as the prophets' mountain peaks")
    y = 110
    svg, near, far = peaks(28, y, W - 56, 230)
    out += svg
    y += 230 + 16
    svg, h = node(40, y, 300, [("AD 70 · the temple destroyed", "title"),
                               ("“There will not be left here one stone upon another” (24:2)", "quote"),
                               ("Matthew 24:1-2 · Luke 21:20-24 · Daniel 9:26", "ref")], icon="temple_ruin")
    out += svg
    svg2, h2 = node(W - 40 - 300, y, 300, [("The gap between the 69th and 70th weeks", "title"),
                                           ("The church age, which Daniel's count does not reckon", "body"),
                                           ("The study's reading of Daniel 9:26-27", "ref")], icon="globe", dashed=True,
                    stroke=BLUE)
    out += svg2
    y += max(h, h2) + 30
    out += banner(W / 2, y, 420, "DANIEL'S SEVENTIETH WEEK · THE FAR ANSWER", size=13)
    y += 46
    bx, bw = 70, W - 140
    out += week_bar(bx, y, bw, 22)
    out.append(text(bx, y - 8, "first half", 12, fill=MUTED, italic=True))
    out.append(text(bx + bw, y - 8, "second half", 12, "end", fill=MUTED, italic=True))
    y += 50
    half = (bw - 20) / 2
    lx, rx = bx, bx + half + 20
    a, ah = node(lx, y, half, [("The beginning of birth pains", "title"),
                               ("False christs, wars, famines, martyrdom", "body"),
                               ("Matthew 24:4-14 · Revelation 6", "ref")], dashed=True)
    out += a
    stack = [
        ([("Midpoint: the abomination of desolation", "title"), ("“standing in the holy place”", "quote"),
          ("Matthew 24:15 · Daniel 9:27", "ref")], False, RED),
        ([("Flee, and flee fast", "title"), ("“let those who are in Judea flee to the mountains”", "quote"),
          ("Matthew 24:16-20", "ref")], False, INK),
        ([("Great tribulation, days cut short", "title"), ("Matthew 24:21-22 · Daniel 12:1", "ref")], False, INK),
        ([("False christs, great signs", "title"), ("“do not believe it”", "quote"), ("Matthew 24:23-26", "ref")],
         False, INK),
    ]
    ry = y
    for rows, dashed, stroke in stack:
        s, h = node(rx, ry, half, rows, dashed=dashed, stroke=stroke)
        out += s
        if ry > y:
            out += arrow(rx + half / 2, ry - 12, rx + half / 2, ry - 1)
        ry += h + 14
    out += arrow(lx + half + 2, y + 24, rx - 2, y + 24, dashed=True, head=8)
    y = ry + 6
    # "immediately": the one link in the chain the text dates
    out.append(f'<path d="M{W / 2} {y} V{y + 26}" stroke="{RED}" stroke-width="3"/>')
    out.append(f'<rect x="{W / 2 - 190}" y="{y + 26}" width="380" height="46" rx="6" fill="{RED}"/>')
    out.append(text(W / 2, y + 46, "εὐθέως · eutheōs · IMMEDIATELY AFTER", 15, "middle", "bold", fill=PAPER, spacing="1"))
    out.append(text(W / 2, y + 63, "“Immediately after the tribulation of those days” · Matthew 24:29", 12, "middle",
                    fill=PAPER, italic=True))
    y += 72
    out += arrow(W / 2, y, W / 2, y + 22, colour=RED, width=2.4)
    y += 30
    cw3, g3 = 206, 15
    xs = [28 + i * (cw3 + g3) for i in range(3)]
    finale = [
        (["sun_dark", "moon_dark", "falling_stars"],
         [("Cosmic signs", "title"), ("“the sun will be darkened, and the moon will not give its light, and the stars "
                                      "will fall from heaven”", "quote"), ("Matthew 24:29", "ref")]),
        (["cloud", "lightning"],
         [("The one sign: the Son of Man", "title"), ("“coming on the clouds of heaven with power and great glory”",
                                                      "quote"), ("Matthew 24:27, 30 · Daniel 7:13-14", "ref")]),
        (["trumpet", "four_winds"],
         [("The elect gathered", "title"), ("“with a loud trumpet call … from the four winds”", "quote"),
          ("Matthew 24:31", "ref")]),
    ]
    fh = 0
    built = []
    for (icons, rows), x in zip(finale, xs):
        s, h = node(x, y + 70, cw3, rows)
        built.append((x, icons, s, h))
        fh = max(fh, h)
    for i, (x, icons, s, h) in enumerate(built):
        out.append(f'<rect x="{x}" y="{y}" width="{cw3}" height="{70 + fh}" rx="6" fill="{CARD}" stroke="{INK}" stroke-width="1.4"/>')
        n = len(icons)
        for k, ic in enumerate(icons):
            out.append(pict(ic, x + cw3 / 2 + (k - (n - 1) / 2) * 50, y + 36, 44))
        out += s[1:]
        if i:
            out += arrow(x - g3 + 1, y + 36, x - 1, y + 36, width=1.6, head=7)
    y += 70 + fh + 30
    out += key_solid_dashed(W / 2 - 220, y, "The text dates or orders it", "Placed by its order, or a reading")
    y += 50
    c, ch = closing(y, "“Then will appear in heaven the sign of the Son of Man”", "Matthew 24:30, ESV")
    out += c
    h = y + ch + 40
    return finish(out, h, "The near answer and the far",
                  "Matthew 24 drawn as the prophets' mountain peaks. The near peak is AD 70, the temple "
                  "destroyed (24:1-2; Luke 21:20-24; Daniel 9:26). Between the peaks lies a valley the "
                  "prophets did not see, the church age between Daniel's 69th and 70th weeks (dashed, the "
                  "study's reading). The far peak is Daniel's seventieth week: the beginning of birth pains "
                  "(24:4-14, placed by order), then from the midpoint the abomination of desolation (24:15; "
                  "Daniel 9:27), flight (24:16-20), great tribulation (24:21-22) and false christs "
                  "(24:23-26). Immediately after (eutheōs, 24:29) come the cosmic signs, the Son of Man on "
                  "the clouds (24:27, 30; Daniel 7:13-14) and the elect gathered by trumpet from the four "
                  "winds (24:31).")


# --------------------------------------------------------------------------------------------------

SEQUENCE = [
    # (pictogram, rows, dashed, stroke, group)
    ("cross", [("The cross", "title"), ("“an anointed one shall be cut off”", "quote"), ("Daniel 9:26", "ref")],
     False, INK, "69"),
    ("temple_ruin", [("AD 70 · city and sanctuary destroyed", "title"), ("Daniel 9:26 · Luke 21:20-24", "ref")],
     False, INK, "69"),
    ("globe", [("The church age, outside Daniel's count", "title"),
               ("The times of the Gentiles run on, from 586 BC to the return", "body"), ("Luke 21:24", "ref")],
     False, BLUE, "gap"),
    ("cloud", [("The church removed", "title"), ("1 Thessalonians 4:16-17 · 2 Thessalonians 2:1", "ref"),
               ("Placed before the week: the study's reading", "muted")], True, BLUE, "gap"),
    (None, [("Daniel's 70th week begins", "title"), ("“he shall make a strong covenant with many for one week”",
                                                     "quote"), ("Daniel 9:27: seven years", "ref")], False, INK, "70"),
    ("temple", [("Midpoint: sacrifice stopped, the abomination set up", "title"),
                ("Daniel 9:27 · 2 Thessalonians 2:4", "ref")], False, RED, "70"),
    ("flames", [("Great tribulation", "title"), ("Matthew 24:21 · Daniel 12:1 · Revelation 7:14", "ref")],
     False, RED, "70"),
    ("lightning", [("THE SIGN: the Son of Man on the clouds", "title"),
                   ("His feet on the Mount of Olives (Zechariah 14:4)", "body"),
                   ("Matthew 24:30 · Revelation 19:11-16", "ref")], False, GOLD_EDGE, "end"),
    ("crown", [("The millennial kingdom", "title"), ("Revelation 20:1-6 · Daniel 2:44", "ref")], False, INK, "end"),
    ("white_throne", [("The final judgment", "title"), ("Revelation 20:11-15", "ref")], False, INK, "end"),
    ("flames", [("The heavens pass away, burned", "title"), ("2 Peter 3:7, 10, 12", "ref")], False, INK, "end"),
    ("new_creation", [("New heavens and a new earth", "title"),
                      ("“in which righteousness dwells” (2 Peter 3:13)", "quote"), ("Revelation 21:1-4", "ref")],
     False, GOLD_EDGE, "end"),
]


def cross_to_new_creation():
    out = heading("From the Cross to the New Creation", "Daniel's seventy weeks and what lies beyond them")
    y = 116
    x, w = 96, 430
    spans = {}
    for icon, rows, dashed, stroke, group in SEQUENCE:
        if icon:
            s, h = node(x, y, w, rows, icon=icon, icon_size=36, dashed=dashed, stroke=stroke,
                        fill=GOLD_TINT if stroke == GOLD_EDGE else CARD)
            out += s
        else:
            s, h = node(x, y, w, rows, dashed=dashed, stroke=stroke)
            out += s
            out += week_bar(x + w - 150, y + 10, 136, 14, label=False)
        spans.setdefault(group, [y, y + h])
        spans[group][1] = y + h
        y += h
        if icon == "new_creation":
            break
        if group == "gap" and icon == "globe":
            gap = 42
        else:
            gap = 18
        out += arrow(x + w / 2, y + 2, x + w / 2, y + gap - 2, dashed=(icon == "globe"))
        y += gap
    # Daniel's count beside the line: 69 weeks, the unreckoned gap, the 70th
    bx = x + w + 18
    for g, label, sub, colour, dashed in (("69", "69 weeks", "end at the cross", INK, False),
                                          ("gap", "not counted", "Daniel's clock stopped", BLUE, True),
                                          ("70", "the 70th week", "seven years", RED, False)):
        t, b = spans[g]
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        out.append(f'<path d="M{bx} {t + 4} H{bx + 10} V{b - 4} H{bx}" fill="none" stroke="{colour}" stroke-width="2"{dash}/>')
        mid = (t + b) / 2
        out.append(text(bx + 18, mid - 2, label, 13, weight="bold", fill=colour))
        out.append(text(bx + 18, mid + 14, sub, 11.5, fill=MUTED, italic=True))
    # the left rule: what was fulfilled, what is now, what is ahead
    spans["ahead"] = [spans["70"][0], spans["end"][1]]
    for g, label in (("69", "FULFILLED"), ("gap", "NOW"), ("ahead", "AHEAD")):
        t, b = spans[g]
        mid = (t + b) / 2
        out.append(f'<path d="M{x - 26} {t + 4} V{b - 4}" stroke="{MUTED}" stroke-width="1"/>')
        out.append(text(x - 34, mid, label, 11.5, "middle", "bold", fill=MUTED, spacing="1.5",
                        extra=f'transform="rotate(-90 {x - 34} {mid})"'))
    y += 30
    out += key_solid_dashed(W / 2 - 200, y, "Stated in the text", "The study's reading")
    y += 50
    c, ch = closing(y, "“But according to his promise we are waiting for new heavens and a new earth in which "
                       "righteousness dwells.”", "2 Peter 3:13, ESV")
    out += c
    h = y + ch + 40
    return finish(out, h, "From the cross to the new creation",
                  "One line from the cross to the new heavens and earth, with Daniel's count beside it. The "
                  "69 weeks end at the cross, the anointed one cut off (Daniel 9:26), and AD 70 destroys city "
                  "and sanctuary (Daniel 9:26; Luke 21:20-24). The church age stands outside Daniel's count "
                  "while the times of the Gentiles run on (Luke 21:24). The church is removed, placed before "
                  "the week as the study's reading (1 Thessalonians 4:16-17; 2 Thessalonians 2:1). Then the "
                  "seventieth week of seven years (Daniel 9:27): the midpoint abomination (2 Thessalonians "
                  "2:4), great tribulation (Matthew 24:21), the sign of the Son of Man (Matthew 24:30; "
                  "Revelation 19:11-16; Zechariah 14:4), the millennial kingdom (Revelation 20:1-6), the "
                  "final judgment (Revelation 20:11-15), the heavens burned (2 Peter 3:7, 10, 12) and new "
                  "heavens and a new earth (2 Peter 3:13; Revelation 21:1-4).")


CHARTS = {
    "three-questions": three_questions,
    "watch-out": watch_out,
    "four-watches": four_watches,
    "thief-traced": thief_traced,
    "psalter-and-peter": psalter_and_peter,
    "near-and-far": near_and_far,
    "cross-to-new-creation": cross_to_new_creation,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or CHARTS:
        (OUT / f"{name}.svg").write_text(CHARTS[name]() + "\n", encoding="utf-8")
        print(f"wrote {name}.svg")


if __name__ == "__main__":
    main()
