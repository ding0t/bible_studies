# Voices

All speech is made on this Mac, offline, by open models. The cast is in
`docs/data/videos/voices.toml`; the workers are `utils/video/speak_kokoro.py` and
`utils/video/speak_chatterbox.py`, run by the build in the environments under `$VIDEO_TTS_ROOT`
(default `~/comfy-projects/tts`, outside the repo). The build caches every clip by its voice and text,
so a changed line or voice regenerates only that line.

## The engines

| Engine | For | Licence | Notes |
|---|---|---|---|
| Kokoro 82M (0.9.4) | English, every character | Apache-2.0: fine to publish | Many male and female voices (`am_`/`af_` American, `bm_`/`bf_` British). `voice = "a,b"` blends two, which makes a voice no one else has: Jesus is `am_onyx,bm_lewis` |
| Chatterbox Multilingual (0.1.7) | Greek, Hebrew (and 21 other languages) | MIT | Clones the speaker's own Kokoro voice from a reference clip, so a character sounds the same in every language. Modern pronunciation, which the word card states |

The macOS `say` voices sound good but Apple's licence allows personal, non-commercial use only; they
are not in the pipeline.

## Casting

- **One character, one voice, in every video.** Cast a new speaker in `voices.toml` and never give a
  cast voice to anyone else. The author hears `bm_lewis` (Matthew) as distinct from Jesus'
  `am_onyx,bm_lewis` blend.
- **Male and female as the text says**; the narrator is female (`bf_emma`), which keeps her apart
  from every speaker in the Gospels.
- **Pace by `speed`.** 0.76-0.85 gives the unhurried 3.3-3.8 syllables a second the assessment asks
  for; voices differ, so measure with `--assess` after a change.
- **Audition before casting.** `utils/video/audition.py` reads one line in each candidate voice, each
  announced by number, into one file for the author to choose from:
  `$VIDEO_TTS_ROOT/.venv-kokoro/bin/python utils/video/audition.py jesus` (edit its `CANDIDATES` and
  `LINE` first). The author chose Jesus' voice from such a reel, by number.

## The narrator in the author's voice

Chatterbox clones a voice from a recording, so the narrator can be the author. The author reads
`utils/video/narrator-reading.md` once (about five minutes, a two-second pause between paragraphs),
and `utils/video/narrator_voice.py` does the rest:

```bash
$VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py cut <recording>   # one piece per paragraph
$VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py reel              # build/video/audition_narrator.wav
$VIDEO_TTS_ROOT/.venv/bin/python utils/video/narrator_voice.py use <N>           # reel voice N becomes the reference
```

Chatterbox hears only the first ten seconds of its reference, so the piece chosen decides the voice,
and the reel plays the author's own reading of a test line before each clone's. Every piece, clone and
the chosen reference stay under `$VIDEO_TTS_ROOT/voices/`, outside the public repo: ten seconds of a
voice is enough to clone it. A full reel takes about fifteen minutes (some 45 seconds a clone).

## Setting up the environments

Both need Python 3.11, and both download their model weights from Hugging Face on first use.

```bash
cd ~/comfy-projects/tts            # or wherever $VIDEO_TTS_ROOT points
uv venv --python 3.11 .venv-kokoro
uv pip install --python .venv-kokoro "kokoro==0.9.4" soundfile \
  "en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl"
uv venv --python 3.11 .venv
uv pip install --python .venv "chatterbox-tts==0.1.7" "setuptools<81"
```

Kokoro needs spaCy's English model installed this way (it tries `pip`, which a uv environment lacks).
Chatterbox on a Mac must be loaded with `device="mps"` as a string (a `torch.device` leaves the
CUDA-saved weights unmapped), and needs `setuptools<81` for its watermarker's `pkg_resources`.

## Known limits

- Chatterbox can run on past a short word. The worker regenerates a take longer than its limit, up to
  four times, keeping the shortest; the assessment fails any that still runs long.
- Greek and Hebrew come out in the modern pronunciation (Erasmian and the reconstructed Hebrew are
  not available). The author has not settled a convention; the word card says which is used.
- Recording takes about 2.5 s per second of video at 1920×1080. `capture.py` keeps the Mac awake
  (a sleep stalled a run) and adds sound and subtitles in a second pass (adding them while the frames
  streamed in hung ffmpeg).
