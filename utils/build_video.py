"""Turn a one-minute comic into a voiced motion comic.

The comic's own panels are animated layer by layer, the Scripture is spoken in character voices, and
the narration is the study's own sentences. A video is a script in docs/data/videos/<slug>.toml beside
its comic in docs/data/comics/<slug>.toml; the skill that writes one is
.claude/skills/comic-video/SKILL.md, and the script format is its script.md.

    python3 utils/build_video.py <slug>            # -> build/video/<slug>/ (page, soundtrack, subtitles, transcript)
    python3 utils/build_video.py --assess <slug>   # the scorecard for that build: engaging, clear, useful
    uv run --with playwright python utils/video/sheet.py <slug>     # one frame per card, to look at
    uv run --with playwright python utils/video/capture.py <slug>   # -> build/video/<slug>/<slug>.mp4

Each panel is drawn as separate layers by wrapping four renderer functions at run time
(utils/lib/comic.py itself is unchanged), so every figure and bubble sits exactly where the static
comic puts it. Voices are set in docs/data/videos/voices.toml and spoken by the workers in
utils/video/, which run in the environments under $VIDEO_TTS_ROOT (default ~/comfy-projects/tts; see
the skill's voices.md). build/video/ is gitignored: MP4s and audio stay out of the repo.
"""
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))
from lib import comic as lib  # noqa: E402
from lib import larkin  # noqa: E402
import build_comics  # noqa: E402

SRC = ROOT / "docs" / "data" / "videos"
OUT = ROOT / "build" / "video"
CACHE = OUT / "cache"
HERE = ROOT / "utils" / "video"
TTS_ROOT = Path(os.environ.get("VIDEO_TTS_ROOT", Path.home() / "comfy-projects" / "tts"))
SITE = "the-way.lewy.au"
lib.STRICT = False  # layout faults are collected in lib.PROBLEMS and fail the assessment instead

# ---- drawing one part of a panel at a time ----------------------------------------------------------------
MODE = {"figs": None, "marks": set(), "bubbles": None, "caption": True, "scene": True}
_fig_i, _bub_i = [-1], [-1]
_orig = {k: getattr(lib, k) for k in ("figure", "emanata", "bubble", "caption", "flame_jet", "_inset")}


def _figure(*a, **k):
    _fig_i[0] += 1
    svg, head = _orig["figure"](*a, **k)
    return (svg if MODE["figs"] is None or _fig_i[0] in MODE["figs"] else ""), head


def _emanata(*a, **k):
    return _orig["emanata"](*a, **k) if _fig_i[0] in MODE["marks"] else ""


def _bubble(text_, x, y, w, target=None, *a, **k):
    out, h = _orig["bubble"](text_, x, y, w, target, *a, **k)
    if x == 0 and y == 0 and target is None:  # draw_panel's measuring call
        return out, h
    _bub_i[0] += 1
    return (out if MODE["bubbles"] is None or _bub_i[0] in MODE["bubbles"] else []), h


def _flame_jet(*a, **k):
    # A fire bubble is drawn in place of a speech bubble, so it takes the next bubble number.
    _bub_i[0] += 1
    return _orig["flame_jet"](*a, **k) if MODE["bubbles"] is None or _bub_i[0] in MODE["bubbles"] else ""


def _inset(*a, **k):
    # The inset is scenery (drawn once, in the base layer), but its box still steers bubble placement.
    svg, box = _orig["_inset"](*a, **k)
    return (svg if MODE["scene"] else []), box


def _caption(*a, **k):
    out, h = _orig["caption"](*a, **k)
    return (out if MODE["caption"] else []), h


lib.figure, lib.emanata, lib.bubble, lib.caption, lib.flame_jet, lib._inset = _figure, _emanata, _bubble, _caption, _flame_jet, _inset
lib.SCENES["none"] = lambda w, h, sky, gid, **kw: []


def draw(i, box, p, *, figs=None, marks=(), bubbles=None, caption=True, scene=True, frame=True):
    """Draw panel i, or only some of it. With scene=False everything that belongs to the panel rather
    than to one figure or bubble is left out (backdrop, props, reference, name tags, focus lines, haze,
    the flashback tint, the inset), so it is drawn once, in the base layer, not stacked in every layer."""
    MODE.update(figs=figs, marks=set(marks), bubbles=bubbles, caption=caption, scene=scene)
    _fig_i[0] = _bub_i[0] = -1
    q = dict(p)
    if not scene:
        q.update(scene="none", props=[], ref="", grade=None, spotlight=None, badge=None, burst=None, flashback=False)
        # A figure taken up in a cloud keeps its cloud: it goes in that figure's own layer.
        cast, n = [], 0
        for e in p.get("cast", []):
            mine = set(range(n, n + len(list(lib._expand_cast([e])))))
            n += len(mine)
            cast.append({k: v for k, v in e.items() if k != "tag" and (k != "in_cloud" or (figs and mine & set(figs)))})
        q["cast"] = cast
    out = lib.draw_panel(i, box, dict(q, _no_number=True, _num=i + 1, _letter=14.5, _caption=14))
    MODE.update(figs=None, marks=set(), bubbles=None, caption=True, scene=True)
    if not scene:
        # The horizon haze is drawn whenever a figure stands far off; keep only the base layer's.
        out = [re.sub(r'<defs><linearGradient id="haze[^"]*".*?</linearGradient></defs><rect [^>]*fill="url\(#haze[^"]*\)"/>', "", x)
               for x in out]
    if not frame:
        closes = [k for k, s in enumerate(out) if s == "</g>"]
        out = out[: closes[-2] + 1] + ["</g>"]
    return "\n".join(out)


