"""The scorecard for a built comic video: is it engaging, clear and useful?

    python3 utils/build_video.py --assess <slug>
Reads build/video/<slug>/ (build.json, soundtrack.wav, subs.srt) and the study, prints the scorecard,
writes it to build/video/<slug>/assessment.md, and exits 1 if any check fails. What each check means
and why its threshold is where it is: .claude/skills/comic-video/assessment.md. Run it before
recording; everything it reads exists after the build, which takes seconds once the voices are cached.
"""
import json
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "build" / "video"
MARK = {"pass": "✓", "warn": "!", "fail": "✗"}


def norm(s):
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = s.translate(str.maketrans("’‘“”", "''\"\"")).lower()
    return " ".join(re.sub(r"[^\w\s']", " ", s).split())


def nwords(s):
    return len(s.split())


def syllables(s):
    """Vowel groups per word, a silent final e dropped: near enough to time speech by."""
    n = 0
    for w in re.findall(r"[a-z']+", s.lower()):
        k = len(re.findall(r"[aeiouy]+", w)) - (w.endswith("e") and not w.endswith(("le", "ee")) and len(w) > 3)
        n += max(1, k)
    return n


def loudness(wav):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summary = err[err.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary).group(1))


def srt(path):
    blocks = path.read_text().strip().split("\n\n")
    out = []
    for b in blocks:
        _, times, *text = b.split("\n")
        a, z = [sum(float(x) * m for x, m in zip(t.replace(",", ".").split(":"), (3600, 60, 1))) for t in times.split(" --> ")]
        out.append((a, z, text))
    return out


