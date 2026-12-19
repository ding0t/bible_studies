"""The author's voice as the narrator's: cut a reading of narrator-reading.md into pieces, and audition
a clone from each.

    $VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py cut ~/Downloads/reading.m4a
    $VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py reel [--pieces 3,8,12] [--english]
    $VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py use 4

cut   finds the paragraphs by the two-second pauses between them, and writes each, its loudness evened,
      as a piece under $VIDEO_TTS_ROOT/voices/narrator/, with pieces.json. The recording, the pieces and
      everything cloned from them stay there, outside the public repo: ten seconds of a voice is enough
      to clone it.
reel  has Chatterbox read the first test line in a clone from each piece. Chatterbox listens to only the
      first ten seconds of its reference, so the piece chosen decides the voice. The reel opens with
      the author's own reading of the line, then "Voice one", "Voice two"..., and writes
      build/video/audition_narrator.wav (gitignored). --english uses Chatterbox's English-only model
      (a download of about 2 GB on first use) in place of the multilingual one the build already has.
use   copies the piece behind reel voice N to $VIDEO_TTS_ROOT/voices/narrator.wav, the reference the
      narrator's entry in voices.toml will name.
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = Path(__file__).resolve().parent / "narrator-reading.md"
TTS_ROOT = Path(os.environ.get("VIDEO_TTS_ROOT", Path.home() / "comfy-projects" / "tts"))
VOICE_DIR = TTS_ROOT / "voices" / "narrator"
SR = 24000      # Chatterbox's output rate, and Kokoro's
FRAME_S = 0.02


# ---- the script ----------------------------------------------------------------------------------------------
def paragraphs(text):
    """The numbered paragraphs to be read, in order: [{"n", "text", "test"}]. Those under the heading
    "The test lines" are the lines the reel has each clone read."""
    out, test = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            test = "test lines" in line.lower()
        m = re.match(r"(\d+)\. (.+)", line)
        if m:
            out.append({"n": int(m[1]), "text": m[2].strip(), "test": test})
    return out


# ---- finding the paragraphs --------------------------------------------------------------------------------------
def speech_spans(levels, threshold, frame_s=FRAME_S, min_pause=1.2, min_speech=0.6):
    """(start, end) seconds of each stretch of speech in a list of frame levels (dB). A quiet gap shorter
    than min_pause is a breath or a comma and stays inside its span; a span shorter than min_speech is a
    click or a cough and is dropped."""
    spans, start, quiet = [], None, 0
    for i, db in enumerate(list(levels) + [-math.inf] * (int(min_pause / frame_s) + 1)):
        if db > threshold:
            if start is None:
                start = i
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet * frame_s >= min_pause:
                end = i - quiet + 1
                if (end - start) * frame_s >= min_speech:
                    spans.append((start * frame_s, end * frame_s))
                start, quiet = None, 0
    return spans


def label(n_spans, paras):
    """The paragraph each span is: one for one when the counts agree. When they differ (a paragraph read
    twice after a stumble, or two run together), only the test lines are placed, counted from the end,
    because the script asks for them last and once; the rest are left unlabelled."""
    if n_spans == len(paras):
        return list(paras)
    tests = [p for p in paras if p["test"]]
    if n_spans < len(tests):
        return [None] * n_spans
    return [None] * (n_spans - len(tests)) + tests


# ---- audio ---------------------------------------------------------------------------------------------------
def decode(path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def frame_levels(x):
    import numpy as np
    n = int(SR * FRAME_S)
    frames = x[: len(x) // n * n].reshape(-1, n)
    return 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)


def even(x, rms_db=-20.0, peak_db=-1.0):
    """Scaled to a speech level of rms_db, never past peak_db, so every piece is heard at one loudness."""
    import numpy as np
    rms, peak = float(np.sqrt((x ** 2).mean())), float(np.abs(x).max())
    return x * min(10 ** (rms_db / 20) / max(rms, 1e-9), 10 ** (peak_db / 20) / max(peak, 1e-9))


def write(path, x):
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), x, SR, subtype="PCM_16")


def cut(recording):
    import numpy as np
    x = decode(recording)
    levels = frame_levels(x)
    floor, speech = float(np.percentile(levels, 10)), float(np.percentile(levels, 95))
    # Halfway between the room and the voice, in dB: robust to a quiet reader and to a little hiss.
    threshold = max(floor + 10, (floor + speech) / 2)
    spans = speech_spans(levels, threshold)
    paras = paragraphs(SCRIPT.read_text(encoding="utf-8"))
    labels = label(len(spans), paras)

    if VOICE_DIR.exists():
        for old in VOICE_DIR.glob("piece_*.wav"):
            old.unlink()
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(recording, VOICE_DIR / f"recording{Path(recording).suffix}")
    pieces = []
    for i, ((a, b), p) in enumerate(zip(spans, labels), 1):
        lo, hi = max(0, int((a - 0.15) * SR)), min(len(x), int((b + 0.15) * SR))
        f = VOICE_DIR / f"piece_{i:02d}.wav"
        write(f, even(x[lo:hi]))
        pieces.append({"piece": i, "file": f.name, "seconds": round(b - a, 1),
                       "paragraph": p and p["n"], "text": p and p["text"], "test": bool(p and p["test"])})
    (VOICE_DIR / "pieces.json").write_text(json.dumps(pieces, indent=1, ensure_ascii=False))

    print(f"{len(spans)} pieces in {VOICE_DIR}; the script has {len(paras)} paragraphs.")
    for pc in pieces:
        what = f"paragraph {pc['paragraph']}: {pc['text'][:48]}…" if pc["paragraph"] else "(unlabelled)"
        print(f"  piece {pc['piece']:2d}  {pc['seconds']:5.1f} s  {what}")
    if len(spans) != len(paras):
        print("! The counts differ (a paragraph read twice, or a pause too short), so only the test lines are "
              "labelled. The reel still works.")
    if float(np.abs(x).max()) >= 0.999:
        print("! The recording clips: hold the phone a little further away and read again.")
    if floor > -50:
        print(f"! The room is noisy (its level is {floor:.0f} dB): the clone will copy the hiss. A quieter room helps.")
    if not any(pc["test"] for pc in pieces):
        print("! No test line was found: the reel needs paragraph 20, read last.")


# ---- the reel ------------------------------------------------------------------------------------------------
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
       "seventeen eighteen nineteen".split()
TENS = {2: "twenty", 3: "thirty", 4: "forty"}


def number(n):
    return ONES[n] if n < 20 else TENS[n // 10] + ("" if n % 10 == 0 else "-" + ONES[n % 10])


def announce(lines):
    """The reel's announcements in the narrator's current voice, through the Kokoro worker the build uses."""
    cache = VOICE_DIR / "reel"
    jobs = [{"out": str(cache / f"say_{hashlib.sha1(t.encode()).hexdigest()[:10]}.wav"), "text": t,
             "voice": "bf_emma", "speed": 0.95} for t in lines]
    todo = [j for j in jobs if not Path(j["out"]).exists()]
    if todo:
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "kokoro_jobs.json").write_text(json.dumps(todo))
        subprocess.run([str(TTS_ROOT / ".venv-kokoro" / "bin" / "python"), str(Path(__file__).parent / "speak_kokoro.py"),
                        str(cache / "kokoro_jobs.json")], check=True, capture_output=True)
    return {t: Path(j["out"]) for t, j in zip(lines, jobs)}


def reel(chosen, english, cfg, exaggeration):
    import numpy as np
    import soundfile as sf
    import torch
    pieces = json.loads((VOICE_DIR / "pieces.json").read_text())
    tests = [pc for pc in pieces if pc["test"]]
    if not tests:
        raise SystemExit("No test line among the pieces: read paragraph 20 last, then run cut again.")
    line = tests[0]
    cands = [pc for pc in pieces if (pc["piece"] in chosen if chosen else not pc["test"] and pc["seconds"] >= 5)]

    if english:
        from chatterbox.tts import ChatterboxTTS
        model, extra, tag = ChatterboxTTS.from_pretrained(device="mps"), {}, "en"
    else:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        model, extra, tag = ChatterboxMultilingualTTS.from_pretrained(device="mps"), {"language_id": "en"}, "mtl"
    clones = []
    for pc in cands:
        out = VOICE_DIR / "reel" / f"clone_{tag}_{pc['piece']:02d}_{cfg}_{exaggeration}_{hashlib.sha1(line['text'].encode()).hexdigest()[:8]}.wav"
        if not out.exists():
            torch.manual_seed(1)  # the same draw for every piece, so the pieces are what differs
            wav = model.generate(line["text"], audio_prompt_path=str(VOICE_DIR / pc["file"]), cfg_weight=cfg,
                                 exaggeration=exaggeration, **extra)
            write(out, even(wav.squeeze(0).cpu().numpy()))
            print(f"cloned from piece {pc['piece']}", flush=True)
        clones.append(out)

    calls = ["Your own reading."] + [f"Voice {number(i)}." for i in range(1, len(cands) + 1)]
    said = announce(calls)
    gap = np.zeros(int(SR * 0.6), dtype=np.float32)

    def load(p):
        return sf.read(str(p), dtype="float32")[0]

    parts = [load(said[calls[0]]), gap, load(VOICE_DIR / line["file"]), gap, gap]
    for i, c in enumerate(clones, 1):
        parts += [load(said[calls[i]]), gap, load(c), gap, gap]
    out = ROOT / "build" / "video" / "audition_narrator.wav"
    write(out, np.concatenate(parts))
    (VOICE_DIR / "reel.json").write_text(json.dumps({i: pc["piece"] for i, pc in enumerate(cands, 1)}))
    print(f"wrote {out}\nThe line: {line['text']}")
    for i, pc in enumerate(cands, 1):
        what = f"paragraph {pc['paragraph']}" if pc["paragraph"] else "unlabelled"
        print(f"  voice {i:2d} = piece {pc['piece']:2d} ({what}, {pc['seconds']} s)")


def use(n):
    piece = json.loads((VOICE_DIR / "reel.json").read_text())[str(n)]
    dest = TTS_ROOT / "voices" / "narrator.wav"
    shutil.copy(VOICE_DIR / f"piece_{piece:02d}.wav", dest)
    print(f"reel voice {n} (piece {piece}) is now {dest}")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cut").add_argument("recording", type=Path)
    r = sub.add_parser("reel")
    r.add_argument("--pieces", default="", help="comma-separated piece numbers; default every piece of 5 s or more")
    r.add_argument("--english", action="store_true")
    r.add_argument("--cfg", type=float, default=0.5, help="lower is slower and more deliberate")
    r.add_argument("--exaggeration", type=float, default=0.5)
    sub.add_parser("use").add_argument("n", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "cut":
        cut(a.recording.expanduser())
    elif a.cmd == "reel":
        reel({int(p) for p in a.pieces.split(",") if p}, a.english, a.cfg, a.exaggeration)
    else:
        use(a.n)


if __name__ == "__main__":
    main(sys.argv[1:])