# ---- the BSB check ------------------------------------------------------------------------------------------
def words(s):
    # An apostrophe inside a word stays ("Ezekiel's"); one at its edge is a quotation mark (the BSB opens
    # nested speech with ‘, as at Daniel 4:14) and goes, or "‘Cut" would never match "Cut".
    toks = re.sub(r"[^\w\s']", " ", lib.plain(s).translate(str.maketrans("’‘", "''")).lower()).split()
    return [t for t in (w.strip("'") for w in toks) if t]


NEGATIONS = {"not", "no", "never", "nor", "neither", "none", "nothing", "without", "cannot", "nobody", "nowhere"}


def check_bsb(ref, text):
    """Check a line against the BSB of ref. Returns ("quoted", []) when its words run unbroken there, or
    ("condensed", dropped) when they appear in order with at most two gaps, where dropped is every word
    left out between the first and last word kept. A gap may never drop a negation: a condensed line
    that loses "not" says the opposite of the verse. Anything else stops the build."""
    db = sqlite3.connect(f"file:{ROOT / 'references/build/out/bible-text.db'}?mode=ro", uri=True)
    verse = " ".join(r[0] for o, c, a, z in build_comics.verses(ref) for r in db.execute(
        "select text from verses where work_id='berean-bsb' and book=? and chapter=? and verse between ? and ? order by verse",
        (o, c, a, z)))
    have, want = words(verse), words(text)
    n = len(want)
    if any(have[i:i + n] == want for i in range(len(have) - n + 1)):
        return "quoted", []
    best = None
    for start in (i for i, w in enumerate(have) if w == want[0]):
        pos = [start]
        for w in want[1:]:
            nxt = next((j for j in range(pos[-1] + 1, len(have)) if have[j] == w), None)
            if nxt is None:
                break
            pos.append(nxt)
        else:
            kept = set(pos)
            dropped = [have[j] for j in range(pos[0], pos[-1] + 1) if j not in kept]
            gaps = sum(1 for a, b in zip(pos, pos[1:]) if b > a + 1)
            if best is None or (gaps, len(dropped)) < best[0]:
                best = ((gaps, len(dropped)), dropped)
    if best is None:
        raise SystemExit(f"{ref}: not BSB wording: {text!r}\n  BSB: {verse}")
    (gaps, _), dropped = best
    if gaps > 2 or NEGATIONS & set(dropped):
        why = f"drops {sorted(NEGATIONS & set(dropped))}" if NEGATIONS & set(dropped) else f"{gaps} gaps (at most 2)"
        raise SystemExit(f"{ref}: condensed too far, {why}: {text!r}\n  BSB: {verse}")
    return "condensed", dropped


# ---- voices -------------------------------------------------------------------------------------------------
VOICES = tomllib.loads((SRC / "voices.toml").read_text(encoding="utf-8"))
REF_TEXT = ("The kingdom of heaven is like treasure hidden in a field. When a man found it, he hid it again, and in his "
            "joy he went and sold all he had and bought that field. Again, the kingdom of heaven is like a merchant in search of fine pearls.")
JOBS = {"kokoro": [], "chatterbox": []}


def _key(*parts):
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12]


def voice_of(who):
    v = VOICES["voice"]
    return v.get(who) or (v["woman"] if who == "woman" else v["man"])


def speak(who, text, lang="en"):
    """Queue one spoken line; return the WAV it will be written to."""
    v = voice_of(who)
    if lang == "en":
        out = CACHE / f"kokoro_{_key(v['voice'], v['speed'], text)}.wav"
        JOBS["kokoro"].append({"out": str(out), "text": text, "voice": v["voice"], "speed": v["speed"]})
        return out
    # Greek and Hebrew: Chatterbox, cloned from this character's English voice so they sound the same.
    ref = CACHE / f"ref_{v['voice'].replace(',', '+')}.wav"
    JOBS["kokoro"].append({"out": str(ref), "text": REF_TEXT, "voice": v["voice"], "speed": 0.95})
    o = VOICES["original"]
    out = CACHE / f"chatterbox_{_key(v['voice'], lang, o['cfg_weight'], o['exaggeration'], text)}.wav"
    JOBS["chatterbox"].append({"out": str(out), "text": text, "lang": lang, "ref": str(ref), "cfg_weight": o["cfg_weight"],
                               "exaggeration": o["exaggeration"], "max_s": 1.2 + 0.2 * len(text)})
    return out


def speak_all():
    CACHE.mkdir(parents=True, exist_ok=True)
    for engine, venv in (("kokoro", ".venv-kokoro"), ("chatterbox", ".venv")):
        jobs = list({j["out"]: j for j in JOBS[engine] if not Path(j["out"]).exists()}.values())
        if jobs:
            (CACHE / f"{engine}_jobs.json").write_text(json.dumps(jobs, ensure_ascii=False))
            r = subprocess.run([str(TTS_ROOT / venv / "bin" / "python"), str(HERE / f"speak_{engine}.py"), str(CACHE / f"{engine}_jobs.json")],
                               capture_output=True, text=True)
            print(r.stdout, end="")
            if r.returncode:
                raise SystemExit(f"the {engine} worker failed ({TTS_ROOT / venv}):\n{r.stderr[-3000:]}")


def seconds(wav):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                                capture_output=True, text=True, check=True).stdout)


# ---- the cards ------------------------------------------------------------------------------------------------
def thread_xs(texts, fw, size=88, gap=180):
    """Centres for the original-language words on a thread card: 420 apart, or further where a long word
    (μακροθύμησον) would run into its neighbour, the row centred on the card."""
    half = [larkin.width_of(t, size, True) / 2 for t in texts]
    xs = [0.0]
    for i in range(1, len(texts)):
        xs.append(xs[-1] + max(420, half[i - 1] + half[i] + gap))
    shift = fw / 2 - (xs[0] + xs[-1]) / 2
    return [x + shift for x in xs]


