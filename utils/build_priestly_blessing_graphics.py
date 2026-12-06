"""Draw the graphics for docs/content/israel-and-church/the-priestly-blessing.md.

blessing-shape.svg: a relationship plate. The fifteen Hebrew words of Numbers 6:24-26 on a grid read
right to left, so the name of the LORD falls in one column in all three lines, "His face toward you"
sits in the centre of lines two and three, every word ending in -kha ("you") is marked, and the last
word, shalom, stands alone. The counts (3/5/7 words, 15/20/25 consonants) are computed from the
Hebrew drawn on the plate, never typed.

face-and-name.svg: a relationship plate drawn down a line of time. The blessing's two promises, God's
face and God's name, from Moses at Sinai, through Israel's line and the church's, to Revelation 22:4.

The Hebrew is drawn as outlines (lib/outline_text.py), so run from the repo root with:

    uv run --with uharfbuzz --with fonttools python3 utils/build_priestly_blessing_graphics.py
"""

import unicodedata
from pathlib import Path

from lib.larkin import (W, INK, MUTED, CARD, RED, RED_TINT, GOLD_EDGE, GOLD_TINT, BLUE, BLUE_TINT,
                        text, svg_open, heading, credit, closing, arrow, arrow_head, node,
                        key_solid_dashed, banner)
from lib.outline_text import place

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "israel-and-church"

NAME, FACE, TOWARD = "יְהוָה", "פָּנָיו", "אֵלֶיךָ"

# (Hebrew, gloss lines) right to left, as the Hebrew reads. Transliteration and ESV per line below.
LINES = [
    ("Numbers 6:24", [
        ("יְבָרֶכְךָ", ["may He", "bless you"]),
        (NAME, ["the LORD"]),
        ("וְיִשְׁמְרֶךָ", ["and keep", "you"]),
    ], "ye-va-re-khe-KHA a-do-NAI ve-yish-me-RE-kha",
     "“The LORD bless you and keep you;”"),
    ("Numbers 6:25", [
        ("יָאֵר", ["may He", "make shine"]),
        (NAME, ["the LORD"]),
        (FACE, ["His face"]),
        (TOWARD, ["toward", "you"]),
        ("וִיחֻנֶּךָּ", ["and be", "gracious", "to you"]),
    ], "ya-ER a-do-NAI pa-NAV e-LE-kha vi-khu-NE-ka",
     "“the LORD make his face to shine upon you and be gracious to you;”"),
    ("Numbers 6:26", [
        ("יִשָּׂא", ["may He", "lift up"]),
        (NAME, ["the LORD"]),
        (FACE, ["His face"]),
        (TOWARD, ["toward", "you"]),
        ("וְיָשֵׂם", ["and put", "(give)"]),
        ("לְךָ", ["to you"]),
        ("שָׁלוֹם", ["peace"]),
    ], "yis-SA a-do-NAI pa-NAV e-LE-kha ve-ya-SEM le-KHA sha-LOM",
     "“the LORD lift up his countenance upon you and give you peace.”"),
]

COLS = 7
MARGIN = 36
GAP = 6
BOX_W = (W - 2 * MARGIN - GAP * (COLS - 1)) / COLS
BOX_H = 104


WORDS = {1: "once", 2: "twice", 3: "three times", 6: "six times"}


def consonants(word):
    """Letters only: niqqud and other marks (Unicode category M) dropped."""
    return [c for c in word if unicodedata.category(c).startswith("L")]


def ends_in_you(word):
    """The second-person singular suffix: a final kaf (ך) as the last letter."""
    return consonants(word)[-1] == "ך"


def col_x(i):
    """Left edge of column i, counted from the right (column 0 is the rightmost)."""
    return W - MARGIN - BOX_W - i * (BOX_W + GAP)


