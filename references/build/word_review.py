"""Judge the proposals of word_meanings.py, word_imagery.py and related_studies.py in the browser. Each decision is saved
at once, to references/word-meanings.toml, word-imagery.toml or related-studies.toml. master_dictionary.py and
export_popups.py use the first two; `related_studies.py --write` puts the third into the studies.

    uv run python word_review.py               # then open http://127.0.0.1:8770/ /imagery /related or /modern
    uv run python word_review.py --network     # also for a phone on the same network, at the address it prints; anyone
                                               # on that network can then judge too, so leave it off on a shared one

/ask tries question_search.py: type a question and see the studies it finds. No question is kept.
"""
import argparse
import json
import socket
from datetime import date
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock, Thread

import export_popups as popups
import master_dictionary
import modern_hebrew
import question_search
import related_studies
import word_entries
import word_imagery
import word_meanings
import word_versions

PORT = 8770
HOSTS = ["127.0.0.1", "localhost"]     # the addresses a decision may be sent from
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
MODERN_PAGE = Path(__file__).with_name("modern_review.html")
HEADER = """# Meanings the author has settled for the pop-up dictionary, each with its reason. Written by
# references/build/word_review.py; the evidence comes from word_meanings.py. `words` says which of the
# words sharing a number each meaning belongs to. `senses` are a fuller entry's (word_entries.py). `was` is the entry the decision was made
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
                  decided.items(), key=lambda pair: ("HG".find(pair[0][0]), int(pair[0][1:]), "") if pair[0][1:].isdigit() else (2, 0, pair[0]))]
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
        elif self.path == "/modern":
            self.reply(MODERN_PAGE.read_bytes(), "text/html")
        elif self.path == "/today":
            self.reply(json.dumps(modern_hebrew.read(), ensure_ascii=False).encode(), "application/json")
        elif self.path == "/ask":
            self.reply(ASK_PAGE.read_bytes(), "text/html")
        elif self.path == "/pairs":
            data = json.loads(related_studies.OUT.read_text(encoding="utf-8"))
            self.reply(json.dumps(data | {"decided": related_studies.decisions()}, ensure_ascii=False).encode(), "application/json")
        elif self.path == "/words":
            data = json.loads(word_meanings.OUT.read_text(encoding="utf-8"))
            entries = json.loads(word_entries.OUT.read_text(encoding="utf-8")) if word_entries.OUT.exists() else []
            versions = json.loads(word_versions.OUT.read_text(encoding="utf-8")) if word_versions.OUT.exists() else {}
            self.reply(json.dumps(data | {"entries": entries, "versions": versions, "decided": popups.decisions()}, ensure_ascii=False).encode(), "application/json")
        else:
            self.reply(b"", "text/plain", 404)

    def do_POST(self) -> None:
        # Another site open in the same browser must not be able to write decisions.
        if self.headers.get("Origin") not in {f"http://{host}:{PORT}" for host in HOSTS}:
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
        if self.path == "/modern":
            with WRITING:
                lines = modern_hebrew.read()
                for item in asked:
                    line = lines[item["id"]]
                    if item["decision"] == "undo":
                        line.pop("decision", None)
                        line.pop("date", None)
                    elif item["decision"] in {"accept", "reject"}:
                        line |= {k: item[k] for k in ("today", "line", "decision")} | {"date": date.today().isoformat()}
                save(lines, modern_hebrew.PATH, modern_hebrew.HEADER)
            self.reply(json.dumps(lines, ensure_ascii=False).encode(), "application/json")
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
                    before = decided.get(item["id"], {})
                    seen = item.get("reread") or before.get("reread")
                    meanings = [m.strip() for m in item["meaning"].split(";")]
                    # Which of the words sharing the number each meaning belongs to, while the two still match.
                    groups = [[ids] if isinstance(ids, str) else ids for ids in item["ids"]]
                    words = {w: m for ids, m in zip(groups, meanings) for w in ids} if len(meanings) == len(groups) else {}
                    # Words used equally often have no fixed order, so the same wording keeps the pairing already settled,
                    # unless it now reaches a word it did not.
                    if before.get("meaning") == item["meaning"] and set(words) <= set(before.get("words", words)):
                        words = before.get("words", words)
                    decided[item["id"]] = ({"words": words} if words else {}) | {
                        "word": item["hebrew"], "decision": item["decision"], "meaning": item["meaning"],
                        "was": item["was"], "reason": item["reason"], "date": date.today().isoformat()}
                    # The rereading already judged, taken or not, so that only a different one is put up again.
                    if seen:
                        decided[item["id"]]["reread"] = seen
                    # A fuller entry's senses, and which draft was judged; a later change to the meaning alone keeps them.
                    for kept in ("senses", "entry"):
                        if item.get(kept) or before.get(kept):
                            decided[item["id"]][kept] = item.get(kept) or before[kept]
            save(decided)
        self.reply(json.dumps(decided, ensure_ascii=False).encode(), "application/json")

    def log_message(self, *args) -> None:
        pass


def network_address() -> str:
    """This computer's address on the network it is using. Connecting a datagram socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--network", action="store_true")
    if parser.parse_args().network:
        address = network_address()
        HOSTS.append(address)
        Thread(target=ThreadingHTTPServer((address, PORT), Handler).serve_forever, daemon=True).start()
        print(f"http://{address}:{PORT}/ on this network", flush=True)
    print(f"http://127.0.0.1:{PORT}/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
