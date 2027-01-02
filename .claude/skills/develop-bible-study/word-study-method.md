# Word study method

An operationalized version of the diachronic → synchronic → conclusion method for original-language word studies, adapted from Gerald L. Stevens' seminary word-study handout ("Word Study Guide — New Testament"). The handout is course material, not public domain — it is **not committed to this repo**; the source PDF stays on the personal media volume it was extracted from, alongside the Fee extraction (see [references/README.md](../../../references/README.md#secondarycommentary-sources-local-only-not-committed)). What follows is a synthesis of the method in our own words, not a reproduction of the handout's text.

Phase 4 of [SKILL.md](SKILL.md) links here. Use the full method below for words that are load-bearing or ambiguous in context (Paul's "righteousness" in Rom. 1:17, "flesh" in Rom. 8, etc.) — not for every noun that happens to have a Strong's number. For a routine term, the lighter treatment already in Phase 4 (Strong's number, gloss, pronunciation) is sufficient; reaching for the full apparatus below on a word whose meaning isn't actually in question is padding, not rigor.

**Start from `bible_word_study`**, with `word` set to the term. (`bible_dictionary` gives the word's entry in
this site's own dictionary with no verse needed: its meaning and why, close words, opposites, and what is still open. `bible_words_by_meaning` finds the words for an idea, each one a lead to check.) One call gives Step 1 its Septuagint link
and Step 2 its uses by writer, each marked with the sense the UBS dictionary gives it, so the same
question gets the same evidence every time. The judgment is still yours: test the sense listed for the
passage against the context, and where two are listed, say why you took one or kept both.

## Step 1 — Diachronic: how the word arrived here

`bible_word_study` with a `word` gives the classical stage as `classical_background` (Liddell-Scott-Jones,
with dated citations). It is a range to test against the passage, never the sense to read into it.

Trace the word's usage *through time*, in order: Classical Greek, then the Septuagint (LXX — the Greek OT Paul and the early church actually read), then other Hellenistic Jewish literature (apocrypha, pseudepigrapha, rabbinic sources, Qumran/Dead Sea Scrolls), then — for Greek terms specifically — the documentary papyri (private letters, receipts, contracts; Moulton & Milligan's *Vocabulary of the Greek Testament*, see [references/README.md](../../../references/README.md#word-study--original-language-tools)). The papyri matter because they're *not* literary or theological writing — they show how a word was used in ordinary first-century speech, which is a check against reading a NT term as more technical or "special" than it actually was outside a theological text. The goal throughout is a *range* of attested meanings, not a single "root meaning."

**Root fallacy guardrail:** a word's ancient or etymological root is not its present-tense meaning. If a conclusion leans on "the root word literally means X" as though that settles usage in the passage at hand, that's the error this step exists to catch — flag it and go back to usage evidence instead.

**Frequency is the cheapest root-fallacy tell there is: run the concordance before writing the
sentence.** The failure does not announce itself as etymology — it reads as an observation about
usage. A draft here said <span dir="rtl">עָלָה</span> is "the verb used of raising from death"
because it stands in a resurrection passage; it occurs **889 times** and means "go up". A word
common enough to turn up anywhere proves nothing by turning up here, so the check is one query, and
the answer is a number: if it is large, the word is carrying no weight and the sentence has to go.

**And a surprisingly *small* count is more often the query than the corpus.** `concordance δεῖ
--book John` returns one row for the whole gospel, because MACULA files most occurrences under δέω.
Count by number (G1163) or with `bible_word_study`, which both follow the dictionary word.
`query.py` now warns when the bare string appears in far more verses than the lemma returns rows,
but the warning has a threshold and silence is not a clearance. Read the number against the passage
you just read: an implausible count is a bug report about the query. See **Query traps** in
[references/README.md](../../../references/README.md) for the rest of that list.

**A count you publish should be a count you can re-run.** When a study rests weight on one — "nine
times", "only in Matthew" — record the SQL and the expected number in a `claims:` block on the
study's state file, and `references/build/verify_claims.py` re-checks it against the corpus
afterwards. A published count that was right when written and silently drifts is indistinguishable
from one that was never checked.

**Lexicon-bias guardrail:** a lexicon entry is itself a piece of scholarship, not a neutral fact — a lexicon writer's own theological or interpretive leanings shape which sense gets listed first, or at all. Don't settle a load-bearing gloss on a single lexicon; cross-check it against at least one other (Louw-Nida/SDBH's domain-based grouping and TWOT are usually enough) and note if they disagree rather than quietly picking the one that supports the reading already in mind.

**Read the translators' footnotes on the passage before concluding anything.** `study-notes.db`'s
`notes` table with `note_type='footnote'` (~22,000 entries; see
[references/README.md](../../../references/README.md)) is the translation committees' own record of
where they judged a word ambiguous — "Or X", "Lit Y", "Some mss omit Z". It is the cheapest check
available and it runs in the opposite direction from the rest of this method: instead of you deciding
a word deserves study, the footnote tells you the people who translated it professionally already
found it hard. Two of this site's own word studies reconstructed a fork from lexicon and parallel
versions that a footnote at the same verse stated outright. Treat a footnoted alternative as a live
reading to weigh, not a curiosity — and if your conclusion contradicts it, say so and give the reason.

**Synonym check, where relevant:** the method above studies one word in isolation. Where the exegetical point actually turns on *why this word and not a close alternative* — the kind of finding this site's own *kophinos*/*spyris* basket-word distinction in the Bread of Life study is an example of — the right tool is a synonym comparison, not a deeper single-word study: Trench's *Synonyms of the New Testament* (Greek) or Girdlestone's *Synonyms of the Old Testament* (Hebrew), both public domain, both cited in [references/README.md](../../../references/README.md#word-study--original-language-tools).

## Step 2 — Synchronic: how the word was actually used

This carries the most weight in the study, and itself narrows in three passes:

**2A. Across the New Testament.** Concord the word — by its Greek/Hebrew lexical number, not the English gloss, since translators vary the English word used for the same original term (and occasionally supply an English word with no corresponding original-language term at all). Group occurrences by author/corpus rather than treating the NT as one undifferentiated pool:

1. Matthew
2. Mark
3. Lukan (Luke, Acts)
4. Johannine (John, 1–3 John, Revelation)
5. Pauline (Romans–2 Timothy)
6. Hebrews
7. James
8. Petrine (1–2 Peter)
9. Jude

Sort occurrences into meaning-subcategories as they emerge (don't force every instance into a category decided in advance — an occurrence that doesn't fit is itself a finding). Cross-check the concordance work against a semantic-domain lexicon — Louw & Nida for Greek, SDBH (Semantic Dictionary of Biblical Hebrew) for Hebrew — which groups words by usage relationship rather than lexical root and often surfaces a contextual nuance a straight concordance search misses. Both are now available as local data, not just print: `references/open-data/macula-greek/SBLGNT/tsv/macula-greek-SBLGNT.tsv` and `references/open-data/macula-hebrew/WLC/tsv/macula-hebrew.tsv` carry a per-word `domain`/`ln` (Greek) or SDBH (Hebrew) column alongside lemma, Strong's number, morphology, and gloss — see [references/README.md](../../../references/README.md#word-study--original-language-tools). To group Hebrew occurrences by paragraph, `bible_section` gives the paragraph the Masoretic text itself marks around a verse.

**Citation discipline when several words are concorded in one study.** Concording by lexical number
(above) protects the *query*. This protects the *write-up*, which is a separate failure point: when
several concordance outputs get compressed into prose, a reference can migrate from one word's list
into another's. The rule is mechanical, so use it as a check rather than as a caution — **every
reference cited for a word must appear in that word's own concordance output. If it is not in the
output, it does not go in the sentence.**

The trap that makes this hard to see is a *parallel account where only one member carries the word*.
Kings//Chronicles and the Gospel synoptics are full of these. A published study on this site cited
2 Kings 21:6 alongside 2 Chronicles 33:6 as occurrences of *kāšap* — the two genuinely are parallel
accounts of Manasseh, but only Chronicles uses that verb; Kings uses four different terms. The
citation was true about the king and false about the word, which is exactly why re-reading did not
catch it. Where two accounts describe one event, confirm the word separately for each.

**2B. Across this author's other writings.** Narrow to the passage's own author (or corpus, if the author wrote more than one book). Note where this author's usage tracks the wider NT pattern from 2A and where it doesn't — an author-specific nuance here is often exegetically significant.

**2C. In this passage.** Heaviest weight of all three passes. Grammar, syntax, sentence flow, genre, and where this sits in the author's argument up to this point govern which sense from the established range is actually in play here.

## Step 3 — Conclusion

- State the established range of meaning for the word.
- Note continuity/discontinuity between that range and this specific occurrence — is this a standard use, or is the author doing something distinctive with it?
- Choose the option that best fits this context, and say why the alternatives were set aside. Don't just list the options and stop short of a call — Phase 4 exists to feed a reading, not a lexicon dump.

## Start from the right word, not the English one

A word study nearly always starts from an English word, which means it starts from a translator's
decision. `bible_interlinear <book> <chapter> <verse>` shows which original word each English word
in ULT renders, and `interlinear="bsb"` the same for the BSB, so Step 1 can begin from the lemma
actually behind the text rather than the one the English suggested. Two committees agreeing on which
word sits behind an English phrase is firmer ground than either alone. Where one English phrase maps to two originals — common with the Hebrew object
marker — that is a real many-to-many relation, not noise to filter.

Pair it with `bible_grammar` when the point turns on the *form* rather than the word: the lexicons
say what a lemma means, the grammar says what a gentilic, a construct chain or a cohortative is
doing. Both are unfoldingWord sources (CC BY-SA 4.0), wired in on 2026-09-05.

## Recording

Capture the term in the study-state file's `content_word_studies.terms` entry (see [study-state.template.yml](study-state.template.yml)). Beyond `word`, `language`, `transliteration`, `strongs_id`, and `gloss`, use the `range_of_meanings` and `notes` fields for what Steps 1–3 above turn up — enough that a later session (or a different agent) can see the reasoning, not just the final gloss.
