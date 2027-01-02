# References

Supporting material for developing studies in this repo — see the [develop-bible-study skill](../.claude/skills/develop-bible-study/SKILL.md) for the process this feeds into.

**Two separate databases, two separate safety postures — don't confuse them:**

- **`references/build/out/bible-text.db`** — Bible text, morphology, cross-references. Sources are open or restricted-nc. Gitignored build artifact, lives *inside* this repo's directory tree at `references/build/out/`.
- **`references/build/study_notes/` → `study-notes.db`** — commercial study-Bible commentary (ESV Study Bible, Cultural Backgrounds Study Bible, etc.). Every source here is `quotation-only`. Built and stored **entirely outside this repo's directory tree**, on the external reference volume (`$BIBLE_MEDIA_ROOT/local-only-build/study-notes.db`, see **External material and `BIBLE_MEDIA_ROOT`** below) — not just gitignored, actually not present anywhere under `bible_studies/`. This is deliberate: `quotation-only` data gets the stronger isolation, not just a `.gitignore` line. If you're ever tempted to add a new commercial-study-Bible extraction, **use this system, not a new one** — see the section below before writing new extraction code.

A third script, `references/build/commentary_index.py`, is different in kind from the two databases above — it doesn't ingest any external source. It scans the `primary_passage` and `bible_references` frontmatter of this repo's own subject sections under `docs/content/` (the allow-list in the script's `SUBJECT_DIRS`) and maintains an auto-generated cross-reference section inside `docs/content/commentaries/<NN>-<book>/` (a chapter file and a book `index.md` per referenced book/chapter), so a reader looking at a commentary page can see which studies actually treat that passage. It writes directly into committed content — run it after adding or editing a study's reference frontmatter (`uv run python commentary_index.py`). It's idempotent and only ever touches the content between `<!-- commentary-index:auto-start -->` / `...auto-end -->` markers, so hand-written commentary prose around that section is never overwritten. See the develop-bible-study skill's Phase 7 for why every study should populate `primary_passage`/`bible_references` — a study missing both is simply invisible to this index, not an error.

A fourth, `references/build/sefaria.py`, fetches Jewish literature (Mishnah, Talmud, etc.) from [Sefaria](https://www.sefaria.org)'s public [Sefaria-Export](https://github.com/Sefaria/Sefaria-Export) data — used to verify/quote the Mishnah Pesachim citations in the Last Supper study directly against primary text instead of secondary summaries. See [docs/content/resources/jewish-sources.md](../docs/content/resources/jewish-sources.md) for licensing detail (varies by translation — check before quoting) and usage. Fetch-and-cache only, like `ingest_ebible()`; deliberately not a `bible-text.db` table since Mishnah/Talmud addressing doesn't fit that schema's Bible book/chapter/verse columns.

A fifth, `references/build/section_index.py`, fixes a real site bug rather than adding a source: `mkdocs-awesome-pages-plugin` falls through to the first alphabetical leaf page whenever a nav section has no `index.md` (e.g. clicking "Studies" landed on whatever the first archaeology study happened to be). It scans every `docs/content/` directory and generates a card-grid landing page for any directory that's missing one — a category's live studies, or a section's subsections — filtering `draft: true` automatically since the site is public. Same delimited auto-section pattern (`<!-- section-index:auto-start -->`/`...auto-end -->`) as `commentary_index.py`; safe to add hand-written intro prose around the generated grid. Run it after adding a new study or a new top-level content section (`uv run python section_index.py`).

## Quick guide: which source, and is it safe to use freely?

| Need | Source | License tier | Use in a study how |
|---|---|---|---|
| Hebrew/Greek text, morphology, lemma, gloss | `open-data/morphhb`, `open-data/macula-greek`, `open-data/macula-hebrew`, `open-data/sblgnt` | open | Cite freely, quote at length if useful |
| Semantic domains (Louw-Nida / SDBH) | `open-data/macula-greek`, `open-data/macula-hebrew` | open (one field caveat — see [docs/content/resources/public-data-sources.md](../docs/content/resources/public-data-sources.md)) | Cite freely |
| English translations (KJV, ASV, WEB, BSB, etc.) | `open-data/scrollmapper-bible-databases`, eBible.org sources (`ebible-eng-web`, `ebible-grcbrent`, `ebible-heb`, `ebible-grc-tisch`) | open | Quote freely, name the translation |
| Cross-references | `open-data/scrollmapper-bible-databases` (OpenBible.info data), `open-data/stepbible-data` | open | Cite freely |
| Harmony of the gospels, OT parallels, names of God, NT quotations of the OT, miracles, prophets, NT letter structure | STEP Bible's web app (`github.com/STEPBible/step`, BSD-3-Clause), fetched at a pinned commit by `build.py` into work `step-lists` — `bible_lists` | open | A map and a completeness check; cite STEP Bible by name, never as evidence |
| Which ESV word renders which Hebrew/Greek word | `open-data/stepbible-data` TTESV (CC BY-NC), joined to the ESV in `study-notes.db` — `study_esv_tags` | tags restricted-nc, ESV words **quotation-only** | Check what the ESV translates; never quote the words beyond the ESV's allowance |
| Dead Sea Scrolls (biblical) | `restricted-data/dss` | restricted-nc | Cite with attribution; never reproduce wholesale |
| Dead Sea Scrolls (sectarian: 4Q174, 4Q175, 4Q252, 1QS, CD, 11Q13…) | `restricted-data/dss`, every line in `dss_lines` — `dss_text` (scroll, column or fragment, line; or a Hebrew search) | restricted-nc | Cite by siglum, column, line (4Q174 1-2 i 11); quote briefly; weigh `extant_words` |
| The Targums (Onkelos, Pseudo-Jonathan, the Fragment Targum, Jonathan on the Prophets, the Writings) | Sefaria-Export, fetched by `build.py` `ingest_targums` into `targum-*` works, Masoretic numbering — `bible_verse(translation='targum-jonathan')` | open (Aramaic public domain, Onkelos CC BY-SA; English only where Public Domain or CC0) | Quote freely; date each Targum by sources.toml [profiles.targums] — every one is later than the New Testament |
| Edersheim, *Life and Times of Jesus the Messiah* (1883), Appendix IX: OT passages read of the Messiah in rabbinic writings | `$BIBLE_MEDIA_ROOT/reference/edersheim/` (CCEL text) — `edersheim.py` / `edersheim_messianic` | open | A finding list: follow each pointer to the Targum or midrash, and date that |
| Clause syntax, coreference, Hebrew construct state / verb conjugation | `bible-text.db` `morphology` table (MACULA columns) — `query.py syntax` / `bible_syntax` | open | Cite freely; see the syntax section below for what the annotation does and doesn't cover |
| Hebrew paragraph breaks, minor (samekh) and major (pe), as the Leningrad Codex marks them | `literary_units`, read from `open-data/morphhb` (work `morphhb-wlc`) — `bible_section` / `query.py section` | open | Cite freely. A medieval manuscript's witness to where the text turns; other manuscripts place some breaks differently. Psalms and Obadiah have none |
| Byzantine/TR Greek, BHSA syntax trees, Mounce dictionary | `restricted-data/*` | restricted-nc | Fine to use and cite now (site is non-commercial); flag if that ever changes. **BHSA is not ingested** — see the syntax section below for why MACULA is the better first stop |
| Jewish literature (Mishnah, Talmud) for cultural/historical background | `references/build/sefaria.py` (Sefaria-Export) | varies per translation — check before quoting | Prefer a CC0/CC-BY/public-domain version; cite the specific version quoted |
| Deuterocanonical / extra-biblical books (Tobit, 1-2 Maccabees, Sirach, 1 Enoch, Jubilees…) | `open-data/scrollmapper-bible-databases-deuterocanonical` — **raw files only**, `sources/<lang>/<book>/<book>.{json,md}`. `build.py` does not ingest this English text. The **Greek** of fourteen of these books (Tobit, Judith, Wisdom, Sirach, Baruch, the Letter of Jeremiah, Susanna, Bel, 1–4 Maccabees, 1 Esdras, the Prayer of Manasseh) **is** queryable, as Brenton's Septuagint (`ebible-grcbrent`; see the Septuagint section below) | text: public domain by age (the English is the KJV Apocrypha rendering); the dataset itself carries no license file | Quote the text with attribution, naming it as the KJV Apocrypha. Cite as an **extra-biblical historical witness**, never as Scripture — and note the upstream README's framing of these books as "perfectly valid scripture" is not this site's position |
| Early church writings to about AD 200, and Eusebius | `bible-text.db` works `fathers-*`, from `fathers.toml` by `fathers_text.py` — `fathers_read`, `fathers_search`, `fathers_on_passage` ([below](#the-early-church-writings-in-the-database)) | open (Apostolic Fathers and Aristides CC BY-SA 4.0, the rest public domain) | Quote with the edition named, the date, and any doubt about the author |
| Later church fathers, and critical editions in Greek and Latin | `$BIBLE_MEDIA_ROOT/reference/patristics/` (external, see below) | mixed: NPNF **open**, Apostolic Fathers Greek **unknown/restricted** | Quote NPNF freely with attribution; quote the Greek corpus briefly, never redistribute |
| Fee & Stuart methodology, Stevens word-study method | Locally-synthesized into the skill files themselves | n/a | Already rewritten in our own words — cite the skill, not the source, for the *method*; don't reproduce the original PDFs' text |
| TWOT word-study entries | `references/build/twot/twot_strongs_map.json` (committed) for id/lemma/gloss; full discussion prose is local-only, uncommitted OCR work | map: open (Open Scriptures Hebrew lexicon, CC BY 4.0); prose: quotation-only | Cite the root number freely. The gloss is mostly Brown-Driver-Briggs' and never TWOT's, so credit a definition to BDB (`bible_word`). Quote TWOT's own prose a sentence at a time, checked against the page |
| Dispensational commentary (*The Bible Knowledge Commentary*, Walvoord & Zuck, eds., 2 vols) | `$BIBLE_MEDIA_ROOT/reference/The Bible Knowledge Commentary (2 Vols).epub` (external, local disk) — **raw EPUB only**, not in either database, so `query.py` and the MCP tools cannot see it | **quotation-only** | Quote a sentence or two with attribution, naming the contributor of the book (Revelation: John F. Walvoord). Profile in `sources.toml`: `bible-knowledge-commentary` |
| Commercial study Bibles and translations (ESV Study Bible, both Cultural Backgrounds Study Bibles, NIV Biblical Theology, CSB Ancient Faith, NLT Life Application, NLT Christian Basics, NASB 1995/2020, **LSB 2021**, NA28 Greek NT) | `study-notes.db` (external, see above) | **quotation-only** | Quote a sentence or two with attribution in a study's References section; never reproduce a full note. Per-work caps differ and are recorded in the db's `works.license` column — **read that column, don't recall the number** (the NASB rows there are stale; see the permissions table below). The NIV's and NLT's are the strictest: 500 verses / 25% of the quoting work |

Everything except "open" and "restricted-nc" in that table is **not committed to this repo**.

### Keeping this table honest: `check_sources.py`

This table is what the develop- and review-bible-study skills consult before concluding a source is
unavailable, so when it falls behind what is actually on disk it produces confident wrong answers.
That has happened twice: `scrollmapper-bible-databases-deuterocanonical` was added as a submodule
and never documented, so a study asserted Tobit was unavailable while Tobit sat in
`references/open-data/`; and `hebrew-vocab-tools` was ingested into `bible-text.db` and cited by the
word-study skill while appearing nowhere here.

```bash
python3 references/check_sources.py          # from the repo root
python3 references/check_sources.py --quiet  # only problems
```

It reports two things. **Undocumented** (exit 1) is a directory under `open-data/` or
`restricted-data/` that this file never mentions — add a row. **raw-only** is a source that *is*
documented but that `build.py` does not ingest, so `query.py` and the MCP tools cannot see it and it
must be read as raw files; that list is currently
`scrollmapper-bible-databases-deuterocanonical`, `hebrew-vocab-tools`, `bhsa` and `mounce-dictionary`.
`stepbible-data` counts as ingested because parts of it are: the TIPNR proper names, the Greek
lexicon, the tagged Greek New Testament's numbers and the versification table. Its Hebrew lexicon is read as a raw file. Which ingests exist is read out of `build.py` itself, so adding one updates the
check for free.

### The source catalog (`references/sources.toml`)

One file holds three facts that used to live in three places that could disagree: **where** each
source is, **what tier** it sits in, and **how much** of it may be reproduced. `media_root.py`
(locations), `build.py` (licence string → tier), `study_notes_query.py` (quote allowance) and
`check_sources.py` (drift) all read it through `references/build/source_catalog.py`. Read it that
way too — a second parser is exactly how the three drifted apart before.

`check_sources.py` now fails if the catalog's raw-only list disagrees with what `build.py`
actually ingests, or if anything claims a tier `[tiers]` doesn't define.

`sources.toml` also carries a **profile per source** — `kind`, `edition`, `era`, `purpose`, `strengths`, `limits` — covering all 320 works. The licence tiers answer *may I quote this?*; profiles answer *should I be using this here, and what does it not tell me?*, which previously existed only as prose in [docs/content/scripture/translations.md](../docs/content/scripture/translations.md). The `edition` vocabulary (manuscript / diplomatic / eclectic / derived / translation) is taken verbatim from that page rather than invented here. There is deliberately no primary/secondary/tertiary field: that ranking is a property of the question, not the source. `check_sources.py` fails on a profile with an undefined kind or edition, on a text-bearing source with no edition, and on any profile recording no `limits`. Read them with `source_catalog.profile_for(work_id)` or the `source_profile` MCP tool.

It is TOML, against this repo's YAML habit, for one concrete reason: `check_sources.py` is
documented as runnable from a bare `python3` with no `uv sync`, and PyYAML is not importable there
while `tomllib` is. `license_map.yml` was folded into its `[license_map]` table on 2026-09-18,
verbatim and verified identical.

### External material and `BIBLE_MEDIA_ROOT`

**This repository is public.** Committed files should say what a source is and how much of it may be
quoted; they should not publish the layout of anyone's disks. The commercial study-Bible EPUBs, the
TWOT scans, the patristics corpus and the databases built from them live on an external volume whose
location is a property of one machine, so every script resolves it through an environment variable
rather than a hardcoded path:

```bash
export BIBLE_MEDIA_ROOT=~/bible-media   # the default if unset; .env is gitignored
```

`references/build/media_root.py` is the single place that resolves it, and supplies
`local_only_build()`, `reference_dir()`, `bibles_dir()`, `resources_dir()`, `study_notes_db()` and
`lexicon_restricted_db()`. Anything that will fail without the volume should call
`require_media_root()` or `require_study_notes_db()` — the drive being unmounted is routine, and
several study-state files record whole research sessions spent unaware it was silently absent.

Paths in this file are written as `$BIBLE_MEDIA_ROOT/...` for that reason. Historical records —
`references/study-state/*.yml` and `references/build/twot/PLAN_derivative_structure.md` — keep the
absolute paths they were written with, because they are an audit trail of what happened, not
configuration.

## bible-text.db — text, morphology, cross-references

```bash
git lfs install                         # once per machine; one Hebrew file needs Git LFS
git submodule update --init --depth 1   # the source texts, if you cloned without them; add --force to finish a broken download
cd references/build
uv sync
uv run python build.py
```

**Or download the open edition** with `uv run python fetch_open_edition.py`: one checked file, no sources needed. It
leaves out the non-commercial texts (the Dead Sea Scrolls among them), texts with no clear terms, and MACULA's
semantic-domain codes. A lookup that finds nothing there says so. It answers every other question as a full build does.

Gitignored, fully regenerable (`references/build/out/`, `references/build/cache/`). Ingests every `open-data/` submodule. Texts their publishers offer only as downloads (BSB, WEB, UBS dictionaries, BDB, Targums) come from the `bible-source-files` submodule, our own exact copies, by way of `source_files.fetch`; the publisher is asked only for a file we do not hold. See `references/build/schema.sql` for tables (`works`, `verses`, `morphology`, `notes`, `cross_references`, `literary_units`) — every row traces to a `work_id` in `works`, which carries `license_tier`, so check that before citing a row:

```sql
sqlite3 references/build/out/bible-text.db "SELECT work_id, license_tier FROM works;"
```

### `(book, chapter, verse)` is not an identity — two ways it fails

The schema treated the reference tuple as if it were a key. It is not, and the two failures are independent:

1. **Not unique within a work.** Nothing enforced one row per reference, and it wasn't true: upstream scrollmapper ships each verse many times over (ASV: 217,714 rows for 31,102 references) with the copies differing in whitespace, so 28,674 references carried two or three rows across 38 works — and `lookup_verse`'s `fetchone()` returned whichever SQLite reached first. Fixed at ingest (normalize whitespace; where copies still differ keep the one with the most words, since the disagreements are lost word separators) and now enforced by `idx_verses_unique`. It also un-inflated KJV Psalm 119 from 198 verses to 176.
2. **Not an identity across works.** Uniqueness within a work says nothing about whether the same tuple means the same verse in another one. It often doesn't — see below.

### Query traps — results that are wrong and look fine

Every entry here is a real defect that reached a draft. They share a shape: the query succeeded, the
number was plausible, and nothing in the output said otherwise. The tooling now says otherwise where
it can, but the habit is the actual guard — **when a count is surprisingly small, it is more often
the query than the corpus.**

- **A lemma is a filing decision, not a fact about the text.** `query.py concordance δεῖ --book John`
  returns **one** row for the whole gospel. John uses the verb repeatedly; MACULA files most of those
  occurrences under δέω, its dictionary head. The count is a count of *rows filed under a lemma
  string*, which is not the same question as "how often does this word appear". `query.py` now emits
  a `lemma_sanity_warning` when the bare string appears in far more verses than the morphology
  returns rows — but it only fires above a threshold, so a quiet result is not a cleared one.
- **A zero is ambiguous three ways** and the query cannot tell you which: the word genuinely is not
  there; the reference is in the wrong versification scheme (see
  the **Versification** section below); or the work is
  present on disk but **not ingested**, so nothing was ever searched (`check_sources.py`'s raw-only
  list). `_empty_result_reason` in `query.py` distinguishes these where it can.
- **A root is not a meaning.** עָלָה occurs 889 times and means "go up"; calling it "the verb used of
  raising from the dead" because it appears in a resurrection passage is the root fallacy with a
  database behind it. Frequency is the tell — a word common enough to appear anywhere proves nothing
  by appearing here. Both skills check for this; see review-bible-study Phase 3.
- **An exhaustiveness claim needs a re-run, not a memory.** "The only occurrence", "nowhere else",
  "clothes nobody else in the book" — that last one shipped, and Babylon wears βύσσινος six verses
  before the bride does (Revelation 18:16). `npm run validate` check 18 flags these when they share
  a line with Greek or Hebrew; it can only ask.
- **Counting across works multiplies by editions held.** A whole-corpus scan of the Greek returns one
  hit per edition, so a word in one verse can report as three. Scope the query to a single work.

### Guards, and how to run them

Four checks exist because each of the above got through review at least once. None replaces reading;
all of them fail loudly where reading failed quietly.

```bash
cd references/build
uv run pytest tests/test_invariants.py     # every declared table has rows; every ingested work has content
uv run python verify_claims.py             # re-run the SQL behind studies' recorded claims, compare to expect:
uv run python cross_study_claims.py --min-studies 4   # chapters several studies treat — where contradictions hide
uv run python cross_study_claims.py "Matthew 24"      # what each of them actually says about one
```

- **`tests/test_invariants.py`** asserts that a table declared in `schema.sql` is not empty. The
  `notes` table was empty in **every build** for months — nothing queried it, so nothing noticed, and
  studies were written past a 22,000-note corpus that was not there. A table that is legitimately
  empty goes in `MAY_BE_EMPTY` **with its reason as the dict value**; an exemption without a recorded
  justification is how that class of bug survives the sweep that was looking for it. (The diagram
  sweep learned the same lesson: `timeline` blocks were exempted for "sizing themselves", which they
  do not, and five stayed unreadable through the pass built to catch exactly that.)
- **`verify_claims.py`** reads `claims:` blocks from `study-state/<slug>.yml` — a SQL query, and the
  number the study printed — and re-runs them. A study saying "nine times" stays true only until the
  corpus or the query changes; this notices. Add a block when a study rests weight on a count.
- **`cross_study_claims.py`** answers a question no phase of either skill asks: *what do the other
  studies say about this chapter?* Every review phase checks a study against **sources**; this checks
  studies against **each other**. It cannot judge, only lay the sentences side by side. Ninety-seven
  chapters are cited by three or more studies, and the contradictions found this way — Noah taken
  before the flood in one section and preserved through it in four, a prayer in one study assuming
  the Mark 13:32 reading a sibling study exists to refute — were all in the top of that list.

### Two works that look like Semitic originals and are not

- **`ebible-hebsg`** is the Salkinson-Ginsburg Hebrew New Testament (1885/86) — two Hebraists, Isaac Salkinson and Christian David Ginsburg, and the edition most often meant when "two Hebrew scholars" comes up. It is nonetheless a **translation from the Greek**, distinguished from Delitzsch by confining itself to vocabulary attested in the Tanakh. Held here precisely so the two can be read against each other; neither attests a Hebrew original.
- **`ebible-heb`** is titled "Delitzsch Hebrew Bible (OT+NT)" and carries a full Hebrew New Testament — 1,071 verses in Matthew alone. That is Franz Delitzsch's **19th-century translation of the Greek into Hebrew**, not an ancient witness. It is not evidence of a Hebrew original and must never be cited as such.
- **The Syriac Peshitta** sits on disk at `open-data/scrollmapper-bible-databases/sources/syr/Peshitta/` (public domain, **not ingested**). It is New Testament only — every OT row is empty — and it is a **translation from Greek**, its standard form dating to the early 5th century. Its proper use is versional evidence in textual criticism: a Peshitta reading attests what Greek text its translator had. "Peshitta primacy", the claim that the Aramaic precedes the Greek, is a fringe position and a Hebrew Roots staple; see [the site's own position](../docs/content/israel-and-church/hebrew-roots.md) before leaning on it.

**Provenance note on `ebible-hebsg`, recorded 2026-09-03.** Ken Johnson (Bible Facts) argues that the *original* Salkinson-Ginsburg carries readings in 1-2 Thessalonians that later editions removed to conform it to the Received Text, and that those readings are attested in earlier Hebrew manuscripts. Whether our copy — eBible's edition, USFM dated 2025-05-07 — is unedited in that sense is unresolved. Pinning what it actually reads now, so a specific claim can be checked in one line later rather than re-derived:

- **2 Thessalonians 2:6** — <span dir="rtl">וְכֵן יְדַעְתֶּם אֶת־אֲשֶׁר יַעַצְרֶנּוּ עַתָּה לְמַעַן יִגָּלֶה בְּעִתּוֹ׃</span>
- **2 Thessalonians 2:7** — <span dir="rtl">כִּי סוֹד הַפֶּשַׁע כְּבָר הֵחֵל לְהוֹצִיא פְעֻלָּתוֹ אֶפֶס הָעֹצֵר יַעַצְרֶנּוּ עַד אֲשֶׁר יוּסַר מִתּוֹךְ הַמְּסִילָּה׃</span>

Two features of verse 7 are worth having on record. Salkinson names an explicit personal restrainer, <span dir="rtl">הָעֹצֵר יַעַצְרֶנּוּ</span> ("the restrainer will restrain him"), where Delitzsch is vague. And he closes <span dir="rtl">מִתּוֹךְ הַמְּסִילָּה</span>, "out of the midst of the highway" — <span dir="rtl">הַמְּסִילָּה</span> has no counterpart in the Greek, which reads only ἐκ μέσου, "out of the midst". That is a genuine plus against the Greek; whether it reflects an earlier Hebrew reading or a translator supplying an idiom (a bare <span dir="rtl">מִתּוֹךְ</span> reads awkwardly in Hebrew) is exactly the open question, and 2 Thessalonians 2:7 carries weight in [the rapture study](../docs/content/last-things/rapture.md), so settle it before citing it.

The genuinely ancient Aramaic in this repo is **biblical Aramaic in the Old Testament** — Daniel 2:4b–7:28 and Ezra 4:8–6:18, 7:12–26 — carried by the WLC with full MACULA morphology (Daniel 2 alone has 1,321 tagged words). That is primary-source Aramaic, and it is queryable now.

### Scripture links — the first table this repo derives rather than ingests

## Taking on a new source

Once a source is ✅: fork under `ding0t` on GitHub, add as a git submodule at `references/open-data/<name>/`, and record the fork URL + submodule path in this table.

Once a source is 🟡: same fork/submodule process, but the target is `references/restricted-data/<name>/` instead — kept separate so the public/commercial-safety boundary stays a directory boundary, not something to remember. `references/open-data/` stays unconditionally-safe; `references/restricted-data/` is safe under current (non-commercial) use and needs a second look only if that ever changes.

See the [develop-bible-study skill](https://github.com/ding0t/bible_studies/blob/main/.claude/skills/develop-bible-study/SKILL.md) for how the resulting data gets used, and keep anything not ✅ or 🟡 out of `references/` entirely — that's what makes this repo safe to make public again (or to monetize, for the 🟡 tier) without a content audit.

## Berean: the BSB, the MSB, the Literal Bible and the Interlinear

The BSB's translators release everything public domain (dedicated 2023-04-30,
[berean.bible/terms.htm](https://berean.bible/terms.htm)). Added 2026-10-28 from two places, both
now kept in the `bible-source-files` submodule:

- **The BSB and MSB** from the [bsb2usfm](https://github.com/BSB-publishing/bsb2usfm) release
  `BEREAN_RELEASE` (v5.19), the publisher's own pipeline. The BSB used to come from scrollmapper;
  that copy pushed every list line into the following verse (1 Chronicles 1:29 lost Nebaioth to
  1:30, about 2,400 verses in all) and predated the current revision (John 2:4), so it is no
  longer ingested. Em dashes are closed up to match print.
- **The BLB and the interlinear tables** from the berean.bible download page, which has no git
  source. Each file's SHA-256 is its `source_commit`. To take an update, replace the file in the
  bible-source-files repository, then delete it from the cache.

| work_id | what | note |
|---|---|---|
| `berean-bsb` | Berean Standard Bible, 31,086 verses, 4,854 footnotes | quotable at any length. Footnotes give the translators' "Or ..." alternatives and textual notes |
| `berean-msb` | Majority Standard Bible, 31,098 verses, 6,646 footnotes | the Majority (Byzantine) Greek text in English: Matthew 6:13's doxology, John 7:53-8:11. Its footnotes name the critical text's reading ("CT does not include ..."). Pair with `scrollmapper-Byz` |
| `berean-blb` | Berean Literal Bible, 31,086 verses | upstream calls it "an early draft version"; [brackets] mark supplied words. A literal cross-check, not a quotation source |
| `berean-wlc`, `berean-greek` | The same tables as original-language text, 443,625 words in `interlinear_words` | every word the BSB translates, untranslated ones included, in the BSB's verse numbering, with its transliteration, the tables' parsing, the BSB English for it and that English's place in the BSB verse (`english_position`). Its own table so the WLC is not counted twice in `morphology`. Feeds the verse pop-up's original-language views (`export_popups.py`) |
| `berean-bib` | Berean Interlinear: the BSB translation tables, 386,070 rows in `word_alignment` | each Hebrew, Aramaic or Greek word with its Strong's number, parsing and BSB English, in original-language order. `query.py interlinear <book> <ch> <v> --interlinear bsb`, or `bible_interlinear(..., interlinear="bsb")`. No lemma; Greek is the tables' Nestle base text |

Both texts' footnotes go into `notes`, so `bible_verse` and `bible_passage --notes` return them
with every other work's.

**`section_headings` and `parallel_passages` — the BSB's structure.** 3,150 headings at five levels
and 2,028 parallel accounts, from the BSB's `\s1`/`\r` lines. `query.py section <book> <ch> <v>`
or `bible_section`: Matthew 6:9 sits in "The Lord's Prayer" (6:5-15), parallel Luke 11:1-4.
`passage_brief` returns it as `structure`, and `study_gaps`/`review_gaps` report a parallel
account a study never cites. Editorial: a map and a completeness check, never quoted as Scripture.
Two upstream lines drop the book code ("Song of Solomon 1:1–17|1:1-17"); the display text
supplies it.

[BSB-publishing/bsb-data-output](https://github.com/BSB-publishing/bsb-data-output) re-cuts the
same material, plus STEP and OpenBible data, without transliteration or parsing; the originals are
used instead. The Berean Emphasized Bible is unreleased.

## People and places: STEP's TIPNR and OpenBible geocoding

**`proper_names` and `name_references` — who a name means.** From `open-data/stepbible-data`'s
TIPNR (CC BY 4.0, STEP Bible / Tyndale House): 4,248 individuals (3,133 people, 1,003 places, 10
both, 102 other) and 32,873 verse references. One row per individual, so "Zechariah" is 29
people, each with parents, siblings, spouses, children and tribe as STEP name_ids. A suffix on a
link is a looser relation: (a) ancestor, (d) descendant people, (f) founder, (?) STEP's judgment
on an ambiguous text. Only the `@Brief` summary is kept. `query.py names Zechariah`, `query.py
names --book Exod --chapter 4 --verse 14`, or `bible_names`; `passage_brief` returns `names`.
`build/genealogy_check.py` compares this site's genealogy with it.

**`place_locations` — where a place is thought to be.** OpenBible.info's
[Bible Geocoding Data](https://github.com/openbibleinfo/Bible-Geocoding-Data) (CC BY 4.0), pinned
to commit `7eb18a5`: 1,342 places, 1,335 with coordinates. Each keeps its best identification's
score (0-1000) and the alternatives, because many sites are disputed: Emmaus has six candidates,
the best at 338. 1,172 link to a TIPNR individual; `bible_names` attaches the location.

## STEP Bible's reference lists: the harmony, parallels and names of God

**`reference_lists` — STEP's curated lists, one row per range.** Seven lists from STEP Bible's own
web app, which its STEPBible-Data repo does not carry: the **harmony of the gospels** (174 events,
each with every gospel's account), **OT parallels** (146: Kings beside Chronicles, the Ten
Commandments in Exodus and Deuteronomy), the **names of God** (with Hebrew, Strong's numbers and
STEP's counts: El Ro'i at Genesis 16:13 is one occurrence), **NT quotations of the OT** (471),
**miracles**, **prophets** (true, unnamed and false) and the **parts of each NT letter**
(salutation, thanksgiving, body opening and closing, greetings, signature, benediction; a range STEP
marks "?" is kept as `uncertain`). The app's repo is 525 MB, so `build.py` fetches the seven JSON
files at one pinned commit (`STEP_APP_COMMIT`) into the build cache, as it does the geocoding data.
`ot_in_nt_refs`' third column is the ESV's wording of the quotation and is dropped on the way in.

The harmony's and the OT parallels' pairings also go into **`parallel_passages`** under work
`step-lists`, beside the BSB's, so `bible_section`, `passage_brief`'s `structure` and `review_gaps`
report every account of a gospel event with no second code path. `bible_lists` (or
`query.lookup_lists`) answers "which entries touch this passage" or returns a whole list in order;
`passage_brief` returns the entries touching its passage under `structure.lists`.
`export_harmony.py` writes the harmony to `docs/data/gospel-harmony.json`, which the timeline reads
to put "Also told in …" under an event citing a gospel passage.

STEP's chronology (743 entries) is fetched the same way for **`step_chronology_check.py`**, which
compares this site's dates with STEP's `Hebrew_200_15` scheme (Masoretic numbers, 215 years in
Egypt, 15th-century Exodus, the line this site works to). STEP's AM and this site's AM are
different years — this site's AM 0 is 3959 BC, Ussher's 4004, STEP's timeline axis 4174 — so the
check compares AM with AM only where both are counting Genesis, compares calendar years after
Abram's call, and converts only this site's AM, by this site's own epoch. It also reads STEP's
year for single chapters (Daniel 7 is 555 BC), which carry STEP's 400-years-in-Egypt line only, so
it uses them only after the point where that line and `Hebrew_200_15` agree, and only for an event
citing the chapter's opening verse, the one that dates it. Measured 2026-11-02: 47 events matched,
32 to the year, 14 within five years; Malachi (430 BC here, 397 BC in STEP) is the one real gap,
and the reasons this site keeps 430 are in `study-state/chronology-anchors.yml`
(`settled_questions.malachi_date`). It reports and never edits. STEP's genealogy app is built from TIPNR, which
`genealogy_check.py` already compares, so it adds nothing to check against.

## unfoldingWord: the alignment and the grammar

Four CC BY-SA 4.0 sources submoduled 2026-09-05 and wired end to end, a fifth, the Translation Notes, and a sixth, the Greek Grammar (2026-11-06), added 2026-10-20 (for the quotations it names; its notes themselves were loaded 2026-11-06). They answer questions
nothing else here could.

**`word_alignment` — which original word each English word renders.** 475,036 rows from ULT, whose
USFM wraps every English word in a frame naming the Hebrew or Greek behind it. Query with
`query.py interlinear <book> <ch> <v>` or the `bible_interlinear` MCP tool. Everything else in this
database describes one side or the other; this and the Berean Interlinear (below) are the only links
between them, and they are the cheapest guard against a study resting a point on a translator's
choice. `query.py aligndiff <book> <ch> <v> [--verse-end N]` (the `bible_alignment_diff` tool, and
`words.alignment_differences` in `passage_brief`) compares the two for you: the original words the
ULT and the Berean render with no content word in common, and the words only one base text has
(Psalm 51's title, a verse boundary that falls elsewhere). It matches on the original word itself,
not the Strong's number, which the two write differently, and skips English that nested frames hang
on an article. See `alignment_diff.py`. `alignment_ranking.py` runs it over the whole canon and
writes [docs/dev/alignment-disagreements.md](../docs/dev/alignment-disagreements.md): the words
the two render differently most often (חֶסֶד, כַּפֹּרֶת, אַף, צָבָא…), a list a word study should
always check. Re-run it after `build.py`. Its ESV column comes from study-notes.db
(`study_notes_query.esv_renderings`, a whole-table read kept out of the MCP tools), and its *Kind*
and *Site follows* columns from `docs/data/word-renderings.toml`, the record of which rendering the
site follows and why. `--study <path>` lists a study's tagged words that are on the list.
It also writes `docs/content/assets/popups/renderings.json` (committed), which puts a
"Translations differ here" line on the word card: the BSB's and the ULT's renderings, and the site's
choice once its `status` is `decided`. **The ULT goes to the browser here, and only here**: CC BY-SA,
so it sits in its own file under its own licence and credit line, apart from the CC BY lexicon
data, and the ESV is never in it.

**It is many-to-many, and stays that way.** Genesis 1:1's "the heavens" comes back twice, rendering
both אֵת and הַשָּׁמַיִם, because the object marker has no English of its own and the alignment
frames nest. Collapsing rows that share an English phrase would throw the marker away and assert a
one-to-one mapping the Hebrew does not have; `tests/test_unfoldingword.py` pins it.

**`grammar_articles` — what a form does, as against what a word means.** 88 articles from UHG (Hebrew) and 94 from UGG (Greek, added 2026-11-06, with its case-ending and verb paradigms turned from HTML into plain-text tables),
searched with `query.py grammar <term> [--language hebrew|greek]` or `bible_grammar`. The lexicons here answer "what does this
lemma mean"; until this went in, "what is a gentilic adjective doing" had to come from recall.

| work_id | what | note |
|---|---|---|
| `uw-ult` | unfoldingWord Literal Text, 31,103 verses | the English side of the alignment |
| `uw-uhb` | unfoldingWord Hebrew Bible, 23,145 verses | the Hebrew side, and **an alignment anchor rather than a second Hebrew text** — see the versification warning below before querying it beside `morphhb-wlc`. Its per-word morphology is deliberately **not** loaded into `morphology` — that table is MACULA's off the same WLC, and a second opinion in the same columns would silently double every count a word study makes |
| `uw-ugnt` | unfoldingWord Greek NT, 7,958 verses | the Greek side, **and a distinct witness**: a Bunning Heuristic Prototype text, not SBLGNT. Measured over the 7,939 verses the two share: 14.7% differ once accents, SBL sigla, case and elision marks are normalised, 11.4% still differ after itacism (ει/ι) is collapsed too, and only **87 verses differ by three or more words**. So "one verse in six" is the right raw count but the wrong impression — the bulk is manuscript orthography (Δαυείδ for Δαυίδ 59×, Πειλᾶτος for Πιλᾶτος 39×, Ἡλείας for Ἡλίας 16×), not textual instability. Where it *is* substantive it is substantive at the places that matter: Mark 16:8ff, the pericope adulterae (John 8:4–11), Luke 23:34, 1 Cor 7:33–34, and John 1:34's Υἱὸς against SBLGNT's ἐκλεκτός. Treat it as a real second witness worth consulting, and confirm with `bible_verse` which text a reading came from |
| `uw-uhg` | unfoldingWord Hebrew Grammar, 88 articles | no verses at all; it lives in `grammar_articles` |
| `uw-ugg` | unfoldingWord Greek Grammar, 94 articles (submodule `references/open-data/uw-ugg`, shallow) | no verses; it lives in `grammar_articles`. Its examples are New Testament verses, but the table holds the articles only |
| `uw-tn` | unfoldingWord Translation Notes (submodule `references/open-data/uw-tn`, shallow) | 109,675 rows in `translation_notes`: 108,353 phrase-level notes, 1,143 chapter and 66 book introductions, 113 chapter fronts. Each note quotes the original-language phrase, names the Translation Academy article it rests on (`figs-metaphor`, `figs-metonymy`, `figs-idiom`, `figs-activepassive`, `writing-pronouns`…) and suggests a rendering. Query with `query.py tn <book> <ch> [v]` or `bible_translation_notes` (also a `translation_notes` section of `passage_brief`). **A check on a reading, never a source for one**: written for translators into other languages, so most of it is rendering advice, and silence is not evidence. English numbering. |
| `uw-tn-quotations` | the quotations the notes name | 213 New Testament verses with the Old Testament verse they quote, in `cross_references`. An independent answer key for the derived links (see [docs/dev/link-detection-research.md](../docs/dev/link-detection-research.md)), so it is kept out of their corroboration. CC BY-SA 4.0 |

**UHB and WLC do not agree about verse numbers, and nothing stops you querying them as if they
did.** This is the sharpest edge on these four sources, and it is not an accident of the ingest --
unfoldingWord state it outright: the UHB "uses the versification scheme of the ULT instead of that
of the OSHB (which is based on the WLC scheme common for Hebrew Bibles)", and they note it "may make
some resources that are keyed to the WLC more difficult to use with the Hebrew text"
([hbo_uhb README](https://git.door43.org/unfoldingWord/hbo_uhb)). `uw-uhb` follows the ULT's English
(ASV/KJV-style) versification; `morphhb-wlc` follows the Hebrew. Both live in the same `verses`
table keyed by `book`/`chapter`/`verse`, so the same reference against the two works can return two
different verses with no error and no warning:

```
Joel 2:28  ->  morphhb-wlc: (no row)                uw-uhb: וְ⁠הָיָ֣ה אַֽחֲרֵי כֵ֗ן אֶשְׁפּ֤וֹךְ אֶת רוּחִ⁠י֙ ...
Joel 3:1   ->  morphhb-wlc: וְ/הָיָ֣ה אַֽחֲרֵי־כֵ֗ן ...   uw-uhb: כִּ֗י הִנֵּ֛ה בַּ⁠יָּמִ֥ים הָ⁠הֵ֖מָּה ...
```

Measured over the 23,011 references the two share, with paragraph markers (<span dir="rtl">ס</span>,
<span dir="rtl">פ</span>) excluded: 1,885 differ in consonantal text, and **82% of those (1,545) are
the same text under a different number**. Only 340 verses — 1.48% — genuinely differ, which is
about what UHB's stated Ketiv policy predicts. The offset books are 1Chr, 1Kgs, Num, Joel, Job,
Ezek, Mal, Dan, Neh, Lev, Exod and a scattering of others.

Two consequences. First, **UHB is not a useful second opinion on the Hebrew** — it is the same WLC
consonantal text, and `morphhb-wlc` remains the Old Testament primary. Its job is to be the text
ULT's alignment resolves against, and it does that job well.

Second, **never compare the two by reference alone.** Reach for `query.py parallel <book> <ch> <v>
--target <work_id>`, which resolves *work to work* and applies the psalm-superscription offset on
top of the scheme shift. Do **not** use `query.py align` for this: it is scheme-to-scheme by
contract and moves the chapter only, so it reports masoretic Ps 49:15 for English Ps 49:15 when the
verse you want in `morphhb-wlc` is 49:16 — the superscription offset is a per-digitisation property
of the two works in hand, not of the scheme, so `align` has no way to know it. `query.py verse` now
prints both sides of this: a `NOTE` naming the other schemes' numbers when a found verse is numbered
differently elsewhere, and, when a lookup misses in a book the work does carry, a `WARNING` naming
the reference to ask for instead of the old "check the reference".

**`notes` — 1,297 footnotes, and the table's first rows.** The `notes` table existed from the
start and was empty in every build until 2026-09-05, which quietly made `query.py passage --notes`
a flag that returned nothing for every passage in every work. These three texts fill it:

| work_id | notes | what they are |
|---|---|---|
| `uw-uhb` | 949 | 930 **Qere** readings (`note_type='qere'`), 1 Ketiv, 18 translator notes. This is a *stated editorial policy*, not a quirk: "in order to avoid subjectivity, the text of the UHB uses the Ketiv of the WLC" ([hbo_uhb README](https://git.door43.org/unfoldingWord/hbo_uhb)) — so UHB prints the Ketiv where the WLC prints the Qere, and records the Qere here. That single decision is the mechanism behind the ~340 verses where the two genuinely differ, which means those differences are **recoverable** rather than merely noted: the Qere is in `notes`, keyed to the verse |
| `uw-ult` | 326 | translators' decisions: *"or perhaps X (Hebrew Ketiv)"*, *"the meaning of this word is uncertain"*, *"the best Hebrew manuscripts do not include this verse"* |
| `uw-ugnt` | 22 | textual-critical notes on omitted passages — *"Some ancient manuscripts include Mark 16:9-20"* |

This is the open-licence counterpart to the `note_type='footnote'` corpus in `study-notes.db` that
develop-bible-study Phase 5 tells you to pull as a matter of course: the translation committee's own
record of where the text is genuinely ambiguous. Ruth 2:1 is the reference case — ULT records the
fork (*"a relative of her husband or perhaps an acquaintance of her husband (Hebrew Ketiv)"*) and
UHB gives the Qere behind it (<span dir="rtl">מוֹדַ֣ע</span>), and both come back on an ordinary
English verse lookup because `lookup_verse` resolves notes across versification schemes.

Two parsing details worth knowing. Footnote markup is stripped to prose, so a note never leaks
`\fq`/`\ft` markers or the lemma and Strong's tagging that wraps original-language words inside a
note. And 64 psalms carry their title in a `\d` block rather than a `\v` — UHB numbers verses the
English way, so a title that is Hebrew verse 1 cannot be a `\v` at all. `_uw_verses` splits on `\v`
and cannot see those, so `_uw_superscriptions` covers them; without it the Qere readings on
Jeduthun's name at Psalms 39 and 77 are silently dropped.

**`versification_map` — 2,033 rows: the UHB's own statement of the Hebrew numbers.** The UHB numbers
verses the English way and records the Hebrew number beside each one that differs, in a `\va` marker.
The lookups use `verse_map` (see [Versification](#versification--book-chapter-verse-is-not-a-universal-address)); this table is kept apart
from it so that each can check the other.

`\va` is inconsistent about the chapter — 130 markers give it outright ("32:1"), the rest a bare
verse number even where the chapter rolls over — so the chapter is resolved by testing candidates
against the WLC text rather than assumed. The `source` column says how far to trust each row:

| source | rows | meaning |
|---|---|---|
| `explicit` | 130 | the marker named chapter and verse |
| `verse+verified` | 1,895 | `\va` gave the verse; the chapter was confirmed against WLC text |
| `verse+unverified` | 8 | no candidate chapter matched — an unconfirmed inference, don't lean on it |

Measured against `morphhb-wlc`: 1,828 rows land on identical consonantal text and a further 194 on
the right verse with a Ketiv/Qere difference — 99%+.

**The `\d` superscription text is now ingested too**, as **verse 0** of its psalm. Verse 0 is the
only number that cannot collide with a real verse, and it keeps the title as its own row rather than
merging it into verse 1 — which would fuse two Hebrew verses into one. UHB Psalm 39:0 now matches
WLC Psalm 39:1 exactly.

**ShareAlike, not plain CC BY.** These four are the only BY-SA sources in the tree.
The catalog's `[license_map]` (`references/sources.toml`) tiers BY-SA as `open`, which is right for quoting and for a gitignored local
`bible-text.db`, and unfoldingWord additionally require that a derivative state its changes and drop
their trademark. Revisit before publishing any dataset derived from them.

**Mirrored to `ding0t/*` on 2026-11-06**, like everything else here: `hbo_uhb`, `el-x-koine_ugnt`,
`en_ult`, `en_uhg` and `en_tn`, branches and tags only (GitHub refuses Door43's `refs/pull/*`), with
`master` as the default branch to match what the submodules track. The submodules now point at the
mirrors, so the pinned commits survive Door43 disappearing. To bump a pin, fetch from Door43, push
the new commits to the mirror, then update the submodule.

`scripture_links` holds three classes of derived link, computed at build time by `quotations.py`. Nothing upstream supplies them, so nothing upstream will fail if they degrade — `tests/test_quotations.py` is the only thing standing between a silent regression and a wrong citation.

| class | sides | pairs (alignment ≥18) | what a match means |
|---|---|---|---|
| `quotation-greek` | `sblgnt` → `ebible-grcbrent` | 140 | **Textual fact.** Author and translator wrote the same language, so the quotation is literally the same words |
| `inner-biblical` | `morphhb-wlc` ↔ itself | 822 | **Textual fact.** The Hebrew Old Testament quoting itself — Kings//Chronicles, Kings//Isaiah, the Decalogue. No translation in between |
| `quotation-hebrew` | `ebible-heb` → `morphhb-wlc` | 49 | **Candidates only.** Delitzsch is a 19th-century translation, so a match says a Hebraist judged this a quotation. Verify in Greek |
| `allusion-lemma` | `macula-greek-sblgnt` → `lxx-lemmas` | 103 | **Shared rare vocabulary**, no shared phrasing required. Scored on `idf_overlap`, not alignment |

**They are never merged into one score.** A quotation in Greek and a Victorian translator's judgement are not the same kind of evidence, and the schema keeps them apart so a caller has to choose.

The Hebrew class earns its place by being *complementary*: it recovers 81% of the Greek-found quotations on its own, and finds 19 the Greek run misses — including **Matthew 21:5 quoting Zechariah 9:9**, where Matthew follows the Hebrew more closely than the Septuagint and the Greek match goes weak.

`inner-biblical` rediscovers the canonical parallels without being told they exist: 2 Kings 19 ↔ Isaiah 37 (23 verses), Deuteronomy 5 ↔ Exodus 20, 2 Samuel 22 ↔ Psalm 18, Psalm 14 ↔ Psalm 53. The most-linked book pairs are Kings/Chronicles and Kings/Isaiah — exactly the known synoptic relationships.

**One trap, recorded because it produced a confidently wrong answer.** The WLC marks morpheme boundaries with `/` and the Hebrew New Testaments mark nothing, so splitting on the separator compares `["ו","יהי"]` against `["ויהי"]` — which can never match. Splitting scored **12%** recall; joining scores **81%**. `normalise_hebrew` joins.

**Method.** An n-gram inverted index for recall, then four graded measures on what survives. Not a whole-string edit distance: quotation is a *local* phenomenon, so overall similarity is swamped by the material two verses don't share, and 7,939 × 22,948 alignments is not a computation anyone runs.

| measure | what it says |
|---|---|
| `alignment` | **the primary measure.** Smith-Waterman local alignment, which tolerates the insertions and omissions that adapted quotation always carries |
| `longest_run` | longest contiguous shared token run. Kept because it is checkable — a reader can go and count nine verbatim words — but it breaks at the first edit |
| `containment` | share of the quoting verse's 4-grams that are shared |
| `idf_overlap` | shared n-grams weighted by rarity, so a shared "and it came to pass" stops counting like a shared rare phrase |
| `corroborated` | a cross-reference list independently names the same passage — openbible's, or the WEB's own translator footnotes |

**Both thresholds are measured, not asserted.** Auditing every pair against the two lists (unrelated provenance, English scheme) locates the cliff, and alignment separates far more sharply than a contiguous run:

| alignment | corroborated | | verbatim run | corroborated |
|---|---|---|---|---|
| 20–29 | **86%** | | 12+ | 85% |
| 15–19 | 55% | | 8–11 | 79% |
| 10–14 | 14% | | 4–5 | 11% |

So the threshold is **alignment ≥ 18**: 140 pairs at 84%, against the old run ≥ 8's 138 at 80%. Similar volume, better precision — and it recovers quotations a contiguous run missed **outright**, every one of them independently corroborated:

| | run | alignment |
|---|---|---|
| **Matthew 1:23 → Isaiah 7:14** (*"the virgin shall conceive"*) | 5 | 24 |
| **Luke 4:18 → Isaiah 61:1** (Luke omits a clause) | 6 | 25 |
| **Acts 13:41 → Habakkuk 1:5** | 7 | 33 |

That is the case for local alignment in one table: adapted quotation is the normal case, and a run of contiguous words breaks at the first edit. **A strong alignment that no list carries is a quotation the cross-reference tradition missed, not a weak result** — the point of deriving this at all, and a test asserts those keep existing.

**Two witnesses, and only two.** `corroborated` checks both `openbible-crossrefs` (344,817 rows, crowd-voted, CC-BY) and `web-crossrefs` (424 rows, the WEB translators' own footnotes, public domain, parsed from the raw USFM because BibleOrgSys drops notes at ingest). The second is tiny but independent, and sits almost entirely on New Testament quotations of the Old — exactly where these links are scored. **It is read from Scrollmapper's `cross_references.txt`,** OpenBible's own published file. The SQLite shards beside it are made from that file and split each range into its two end verses, so Romans 5:3-5 became 5:3 and 5:5. Checking a link against a list that shares provenance with the list already checked corroborates nothing.

Matthew 11:10 is the case that shows why a second witness is worth having: both lists carry the Malachi 3:1 half of its conflated quotation, neither carries the Exodus 23:20 half, and the derived link finds it on nine verbatim Greek words. `tests/test_crossrefs.py` asserts that stays true.

Every candidate above two shared 4-grams is stored; there is deliberately **no per-verse cap**. Capping at the best few discarded 27% of qualifying pairs and, because ties broke on set iteration order, returned a different set on each run.

**`query.py trace` — one verse, every connection, with the evidence shown.** The composite entry point, and the reason the classes were kept apart rather than merged. For a reference it returns each connection with *how* it was established, how strongly, the linked verse in its **original language**, an English rendering, and the words the two verses actually share.

```
$ uv run python query.py trace Heb 10 5

Heb 10:5
    διὸ εἰσερχόμενος εἰς τὸν κόσμον λέγει· Θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι·
    ... but you prepared a body for me.

  ── QUOTATION  (Greek on both sides -- a textual fact)

    quotes Ps 39:7 = Ps 40:6   strength 18  [corroborated]
        shared: Θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι·
        Sacrifice and offering you didn't desire. You have opened my ears.
```

The whole thesis is visible in one output: the Greek New Testament and the Greek Old Testament share those words exactly, while the English Old Testament reads *"you have opened my ears"* — because it translates the Hebrew.

The `shared` span is the part no cross-reference list carries. A list asserts a connection; this shows the words the claim rests on, sliced from the original text rather than the normalised form, so it can be quoted.

Two further behaviours worth knowing:

- **Conflations surface whole.** `trace Matt 21:5` returns the Isaiah 62:11 quotation *and* the Zechariah 9:9 echo, because grouping by method shows every half rather than picking one best match. Matthew is drawing on two passages and the output says so.
- **Scroll readings attach to the quoted verse.** Where a link lands on an Old Testament verse the Dead Sea Scrolls attest, any reading the Masoretic lacks is shown with it — so a study sees whether the verse a New Testament writer quoted is textually disputed without having to think to ask.

Crowd-assembled cross-references are returned under `leads`, never mixed into `connections`. Merging consensus with a textual fact is precisely what the design refuses to do.

**Rare-lemma allusion, and the source that unblocked it.** The Septuagint's *text* was here from the start but not its lemmas, which blocked every lemma-level question about the Old Testament in the language the New Testament authors read it in. CCAT's morphological database is restrictively licensed — which is why our own `greek-resources` fork ships without it — but the Open Scriptures Septuagint Project's **lemma files are a separate work, CC BY 4.0**, carrying only a key and a lemma and none of CCAT's text. They had been sitting in `open-data/greek-resources/LxxLemmas/` unused: 59 books, **616,548 lemmatised words**, the deuterocanon included.

That makes the cross-language bridge unnecessary rather than merely difficult. The Septuagint and the Greek New Testament **share a lemma inventory covering 96% of New Testament tokens**, so a lemma is a lemma and both sides are simply Greek. Where two passages share several lemmas that are rare across the whole corpus, that is evidence even with no shared phrasing:

| | |
|---|---|
| Random New Testament / Septuagint verse pairs corroborated by a cross-reference | **0.3%** |
| Pairs above the rarity threshold | **52%** |

A 173× enrichment. It reaches what quotation matching structurally cannot — Revelation 21:20's jewels against Ezekiel 28:13, which share no phrasing at all — and because the lemma files cover the deuterocanon it surfaces links no cross-reference list carries: **Paul at the Areopagus against Wisdom 13:10**, **Hebrews 11:5 against Sirach 44:16**. That bears directly on backlog item 1.1 on extra-biblical texts.

Two things to know before using it. The word ORDER in the lemma files is CCAT/Rahlfs's, not Brenton's — they agree on word count in 73% of verses and on position in 47% — so `word_position` indexes that source's own sequence and **must not be joined positionally to `ebible-grcbrent`**. And both sides must normalise through the same function: the lemma files keep final sigma where `normalise_greek` converts it, and joining them raw made νόμος and ἔλεος appear absent from the Septuagint, which is impossible on its face and is how the bug announced itself.

**Why this is done in Greek, and cannot be done in English.** The obvious shortcut is to match an English New Testament against its own English Old Testament and skip the alignment work entirely. It was measured against the Greek-derived results as ground truth, and it does not hold up:

| translation | recall of Greek-found quotations | pairs emitted |
|---|---|---|
| KJV | 57% | 4,822 |
| WEB | 53% | 1,534 |
| ASV | 52% | 3,948 |
| Darby | 49% | 3,833 |
| LEB / Rotherham | 45% | 1,592 / 3,887 |
| **YLT** | **29%** | 1,739 |

Half the quotations lost, and ten to thirty times the noise against 138 strong Greek pairs. Note that **the most wooden translation does worst** — literalness is not the variable.

The reason is structural rather than a matter of translation philosophy. An English New Testament renders Greek; an English Old Testament renders Hebrew. The two halves are translated as separate books from different source languages, so a quotation and its source only overlap verbatim where the translators happened to converge — usually on famous passages. The failures are not where you would guess:

| | Greek run | English run |
|---|---|---|
| Hebrews 8:9 → Jeremiah 31:32 | 23 | 22 |
| Romans 10:18 → Psalm 19:4 | 17 | 7 |
| Acts 8:33 → Isaiah 53:8 | 20 | 3 |
| **Galatians 4:27 → Isaiah 54:1** | **23** | **0** |

Galatians 4:27 quotes Isaiah 54:1 across 23 verbatim Greek tokens and shares *nothing* with the WEB's Isaiah. In Greek the New Testament author and the Septuagint translator were writing the same language and the quotation is literally the same words; in English you are comparing two independent translations of two different source texts.

So links are derived in Greek and *displayed* in English — which is what `to_english_chapter` / `to_english_verse` are for.

```bash
uv run python query.py quotations Heb 10 5              # -> LXX Ps 39:7 = Ps 40:6, run 9
uv run python query.py quotations Ps 95 8               # the reverse: who quotes this passage
uv run python query.py quotations Isa 37 4              # -> 2 Kings 19:4, inner-biblical, run 22
uv run python query.py quotations Zech 9 9 --type quotation-hebrew
uv run python study_gaps.py docs/content/jesus/the-way.md
```

`study_gaps.py` is the payoff: it reads a study's own `primary_passage`/`bible_references`, gathers quotation links and cross-references against those passages, subtracts every chapter the study already cites, and ranks what is left with quotations first. The two kinds are never merged into one score — a quotation at a strong run is a textual fact, a cross-reference is a lead. A study with neither frontmatter field is invisible to it and says so.

### A negative result: the Septuagint as a cross-language bridge

Worth recording so it isn't re-derived. The standard technique for detecting *translated* reuse is to bridge the languages with a lexicon learned from a parallel corpus — and this repo has one hiding in plain sight, since the Hebrew Old Testament and the Greek Septuagint are the same text already verse-aligned by reference.

Learning it works. From 22,761 aligned verses, verse-level co-occurrence scored by Dice yields correct equivalences with no external dictionary — <span dir="rtl">חסד</span> → ἔλεος, <span dir="rtl">תורה</span> → νόμος, <span dir="rtl">ברית</span> → διαθήκη, <span dir="rtl">רוח</span> → πνεῦμα. 2,107 Hebrew lemmas covered.

**Using it to find Hebrew-OT/Greek-NT allusions does not work.** Scored against the 140 known quotations as ground truth:

| | median bridge overlap |
|---|---|
| known quotation pairs | 0.168 |
| random verse pairs | 0.067 |

A 2.5× ratio on medians, but the distributions overlap so heavily that only **9% of known quotations** clear the 99th percentile of random pairs. A method that cannot separate a quotation it already knows about from noise will not find allusions.

**Using it for translation-choice analysis is promising but not ready.** It does surface real collapses — where the Septuagint renders several Hebrew words with one Greek one:

| Greek | Hebrew collapsed into it |
|---|---|
| φόβος | <span dir="rtl">אימה יראה פחד</span> — three distinct fear-words |
| μόσχον | <span dir="rtl">עגל פר שור</span> — calf, bull, ox |
| αἷμα | <span dir="rtl">דם זרק שפך</span> — the sacrificial blood vocabulary |

But the same output contains obvious artifacts (καί "collapsing" six Hebrew function words; Δανιηλ pulling in Aramaic particles), because Dice on verse-level co-occurrence conflates *translation equivalence* with *appearing in the same verse*. Separating those needs real statistical word alignment rather than co-occurrence, and much of the curated version of this question is already answered better by Louw-Nida and SDBH.

**What would change the calculus:** a lemmatised Septuagint. Lemma-to-lemma alignment is far cleaner than lemma-to-inflected-surface, and it is the same missing source that blocks cross-testament rare-lemma allusion. Both stalled classes have one unlock.

### `biblefacts/` — third-party teaching, unvetted

Transcripts and notes captured from Ken Johnson (Bible Facts). **Not** part of either SQLite pipeline and **not** covered by the license tiers above. AGENTS.md is the rule: a lead to chase down in a primary source, never a citable reference in a study.

[textual-heritage-kenjohnson.md](biblefacts/textual-heritage-kenjohnson.md) is the exception in form — a worked summary rather than a raw dump, covering his Old and New Testament transmission lines with both diagrams redrawn, a claim-by-claim assessment, and the leads that have since been chased to a source. Read it before taking any transmission-history claim from that channel into a study: several of its claims check out against this repo's own data, several do not, and the file says which is which.

### Dead Sea Scrolls — `restricted-data/dss`

ETCBC's Text-Fabric edition of **Martin Abegg's** transcriptions (with James E. Bowley and Edward M. Cook), converted by Jarod Jacobs, Martijn Naaijer and Dirk Roorda. **CC BY-NC 4.0** — stated in the data's own feature metadata, not merely the repo README — so it sits in `restricted-data/` and every row lands in the `restricted-nc` tier. Cite it; don't reproduce it at length.

- **262 scrolls, 11,910 verses, 212,374 tagged words**, across **36 of the 39** Old Testament books. Absent: **Esther** (famously unattested at Qumran), Nehemiah and 1 Chronicles.
- **One work per scroll** (`dss-1Qisaa`, `dss-4Q37`, …), because a scroll *is* a witness and they disagree. Isaiah 53:5 survives in both 1Qisaa and 1Q8 and they do not read alike — 1Qisaa has the fuller orthography. Query all witnesses to a verse with `work_id LIKE 'dss-%'`.
- **References follow the Masoretic division**, since that is what Abegg's editors aligned to. So Psalm 22:17 here is English Psalm 22:16 — use `query.py parallel` rather than assuming.
- Where the editors could not assign a canonical book they put a scroll designation in the book field. Those are unidentified fragments and are **not** ingested.

**Read the brackets before resting an argument on a reading.** `verses.text` keeps the `full` transcription including editorial marks — `[ ]` reconstruction, `#` and `?` damaged or uncertain letters. The bracket notation marks 31.8% of biblical words, but the per-sign annotation underneath tells a far starker story: **46% of signs in this corpus are a modern editor's reconstruction, and only 33% of biblical words are free of any reconstructed or uncertain letter.** `morphology.extant` carries that per word — two-thirds of the biblical Dead Sea Scrolls is, letter by letter, editorial. A scroll reading that differs from the Masoretic while sitting inside brackets is an editor's reconstruction, not manuscript evidence, and a corpus that hid that distinction would be actively misleading for the textual criticism it exists to serve. `morphology.surface_form` carries the clean `glyph` form for tokenizing and lemma queries.

**Variant readings.** `dss_variants` records where a scroll reads a lemma the Masoretic verse does not — 1,874 readings across 1,202 verses from 135 scrolls, derived at build time.

Comparing at **lemma** level rather than surface level is the whole difference between signal and noise. 1QIsaa spells more fully than the Masoretic and the scrolls habitually write a prefix as its own word, so on surface forms **99%** of comparable verses "differ" and the output is worthless. At lemma level both disappear and the figure falls to 28%, leaving readings.

Two disciplines are built in. Only **fully-extant** scroll words count, since a differing word that is partly reconstructed is a hole in the leather. And the comparison runs **one way only**: a lemma the scroll has and the Masoretic lacks is a reading, while the reverse is nearly always damage, and recording it would manufacture omissions out of gaps.

`extant_words` says how much of the verse survives, and it is there to be *weighed*, not filtered on. An earlier cut requiring five surviving words silently discarded **Deuteronomy 32:8 in 4Q37** — the best-known variant in the corpus — because only four survive there, though <span dir="rtl">בני אלוהים</span> is among them, whole. What matters is whether the differing word is legible, not whether its neighbours are.

```bash
uv run python query.py variants Deut 32 8    # -> 4Q37 reads אלהים (2 words survive)
uv run python query.py variants Isa 2 20     # -> 1Qisaa reads חפרפרה (13 survive)
uv run python query.py variants Isa 53       # a whole chapter
```

Two readings this makes checkable in-repo for the first time:

| Reference | Scrolls | Masoretic |
|---|---|---|
| Deuteronomy 32:8 | `dss-4Q37` — <span dir="rtl">בני אלוהים</span>, "sons of God", the reading the Septuagint follows | <span dir="rtl">בני ישראל</span>, "sons of Israel" |
| Psalm 22:17 (English 22:16) | `dss-5/6hev1b` — <span dir="rtl">כארו</span> | <span dir="rtl">כארי</span>, "like a lion" |

**The sectarian scrolls: `dss_lines`.** `verses` admits only words the editors assigned to a Bible book, which leaves out the scrolls that show how Scripture was read before Christ. `dss_lines` holds every line of all 997 scrolls (52,769 lines, 36,596 non-biblical), addressed as scholars cite them: a bare number is a column (`1QS` `9` = col. ix), `f` a fragment (`f1_2i` = frags 1-2, col. i). `dss_text` accepts the printed forms (`4QFlor`, `1-2 i`, `ix`) and searches by consonants. `text` keeps the editors' marks and `extant_words` counts the words with no restored or doubtful letter: 1QS ix 11 ('a prophet and the Messiahs of Aaron and Israel') survives whole, 11Q13 ii 18 ('the herald is the anointed of the Spirit') is 6 words of 20.

Reading the corpus needs the `text-fabric` package, which `references/build` now depends on; `build.py`'s `ingest_dss` is the only place that touches it.

### Versification — `(book, chapter, verse)` is not a universal address

Works number verses differently, and reading one work's text under another's reference returns the wrong verse with no error. `bible-text.db` therefore keeps a **verse-by-verse table, `verse_map`**, that says for each numbering which English verse every one of its verses is.

**From the command line or MCP** (both answer through `lookup.py`):

```bash
uv run python lookup.py bible_align "Joel 2:28"                       # its number in English, Hebrew, Greek and Latin
uv run python lookup.py bible_align "Ps 23:1" --translation DRC       # the number came out of the Douay-Rheims
uv run python lookup.py bible_parallel "Num 26:1" --target WLC        # read it there: Hebrew 25:19 + 26:1
```

`bible_verse`, `bible_passage`, `bible_trace`, `bible_crossref`, `bible_variants`, `bible_word_study` and `passage_brief` move references themselves; `bible_verse` lists the other numbers under `aligned_references`. In code, call `versification.move(conn, book, chapter, verse, from_, to)`. It is the only place a reference is moved, and each side is a `work_id` or a tradition's name.

**The table.** The meeting point is English numbering as the BSB prints it, with a psalm's title as verse 0.

| Column | Holds |
|---|---|
| `work_id` | the numbering, named by one work that uses it; `works.numbered_as` says which numbering each work uses (empty when it is English throughout) |
| `book`, `chapter`, `verse` | the verse as that numbering has it; empty when it has no such verse |
| `english_book`, `english_chapter`, `english_verse` | the English verse; several rows when it holds more than one; empty when English has no counterpart |
| `evidence` | what the row rests on, below |

Only verses that differ from English are stored: a verse with no row keeps its number.

| `evidence` | Meaning |
|---|---|
| `step+wording` | STEPBible's rule and the words of the two verses agree |
| `wording` | the words agree and STEPBible does not list it |
| `step` | STEPBible lists it and the words are too few or too different to confirm it |
| `sequence` | only the run of the passage says so; the least sure |
| `read` | settled by reading both texts: the Greek tabernacle chapters, Exodus 37-39, and a few joined verses in the Geneva, Douay, Tyndale and Open English Bibles |
| `absent` | the text has no such verse. Where an edition joins two verses, the joined verse is given instead: Douay Isaiah 46:12 holds English 46:12 and 46:13 |

**How it is made.** `verse_numbering.py` runs during the build, from two witnesses. One is STEPBible's versification table (`open-data/stepbible-data/Versification`, CC BY), whose rules carry tests such as "chapter 21 ends at verse 37" that show which rule fits a given edition. The other is the texts themselves: English Bibles are compared with the BSB, Hebrew ones with the UHB, Greek New Testaments with the Textus Receptus, and the Septuagint with the Hebrew through a vocabulary learned from the two texts. The Septuagint passages STEPBible numbers by another edition were settled by reading, and are listed with their reasons in `_REVIEWED_GREEK`. The same sources always give the same table.

**What differs, by tradition.** `works.versification` names the tradition nearest to each work: `english`, `masoretic`, `lxx` or `latin`.

| Where | What differs |
|---|---|
| Psalms | Hebrew, Greek and Latin number most titles, so English 51:1 is Hebrew 51:3. Greek and Latin also join and divide psalms, so English Psalm 23 is their Psalm 22 |
| Joel, Malachi | Hebrew and Greek Joel 3:1 is **English 2:28**, the verse Acts 2 quotes; Hebrew Malachi 3:19 is English 4:1 |
| Daniel | Hebrew 3:31 is English 4:1. The Greek adds the Song of the Three after 3:23, so its 3:91 is English 3:24. Hebrew and Greek open chapter 6 at English 5:31 |
| Jeremiah (Greek) | The oracles against the nations stand mid-book in another order: English 46 is Greek 26, and English 31:31, the new covenant, is Greek 38:31 |
| Exodus 35-40, 1 Kings 4-7, 20-21, Proverbs 24-31 (Greek) | Set in another order; some verses are absent. Exodus 37-39 is retold in fewer words, and one Greek verse often holds parts of two; those were settled by reading |
| Matthew 5:4-5, 23:13-14; Philippians 1:16-17 | Neighbouring verses change places: the Beatitudes in the Latin, the two woes in the Majority Text and the WEB, the two motives in the King James |
| Exodus 20 (Greek) | The commandments run adultery, theft, murder. Brenton's Deuteronomy 5 keeps the English order |
| The Greek New Testament | Editions differ: 2 Corinthians 13:14 is 13:13 in the SBLGNT, and the WEB prints Romans 16:25-27 at 14:24-26 |
| The Douay-Rheims and CPDV | English texts with Latin numbers |

**Three independent checks.** The 1917 JPS prints the Hebrew number wherever it differs, and all 23,145 of its verses are compared with the table: the few that differ are its own way of counting the commandments, and Nehemiah 7, where the Leningrad Codex lacks a verse. The UHB states the Hebrew number of each verse itself (`versification_map`, below), and no part of `verse_map` was made from it; all but one of its verified rows agree, and that one is an error in ours. `tests/test_versification.py` also compares the wording of whole Bibles, and the two copies of the Septuagint with each other.

**Known gaps in the texts.** `scrollmapper-MapM` prints `—` at Joshua 21:36-37, which the Leningrad Codex omits. A short chapter in Brenton is usually an omission: the edition keeps the numbers and leaves the verse out.

A few copies have holes of their own: `scrollmapper-KJVPCE` has no Romans 8:1, for one. `tests/test_clean_text.py` lists every verse each text lacks, so a new gap fails the tests.

**What the build takes out.** Upstream copies arrive with codes, Strong's numbers and publishers' notes inside the verse. `clean_text.py` removes them during the build, by a rule for each work, and never removes a word of the text. It also lists what an edition really prints and so keeps, with the reason. `scrollmapper-Byz` prints its comparison with other editions inside 100 or so verses (`OMIT`, `OR`). Which words are its text cannot be told from the file, so those verses are left as they are and a lookup returns a note with them.

Verse text from eBible sources had BibleOrgSys's style markers (`¶ ¦ § ₁₂`) in 47% of WEB verses and 24% of the LXX; they are stripped at ingest, while the Greek ano teleia and Hebrew sof pasuq are kept.

### The Septuagint in `bible-text.db` — what's there, and where it doesn't line up

The LXX is the Brenton edition (`work_id` `ebible-grcbrent`, open tier). Two protocanonical books sit where the Greek canon puts them rather than where a USFM book code would suggest, and both were silently dropped as "deuterocanonical" until 2026-09-02:

- **Daniel** ships as *Greek* Daniel (`DNG`, not `DAN`). That text is **Theodotion**, not the Old Greek — identifiable at Daniel 1:3, which reads Ἀσφανὲζ where the Old Greek has Ἀβιεσδρί. Theodotion is the form the New Testament generally quotes, so it's the one worth having. Say which Greek Daniel you mean when you cite it.
- **Esther** ships as *Greek* Esther (`ESG`). Its six additions ride on **lettered** sub-verses (1:1b–1s, 3:13a–g, 4:17a–x, 5:1a–2b, 8:12a–u, 10:3a–k) precisely so the numeric verses keep the Hebrew numbering, so only the numeric ones are ingested and the additions are not in the database. Read them from `references/build/cache/grcbrent/43-ESGgrcbrent.usfm`; storing them would need a schema change, since `verses.verse` is `INTEGER`.
- **Nehemiah** has no file at all: it is the back half of **2 Esdras**, living inside `EZR` at chapters 11–23. `ingest_ebible` splits it back out, so `Neh` 1–13 queries normally.
- **Fourteen books outside the Hebrew canon** are ingested since 2026-10-09, under OSIS codes: `Tob`, `Jdt`, `Wis`, `Sir`, `Bar`, `EpJer`, `Sus`, `Bel`, `1Macc`–`4Macc`, `1Esd` and `PrMan` (`book_map.DEUTEROCANON_BOS_TO_OSIS`). Susanna and Bel are Theodotion's, so they share `Sus`/`Bel` with the Theodotion lemma files; the Old Greek lemmas stay on `SusOG`/`BelOG`. Brenton's Tobit matches neither lemma recension (`TobBA`, `TobS`) chapter for chapter, so no lemma file is joined to `Tob`. Brenton puts some verses on lettered sub-verses (Tobit 4:7a–7l, fourteen in Sirach, three in 4 Maccabees); they fold into the numbered verse, so Tobit 4:7 holds what other editions number 4:7–18.
- **Not in Brenton at all:** the Odes, the Psalms of Solomon and Psalm 151. `lxx-lemmas` has lemmas for the first two. Swete's edition has all three, and they are ingested from it as work `swete-lxx` (submodule `open-data/lxx-swete`, forked from [nathans/lxx-swete](https://github.com/nathans/lxx-swete), CC BY-SA 4.0 via the First1KGreek digitisation): `Odes` 1-14, `PsSol` 1-18 and `Ps` 151, titles on verse 0. Swete's Odes follow Codex Alexandrinus and are verse-numbered by their source passages (Ode 11 opens at Luke 1:46); Ode 4 is only its first part (Isaiah 5:1-9), because its second (Isaiah 26:9-20) is numbered by Isaiah and collides at verse 9. See `ingest_swete` in `build.py`.

Versification does **not** line up with the Masoretic everywhere, so don't assume `(book, chapter, verse)` means the same thing across works:

| Where | What differs |
|---|---|
| Daniel 3 | Theodotion inserts the Prayer of Azariah and the Song of the Three after 3:23 — 95 verses against the WLC's 33 |
| Daniel 4 | The chapter break falls three verses later: Greek Daniel 4:1–3 **is** WLC Daniel 3:31–33, so Greek 4:*n* = WLC 4:*n*−3 |
| Daniel 1–2, 5–12 | Align verse-for-verse with the WLC — including **9:24–27**, the Seventy Weeks |
| Nehemiah 3, 11, 12 | Shorter than the WLC (37/27/41 against 38/36/47); the other ten chapters match exactly |
| Esther 1 | Starts at **verse 2**. Addition A's opening carries a plain numeric `1`, which would land Mordecai's dream on `Esth 1:1` — an address that reads "in the days of Ahasuerus" in every other work. The Greek of the Masoretic 1:1 is on the lettered `1:1s`, out of reach, so verse 1 is dropped rather than filed under a reference meaning something else |
| Esther 4, 9 | The Greek abbreviates: 16 and 30 verses against the WLC's 17 and 32 |
| Esther 2, 3, 5, 6, 7, 8, 10 | Align verse-for-verse with the WLC |

`references/build/tests/test_lxx_coverage.py` pins all of the above.

For convenient lookups instead of hand-writing SQL each time, see `references/build/query.py` (word lookup, concordance, verse-range passages, cross-references, notes, clause syntax) — run `uv run python query.py --help`. `references/build/twot_lookup.py` is the equivalent for `twot_strongs_map.json` (root/Strong's/lemma reverse lookup) — run `uv run python twot_lookup.py --help`.

Example (raw SQL, if you need something the query script doesn't cover): a Greek word's lemma, Strong's number, and Louw-Nida domain for a specific verse —

```sql
SELECT surface_form, lemma, strongs_id, gloss, domain_code
FROM morphology WHERE work_id='macula-greek-sblgnt' AND book='Mark' AND chapter=5 AND verse=27;
```

### Clause syntax and coreference (MACULA)

Morphology answers "what is this word." Syntax answers "who is doing what to whom," which is where a
lot of exegetical arguments actually live. That data was sitting unused in the MACULA TSVs for a long
time — `build.py` loaded the word-level columns and dropped the rest. It now loads them into
`morphology` too, so no new table or source is involved:

| Column | Source | What it gives you |
|---|---|---|
| `word_class` | `class` | Part of speech. ~100% coverage both corpora |
| `syntactic_role` | `role` | **Greek only**: `s` subject, `v` verb, `o` object, `io` indirect object, `adv` adverbial, `p` predicate, `vc` copula. 33% |
| `sub_type` | `type` | Greek: common/proper/personal/demonstrative. **Hebrew: doubles as verb conjugation** — `qatal`, `wayyiqtol`, `yiqtol`, `participle active`. 33% / 73% |
| `state` | `state` | **Hebrew only**: `absolute` / `construct` / `determined` — i.e. construct chains. 28% |
| `subject_ref` | `subjref` | The node this verb's subject is. Pays off on **implicit subjects**, where the inflection carries the subject and no noun appears nearby |
| `referent` | `referent` (Gk) / `participantref` (Heb) | What a pronoun or participant points back at |
| `frame` | `frame` | Verbal argument frame, e.g. `A0:n40001018011`. Compound string — parse before joining |
| `node_id` | `xml:id` | MACULA's word id, **normalized to digits** — the key the two pointer columns join against |

```bash
uv run python query.py syntax Mark 6 41 --work-id macula-greek-sblgnt
```

Pointers are resolved to the words they name, across verse boundaries. Mark 6:41's four participles
(`λαβών`/`ἀναβλέψας`/`εὐλόγησεν`/`ἐδίδου`) all resolve their subject to **Jesus at Mark 6:30** — eleven
verses earlier, with no repeated noun in between. There is no way to get that from morphology.

Two traps, both of which fail *silently* and are covered by `tests/test_syntax.py`:

- **Pointer keys don't match the ids as shipped.** Every `xml:id` carries a corpus prefix (`n` Greek,
  `o` Hebrew), but only Greek *pointers* keep it — Hebrew `subjref` drops it (`o010010050061` vs
  `010010050021`). Joined raw, Hebrew coreference returns zero rows, which reads as missing data
  rather than a bad key. Hence digits-only normalization on both sides.
- **Pointers are multi-valued.** A plural subject or a pronoun with several antecedents holds a
  *space-separated list*. Treating the field as one id silently discarded ~18k rows — precisely the
  plural subjects most worth asking about. Split on whitespace; `lookup_syntax` always returns a
  list, even for one target.

A `NULL` here means **not annotated, not "no such role"** — coverage is partial by design, so never
argue from absence. And note the `frame`/pointer node ids are MACULA's own, not Strong's numbers.

**Why not BHSA?** `restricted-data/bhsa` (ETCBC) is the deeper OT syntax resource — full clause and
phrase hierarchy where MACULA gives a flatter word-level annotation. It is deliberately **not
ingested**: it's 1.6 GB of Text-Fabric `.tf` files needing the `text-fabric` package to read, and it
is `restricted-nc` where the MACULA columns are plain CC BY. Since MACULA already covers subject,
role, construct state, conjugation and coreference for both testaments at zero new dependency and a
freer licence, it is the right first stop. Reach for BHSA when an argument genuinely needs clause
*hierarchy* — subordination, embedding, clause typing — and record it as `restricted-nc` when you do.

### One library for every lookup

`references/build/lookup.py` is the only way in. The MCP server, `research_batch_run`, a study's
recorded `evidence:` and the command line all pass a request to it, so the same request means the same
thing and fails the same way in each. It holds the registry of lookups and does three jobs:

1. **Reads the request.** A book is any name or code (Matthew, Matt, MAT, 1 Corinthians, 1Cor), read
   by `bible_refs.py`, the only place a book name is interpreted. `reference="Rom 8:28-30"` replaces book, chapter and
   verse. `translation` and `work_id` mean the same, and so do `strongs` and `strongs_id`; ESV, NIV
   or NASB name their works. Anything it cannot read is refused with what the lookup takes.
2. **Runs it and says how it went.** A verse no Bible has is an error; a good request with nothing
   recorded is an empty answer with a `note`; a source out of reach is `available: false` with a
   remedy, never a licence to answer from memory.
3. **Writes the answer.** JSON is compact, and an MCP answer over 45,000 characters is cut at its longest
   list and says so in `shortened`. The library and the evidence replay always get the whole.

The queries themselves are `lookup_*` functions in the module that owns the data: `query.py`
(bible-text.db), `study_notes_query.py` (study-notes.db, which refuses a query that would scan it),
`twot_lookup.py`, `edersheim.py`, `source_catalog.py`, `study_gaps.py`, `study_structure.py`.

**To add a lookup:** write its function there, add a line to `lookup.REGISTRY`, and add a wrapper with
the same parameters to `mcp_server.py` and a row to the table below. Tests compare all of them.

```bash
uv run python lookup.py                                   # every lookup and its arguments
uv run python lookup.py bible_passage "Rom 8:28-30" --translation WEB
uv run python lookup.py --batch requests.json             # a batch, as research_batch_run takes it
uv run python query.py search "on that day" --book Zech   # laid out for reading at a terminal
```

All three scripts (`lookup.py`, `query.py`, `study_notes_query.py`) exit 0 found, 1 nothing found,
2 bad request, 3 source unavailable (`query.py` has no 3: its database is in the repo).

### MCP server (for agent sessions)

`references/build/mcp_server.py` offers these tools, registered project-wide by `.mcp.json` at the repo
root. Use it in an agent session, where one running server saves a start-up on every call; use the
command line in scripts, pipes and checks. A running session keeps the server it started with, so
restart it after a change here.

<!-- mcp-tools:start -->
| Tool | What it answers |
|---|---|
| `passage_brief` | Where to start on a passage: everything below for it, in exegesis order |
| `research_batch_run` | Several lookups in one call, one connection per database |
| `research_batch_tools` | The lookups a batch can run, and their arguments |
| `bible_verse` | One verse: text, word-by-word morphology, translators' notes |
| `bible_passage` | A range or a whole chapter, text only |
| `bible_word_study` | The word study behind a verse: senses, counts by writer, the Septuagint link, every use |
| `bible_dictionary` | A word's whole entry in this site's own dictionary, by number, Hebrew, Greek, sound or English |
| `bible_words_by_meaning` | Hebrew and Greek words for a meaning in your own words; needs LM Studio running |
| `bible_search` | Where, and how often, a wording occurs in an open translation |
| `bible_word` | Every occurrence of a Strong's number or lemma, with form, gloss and domain |
| `bible_concordance` | References for a Strong's number, or its count in each source |
| `bible_domain` | Words sharing a semantic domain |
| `bible_syntax` | Clause roles, implicit subjects, what a pronoun points to |
| `bible_grammar` | unfoldingWord's Hebrew and Greek grammars |
| `bible_interlinear` | English aligned to the original (ULT or BSB) |
| `bible_alignment_diff` | Where the ULT and BSB render a word differently |
| `bible_translation_notes` | Translation notes on figures and hard phrases |
| `bible_crossref` | Cross-references to and from a verse, passage or chapter, by votes |
| `bible_links` | Quotations and echoes derived from the texts |
| `bible_trace` | Every connection of one verse, with its evidence |
| `bible_variants` | Dead Sea Scrolls readings that differ, and how much survives |
| `dss_text` | A scroll by column or fragment and line |
| `bible_align` | One reference in English, Hebrew and Greek numbering |
| `bible_parallel` | The same verse in another work, numbering allowed for |
| `bible_section` | The BSB section a passage is in, the Hebrew scribes' paragraph, and its parallel accounts |
| `bible_names` | Which individuals or places a name means |
| `bible_lists` | STEP's lists: gospel harmony, quotations, miracles, a letter's parts |
| `bible_works` | The works in bible-text.db, with licence and attribution |
| `library_search` | The studies already written that cover a topic, a passage or a Hebrew or Greek word |
| `library_study` | One of those studies at a glance: its point, takeaways, outline and links |
| `fathers_search` | Words in the early church writings, in English, or in Greek for the Apostolic Fathers |
| `fathers_read` | An early church writing by its citation, with its date and any doubt about its author |
| `fathers_on_passage` | Where the early church writings use a Bible passage |
| `study_verse` | A verse in the ESV, NIV, NKJV, CSB, NASB, LSB, NLT or NA28 |
| `study_search` | Where, and how often, a wording occurs in one of those, or in its notes |
| `study_esv_tags` | Which original word each ESV word renders |
| `study_note` | Study-Bible notes and translators' footnotes |
| `study_intro` | Book introductions |
| `study_article` | Topical articles |
| `study_works` | The works in study-notes.db, with licence and quotation allowance |
| `study_status` | Whether study-notes.db can be reached |
| `twot_root` | A TWOT root and its words |
| `twot_strongs` | The TWOT root for a Strong's number |
| `twot_lemma` | The TWOT root for a Hebrew word |
| `edersheim_messianic` | Edersheim's list of passages the rabbis applied to the Messiah |
| `source_profile` | What a source is good for, and its limits |
| `review_gaps` | What links to a study's passages that the study never mentions |
| `read_structure` | A study's outline and its unbroken runs of prose |
| `evidence_draft` | Lookups turned into `evidence:` entries |
| `evidence_check` | A study's evidence replayed |
<!-- mcp-tools:end -->

**Answers do not repeat the licence** (the author's decision, 2026-12-28). It is the same for every
record of a work, so `bible_works`, `study_works` and `source_profile` state it once, and the server's
instructions carry the rule: everything from `study_*` and TWOT is `quotation-only`, and the Dead Sea
Scrolls are CC BY-NC.

The server reports its own version in `serverInfo` (from `references/build/pyproject.toml`); left unset it
reports the `mcp` SDK's. **Other hosts keep their own config, and there are two, with different
schemas.** LM Studio reads `~/.lmstudio/mcp.json` (an `mcpServers` object, same shape as this repo's `.mcp.json`). Bionic reads `~/.lmstudio/apps/bionic/.internal/ng-mcp.json` — a `servers` **array**, each entry `{id (uuid4), name, enabled, connection: {type, command, args, env}}`. Registering in the first does **not** register in the second. In both, the command must be an absolute `uv` path and an absolute `--directory`: a GUI app inherits neither shell `PATH` nor a working directory. Neither host rereads its config while running, so restart after editing.

**`research_batch_run` is the preferred entry point once a task needs more than two or three lookups.** It runs each request through `lookup.py`, as a single tool call does, but shares one connection per database instead of reopening for each call. Measured across twelve `study_note` lookups: 1.27s individually, 0.14s batched. It also enforces a wall-clock budget through a SQLite progress handler, so a query that would scan is abandoned and returned as `timed_out` rather than hanging the call; and every request carries its own status, so one unreachable source degrades to `unavailable` for that request alone rather than failing the batch.

**`passage_brief` is the entry point for starting on a passage.** It composes registered batch lookups — a test asserts every request it builds is a tool in `research_batch.REGISTRY`, so it cannot become a second implementation — and returns them in the develop skill's exegesis order. Two things it does that a hand-assembled set of calls reliably does not: it computes **versification unconditionally and puts it first**, flagging a reference whose numbering differs across traditions (the Joel 2:28 / Joel 3:1 class, which raises no error and so goes unnoticed); and it routes a translation name to whichever database actually holds it, so asking for the ESV returns the ESV rather than an empty result from the open database. Per-verse detail is capped at 12 verses and says when it truncated.

**`export_open_edition.py` makes the copy anyone may download.** It takes the works in the `open` tier, less three whose label is not enough (`LEFT_OUT`) and with two whose publishers say more than the label does (`VERIFIED`), each with its reason. It also clears MACULA's `domain_code`: MACULA is CC BY, but those codes are the United Bible Societies', "used with permission". Before packing it checks that no other tier, no unaccounted table and no broken reference is left, and stops if one is. It writes `out/open/` and publishes nothing. To release one: bump the version, run it, put the file's checksum and address in `sources.toml` `[databases.bible-text.open_edition]`, and attach the file, its `.sha256`, `CREDITS.md` and the dictionary's own file (`the-way-dictionary-<version>.json`) to a GitHub release named for the version. For anything else copied out of the full database, check the work's tier with `bible_works` first.

## study-notes.db — commercial study-Bible commentary (external, not in this repo at all)

```bash
cd references/build
uv run python build_study_notes.py
```

Writes to `$BIBLE_MEDIA_ROOT/local-only-build/study-notes.db` — never anywhere under `bible_studies/`. See `references/build/study_notes/schema.sql` for tables (`works`, `verses`, `introductions`, `notes`, `topical_articles`, `images`). Sources are registered declaratively in `references/build/study_notes/sources.py` — currently ESV Study Bible, NIV Cultural Backgrounds Study Bible, NKJV Cultural Backgrounds Study Bible, NIV Biblical Theology Study Bible, CSB Ancient Faith Study Bible, the NA28 Greek NT (from the NA28-ESV parallel), NLT Life Application Study Bible, NLT Christian Basics Bible, NASB 1995/2020, and the Legacy Standard Bible (2021). **Adding another source that fits an existing extractor family is a config entry in `sources.py`, not new code** — check `extractors/__init__.py` before writing a new parser. Five families exist: `numeric_id` (shared `BBCCCVVV` verse ids — ESV/NIV/NKJV/NA28), `anchor_walker` (`start-BookName.C.V` anchors — CSB), `dotted_id` (`vs-BookAbbrev.C.V` anchors plus self-contained note/cref/textnote wrapper divs — the two NLT epubs), `positional_verse` (no ids at all, verse boundaries recovered from chapter headers and inline verse-number markup — NASB, a plain calibre-converted reflow with none of the other three epubs' semantic markup), and `jet_bible` (**not an EPUB at all** — a Microsoft Access/Jet database with flat `Bible` and `Footnotes` tables, as BibleShow-style `.bib` modules use; read via `mdb-export` from mdbtools, `brew install mdbtools`). A source whose extractor sets `needs_unzip = False` is handed its own file path instead of an unzipped tree.

Query it the same way as `bible-text.db`, but pointed at the external path **and opened with
`immutable=1`**:

```sql
sqlite3 "file:$BIBLE_MEDIA_ROOT/local-only-build/study-notes.db?immutable=1" \
  "SELECT text FROM notes WHERE work_id='niv-cultural-backgrounds-study-bible' AND book='Mark' AND chapter=5 AND verse_start<=27 AND verse_end>=27;"
```

**`note_type` holds two different kinds of evidence — don't query them as one.** A `study_note`
(~54,000) is the editors' commentary: a scholar's argued view, to be weighed against other scholars
and quoted with attribution. A `footnote` (~22,000, two-thirds of them the LSB's) is the *translation
committee's own record of a decision* — "Or X", "Lit Y", "Some mss omit Z", a measurement conversion,
a note that a NT quotation departs from the OT it cites. That is much closer to primary evidence, and
it is the half that had no method behind it until 2026-09: neither skill mentioned footnotes and no
study had ever cited one. Both skills now say to pull them for a passage as a matter of course.

```sql
-- the translators' own notes at one verse, across every work that has them
sqlite3 "file:$BIBLE_MEDIA_ROOT/local-only-build/study-notes.db?immutable=1" \
  "SELECT work_id, text FROM notes WHERE note_type='footnote'
     AND book='Song' AND chapter=8 AND verse_start<=6 AND verse_end>=6;"
```

`immutable=1` is not optional cosmetics — **without it this fails under the agent sandbox** with
`Error: in prepare, access permission denied (3)`, which looks like a missing-file or bad-schema error
and is neither. The volume is readable, but SQLite's locking layer wants POSIX advisory locks (and the
freedom to create `-wal`/`-shm`/`-journal` siblings) that the sandbox declines to grant out there.
`immutable=1` promises SQLite the file won't change underneath it, so it skips locking and journalling
altogether and just reads. `?mode=ro` is **not** sufficient — read-only still takes a shared lock.
(`nolock=1` also works, but `immutable=1` states the intent better for a read-only reference DB.)

So there is nothing to fix in the sandbox configuration and no reason to disable it for these
lookups — use this URI form and it works as an ordinary sandboxed read. The same applies to
`lexicon-restricted.db` beside it. In Python: `sqlite3.connect(f"file:{path}?immutable=1", uri=True)`.

**Verse text, not just notes.** It's easy to read this section as covering study-Bible *commentary*
only. The `verses` table also holds each edition's full Bible text — including the **ESV**
(`work_id='esv-study-bible'`), NIV, NKJV, CSB, NLT (`nlt-life-application-study-bible` /
`nlt-christian-basics-bible`), and NASB (`nasb-1995` / `nasb-2020`), none of which are in
`bible-text.db`. This is the place to verify an ESV quotation instead of trusting recall. The ESV here
is the **2016 text**, and the site verifies every ESV quotation against it and stays on it until a
2025 edition is on hand (the author's decision, 2026-12-20). The 2025 update changed 42 verses,
Genesis 3:16 among them, so a quotation of one of those carries the 2016 wording:

```sql
sqlite3 "file:$BIBLE_MEDIA_ROOT/local-only-build/study-notes.db?immutable=1" \
  "SELECT book||' '||chapter||':'||verse, text FROM verses WHERE work_id='esv-study-bible' AND book='John' AND chapter=6 AND verse BETWEEN 26 AND 27;"
```

`quotation-only` means: fine — expected, even — to quote a sentence or two with attribution in a study's own References section (see the skill's Phase 7). Not fine: bulk-exporting this database's contents, or reproducing a full note/article verbatim into a committed file.

**`esv_tags` — an ESV interlinear.** STEP's TTESV (Tyndale House, CC BY-NC 4.0, in
`open-data/stepbible-data/Tagged-Bibles/`) tags the most significant ESV word for each Hebrew and
Greek word by its *position* in the verse; it carries no ESV text, because Crossway's licence does
not let it. The ESV text is already here, so `build_study_notes.py` joins them here (run it with
`--esv-tags` to add the table to an existing database without re-extracting the EPUBs). The
positions count words in the ESV 2011/2016 text, which is the edition in `verses`; splitting on
letters and apostrophes, with a hyphen splitting a word, leaves 0.57% of 366,199 tags pointing past
their verse, and `study_esv_tags` reports those verses as `aligned: false` with no words rather
than a word that may be wrong. A different ESV edition (the 2025 text, say) would drift wherever
its wording changed, so keep the tags paired with the 2016 text. Genesis 16:13 shows the use: "God"
is H410 *El* and both "seeing" and "looks" are H7210 *ro'i*, one word the ESV renders two ways.

### Two different permissions, don't conflate them

These editions contain two legally distinct things, and the rules are not the same for both:

1. **The Bible text** — governed by the publisher's own permission notice, which grants a generous,
   explicit allowance with no need to ask.
2. **The study notes, introductions, articles, charts and maps** — separately copyrighted, with **no
   blanket allowance at all**. The ESV Study Bible's notice is explicit: "Crossway reserves all
   rights for all of the content of the ESV Study Bible." For these, a short attributed quotation
   under fair use is the whole of what's available — which is where "a sentence or two" belongs.

Verified against the permission notices in the epubs themselves (`$BIBLE_MEDIA_ROOT/bibles/`), not
from memory — the numbers are easy to misremember and one of these is commonly misquoted:

| Translation | Verses without asking | Must not exceed | Also |
|---|---|---|---|
| **ESV** (Crossway) | **1,000** (250 for audio) | 50% of your work; never a complete book | Copyright notice required on the title/copyright page |
| **CSB** (Holman) | **1,000** | 50% of your work; never a complete book | Credit line required |
| **NKJV** (Thomas Nelson) | **1,000** (printed) | 50% of a complete book *and* 50% of your work | Quotations must conform exactly to the NKJV text |
| **NIV** (Zondervan/Biblica) | **500** | 25% of your work; never a complete book | Copyright notice required; separate easier terms for church bulletins |
| **NLT** (Tyndale House) | **500** | 25% of your work; never a complete book | Copyright notice required on the copyright/title page; "NLT" initials alone suffice in nonsalable media (bulletins, newsletters) |
| **NASB** (Lockman) | **1,000** | 50% of your work; never a complete book; no more than 1,000 verses stored in an electronic retrieval system | From lockman.org's permission page (checked 2026-12-20); the epub's own notice states no threshold and says requests "must be directed to and approved in writing by The Lockman Foundation." The lockman.org terms govern |
| **LSB** (Lockman) | **1,000** | 50% of your work; never a complete book; no more than 1,000 verses stored in an electronic retrieval system | From lsbible.org/permission-to-quote-the-lsb/ (2026-09-01, recorded in `works.license`); the same terms as the NASB |
| **NA28 Greek** (Deutsche Bibelgesellschaft) | none stated | — | "Used by permission" to Crossway for that parallel edition; that grant isn't ours to inherit |

**For this repo the binding constraint is the percentage, not the verse count.** No single study is
going to approach 500 verses, so the verse ceilings are practically irrelevant. The 25%/50% test is
not: a short page that is mostly block-quoted Scripture can breach it at a couple of dozen verses.
If a study is mostly quotation with a little commentary, that's the rule it trips — and it's a sign
the study is thin anyway. Note also the ESV's 50% is measured against *the work in which they are
quoted*; whether that means one page or the whole site is not something this README can settle, so
keep individual studies comfortably clear of it rather than relying on a favourable reading.
**The NASB is covered by the same reasoning**: Lockman's permission page allows 1,000 verses and
50% of the work. It also caps electronic storage at 1,000 verses, which the full-text `nasb-1995`,
`nasb-2020` and `lsb-2021` copies in `study-notes.db` exceed: they stay local-only verification
copies, never redistributed and never committed.

**Attribution is an obligation, not a courtesy.** ESV, CSB, NKJV, NIV and NLT all require a copyright
notice where their text is quoted. Naming the translation inline — "(ESV)" after a quote, as
AGENTS.md already requires — satisfies scholarly convention but is *not* the notice these licences
ask for. The site carries the required notices on
[docs/content/about/copyright.md](../docs/content/about/copyright.md); add to it if a study
introduces a translation not already listed there.

## open-data/ and restricted-data/

Git submodules of forked open-data repos (Bible texts, lexicons, morphology, cross-references) — see [docs/content/resources/public-data-sources.md](../docs/content/resources/public-data-sources.md) for the full master list, license findings, and why each one's there. **`bible-source-files`** is the one that is not a fork: it holds our exact copies of openly licensed files their publishers offer as downloads, with each one's publisher, version, licence and SHA-256 in its README and `manifest.tsv`. Files marked non-commercial, or with no licence stated, are never put there, because it is public.

- **`open-data/`** — unconditionally open licenses only (CC BY, CC0, public domain). Safe regardless of this repo's visibility or commercial status.
- **`restricted-data/`** — usable now, but under non-commercial-only or similarly restricted terms. Fine to keep public as long as this site stays non-commercial; would need re-review if that ever changes. Never mix these into `open-data/` — the directory boundary *is* the audit boundary.

## study-state/

One structured-data file per study in progress, tracking exegesis/hermeneutics progress so work can resume across sessions. See [study-state.template.yml](../.claude/skills/develop-bible-study/study-state.template.yml) for the schema. Safe to commit — it's metadata (passages, stages, sources consulted), not copyrighted source text. **Always fill in `resources_consulted`** as you go — that's what makes a study's reasoning traceable later, for any source tier.

## The early church writings in the database

`references/build/fathers.toml` lists the 46 writings held, each with its date, any doubt about its author, what
ties him to the apostles, and where its text is. The author, title and date are what a reader needs before the
words, so every lookup gives them.

| Writings | Edition | Work |
|---|---|---|
| The Apostolic Fathers: 1 and 2 Clement, Ignatius's seven letters, Polycarp, his Martyrdom, the Didache, Barnabas, Hermas, Diognetus | Kirsopp Lake, 1912-13: English from Perseus, Greek from First1KGreek, both CC BY-SA 4.0 | `fathers-lake-en`, `fathers-lake-grc` |
| Papias, Justin, Tatian, Melito, Hegesippus, Athenagoras, Irenaeus, Theophilus and the shorter fragments | *Ante-Nicene Fathers*, public domain, from tertullian.org | `fathers-anf` |
| Aristides, *Apology*: the complete Syriac version, and the Greek that a later romance kept | *Ante-Nicene Fathers*, vol. 9, D. M. Kay's translation, from Wikisource (CC BY-SA 4.0), since tertullian.org lacks that volume | `fathers-anf9` |
| Eusebius, *Church History* and *Martyrs of Palestine* | McGiffert, 1890, public domain, from tertullian.org | `fathers-npnf` |

- **The verses** are those the editors' footnotes name, checked against the Bible's own chapter lengths. `how` says
  what sort of note it was: `quoted`, `compared` or `discussed`. For the Apostolic Fathers they come from the
  footnotes of the *Ante-Nicene Fathers*, so they are given by chapter and not by section.
- **Left out on purpose:** the letters under Ignatius's name that he did not write and the longer version of the
  seven he did, which the *Ante-Nicene Fathers* prints beside the shorter; and the English Eusebius of Lake and
  Oulton (1926-32), which is too recent to pass on.
- **Section numbers** are the printed ones. Where the page has lost a number, the lookup says which section the words
  fall in. Justin, Tatian, Athenagoras and Theophilus are numbered by chapter alone.
- **Slips of typing** found in the source pages are corrected in `misprints` in `fathers.toml`, never in the file.
- **A new writing** goes in `fathers.toml`. The text comes through `source_files.fetch`, so put the page in
  `bible-source-files` first.
- `quotation_check.py` compares `"..." (*Against Heresies* 3.3.3)` in a study with the text held here.

## Patristic texts (external, not in this repo)

Held at `$BIBLE_MEDIA_ROOT/reference/patristics/`, with a `PROVENANCE.md` recording source, date
retrieved, and licence tier per item. Added 2026-08-08 while reviewing the Twelve Apostles study set,
which had been written with patristic claims recalled from memory rather than checked — exactly the
failure mode the review skill exists to catch. Reader-facing companion page, with the reliability
grading rather than the file paths: [docs/content/resources/patristic-sources.md](../docs/content/resources/patristic-sources.md).

- **`eusebius-npnf2-01-church-history.txt`** — *Nicene and Post-Nicene Fathers* Series 2 Vol. 1
  (Schaff & Wace, eds.; trans./annotated by A. C. McGiffert, 1890), from
  [CCEL](https://ccel.org/ccel/schaff/npnf201). **Licence tier: open** (published 1890, public domain
  by age) — quote at length and cite freely. This is the go-to for Hist. eccl. 3.1 (Origen on the
  apostles' mission fields), 1.13 (Abgar/Thaddaeus), and 3.39 (Papias). **McGiffert's footnotes are
  the most valuable part**: they date and grade each tradition instead of repeating it, and they
  caught a real overstatement in this repo's own Thomas study (India is a *late* tradition; Parthia
  is the early one).
- **`apostolic-fathers-greek/`** (15 files) — 1-2 Clement, the Ignatian epistles, Polycarp, Didache,
  Barnabas, Shepherd of Hermas, Martyrdom of Polycarp, Diognetus, in Greek, from
  [jtauber/apostolic-fathers](https://github.com/jtauber/apostolic-fathers) (corrected Kirsopp Lake
  text). **Licence tier: unknown — treat as restricted.** The underlying Lake text is public domain
  by age, but the repository states no licence covering its corrections, so these files are *not*
  committed here and must not be redistributed. Brief quotation with attribution is fine. Beyond the
  apostles, the Didache and Ignatius are directly relevant to early-church-practice and Hebrew-roots
  studies.

- **`ante-nicene-fathers/`** (`anf01.txt` … `anf10.txt`, ~35 MB) — *Ante-Nicene Fathers* Vols. 1-10
  (Roberts & Donaldson, eds.; Coxe's American edition), from
  [CCEL](https://ccel.org/ccel/s/schaff/anf01). **Licence tier: open** — public domain by age, marked
  as such by CCEL. The two volumes that earn their place immediately: **anf01** has **Irenaeus**
  (*Against Heresies* 3.1.1 on Matthew writing among the Hebrews and John publishing at Ephesus;
  3.3.4 on Irenaeus having seen Polycarp), and **anf08** has the **New Testament apocrypha** including
  the *Acts of Thomas*. Also inside: Justin Martyr (anf01), Clement of Alexandria (anf02), Tertullian
  (anf03-04), Hippolytus and Cyprian (anf05), Lactantius (anf07), and the Diatessaron and Gospel of
  Peter (anf09). `anf10` is the index volume and is legitimately tiny (28 KB, image-only on CCEL) —
  not a failed download.

### These are translations, and that bounds what they can settle

**The corpus is now mixed, and which half a file belongs to decides what it can settle.** ANF and
the Eusebius NPNF volume are 19th-century English translations. Alongside them sit six
original-language texts, added 2026-09-04 and each fetched for a specific claim this repo already
makes or checks:

| Original | Covers | The claim it exists to settle |
|---|---|---|
| `victorinus-csel49-latin.txt` | Victorinus, both recensions (CSEL 49) | 2 Thess 2:7, *de medio* — the restrainer |
| `eusebius-he-gcs-greek-bk1-5.txt` | Eusebius HE 1–5, Greek (GCS/Schwartz) | Melito's canon list, HE 4.26 |
| `eusebius-he-gcs-greek-bk6-10.txt` | Eusebius HE 6–10, Greek | Origen's canon, HE 6.25 |
| `cyprian-csel3-1-latin.txt` | Cyprian's treatises (CSEL 3.1, Hartel) | 1 John 5:7-8, the Comma Johanneum — *De unitate* 6 |
| `irenaeus-harvey-vol2-latin-greek.txt` | Irenaeus, Latin + Greek fragments (Harvey) | Revelation 13:18, the 616 variant — *Adv. Haer.* 5.30.1 |
| `augustine-migne-pl40-latin.txt` | Augustine, PL 40 | John 7:53–8:11 — *De coniugiis adulterinis* 2.7 |
| `tertullian-csel47-latin.txt` | Tertullian (CSEL 47, Kroymann) | 1 John 5:7-8 — *Adv. Praxean* 25, *"qui tres unum sunt, non unus"* |
| `apostolic-fathers-greek/` | 15 Apostolic Fathers, Greek (Lake) | 1 Clement 5.4 on Peter, Ignatius, Didache |

Three more were added 2026-12-05 for Matthew 13:31-33 (the mustard seed and the leaven). CCEL now
refuses scripted downloads, so they came from other hosts of the same texts (PROVENANCE.md):

| Text | Covers | The claim it exists to settle |
|---|---|---|
| `chrysostom-npnf1-10-homily46-matthew.txt` | Chrysostom, *Homilies on Matthew* 46 (NPNF1 10) | How the leaven was read in the 4th century; "He said not, put, simply, but hid" |
| `cyril-alexandria-luke-payne-smith-sermons89-98.txt` | Cyril of Alexandria, *Commentary on Luke*, Sermons 89-98 (Payne Smith, 1859) | Luke 13:18-21 in Luke's setting, Sermon 96 |
| `augustine-quaestiones-evangeliorum-1-latin.txt` | Augustine, *Quaestiones Evangeliorum* 1 (PL 35 text) | 1.11 the mustard seed, 1.12 the leaven as love |

The dispensational writers who read the leaven as corruption (Scofield 1917, Darby, Gaebelein) and
Trench's *Notes on the Parables* (1855) are not fathers; they sit in
`$BIBLE_MEDIA_ROOT/reference/historic-commentary/` (`[profiles.historic-commentary]`).

**Jerome's Prologue to the Canonical Epistles is deliberately absent.** It was wanted for the claim
that Jerome defended the Comma there. Migne PL 29 and PL 30 were both fetched and checked and carry
no such prologue — PL 29 is the Old Testament half of the *Divina Bibliotheca* only. The one
downloadable text that would carry it is Wordsworth & White's Vulgate, **1937**, too recent for
public-domain-by-age, so it was not taken. Fetchable is not the same as holdable. And it would not
have settled the question anyway: the dispute is over *who wrote* the prologue, which no manuscript
decides.

All are uncorrected OCR of public-domain print. Good for locating a passage and quoting a phrase;
check a long quotation against page images. Greek OCR is much worse than Latin — search word stems,
not accented phrases. Full detail, including what was verified present in each, is in the volume's
own `PROVENANCE.md`.

**Three documents describe this corpus, and `references/check_sources.py` now checks they agree.**
This file is what an agent reads for what may be quoted; the volume's `PROVENANCE.md` records where
each text came from and what was verified inside it; and
[docs/content/resources/patristic-sources.md](../docs/content/resources/patristic-sources.md) tells a
reader which sources back the site's claims. They serve different readers, which is why they drift —
the reader-facing one went stale first, still promising that every patristic claim had been checked
against one of three sources after seven more had been added. A text missing from any of the three is
invisible to somebody, so the check errors on it. It skips when the volume is unmounted. ANF and the Eusebius volume are Roberts-Donaldson and McGiffert
Englishing their originals; the only original-language texts on the volume are the fifteen Apostolic
Fathers in Greek. So Victorinus, Tertullian, Cyprian, Lactantius and Jerome are readable here only
through a translator, and Melito survives inside Eusebius's Greek, of which we hold the English.

The repo already refuses to settle a Bible question from an English version when the original is
available — [the ESV note in AGENTS.md](../AGENTS.md) is exactly that rule — and the fathers get the
same treatment:

| Question | ANF/NPNF can answer it? |
|---|---|
| Does this father discuss the passage at all, and where? | **Yes** — locating and citing is what the corpus is for |
| What is he arguing? | **Yes.** A gloss like Victorinus's "in the kingdom of the Romans... among the Cæsars" survives translation |
| Did he use *this exact word*? Is a phrase absent from his text? Does his wording match a quotation? | **No.** That is a claim about Latin or Greek, and a translation cannot support it |

**The case that produced this rule, and how it ended.** Victorinus's *Commentary on the Apocalypse*
11.7 was read here as evidence that a phrase attributed to him — "when the church shall have gone
out of the midst" — "is not in the text", because ANF renders 2 Thessalonians 2:7 as *"until he be
taken out of the way."* **The Latin was then fetched, and the claim was wrong.** Haussleiter's
critical edition (CSEL 49, 1916, now on the volume as `victorinus-csel49-latin.txt`) prints both
recensions and both carry *de medio*: *donec de medio tollatur* (Editio Victorini, p. 102) and
*donec de medio fiat* (Recensio Hieronymi, p. 103). ANF's "out of the way" is an idiomatic Englishing
of the same three words, and reading it as evidence against the phrase was exactly the error this
section forbids.

What the Latin *does* show is subtler and could not have been got from the translation either: both
verbs are impersonal, and **no *ecclesia* stands in either clause** — so a rendering that supplies
"the church" as the subject is adding the disputed term. The lesson runs both ways: the translation
neither refutes the wording nor establishes it.

**For other wording questions**, the sources are Migne's *Patrologia Latina*, CSEL, or the Greek of
Eusebius. The Internet Archive carries public-domain CSEL and PL volumes and is reachable from the
sandbox — CSEL 49 came from identifier `victoriniepiscop49victuoft`. Adding one is a licence-tier
decision like any other source; a pre-1929 critical edition is public domain by age.

**Fetching more from CCEL.** The plain text lives at `/ccel/s/schaff/<id>/cache/<id>.txt`. The
`/ccel/schaff/<id>.txt` landing page **returns HTML with a 200**, so a naive fetch looks like it
worked until you read the file — check for `<!DOCTYPE` before trusting it. `ccel.org` and
`www.ccel.org` are in the sandbox network allowlist in `.claude/settings.json`.

**Nothing is currently outstanding.** Every patristic claim on the site has been verified against
primary text.

## Word study & original-language tools

**For a word on its own, `bible_dictionary`** (`references/build/dictionary_lookup.py`) gives what the site's Dictionary page
shows, with no verse needed. The meanings, reasons and roots come from `entries` in `bible-text.db` and the rest from the files the page is
served, so after words are accepted it is up to date once the rebuild in [commands.md](../docs/dev/commands.md) has run. The public
connector's `word_study` gives the same entry (`app/src/connector/dictionary.js`).

**Start with `bible_word_study`** (`references/build/word_study.py`). It needs no private file: with
`$BIBLE_MEDIA_ROOT` absent it answers in full. What it rests on:

| Part of the answer | Source | Licence |
|---|---|---|
| Text, word class, glosses | MACULA Greek (SBLGNT) and Hebrew (WLC) | CC BY 4.0 |
| Which dictionary word it is | Greek: the number most of the Berean, STEPBible, unfoldingWord and MACULA agree on. Hebrew: OSHB | public domain, CC BY, CC BY-SA |
| Senses, fields of meaning, the verses under each | UBS Dictionaries of the Greek New Testament and of Biblical Hebrew | CC BY-SA 4.0 |
| Classical background (Greek) | Liddell-Scott-Jones, edited by Tyndale House (STEPBible's TFLSJ) | CC BY 4.0 |
| Dictionary articles | Abbott-Smith (STEPBible's TBESG), Brown-Driver-Briggs in full (BibleAquifer), Strong | CC BY, CC0, public domain |
| The Septuagint's word for a Hebrew word | MACULA Hebrew | CC BY 4.0 |

Brown-Driver-Briggs is corrected by script on every build (`brown_driver_briggs.py`): the slips the Lamp
Bible project found against the 1906 print, then Hebrew letters the scan misread, changed only where the
verse the lexicon cites has the right spelling. The downloads are fixed to a commit and checked, so a
rebuild gives the same text.

Know its limits. A Greek count follows the dictionary word, so it can differ from a count by MACULA's
lemma, which files δεῖ under δέω. The Septuagint links cover about three words in four, and in Daniel
they follow a different Greek text from Brenton's. The UBS dictionaries give no verse list for very
common words (εἰμί, כֹּל). MACULA's own domain codes, which `bible_domain` reads, are used by its makers
"with permission", so quote the UBS field instead.

For the Hebrew/Aramaic/Greek word studies AGENTS.md requires (original text + gloss + pronunciation), prefer the forked data in `open-data/` (`hebrew-lexicon`, `strongs`, `morphhb`, `stepbible-data`, `greek-resources`) for agent/offline use — queried via `bible-text.db` above. For quick manual lookups:

- **[Blue Letter Bible](https://www.blueletterbible.org/)** — interlinear + Strong's-tagged lookup, Hebrew and Greek, free.
- **[STEP Bible](https://www.stepbible.org/)** (Tyndale House) — interlinear, lexicons, and original-language search, free.
- **[Bible Hub interlinear](https://biblehub.com/interlinear/)** — quick interlinear + Strong's cross-links.
- **[PrecepAustin](https://www.preceptaustin.org/greek_word_study)** — Bruce Hurt's verse-by-verse word-study compilation site; useful as one more cross-check pass and as a pointer into public-domain classics (Vine's, Robertson's *Word Pictures*, Vincent's *Word Studies*) it curates per-word. It's the author's own synthesis, not raw lexical data, so treat it like a named commentary: cite with attribution, don't bulk-borrow. Its own explicit caution is worth repeating here — "every lexicon is at least in part a product of the lexicon writer's systematic bias," including Thayer's — a reason to cross-check a load-bearing gloss against more than one lexicon (Louw-Nida/SDBH below, TWOT, BDAG) rather than settling on the first one that supports a reading.
- **Louw & Nida, *Greek-English Lexicon of the New Testament Based on Semantic Domains*** (Greek) and **SDBH, *Semantic Dictionary of Biblical Hebrew*** (Hebrew) — group words by usage relationship rather than lexical root; the cross-check step in the fuller word-study method (see the [develop-bible-study word-study-method.md](../.claude/skills/develop-bible-study/word-study-method.md)) leans on these. Available as local data via `open-data/macula-greek` (`@ln`/`@domain`) and `open-data/macula-hebrew` (`@sdbh`/`@lexdomain`) — see [docs/content/resources/public-data-sources.md](../docs/content/resources/public-data-sources.md) for the license caveat on the Greek domain field specifically.
- **TWOT** (*Theological Wordbook of the Old Testament*, Archer, Harris & Waltke, Moody Publishers) — the standard companion to Strong's/BDB for Hebrew root theology. `references/build/twot/twot_strongs_map.json` **is committed** and gives a `TWOT root → {strongs_id, bdb_id, lemma, xlit, gloss}` reverse-lookup, made from the Open Scriptures Hebrew lexicon; its gloss is mostly BDB's and never TWOT's. The fuller OCR/segmentation extraction of TWOT's actual discussion prose (`references/build/twot/`) is **not committed** and must not be — TWOT has no open license, unlike the bare Strong's numbers/glosses in the map above (same distinction as the caveat already on the `strongs` fork in [docs/content/resources/public-data-sources.md](../docs/content/resources/public-data-sources.md)).
- **Trench, *Synonyms of the New Testament*** (1880) and **Girdlestone, *Synonyms of the Old Testament*** (1897) — public domain, and the gap the other resources on this list don't cover: distinguishing *between* two near-synonyms rather than defining one word in isolation. Reach for these specifically when a study's argument turns on why the text uses one word and not a close alternative — the same kind of finding as this site's own *kophinos*/*spyris* distinction in the Bread of Life study, which Trench-style comparison would have been the traditional way to reach. Free full text on [archive.org](https://archive.org) and [Perseus](http://www.perseus.tufts.edu/).
- **Moulton & Milligan, *The Vocabulary of the Greek Testament*** (1930) — documentary papyri (private letters, receipts, contracts) rather than literary Greek, showing how a word was used in *ordinary* first-century speech. A useful check against reading a term as more technical or "special" than it actually was outside a theological text — public domain, free on archive.org.

For Hebrew *language learning* (as opposed to word-study lookup), see the existing [resources/hebrew-learning-resources.md](../docs/content/resources/hebrew-learning-resources.md).

## Cross-reference tools

- **Treasury of Scripture Knowledge (TSK)** — public domain (1836), the standard cross-reference set; available on Bible Hub and Blue Letter Bible per-verse.
- **Bible Gateway / Bible Hub parallel view** — quick multi-translation comparison, needed for the translation-comparison step in Phase 6 of the skill.

## Secondary/commentary sources (local-only, not committed)

These are commercially-sold or otherwise copyrighted works. The **source files themselves** aren't committed to this repo — this is a public repo, and committing an entire copyrighted work would be redistribution, not personal use. Most are queryable through `study-notes.db` above rather than by hand.

That doesn't mean these sources can't be *cited*. **They should be** — citing a restricted or copyrighted source by name, with attribution and a reasonably short quotation, is a normal and expected thing to do in a public study, not something to avoid. What copyright actually constrains: quoting *too much* of one source (a full paragraph or note, not a sentence or two) into a committed file, or citing without attribution. Every study should end with a **References & Recommended Reading** section (see the skill's Phase 7) naming every source actually drawn on — restricted/copyrighted ones by name included — so a reader can go find the fuller discussion themselves.

- *How to Read the Bible for All Its Worth* (Fee & Stuart, 4th ed.) — the methodology behind the develop-bible-study skill. Source PDF + a full local markdown extraction live next to each other on the media volume, for personal reference only. The site's own public write-up of these principles, for readers rather than for the skill tooling, is [docs/content/scripture/how-to-read-the-bible.md](../docs/content/scripture/how-to-read-the-bible.md).
- Gerald L. Stevens, "Word Study Guide — New Testament" (seminary course handout) — the methodology behind [word-study-method.md](../.claude/skills/develop-bible-study/word-study-method.md). Source PDF at `$BIBLE_MEDIA_ROOT/resources/NTWordStudyGuide.pdf`; the skill file is an original synthesis of the method, not a reproduction.
- *ESV Study Bible* (Crossway, 2016), *NIV Cultural Backgrounds Study Bible* and *NKJV Cultural Backgrounds Study Bible* (Zondervan, ed. John H. Walton & Craig S. Keener), *NIV Biblical Theology Study Bible* (Zondervan), *CSB Ancient Faith Study Bible* (Holman), *NLT Life Application Study Bible, Third Edition* (Tyndale House, 2019) and *NLT Christian Basics Bible* (Tyndale House, ed. Mike Beaumont & Martin Manser, 2017) — all queryable via `study-notes.db` above.
- *NASB 1995 Update* and *NASB 2020 Text Edition* (The Lockman Foundation) — verse text only, no notes; queryable via `study-notes.db` for verification; see the permissions table above for Lockman's terms (1,000 verses, 50% of the work).
- *The Bible Knowledge Commentary* (ed. John F. Walvoord & Roy B. Zuck, Victor Books, 1983-85) — the dispensational commentary; EPUB on the media volume's `reference/`, read raw (see the table above).
- Any other commentary consulted for a study should be recorded per-study in that study's `resources_consulted` field *and* named in the study's own References section — not duplicated here.
