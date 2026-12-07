"""MCP server exposing this repo's reference databases as tools for an agent session.

Every tool below is a thin wrapper around a `lookup_*`/`list_works` function imported
from query.py (bible-text.db), twot_lookup.py (TWOT root map) or study_notes_query.py
(study-notes.db) -- no query logic lives in this file. That's deliberate: query.py and twot_lookup.py are usable standalone from the CLI whether
or not this server is running (that's the fallback path for an agent without MCP configured,
and the normal path for you at the terminal); this file only adds a second, structured
front end over the exact same functions, so the two can never drift apart or disagree.

To add a resource's tools here: write its `lookup_*` functions in a plain library module
(pure functions returning JSON-friendly dicts/lists, a `connect()`/`load_*()` that raises
FileNotFoundError rather than SystemExit -- see query.py/twot_lookup.py for the pattern), then add
one `@mcp.tool()` wrapper per function below. Do not put SQL or JSON parsing in this file.

study-notes.db (external commercial commentary, quotation-only tier) is exposed through the
`study_*` tools at the bottom of this file. It needs tighter discipline than bible-text.db and
TWOT: it lives outside the repo tree on its own volume (an NAS share over SMB until
2026-09-19, local disk since), so study_notes_query refuses queries that would scan it, and
its returns are snippet-capped and stamped with attribution. Its tools answer with
{available: false, reason, remedy} instead of raising when the volume is absent -- an agent that
is told a source is unmounted behaves correctly; one that waits on a slow query invents a reason.

Run directly for a quick check: `uv run python mcp_server.py` (stdio transport).
Registered with Claude Code via ../../.mcp.json.
"""
import pathlib
import tomllib

from mcp.server.fastmcp import FastMCP

import evidence as evidence_lib
import passage_brief as passage_brief_lib
import query
import research_batch
import source_catalog
import study_notes_query
import study_structure
import edersheim
import twot_lookup