def after_rows(text, fw, size=38):
    """The study's sentence under the panels, wrapped to the card so a long one never runs off its edges."""
    return larkin.wrap(text, size, fw - 160, bold=True)


class Film:
    """The cards, the layers the player animates, and each card's steps in order.

    A card is {id, svg, steps, min_text}; a step is {pop?, say?, pulse?, talk?, panel?, hold?, ...};
    a say is {who, text, kind, lang, ref, wav}. kind says where the words come from, which the
    assessment checks: scripture (a bubble, BSB-checked), original (a Greek or Hebrew word), comic (the
    comic's own caption or thread line, checked when the comic was drawn), narration (must be the
    study's sentence), row (a contrast row describing the verses), title, point, question. min_text is the smallest lettering on the card in
    pixels, for the assessment's legibility check."""

    def __init__(self, comic, script, fw, fh):
        self.comic, self.script, self.fw, self.fh = comic, script, fw, fh
        self.cards, self.layers = [], []
        rows = lib.LAYOUTS[comic["layout"]] if isinstance(comic["layout"], str) else comic["layout"]
        self.headers = comic.get("headers", [])
        # The same boxes the comic draws, header_row included (headers over a later row).
        head_space = (40 if self.headers else 0) + (16 if comic.get("subheaders") else 0)
        header_row = comic.get("header_row", 0)
        self.boxes, _ = lib.panel_boxes(rows, 108 + (head_space if header_row == 0 else 0),
                                        {header_row: head_space} if header_row else None)
        self.col_of = [c for row in rows for c in range(len(row) - 1)]
        # The panels the column banners stand over: rows from header_row on with one panel per header.
        # A full-width setting or verdict panel in the same comic plays without a banner.
        self.headed, k = set(), 0
        for r, row in enumerate(rows):
            for _ in row[1:]:
                if self.headers and r >= header_row and len(row) - 1 == len(self.headers):
                    self.headed.add(k)
                k += 1

    def layer(self, lid, svg, kind):
        self.layers.append({"id": lid, "kind": kind})
        return f'<g id="{lid}" class="layer">{svg}</g>'

    @staticmethod
    def say(who, text, kind, lang="en", ref=None, shown=None):
        return {"who": who, "text": text, "kind": kind, "lang": lang, "ref": ref, "shown": shown or text, "wav": speak(who, text, lang)}

    def title(self, n, b):
        c = self.comic
        svg = "".join(larkin.heading(c["title"], c.get("subtitle", ""), y=0, size=26))
        s = 2.4 if self.fw > self.fh else 2.0
        self.cards.append({"id": "title", "min_text": 13 * s,
                           "svg": f'<g transform="translate({self.fw / 2 - 360 * s} {self.fh / 2 - 30}) scale({s})">{svg}</g>',
                           "steps": [{"say": self.say("narrator", self.script["title_speak"], "title")}]})

    def chapter(self, n, b):
        fw, fh = self.fw, self.fh
        cid = f"ch{n}"
        svg = f'<g transform="translate({fw / 2} {fh * 0.36})">{lib.PROPS[b["emblem"]](0, 0, b.get("emblem_scale", 5.5))}</g>'
        svg += self.layer(f"{cid}_t", larkin.text(fw / 2, fh * 0.52, b["title"], 64, "middle", "bold"), "step")
        rows = lib.fit(b["line"], min(1300, fw - 160), 34)[0]
        svg += self.layer(f"{cid}_l", "".join(larkin.text(fw / 2, fh * 0.62 + 48 * k, r, 34, "middle", italic=True, fill=lib.MUTED)
                                              for k, r in enumerate(rows)), "step")
        self.cards.append({"id": cid, "chapter": b["title"], "svg": svg, "min_text": 34, "steps": [
            {"pop": f"{cid}_t", "hold": 0.6},
            {"pop": f"{cid}_l", "say": self.say("narrator", b["line"], "narration")}]})

    def thread(self, n, b):
        k = b["panel"]
        sp = self.script["panel"][k]
        fw, fh = self.fw, self.fh
        parts, steps = [], []
        xs = thread_xs([wd["text"] for wd in sp["words"]], fw)
        for i, wd in enumerate(sp["words"]):
            cx = xs[i]
            g = (larkin.text(cx, fh * 0.4, wd["text"], 88, "middle", "bold")
                 + larkin.text(cx, fh * 0.4 + 62, wd["translit"], 34, "middle", italic=True, fill=lib.MUTED)
                 + larkin.text(cx, fh * 0.4 + 112, f'“{wd["gloss"]}”', 32, "middle"))
            parts.append(self.layer(f"t{k}_w{i}", g, "step"))
            steps.append({"pop": f"t{k}_w{i}", "say": self.say("narrator", wd["text"], "original", lang=wd["lang"],
                                                               shown=f'{wd["text"]} ({wd["translit"]}), “{wd["gloss"]}”')})
        bw = len(sp["line"]) * 15.5 + 60
        y = fh * 0.4 + 200
        pill = (f'<rect x="{fw / 2 - bw / 2:.1f}" y="{y:.1f}" width="{bw:.1f}" height="64" rx="32" fill="{lib.GOLD}" stroke="{lib.GOLD_EDGE}" stroke-width="2.5"/>'
                + larkin.text(fw / 2, y + 42, sp["line"], 28, "middle", "bold"))
        parts.append(self.layer(f"t{k}_line", pill, "step"))
        steps.append({"pop": f"t{k}_line", "say": self.say("narrator", sp["speak"], "comic", shown=sp["line"])})
        lang = {"el": "Greek", "he": "Hebrew"}[sp["words"][0]["lang"]]
        note = larkin.text(fw / 2, fh - 50, f"{lang} read with its modern pronunciation", 26, "middle", italic=True, fill=lib.MUTED)
        self.cards.append({"id": f"t{n}", "svg": "".join(parts) + note, "steps": steps, "min_text": 26})

    def panel_layers(self, k):
        """Every layer of panel k, in page coordinates, plus its spoken steps."""
        p, box = self.comic["panel"][k], self.boxes[k]
        x, y, w, h = box
        cast = list(lib._expand_cast(p.get("cast", [])))
        parts = [self.layer(f"p{k}_base", draw(k, box, p, figs=set(), bubbles=set(), caption=False), "base")]
        walkers = []
        for j, c in enumerate(cast):
            lid = f"p{k}_fig{j}"
            if c.get("look") and c.get("stance") == "walk":
                # A figure walking out of the story: drawn plain and with its look, crossfaded as it goes.
                plain = dict(p, cast=[dict(e, look=None) if e is c else e for e in p.get("cast", [])])
                parts.append(self.layer(f"{lid}_plain", draw(k, box, plain, figs={j}, bubbles=set(), caption=False, scene=False, frame=False), "figure"))
                walkers.append(lid)
            parts.append(self.layer(lid, draw(k, box, p, figs={j}, bubbles=set(), caption=False, scene=False, frame=False), "figure"))
            if c.get("marks"):
                parts.append(self.layer(f"p{k}_mark{j}", draw(k, box, p, figs=set(), marks={j}, bubbles=set(), caption=False, scene=False, frame=False), "mark"))
        steps = [{"pop": f"p{k}_mark{j}", "hold": 0.45} for j, c in enumerate(cast) if c.get("marks")]
        if p.get("caption"):
            parts.append(self.layer(f"p{k}_cap", draw(k, box, p, figs=set(), bubbles=set(), scene=False, frame=False), "caption"))
            steps.append({"pop": f"p{k}_cap", "say": self.say("narrator", p["caption"], "comic")})
        on_stage = {c.get("id", c["who"]): f"p{k}_fig{j}" for j, c in enumerate(cast)}
        for j, b in enumerate(p.get("say", [])):
            lid = f"p{k}_say{j}"
            parts.append(self.layer(lid, draw(k, box, p, figs=set(), bubbles={j}, caption=False, scene=False, frame=False), "bubble"))
            if b.get("style") == "fire":
                steps.append({"pop": lid, "hold": 1.2})
                continue
            steps.append({"pop": lid, "pulse": lid, "talk": on_stage.get(b["by"]),
                          "say": self.say(b["by"], lib.plain(b["text"]), "scripture", ref=p["ref"])})
        for pr in p.get("props", []):
            if pr["what"] == "hoard":
                parts.append(self.layer(f"p{k}_glow", glow(f"p{k}_glow", x + pr["x"] * w, y + h * lib.GROUND_AT - 8, box), "glow"))
        return parts, steps, walkers

    def panels(self, n, b):
        show = b["show"]
        fw, fh = self.fw, self.fh
        headed = any(k in self.headed for k in show)
        notes = self.script.get("column_notes") if headed else None
        top = (166 if notes else 128) if headed else 50
        rows_after = after_rows(b["after"], fw) if b.get("after") else []
        bottom = 150 + 46 * (len(rows_after) - 1) if rows_after else 50
        gap = 56
        slot_w = (fw - gap * (len(show) + 1)) / len(show)
        svg, steps, walkers, shades, intro, scales = "", [], [], [], [], []
        for i, k in enumerate(show):
            x, y, w, h = self.boxes[k]
            s = min(slot_w / w, (fh - top - bottom) / h)
            scales.append(s)
            cx = gap + slot_w / 2 + i * (slot_w + gap)
            fx, fy = cx - w * s / 2, top + (fh - top - bottom - h * s) / 2
            parts, st, wk = self.panel_layers(k)
            svg += f'<g transform="translate({fx - x * s:.2f} {fy - y * s:.2f}) scale({s:.4f})">{"".join(parts)}</g>'
            if k in self.headed:
                col = self.col_of[k]
                label = self.headers[col].upper()
                svg += (f'<g transform="translate({cx:.1f} {top - (112 if notes else 74)}) scale(2)">'
                        + "".join(larkin.banner(0, 0, len(label) * 9.8 + 44, label, fill=lib.INK, size=12)) + "</g>")
                if notes:
                    # What the column is, under its banner on every card: a story told, or a man met.
                    note = larkin.text(cx, top - 24, notes[col], 30, "middle", italic=True, fill=lib.MUTED)
                    if b.get("intro"):
                        lid = f"b{n}_note{i}"
                        svg += self.layer(lid, note, "step")
                        intro.append({"panel": k, "pop": lid, "say": self.say("narrator", b["intro"][i], "narration")})
                    else:
                        svg += note
            if len(show) > 1:
                # A veil over the panel that is not speaking, so the eye goes to the one that is.
                shade = f"shade_p{k}"
                svg += self.layer(shade, f'<rect x="{fx - 6:.1f}" y="{fy - 6:.1f}" width="{w * s + 12:.1f}" height="{h * s + 12:.1f}" rx="8" fill="{lib.PAPER}"/>', "shade")
                shades.append(shade)
            steps += [dict(x, panel=k) for x in st]
            walkers += wk
        if b.get("intro"):
            intro.append({"unshade": True, "say": self.say("narrator", b["intro"][-1], "narration")})
        after = []
        if len(show) > 1:
            # Both key words lit at once: the echo the two columns were drawn to show.
            after.append({"unshade": True, "pulse_all": [f"p{k}_say{j}" for k in show for j, _ in enumerate(self.comic["panel"][k].get("say", []))], "hold": 1.6})
        if b.get("after"):
            lid = f"b{n}_after"
            svg += self.layer(lid, "".join(larkin.text(fw / 2, fh - 62 - 46 * (len(rows_after) - 1 - r), row, 38, "middle", "bold")
                                           for r, row in enumerate(rows_after)), "step")
            after.append({"pop": lid, "say": self.say("narrator", b["after"], "narration")})
        self.cards.append({"id": f"b{n}", "svg": svg, "steps": intro + steps + after, "walkers": walkers, "shades": shades,
                           "min_text": 12 * min(scales)})  # the ref tag, the comic's smallest lettering

    def contrast(self, n, b):
        """The two columns as a ledger, row by row, then what it means, in the study's words."""
        fw, fh = self.fw, self.fh
        cid = f"c{n}"
        cols = [fw * 0.28, fw * 0.72]
        # An echo comic's columns are its headers; any other comic names the two sides on the beat.
        labels = b.get("columns") or self.headers
        notes = b.get("notes") or self.script["column_notes"]
        svg = self.layer(f"{cid}_t", larkin.text(fw / 2, 104, b["title"], 56, "middle", "bold"), "step")
        steps = [{"pop": f"{cid}_t", "say": self.say("narrator", b["title_speak"], "narration", shown=b["title"])}]
        for col, cx in enumerate(cols):
            label = labels[col].upper()
            svg += (f'<g transform="translate({cx:.1f} 150) scale(1.7)">'
                    + "".join(larkin.banner(0, 0, len(label) * 9.8 + 44, label, fill=lib.INK, size=12)) + "</g>")
            svg += larkin.text(cx, 226, notes[col], 28, "middle", italic=True, fill=lib.MUTED)
        svg += (f'<line x1="{fw / 2}" y1="160" x2="{fw / 2}" y2="{290 + 112 * len(b["rows"])}" stroke="{lib.GOLD_EDGE}" '
                f'stroke-width="3" stroke-dasharray="2 10" stroke-linecap="round"/>')
        for r, row in enumerate(b["rows"]):
            y = 310 + 112 * r
            g = ""
            for col, cx in enumerate(cols):
                g += larkin.text(cx, y, row["cells"][col], 42, "middle", "bold", fill=lib.RED if row.get("key") else lib.INK)
                if row.get("greek"):
                    gk, tr = row["greek"][col]
                    g += larkin.text(cx, y + 44, f"{gk} · {tr}", 28, "middle", italic=True, fill=lib.MUTED)
            svg += self.layer(f"{cid}_r{r}", g, "step")
            steps.append({"pop": f"{cid}_r{r}", "say": self.say("narrator", row["speak"], "row")})
        y = 310 + 112 * len(b["rows"]) + 40
        for j, txt in enumerate(b["after"]):
            last = j == len(b["after"]) - 1
            rows = lib.fit(txt, 1640, 34)[0]
            g = "".join(larkin.text(fw / 2, y + 48 * q, r_, 34, "middle", "bold" if last else None, italic=not last) for q, r_ in enumerate(rows))
            y += 48 * len(rows) + 18
            svg += self.layer(f"{cid}_a{j}", g, "step")
            steps.append({"pop": f"{cid}_a{j}", "say": self.say("narrator", txt, "narration")})
        self.cards.append({"id": cid, "svg": svg, "steps": steps, "min_text": 28})

    def lines(self, n, b):
        """Whole lines in the original language, one at a time, so the ear hears a poem's shape: each
        line read aloud with its transliteration and the BSB beneath, then the study's sentences on what
        the shape does. `highlight` words are drawn in gold wherever they fall (the Name, in Numbers 6)."""
        fw, fh = self.fw, self.fh
        cid = f"l{n}"
        hi = set(b.get("highlight", []))
        svg = self.layer(f"{cid}_t", larkin.text(fw / 2, 96, b["title"], 52, "middle", "bold"), "step")
        steps = [{"pop": f"{cid}_t", "hold": 0.6}]
        right, gap = fw - 150, (fh - 400) / len(b["lines"])
        for i, ln in enumerate(b["lines"]):
            y = 210 + gap * i
            words_ = "".join(f'<tspan fill="{lib.GOLD_EDGE if w in hi else lib.INK}">{larkin.esc(w)} </tspan>'
                             for w in ln["text"].split())
            # No bold and a font that carries the vowel points: synthetic bold misplaces niqqud.
            g = (f'<text x="{right:.1f}" y="{y:.1f}" font-size="74" text-anchor="end" '
                 f'font-family="\'Times New Roman\', \'Arial Hebrew\', serif">{words_}</text>'
                 + larkin.text(right, y + 52, ln["translit"], 32, "end", italic=True, fill=lib.MUTED)
                 + larkin.text(right, y + 96, f'“{ln["english"]}”', 32, "end")
                 + larkin.text(150, y - 8, ln["label"], 30, "start", "bold", fill=lib.MUTED))
            svg += self.layer(f"{cid}_{i}", g, "step")
            steps.append({"pop": f"{cid}_{i}", "say": self.say("narrator", ln.get("speak", ln["text"]), "original", lang=ln["lang"],
                                                               shown=f'{ln["text"]} ({ln["translit"]}), “{ln["english"]}”')})
        y = 210 + gap * len(b["lines"]) + 10
        for j, txt in enumerate(b.get("after", [])):
            svg += self.layer(f"{cid}_a{j}", larkin.text(fw / 2, y + 54 * j, txt, 36, "middle", "bold" if j == len(b["after"]) - 1 else None,
                                                         italic=j < len(b["after"]) - 1), "step")
            steps.append({"pop": f"{cid}_a{j}", "say": self.say("narrator", txt, "narration")})
        svg += larkin.text(fw / 2, fh - 36, b["note"], 26, "middle", italic=True, fill=lib.MUTED)
        self.cards.append({"id": cid, "svg": svg, "steps": steps, "min_text": 26})

    def point(self, n, b):
        fw, fh = self.fw, self.fh
        rows = lib.fit(self.comic["point"], min(1300, fw - 200), 40)[0]
        y0 = fh / 2 - 24 * len(rows) + 40
        svg = f'<g transform="translate({fw / 2} {y0 - 110}) scale(2)">' + "".join(larkin.banner(0, 0, 160, "THE POINT", fill=lib.RED)) + "</g>"
        svg += "".join(larkin.text(fw / 2, y0 + 54 * k, r, 40, "middle", "bold") for k, r in enumerate(rows))
        self.cards.append({"id": "point", "svg": svg, "min_text": 40,
                           "steps": [{"say": self.say("narrator", self.script["point_speak"], "point")}]})

    def end(self, n, b):
        """A question to talk over, from the study's own list, and where to read the whole study."""
        fw, fh = self.fw, self.fh
        svg = f'<g transform="translate({fw / 2} 150) scale(2)">' + "".join(larkin.banner(0, 0, 200, "TALK IT OVER", fill=lib.INK)) + "</g>"
        rows = lib.fit(b["question"], min(1400, fw - 200), 46)[0]
        q = "".join(larkin.text(fw / 2, 330 + 64 * k, r, 46, "middle", "bold") for k, r in enumerate(rows))
        svg += self.layer("end_q", q, "step")
        url = f"{SITE}/{self.study_path}/"
        foot = (qr(url, fw / 2 - 110, fh - 440, 220)
                + larkin.text(fw / 2, fh - 160, "Read the whole study", 30, "middle", italic=True, fill=lib.MUTED)
                + larkin.text(fw / 2, fh - 110, url, 34, "middle", "bold"))
        svg += self.layer("end_url", foot, "step")
        self.cards.append({"id": "end", "svg": svg, "min_text": 30, "steps": [
            {"pop": "end_q", "say": self.say("narrator", b["question"], "question")},
            {"pop": "end_url", "hold": b.get("hold", 6)}]})


