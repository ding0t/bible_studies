"""Draw the lineage of the early church fathers for docs/content/about/early-church-fathers.md.

A relationship graphic in five panels: the line from the apostles to Irenaeus and Hippolytus, the
school of Alexandria down to Eusebius, the two teachers with no known apostolic link, other lines
from the apostles' circle, and the lines false teachers claimed, which get no arrows. The line style
is the evidence: solid is first-hand, dashed is reported by another writer, dotted is
disputed, or first appears more than two centuries after both men died. Each pupil's card cites the text its line rests on. Run from the repo root:

    python3 utils/build_church_fathers_graphics.py
"""

from pathlib import Path

from lib.larkin import (W, INK, MUTED, CARD, RED, RED_TINT, GOLD_EDGE, GOLD_TINT, BLUE_TINT,
                        EARTH_TINT, text, svg_open, heading, banner, arrow_head, node, rows_svg,
                        closing, credit)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "about"

CW = 146
COL = [28, 200, 372, 544]
MID = [x + CW / 2 for x in COL]

DASH = {"first": "", "reported": ' stroke-dasharray="8 5"',
        "disputed": ' stroke-dasharray="0.1 6" stroke-linecap="round"'}
WIDTH = {"first": 2.4, "reported": 1.9, "disputed": 2.8}
COLOUR = {"first": INK, "reported": INK, "disputed": MUTED}


def link(pts, grade):
    """An elbowed line through pts with its head on the last point, drawn in its evidence grade."""
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    angle = {(0, 1): 90, (1, 0): 0, (-1, 0): 180}[((xb > xa) - (xb < xa), (yb > ya) - (yb < ya))]
    back = {90: (0, -7), 0: (-7, 0), 180: (7, 0)}[angle]
    line = pts[:-1] + [(xb + back[0], yb + back[1])]
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in line)
    return [f'<path d="{d}" fill="none" stroke="{COLOUR[grade]}" stroke-width="{WIDTH[grade]}" '
            f'stroke-linejoin="round"{DASH[grade]}/>', arrow_head(xb, yb, angle, 10, COLOUR[grade])]


def person(col, y, name, lines, ref="", fill=CARD, min_h=0, w=CW):
    rows = [(name, "title")] + [(ln, "body") for ln in lines] + ([(ref, "ref")] if ref else [])
    return node(COL[col], y, w, rows, fill=fill, min_h=min_h, centre=True, pad=8)


def row(y, people, h):
    """One generation: (column, name, lines, ref, fill) cards at one height."""
    out = []
    for col, name, lines, ref, fill in people:
        svg, got = person(col, y, name, lines, ref, fill, h)
        assert got == h, f"{name} needs {got}, row is {h}"
        out += svg
    return out


def key(y):
    out = []
    for x, grade, label, sub in [
            (34, "first", "First-hand", "the pupil, or one who knew him"),
            (304, "reported", "Reported", "by another writer"),
            (502, "disputed", "Disputed or late", "weigh with care")]:
        out += link([(x, y), (x + 44, y)], grade)
        out.append(text(x + 54, y - 1, label, 14, weight="bold"))
        out.append(text(x + 54, y + 15, sub, 12.5, fill=MUTED, italic=True))
    for x, fill, label in [(34, GOLD_TINT, "The apostles, and people named with them in Scripture"),
                           (414, RED_TINT, "Left or opposed the apostles’ teaching")]:
        out.append(f'<rect x="{x}" y="{y + 30}" width="30" height="16" rx="3" fill="{fill}" '
                   f'stroke="{INK}" stroke-width="1.2"/>')
        out.append(text(x + 38, y + 43, label, 12.5))
    return out


