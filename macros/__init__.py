"""The site's macros: generated HTML a page asks for by name, as `{{ songbook("psalms") }}`.

Loaded by the macros plugin under both builders (mkdocs.yml and zensical.toml name this package),
so one call works in MkDocs today and in Zensical after the switch (docs/dev/zensical-migration.md).
Zensical runs no MkDocs hooks; a hook that put HTML where a page had a marker comment moves here.

Only a page whose frontmatter sets `render_macros: true` is rendered, so a `{{` in any other page's
text or code samples is left alone.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Zensical execs this file from its path, once per page, rather than importing the package, so
# `macros.songbook` would not resolve. With the project root importable the modules load once, as
# a package, and the data each one caches lasts the whole build. (MkDocs imports it normally.)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from macros import greek_cards, hebrew_cards, hebrew_writing, memory_verses, songbook, subject_wheel  # noqa: E402


def define_env(env) -> None:
    for fn in (songbook.songbook, songbook.songbook_occasions, songbook.songbook_jesus,
               memory_verses.memory_verses, hebrew_cards.hebrew_cards, greek_cards.greek_cards,
               hebrew_writing.hebrew_writing):
        env.macro(fn)
    # The wheel's links are relative, so it needs the calling page's address.
    env.macro(lambda: subject_wheel.subject_wheel(env.page.url), "subject_wheel")
