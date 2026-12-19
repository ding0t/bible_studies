import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("narrator_voice", ROOT / "utils" / "video" / "narrator_voice.py")
nv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nv)


def frames(seconds, db):
    return [db] * round(seconds / nv.FRAME_S)


def test_paragraphs_split_at_long_pauses_and_keep_their_breaths():
    levels = (frames(2, -70) + frames(4, -20) + frames(0.5, -70) + frames(3, -20)   # a breath inside paragraph one
              + frames(2, -70) + frames(5, -20) + frames(2, -70) + frames(0.1, -15)  # a click at the end
              + frames(1, -70))
    spans = nv.speech_spans(levels, -45)
    assert [(round(a, 2), round(b, 2)) for a, b in spans] == [(2.0, 9.5), (11.5, 16.5)]


def test_a_reread_paragraph_still_finds_the_test_lines_from_the_end():
    paras = nv.paragraphs(nv.SCRIPT.read_text(encoding="utf-8"))
    tests = [p for p in paras if p["test"]]
    assert nv.label(len(paras), paras) == paras
    labels = nv.label(len(paras) + 1, paras)
    assert labels[-len(tests):] == tests and labels[: -len(tests)] == [None] * (len(paras) + 1 - len(tests))


def test_every_paragraph_is_long_enough_to_clone_from():
    """Chatterbox listens to the first ten seconds of a reference: at a narrator's pace of about two and a
    half words a second, a paragraph of 24 words or more fills it."""
    paras = nv.paragraphs(nv.SCRIPT.read_text(encoding="utf-8"))
    assert [p["n"] for p in paras] == list(range(1, len(paras) + 1))
    assert sum(p["test"] for p in paras) == 2
    short = [p["n"] for p in paras if len(p["text"].split()) < 24]
    assert not short, f"paragraphs too short to clone from: {short}"
