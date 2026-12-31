"""Judge the proposals of word_meanings.py, word_imagery.py and related_studies.py in the browser. Each decision is saved
at once, to references/word-meanings.toml, word-imagery.toml or related-studies.toml. master_dictionary.py and
export_popups.py use the first two; `related_studies.py --write` puts the third into the studies.

    uv run python word_review.py     # then open http://127.0.0.1:8770/ /imagery or /related

/ask tries question_search.py: type a question and see the studies it finds. No question is kept.
"""
import json
from datetime import date
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

import export_popups as popups
import master_dictionary
import question_search
import related_studies
import word_imagery
import word_meanings

PORT = 8770
PAGE = Path(__file__).with_name("word_review.html")
IMAGERY_PAGE = Path(__file__).with_name("imagery_review.html")
IMAGERY_HEADER = """# What a Hebrew or Greek word or passage does that English cannot show: sound, look, wordplay, a name explained.
# Judged by the author in references/build/word_review.py from what word_imagery.py found. `reject` keeps a pair
# that is chance from being put up again.
"""
ASK_PAGE = Path(__file__).with_name("question_search.html")
RELATED_PAGE = Path(__file__).with_name("related_review.html")
RELATED_HEADER = """# Links between studies that treat the same passages, judged by the author in references/build/word_review.py from what
# related_studies.py found. `lines` are what each of the two `pages` says of the other; an empty one adds no link there.
# `reject` keeps a pair from being put up again. `related_studies.py --write` puts the accepted ones into the studies.
"""
HEADER = """# Meanings the author has settled for the pop-up dictionary, each with its reason. Written by
# references/build/word_review.py; the evidence comes from word_meanings.py. `words` says which of the
# words sharing a number each meaning belongs to. `was` is the entry the decision was made
# on: if that entry changes, the word is put up again. `keep` leaves the entry as it was.
"""
DECISIONS = {"accept", "keep"}
WRITING = Lock()     # two quick clicks arrive on two threads


def save(decided: dict, path: Path | None = None, header: str = HEADER) -> None:
    path = path or popups.DECISIONS

    def text(value: str | dict | list) -> str:
        if isinstance(value, dict):
            return "{ " + ", ".join(f"{k} = {text(v)}" for k, v in value.items()) + " }"
        return json.dumps(value, ensure_ascii=False)
    blocks = [f"[{word}]\n" + "".join(f"{k} = {text(v)}\n" for k, v in entry.items())
              for word, entry in sorted(
                  decided.items(), key=lambda pair: (0, int(pair[0][1:]), "") if pair[0][1:].isdigit() else (1, 0, pair[0]))]
    part = path.with_suffix(".part")
    part.write_text(header + "\n" + "\n".join(blocks), encoding="utf-8")
    part.replace(path)


@lru_cache
def searching() -> question_search.Search:
    return question_search.Search()


class Handler(BaseHTTPRequestHandler):
    def reply(self, body: bytes, kind: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/":
            self.reply(PAGE.read_bytes(), "text/html")
        elif self.path == "/imagery":
            self.reply(IMAGERY_PAGE.read_bytes(), "text/html")
        elif self.path == "/marks":
            data = json.loads(word_imagery.OUT.read_text(encoding="utf-8"))
            self.reply(json.dumps(data | {"decided": master_dictionary.imagery()}, ensure_ascii=False).encode(), "application/json")
        elif self.path == "/related":
            self.reply(RELATED_PAGE.read_bytes(), "text/html")
        elif self.path == "/ask":
            self.reply(ASK_PAGE.read_bytes(), "text/html")
        elif self.path == "/pairs":
            data = json.loads(related_studies.OUT.read_text(encoding="utf-8"))
            self.reply(json.dumps(data | {"decided": related_studies.decisions()}, ensure_ascii=False).encode(), "application/json")
        elif self.path == "/words":
            data = json.loads(word_meanings.OUT.read_text(encoding="utf-8"))
            self.reply(json.dumps(data | {"decided": popups.decisions()}, ensure_ascii=False).encode(), "application/json")
        else:
            self.reply(b"", "text/plain", 404)

    def do_POST(self) -> None:
        # Another site open in the same browser must not be able to write decisions.
        if self.headers.get("Origin") not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            self.reply(b"", "text/plain", 403)
            return
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/ask":
            self.reply(json.dumps(searching().answer(asked), ensure_ascii=False).encode(), "application/json")
            return
        if self.path == "/related":
            with WRITING:
                decided = related_studies.decisions()
                for item in asked:
                    if item["decision"] == "undo":
                        decided.pop(item["id"], None)
                    elif item["decision"] in {"accept", "reject"}:
                        decided[item["id"]] = {k: item[k] for k in ("decision", "pages", "lines")} | {"date": date.today().isoformat()}
                save(decided, related_studies.DECISIONS, RELATED_HEADER)
            self.reply(json.dumps(decided, ensure_ascii=False).encode(), "application/json")
            return
        if self.path == "/imagery":
            with WRITING:
                decided = master_dictionary.imagery()
                for item in asked:
                    if item["decision"] == "undo":
                        decided.pop(item["id"], None)
                    elif item["decision"] in {"accept", "reject"}:
                        decided[item["id"]] = {k: item[k] for k in ("decision", "kind", "words", "places", "note", "certainty",
                                                                    "who_says", "evidence")} | {"date": date.today().isoformat()}
                save(decided, master_dictionary.IMAGERY, IMAGERY_HEADER)
            self.reply(json.dumps(decided, ensure_ascii=False).encode(), "application/json")
            return
        with WRITING:
            decided = popups.decisions()
            for item in asked:
                if item["decision"] == "undo":
                    decided.pop(item["id"], None)
                elif item["decision"] in DECISIONS:
                    meanings = [m.strip() for m in item["meaning"].split(";")]
                    # Which of the words sharing the number each meaning belongs to, while the two still match.
                    words = dict(zip(item["ids"], meanings)) if len(meanings) == len(item["ids"]) else {}
                    decided[item["id"]] = ({"words": words} if words else {}) | {
                        "word": item["hebrew"], "decision": item["decision"], "meaning": item["meaning"],
                        "was": item["was"], "reason": item["reason"], "date": date.today().isoformat()}
            save(decided)
        self.reply(json.dumps(decided, ensure_ascii=False).encode(), "application/json")

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    print(f"http://127.0.0.1:{PORT}/")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
