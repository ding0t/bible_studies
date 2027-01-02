# Moving the site to Zensical

Started 2026-12-09. [Zensical](https://zensical.org) is the static site generator from the team
behind Material for MkDocs. Material went into maintenance mode in November 2025, with 9.7.0 its
last release: critical and security fixes for at least twelve months, no new features. MkDocs 1.x
itself is unmaintained. Zensical reads the same Markdown, and the `classic` theme variant keeps
Material's look.

The aim is to move the site onto Zensical, use its own features wherever they fit, and keep
MkDocs building the live site until the switch.

## Where it stands

| Step | State |
|---|---|
| Zensical 0.1.6 builds the site from the unchanged `mkdocs.yml` | Done: about 12 s against MkDocs' 30 s on this Mac |
| `zensical.toml`, the native configuration | Done. Zensical reads it before `mkdocs.yml` |
| Drafts left out of the build | Done: `draft_docs` in `zensical.toml`, written from frontmatter by `utils/zensical_drafts.py` |
| Navigation | Done: a `.nav.yml` beside each `.pages` (awesome-nav; `"*"` where awesome-pages had `...`). The sidebar order matches |
| `docs/overrides/main.html` and `sitemap.xml` | Done: one template each, rendered by both builders |
| `docs/overrides/partials/palette.html` | The Read and Dictionary links in the top bar, before the theme's own light and dark switch. Written for both builders; compare it with the theme's copy when the theme changes |
| MkDocs pinned in the deploy (`deploy.yml`) | Done: the versions that built the live site on 2026-12-09 |
| The hooks | 6 of 17 done: songbook, memory verses, Hebrew and Greek cards, Hebrew writing sheets and the subject wheel are macros in `macros/` (below) |
| The switch | Not started (below) |

Until the switch, a change to `mkdocs.yml` is made in `zensical.toml` too, and a change to a
`.pages` file is made in the `.nav.yml` beside it.

Try it:

```bash
python3 utils/zensical_drafts.py            # after adding or publishing a draft
uvx zensical serve                          # drafts shown, as under mkdocs serve
uvx zensical build                          # writes site/
```

A Zensical build today lacks the output of the hooks still in `hooks/`: no series weeks or
prophecy ledger, no study sheet or "How this study was checked" panel, no verse pop-up data, and no
`llms.txt`. The songbook, the memory verse and word cards, the writing sheets and the subject wheel
are there.

## Macros

`macros/` is loaded by the macros plugin under both builders (`mkdocs.yml` and `zensical.toml`), so
a page's call works in MkDocs now and in Zensical after the switch. A page opts in with
`render_macros: true` in its frontmatter; on any other page a `{{` is left as written. Each module
reads its data from `docs/data/` when called, so a re-export shows on the next preview. The HTML a
macro returns must open on a block element (a `<div>`), or Markdown wraps it in a paragraph.

| Macro | Page |
|---|---|
| `{{ songbook("<group>") }}`, `{{ songbook_occasions() }}`, `{{ songbook_jesus() }}` | `resources/songbook.md` |
| `{{ memory_verses() }}`, or one set: `{{ memory_verses("foundations") }}` | `resources/memory-verses.md` |
| `{{ hebrew_cards("<deck>") }}`, `{{ greek_cards("<deck>") }}` | the card pages under `hebrew/` and `greek/` |
| `{{ hebrew_writing() }}` | `hebrew/writing-sheets.md` |
| `{{ subject_wheel() }}` | `index.md` |

Each was checked against the old hook's HTML from the same build: identical under MkDocs except
that the memory verse deck's font link now sits inside the deck.

## What Zensical cannot do yet

- **No `hooks:`.** The migration guide lists `hooks` as the one unsupported `mkdocs.yml`
  setting. The replacement is a Python Module API, "up next" on the roadmap and first offered to
  Spark members (the paid membership; one for individuals is planned for early 2027). Its shape is
  not published.
- **A plugin it does not list is ignored silently**, and so is `hooks:`: a build that succeeds
  proves nothing about the hooks' output.
- **Templates are MiniJinja**: no Python method calls (`dict.update`, `str.startswith`), and no
  `page.file`. Using an undefined value stops the build.
- **`draft: true` is honoured only on blog posts**, hence `draft_docs`.
- **The link checker misreads a link that wraps onto the next source line.** It reports four
  that all resolve: in `glossary.md` (three) and `about/key-takeaways.md`.

The macros plugin does run, with Python: a page can call `{{ songbook("easter") }}` and get HTML
back from a function in a local module. Its page hooks (`on_pre_page_macros`,
`on_post_page_macros`) do not run (tested 2026-12-09), so a macro acts only where a page calls it.

## The hooks, and where each goes

Three routes. **Native**: a Zensical feature replaces the hook. **Macro**: the page's marker comment
becomes a macro call. **After the build**: a Python pass over `site/` once `zensical build` is done,
for whatever acts on every page or on the whole site. That route works today, but `zensical serve`
does not run it, so a preview lacks its output until the Module API arrives.

| Hook | What it does | Route |
|---|---|---|
| `draft_pages.py` | Drafts out of the build | **Native**, done: `draft_docs` |
| `llms.py` | `llms.txt`, a Markdown copy of each page, the FAQ's question list | **Native** `llmstxt` plugin for the first two, with `content.action.copy` ("Copy as Markdown" on each page); a macro for the FAQ list |
| `songbook.py`, `memory_verses.py`, `hebrew_cards.py`, `greek_cards.py`, `hebrew_writing.py`, `subject_wheel.py` | Replace a marker comment with generated HTML | **Macro**, done |
| `prophecies.py` | The ledger where a page has a marker; a line on every commentary chapter page | **Macro** for the markers; the chapter pages **after the build** |
| `youth.py` | A youth page from `docs/data/youth/<slug>.toml` | **Macro** on each youth page |
| `series.py` | The weeks on a series page; "Week 2 of 7" on each study in a series | **Macro** on the series pages; the per-study line **after the build** |
| `section_plates.py` | A strip of plates and comics on each section's landing page | **Macro** on the eleven landing pages |
| `comics.py` | A comic's phone version, and its share picture as the page's link preview | **After the build** (the embed and the `og:image` tags) |
| `videos.py` | The comic's video under the comic | **Macro** beside the comic embed, or **after the build** |
| `new_pages.py` | "New" on a page and in the sidebar for 30 days | **Native** `status: new` in frontmatter, written and cleared by a dated script (a source edit, unlike the hook), or **after the build** |
| `study_sheet.py`, `study_checks.py` | The group sheet and the checks panel on every study | **After the build** (they already work on the finished HTML) |
| `popups.py` | The pop-ups' "in these studies" data | **After the build** |

## New features worth taking

In `zensical.toml` now: footnote tooltips (a study's numbered note opens where the reader is),
abbreviation tooltips, and previous and next links at the foot of each page.

Ready once the site builds on Zensical:

- **Instant navigation and prefetch**: pages swap without a full reload. First the pop-ups and the
  React tools must mount again on Zensical's page-change event; today they mount once, on load.
- **`llmstxt` with "Copy as Markdown"**: above.
- **`social`**: a link-preview card drawn for each study with its own title, where today every
  page shares the site banner (`main.html` keeps a page's own `image:` either way).
- **`meta-descriptions`**: a description from a page's opening paragraph wherever frontmatter has
  none; frontmatter descriptions are kept as written.
- **`optimize`**: compresses PNG and JPEG at build time (needs `pngquant` for PNG).
- **The `modern` theme variant**: Zensical's own look. Compare it side by side before choosing.
  The site's CSS and the React tools' palette bridge (`tools.css`) are written against `classic`.
- **Anchor redirects** (`redirects`): an old `#heading` can point to its new page, for a section
  moved out of a study.

## The switch

1. Port the hooks by the table above, each checked against today's MkDocs output for the same
   pages.
2. In `.github/workflows/deploy.yml`, run `python3 utils/zensical_drafts.py --check`, then
   `zensical build`, then the after-the-build pass, in place of the MkDocs build. Pin the Zensical
   version.
3. Point the commands at Zensical: `AGENTS.md`, `docs/dev/commands.md`, `docs/dev/architecture.md`,
   `docs/dev/CONTRIBUTING.md`, `README.md`, and the skills that run `mkdocs build` (develop-,
   simplify- and youth-bible-study).
4. Delete `mkdocs.yml`, the `.pages` files and `hooks/draft_pages.py`.
