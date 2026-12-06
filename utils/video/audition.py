"""An audition reel: one line read by each candidate voice, each announced by the narrator.

    $VIDEO_TTS_ROOT/.venv-kokoro/bin/python utils/video/audition.py jesus
Writes build/video/audition_<who>.wav and prints the order. Edit CANDIDATES and LINE first.
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

WHO = sys.argv[1] if len(sys.argv) > 1 else "jesus"
LINE = "Go, sell your possessions and give to the poor, and you will have treasure in heaven. Then come, follow Me."
CANDIDATES = [
    ("am_onyx,bm_george", 0.84), ("am_onyx", 0.84), ("bm_george", 0.86), ("bm_lewis", 0.86),
    ("am_adam", 0.86), ("am_onyx,bm_lewis", 0.84), ("bm_george,bm_lewis", 0.86), ("am_eric,am_onyx", 0.84),
]
NUMBERS = ["one", "two", "three", "four", "five", "six", "seven", "eight"]
pipes = {"a": KPipeline(lang_code="a"), "b": KPipeline(lang_code="b")}


def speak(voice, text, speed):
    return np.concatenate([a.numpy() for _, _, a in pipes[voice[0]](text, voice=voice, speed=speed)])


gap = np.zeros(int(24000 * 0.6), dtype=np.float32)
reel = []
for n, (voice, speed) in enumerate(CANDIDATES):
    reel += [speak("bf_emma", f"Voice {NUMBERS[n]}.", 0.95), gap, speak(voice, LINE, speed), gap, gap]
    print(f"{n + 1}. {voice} (speed {speed})")
out = Path(__file__).resolve().parent.parent.parent / "build" / "video" / f"audition_{WHO}.wav"
out.parent.mkdir(parents=True, exist_ok=True)
sf.write(out, np.concatenate(reel), 24000)
print("wrote", out)
