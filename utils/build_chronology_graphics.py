"""Draw the charts for chronology/chronology-anchors.md in the Larkin hand.

    python3 utils/build_chronology_graphics.py

Everything comes from docs/data/chronology.json: the anchor table's rows (date, tier, error bar,
dated_by, witnesses), the five dating_roots, the outside records in artifacts, and the counted spans
in threads. A corrected date is one edit there and a re-run here, and the Prophetic Timeline reads
the same file, so the page, the charts and the timeline cannot drift apart.

- what-dates-what.svg (relationship): the five outside records the rail rests on, each beside the
  rows it dates and the witnesses that bear on them.
- the-rail.svg (sequence): every row on one line of time at a constant scale, with its error bar,
  and the spans Scripture counts across it.
- the-year-of-the-cross.svg (relationship), for chronology/dating-the-cross.md: every Passover of
  Pilate's prefecture with the weekday of 14 Nisan (crucifixion_year.nisan_14, computed by
  utils/compute_nisan_14.py), and each line of evidence placed under the year it favours.
"""

import json
import re
import sys
from pathlib import Path

from lib.larkin import (W, INK, MUTED, PAPER, CARD, RED, BLUE_TINT, EARTH_TINT, GOLD_TINT, RED_TINT,
                        GOLD_EDGE, HALO, text, svg_open, heading, credit, arrow_head, esc, banner, card)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "content" / "assets" / "img" / "chronology"
DATA = json.loads((ROOT / "docs" / "data" / "chronology.json").read_text(encoding="utf-8"))
ROWS = sorted(DATA["anchor_table"], key=lambda r: r["n"])
ROOTS = DATA["dating_roots"]
RECORDS = {a["id"]: a for a in DATA["artifacts"] + DATA["anchors"]}
EPOCH_BC = -next(e["am0_gregorian"] for e in DATA["epochs"] if e["id"] == "genealogy")
EXODUS_BC = -next(m["gregorian_year"] for m in DATA["milestones"] if m["id"] == "exodus_early_date")

# One tint per root, so the two charts colour the same stretch of history the same way.
ROME_TINT = "#e4ece1"
ROOT_TINT = {"assyria": BLUE_TINT, "babylon": EARTH_TINT, "persia": GOLD_TINT, "greece": RED_TINT,
             "rome": ROME_TINT}


def year_label(g):
    return f"{-g} BC" if g < 0 else f"AD {g}"


def astro(g):
    """BC/AD (no year zero) to a continuous year number for placing on a scale."""
    return g + 1 if g < 0 else g


def am(g):
    return EPOCH_BC + g if g < 0 else EPOCH_BC + g - 1


def width_of(s, size):
    return len(s) * size * 0.52


def wrap(s, size, width):
    words, lines, cur = s.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if width_of(trial, size) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    return lines + [cur] if cur else lines


def short_name(record_id):
    label = RECORDS[record_id]["label"]
    label = re.split(r"[:(]", label)[0].strip()
    return re.sub(r"^The ", "", label)


def tier_glyph(x, y, tier, r=4.2):
    if tier == "Fixed":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{INK}"/>'
    if tier == "Anchored":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
    return (f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r}" height="{2 * r}" fill="{PAPER}" '
            f'stroke="{INK}" stroke-width="1.4" stroke-dasharray="2.5 2"/>')


def error_range(row):
    """(earliest, latest) BC/AD year the row's error bar allows."""
    err, g = row["error"], row["gregorian_year"]
    m = re.fullmatch(r"±(\d+)", err)
    if m:
        return g - int(m.group(1)), g + int(m.group(1))
    if err == "0":
        return g, g
    m = re.fullmatch(r"(AD )?(\d+)-(\d+)( BC)?", err)
    a, b = int(m.group(2)), int(m.group(3))
    return (-a, -b) if m.group(4) else (a, b)


def thread(tid):
    return next(t for t in DATA["threads"] if t["id"] == tid)


def event_year(eid):
    for key in ("anchor_table", "milestones", "anchors"):
        for e in DATA[key]:
            if e["id"] == eid and e.get("gregorian_year") is not None:
                return e["gregorian_year"]
    raise KeyError(eid)


def tier_legend(x, y):
    out = []
    for i, (tier, label) in enumerate((("Fixed", "Fixed: computable, or a record naming the event"),
                                       ("Anchored", "Anchored: a stated interval from a fixed point"),
                                       ("Bracketed", "Bracketed: held between two dated points"))):
        yy = y + i * 20
        out.append(tier_glyph(x + 5, yy - 4, tier))
        out.append(text(x + 18, yy, label, 13))
    return out


# --- what dates what -----------------------------------------------------------------------------

