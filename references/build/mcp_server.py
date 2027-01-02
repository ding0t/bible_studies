"""MCP server exposing this repo's reference databases as tools for an agent session.

Every lookup below is one line: it hands its arguments to lookup.py, the same door the batch, the
recorded evidence and the command line use, so no front end can answer differently from another.
No query, argument check or error wording lives in this file.

To add a lookup: write its function in the library module that owns the data (query.py,
study_notes_query.py, twot_lookup.py ...), add it to lookup.REGISTRY, then add a wrapper here with
the same parameters. A test compares the two signatures.

An unreachable source answers {available: false, reason, remedy} instead of raising: an agent told a
source is unmounted behaves correctly, and one that waits on a slow query invents a reason. A request
that cannot be read is a tool error that says what the tool takes.

Run directly for a quick check: `uv run python mcp_server.py` (stdio transport).
Registered with Claude Code via ../../.mcp.json.
"""
import pathlib
import tomllib

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import TextContent, ToolAnnotations

import evidence as evidence_lib
import lookup
import passage_brief as passage_brief_lib
import query
import research_batch

# Longer answers are pushed out of the conversation into a file: in the logs of December 2026
# nothing over 49,000 characters was shown.
MAX_CHARS = 45_000


def _version() -> str:
    """This server's own version, from references/build/pyproject.toml.

    Without it FastMCP reports the `mcp` SDK's version in serverInfo -- so a client asking what
    version of bible-references it is talking to was told "1.28.1", a number that moves when the
    SDK is upgraded and never moves when a tool is added or its behaviour changes. Reading the
    project version keeps one source of truth and makes the answer mean something.
    """
    with open(pathlib.Path(__file__).resolve().parent / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


class Server(FastMCP):
    """FastMCP, with arguments read by lookup.prepare and answers written as compact JSON."""

    def add_tool(self, fn, *args, **kwargs):
        # Structured output would send every answer twice and publish a schema for each.
        kwargs["structured_output"] = False
        kwargs["annotations"] = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
        super().add_tool(fn, *args, **kwargs)

    async def call_tool(self, name, arguments):
        tool = self._tool_manager.get_tool(name)
        if tool is None:
            raise ToolError(f"unknown tool {name!r}")
        try:
            arguments = lookup.prepare(name, arguments or {}, tool.fn)
        except ValueError as e:
            raise ToolError(str(e)) from None
        value = await self._tool_manager.call_tool(name, arguments, context=self.get_context())
        return [TextContent(type="text", text=lookup.dumps(value))]


def _lookup(tool: str, args: dict):
    record = lookup.call(tool, args)
    if record["status"] in ("error", "timed_out"):
        raise ToolError(record["error"])
    if record["status"] == "unavailable":
        return {k: record[k] for k in ("available", "reason", "remedy")}
    records = {tool: record}
    lookup.fit(records, MAX_CHARS)
    extras = {k: records[tool][k] for k in ("note", "shortened") if k in records[tool]}
    return {"result": records[tool]["result"], **extras} if extras else records[tool]["result"]


def _open_edition() -> str:
    """Said at the start, because a passage's missing scroll readings look like a passage without any."""
    try:
        conn = query.connect()
    except FileNotFoundError:
        return ""
    try:
        note = query.edition_note(conn)
    finally:
        conn.close()
    return f"\n\nTHIS COPY: {note}" if note else ""


mcp = Server(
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
        "3. A Hebrew or Greek word on its own, or the words for an English one -> bible_dictionary; "
        "the words for an idea in your own words -> bible_words_by_meaning; "
        "what it means in a verse -> bible_word_study. Any other fact -> the individual tool. Which individual a name means, and their "
        "family -> bible_names. Where a passage sits and what tells the same story -> "
        "bible_section.\n"
        "4. How often a word occurs -> bible_concordance with count_only=True, one count per "
        "source. Never add sources together: two of them tag the same Hebrew text.\n"
        "5. How often, or where, a wording occurs in a translation -> bible_search (BSB, WEB, KJV "
        "and the other open texts) or study_search (ESV, NIV and the other commercial ones, and "
        "their notes). Do not write SQL for this.\n"
        "6. What this site's own studies already say on a topic, passage or word -> library_search; "
        "one of them at a glance -> library_study. The study_ tools are the study Bibles.\n"
        "7. How the early church read a verse -> fathers_on_passage; a word or phrase in their "
        "writings -> fathers_search; one of them by its citation -> fathers_read. They hold the "
        "writers to about AD 200, and Eusebius.\n"
        "\n"
        "ONE WAY TO ASK: every passage tool takes book, chapter and verse, or reference='Rom "
        "8:28-30' in their place. A book is any name or code (Matthew, Matt, MAT, 1 Corinthians, "
        "1Cor). `translation` and `work_id` mean the same, and ESV, NIV or NASB name their works. An "
        "answer too long to show is shortened and says so in `shortened`.\n"
        "\n"
        "THINGS THAT FAIL SILENTLY:\n"
        "- The ESV, NIV, NKJV and CSB exist ONLY in study-notes.db. Use study_verse, and verify a "
        "quotation against it rather than from memory.\n"
        "- A reference is not a universal address. Hebrew Joel 3:1 is English Joel 2:28; LXX "
        "Psalm 22 is English Psalm 23; the Douay-Rheims is an English text with Latin numbers. "
        "Reading one text under another's reference raises no error. passage_brief reports "
        "this for you; otherwise bible_align gives a verse's number everywhere and bible_parallel "
        "reads it in another work.\n"
        "- An empty answer carries a `note` or `warning`. A mistyped book, translation or verse is "
        "an error, so an empty answer means nothing is recorded there; the Septuagint spans "
        "ebible-grcbrent and swete-lxx, and the warning names the work that has the book.\n"
        "- A name is not a person: there are 29 Zechariahs. bible_names returns individuals, not "
        "spellings.\n"
        "- A father is an early reader of Scripture, not Scripture. Give his date, and say where the "
        "answer's `authorship` says a work is anonymous, disputed or only quoted by others.\n"
        "- The BSB's section headings and parallel-passage lines are its translators' editorial "
        "work. Use them as a map and a completeness check, never quote them as Scripture.\n"
        "- An unreachable source is not an answer. If a tool reports available:false, say so and "
        "stop; never substitute recalled verse text. study_status says whether study-notes.db is "
        "reachable and how to fix it if not.\n"
        "\n"
        "QUOTING: answers do not repeat the licence. Everything from a study_* tool, and TWOT, is "
        "quotation-only: a sentence or two with attribution in a committed file, though unrestricted "
        "for lookup and verification (Bible text has the publisher's own larger allowance, in "
        "references/README.md). The Dead Sea Scrolls (dss_*) are CC BY-NC: briefly, with "
        "attribution. bible_works and study_works give every work's licence and attribution; check "
        "before quoting at length. The default translation is the site's reading translation, the "
        "BSB (public domain, set in references/sources.toml); the WEB is also public domain. BLB, "
        "YLT and the interlinears are for checking, not quoting."
        + _open_edition()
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
def bible_word(strongs: str | None = None, lemma: str | None = None, book: str | None = None,
               work_id: str | None = None) -> list[dict]:
    """Every occurrence of a Strong's number (e.g. 'G680', 'H1') or exact lemma, with each one's
    form, lemma, gloss and semantic domain. Give strongs or lemma (or both), and name a book or
    work_id: a common word unrestricted runs to thousands of rows. For references alone use
    bible_concordance, and for a frequency its count_only."""
    return _lookup("bible_word", locals())


@mcp.tool()
def bible_concordance(strongs: str, book: str | None = None, work_id: str | None = None,
                       count_only: bool = False) -> list[dict]:
    """Every occurrence of one Strong's number, for tracing how a word is used across the
    whole corpus (or one book/source). This is the word-study 'concordance' step.

    Set count_only=True for a bare frequency claim ("basileia occurs N times in the NT"). It gives
    one count per source, never a total: the Septuagint and the New Testament are different claims,
    and two sources tag the same Hebrew text. Name a work_id (macula-greek-sblgnt,
    macula-hebrew-wlc, lxx-lemmas) when the claim is about one."""
    return _lookup("bible_concordance", locals())


@mcp.tool()
def bible_word_study(book: str, chapter: int, verse: int, verse_end: int | None = None,
                     word: str | None = None, limit: int = 60) -> dict:
    """The word study behind a verse or short passage. Start here for what a word means.

    Without `word`: every noun, verb, adjective and adverb there, with its dictionary word, what the BSB
    and ULT have for it, the sense the UBS dictionary lists the verse under, how often each writer uses
    it, and its link through the Septuagint (the Greek chosen for a Hebrew word and that word's New
    Testament uses, or the Hebrew behind a Greek one).

    With `word` (Greek, Hebrew, a Strong's number, or the English word printed there): also every sense,
    two dictionary articles, everything the BSB has for it, the other words in the same field of meaning,
    every use with its sense marked [a], [b], and for a Greek word `classical_background`, how Greek
    writers used it from Homer on (Liddell-Scott-Jones).

    Every source here is openly licensed. The sense is the dictionary editors' judgment, to weigh against
    the context; a verse under two senses is one they found open. `counted_apart_from` names words a
    count by lemma would have mixed in."""
    return _lookup("bible_word_study", locals())


@mcp.tool()
def bible_dictionary(word: str, limit: int = 30) -> dict:
    """A word's whole entry in this site's own dictionary, with no verse needed.

    Gives its meaning and the reason for it, its senses, its verses under the English the BSB has in each, its
    root and relations, the Greek or Hebrew that answers to it in the Septuagint, where the New Testament quotes it,
    close words, opposites, and what is still open. Where unlike words share a Strong's number (H8577 is both
    jackal and sea monster) each is given apart.

    `word` is a Strong's number (H8577, or H8577a for one of them), Hebrew or Greek, how it sounds (chesed), or its
    English (widow). Several words found are listed in brief: ask again with the number. `limit` is the verses
    shown under each English. For what the word means in one verse, go on to bible_word_study."""
    return _lookup("bible_dictionary", locals())


@mcp.tool()
def bible_words_by_meaning(meaning: str, language: str | None = None, limit: int = 10) -> dict:
    """Hebrew and Greek words for a meaning said in your own words, such as "someone who has lost their husband",
    the nearest first. For one plain English word, bible_dictionary is surer.

    `language` is Hebrew or Greek, for one of them. A language model on this machine (LM Studio) judges the nearness, so
    each word is a lead: open it with bible_dictionary before relying on it. On 40 test phrases a right word was
    among the first ten for 33."""
    return _lookup("bible_words_by_meaning", locals())


@mcp.tool()
def bible_search(phrase: str, translation: str | None = None, book: str | None = None,
                 limit: int = 50) -> dict:
    """Every verse of one open translation containing an exact wording, with totals by book.

    Use it for any claim about wording ("'on that day' occurs N times in Zechariah") and to find a
    verse from a remembered phrase. Defaults to the BSB; translation takes WEB, KJV, ASV, sblgnt,
    morphhb-wlc, ebible-grcbrent (Septuagint) and the rest of bible_works. Whole words only; case,
    punctuation, accents and vowel points are ignored; a trailing * matches a word's beginning
    ("reign*"). Greek and Hebrew may be typed with or without accents and points; a Hebrew word is
    matched with its prefixes, so ליהוה is not יהוה. The count belongs to that text: for a word,
    use bible_concordance.
    For the ESV, NIV and other commercial translations use study_search."""
    return _lookup("bible_search", locals())


@mcp.tool()
def bible_domain(code: str) -> list[dict]:
    """Every word sharing a Louw-Nida (Greek, e.g. '23.136') or SDBH (Hebrew) semantic
    domain code -- for the semantic-domain cross-check in a word study."""
    return _lookup("bible_domain", locals())


@mcp.tool()
def bible_verse(book: str, chapter: int, verse: int, translation: str | None = None) -> dict[str, object]:
    """Translation text, word-by-word morphology, and any translator/study notes for one
    verse. translation defaults to the site's reading translation (the BSB); give a code like 'KJV', 'ASV', or 'ebible-heb'.
    For a range of verses, use bible_passage instead (cheaper -- no morphology noise)."""
    return _lookup("bible_verse", locals())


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
    return _lookup("bible_syntax", locals())


@mcp.tool()
def bible_passage(book: str, chapter: int, verse_start: int | None = None,
                   verse_end: int | None = None, end_chapter: int | None = None, translation: str | None = None,
                   include_notes: bool = False) -> dict[str, object]:
    """Translation text for a verse range (a pericope), in one call instead of one
    bible_verse call per verse. If the range crosses a chapter boundary, set end_chapter
    (verse_end is then read in end_chapter); otherwise verse_start/verse_end are both
    within `chapter`. Leave out both for the whole chapter. Text only unless include_notes=True."""
    return _lookup("bible_passage", locals())


@mcp.tool()
def bible_crossref(book: str, chapter: int, verse: int | None = None, verse_end: int | None = None,
                   end_chapter: int | None = None, min_votes: int = 0, limit: int = 20,
                   from_scheme: str = "english") -> dict:
    """Cross-references for a verse, a passage or a chapter (OpenBible.info), in both directions.

    `links_from` are the passages this one points to, `links_to` the verses that point here, each
    highest-voted first; `found` counts them all, so raise `limit` when it is larger. In a passage,
    `verses` says which of its verses a link belongs to.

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
    return _lookup("bible_crossref", locals())


@mcp.tool()
def bible_parallel(book: str, chapter: int, verse: int, target: str, source: str | None = None) -> dict:
    """The same verse in another work, at whatever number that work gives it.

    Use this rather than assuming a reference carries across. English Psalm 22:18 is Hebrew 22:19 and
    Greek 21:19; the Greek Jeremiah and the tabernacle chapters are in another order; the
    Douay-Rheims numbers as the Latin does. `source` is the work your reference came from (the
    BSB if you name none), `target` the one to read. A verse the target divides comes back whole, with its
    `parts`; one it lacks says so in `target` and `warning`. `evidence` is what the match rests on:
    'step+wording' is the surest, 'sequence' (only the run of the passage) the least.
    """
    return _lookup("bible_parallel", locals())


@mcp.tool()
def bible_links(book: str, chapter: int, verse: int, link_type: str | None = None,
                min_run: int = 0, from_scheme: str = "english") -> dict:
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
    return _lookup("bible_links", locals())


@mcp.tool()
def review_gaps(study_path: str, limit: int = 10) -> dict:
    """What links to a study's passages that the study never mentions.

    NOTE the name. This is about a STUDY FILE in docs/content/ -- a page you are reviewing. It has
    nothing to do with the `study_*` tools, which are about STUDY BIBLES (ESV, NIV, Cultural
    Backgrounds) in study-notes.db.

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
    return _lookup("review_gaps", locals())


@mcp.tool()
def bible_interlinear(book: str, chapter: int, verse: int, from_scheme: str = "english",
                      interlinear: str = "ult") -> dict:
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
    return _lookup("bible_interlinear", locals())


@mcp.tool()
def bible_alignment_diff(book: str, chapter: int, verse: int, verse_end: int | None = None,
                         from_scheme: str = "english") -> dict:
    """Where the ULT and the Berean Interlinear render the same Hebrew or Greek word differently.

    The two are independent committees working from different base texts. A word they render alike
    does not hang on one translator's choice; a word in `differences` is one to look at before
    resting an argument on an English term (Romans 3:25's ἱλαστήριον is "a propitiation" in the ULT
    and an "atoning sacrifice" in the BSB). `text_differs` lists original words only one base text
    has: a verse boundary that falls elsewhere, or Psalm 51's title, which the Berean numbers as
    verse 1. A difference is reported, never judged: whether it matters is the study's call.
    Function-word and nested-frame artefacts are skipped. Give `verse_end` for a range in one chapter.
    """
    return _lookup("bible_alignment_diff", locals())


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
    return _lookup("bible_grammar", locals())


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
    return _lookup("bible_translation_notes", locals())


@mcp.tool()
def bible_variants(book: str, chapter: int, verse: int | None = None,
                   from_scheme: str = "english") -> dict:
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
    return _lookup("bible_variants", locals())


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
    return _lookup("dss_text", locals())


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
    return _lookup("bible_trace", locals())


@mcp.tool()
def bible_section(book: str, chapter: int, verse: int, verse_end: int | None = None,
                  from_scheme: str = "english") -> dict:
    """Where a passage sits in its book, and which passages tell the same story.

    Returns the BSB section headings whose span covers the range (every level: the psalter's five
    books, a section, a sub-section, an acrostic letter), the passages the BSB's translators mark
    as parallel to those sections, and `parallel_to` -- sections elsewhere that name this range as
    their parallel. Matthew 6:9 sits in "The Lord's Prayer" (6:5-15), parallel Luke 11:1-4.

    For the Old Testament, `hebrew_paragraphs` and `hebrew_sections` are the scribes' own breaks in
    the Leningrad Codex (minor and major), a witness to where a passage begins and ends that is
    centuries older than chapters: Isaiah 52:13-53:12 is one paragraph. Manuscripts differ on some.

    Run it before writing on any gospel passage, anything in Samuel-Kings-Chronicles, or a psalm
    with a historical title: a parallel account the study never mentions is the omission a reader
    most often catches. The headings and parallels are editorial, the translators' reading -- a
    map and a completeness check, never evidence and never to be quoted as Scripture.
    """
    return _lookup("bible_section", locals())


@mcp.tool()
def library_search(term: str | None = None, book: str | None = None, chapter: int | None = None,
                   verse: int | None = None, verse_end: int | None = None, strongs: str | None = None,
                   limit: int = 10) -> dict:
    """The studies ALREADY WRITTEN for this site that cover a topic, a passage or an original word.

    Run it before researching or drafting: a study that exists should be linked and built on. Each
    study comes with its one-sentence point, its main passage, and the sections and sentences where
    it treats what was asked. `term` needs every word in one sentence, in any order, and matches
    words and not meanings, so try a second word (humility, lowly); a * ends a word that may run on
    (humbl*). `role` says whether a passage is the study's own (primary), cited or only mentioned.
    A `draft` must not be linked from a published page. The study_ tools are the study Bibles; these
    two library_ tools are the site's own studies."""
    return _lookup("library_search", locals())


@mcp.tool()
def library_study(study_path: str) -> dict:
    """One of the site's own studies at a glance, by path, file name or title: its point, key
    takeaways, outline, passages, the studies it links to and from, and the others on the same
    chapter. Use it to decide whether to link a study, build on it or read it in full."""
    return _lookup("library_study", locals())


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
    return _lookup("bible_names", locals())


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
    return _lookup("bible_lists", locals())


@mcp.tool()
def bible_align(book: str, chapter: int, verse: int, from_scheme: str = "english",
                translation: str | None = None) -> dict:
    """What a verse is numbered in English, Hebrew, Greek and Latin Bibles, and which works differ.

    Run this before comparing a verse across languages or editions. (book, chapter, verse) is not a
    universal address: Hebrew and Greek Joel 3:1 is English Joel 2:28 (the verse Acts 2 quotes), and
    English Psalm 23 is Psalm 22 in the Greek and Latin. Say where your number came from, either way:
    `translation` names the text ('DRC', 'WLC', 'KJV'), which is surest; `from_scheme` names a tradition
    ('english', 'masoretic', 'lxx' or 'latin').

    `reference` can hold several verses ("Num 25:19 + 26:1"). When it is null, `note` says why: no
    counterpart, a psalm's title, or an addition such as the Song of the Three (PrAzar). `title` is where
    that tradition numbers the psalm's title. `works_that_differ` lists the editions that depart from
    their own tradition here: the SBLGNT's 2 Corinthians 13:13 is English 13:14.
    """
    return _lookup("bible_align", locals())


@mcp.tool()
def bible_works() -> list[dict]:
    """Every ingested source (translation, lexicon, morphology set) with its license_tier.
    Check this before quoting a source at length in anything meant to be public -- only
    'open' tier is unrestricted; see references/README.md for what the other tiers allow."""
    return _lookup("bible_works", locals())


# ---------------------------------------------------------------------------
# TWOT root map
# ---------------------------------------------------------------------------

@mcp.tool()
def twot_root(root: str) -> list[dict]:
    """TWOT (Theological Wordbook of the Old Testament) entries under one root number,
    e.g. '1a'. Returns Strong's id, BDB id, lemma, transliteration and gloss, from the Open
    Scriptures Hebrew lexicon (CC BY 4.0). The gloss is mostly Brown-Driver-Briggs' and never
    TWOT's own wording, so never write "TWOT defines it as ..." from this."""
    return _lookup("twot_root", locals())


@mcp.tool()
def twot_strongs(strongs_id: str) -> list[dict]:
    """TWOT root(s) for a Strong's Hebrew number (e.g. 'H1', or bare '1'). Hebrew/Aramaic
    OT only -- there is no TWOT coverage for Greek (G-prefixed) numbers. A handful of
    Strong's numbers map to more than one TWOT root (sub-senses); this can return several.
    The gloss is never TWOT's own wording (see twot_root)."""
    return _lookup("twot_strongs", locals())


@mcp.tool()
def twot_lemma(lemma: str) -> list[dict]:
    """TWOT root(s) for an EXACT Hebrew lemma match, e.g. 'אָב'. The gloss is never TWOT's own
    wording (see twot_root).

    Exact means exact, including vowel points: an unpointed or differently-pointed form returns
    nothing, which looks identical to the word having no TWOT entry. If you have a Strong's number
    -- from bible_word or bible_interlinear -- use twot_strongs instead; it normalises MACULA's
    prefixed and zero-padded spellings (b:H7225, H0430) and is much harder to miss with."""
    return _lookup("twot_lemma", locals())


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
    return _lookup("edersheim_messianic", locals())


# ---------------------------------------------------------------------------
# study-notes.db -- commercial study-Bible commentary, quotation-only tier.
#
# Do not add a tool that accepts free-form SQL: study_notes_query refuses unindexed queries because
# a scan of this database once read as a hung volume. See that module's docstring for the incident.
# ---------------------------------------------------------------------------

@mcp.tool()
def fathers_search(term: str, writing: str | None = None, limit: int = 10) -> dict[str, object]:
    """Words in the early church writings: the Apostolic Fathers, Justin, Irenaeus and the others to
    about AD 200, and Eusebius. Finds the sections holding every word, those with the exact phrase first
    and then the earliest. It matches words, not meanings; baptis* finds baptism and baptised. Greek words
    search the Greek of the Apostolic Fathers. `writing` narrows it to an author or title."""
    return _lookup("fathers_search", locals())


@mcp.tool()
def fathers_read(citation: str, notes: bool = False) -> dict[str, object]:
    """An early church writing by its usual citation: 'Irenaeus, Against Heresies 3.3.4', '1 Clement 5',
    'Ignatius, Smyrnaeans 7', 'Hermas, Mandate 4.1', 'Eusebius, H.E. 3.39'. A title alone gives its contents.
    Gives the date, whether the authorship is in doubt, the Greek of the Apostolic Fathers, and the Bible
    verses the editors name; notes=True adds their footnotes (1885-1913). Copy quotations from here."""
    return _lookup("fathers_read", locals())


@mcp.tool()
def fathers_on_passage(book: str, chapter: int, verse: int | None = None, verse_end: int | None = None,
                       limit: int = 25) -> dict[str, object]:
    """Where the early church writings use a Bible passage, from the verses their editors' footnotes name.
    `how` is quoted, compared, or discussed (the editor's own remark, so check it with fathers_read). An
    empty answer means no note names the verse, not that no father used it: try fathers_search too."""
    return _lookup("fathers_on_passage", locals())


@mcp.tool()
def study_status() -> dict:
    """Whether study-notes.db is reachable, with a remedy if not.

    Call this before concluding a commercial source is unavailable. A slow or empty lookup is
    not evidence of an unmounted volume -- this is."""
    return _lookup("study_status", locals())


@mcp.tool()
def study_verse(book: str, chapter: int, verse: int, work_id: str | None = None,
                verse_end: int | None = None) -> object:
    """Verse text from the commercial translations: ESV, NIV, NKJV, CSB, NASB, LSB, NA28 Greek.

    **This is the only place these translations exist** -- bible-text.db has none of them, so a
    study quoting the ESV can only be verified here. Verify rather than recalling: a study once
    rendered John 6:34 as 'Lord, give us this bread' where the ESV reads 'Sir'. Omit work_id to
    compare every translation at once. Give verse_end for a range within the chapter. Verse text
    is never truncated."""
    return _lookup("study_verse", locals())


@mcp.tool()
def study_search(phrase: str, work_id: str | None = None, book: str | None = None,
                 where: str = "verses", limit: int = 50) -> dict:
    """Every verse of one commercial translation containing an exact wording, with totals by book.

    The ESV unless work_id names another (NIV, NKJV, CSB, NASB, LSB, NLT, NA28). where="notes"
    searches that study Bible's notes instead. Matching is as in bible_search: whole words, a
    trailing * for a word's beginning. It finds a wording; it does not say what a word means."""
    return _lookup("study_search", locals())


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
    return _lookup("study_esv_tags", locals())


@mcp.tool()
def study_note(book: str, chapter: int, verse: int | None = None, work_id: str | None = None,
               note_type: str | None = None, max_chars: int | None = 1500, limit: int = 50) -> object:
    """Study notes covering a verse (or a whole chapter, if verse is omitted).

    Notes are stored against verse spans, so a verse is often covered by several: the ESV covers
    John 6:10 with both its 6:1-15 note and its 6:10-11 note. An empty list is a real answer --
    the ESV has no note on John 6:34 though three other works do -- not a sign of unavailability.
    note_type is one of 'study_note', 'footnote', 'cross_reference'. A note longer than max_chars is
    cut and says so (`truncated`, `full_length`); raise max_chars to read it whole."""
    return _lookup("study_note", locals())


@mcp.tool()
def study_intro(book: str, work_id: str | None = None, max_chars: int | None = 1500) -> object:
    """Book and section introductions -- authorship, date, audience, occasion, structure.

    The historical-context step in develop-bible-study Phase 2 is what these are for."""
    return _lookup("study_intro", locals())


@mcp.tool()
def study_article(term: str | None = None, book: str | None = None,
                  chapter: int | None = None, max_chars: int | None = 1500,
                  limit: int = 50) -> object:
    """Topical articles, by title match and/or the passage they are attached to.

    Cultural-background material (feasts, customs, institutions) lives here rather than in the
    per-verse notes. Pass a term, a book, or both."""
    return _lookup("study_article", locals())


@mcp.tool()
def study_works() -> object:
    """Every work in study-notes.db with its licence tier and required attribution.

    All are 'quotation-only': reproduce at most a sentence or two with attribution in a committed
    file. That limit governs what you may *publish*, not what you may look up -- verification is
    unrestricted."""
    return _lookup("study_works", locals())


# ---------------------------------------------------------------------------
# Batched lookups.
# ---------------------------------------------------------------------------

@mcp.tool()
def research_batch_run(requests: list[dict], budget_seconds: float = 30.0) -> dict:
    """Run many reference lookups in ONE call, over shared connections, with a deadline.

    Prefer this to a sequence of single calls whenever you need more than two or three lookups for
    the same passage: it opens one connection per database for the whole batch.

    Each request is {"id": "...", "tool": "...", "args": {...}}, `args` being that tool's own
    arguments, listed below. Results come back keyed by your ids.

    Every request carries its own status -- ok | error | unavailable | timed_out | skipped -- and
    one failure never fails the batch. An `unavailable` result means that source could not be
    reached and says how to fix it; it is NOT licence to answer from memory. Identical requests
    are executed once and shared. If the whole is too long to show, the longest results are cut and
    say so in `shortened`; ask for those again alone, or narrower.
    """
    out = research_batch.run_batch(requests, budget_seconds=budget_seconds)
    if "results" in out:
        cut = lookup.fit(out["results"], MAX_CHARS)
        if cut:
            out["summary"]["shortened"] = cut
    return out


@mcp.tool()
def research_batch_tools() -> dict:
    """Every lookup research_batch_run can dispatch, with the arguments each takes (the optional
    ones in brackets)."""
    return research_batch.described_tools()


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
    return _lookup("source_profile", locals())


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
    return _lookup("read_structure", locals())


# A batch's inner arguments appear in no schema, so a caller had to guess them: 104 requests failed
# that way in December 2026. Written from the registry, so the list cannot fall behind.
mcp._tool_manager.get_tool("research_batch_run").description += (
    "\nLookups and their arguments (optional in brackets; reference='Rom 8:28-30' replaces "
    "book, chapter and verse):\n"
    + "\n".join(f"  {name}: {takes}" for name, takes in research_batch.described_tools().items()))


if __name__ == "__main__":
    mcp.run()