def qr(url, x, y, size):
    """A QR code for url as an SVG group, drawn by segno (run through uvx, so nothing to install)."""
    tmp = CACHE / f"qr_{_key(url)}.svg"
    if not tmp.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["uvx", "--from", "segno", "segno", "--scale", "1", "--border", "1", "--output", str(tmp), f"https://{url}"],
                       check=True, capture_output=True)
    svg = tmp.read_text()
    n = float(re.search(r'width="([\d.]+)"', svg).group(1))
    path = re.search(r"<path[^>]*/>", svg).group(0)
    return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" fill="#fff"/>'
            f'<g transform="translate({x} {y}) scale({size / n:.4f})">{path}</g>')


def glow(gid, gx, gy, box):
    """A warm pulse and three twinkles over the treasure, clipped to its panel."""
    x, y, w, h = box
    stars = "".join(
        f'<path id="{gid}_s{i}" data-ph="{ph}" data-at="{gx + dx:.1f} {gy + dy:.1f}" transform="translate({gx + dx:.1f} {gy + dy:.1f})" '
        f'd="M0 -9 L2.2 -2.2 L9 0 L2.2 2.2 L0 9 L-2.2 2.2 L-9 0 L-2.2 -2.2 Z" fill="#fffbe8" stroke="#e7c766" stroke-width="0.8"/>'
        for i, (dx, dy, ph) in enumerate([(-26, -40, 0), (22, -52, 0.45), (34, -22, 0.9)]))
    return (f'<defs><clipPath id="clip_{gid}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>'
            f'<radialGradient id="grad_{gid}"><stop offset="0" stop-color="#ffe9a8" stop-opacity="0.9"/>'
            f'<stop offset="1" stop-color="#ffe9a8" stop-opacity="0"/></radialGradient></defs>'
            f'<g clip-path="url(#clip_{gid})"><circle id="{gid}_c" cx="{gx:.1f}" cy="{gy - 14:.1f}" r="46" fill="url(#grad_{gid})"/>{stars}</g>')