def what_dates_what():
    LX, LW = 28, 206          # the root panel
    RX = LX + LW + 16         # the rows
    ROW, WIT = 19, 14
    top = 128
    body = []

    # The elastic zone hangs from the first band: Solomon's temple counted back to the Exodus and
    # the Genesis chain counted back to AM 0. Dashed, because the text's intervals place it.
    ez_h = 62
    body.append(f'<rect x="{LX}" y="{top}" width="{W - 2 * LX}" height="{ez_h}" rx="6" fill="{CARD}" '
                f'stroke="{INK}" stroke-width="1.3" stroke-dasharray="6 4"/>')
    body.append(text(W / 2, top + 22, f"Counted back from row 1: the Exodus in {EXODUS_BC} BC (1 Kings 6:1's 480 years)",
                     14, "middle", "bold"))
    body.append(text(W / 2, top + 42, f"and creation in {EPOCH_BC} BC, AM 0 (Genesis 5 and 11). The elastic zone, on Genealogy and Times.",
                     13, "middle", fill=MUTED, italic=True))
    y = top + ez_h + 26
    body.append(f'<path d="M{W / 2} {y - 2} V{top + ez_h + 4}" stroke="{INK}" stroke-width="1.4"/>')
    body.append(arrow_head(W / 2, top + ez_h + 4, -90))

    for root in ROOTS:
        rows = [r for r in ROWS if r["dated_by"] == root["id"]]
        heights = [ROW + (WIT if r.get("witnesses") else 0) for r in rows]
        lines = wrap(root["record"], 13.5, LW - 20)
        sky = wrap(root["sky"] or "Year-by-year lists; no eclipse needed", 12, LW - 34)
        panel_h = max(sum(heights) + 14, 52 + 17 * len(lines) + 15 * len(sky) + 10)
        tint = ROOT_TINT[root["id"]]
        body.append(f'<rect x="{LX}" y="{y}" width="{W - 2 * LX}" height="{panel_h}" rx="6" fill="{tint}" '
                    f'stroke="{INK}" stroke-width="1"/>')
        body.append(f'<rect x="{LX}" y="{y}" width="{LW}" height="{panel_h}" rx="6" fill="{CARD}" '
                    f'stroke="{INK}" stroke-width="1.4"/>')
        body.append(text(LX + 12, y + 24, root["label"].upper(), 15, weight="bold", spacing="1.5"))
        ty = y + 46
        for ln in lines:
            body.append(text(LX + 12, ty, ln, 13.5))
            ty += 17
        ty += 4
        if root["sky"]:
            # An eclipsed disc marks a date the sky fixes.
            body.append(f'<circle cx="{LX + 19}" cy="{ty - 4}" r="7" fill="{GOLD_EDGE}"/>')
            body.append(f'<circle cx="{LX + 23}" cy="{ty - 6}" r="6.2" fill="{CARD}"/>')
        for ln in sky:
            body.append(text(LX + 34, ty, ln, 12, fill=MUTED, italic=True))
            ty += 15
        ry = y + 7
        for r, h in zip(rows, heights):
            cy = ry + ROW / 2 + 1
            body.append(tier_glyph(RX + 6, cy - 4, r["tier"]))
            body.append(text(RX + 18, cy, f"{r['n']}", 12, fill=MUTED))
            body.append(text(RX + 40, cy, year_label(r["gregorian_year"]), 13, weight="bold"))
            body.append(text(RX + 106, cy, r["label"], 13))
            if r.get("witnesses"):
                wit = " · ".join(f"{short_name(w['id'])} ({w['job']})" for w in r["witnesses"])
                body.append(text(RX + 106, cy + WIT - 1, wit, 11.5, fill=MUTED, italic=True))
            ry += h
        y += panel_h + 12

    legend_y = y + 18
    body += tier_legend(LX + 4, legend_y)
    body.append(f'<circle cx="{LX + 430}" cy="{legend_y - 4}" r="7" fill="{GOLD_EDGE}"/>')
    body.append(f'<circle cx="{LX + 434}" cy="{legend_y - 6}" r="6.2" fill="{PAPER}"/>')
    body.append(text(LX + 446, legend_y, "Fixed by the sky", 13))
    body.append(text(LX + 422, legend_y + 20, "(fix) dates it · (check) another", 12, fill=MUTED, italic=True))
    body.append(text(LX + 422, legend_y + 36, "route · (confirm) names it, no year", 12, fill=MUTED, italic=True))
    h = legend_y + 80

    n_fixed = sum(r["tier"] == "Fixed" for r in ROWS)
    desc = (f"Five outside records, from the top: "
            + "; ".join(f"{r['label']}, dated by {r['record']}"
                        + (f" and fixed by {r['sky']}" if r['sky'] else "")
                        + f", which dates rows {', '.join(str(x['n']) for x in ROWS if x['dated_by'] == r['id'])}"
                        for r in ROOTS)
            + f". {n_fixed} of the {len(ROWS)} rows are Fixed. Above them all, dashed, the elastic zone "
            f"counted back from row 1: the Exodus in {EXODUS_BC} BC and creation in {EPOCH_BC} BC. "
            "Each row lists the witnesses that bear on it and the job each does.")
    out = svg_open(h, "What dates what", desc)
    out += heading("What dates what", "Five outside records, and the rows each one dates")
    out += body
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# --- the rail ------------------------------------------------------------------------------------

