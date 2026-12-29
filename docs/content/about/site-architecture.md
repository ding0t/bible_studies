---
title: "How This Site Is Built"
category: "other"
description: "The tech behind this site: mkdocs with React tools bundled in, the develop-bible-study skill, the Bible-text/Jewish-literature data pipeline, and how it all deploys"
tags: ["architecture", "mkdocs", "mermaid", "tech-stack"]
draft: false
date_created: 2026-07-19
date_modified: 2026-12-29
ai_provider_models:
  - anthropic/claude-opus-5
  - anthropic/claude-opus-5.5
  - anthropic/claude-opus-5.6
  - anthropic/claude-sonnet-5
---

# How This Site Is Built

This site is two independent tools stitched into one deploy, plus a content-authoring pipeline that produces what they serve. None of what's below is required reading to use the site — it's here for anyone curious how a personal Bible-study project ended up with its own Hebrew/Greek word-study database and Mishnah lookup tool.

## Build & deploy

**[mkdocs-material](https://squidfunk.github.io/mkdocs-material/)** serves every page on this site — every study, commentary and resource under `docs/content/`, and both interactive tools. The prophetic timeline and the genealogy viewer are ordinary mkdocs pages with a [React](https://react.dev/) bundle mounted into them, so they sit inside the site's own sidebar, search and dark-mode toggle rather than in a shell of their own.

It was not always one system. Until August 2026 the two tools were a separate [Astro](https://astro.build/) project whose output was stitched into mkdocs' site directory at deploy time. Two builds meant two ideas of where the site root was, and when the site moved to a custom domain the mismatch made every tool asset 404 — silently, because the pages still rendered, just without their JavaScript. One build cannot disagree with itself:

[![Study markdown carries title, category, zadok_year and gregorian_year. build-events.js scans that frontmatter into events.json, which with the genealogy JSON files feeds the esbuild bundles; they are written into docs/content/assets/js as ordinary site assets. mkdocs build takes the markdown and those assets together, so every page and both tools come from one build, and the site is deployed to Cloudflare Workers. A dashed note recalls the two builds before August 2026.](../assets/img/about/one-build.svg)](../assets/img/about/one-build.svg)

`docs/data/events.json` is the seam between the prose and the tools: a small Node script (`app/scripts/build-events.js`) reads every study's `zadok_year`/`gregorian_year` frontmatter and writes a flat JSON file the timeline imports at build time. Studies stay plain markdown and know nothing about the timeline — which is what let the site go from a single Astro app, to a split, and back to one build, without rewriting them. (Design history: `docs/superpowers/specs/2026-07-09-mkdocs-astro-split-design.md`.)

mkdocs-material extras actually in use here: **awesome-pages** (nav builds itself from the directory tree — no manual nav config), **admonitions** (the `!!! note` boxes), **Mermaid diagrams** (via `pymdownx.superfences`; the diagrams on this page are SVGs drawn by `utils/build_about_graphics.py`), and the light/dark toggle in the header.

## Writing a study: the develop-bible-study skill

New studies aren't just written — they go through a defined process: scope the passage and genre, work through historical context, literary context, and original-language word studies *before* any theology or application gets drafted (the skill's own stated rule: reaching for a conclusion before establishing context means stopping and going back a phase). Every study ends with a **References & Recommended Reading** section naming every source actually used, restricted or copyrighted ones included by name with attribution.

Progress on an in-flight study is tracked in a structured YAML file (`references/study-state/<slug>.yml`) — not because the process needs bureaucracy, but so a study can be picked back up in a later session (or by a different agent) without re-deriving where the research left off.

## The data pipeline behind word studies and cross-references

None of this is part of the deployed site — it's local tooling under `references/build/` that *produces* content (Hebrew/Greek word data, cross-reference links) which then gets committed as ordinary markdown/JSON:

[![Three stages of local tooling. The text pipeline: open-data submodules (MACULA Greek and Hebrew, morphhb, SBLGNT, Strong's, STEPBible) and eBible.org (WEB, Brenton LXX, Tischendorf) build bible-text.db, open plus restricted-nc, which query.py reads. External and cached: Sefaria-Export goes to the sefaria.py fetch-and-cache with no database; commercial study Bibles go to study-notes.db, quotation-only and stored outside this repo. Generated pages: study markdown's primary_passage and bible_references feed commentary_index.py, which writes the Bible commentaries, and section_index.py, which writes the nav landing pages.](../assets/img/about/data-pipeline.svg)](../assets/img/about/data-pipeline.svg)

Two databases, two different safety postures, on purpose: `bible-text.db` holds open and restricted-non-commercial data and lives inside this repo's directory tree (gitignored, regenerable). `study-notes.db` holds commercial study-Bible commentary — every source in it is quotation-only — and is built **entirely outside** this repo, on the machine's own storage, never even gitignored-but-present. `sefaria.py` doesn't use either database: Mishnah/Talmud addressing (chapter + mishnah/daf) doesn't fit a Bible book/chapter/verse schema, so it's a standalone fetch-and-cache instead.

The two `*_index.py` generators solve the same problem in the same way: scan this repo's own content frontmatter, write markdown directly into `docs/content/`, and only ever touch a clearly delimited auto-generated section (`<!-- ...-index:auto-start/end -->`) so hand-written prose around them survives re-runs. `commentary_index.py` links a Bible chapter to every study that treats it; `section_index.py` generates the landing page for every directory (fixing what would otherwise be mkdocs falling through to the first alphabetical page when you click a nav section with nothing to show).

There's also an in-progress, not-yet-integrated piece: `references/build/twot/`, an OCR/segmentation pipeline for the Theological Wordbook of the Old Testament. The TWOT root numbers the site uses come from the Open Scriptures Hebrew lexicon instead (`twot_strongs_map.json`: Strong's number → TWOT root, word and short definition); the fuller entry-discussion-text extraction is real work-in-progress, not wired into anything above yet.

## Quick reference

| Tool | What it does | Docs |
|---|---|---|
| `mkdocs.yml` | Builds `docs/content/` into the main site | [CONTENT_GUIDE.md](https://github.com/ding0t/bible_studies/blob/main/docs/CONTENT_GUIDE.md) |
| `app/` | React components for both tools, bundled into the site by esbuild | `app/docs/` |
| `.claude/skills/develop-bible-study/` | The exegesis-then-hermeneutics writing process | [SKILL.md](https://github.com/ding0t/bible_studies/blob/main/.claude/skills/develop-bible-study/SKILL.md) |
| `references/build/build.py` | Builds `bible-text.db` from open Bible-text/lexicon sources | [references/README.md](https://github.com/ding0t/bible_studies/blob/main/references/README.md) |
| `references/build/query.py` | CLI for word/concordance/domain/verse lookups against `bible-text.db` | same |
| `references/build/sefaria.py` | Fetches/caches Jewish literature (Mishnah, Talmud) from Sefaria | [jewish-sources.md](../resources/jewish-sources.md) |
| `references/build/build_study_notes.py` | Builds `study-notes.db` from commercial study Bibles (external storage) | [references/README.md](https://github.com/ding0t/bible_studies/blob/main/references/README.md) |
| `references/build/commentary_index.py` | Auto-links Bible commentary chapters to the studies that treat them | same |
| `references/build/section_index.py` | Generates nav landing pages for every content section | same |
| `.github/workflows/deploy.yml` | Bundles the tools, builds mkdocs, deploys to Cloudflare Workers | — |

## Source

Like every study on this site, the code is public: [github.com/ding0t/bible_studies](https://github.com/ding0t/bible_studies).