# ---- subtitles -----------------------------------------------------------------------------------------------
def cues(t0, t1, text, until, width=42):
    """Split one spoken line into subtitle cues of at most two lines of `width` characters, filled word by
    word and timed by length. A one-cue line is held for 1.5 s if it can be, but never past `until`, the
    next line's start."""
    out, lines = [], [""]
    for w in text.split():
        if len(lines[-1]) + 1 + len(w) <= width or not lines[-1]:
            lines[-1] = f"{lines[-1]} {w}".strip()
        elif len(lines) < 2:
            lines.append(w)
        else:
            out.append(lines)
            lines = [w]
    out.append(lines)
    total, t, timed = sum(len(" ".join(c)) for c in out), t0, []
    for c in out:
        d = min(max((t1 - t0) * len(" ".join(c)) / total, 1.5 if len(out) == 1 else 0), until - 0.05 - t)
        timed.append((t, t + d, "\n".join(c)))
        t += d
    return timed


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def study_of(slug, script):
    """The study this comic belongs to: the script's `study` (a path under docs/content, without .md) if it
    names one, otherwise the one study page that embeds the comic. Youth pages and index pages embed
    comics too, so they are not candidates, and more than one candidate stops the build."""
    content = ROOT / "docs" / "content"
    if "study" in script:
        return content / f"{script['study']}.md"
    found = [md for md in sorted(content.rglob("*.md"))
             if md.name != "index.md" and "youth" not in md.relative_to(content).parts
             and f"comics/{slug}.svg" in md.read_text(encoding="utf-8")]
    if len(found) != 1:
        raise SystemExit(f"{len(found)} study pages embed comics/{slug}.svg "
                         f"({', '.join(str(m.relative_to(content)) for m in found) or 'none'}); name one with `study` in the script")
    return found[0]


