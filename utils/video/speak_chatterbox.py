"""Chatterbox worker: read a JSON job list, write each job's WAV (skipping ones already made).

    .venv/bin/python speak_chatterbox.py jobs.json
Job: {"out": path, "text": str, "lang": "el", "ref": wav to clone, "cfg_weight": 0.3, "exaggeration": 0.4,
      "max_s": seconds}
A take longer than max_s has usually run on past the text (it babbles on short words), so it is
generated again, up to four takes, keeping the shortest.
"""
import json
import sys
from pathlib import Path

import torchaudio as ta
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

jobs = [j for j in json.loads(Path(sys.argv[1]).read_text()) if not Path(j["out"]).exists()]
if jobs:
    # device as a str: from_pretrained maps the CUDA-pickled weights to CPU only for "cpu"/"mps".
    model = ChatterboxMultilingualTTS.from_pretrained(device="mps")
    for j in jobs:
        takes = []
        for _ in range(4):
            wav = model.generate(j["text"], language_id=j["lang"], audio_prompt_path=j["ref"],
                                 cfg_weight=j["cfg_weight"], exaggeration=j["exaggeration"])
            takes.append(wav)
            if wav.shape[-1] / model.sr <= j.get("max_s", 1e9):
                break
        best = min(takes, key=lambda w: w.shape[-1])
        Path(j["out"]).parent.mkdir(parents=True, exist_ok=True)
        ta.save(j["out"], best, model.sr)
        print(f"chatterbox {Path(j['out']).name}: {best.shape[-1] / model.sr:.1f}s after {len(takes)} take(s)", flush=True)