def main(slug):
    d = OUT / slug
    info = json.loads((d / "build.json").read_text())
    study = (ROOT / info["study"]).read_text(encoding="utf-8")
    body = norm(study)
    lines, cards, dur = info["lines"], info["cards"], info["duration"]
    card_end = {c["id"]: c["t1"] for c in cards}
    said = [ln for ln in lines]
    english = [ln for ln in said if ln["lang"] == "en"]
    rows = []

    def check(group, name, status, detail):
        rows.append((group, name, status, detail))

    # ---- engaging -------------------------------------------------------------------------------------------
    first = said[0]
    check("engaging", "Opens on a question", "pass" if first["t0"] <= 2.5 and "?" in first["text"] else "warn",
          f"first words at {first['t0']:.1f}s: “{first['text'][:70]}”")

    active = [(ln["t0"], ln["t1"]) for ln in said] + [(t, t + 0.5) for t, e in info["events"] if "fadeout" not in e]
    # The end card's silent hold is the pause to talk it over, by design.
    active += [(c["t0"], c["t1"]) for c in cards if c["id"] == "end"]
    active.sort()
    gap, at, reach = 0.0, 0.0, 0.0
    for a, z in active:
        if a - reach > gap:
            gap, at = a - reach, reach
        reach = max(reach, z)
    check("engaging", "No dead air", "pass" if gap <= 2.5 else "warn" if gap <= 5 else "fail",
          f"longest stretch with nothing said and nothing new on screen: {gap:.1f}s at {at:.0f}s")

    seen = sorted(t for t, e in info["events"] if any(k in e for k in ("card_in", "pop", "pulse", "shade", "talk")))
    held = max((b - a, a) for a, b in zip(seen, seen[1:]))
    check("engaging", "The picture keeps moving", "pass" if held[0] <= 12 else "warn" if held[0] <= 18 else "fail",
          f"longest time with no new visual event: {held[0]:.1f}s at {held[1]:.0f}s")

    longest = max(cards, key=lambda c: c["t1"] - c["t0"])
    ln_ = longest["t1"] - longest["t0"]
    check("engaging", "No card outstays its welcome", "pass" if ln_ <= 30 else "warn" if ln_ <= 45 else "fail",
          f"longest card: {longest['id']}, {ln_:.0f}s")

    voices = sorted({ln["who"] for ln in said})
    check("engaging", "Several voices", "pass" if len(voices) >= 3 else "warn", f"{len(voices)}: {', '.join(voices)}")

    spoken = sum(ln["t1"] - ln["t0"] for ln in said)
    text = sum(ln["t1"] - ln["t0"] for ln in said if ln["kind"] in ("scripture", "original"))
    share = text / spoken
    check("engaging", "Scripture does the talking", "pass" if share >= 0.3 else "warn" if share >= 0.2 else "fail",
          f"{share:.0%} of the speaking is the text itself in character voices")

    check("engaging", "Length", "pass" if dur <= 180 else "warn" if dur <= 300 else "fail", f"{int(dur // 60)}:{dur % 60:04.1f}")

    # ---- clear --------------------------------------------------------------------------------------------------
    # Syllables a second, because words a minute flatters a line of long words and punishes one of
    # monosyllables ("He who did not spare His own Son", Romans 8:32, read calmly, is 230+ wpm).
    rate = [(syllables(ln["text"]) / (ln["t1"] - ln["t0"]), ln) for ln in english if nwords(ln["text"]) >= 4]
    med, fast = statistics.median(r for r, _ in rate), max(rate, key=lambda x: x[0])
    check("clear", "Unhurried speech", "pass" if med <= 3.8 and fast[0] <= 4.6 else "warn",
          f"median {med:.1f} syllables a second (target 3.8 or under); fastest {fast[0]:.1f} ({fast[1]['who']}: “{fast[1]['text'][:40]}…”)")

    short = []
    for ln in said:
        if ln.get("pop"):
            up = card_end[ln["card"]] - (ln["t0"] - 0.3)
            need = nwords(ln["shown"]) / 3.0
            if up < need:
                short.append(f"{ln['card']} “{ln['shown'][:30]}…” up {up:.1f}s, needs {need:.1f}s")
    check("clear", "Time to read every line", "pass" if not short else "warn", "; ".join(short) or "every line stays up at least as long as reading it takes")

    small = min(cards, key=lambda c: c["min_text"] or 99)
    check("clear", "Legible lettering", "pass" if small["min_text"] >= 26 else "warn" if small["min_text"] >= 20 else "fail",
          f"smallest text {small['min_text']:.0f}px at {info['size'][1]}p, on {small['id']}")

    chapters = [c for c in cards if c.get("chapter")]
    sign = []
    if info["headers"] and not (info["column_notes"] and info["intro"]):
        sign.append("parallel columns with no column_notes/intro to explain them")
    if dur > 90 and len(chapters) < 2:
        sign.append(f"{len(chapters)} chapter card(s) in {dur:.0f}s")
    check("clear", "Signposted", "fail" if sign and info["headers"] else "warn" if sign else "pass",
          "; ".join(sign) or f"{len(chapters)} chapters: " + " / ".join(c["chapter"] for c in chapters))

    clash = [(a["who"], b["who"]) for a, b in zip(said, said[1:]) if b["t0"] < a["t1"] - 0.05]
    check("clear", "One voice at a time", "fail" if clash else "pass", f"{len(clash)} overlaps")

    cs = srt(d / "subs.srt")
    bad = [c for c in cs if len(c[2]) > 2 or any(len(x) > 42 for x in c[2]) or sum(len(x) for x in c[2]) / max(c[1] - c[0], 0.01) > 17]
    check("clear", "Subtitles readable", "pass" if not bad else "warn",
          f"{len(cs)} cues; {len(bad)} over 2 lines × 42 characters or 17 characters a second")

    i, peak = loudness(d / "soundtrack.wav")
    check("clear", "Even, safe loudness", "pass" if -17.5 <= i <= -14.5 and peak <= -1.0 else "warn", f"{i:.1f} LUFS (target −16), true peak {peak:.1f} dBTP")

    babble = [ln for ln in said if ln["lang"] != "en" and ln["t1"] - ln["t0"] > 1.2 + 0.2 * len(ln["text"])]
    check("clear", "Original-language words clean", "fail" if babble else "pass",
          ", ".join(f"{ln['text']} {ln['t1'] - ln['t0']:.1f}s" for ln in babble) or
          ", ".join(f"{ln['text']} {ln['t1'] - ln['t0']:.1f}s" for ln in said if ln["lang"] != "en") or "none in this video")

    check("clear", "Layout faults", "fail" if info["problems"] else "pass", "; ".join(sorted(set(info["problems"]))) or "none")

    # ---- useful ---------------------------------------------------------------------------------------------------
    # The build stops on any line not in the BSB, so reaching here means every line was found; what is
    # left to judge is each condensed line, listed for the author with the words it leaves out.
    cond = [c for c in info["checked"] if c["kind"] == "condensed"]
    bubbles = [ln for ln in said if ln["kind"] == "scripture"]
    # A lines card's English is Scripture shown under the original, checked like a bubble but never spoken.
    spoken_checks = [c for c in info["checked"] if c["panel"] != "lines"]
    shown = len(info["checked"]) - len(spoken_checks)
    check("useful", "Scripture verified (BSB)", "pass" if len(spoken_checks) == len(bubbles) else "fail",
          f"{len(spoken_checks)} of {len(bubbles)} spoken Scripture lines checked"
          + (f", and {shown} shown under the original language" if shown else "") + f"; {len(cond)} condensed, listed below")

    own, carried = [], []
    for ln in said:
        if ln["kind"] in ("narration", "row") and norm(ln["text"]) not in body:
            (carried if nwords(ln["text"]) > 12 and ln["kind"] == "narration" else own).append(ln)
    check("useful", "The study's own words", "fail" if carried else "warn" if own else "pass",
          (f"{len(carried)} long line(s) not in the study (the argument must be the study's): "
           + "; ".join(f"“{ln['text']}”" for ln in carried)) if carried else
          f"{len(own)} short line(s) of the video's own, for the author to approve (listed below)" if own else
          "every narrated line is the study's sentence")

    pt = norm(re.sub(r"\s*\([^)]*\d[^)]*\)\.?$", "", info["point"]))
    pline = next((ln for ln in said if ln["kind"] == "point"), None)
    check("useful", "Says the comic's point", "pass" if pline and norm(pline["text"]).rstrip(".") in pt + " " else "warn",
          f"“{pline['text'] if pline else 'no point card'}”")

    late = [ln for ln in said if ln["t0"] > dur * 0.66 and ln["kind"] != "scripture" and re.search(r"\byou(r)?\b", ln["text"], re.I)]
    check("useful", "Lands on you", "pass" if late else "warn", f"“{late[0]['text'][:80]}”" if late else "no second-person line in the last third")

    god = [ln for ln in said if ln["kind"] in ("narration", "point", "title") and re.search(r"\b(God|Father|Christ|His Son|Jesus)\b", ln["text"])]
    check("useful", "Names what God has done", "pass" if god else "warn", f"{len(god)} narrated line(s) name Him")

    dq = study[study.find("## Discussion questions"):]
    dq = norm(dq[: dq.find("\n## ", 5)])
    q = next((ln for ln in said if ln["kind"] == "question"), None)
    check("useful", "Starts a conversation", "fail" if q and norm(q["text"]) not in dq else "pass" if q else "warn",
          f"“{q['text']}”" if q else "no end card question (kind = \"end\")")
    check("useful", "Points to the study", "pass" if any(c["id"] == "end" for c in cards) else "warn",
          "end card with the study's address and a QR code" if any(c["id"] == "end" for c in cards) else "no end card")

    # ---- report ----------------------------------------------------------------------------------------------------
    out = [f"# Assessment: {slug}", ""]
    for group in ("engaging", "clear", "useful"):
        g = [r for r in rows if r[0] == group]
        score = sum(1 for r in g if r[2] == "pass")
        out += [f"## {group.capitalize()}: {score}/{len(g)}", ""]
        out += [f"- {MARK[st]} **{name}**: {detail}" for _, name, st, detail in g]
        out.append("")
    out += ["## For the author to approve", ""]
    out += [f"- {ln['card']}: “{ln['text']}”" for ln in own]
    out += [f"- condensed, {c['ref']}: “{c['text']}” (leaves out: {' '.join(c['dropped'])})" for c in cond]
    if not own and not cond:
        out.append("- nothing")
    out += [f"- chapter title: “{c['chapter']}”" for c in chapters]
    if q:
        out.append(f"- the question: “{q['text']}”")
    out += ["", "## For you to judge (assessment.md, 'What the numbers cannot see')", "",
            "Read transcript.md aloud and look at sheet.png; answer the five questions there before recording."]
    report = "\n".join(out) + "\n"
    (d / "assessment.md").write_text(report)
    print(report)
    return 1 if any(r[2] == "fail" for r in rows) else 0