def the_rail():
    START, END = -1000, 40
    TOP = 250
    S = 1.25                     # pixels per year
    AXIS = 236
    LABEL_X = 284

    def yof(g):
        return TOP + (astro(g) - astro(START)) * S

    bottom = yof(END)
    body = []

    # Bands: each root's stretch of history, from the first row it dates.
    starts = []
    for root in ROOTS:
        first = min(r["gregorian_year"] for r in ROWS if r["dated_by"] == root["id"])
        starts.append((root, first))
    for i, (root, first) in enumerate(starts):
        y0 = yof(START) if i == 0 else yof(first) - 6
        y1 = bottom if i == len(starts) - 1 else yof(starts[i + 1][1]) - 6
        body.append(f'<rect x="22" y="{y0:.1f}" width="{W - 44}" height="{y1 - y0:.1f}" '
                    f'fill="{ROOT_TINT[root["id"]]}" opacity="0.75"/>')
        body.append(text(32, y0 + 20, root["label"].upper(), 12.5, weight="bold", spacing="1.5"))

    # Centuries.
    for g in range(START, END, 100):
        if g == 0:
            continue
        y = yof(g)
        body.append(f'<path d="M{AXIS - 8} {y:.1f} H{AXIS}" stroke="{INK}" stroke-width="1"/>')
        body.append(text(AXIS - 12, y + 4, year_label(g), 11, "end", fill=MUTED, extra=HALO))
    body.append(f'<path d="M{AXIS} {yof(START):.1f} V{bottom:.1f}" stroke="{INK}" stroke-width="2"/>')

    # The spans Scripture counts across the rail: a red bar the text counts, dashed where the
    # placement is this site's reading or contested.
    spans = [("seventy_years_exile", 176), ("seventy_years_temple", 196), ("seventy_weeks", 176),
             ("daniel_8_14_days", 196)]
    for k, (tid, x) in enumerate(spans, 1):
        t = thread(tid)
        y0, y1 = yof(event_year(t["events"][0])), yof(event_year(t["events"][-1]))
        dash = "" if t["certainty"] == "stated" else ' stroke-dasharray="6 3"'
        body.append(f'<path d="M{x} {y0:.1f} V{y1:.1f}" stroke="{RED}" stroke-width="3"{dash}/>')
        body.append(f'<path d="M{x - 5} {y0:.1f} H{x + 5} M{x - 5} {y1:.1f} H{x + 5}" stroke="{RED}" stroke-width="1.5"/>')
        body += span_key(x - 14, y0 + 8, k)

    # Rows: the error bar on the axis, and a label pushed clear of its neighbours.
    placed = []
    gap = 16
    for r in ROWS:
        want = yof(r["gregorian_year"])
        y = max(want, placed[-1][1] + gap) if placed else want
        placed.append((r, y))
    overflow = placed[-1][1] - (bottom + 30)
    if overflow > 0:
        # Pull the tail back up so the last label stays inside the frame.
        fixed = []
        limit = bottom + 30
        for r, y in reversed(placed):
            y = min(y, limit)
            fixed.append((r, y))
            limit = y - gap
        placed = list(reversed(fixed))
    for r, ly in placed:
        g = r["gregorian_year"]
        lo, hi = error_range(r)
        y, ylo, yhi = yof(g), yof(lo), yof(hi)
        if r["tier"] == "Bracketed":
            body.append(f'<path d="M{AXIS} {ylo:.1f} V{yhi:.1f}" stroke="{GOLD_EDGE}" stroke-width="7" '
                        f'stroke-dasharray="3 2" opacity="0.9"/>')
        elif yhi - ylo > 0:
            body.append(f'<path d="M{AXIS} {ylo:.1f} V{yhi:.1f}" stroke="{GOLD_EDGE}" stroke-width="7" opacity="0.9"/>')
        body.append(tier_glyph(AXIS, y, r["tier"], r=3.6))
        body.append(f'<path d="M{AXIS + 6} {y:.1f} L{LABEL_X - 24} {y:.1f} L{LABEL_X - 8} {ly - 4:.1f}" '
                    f'fill="none" stroke="{MUTED}" stroke-width="0.6"/>')
        body.append(text(LABEL_X - 4, ly, f"{r['n']}", 11, "end", fill=MUTED))
        body.append(text(LABEL_X, ly, year_label(g), 12.5, weight="bold"))
        body.append(text(LABEL_X + 62, ly, f"{r['label']}  {r['error'] if r['error'] != '0' else '±0'}", 12.5))

    # The elastic zone above the rail, counted back from row 1.
    body.append(f'<rect x="40" y="134" width="{W - 80}" height="62" rx="6" fill="{CARD}" stroke="{INK}" '
                f'stroke-width="1.3" stroke-dasharray="6 4"/>')
    body.append(text(W / 2, 158, f"Above the rail: the Exodus, {EXODUS_BC} BC, 480 years before row 1 (1 Kings 6:1)",
                     13.5, "middle", "bold"))
    body.append(text(W / 2, 178, f"and creation, {EPOCH_BC} BC, AM 0, counted back through Genesis 5 and 11",
                     13, "middle", fill=MUTED, italic=True))
    body.append(f'<path d="M{AXIS} {yof(START) - 4:.1f} V202" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    body.append(arrow_head(AXIS, 202, -90))

    legend_y = bottom + 74
    body += tier_legend(40, legend_y)
    key_y = legend_y + 84
    body.append(text(40, key_y - 22, "The spans Scripture counts, beside the line:", 13, weight="bold"))
    for k, (tid, _) in enumerate(spans, 1):
        t = thread(tid)
        g0, g1 = event_year(t["events"][0]), event_year(t["events"][-1])
        body += span_key(48, key_y - 4, k)
        line = (f"{t['label']}, {year_label(g0)} to {year_label(g1)}"
                + (f": {t['span_label']}" if t.get("span_label") else "") + f" ({t['refs']})")
        for j, ln in enumerate(wrap(line, 12.5, W - 120)):
            body.append(text(62, key_y + j * 16, ln, 12.5, fill=INK if j == 0 else INK))
        key_y += 16 * len(wrap(line, 12.5, W - 120)) + 6
    body.append(f'<path d="M420 {legend_y - 10} V{legend_y + 6}" stroke="{GOLD_EDGE}" stroke-width="7"/>')
    body.append(text(434, legend_y, "Error bar, to scale", 13))
    body.append(f'<path d="M420 {legend_y + 12} V{legend_y + 28}" stroke="{RED}" stroke-width="3"/>')
    body.append(text(434, legend_y + 24, "A span the text counts", 13))
    body.append(f'<path d="M420 {legend_y + 34} V{legend_y + 50}" stroke="{RED}" stroke-width="3" stroke-dasharray="6 3"/>')
    body.append(text(434, legend_y + 46, "Dashed: this site's reading, or contested", 13))
    h = key_y + 40

    within = sum(1 for r in ROWS if (lambda lo_hi: lo_hi[1] - lo_hi[0] <= 2)(error_range(r)) and r["tier"] != "Bracketed")
    desc = ("A line of time from 1000 BC at the top to AD 40 at the bottom, 1.25 units a year, with every "
            f"row of the anchor table on it: {len(ROWS)} rows, each drawn as Fixed (solid), Anchored "
            "(hollow) or Bracketed (dashed range), with its error bar to scale. "
            f"{within} rows carry a year or less. Bands mark the five outside records that date each stretch: "
            + ", ".join(r["label"] for r in ROOTS) + ". Red bars beside the line are the spans Scripture counts: "
            + "; ".join(f"{thread(t)['label']} ({year_label(event_year(thread(t)['events'][0]))} to "
                        f"{year_label(event_year(thread(t)['events'][-1]))})" for t, _ in spans)
            + f". Above the line, dashed, the Exodus in {EXODUS_BC} BC and creation in {EPOCH_BC} BC, "
            "counted back from row 1.")
    out = svg_open(h, "The rail", desc)
    out += heading("The rail", "Forty-one anchors from Solomon's temple to the cross, to scale")
    out += body
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


def span_key(x, y, k):
    """A numbered red disc tying a span bar to its line in the key."""
    return [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{PAPER}" stroke="{RED}" stroke-width="1.2"/>',
            text(x, y + 4, str(k), 10.5, "middle", "bold", fill=RED)]


# --- the year of the cross -----------------------------------------------------------------------

def the_year_of_the_cross():
    cy = DATA["crucifixion_year"]
    years = cy["nisan_14"]
    lines_ = [ln for ln in cy["lines"] if ln["id"] != "weekday"]
    sieve = next(ln for ln in cy["lines"] if ln["id"] == "weekday")
    by_year = {r["year"]: r for r in years}
    ministry = event_year("anchor_39")  # Luke 3:1: no Passover before John began to preach counts
    col = {"ad30": 200, "ad33": 520, "neither": 360}
    cand = {"ad30": 30, "ad33": 33}
    width = {ln["id"]: 300 if ln["favours"] == "neither" else 280 for ln in lines_}
    body = {ln["id"]: [ln["label"]] + (wrap(ln["note"], 13, width[ln["id"]] - 20) if ln.get("note") else [])
            for ln in lines_}
    rows_h = sum(10 + 17 * (len(body[ln["id"]]) + 1) + 16 for ln in lines_)
    h = 340 + rows_h + 150
    out = svg_open(h, "The year of the cross",
                   "The eleven Passovers of Pilate's prefecture with the weekday of 14 Nisan, the two "
                   "Fridays that remain, and each line of evidence under the year it favours.")
    out += heading("The year of the cross", "Every Passover of Pilate's prefecture, sifted")

    # The eleven Passovers.
    x0, cw, top = 40, 640 / len(years), 130
    for i, r in enumerate(years):
        x = x0 + i * cw
        live = r["friday"] and r["year"] > ministry - 1
        early_out = r["friday"] and not live
        fill = GOLD_TINT if live else (EARTH_TINT if early_out else CARD)
        dash = ' stroke-dasharray="4 3"' if early_out else ""
        ink = INK if r["friday"] else MUTED
        out.append(f'<rect x="{x + 2:.1f}" y="{top}" width="{cw - 4:.1f}" height="66" rx="4" fill="{fill}" '
                   f'stroke="{INK if r["friday"] else MUTED}" stroke-width="{1.8 if live else 1}"{dash}/>')
        out.append(text(x + cw / 2, top + 18, f"AD {r['year']}", 13, "middle", "bold", fill=ink))
        out.append(text(x + cw / 2, top + 35, r["weekday"][:3], 12.5, "middle", "bold" if r["friday"] else None, fill=ink))
        out.append(text(x + cw / 2, top + 50, " ".join(r["date"].split()[:1] + [r["date"].split()[1][:3]]), 11.5, "middle", fill=ink))
        # A marginal crescent can move the feast a day; show it wherever that touches a Friday.
        alts = [r[k] for k in ("early_crescent", "late_crescent") if r[k]]
        if r["friday"] and alts:
            out.append(text(x + cw / 2, top + 62, " · ".join(f"or {a['weekday'][:3]} {a['date'].split()[0]}" for a in alts),
                            9.5, "middle", fill=MUTED, italic=True))
        if early_out:
            out.append(text(x + cw / 2, top + 82, "before", 10, "middle", fill=RED, italic=True))
            out.append(text(x + cw / 2, top + 94, "Luke 3:1", 10, "middle", fill=RED, italic=True))
    out.append(text(W / 2, top - 10, "14 Nisan in each year, from the first crescent seen at Jerusalem; \u201cor\u201d: a crescent seen a night early or late", 11.5,
                    "middle", fill=MUTED, italic=True))

    # The first sieve, and the two Fridays that come through it.
    sy = top + 112
    out.append(f'<path d="M40 {sy} H680" stroke="{INK}" stroke-width="1" stroke-dasharray="1 4" stroke-linecap="round"/>')
    out += banner(W / 2, sy - 13, 250, sieve["label"].upper(), size=12.5)
    out.append(text(680, sy + 20, sieve["refs"], 12, "end", fill=MUTED, italic=True))
    head_y = sy + 48
    for key, yr in cand.items():
        i = next(k for k, r in enumerate(years) if r["year"] == yr)
        fx = x0 + i * cw + cw / 2
        out.append(f'<path d="M{fx:.1f} {top + 66} V{sy - 16} M{fx:.1f} {sy + 12} C{fx:.1f} {head_y - 10} {col[key]} {head_y - 24} {col[key]} {head_y - 4}" '
                   f'fill="none" stroke="{GOLD_EDGE}" stroke-width="1.6"/>')
        out.append(arrow_head(col[key], head_y, 90, fill=GOLD_EDGE))
        r = by_year[yr]
        out += banner(col[key], head_y + 2, 200, f"AD {yr} · {r['weekday'].upper()} {r['date'].upper()}", size=12)

    # Each line of evidence, under the year it favours; AD 30's answer beside it.
    y = head_y + 52
    for x in (col["ad30"], col["ad33"]):
        out.append(f'<path d="M{x} {y - 14} V{y + rows_h - 16}" stroke="{MUTED}" stroke-width="0.8" stroke-dasharray="2 4"/>')
    for ln in lines_:
        fav = ln["favours"]
        w = width[ln["id"]]
        cx = col[fav]
        c, ch = card(cx - w / 2, y, w, body[ln["id"]], ln["refs"], dashed=ln["weight"] == "not used", size=13)
        out += c
        if ln["weight"] in ("rests", "supports"):
            out.append(f'<circle cx="{cx - w / 2 - 12:.1f}" cy="{y + 13}" r="5" '
                       f'fill="{INK if ln["weight"] == "rests" else PAPER}" stroke="{INK}" stroke-width="1.4"/>')
        if ln.get("rival_needs"):
            other = col["ad30"] if fav == "ad33" else col["ad33"]
            for k, row in enumerate(wrap(f"AD 30 needs {ln['rival_needs']}", 12.5, 250)):
                out.append(text(other, y + 20 + k * 16, row, 12.5, "middle", fill=MUTED, italic=True))
        y += ch + 16

    # The verdict, and what stands against it.
    v = cy["verdict"]
    out += banner(col["ad33"], y + 6, 230, f"{v['date'].upper()} AD {v['year']}", fill=RED, size=13)
    out.append(text(col["ad33"], y + 52, "the verdict", 12.5, "middle", fill=RED, italic=True))
    out.append(text(col["ad30"], y + 24, "the strongest case against", 13, "middle", fill=MUTED, italic=True))

    # Key.
    ky = y + 84
    out.append(f'<circle cx="50" cy="{ky - 4}" r="5" fill="{INK}" stroke="{INK}" stroke-width="1.4"/>')
    out.append(text(62, ky, "the verdict rests on it", 13))
    out.append(f'<circle cx="230" cy="{ky - 4}" r="5" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>')
    out.append(text(242, ky, "supports it", 13))
    out.append(f'<rect x="350" y="{ky - 14}" width="34" height="18" rx="3" fill="{CARD}" stroke="{INK}" stroke-width="1.2" stroke-dasharray="5 4"/>')
    out.append(text(392, ky, "weighed, and not used", 13))
    out.append(text(40, ky + 26, "Dates computed by utils/compute_nisan_14.py; see crucifixion_year in chronology.json.",
                    11, fill=MUTED, italic=True))
    out.append(credit(h))
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# Plates that replaced mermaid charts in combined-timeline.md and world-population-...md.
# Dates come from chronology.json (the anchor rows, the Exodus milestone) and from the generated
# genealogy variants (each tradition's creation year), never retyped.
# ---------------------------------------------------------------------------------------------

import math  # noqa: E402

from lib.larkin import (GOLD, BLUE, node, arrow, arrow_path, closing, rows_svg, key_solid_dashed)  # noqa: E402
from lib.pictos import pict  # noqa: E402

GENERATED = ROOT / "docs" / "data" / "genealogy" / "generated"
TRADITIONS = [("mt", "Masoretic"), ("sp", "Samaritan"), ("lxx", "Septuagint")]
CREATION_BC = {t: json.loads((GENERATED / f"{t}.json").read_text(encoding="utf-8"))["creation_bc"]
               for t, _ in TRADITIONS}
ANCHOR = {r["id"]: r["gregorian_year"] for r in DATA["anchor_table"]}
# Abram 75 at the call (Genesis 12:4) and 430 years from the call to the Exodus (Galatians 3:17):
# every tradition inherits this year, which is why it is the hinge.
ABRAHAM_BC = EXODUS_BC + 430 + 75
SPRING = "#7a5a36"


def _finish(body, h, title, desc):
    h += 18  # room for the credit line under the last element
    return "\n".join(svg_open(h, title, desc) + body + [credit(h), "</svg>"]) + "\n"


def _spring_path(x0, x1, y, amp=9, pitch=12):
    n = max(2, int((x1 - x0) / pitch))
    step = (x1 - x0) / n
    pts = [f"M{x0:.1f} {y}"] + [f"L{x0 + (k + 0.5) * step:.1f} {y + (amp if k % 2 else -amp)}" for k in range(n)]
    return " ".join(pts) + f" L{x1:.1f} {y}"


def elastic_and_rigid():
    out = heading("Elastic, Then Rigid", "Why the timeline has two zones")
    y = 116
    x0, x1 = 50, W - 40
    start, end = -5600, 100

    def X(g):
        return x0 + (astro(g) - astro(start)) / (astro(end) - astro(start)) * (x1 - x0)

    # the scale
    out.append(f'<path d="M{x0} {y + 270} H{x1}" stroke="{INK}" stroke-width="1"/>')
    for g in range(-5500, 1, 500):
        out.append(f'<path d="M{X(g):.1f} {y + 266} V{y + 274}" stroke="{INK}" stroke-width="1"/>')
        if g % 1000 == 0 or g == -500:
            out.append(text(X(g), y + 290, year_label(g) if g else "AD 1", 11.5, "middle", fill=MUTED))
    ab = X(-ABRAHAM_BC)
    out.append(f'<rect x="{x0}" y="{y}" width="{ab - x0:.1f}" height="250" fill="{EARTH_TINT}" opacity="0.6"/>')
    out.append(f'<rect x="{ab:.1f}" y="{y}" width="{x1 - ab:.1f}" height="250" fill="{BLUE_TINT}" opacity="0.6"/>')
    out.append(text((x0 + ab) / 2, y + 22, "ELASTIC", 15, "middle", "bold", fill=SPRING, spacing="2"))
    out.append(text((x0 + ab) / 2, y + 40, "the count varies by manuscript", 12.5, "middle", italic=True, fill=SPRING))
    out.append(text((ab + x1) / 2, y + 22, "RIGID", 15, "middle", "bold", fill=BLUE, spacing="2"))
    out.append(text((ab + x1) / 2, y + 40, "fixed by datable anchors", 12.5, "middle", italic=True, fill=BLUE))
    # three springs, one per tradition, each drawn from its own creation year to Abraham
    for k, (t, name) in enumerate(TRADITIONS):
        sy = y + 78 + k * 46
        cx_ = X(-CREATION_BC[t])
        out.append(f'<path d="{_spring_path(cx_, ab, sy)}" fill="none" stroke="{SPRING}" stroke-width="2" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<circle cx="{cx_:.1f}" cy="{sy}" r="5" fill="{PAPER}" stroke="{SPRING}" stroke-width="2"/>')
        out.append(text(cx_ - 8, sy - 10, f"{name} · {CREATION_BC[t]} BC", 12, "start" if cx_ < 160 else "end",
                        weight="bold", fill=SPRING))
    # the hinge at Abraham, and the rod from there to Christ
    out.append(f'<path d="M{ab:.1f} {y + 60} V{y + 250}" stroke="{INK}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    rod_y = y + 170
    out.append(f'<rect x="{ab:.1f}" y="{rod_y - 6}" width="{X(33) - ab:.1f}" height="12" rx="3" fill="{BLUE}"/>')
    out.append(f'<circle cx="{ab:.1f}" cy="{rod_y}" r="9" fill="{GOLD}" stroke="{GOLD_EDGE}" stroke-width="2"/>')
    out.append(text(ab, y + 262, f"Abraham · {ABRAHAM_BC} BC", 12, "middle", "bold"))
    rod_marks = [(-EXODUS_BC, "Exodus"), (ANCHOR["anchor_01"], "Temple"), (ANCHOR["anchor_12"], "Exile"),
                 (ANCHOR["anchor_41"], "Christ")]
    for k, (g, name) in enumerate(rod_marks):
        px = X(g)
        out.append(f'<circle cx="{px:.1f}" cy="{rod_y}" r="4" fill="{PAPER}"/>')
        ly = rod_y + (26 if k % 2 == 0 else 58)
        anchor = "end" if k == len(rod_marks) - 1 else "middle"
        lx_ = px + (6 if anchor == "end" else 0)
        out.append(f'<path d="M{px:.1f} {rod_y + 6} V{ly - 13}" stroke="{BLUE}" stroke-width="0.8"/>')
        out.append(text(lx_, ly, name, 12, anchor, "bold", fill=BLUE))
        out.append(text(lx_, ly + 14, year_label(g), 11, anchor, fill=MUTED))
    # the eclipse that pins it, and the arrow working backward
    ex = X(ANCHOR["anchor_07"])
    out.append(pict("eclipse", ex, y + 84, 40))
    out.append(text(ex, y + 120, f"{-ANCHOR['anchor_07']} BC eclipse", 12, "middle", "bold"))
    out.append(text(ex, y + 134, "Assyrian eponym list", 11, "middle", italic=True, fill=MUTED))
    out.append(f'<path d="M{ex:.1f} {y + 140} V{rod_y - 8}" stroke="{RED}" stroke-width="1.8"/>')
    out += arrow_path([(ex - 20, y + 64), (ab + 14, y + 64)], colour=RED, width=1.8)
    out.append(text((ex + ab) / 2, y + 58, "anchors it by working backward", 11.5, "middle", italic=True, fill=RED))
    y += 320
    lines, nh = rows_svg(W / 2, y, [
        ("Above Abraham the years come only from the fathers' ages in Genesis 5 and 11, and the manuscripts "
         "disagree about them. From Abraham on, the Bur-Sagale eclipse turns the Assyrian list into fixed years, "
         "and Scripture's own intervals carry them back to him.", "muted")], W - 90, "middle")
    out += lines
    y += nh + 34
    return _finish(out, y, "Elastic, then rigid",
                   "A timeline at scale from 5600 BC to AD 100. Left of Abraham is the elastic zone: three springs, "
                   f"one per manuscript tradition, run from creation (Masoretic {CREATION_BC['mt']} BC, Samaritan "
                   f"{CREATION_BC['sp']} BC, Septuagint {CREATION_BC['lxx']} BC) to Abraham in {ABRAHAM_BC} BC, "
                   "where all agree. Right of him is the rigid zone: a rod through the Exodus, Solomon's temple, the "
                   f"exile and Christ, pinned by the eclipse of {-ANCHOR['anchor_07']} BC in the Assyrian eponym "
                   "list, which anchors everything by working backward.")


SPINE = [
    # (zone, pictogram, title, line)
    ("elastic", "tree_garden", "Creation", "Adam and Eve"),
    ("elastic", "ark_boat", "The Flood", "eight survive, six of childbearing age"),
    ("elastic", "tower", "Babel", "the seventy clans scatter"),
    ("hinge", "tent_stars", "Abraham", f"every tradition agrees on {ABRAHAM_BC} BC"),
    ("rigid", "sea_parted", "The Exodus", "Israel leaves Egypt"),
    ("rigid", "temple", "Solomon", "the first temple begun"),
    ("rigid", "broken_wall", "The exile", "Jerusalem falls, then the return"),
    ("rigid", "lampstand7", "Antiochus", "the temple desecrated and rededicated"),
    ("rigid", "tomb_open", "Christ", "crucified and raised"),
    ("since", "people", "The church age", "running now"),
]


def the_spine():
    out = heading("The Spine", "Order first, dates second: no tradition disputes the sequence")
    y = 136
    sx = 150
    step = 74
    colours = {"elastic": SPRING, "hinge": GOLD_EDGE, "rigid": BLUE, "since": MUTED}
    labels = {"elastic": ("ELASTIC", "the order is firm, the dates are not"),
              "hinge": ("THE HINGE", ""), "rigid": ("RIGID", "anchored to datable events"), "since": ("SINCE", "")}
    ys = [y + k * step for k in range(len(SPINE))]
    # the joins: a spring through the elastic stretch, a rod through the rigid
    for k in range(len(SPINE) - 1):
        z0, z1 = SPINE[k][0], SPINE[k + 1][0]
        a, b = ys[k] + 26, ys[k + 1] - 26 + step * 0
        if z0 == "elastic" or (z0 == "elastic" and z1 == "hinge"):
            pts = " ".join(f"L{sx + (8 if j % 2 else -8)} {a + (j + 0.5) * (ys[k + 1] - 26 - a) / 6:.1f}" for j in range(6))
            out.append(f'<path d="M{sx} {a} {pts} L{sx} {ys[k + 1] - 26}" fill="none" stroke="{SPRING}" stroke-width="2.2"/>')
        elif z1 == "since":
            out.append(f'<path d="M{sx} {a} V{ys[k + 1] - 26}" stroke="{MUTED}" stroke-width="3" stroke-dasharray="5 4"/>')
        else:
            out.append(f'<rect x="{sx - 5}" y="{a}" width="10" height="{ys[k + 1] - 26 - a}" fill="{BLUE}"/>')
    prev_zone = None
    for (zone, icon, title, line), cy in zip(SPINE, ys):
        c = colours[zone]
        dashed = zone == "elastic"
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        out.append(f'<rect x="{sx - 34}" y="{cy - 26}" width="68" height="52" rx="16" fill="{PAPER}" stroke="{c}" '
                   f'stroke-width="{2.6 if zone == "hinge" else 1.8}"{dash}/>')
        out.append(pict(icon, sx, cy, 40))
        out.append(f'<path d="M{sx + 34} {cy} H{sx + 56}" stroke="{c}" stroke-width="1.2"/>')
        s, h = node(sx + 56, cy - 24, 360, [(title, "title"), (line, "body")], dashed=dashed, stroke=c, min_h=48,
                    fill=GOLD_TINT if zone == "hinge" else CARD)
        out += s
        if zone != prev_zone:
            lab, sub = labels[zone]
            out.append(text(W - 40, cy - 6, lab, 13, "end", "bold", fill=c, spacing="1.5"))
            if sub:
                out += [text(W - 40, cy + 10 + 14 * i, part, 11.5, "end", italic=True, fill=MUTED)
                        for i, part in enumerate(wrap(sub, 11.5, 140))]
        prev_zone = zone
    y = ys[-1] + 60
    out += key_solid_dashed(W / 2 - 230, y, "Dated by outside anchors", "Order firm, dates vary by text")
    y += 50
    return _finish(out, y, "The spine",
                   "The order of events, which no manuscript tradition disputes, drawn as a spine. The elastic "
                   "stretch, joined by a spring and dashed because its dates vary: creation, Adam and Eve; the "
                   "Flood, eight survive and six of childbearing age; Babel, the seventy clans scatter. The hinge: "
                   f"Abraham, on whose year, {ABRAHAM_BC} BC, every tradition agrees. The rigid stretch, joined by a "
                   "rod: the Exodus; Solomon and the first temple; the exile and return; Antiochus, the temple "
                   "desecrated and rededicated; Christ, crucified and raised. Since then, the church age.")


def elastic_lengths():
    out = heading("How Long Is the Elastic Zone?", "Creation to Abraham's birth, in years, by manuscript")
    y = 124
    lengths = [(name, CREATION_BC[t] - ABRAHAM_BC, CREATION_BC[t]) for t, name in TRADITIONS]
    top = max(v for _, v, _ in lengths)
    scale_max = math.ceil(top / 500) * 500
    x0, x1 = 150, W - 90
    bar_h, gap = 46, 30

    def X(v):
        return x0 + v / scale_max * (x1 - x0)

    for v in range(0, scale_max + 1, 500):
        out.append(f'<path d="M{X(v):.1f} {y - 6} V{y + 3 * (bar_h + gap)}" stroke="{MUTED}" stroke-width="0.6" '
                   f'stroke-dasharray="2 4"/>')
        out.append(text(X(v), y + 3 * (bar_h + gap) + 16, f"{v:,}", 11.5, "middle", fill=MUTED))
    for k, (name, v, cbc) in enumerate(lengths):
        by = y + k * (bar_h + gap)
        out.append(text(x0 - 12, by + 22, name, 14, "end", "bold"))
        out.append(text(x0 - 12, by + 38, f"from {cbc} BC", 11.5, "end", italic=True, fill=MUTED))
        out.append(f'<rect x="{x0}" y="{by}" width="{X(v) - x0:.1f}" height="{bar_h}" rx="4" fill="{EARTH_TINT}" '
                   f'stroke="{SPRING}" stroke-width="1.4"/>')
        out.append(f'<path d="{_spring_path(x0 + 6, X(v) - 6, by + bar_h / 2, amp=13, pitch=14)}" fill="none" '
                   f'stroke="{SPRING}" stroke-width="1.6"/>')
        out.append(text(X(v) + 8, by + 29, f"{v:,}", 15, weight="bold"))
    y += 3 * (bar_h + gap) + 44
    mt, sp, lxx = (v for _, v, _ in lengths)
    lines, nh = rows_svg(W / 2, y, [
        (f"Every bar ends at Abraham, {ABRAHAM_BC} BC. The Septuagint's chain is {lxx / sp:.2f} times the "
         f"Samaritan's and {lxx / mt:.2f} times the Masoretic's. Which preserves the older figures is a "
         "text-critical question, not an arithmetical one.", "muted")], W - 90, "middle")
    out += lines
    y += nh + 34
    return _finish(out, y, "How long is the elastic zone",
                   "Years from creation to Abraham's birth in each manuscript tradition, drawn as stretched springs "
                   "on one scale: " + "; ".join(f"{n} {v:,} years, from {c} BC" for n, v, c in lengths) +
                   f". Every bar ends at Abraham in {ABRAHAM_BC} BC.")


# ---- world population ----------------------------------------------------------------------------
# The study's population anchors (its "Population anchors" list and its log-scale table). The
# biblical figures are the text's; the pre-Flood one is a model; the modern ones are demographers'.
# (BC year as negative, people, what kind of figure, title, line)
POPULATION = [
    (-3959, 2, "text", "Adam and Eve", "2 people", "a"),
    (-2304, 100e6, "model", "Eve of the Flood", "modelled 100 million; band 30-900 million; no biblical figure", "a"),
    (-2303, 8, "text", "The Flood", "8 survive, 6 of childbearing age", "a"),
    (-2202, None, "text", "Peleg born", "“in his days the earth was divided”", "b"),
    (-2103, None, "model", "Babel", "the seventy clans scatter (placed c. 200 years after the Flood)", "b"),
    (-1951, None, "text", "Abraham born", "", "b"),
    (-1446, 2e6, "text", "The Exodus", "about 2 million leave Egypt, from 603,550 fighting men", "c"),
    (-975, 1.3e6, "text", "David's census", "1.3 million fighting men (c. 975 BC)", "c"),
    (1, 300e6, "estimate", "Christ", "world about 300 million", "c"),
    (1800, 1e9, "estimate", "AD 1800", "1 billion", "d"),
    (1950, 2.5e9, "estimate", "AD 1950", "2.5 billion", "d"),
    (2026, 8.2e9, "estimate", "AD 2026", "8.2 billion", "d"),
]
STAGES = {"a": "Creation to the Flood", "b": "The Flood to Abraham", "c": "Abraham to Christ", "d": "Christ to now"}
POP_ICON = {"Adam and Eve": "tree_garden", "Eve of the Flood": "people", "The Flood": "ark_boat",
            "Peleg born": "globe", "Babel": "tower", "Abraham born": "tent_stars", "The Exodus": "sea_parted",
            "David's census": "crown", "Christ": "cross", "AD 1800": "people", "AD 1950": "people",
            "AD 2026": "globe"}


def _am(g):
    return am(g)


def population_anchors():
    out = heading("Population Anchors", "From two people to eight billion, by the biblical chronology")
    y = 116
    cur = None
    bar_x, bar_w = W - 40 - 200, 200
    for g, n, kind, title, line, stage in POPULATION:
        if stage != cur:
            out += banner(W / 2, y, 300, STAGES[stage].upper(), size=12.5)
            y += 40
            cur = stage
        when = f"AM {_am(g)} · {year_label(g)}"
        rows = [(f"{title}", "title"), (when, "ref")] + ([(line, "body")] if line else [])
        s, h = node(40, y, bar_x - 52, rows, icon=POP_ICON[title], icon_size=34, dashed=kind == "model")
        out += s
        if n:
            lg = math.log10(n)
            mid = y + h / 2
            out.append(f'<rect x="{bar_x}" y="{mid - 7}" width="{bar_w}" height="14" rx="3" fill="none" stroke="{MUTED}" '
                       f'stroke-width="0.6" stroke-dasharray="2 3"/>')
            colour = {"text": GOLD_EDGE, "model": SPRING, "estimate": BLUE}[kind]
            dash = ' stroke-dasharray="4 3"' if kind == "model" else ""
            out.append(f'<rect x="{bar_x}" y="{mid - 7}" width="{bar_w * lg / 10:.1f}" height="14" rx="3" '
                       f'fill="{colour}" opacity="{0.35 if kind == "model" else 0.8}" stroke="{colour}"{dash}/>')
            label = f"{n:,.0f}" if n < 1e6 else (f"{n / 1e9:g} billion" if n >= 1e9 else f"{n / 1e6:g} million")
            out.append(text(bar_x + bar_w, mid - 11, label, 11.5, "end", "bold", fill=colour))
        y += h + 10
    y += 6
    out.append(text(bar_x + bar_w / 2, y + 4, "bars: powers of ten, 1 to 10 billion", 11, "middle", italic=True,
                    fill=MUTED))
    y += 22
    out.append(f'<rect x="60" y="{y}" width="16" height="12" fill="{GOLD_EDGE}" opacity="0.8"/>')
    out.append(text(82, y + 11, "Scripture's figure", 12.5))
    out.append(f'<rect x="230" y="{y}" width="16" height="12" fill="{SPRING}" opacity="0.35" stroke="{SPRING}" '
               f'stroke-dasharray="4 3"/>')
    out.append(text(252, y + 11, "a model, no biblical figure", 12.5))
    out.append(f'<rect x="440" y="{y}" width="16" height="12" fill="{BLUE}" opacity="0.8"/>')
    out.append(text(462, y + 11, "demographers' estimate", 12.5))
    y += 44
    return _finish(out, y, "Population anchors",
                   "The population anchors on the biblical (Masoretic) chronology, each with its AM year and "
                   "Gregorian date and, where there is a figure, a bar in powers of ten. " +
                   "; ".join(f"{t}, AM {_am(g)}, {year_label(g)}" + (f", {l}" if l else "")
                             for g, n, k, t, l, s in POPULATION) + ". The pre-Flood figure is a model and drawn dashed.")


# (year, log10 of world population, modelled?) from the study's log-scale table
CURVE = [(-3959, 0.3, False), (-2959, 4.6, True), (-2304, 8.0, True), (-2303, 0.8, False), (-2103, 4.0, True),
         (-1951, 4.7, True), (-1446, 6.7, True), (-975, 7.5, True), (1, 8.5, False), (1200, 8.7, False),
         (1800, 9.0, False), (1950, 9.4, False), (2026, 9.9, False)]


def population_curve():
    out = heading("The Shape of the Curve", "World population on a log scale, years to scale")
    y = 120
    x0, x1, ph = 86, W - 40, 340
    g0, g1 = -4000, 2100

    def X(g):
        return x0 + (astro(g) - astro(g0)) / (astro(g1) - astro(g0)) * (x1 - x0)

    def Y(v):
        return y + ph - v / 10 * ph

    for v in range(0, 11, 2):
        out.append(f'<path d="M{x0} {Y(v):.1f} H{x1}" stroke="{MUTED}" stroke-width="0.5" stroke-dasharray="2 4"/>')
        label = {0: "1", 2: "100", 4: "10,000", 6: "1 million", 8: "100 million", 10: "10 billion"}[v]
        out.append(text(x0 - 8, Y(v) + 4, label, 11, "end", fill=MUTED))
    for g in range(-4000, 2001, 1000):
        out.append(f'<path d="M{X(g):.1f} {y + ph} V{y + ph + 6}" stroke="{INK}"/>')
        out.append(text(X(g), y + ph + 20, year_label(g) if g else "AD 1", 11.5, "middle", fill=MUTED))
    out.append(f'<path d="M{x0} {y} V{y + ph} H{x1}" stroke="{INK}" stroke-width="1.2" fill="none"/>')
    # the Flood: the one place the curve falls
    fx = X(-2303)
    out.append(f'<rect x="{fx - 3:.1f}" y="{y}" width="6" height="{ph}" fill="{WATER_TINT}"/>')
    out.append(text(fx + 8, y + 16, "the Flood: eight survive", 12, weight="bold", fill=BLUE))
    pts = [(X(g), Y(v), m) for g, v, m in CURVE]
    for (xa, ya, ma), (xb, yb, mb) in zip(pts, pts[1:]):
        modelled = ma or mb
        out.append(f'<path d="M{xa:.1f} {ya:.1f} L{xb:.1f} {yb:.1f}" stroke="{SPRING if modelled else RED}" '
                   f'stroke-width="2.4"{" stroke-dasharray=\"6 4\"" if modelled else ""}/>')
    for (g, v, m), (px, py, _) in zip(CURVE, pts):
        out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.6" fill="{PAPER if m else RED}" stroke="{SPRING if m else RED}" '
                   f'stroke-width="1.6"/>')
    for g, label, dx, dy in ((-3959, "Adam and Eve", 8, -8), (-1446, "Exodus", -8, -10), (1, "Christ", -6, -12),
                             (2026, "8.2 billion", -8, -8)):
        v = next(v for gg, v, _ in CURVE if gg == g)
        out.append(text(X(g) + dx, Y(v) + dy, label, 12, "start" if dx > 0 else "end", "bold"))
    y += ph + 44
    kx = W / 2 - 250
    out.append(f'<path d="M{kx} {y + 8} H{kx + 34}" stroke="{RED}" stroke-width="2.4"/>')
    out.append(f'<circle cx="{kx + 17}" cy="{y + 8}" r="3.6" fill="{RED}"/>')
    out.append(text(kx + 44, y + 13, "Scripture's figure, or historians' estimate", 12.5))
    kx += 320
    out.append(f'<path d="M{kx} {y + 8} H{kx + 34}" stroke="{SPRING}" stroke-width="2.4" stroke-dasharray="6 4"/>')
    out.append(f'<circle cx="{kx + 17}" cy="{y + 8}" r="3.6" fill="{PAPER}" stroke="{SPRING}" stroke-width="1.6"/>')
    out.append(text(kx + 44, y + 13, "the study's model", 12.5))
    y += 40
    lines, nh = rows_svg(W / 2, y, [
        ("Steep at the front, nearly flat through the middle, steep again at the end. A log scale, because an axis "
         "that shows 8 billion cannot also show six.", "muted")], W - 90, "middle")
    out += lines
    y += nh + 34
    return _finish(out, y, "The shape of the curve",
                   "World population on a log scale against years drawn to scale, from 3959 BC to AD 2026, on the "
                   "Masoretic chronology. Two people at creation; a modelled pre-Flood rise to about 100 million "
                   "(dashed); the fall to eight at the Flood in 2303 BC; a steep recovery through Babel, Abraham "
                   "and the Exodus to about 5 million (modelled), about 300 million at Christ, then nearly flat to "
                   "AD 1800 and steep again to 8.2 billion in AD 2026.")


WATER_TINT = "#d7e3ee"

# Cumulative births by era, billions: PRB's deep-time model and the biblical model. The two agree from
# AD 1 by construction (the study keeps PRB's benchmarks from there).
BIRTHS = [("Before AD 1", 55.0, 10.4), ("AD 1-1200", 26.6, 26.6), ("1200-1750", 16.0, 16.0),
          ("1750-1900", 7.0, 7.0), ("1900-2026", 13.1, 13.1)]
ALIVE = 8.2


def births_ever():
    out = heading("How Many Have Ever Lived?", "Cumulative births, billions: deep time against the biblical span")
    y = 128
    totals = [sum(b[1] for b in BIRTHS), sum(b[2] for b in BIRTHS)]
    top = 125
    base = y + 420
    col_w = 150
    cols = [(150, "PRB", "190,000 years", 1), (420, "Biblical model", "5,985 years", 2)]
    tints = ["#c9b994", BLUE_TINT, "#e4ece1", GOLD_TINT, RED_TINT]

    def H(v):
        return v / top * 420

    for v in range(0, top + 1, 25):
        out.append(f'<path d="M100 {base - H(v):.1f} H{W - 60}" stroke="{MUTED}" stroke-width="0.5" stroke-dasharray="2 4"/>')
        out.append(text(92, base - H(v) + 4, str(v), 11, "end", fill=MUTED))
    for (x, name, span, idx), total in zip(cols, totals):
        yy = base
        for k, row in enumerate(BIRTHS):
            v = row[idx]
            hh = H(v)
            out.append(f'<rect x="{x}" y="{yy - hh:.1f}" width="{col_w}" height="{hh:.1f}" fill="{tints[k]}" '
                       f'stroke="{INK}" stroke-width="1"/>')
            if hh > 16:
                out.append(text(x + col_w / 2, yy - hh / 2 + 5, f"{v:g}", 13, "middle", "bold"))
            yy -= hh
        out.append(text(x + col_w / 2, yy - 26, f"~{total:.0f} billion", 16, "middle", "bold"))
        out.append(text(x + col_w / 2, yy - 10, f"{ALIVE / total:.1%} alive today", 12, "middle", italic=True, fill=MUTED))
        out.append(text(x + col_w / 2, base + 20, name, 14, "middle", "bold"))
        out.append(text(x + col_w / 2, base + 36, span, 12, "middle", italic=True, fill=MUTED))
    # the key, era by era, beside the bars
    kx = 330
    for k, row in enumerate(BIRTHS):
        ky = base - 24 - k * 24
        out.append(f'<rect x="{kx}" y="{ky}" width="14" height="14" fill="{tints[k]}" stroke="{INK}" stroke-width="0.8"/>')
        out.append(text(kx + 20, ky + 11.5, row[0], 11.5))
    # where they differ
    d = BIRTHS[0][1] - BIRTHS[0][2]
    out.append(f'<path d="M{cols[0][0] + col_w + 4} {base - H(BIRTHS[0][1]):.1f} H{cols[1][0] - 4}" stroke="{RED}" '
               f'stroke-width="1.2" stroke-dasharray="4 3"/>')
    y = base + 60
    lines, nh = rows_svg(W / 2, y, [
        (f"Only the pre-Christian block differs, by {d:.0f} billion births. Compressing 190,000 years to 5,985 "
         "removes a third of all births, not 99%: births are made by population, not by duration.", "muted")],
        W - 90, "middle")
    out += lines
    y += nh + 34
    return _finish(out, y, "How many have ever lived",
                   "Two stacked columns of cumulative births in billions. The Population Reference Bureau's "
                   f"190,000-year model totals about {totals[0]:.0f} billion; the biblical model of 5,985 years about "
                   f"{totals[1]:.0f} billion. By era: " + "; ".join(f"{e} {a:g} against {b:g}" for e, a, b in BIRTHS) +
                   f". The two agree from AD 1 by construction; only the block before AD 1 differs, by {d:.0f} "
                   "billion.")


CHARTS = {"what-dates-what": what_dates_what, "the-rail": the_rail, "the-year-of-the-cross": the_year_of_the_cross,
          "elastic-and-rigid": elastic_and_rigid, "the-spine": the_spine, "elastic-lengths": elastic_lengths,
          "population-anchors": population_anchors, "population-curve": population_curve,
          "births-ever": births_ever}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or CHARTS:
        (OUT / f"{name}.svg").write_text(CHARTS[name](), encoding="utf-8")
        print("wrote", OUT / f"{name}.svg")


if __name__ == "__main__":
    main()