def word_box(i, y, heb, gloss):
    x = col_x(i)
    fill, stroke, sw = CARD, INK, 1.2
    if heb == NAME:
        fill, stroke, sw = GOLD_TINT, GOLD_EDGE, 2
    elif heb in (FACE, TOWARD):
        fill, stroke, sw = BLUE_TINT, BLUE, 1.6
    elif heb == "שָׁלוֹם":
        fill, stroke, sw = RED_TINT, RED, 2.2
    out = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{BOX_W:.1f}" height="{BOX_H}" rx="5" '
           f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>']
    size = 25
    path, w = place(heb, x + BOX_W / 2, y + 38, size, fill=INK)
    if w > BOX_W - 10:  # the longest words shrink to fit their box
        size = size * (BOX_W - 10) / w
        path, w = place(heb, x + BOX_W / 2, y + 38, size, fill=INK)
    out.append(path)
    gy = y + 62
    for ln in gloss:
        out.append(text(x + BOX_W / 2, gy, ln, 13, "middle"))
        gy += 15
    if ends_in_you(heb):
        out.append(f'<rect x="{x + 6:.1f}" y="{y + BOX_H - 7:.1f}" width="{BOX_W - 12:.1f}" height="4" '
                   f'rx="2" fill="{RED}"/>')
    return out


def blessing_shape():
    words_total = sum(len(ws) for _, ws, _, _ in LINES)
    counts = [(len(ws), sum(len(consonants(h)) for h, _ in ws)) for _, ws, _, _ in LINES]
    you = sum(ends_in_you(h) for _, ws, _, _ in LINES for h, _ in ws)
    names = sum(h == NAME for _, ws, _, _ in LINES for h, _ in ws)

    out = []
    out += heading("The shape of the blessing",
                   f"Numbers 6:24-26: {words_total} Hebrew words in three growing lines")
    y = 122
    out.append(text(W / 2, y, "Hebrew reads from right to left. Each box is one Hebrew word, with its "
                    "meaning beneath.", 14, "middle"))
    ax = W - MARGIN
    out += arrow(ax, y + 22, ax - 120, y + 22, colour=MUTED, width=1.4, head=8)
    out.append(text(ax - 128, y + 26, "start reading here", 13, "end", fill=MUTED, italic=True))
    y += 44

    for n, ((ref, ws, translit, esv), (nw, nc)) in enumerate(zip(LINES, counts), 1):
        out.append(text(W - MARGIN, y + 14, f"LINE {n} · {ref} · {nw} words · {nc} letters", 13,
                        "end", "bold", fill=MUTED, spacing="1"))
        y += 24
        for i, (heb, gloss) in enumerate(ws):
            out += word_box(i, y, heb, gloss)
        y += BOX_H + 22
        out.append(text(W - MARGIN, y, translit, 14, "end", italic=True))
        y += 20
        out.append(text(W - MARGIN, y, esv + " (ESV)", 13.5, "end", fill=MUTED))
        y += 34

    # The key: what each mark means, said for a first-time reader.
    y += 4
    key = [
        (GOLD_TINT, GOLD_EDGE, None,
         f"The name of the LORD (YHWH, read Adonai): the second word of every line, "
         f"{WORDS[names]}. Verse 27: “So shall they put my name upon the people of Israel.”"),
        (BLUE_TINT, BLUE, None,
         "“His face toward you”: the centre of lines two and three."),
        (CARD, INK, RED,
         f"Underlined in red: the word ends in -kha, “you”. Singular, {WORDS[you]}, though the priests spoke it to the whole people."),
        (RED_TINT, RED, None,
         "Shalom, “peace”: the last word, with no “you”. The pattern stops, and the blessing "
         "lands."),
    ]
    for fill, stroke, bar, label in key:
        out.append(f'<rect x="{MARGIN}" y="{y}" width="34" height="22" rx="4" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="1.6"/>')
        if bar:
            out.append(f'<rect x="{MARGIN + 4}" y="{y + 16}" width="26" height="4" rx="2" fill="{bar}"/>')
        rows = [(label, "body")]
        svg, h = rows_block(MARGIN + 46, y + 1, rows, W - 2 * MARGIN - 46)
        out += svg
        y += max(28, h + 10)

    y += 26
    c, ch = closing(y, f"Line by line the blessing grows, {counts[0][0]}, {counts[1][0]}, then "
                       f"{counts[2][0]} words, and comes nearer: from what God does, to His face, "
                       f"to His peace.", "Numbers 6:24-27")
    out += c
    h = int(y + ch + 44)

    desc = ("The priestly blessing of Numbers 6:24-26 laid out in Hebrew on a grid read from right to "
            "left, one box per word with its meaning beneath, the transliteration and the ESV under "
            f"each line. Line one has {counts[0][0]} words and {counts[0][1]} letters, line two "
            f"{counts[1][0]} and {counts[1][1]}, line three {counts[2][0]} and {counts[2][1]}. The "
            f"name of the LORD, shaded gold, is the second word of every line, {names} times, which "
            "the plate links to verse 27, 'So shall they put my name upon the people of Israel'. 'His "
            "face toward you', shaded blue, sits in the centre of lines two and three. Every word "
            f"ending in -kha, 'you', singular, is underlined in red, {you} times. The last word, "
            "shalom, 'peace', shaded red, has no 'you': the pattern stops there. Closing line: the "
            "blessing grows from what God does, to His face, to His peace.")
    head = svg_open(h, "The shape of the priestly blessing", desc)
    return "\n".join(head + out + [credit(h), "</svg>"]) + "\n"