def _version() -> str:
    """This server's own version, from references/build/pyproject.toml.

    Without it FastMCP reports the `mcp` SDK's version in serverInfo -- so a client asking what
    version of bible-references it is talking to was told "1.28.1", a number that moves when the
    SDK is upgraded and never moves when a tool is added or its behaviour changes. Reading the
    project version keeps one source of truth and makes the answer mean something.
    """
    with open(pathlib.Path(__file__).resolve().parent / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


mcp = FastMCP(
    "bible-references",
    instructions=(
        "Local Bible reference data: bible-text.db (open/restricted translations, Greek/Hebrew "
        "morphology, semantic domains, cross-references), study-notes.db (commercial study-Bible "
        "commentary and the ESV/NIV/NKJV/CSB/NASB/LSB translations), and the TWOT root map.\n"
        "\n"
        "WHICH TOOL:\n"
        "1. Starting on a passage -> passage_brief. One call returns versification, book "
        "introduction, the BSB section and parallel accounts, text in each translation you name, "
        "two interlinears (ULT and BSB), TWOT roots, cross-references, variants with the "
        "translators' edition footnotes, every person and place named, and study notes, in "
        "exegesis order.\n"
        "2. Several lookups that passage_brief does not cover -> research_batch_run (see "
        "research_batch_tools for what it dispatches). One connection per database instead of one "
        "per call: a measured 9x on study-notes.db across twelve lookups.\n"
        "3. One specific fact -> the individual tool. Which individual a name means, and their "
        "family -> bible_names. Where a passage sits and what tells the same story -> "
        "bible_section.\n"
        "4. A bare frequency claim (\"basileia occurs N times\"), not the occurrence list -> "
        "bible_concordance with count_only=True. A common word's full list can exceed this "
        "tool's own output limit (G932 unrestricted is 581 rows) and, inside "
        "research_batch_run, can consume the whole batch's output budget by itself.\n"
        "\n"
        "THINGS THAT FAIL SILENTLY:\n"
        "- The ESV, NIV, NKJV and CSB exist ONLY in study-notes.db. Use study_verse, and verify a "
        "quotation against it rather than from memory.\n"
        "- A reference is not a universal address. Hebrew Joel 3:1 is English Joel 2:28; LXX "
        "Psalm 22 is English Psalm 23. Reading one scheme's text under another's reference raises "
        "no error. passage_brief reports this for you; otherwise use bible_align or "
        "bible_parallel.\n"
        "- Read a lookup's `warning` before concluding anything from an empty result. It says "
        "whether the book code was wrong, the text is in study-notes.db, or another work holds the "
        "book (the Septuagint spans ebible-grcbrent and swete-lxx).\n"
        "- A name is not a person: there are 29 Zechariahs. bible_names returns individuals, not "
        "spellings.\n"
        "- The BSB's section headings and parallel-passage lines are its translators' editorial "
        "work. Use them as a map and a completeness check, never quote them as Scripture.\n"
        "- An unreachable source is not an answer. If a tool reports available:false, say so and "
        "stop; never substitute recalled verse text. study_status says whether study-notes.db is "
        "reachable and how to fix it if not.\n"
        "\n"
        "QUOTING: every result carries its own license tier. 'open' may be quoted at length; "
        "'restricted-nc' briefly with attribution; 'quotation-only' is a sentence or two with "
        "attribution in a committed file, though unrestricted for lookup and verification. "
        "bible_works and study_works list the tiers. The default translation is the site's reading "
        "translation, the BSB (public domain, set in references/sources.toml); the WEB is also "
        "public domain. BLB, YLT and the interlinears are for checking, not quoting."
    ),
)

# FastMCP does not accept a version, but the low-level Server it wraps does, and leaving it unset
# makes serverInfo report the `mcp` SDK's version instead -- a client asking what version of
# bible-references it is talking to was told "1.28.1", a number that moves on an SDK upgrade and
# never moves when a tool changes. This is the only route in mcp 1.28.
mcp._mcp_server.version = _version()


# ---------------------------------------------------------------------------
# bible-text.db
# ---------------------------------------------------------------------------

@mcp.tool()
def bible_word(strongs: str | None = None, lemma: str | None = None, book: str | None = None) -> list[dict]:
    """Every occurrence of a Strong's number (e.g. 'G680', 'H1') or exact lemma across the
    ingested Greek/Hebrew morphology sources. Give strongs or lemma (or both); optionally
    restrict to one OSIS book code (e.g. 'Mark')."""
    conn = query.connect()
    try:
        return query.lookup_word_annotated(conn, strongs=strongs, lemma=lemma, book=book)
    finally:
        conn.close()


@mcp.tool()
def bible_concordance(strongs: str, book: str | None = None, work_id: str | None = None,
                       count_only: bool = False) -> list[dict]:
    """Every occurrence of one Strong's number, for tracing how a word is used across the
    whole corpus (or one book/source). This is the word-study 'concordance' step.

    Set count_only=True for a bare frequency claim ("basileia occurs N times in the NT").
    A high-frequency word's full occurrence list can exceed this tool's own output limit --
    G932 unrestricted is 581 rows, still 162 even restricted to work_id='macula-greek-sblgnt'
    -- while the count is always exactly one row. Also the right choice inside
    research_batch_run for the same reason: an uncapped concordance request there can blow the
    whole batch's output budget by itself."""
    conn = query.connect()
    try:
        return query.lookup_concordance(conn, strongs, book=book, work_id=work_id,
                                         count_only=count_only)
    finally:
        conn.close()


@mcp.tool()
def bible_domain(code: str) -> list[dict]:
    """Every word sharing a Louw-Nida (Greek, e.g. '23.136') or SDBH (Hebrew) semantic
    domain code -- for the semantic-domain cross-check in a word study."""
    conn = query.connect()
    try:
        return query.lookup_domain(conn, code)
    finally:
        conn.close()


@mcp.tool()
def bible_verse(book: str, chapter: int, verse: int, translation: str | None = None) -> dict[str, object]:
    """Translation text, word-by-word morphology, and any translator/study notes for one
    verse. translation defaults to the site's reading translation (the BSB); give a code like 'KJV', 'ASV', or 'ebible-heb'.
    For a range of verses, use bible_passage instead (cheaper -- no morphology noise)."""
    conn = query.connect()
    try:
        return query.lookup_verse(conn, book, chapter, verse, translation=translation)
    finally:
        conn.close()


@mcp.tool()
def bible_syntax(book: str, chapter: int, verse: int, work_id: str | None = None) -> dict[str, object]:
    """Clause-level syntax and coreference for one verse, from the MACULA annotation -- what
    morphology alone can't tell you: which word is subject vs object vs indirect object, what an
    implicit subject refers to, what a pronoun points back at, and for Hebrew whether a noun is in
    construct and which conjugation a verb is (qatal/wayyiqtol/yiqtol, in the sub_type field).

    Pointers are resolved to the word they name, across verse boundaries where the antecedent sits
    earlier. Hebrew OT and Greek NT only; a null field means 'not annotated', not 'no such role',
    so don't read absence off it. Use this after bible_verse when the argument turns on who is
    doing what to whom rather than on a single word's meaning."""
    conn = query.connect()
    try:
        return query.lookup_syntax(conn, book, chapter, verse, work_id=work_id)
    finally:
        conn.close()


@mcp.tool()
def bible_passage(book: str, chapter: int, verse_start: int, verse_end: int,
                   end_chapter: int | None = None, translation: str | None = None,
                   include_notes: bool = False) -> dict[str, object]:
    """Translation text for a verse range (a pericope), in one call instead of one
    bible_verse call per verse. If the range crosses a chapter boundary, set end_chapter
    (verse_end is then read in end_chapter); otherwise verse_start/verse_end are both
    within `chapter`. Text only unless include_notes=True."""
    conn = query.connect()
    try:
        return query.lookup_passage(
            conn, book, chapter, verse_start, verse_end,
            end_chapter=end_chapter, translation=translation, include_notes=include_notes,
        )
    finally:
        conn.close()


@mcp.tool()
def bible_crossref(book: str, chapter: int, verse: int, min_votes: int = 0, limit: int = 20,
                   from_scheme: str = "english") -> list[dict]:
    """Cross-references for one verse (OpenBible.info/TSK-style data), highest-voted first.

    ONE OF THREE related tools -- pick by what you need, they answer different questions:
      bible_crossref  (this)  crowd/tradition-assembled links. Broad coverage, no evidence
                              attached. Leads to chase, not proof.
      bible_links             links computed from the texts themselves, graded by shared wording.
                              Finds what the lists miss; use when you need textual grounds.
      bible_trace             both of the above for one verse, each connection carrying how it was
                              established and the words the two verses share. The richest, and the
                              one to use when a study turns on where a verse comes from.

    Raise min_votes to drop low-confidence links. The data is numbered in the english scheme,
    so pass from_scheme='masoretic' or 'lxx' when your reference came off a Hebrew or
    Septuagint text -- otherwise Joel 3:1 returns the links for the wrong verse."""
    conn = query.connect()
    try:
        return query.lookup_crossref(conn, book, chapter, verse, min_votes=min_votes, limit=limit,
                                     from_scheme=from_scheme)
    finally:
        conn.close()


@mcp.tool()
def bible_parallel(book: str, chapter: int, verse: int, target: str, source: str | None = None) -> dict:
    """The same verse in another work, aligned by chapter AND verse.

    Use this rather than assuming a reference carries across, especially in the Psalms. The chapter
    shift is a scheme property (English Psalm 40 is LXX Psalm 39); the verse shift is not -- Hebrew
    and Greek count a psalm's superscription as verse 1 and most English editions don't, and which
    a given edition does varies by edition, so it is measured between the two works you name.
    English Psalm 40:6 is LXX Psalm 39:7, the verse Hebrews 10:5 quotes; without the verse step it
    resolves to 39:6 and returns the wrong text. `source` defaults to the reading translation (the BSB).
    """
    conn = query.connect()
    try:
        return query.lookup_parallel(conn, book, chapter, verse, source, target)
    finally:
        conn.close()


@mcp.tool()
def bible_links(book: str, chapter: int, verse: int, link_type: str | None = None,
                min_run: int = 0) -> dict:
    """Derived scripture links at one reference, both directions, grouped by class.

    Prefer bible_trace when you want these plus the crowd-assembled cross-references and the
    shared wording in one answer; use bible_crossref for tradition-assembled leads alone. This
    tool is the right one when you specifically want links the lists missed.

    Computed from the texts themselves rather than taken from a cross-reference list, so these find
    links such lists miss. The three classes are NOT equivalent evidence and must never be merged:

      quotation-greek   New Testament quoting the Septuagint. A textual fact -- both sides are the
                        same language, so the quotation is literally the same words.
      inner-biblical    the Hebrew Old Testament quoting itself (Kings//Chronicles, Kings//Isaiah,
                        the Decalogue). Equally textual, no translation in between.
      quotation-hebrew  a Hebrew New Testament matching the Hebrew Old Testament. CANDIDATES ONLY --
                        those are 19th-century translations, so a match means a Hebraist judged this
                        a quotation, which is informed opinion rather than evidence. Valuable
                        because it catches quotations the Greek misses, where the New Testament
                        follows the Hebrew rather than the Septuagint. Verify in Greek before using.

    Grade by `longest_run`: 8 or more reads as quotation, 4-5 is usually a shared formula.
    `corroborated` means openbible independently names the same passage; a strong run without it is
    a link the tradition missed, not a weak one. Give references as an English Bible numbers them.
    """
    conn = query.connect()
    try:
        return query.lookup_links(conn, book, chapter, verse, link_type=link_type, min_run=min_run)
    finally:
        conn.close()


@mcp.tool()
def review_gaps(study_path: str, limit: int = 10) -> dict:
    """What links to a study's passages that the study never mentions.

    NOTE the name. This is about a STUDY FILE in docs/content/ -- a page you are reviewing. It has
    nothing to do with the `study_*` tools, which are about STUDY BIBLES (ESV, NIV, Cultural
    Backgrounds) in study-notes.db. It was called `study_gaps` until 2026-09-18 and that alias
    still works; prefer this name.

    Reads the study's own primary_passage and bible_references frontmatter, gathers quotation links
    (derived from the Greek), the BSB's parallel accounts and openbible cross-references against
    those passages, subtracts every chapter the study already cites, and ranks what is left:
    quotations, then parallel accounts, then cross-references. Use it during a review pass; a study
    with neither frontmatter field is invisible to it and reports so.

    The kinds are not equivalent and are kept apart: a quotation at a strong run is a textual
    fact, a parallel account is the translators' judgment that two passages tell one story, a
    cross-reference is a lead worth chasing. `study_path` is repo-relative, e.g.
    docs/content/last-things/rapture.md
    """
    import sqlite3
    import study_gaps as gaps

    path = (gaps.REPO_ROOT / study_path).resolve()
    if not path.is_file():
        return {"error": f"no such study: {study_path}"}
    conn = sqlite3.connect(f"file:{gaps.DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        title, chapters, raw = gaps.study_references(path)
        if not chapters:
            return {"study": study_path, "title": title,
                    "warning": "no primary_passage or bible_references -- invisible to this check"}
        ranked = gaps.gaps_for(conn, chapters)
        for entry in ranked:
            entry["from"] = sorted(entry["from"])
        return {"study": study_path, "title": title, "cites_chapters": len(chapters),
                "cited_references": raw, "gap_count": len(ranked), "gaps": ranked[:limit]}
    finally:
        conn.close()


@mcp.tool()
def study_gaps(study_path: str, limit: int = 10) -> dict:
    """Deprecated alias for review_gaps -- use that name instead.

    Renamed 2026-09-18 because `study_gaps` sat in the same namespace as `study_verse`,
    `study_note` and `study_intro`, which are about study BIBLES rather than about this repo's
    study files. Kept so existing scripts and skill files keep working.
    """
    return review_gaps(study_path, limit=limit)


@mcp.tool()
def bible_interlinear(book: str, chapter: int, verse: int, interlinear: str = "ult") -> dict:
    """Which original-language word each English word renders, for one verse.

    Reach for this whenever a study makes something turn on an English word -- before writing "the
    text says X", check what X is actually translating. Every other tool here describes one side or
    the other; this is the only one that links them, using unfoldingWord's ULT alignment against
    the UHB (Hebrew) and UGNT (Greek).

    The mapping is many-to-many and comes back that way. Genesis 1:1's "the heavens" renders both
    אֵת and הַשָּׁמַיִם, because the Hebrew object marker has no English of its own and the alignment
    encloses the phrase twice. Two rows sharing an English phrase is the data being honest, not a
    duplicate to filter out.

    Two cautions. ULT is one literal translation, so this answers "what does ULT render this with",
    not "what must this English word mean" -- for the word's own range use `bible_word`. And the
    Greek side is the UGNT, a Bunning Heuristic Prototype text rather than the SBLGNT the rest of
    this database uses: at John 1:34 they differ (υἱός against ἐκλεκτός), so check `bible_verse`
    before resting a New Testament argument on the wording here.

    interlinear="bsb" asks the same of the Berean Interlinear instead: the BSB's English against
    the WLC and the tables' Nestle-based Greek, with the tables' own parsing codes and no lemma.
    Run both when a study rests on a rendering: two independent translations that agree are
    worth more than either alone.
    """
    conn = query.connect()
    try:
        return query.lookup_interlinear(conn, book, chapter, verse, interlinear=interlinear)
    finally:
        conn.close()


@mcp.tool()
def bible_alignment_diff(book: str, chapter: int, verse: int, verse_end: int | None = None) -> dict:
    """Where the ULT and the Berean Interlinear render the same Hebrew or Greek word differently.

    The two are independent committees working from different base texts. A word they render alike
    does not hang on one translator's choice; a word in `differences` is one to look at before
    resting an argument on an English term (Romans 3:25's ἱλαστήριον is "a propitiation" in the ULT
    and an "atoning sacrifice" in the BSB). `text_differs` lists original words only one base text
    has: a verse boundary that falls elsewhere, or Psalm 51's title, which the Berean numbers as
    verse 1. A difference is reported, never judged: whether it matters is the study's call.
    Function-word and nested-frame artefacts are skipped. Give `verse_end` for a range in one chapter.
    """
    conn = query.connect()
    try:
        return query.lookup_alignment_diff(conn, book, chapter, verse, verse_end)
    finally:
        conn.close()


@mcp.tool()
def bible_grammar(term: str, full: bool = False, language: str | None = None) -> list:
    """Biblical Hebrew and Greek grammar articles -- what a FORM does, as against what a word means.

    The lexicons reached through `bible_word` and `twot_root` say what a word means. This says what
    the morphology is doing: what a gentilic adjective is, how the dual differs from the plural,
    what the definite article does in a construct chain, what the genitive case ending signals,
    what the aorist tense states. develop-bible-study's Phase 4 asks for "grammar/syntax points
    that affect meaning" and this is where they come from -- previously they came from recall,
    which is exactly the habit this project exists to replace.

    Search by slug, title or phrase: "gentilic", "construct", "dual", "cohortative", "genitive",
    "aorist", "middle". Pass `full=True` for the complete article once you have found the right
    one; the default truncates so several can be scanned at once. `language` ("hebrew" or "greek")
    limits the search; each result names its work_id (uw-uhg or uw-ugg). Source is unfoldingWord's
    UHG and UGG, CC BY-SA 4.0.
    """
    conn = query.connect()
    try:
        return query.lookup_grammar(conn, term, full=full, language=language)
    finally:
        conn.close()


@mcp.tool()
def bible_translation_notes(book: str, chapter: int, verse: int | None = None, verse_end: int | None = None,
                            support: str | None = None, include_intro: bool = False, limit: int = 60) -> dict:
    """unfoldingWord Translation Notes on a verse, a range or a chapter -- a check on exegesis.

    Each note names the original-language phrase, the figure or construction it is (`support`:
    figs-metaphor, figs-metonymy, figs-idiom, figs-activepassive, figs-explicit, writing-pronouns)
    and how a translator might render it. Use it after the exegesis, to see whether an editor
    reads a phrase as a metaphor or an implied subject where you did, never to settle what a
    verse means: the notes are written for translators, and silence is not evidence.
    Numbered as the ULT is (English). CC BY-SA 4.0, so quote briefly with attribution to
    unfoldingWord. Pass `support` to filter, `include_intro` for the book and chapter introductions.
    """
    conn = query.connect()
    try:
        return query.lookup_translation_notes(conn, book, chapter, verse, verse_end, support,
                                              include_intro, limit)
    finally:
        conn.close()


@mcp.tool()
def bible_variants(book: str, chapter: int, verse: int | None = None) -> dict:
    """Where the Dead Sea Scrolls read something the Masoretic text does not.

    Use it when a study rests on an Old Testament reading, especially one a New Testament writer
    quotes. Deuteronomy 32:8 is the standard case: 4Q37 reads "sons of God" where the Masoretic has
    "sons of Israel", and the Septuagint and New Testament follow the scroll.

    Compared at LEMMA level -- the scrolls' fuller spelling and their habit of writing a prefix as
    a separate word make 99% of verses "differ" on surface forms, which tells you nothing -- and
    only fully-extant scroll words count, since 46% of signs in this corpus are a modern editor's
    reconstruction. Reported one way only: a lemma the scroll has and the Masoretic lacks is a
    reading, while the reverse is nearly always damage.

    ALWAYS check `extant_words` before leaning on a row. It says how much of that verse survives:
    Deuteronomy 32:8's reading is legible but sits in a verse where only two words do, and a study
    should say so rather than cite it flat. Omit `verse` for a whole chapter.
    """
    conn = query.connect()
    try:
        return query.lookup_variants(conn, book, chapter, verse)
    finally:
        conn.close()


@mcp.tool()
def dss_text(scroll: str | None = None, fragment: str | None = None, line: str | None = None,
             line_end: str | None = None, search: str | None = None, limit: int = 40) -> dict:
    """A Dead Sea Scroll by column or fragment and line -- the sectarian scrolls too, which carry no
    Bible reference and so are invisible to bible_verse and bible_variants.

    Use it for what was read of the Messiah before Christ: 4Q174 (4QFlorilegium) 1-2 i 10-13 reads
    2 Samuel 7:11-14 and Amos 9:11 of 'the Branch of David'; 4Q175 (Testimonia) strings Deuteronomy
    18:18 and Numbers 24:17 together; 1QS ix 11 waits for 'the Messiahs of Aaron and Israel'; CD
    vii 18-21 reads Numbers 24:17's star. Cite a scroll as scholars do: siglum, fragment or column,
    line.

    `scroll` alone lists its fragments; add `fragment` ('1-2 i', 'ix', or Abegg's 'f1_2i') for its
    lines and `line`/`line_end` for a range. `search` finds Hebrew in one scroll or all (משיח; צמח
    דויד), by consonants. CC BY-NC: quote briefly. Read `marks`: a word inside [ ] is a modern
    editor's reconstruction, not manuscript evidence -- check `extant_words` before leaning on a line.
    """
    conn = query.connect()
    try:
        return query.lookup_dss_text(conn, scroll, fragment, line, line_end, search, limit)
    finally:
        conn.close()


@mcp.tool()
def bible_trace(book: str, chapter: int, verse: int, translation: str | None = None) -> dict:
    """Everything the corpus knows about one verse, with the evidence for each connection shown.

    The tool to reach for when a study turns on where a verse comes from, and the widest of the
    three link tools: it folds in what bible_links computes from the texts and what bible_crossref
    carries from tradition. Reach for those two directly only when you want one kind alone.

    Unlike a cross-reference list, every connection carries HOW it was established, how strongly, the linked verse in its
    original language, an English rendering, and the words the two verses actually share -- so a
    reader can judge the link rather than take it on trust.

    Connections are grouped by method and never merged into one score. quotation-greek and
    inner-biblical are textual facts, both sides being the same language. allusion-lemma is shared
    rare vocabulary with no shared phrasing. quotation-hebrew is a 19th-century translator's
    judgement and must be verified in Greek. `leads` holds crowd-assembled cross-references, which
    are worth chasing and are not evidence.

    Where a link lands on an Old Testament verse the Dead Sea Scrolls attest, any scroll reading
    the Masoretic lacks is attached, with how much of that verse survives.

    Matthew 21:5 is a good demonstration: it returns the Isaiah 62:11 quotation, the Zechariah 9:9
    echo, and a scroll variant -- which together show it to be a conflation of two passages.
    """
    conn = query.connect()
    try:
        return query.lookup_trace(conn, book, chapter, verse, translation)
    finally:
        conn.close()


@mcp.tool()
def bible_section(book: str, chapter: int, verse: int, verse_end: int | None = None,
                  from_scheme: str = "english") -> dict:
    """Where a passage sits in its book, and which passages tell the same story.

    Returns the BSB section headings whose span covers the range (every level: the psalter's five
    books, a section, a sub-section, an acrostic letter), the passages the BSB's translators mark
    as parallel to those sections, and `parallel_to` -- sections elsewhere that name this range as
    their parallel. Matthew 6:9 sits in "The Lord's Prayer" (6:5-15), parallel Luke 11:1-4.

    Run it before writing on any gospel passage, anything in Samuel-Kings-Chronicles, or a psalm
    with a historical title: a parallel account the study never mentions is the omission a reader
    most often catches. The headings and parallels are editorial, the translators' reading -- a
    map and a completeness check, never evidence and never to be quoted as Scripture.
    """
    conn = query.connect()
    try:
        return query.lookup_section(conn, book, chapter, verse, verse_end, from_scheme)
    finally:
        conn.close()


@mcp.tool()
def bible_names(name: str | None = None, book: str | None = None, chapter: int | None = None,
                verse: int | None = None, verse_end: int | None = None) -> dict:
    """Which individual a name means: every person and place by name, or everyone in a passage.

    From STEP's TIPNR (CC BY 4.0), one entry per INDIVIDUAL, not per spelling: "Zechariah" returns
    29 people, each with parents, siblings, spouses, children, tribe, a one-line description and
    every verse naming them. Use it before a study writes a name -- which Zechariah, which Mary,
    which Herod -- and before it states a family link. A link with a suffix is looser than it
    looks: (a) ancestor rather than parent, (d) a people descended from them, (f) founder, (?)
    STEP's judgment where the text is ambiguous; say so in the study rather than state it flat.

    A place also gets its location from OpenBible.info (CC BY 4.0): the best-scoring modern site,
    a confidence score out of 1000, and the alternatives. A low score or a close runner-up means
    the site is disputed (Emmaus: six candidates, the best at 338), and a study should say that
    rather than name one site as fact.

    Pass `name` (exact, case-insensitive, ESV spelling), or book/chapter/verse for everyone the
    passage names.
    """
    conn = query.connect()
    try:
        return query.lookup_names(conn, name, book, chapter, verse, verse_end)
    finally:
        conn.close()


@mcp.tool()
def bible_lists(list_id: str | None = None, book: str | None = None, chapter: int | None = None,
                verse: int | None = None, verse_end: int | None = None,
                label: str | None = None) -> dict:
    """STEP Bible's curated reference lists, by passage or by list.

    Seven lists: `gospel-harmony` (174 events, each with every gospel's account), `ot-parallels`
    (Kings beside Chronicles and the like), `divine-names` (the names of God with their Hebrew,
    Strong's numbers and counts), `ot-quotations` (an NT verse and the OT text it quotes),
    `miracles`, `prophets` and `letter-structure` (each NT letter's salutation, thanksgiving, body
    opening and closing, greetings and benediction).

    Pass book/chapter/verse for every entry touching a passage -- Matthew 26:26 returns the Last
    Supper with Mark's, Luke's and John's accounts; Genesis 16:13 returns El Roi -- or `list_id`
    alone for the whole list in STEP's order, with `label` to filter it. The lists are one team's
    editorial reading: use them as a map and a completeness check, never as evidence. A range
    marked `uncertain` is one STEP gives with a '?'.
    """
    conn = query.connect()
    try:
        return query.lookup_lists(conn, list_id, book, chapter, verse, verse_end, label)
    finally:
        conn.close()


@mcp.tool()
def bible_align(book: str, chapter: int, verse: int, from_scheme: str = "english") -> dict:
    """One reference as each versification scheme numbers it, with the works using each scheme.

    Run this before comparing a Hebrew or Greek verse against an English one. (book, chapter,
    verse) is not a universal address: Hebrew and LXX Joel 3:1 is English Joel 2:28 (the verse
    Acts 2 quotes), Hebrew Malachi 3:19 is English Malachi 4:1, and the LXX renumbers nearly the
    whole psalter, so English Psalm 23 is LXX Psalm 22. A null reference for a scheme means that
    scheme has no counterpart for the verse at all. from_scheme is the scheme YOUR reference is
    in -- 'english' unless you are reading a number off a Hebrew or Septuagint text.
    """
    conn = query.connect()
    try:
        return query.lookup_alignment(conn, book, chapter, verse, from_scheme)
    finally:
        conn.close()


@mcp.tool()
def bible_works() -> list[dict]:
    """Every ingested source (translation, lexicon, morphology set) with its license_tier.
    Check this before quoting a source at length in anything meant to be public -- only
    'open' tier is unrestricted; see references/README.md for what the other tiers allow."""
    conn = query.connect()
    try:
        return query.list_works(conn)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# TWOT root map
# ---------------------------------------------------------------------------

@mcp.tool()
def twot_root(root: str) -> list[dict]:
    """TWOT (Theological Wordbook of the Old Testament) entries under one root number,
    e.g. '1a'. Returns Strong's id, BDB id, lemma, transliteration, and gloss -- these
    bare facts are open-ish; the copyrighted discussion prose is not in this repo at all."""
    return twot_lookup.lookup_root(root)


@mcp.tool()
def twot_strongs(strongs_id: str) -> list[dict]:
    """TWOT root(s) for a Strong's Hebrew number (e.g. 'H1', or bare '1'). Hebrew/Aramaic
    OT only -- there is no TWOT coverage for Greek (G-prefixed) numbers. A handful of
    Strong's numbers map to more than one TWOT root (sub-senses); this can return several."""
    return twot_lookup.lookup_strongs(strongs_id)


@mcp.tool()
def twot_lemma(lemma: str) -> list[dict]:
    """TWOT root(s) for an EXACT Hebrew lemma match, e.g. 'אָב'.

    Exact means exact, including vowel points: an unpointed or differently-pointed form returns
    nothing, which looks identical to the word having no TWOT entry. If you have a Strong's number
    -- from bible_word or bible_interlinear -- use twot_strongs instead; it normalises MACULA's
    prefixed and zero-padded spellings (b:H7225, H0430) and is much harder to miss with."""
    return twot_lookup.lookup_lemma(lemma)


@mcp.tool()
def edersheim_messianic(book: str, chapter: int, verse: int | None = None) -> dict:
    """Where the ancient synagogue read an Old Testament verse of the Messiah: Edersheim's
    Appendix IX (The Life and Times of Jesus the Messiah, 1883), 456 passages with the Targum,
    Talmud or Midrash that applies each one. English (Authorised Version) numbering.

    A finding list, never the witness: follow it to the source -- the Targums are in bible_verse
    (translation 'targum-onkelos', 'targum-jonathan', 'targum-writings', ...) -- and date the
    source by its compilation, which is nearly always after the New Testament. `mentioned_in`
    lists the paragraphs that cite the verse in passing. Public domain; read from the media volume.
    """
    return edersheim.lookup_edersheim(book, chapter, verse)


# ---------------------------------------------------------------------------
# study-notes.db -- commercial study-Bible commentary, quotation-only tier.
#
# Every tool here returns a structured {available: false, reason, remedy} dict rather than
# raising when the external volume is absent, so an agent is told what happened instead of
# inferring it. Do not add a tool that accepts free-form SQL: study_notes_query refuses
# unindexed queries precisely because a scan of this database took 60-100s and read as a hung
# volume back when it lived on the NAS over SMB (moved to local disk 2026-09-19; still refused,
# since an unindexed scan of a 116 MB file has no reason to be the default even when it's fast).
# See that module's docstring for the incident.
# ---------------------------------------------------------------------------

def _study_notes(fn, *args, **kwargs):
    """Run a study_notes_query lookup, turning both failure modes into data.

    SourceUnavailable -> the volume/db is absent (with a remedy).
    ValueError        -> the caller asked for something that would scan (with the index to use).
    """
    try:
        conn = study_notes_query.connect()
    except study_notes_query.SourceUnavailable as e:
        return e.as_dict()
    try:
        return fn(conn, *args, **kwargs)
    except ValueError as e:
        # Each ValueError names its own remedy; one shared hint about the index misdirected the
        # others (an unknown work_id, a non-OSIS book).
        return {"error": str(e)}
    finally:
        conn.close()


@mcp.tool()
def study_status() -> dict:
    """Whether study-notes.db is reachable, with a remedy if not.

    Call this before concluding a commercial source is unavailable. A slow or empty lookup is
    not evidence of an unmounted volume -- this is."""
    return study_notes_query.availability()


@mcp.tool()
def study_verse(book: str, chapter: int, verse: int, work_id: str | None = None,
                verse_end: int | None = None) -> object:
    """Verse text from the commercial translations: ESV, NIV, NKJV, CSB, NASB, LSB, NA28 Greek.

    **This is the only place these translations exist** -- bible-text.db has none of them, so a
    study quoting the ESV can only be verified here. Verify rather than recalling: a study once
    rendered John 6:34 as 'Lord, give us this bread' where the ESV reads 'Sir'. Omit work_id to
    compare every translation at once. Give verse_end for a range within the chapter. Verse text
    is never truncated."""
    return _study_notes(study_notes_query.lookup_verse, book, chapter, verse, work_id, verse_end)


@mcp.tool()
def study_esv_tags(book: str, chapter: int, verse: int, verse_end: int | None = None) -> object:
    """Which ESV word renders which Hebrew or Greek word: an ESV interlinear, verse by verse.

    From STEP's TTESV tags (Tyndale House, CC BY-NC) laid over the ESV 2016 text in
    study-notes.db. Genesis 16:13: "God" is H410 (El), "seeing" H7210 (ro'i), "looks" H7210 again
    -- so the ESV renders one word "seeing" and "looks", which a study arguing from the English
    should know. Each tag is the most significant English word for one original word; an original
    word with no English of its own, and English the ESV supplies, carry no tag. A verse whose
    tags run past its words reports `aligned: false` and shows no words rather than wrong ones.

    For checking what the ESV translates, never for quoting: the words are quotation-only.
    """
    return _study_notes(study_notes_query.lookup_esv_tags, book, chapter, verse, verse_end)


@mcp.tool()
def study_note(book: str, chapter: int, verse: int | None = None, work_id: str | None = None,
               note_type: str | None = None) -> object:
    """Study notes covering a verse (or a whole chapter, if verse is omitted).

    Notes are stored against verse spans, so a verse is often covered by several: the ESV covers
    John 6:10 with both its 6:1-15 note and its 6:10-11 note. An empty list is a real answer --
    the ESV has no note on John 6:34 though three other works do -- not a sign of unavailability.
    note_type is one of 'study_note', 'footnote', 'cross_reference'."""
    return _study_notes(study_notes_query.lookup_note, book, chapter, verse, work_id, note_type)


@mcp.tool()
def study_intro(book: str, work_id: str | None = None) -> object:
    """Book and section introductions -- authorship, date, audience, occasion, structure.

    The historical-context step in develop-bible-study Phase 2 is what these are for."""
    return _study_notes(study_notes_query.lookup_intro, book, work_id)


@mcp.tool()
def study_article(term: str | None = None, book: str | None = None,
                  chapter: int | None = None) -> object:
    """Topical articles, by title match and/or the passage they are attached to.

    Cultural-background material (feasts, customs, institutions) lives here rather than in the
    per-verse notes. Pass a term, a book, or both."""
    return _study_notes(study_notes_query.lookup_article, term, book, chapter)


@mcp.tool()
def study_works() -> object:
    """Every work in study-notes.db with its licence tier and required attribution.

    All are 'quotation-only': reproduce at most a sentence or two with attribution in a committed
    file. That limit governs what you may *publish*, not what you may look up -- verification is
    unrestricted."""
    return _study_notes(study_notes_query.list_works)


# ---------------------------------------------------------------------------
# Batched lookups.
# ---------------------------------------------------------------------------

@mcp.tool()
def research_batch_run(requests: list[dict], budget_seconds: float = 30.0) -> dict:
    """Run many reference lookups in ONE call, over shared connections, with a deadline.

    Prefer this over a sequence of individual tool calls whenever you need more than two or three
    lookups for the same passage -- it opens one connection per database instead of one per
    lookup, which on study-notes.db was a measured 9x saving over twelve lookups back when it was
    NAS-mounted over SMB (moved to local disk 2026-09-19); reuse still avoids real, if smaller,
    per-call connection overhead now.

    Each request is {"id": "...", "tool": "...", "args": {...}} where `tool` is any of the
    bible_*, study_* or twot_* lookups (call research_batch_tools for the list) and `args` are
    that tool's own arguments. Results come back keyed by your ids.

    Every request carries its own status -- ok | error | unavailable | timed_out | skipped -- and
    one failure never fails the batch. An `unavailable` result means that source could not be
    reached and says how to fix it; it is NOT licence to answer from memory. Identical requests
    are executed once and shared.
    """
    return research_batch.run_batch(requests, budget_seconds=budget_seconds)


@mcp.tool()
def research_batch_tools() -> dict:
    """Which lookups research_batch_run can dispatch, and which database each reads.

    Call this before assembling a batch if you are unsure a tool is dispatchable -- a name that is
    not in the registry comes back as a per-request error rather than being silently skipped, but
    checking first saves the round trip. The source tells you which requests share a connection,
    and which will report unavailable together if a database cannot be reached."""
    return research_batch.known_tools()


@mcp.tool()
def passage_brief(book: str, chapter: int, verse_start: int, verse_end: int | None = None,
                  translations: list[str] | None = None, study_works: list[str] | None = None,
                  include: list[str] | None = None, budget_seconds: float = 60.0) -> dict:
    """The standard exegesis evidence set for a passage, in one call, in exegesis order.

    **Start here when you begin work on a passage.** It assembles what would otherwise be a dozen
    separate calls: versification, book introduction, text in each requested translation,
    the BSB section the passage sits in with its parallel accounts (`structure` -- Luke 11:1-4 for
    Matthew 6:9-13), the ULT and BSB interlinears with morphology, TWOT roots for the Hebrew,
    cross-references with shared wording, Dead Sea Scroll divergence, the translators' footnotes
    naming which Greek editions read a variant (`translator_notes`), every person and place the
    passage names, disambiguated (`names`), study notes, and the studies on this site that already treat the
    chapter (`existing_studies`: role primary/cited/prose, and `overlaps_passage` when a study's
    own references cover these verses) -- link to or build on those rather than re-arguing them.

    `addressing` comes first and is always computed, because a reference is not a universal
    address and getting it wrong is silent: Hebrew Joel 3:1 is English Joel 2:28, LXX Psalm 22 is
    English Psalm 23. When the schemes disagree the brief says so explicitly.

    translations accepts open-tier codes (WEB, BSB, MSB, BLB, ASV, KJV, YLT) and commercial ones
    (ESV, NIV, NKJV, CSB, NASB, LSB, NA28) interchangeably -- each is routed to the database that
    actually holds it. include narrows the sections: addressing, historical, structure, text,
    words, crossrefs, variants, names, notes, translation_notes, studies.

    Per-verse detail is capped at 12 verses and says when it truncated; text covers the whole
    range. An empty section where `diagnostics.unavailable_sources` names a source is a gap in the
    brief, never evidence about the text -- do not fill it from memory.
    """
    return passage_brief_lib.passage_brief(
        book, chapter, verse_start, verse_end,
        translations=translations, study_works=study_works, include=include,
        budget_seconds=budget_seconds,
    )


@mcp.tool()
def evidence_draft(requests: list[dict], budget_seconds: float = 30.0) -> dict:
    """Run lookups and return them as `evidence:` entries to paste into a study's state file.

    Use this when you have just verified something a study will rest on. Each entry records the
    tool call and a conservative expectation drawn from the real answer, so the fact can be
    re-checked later instead of trusted because it was checked once -- which is where every
    Critical finding in this repo has come from. Tighten the `what` and the expectation before
    committing; the draft is a starting point, not a verdict.

    `requests` takes the same shape as research_batch_run: {"id", "tool", "args"}.
    """
    return evidence_lib.draft_entries(requests, budget_seconds=budget_seconds)


@mcp.tool()
def evidence_check(entries: list[dict], budget_seconds: float = 60.0) -> dict:
    """Replay `evidence:` entries and report which still hold.

    Statuses: ok, FAIL (the recorded expectation no longer matches), unverified (the source could
    not be reached, so the evidence could not be tested -- NOT the same as being wrong), malformed.
    Replays the whole set in one batch. For a study's committed block, prefer the CLI:
    `uv run python verify_claims.py <slug> --evidence`.
    """
    records = evidence_lib.check_entries(entries, budget_seconds=budget_seconds)
    return {"records": records, "summary": evidence_lib.summarise(records)}


@mcp.tool()
def source_profile(work_id: str | None = None, kind: str | None = None) -> dict:
    """What a source IS, what it is FOR, and what it cannot settle.

    The licence tools (bible_works, study_works) answer "may I quote this?". This answers the
    different question "should I be using this here, and what does it not tell me?"

    Give `work_id` for one source's profile -- e.g. scrollmapper-YLT returns that Fee & Stuart
    name Young's Literal as formal equivalence taken too far and that it is never a quotation
    source. Give `kind` to list what is available of one sort: witness, translation, index,
    lexicon, annotation, commentary, grammar. Give neither for the whole catalog.

    `kind` is a list because some sources are two things at once -- the Septuagint is a Greek
    translation AND our earliest witness to a Hebrew text older than the Masoretic. There is
    deliberately no primary/secondary/tertiary field: that is a property of the question, not of
    the source (1 Enoch is primary for Second Temple Judaism, contextual for reading Jude), so a
    fixed field would answer confidently and wrongly.

    Read `limits` before resting an argument on any source.
    """
    if work_id:
        profile = source_catalog.profile_for(work_id)
        if not profile:
            return {"work_id": work_id, "profile": None,
                    "note": "no profile covers this work_id; check the spelling against "
                            "bible_works or study_works"}
        return {"work_id": work_id} | profile
    if kind:
        known = source_catalog.vocabulary()["kinds"]
        if kind not in known:
            return {"error": f"unknown kind {kind!r}", "known_kinds": known}
        return {"kind": kind, "profiles": source_catalog.profiles_by_kind(kind)}
    return {"vocabulary": source_catalog.vocabulary(), "profiles": source_catalog.profiles()}


@mcp.tool()
def read_structure(study_path: str | None = None, verify_against: str | None = None,
                   limit: int = 20) -> dict:
    """Structure measurements for the read-bible-study skill. Three modes, by argument.

    **study_path alone** -- the outline: every heading with its prose word count and a verdict of
    ok / long (over the 400-word target) / wall (over 600, where validator Check 21 fires), plus
    median and longest. Use this in the skill's Phase 2 instead of running the whole validator:
    it reports against the 250-400 word target, which Check 21's tail-only warning never shows.

    **study_path + verify_against (a git ref)** -- Phase 4, the check the whole pass rests on.
    Compares the set of prose lines against that ref and answers whether any sentence changed.
    A removal is ALWAYS a defect: this pass has no operation that deletes a sentence. The only
    permitted addition is the one-line summary. Frontmatter is excluded, so a provenance refresh
    never registers as a change.

    **No study_path** -- corpus mode: published studies ranked by their worst unbroken prose run,
    live pages before drafts. Nothing else owns these; develop-bible-study only touches new
    content and review-bible-study would charge a full audit to split a heading.

    Word counting matches Check 21 exactly -- tables, lists, block quotes and fenced code excluded,
    so a section already broken by sub-headings never counts as a wall.
    """
    if study_path is None:
        return study_structure.survey(limit=limit)
    try:
        result = {"outline": study_structure.outline(study_path)}
        if verify_against:
            result["prose_identity"] = study_structure.prose_identity(study_path, verify_against)
        return result
    except FileNotFoundError as e:
        return {"error": str(e)}


if __name__ == "__main__":
    mcp.run()