def lineage():
    h = 2020
    out = svg_open(
        h, "Who taught the church fathers",
        "Five panels. "
        "A solid line is first-hand, a dashed line is reported by another writer, and a "
        "dotted line is disputed or late. Gold cards are the apostles and people named with "
        "them in Scripture; red cards left or opposed the apostles' teaching. From the "
        "apostles: the Lord Jesus to Peter and Paul at Rome and to John at Ephesus, first-"
        "hand; Peter and Paul to Clement of Rome, reported; John to Polycarp of Smyrna, "
        "first-hand; John to Ignatius of Antioch and to Papias of Hierapolis, both disputed "
        "or late; Polycarp to Irenaeus of Lyons and to Florinus, who left his teaching, both "
        "first-hand; Irenaeus to Hippolytus of Rome, late. A box quotes Irenaeus remembering "
        "Polycarp and what he told of John. The school of Alexandria: unnamed elders, taught "
        "from the apostles, to Pantaenus, reported; Pantaenus to Clement of Alexandria, "
        "first-hand; Clement to Origen, reported; Origen to Gregory of Pontus, first-hand, to"
        " Dionysius of Alexandria, reported, and to Pamphilus through his books, reported; "
        "Pamphilus to Eusebius of Caesarea, first-hand. No known link to the apostles: Justin"
        " Martyr to Tatian, who left the church, reported; Tertullian, later a Montanist, to "
        "Cyprian through his books, reported. Other lines, mostly who led a church next: "
        "James the Lord's brother to Symeon at Jerusalem, reported; Philip's daughters to "
        "Papias, first-hand; Paul to Timothy and Titus, first-hand; Mark to Annianus at "
        "Alexandria, late. Lines claimed by false teachers, with no arrow drawn: Basilides "
        "claimed Peter through Glaucias, the followers of Valentinus claimed Paul through "
        "Theudas, the Naassenes claimed James through Mariamne, and Artemon's followers "
        "claimed all the apostles. It closes on 2 Timothy 2:2.")
    out += heading("Who taught the fathers", "Known, reported and disputed lines, from the apostles to Eusebius")
    out += key(122)
    out.append('<g transform="translate(0 36)">')

    # --- panel 1: from the apostles -------------------------------------------------------------
    out += banner(W / 2, 160, 330, "FROM THE APOSTLES")
    y0 = 204
    svg, jh = node(W / 2 - 120, y0, 240, [("The Lord Jesus", "big"), ("chose and sent the apostles", "body")],
                   fill=GOLD_TINT, stroke=GOLD_EDGE, centre=True)
    out += svg
    ya, ah = 300, 72
    lane = (y0 + jh + ya) / 2
    for c in (0, 2):
        out += link([(W / 2, y0 + jh), (W / 2, lane), (MID[c], lane), (MID[c], ya)], "first")
    out += row(ya, [(0, "Peter and Paul", ["at Rome"], "", GOLD_TINT),
                    (2, "John", ["at Ephesus"], "", GOLD_TINT)], ah)

    yb, bh = 418, 146
    lane = yb - 23
    out += link([(MID[0], ya + ah), (MID[0], yb)], "reported")
    for c in (1, 3):
        out += link([(MID[2], lane), (MID[c], lane), (MID[c], yb)], "disputed")
    out += link([(MID[2], ya + ah), (MID[2], yb)], "first")
    out += row(yb, [
        (0, "Clement of Rome", ["the letter in his name, about AD 96"], "Irenaeus, Heresies 3.3.3", CARD),
        (1, "Ignatius of Antioch", ["martyred 107-117; his letters name no teacher"], "Martyrdom of Ignatius 1", CARD),
        (2, "Polycarp of Smyrna", ["martyred c. 155, a servant of Christ 86 years"], "Eusebius 5.20.6", CARD),
        (3, "Papias of Hierapolis", ["wrote about 95-130"], "Irenaeus 5.33.4; against, Eusebius 3.39", CARD)], bh)

    yc, ch = 612, 112
    lane = yc - 24
    out += link([(MID[2], lane), (MID[3], lane), (MID[3], yc)], "first")
    out += link([(MID[2], yb + bh), (MID[2], yc)], "first")
    out += row(yc, [
        (2, "Irenaeus of Lyons", ["wrote c. 180"], "Heresies 3.3.4; Eusebius 5.20", CARD),
        (3, "Florinus", ["sat with Polycarp, then left his teaching"], "Eusebius 5.20", RED_TINT)], ch)
    yd, dh = 758, 94
    out += link([(MID[2], yc + ch), (MID[2], yd)], "disputed")
    out += row(yd, [(2, "Hippolytus of Rome", ["exiled AD 235"], "Photius, Library 121", CARD)], dh)

    # Irenaeus's own memory of the chain, in the space beside it.
    qy = 612
    svg, qh = node(COL[0], qy, COL[1] + CW - COL[0], [
        ("Irenaeus remembers Polycarp", "title"),
        ("“I am able to describe the very place in which the blessed Polycarp sat as he discoursed "
         "… and the accounts which he gave of his intercourse with John and with the others who had "
         "seen the Lord.”", "quote"),
        ("Letter to Florinus, in Eusebius, Church History 5.20.6", "ref")],
        fill=EARTH_TINT, stroke=GOLD_EDGE, pad=14)
    out += svg

    # --- panel 2: Alexandria ----------------------------------------------------------------------
    out += banner(W / 2, 884, 400, "THE SCHOOL OF ALEXANDRIA")
    ye, eh = 930, 112
    out += row(ye, [
        (0, "Unnamed elders", ["taught, Clement says, from the apostles"], "Eusebius 5.11.5", BLUE_TINT),
        (1, "Pantaenus", ["led the school about AD 180"], "Eusebius 5.10", CARD),
        (2, "Clement of Alexandria", ["wrote c. 190-215"], "Eusebius 5.11.2", CARD),
        (3, "Origen", ["c. 185-254"], "Eusebius 6.6", CARD)], eh)
    m = ye + eh / 2
    for c, grade in ((0, "reported"), (1, "first"), (2, "reported")):
        out += link([(COL[c] + CW, m), (COL[c + 1], m)], grade)

    yf, fh = 1090, 112
    lane = yf - 24
    # The first-hand line to Gregory runs straight down; the reported ones branch from the lane.
    out += link([(MID[3], lane), (MID[1], lane), (MID[1], yf)], "reported")
    out += link([(MID[2], lane), (MID[2], yf)], "reported")
    out += link([(MID[3], ye + eh), (MID[3], yf)], "first")
    out += row(yf, [
        (3, "Gregory of Pontus", ["wrote his thanks to Origen"], "Panegyric to Origen", CARD),
        (2, "Dionysius of Alexandria", ["bishop from c. 247"], "Eusebius 6.29.5", CARD),
        (1, "Pamphilus", ["learned from Origen’s books; martyred 309"], "Eusebius 6.32.3", CARD),
        (0, "Eusebius of Caesarea", ["wrote the Church History, c. 260-339"], "Eusebius 7.32.25", CARD)], fh)
    out += link([(COL[1], yf + fh / 2), (COL[0] + CW, yf + fh / 2)], "first")

    # --- panel 3: no known teacher ----------------------------------------------------------------
    out += banner(W / 2, 1230, 440, "NO KNOWN LINK TO THE APOSTLES")
    yg, gh = 1272, 96
    out += row(yg, [
        (0, "Justin Martyr", ["led to Christ by an old man"], "Dialogue 3-8", CARD),
        (1, "Tatian", ["left the church after Justin died"], "Irenaeus 1.28.1", RED_TINT),
        (2, "Tertullian", ["of Carthage; later a Montanist"], "Jerome, Lives 53", CARD),
        (3, "Cyprian", ["read him daily: “my master”"], "Jerome, Lives 53", CARD)], gh)
    for c in (0, 2):
        out += link([(COL[c] + CW, yg + gh / 2), (COL[c + 1], yg + gh / 2)], "reported")

    # --- panel 4: other lines ---------------------------------------------------------------------
    out += banner(W / 2, 1404, 400, "OTHER LINES FROM THE APOSTLES")
    out.append(text(W / 2, 1446, "Mostly who led a church next, and seldom who taught whom", 13.5, "middle",
                    fill=MUTED, italic=True))
    for y, h4, people, grades in [
            (1458, 112, [
                (0, "James", ["the Lord’s brother, at Jerusalem"], "Galatians 1:19", GOLD_TINT),
                (1, "Symeon", ["his cousin, led the church next"], "Eusebius 4.22.4", CARD),
                (2, "Philip’s daughters", ["which Philip is disputed"], "Acts 21:9", GOLD_TINT),
                (3, "Papias", ["heard a story from them"], "Eusebius 3.39.9", CARD)], ("reported", "first")),
            (1592, 112, [
                (0, "Paul", ["wrote to them both"], "1 Timothy 1:3; Titus 1:5", GOLD_TINT),
                (1, "Timothy and Titus", ["at Ephesus and in Crete"], "", CARD),
                (2, "Mark", ["Peter calls him “my son”"], "1 Peter 5:13", GOLD_TINT),
                (3, "Annianus", ["followed him at Alexandria"], "Eusebius 2.24", CARD)], ("first", "disputed"))]:
        out += row(y, people, h4)
        for c, grade in zip((0, 2), grades):
            out += link([(COL[c] + CW, y + h4 / 2), (COL[c + 1], y + h4 / 2)], grade)

    # --- panel 5: false claims, deliberately without arrows ---------------------------------------
    out += banner(W / 2, 1728, 440, "LINES CLAIMED BY FALSE TEACHERS", fill=RED)
    out += row(1772, [
        (0, "Basilides", ["claimed Peter, through Glaucias"], "Clement, Stromata 7.17", RED_TINT),
        (1, "Valentinus", ["his followers claimed Paul, through Theudas"], "Stromata 7.17", RED_TINT),
        (2, "The Naassenes", ["claimed James, through Mariamne"], "Hippolytus, Refutation 5.2", RED_TINT),
        (3, "Artemon’s followers", ["claimed all the apostles"], "Eusebius 5.28.3", RED_TINT)], 112)

    svg, _ = closing(1918, "“… entrust these to faithful men who will be qualified to teach others as well.”",
                     "2 Timothy 2:2, BSB", 15)
    out += svg
    out += ["</g>", credit(h), "</svg>"]
    return "\n".join(out)


if __name__ == "__main__":
    path = OUT / "church-fathers-lineage.svg"
    path.write_text(lineage() + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")