# ---- the build -------------------------------------------------------------------------------------------------
def prepare(slug):
    """Load the comic and its script and check them against each other and the BSB, stopping on any
    fault. Returns the comic (its panels now carrying the BSB, extras appended), the script, the BSB
    report, and the base panel of each extra. Everything before the voices, so tests can run it."""
    comic = build_comics.load(slug)
    script = tomllib.loads((SRC / f"{slug}.toml").read_text(encoding="utf-8"))
    panels = comic["panel"]
    if len(script["panel"]) != len(panels):
        raise SystemExit(f"the comic has {len(panels)} panels and the script {len(script['panel'])} [[panel]] entries: "
                         "give every comic panel one, in order, or its ESV bubbles would be spoken unchecked")
    checked = []  # one entry per spoken bubble: {panel, ref, text, kind, dropped}

    def verify(k, p, spoken):
        for b in spoken:
            kind, dropped = check_bsb(p["ref"], lib.plain(b["text"]))
            checked.append({"panel": k, "ref": p["ref"], "text": lib.plain(b["text"]), "kind": kind, "dropped": dropped})
        cond = any(c["kind"] == "condensed" for c in checked if c["panel"] == k)
        p["ref"] = p["ref"] + (" · BSB, condensed" if cond else " · BSB")

    for k, (p, sp) in enumerate(zip(panels, script["panel"])):
        # A fire bubble (Revelation 11:5) is a jet with no words, so only the others take BSB wording.
        spoken = [b for b in p.get("say", []) if b.get("style") != "fire"]
        if len(sp.get("say", [])) != len(spoken):
            raise SystemExit(f"{p['ref']}: the comic has {len(spoken)} bubble(s) with words and the script "
                             f"{len(sp.get('say', []))} BSB line(s); give one for each, in order")
        if spoken:
            bsb = iter(sp["say"])
            p["say"] = [b if b.get("style") == "fire" else dict(b, text=next(bsb)) for b in p["say"]]
            verify(k, p, [b for b in p["say"] if b.get("style") != "fire"])

    # Panels the video adds: a comic panel's scene and cast with other words.
    extra_base = []
    for ex in script.get("extra", []):
        p = {k: v for k, v in panels[ex["base"]].items() if k != "caption"}
        p.update(ref=ex["ref"], say=[dict(sb) for sb in ex["say"]], added=True)
        verify(len(panels), p, p["say"])
        panels.append(p)
        extra_base.append(ex["base"])

    beats = script["beat"]
    for n, b in enumerate(beats):
        if b["kind"] == "contrast" and not (b.get("columns") or comic.get("headers")):
            raise SystemExit(f"beat {n}: a contrast card on a comic with no headers needs `columns` and `notes`, "
                             "a label and a note for each side")
        if b["kind"] == "lines":
            for ln in b["lines"]:
                if ln["lang"] not in ("he", "el"):
                    raise SystemExit(f"beat {n}: lang {ln['lang']!r}; the original-language voice speaks 'he' or 'el'")
            # The English under each line is Scripture on screen, so it is held to the BSB like a bubble.
            verify("lines", {"ref": b["ref"]}, [{"text": ln["english"]} for ln in b["lines"]])
    shown = [k for b in beats for k in b.get("show", []) + ([b["panel"]] if b["kind"] == "thread" else [])]
    twice = sorted({k for k in shown if shown.count(k) > 1})
    if twice:
        # Layer ids are made from the panel index, so a second showing would collide with the first.
        raise SystemExit(f"panel(s) {twice} shown in more than one beat; show each once (add an [[extra]] to repeat a scene)")
    return comic, script, checked, extra_base