def face_and_name():
    """Two promises, face and name, from Sinai through two peoples to Revelation 22:4."""
    out = []
    out += heading("The face and the name", "The blessing's two promises, followed through Scripture")
    y = 122
    intro = [("The blessing asks for two things: that God would turn His face toward His people, and "
              "that His name would be put on them (Numbers 6:25-27). Follow both from Sinai to the "
              "new Jerusalem.", "body")]
    svg, h = rows_block(MARGIN + 20, y, intro, W - 2 * MARGIN - 40)
    out += svg
    y += h + 18

    full = W - 2 * MARGIN - 80
    fx = (W - full) / 2

    def centre_node(y, rows, fill=CARD, stroke=INK, dashed=False):
        svg, h = node(fx, y, full, rows, fill=fill, stroke=stroke, dashed=dashed, centre=True)
        return svg, h

    svg, h = centre_node(y, [
        ("At Sinai: the face refused, the name proclaimed", "title"),
        ("Moses asks to see God's glory. “You cannot see my face.” God proclaims His name instead: "
         "“The LORD, the LORD, a God merciful and gracious.”", "body"),
        ("Exodus 33:18-20; 34:6", "ref")])
    out += svg
    y += h
    out += arrow(W / 2, y + 2, W / 2, y + 30)
    y += 34
    svg, h = centre_node(y, [
        ("The blessing", "title"),
        ("“The LORD make his face to shine upon you” · “So shall they put my name upon the people "
         "of Israel”", "quote"),
        ("Numbers 6:25-27, spoken by Aaron's sons over Israel", "ref")], fill=GOLD_TINT, stroke=GOLD_EDGE)
    out += svg
    y += h

    # Two lanes.
    lw = 300
    lx, rx = MARGIN + 6, W - MARGIN - 6 - lw
    lc, rc = lx + lw / 2, rx + lw / 2
    out += arrow(W / 2 - 60, y + 2, lc, y + 44)
    out += arrow(W / 2 + 60, y + 2, rc, y + 44)
    y += 50
    out += banner(lc, y, lw - 40, "ISRAEL")
    out += banner(rc, y, lw - 40, "THE CHURCH", fill=BLUE)
    y += 40

    left = [
        ([("The face hidden", "title"),
          ("“I will forsake them and hide my face from them.” The exile.", "body"),
          ("Deuteronomy 31:17", "ref")], False),
        ([("Praying for the face", "title"),
          ("“Restore us, O God; let your face shine, that we may be saved!”", "quote"),
          ("Psalm 80:3, 7, 19", "ref")], False),
        ([("The face turned back", "title"),
          ("“I will not hide my face anymore from them.” A spirit of grace poured out, and they “look "
           "on me, on him whom they have pierced.”", "body"),
          ("Ezekiel 39:29; Zechariah 12:10. When: after the Gentiles are gathered (Acts 15:14-16), "
           "this site's reading", "ref")], True),
        ([("The name on Israel", "title"),
          ("144,000 “from every tribe of the sons of Israel”, with “his Father's name written on their "
           "foreheads.”", "body"),
          ("Revelation 7:4; 14:1", "ref")], False),
    ]
    right = [
        ([("The Priest who blesses", "title"),
          ("Jesus “lifting up his hands... blessed them”, and was taken up while He blessed.", "body"),
          ("Luke 24:50-51", "ref")], False),
        ([("The face shines in Jesus", "title"),
          ("“the light of the knowledge of the glory of God in the face of Jesus Christ.”", "quote"),
          ("2 Corinthians 4:6", "ref")], False),
        ([("A people for His name", "title"),
          ("“God first visited the Gentiles, to take from them a people for his name.”", "quote"),
          ("Acts 15:14", "ref")], False),
        ([("The name on the faithful", "title"),
          ("“I will write on him the name of my God.”", "quote"),
          ("Revelation 3:12", "ref")], False),
    ]
    ly = ry = y
    prev_l = prev_r = None
    for rows, dashed in left:
        if prev_l is not None:
            out += arrow(lc, prev_l + 2, lc, ly - 2)
        svg, h = node(lx, ly, lw, rows, dashed=dashed)
        out += svg
        prev_l = ly + h
        ly += h + 26
    for rows, dashed in right:
        if prev_r is not None:
            out += arrow(rc, prev_r + 2, rc, ry - 2)
        svg, h = node(rx, ry, lw, rows, dashed=dashed, stroke=BLUE)
        out += svg
        prev_r = ry + h
        ry += h + 26
    y = max(ly, ry)
    out += arrow(lc, prev_l + 2, W / 2 - 60, y + 22)
    out += arrow(rc, prev_r + 2, W / 2 + 60, y + 22)
    y += 26
    svg, h = centre_node(y, [
        ("Both, at the end: the face seen, the name written", "title"),
        ("“They will see his face, and his name will be on their foreheads.” The city's gates carry "
         "Israel's twelve tribes; its foundations, the twelve apostles.", "body"),
        ("Revelation 22:4; 21:12-14", "ref")], fill=GOLD_TINT, stroke=GOLD_EDGE)
    out += svg
    y += h + 30
    out += key_solid_dashed(MARGIN + 60, y, "Stated in the text",
                            "The text's promise; its timing is this site's reading")
    y += 52
    c, ch = closing(y, "Moses could not see the face. The blessing asked for it to shine. In the "
                       "new Jerusalem God's servants will see it.", "Exodus 33:20; Numbers 6:25; "
                       "Revelation 22:4")
    out += c
    h = int(y + ch + 44)
    desc = ("A chart following the two promises of the priestly blessing, God's face and God's name. "
            "At Sinai Moses is refused God's face and God proclaims His name (Exodus 33:18-20; 34:6). "
            "The blessing asks for the face to shine and puts the name on Israel (Numbers 6:25-27). "
            "Then two lanes. Israel: the face hidden in exile (Deuteronomy 31:17); the prayer 'let your "
            "face shine' (Psalm 80:3); the face turned back with a spirit of grace poured out, drawn "
            "dashed because its timing after the gathering of the Gentiles is this site's reading "
            "(Ezekiel 39:29; Zechariah 12:10; Acts 15:14-16); the name on 144,000 from the tribes of "
            "Israel (Revelation 7:4; 14:1). The church: Jesus lifts His hands and blesses (Luke "
            "24:50-51); the glory of God in the face of Jesus Christ (2 Corinthians 4:6); a people for "
            "His name from the Gentiles (Acts 15:14); the name written on the faithful (Revelation "
            "3:12). Both lanes meet: 'They will see his face, and his name will be on their foreheads' "
            "(Revelation 22:4), in the city whose gates carry Israel's tribes and foundations the "
            "apostles (Revelation 21:12-14).")
    head = svg_open(h, "The face and the name through Scripture", desc)
    return "\n".join(head + out + [credit(h), "</svg>"]) + "\n"


def rows_block(x, y, rows, width):
    from lib.larkin import rows_svg
    return rows_svg(x, y, rows, width)


DRAWINGS = {
    "blessing-shape": blessing_shape,
    "face-and-name": face_and_name,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in DRAWINGS.items():
        path = OUT / f"{name}.svg"
        path.write_text(draw(), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
