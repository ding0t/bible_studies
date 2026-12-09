"""Write the `draft: true` pages into zensical.toml's `draft_docs`, so a Zensical build leaves them out.

Zensical honours `draft: true` only on blog posts; for an ordinary page it takes a list of paths
(`draft_docs`), dropped from `zensical build` and kept under `zensical serve`, the same asymmetry
hooks/draft_pages.py gave the MkDocs build. The frontmatter stays the one place a page is marked a
draft (section_index.py, commentary_index.py and the validator read it too); this script copies it
into the block between the markers, as commentary_index.py rewrites its own marked blocks.

    python3 utils/zensical_drafts.py           # rewrite the block
    python3 utils/zensical_drafts.py --check   # exit 1 if the block is stale (run before a build)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "docs" / "content"
CONFIG = ROOT / "zensical.toml"
START, END = "# BEGIN draft_docs (utils/zensical_drafts.py)", "# END draft_docs"
_FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|\Z)", re.DOTALL)
# A top-level key only (no indent), so a nested `draft:` under another key is not read as the page's.
_DRAFT = re.compile(r"""^draft:\s*["']?(true|True|TRUE)["']?\s*(?:#.*)?$""", re.MULTILINE)


def is_draft(text: str) -> bool:
    """`draft: true`, bare or quoted: the spellings hooks/draft_pages.py accepts. Read without a yaml
    parser, as generate_recent_updates.py does, so the script runs on a bare python3."""
    match = _FRONTMATTER.match(text)
    return bool(match and _DRAFT.search(match.group(1)))


def drafts(content: Path = CONTENT) -> list[str]:
    return sorted("/" + p.relative_to(content).as_posix() for p in content.rglob("*.md")
                  if is_draft(p.read_text(encoding="utf-8")))


def block(paths: list[str]) -> str:
    body = "".join(f"{p}\n" for p in paths)
    return f'{START}\ndraft_docs = """\n{body}"""\n{END}'


def rewrite(config_text: str, paths: list[str]) -> str:
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(config_text):
        raise SystemExit(f"{CONFIG.name}: no '{START}' block to rewrite")
    return pattern.sub(lambda _: block(paths), config_text)


def main(argv: list[str]) -> int:
    text = CONFIG.read_text(encoding="utf-8")
    new = rewrite(text, drafts())
    if "--check" in argv:
        if new != text:
            print(f"{CONFIG.name}: draft_docs is stale; run python3 utils/zensical_drafts.py", file=sys.stderr)
            return 1
        return 0
    if new != text:
        CONFIG.write_text(new, encoding="utf-8")
    print(f"{CONFIG.name}: {len(drafts())} draft page(s) in draft_docs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
