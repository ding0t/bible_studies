"""Kokoro worker: read a JSON job list, write each job's WAV (skipping ones already made).

    .venv-kokoro/bin/python speak_kokoro.py jobs.json
Job: {"out": path, "text": str, "voice": "bf_emma", "speed": 0.9}
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

jobs = [j for j in json.loads(Path(sys.argv[1]).read_text()) if not Path(j["out"]).exists()]
pipes = {}
for j in jobs:
    lang = j["voice"][0]  # a = American, b = British: the voice name's first letter
    pipe = pipes.setdefault(lang, KPipeline(lang_code=lang))
    audio = np.concatenate([a.numpy() for _, _, a in pipe(j["text"], voice=j["voice"], speed=j["speed"])])
    Path(j["out"]).parent.mkdir(parents=True, exist_ok=True)
    sf.write(j["out"], audio, 24000)
    print("kokoro", Path(j["out"]).name, flush=True)