def build(slug):
    comic, script, checked, extra_base = prepare(slug)
    beats = script["beat"]
    wide = any(len(b.get("show", [])) > 1 for b in beats)
    fw, fh = (1920, 1080) if wide else (1080, 1080)
    film = Film(comic, script, fw, fh)
    study = study_of(slug, script)
    rel = study.relative_to(ROOT / "docs" / "content").with_suffix("")
    film.study_path = str(rel.parent if rel.name == "index" else rel)
    for base in extra_base:
        film.boxes.append(film.boxes[base])
        film.col_of.append(film.col_of[base])
        if base in film.headed:
            film.headed.add(len(film.boxes) - 1)
    for n, b in enumerate(beats):
        getattr(film, b["kind"])(n, b)
    speak_all()

    # ---- the timeline: every step after the one before, each line given the time it takes to say ----
    t, events, lines, chapters = 0.6, [], [], []
    for c in film.cards:
        start = t
        events.append([round(start, 3), {"card_in": c["id"]}])
        if c.get("chapter"):
            chapters.append([round(start, 3), c["chapter"]])
        beat, turn = start + 0.7, {}
        for st in c["steps"]:
            if "panel" in st:
                turn.setdefault(st["panel"], beat)
                for sh in c.get("shades", []):
                    events.append([round(beat, 3), {"shade": sh, "on": sh != f"shade_p{st['panel']}"}])
            if st.get("unshade"):
                for sh in c.get("shades", []):
                    events.append([round(beat, 3), {"shade": sh, "on": False}])
            for lid in st.get("pulse_all", []):
                events.append([round(beat + 0.4, 3), {"pulse": lid}])
            if st.get("pop"):
                events.append([round(beat, 3), {"pop": st["pop"]}])
            if st.get("pulse"):
                events.append([round(beat + 0.7, 3), {"pulse": st["pulse"]}])
            if st.get("say"):
                s = st["say"]
                d = seconds(s["wav"])
                at = beat + 0.3
                lines.append({**s, "wav": str(s["wav"]), "card": c["id"], "t0": round(at, 3), "t1": round(at + d, 3), "pop": st.get("pop")})
                if st.get("talk"):
                    events.append([round(at, 3), {"talk": st["talk"], "until": round(at + d, 3)}])
                beat = at + d + 0.55
            else:
                beat += st.get("hold", 0.5)
        end = max(beat + 0.5, start + 3.0)
        for wl in c.get("walkers", []):
            # A walker starts when its own panel speaks, and is gone by the end of the card.
            k = int(wl[1:].split("_")[0])
            events.append([round(turn.get(k, start + 0.7), 3), {"walk": wl, "until": round(end, 3)}])
        events.append([round(end, 3), {"card_out": c["id"]}])
        c["t0"], c["t1"] = round(start, 3), round(end, 3)
        t = end + 0.05
    duration = round(t + 0.9, 2)
    events.append([round(t, 3), {"fadeout": 0.8}])

    # ---- write the page, the soundtrack, the subtitles, the transcript and what the assessment reads ----
    out = OUT / slug
    out.mkdir(parents=True, exist_ok=True)
    timeline = {"duration": duration, "size": [fw, fh], "red": lib.RED, "gold": lib.GOLD_EDGE, "layers": film.layers,
                "chapters": chapters, "events": sorted(events, key=lambda e: e[0])}
    stage = (f'<svg id="stage" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {fw} {fh}" width="{fw}" height="{fh}" '
             f'font-family="Georgia, \'Times New Roman\', serif">'
             f'<rect width="{fw}" height="{fh}" fill="{lib.PAPER}"/>{lib.DEFS}'
             + "".join(f'<g id="card_{c["id"]}" class="card" opacity="0">{c["svg"]}</g>' for c in film.cards)
             + f'<rect id="progress_track" x="0" y="{fh - 8}" width="{fw}" height="8" fill="{lib.INK}" opacity="0.08"/>'
             + f'<rect id="progress" x="0" y="{fh - 8}" width="0" height="8" fill="{lib.GOLD_EDGE}"/>'
             + "".join(f'<rect x="{fw * a / duration - 2:.1f}" y="{fh - 14}" width="4" height="14" fill="{lib.INK}" opacity="0.5"/>'
                       for a, _ in chapters)
             + f'<rect id="fade" width="{fw}" height="{fh}" fill="{lib.PAPER}" opacity="0"/></svg>')
    html = (HERE / "player.html").read_text().replace("/*TIMELINE*/null", json.dumps(timeline)).replace("<!--STAGE-->", stage)
    (out / "scene.html").write_text(html)

    starts = [ln["t0"] for ln in lines[1:]] + [duration]
    subs = [c for ln, nxt in zip(lines, starts) for c in cues(ln["t0"], ln["t1"], ln["shown"], nxt)]
    (out / "subs.srt").write_text("\n".join(f"{i + 1}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(subs)))
    (out / "transcript.md").write_text(
        f"# {comic['title']}: what the video says\n\nEvery spoken line in order. Scripture is the BSB; *italic* lines are the narrator.\n\n"
        + "\n".join(f"- **{ln['t0']:.0f}s {ln['who']}**: " + (f"{ln['text']} ({ln['ref']})" if ln["kind"] == "scripture" else f"*{ln['shown']}*")
                    for ln in lines) + "\n")
    (out / "build.json").write_text(json.dumps({
        "slug": slug, "study": str(study.relative_to(ROOT)), "duration": duration, "size": [fw, fh],
        "cards": [{k: c.get(k) for k in ("id", "t0", "t1", "min_text", "chapter")} for c in film.cards],
        "lines": lines, "events": timeline["events"], "checked": checked, "problems": list(lib.PROBLEMS),
        "headers": bool(film.headers), "column_notes": bool(script.get("column_notes")),
        "intro": any(b.get("intro") for b in beats), "point": comic["point"]}, ensure_ascii=False, indent=1))

    ins, chains = [], []
    for n, ln in enumerate(lines):
        ins += ["-i", ln["wav"]]
        chains.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=mono,adelay={int(ln['t0'] * 1000)}:all=1[a{n}]")
    graph = (";".join(chains) + ";" + "".join(f"[a{n}]" for n in range(len(lines)))
             + f"amix=inputs={len(lines)}:normalize=0:dropout_transition=0,loudnorm=I=-16:TP=-1.5:LRA=11,"
               f"aresample=48000,apad=whole_dur={duration},atrim=0:{duration}[out]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", graph, "-map", "[out]", str(out / "soundtrack.wav")], check=True)
    for c in checked:
        print(f"  panel {c['panel']} {c['ref']}: BSB {c['kind']}" + (f" (drops: {' '.join(c['dropped'])})" if c["dropped"] else ""))
    for msg in lib.PROBLEMS:
        print("  layout:", msg)
    print(f"wrote build/video/{slug}/: {duration}s, {len(film.cards)} cards, {fw}x{fh}, {len(lines)} spoken lines")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--assess":
        sys.path.insert(0, str(HERE))
        import assess
        sys.exit(assess.main(args[1]))
    build(args[0])
