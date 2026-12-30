---
name: check-a-bible-study
description: Checks a Bible study, sermon, article, post or AI answer that already exists, treating every quotation, reference, word meaning and claim in it as unproven until it is looked up. Use when someone asks whether a teaching, sermon or study is right or biblical, or asks to review, fact-check or verify one, including one you wrote. To write a new study use study-a-passage.
---

# Check a Bible study

Treat every claim as unproven until you have looked it up. **Change nothing while you check.** List
everything you find, then let the person decide what to fix.

The tools named here are The Way's connector. If they are missing or fail, say so, and report what
could not be checked.

## 1. The quotations

- `check_quotations` on all of them, with the translation each one names.
- For an ESV, NIV or other version not held here, say its wording is unconfirmed, and compare the
  sense with the BSB.
- For verses cited but not quoted, `read_passage`. Does the verse say what is claimed?

## 2. The verses in their setting

`read_passage` for the paragraph around each verse the argument leans on. Is the writer of Scripture
talking about the same thing? A true quotation can still be used for something its author did not say.

## 3. The words

- Look up every Hebrew or Greek word it leans on with `word_study`, and compare the meaning, the
  number and any count.
- Flag "literally means" and "the root means" where they are used to settle the sense.
- `beneath_the_english` shows whether the word is in that verse at all.

## 4. The writer's own claims

These have no footnote, and they carry most of the argument. List them apart from the prose, then test
each one:

- **Matches** ("this answers to that"): is the relation true, as well as each half?
- **Order** ("first… then"): put the two lists side by side.
- **Counts** ("seven times", "the only place"): count again.
- **Dates and sums**: work them out again. `timeline` and `convert_year` help.
- **"Only", "never", "always", "every"**: look for one exception.

## 5. The way it reads the passage

Mark each as done, partly done or missing: the kind of writing; who wrote it, to whom and why; what
comes before and after; the original words where they matter; what belonged to that time and what
holds now; whether the principle is taught elsewhere in Scripture.

Then ask whether it says what is disputed. A reading that careful Christians dispute should be marked
as one. Disagreeing with this site's studies is no error by itself: go to the text and weigh the
reasons.

## 6. Report

Most serious first. For each: what it says, what the text says, where to look, and what would fix it.

- **Serious**: the wrong words of Scripture, a verse that does not say what is claimed, a false claim
  the argument rests on, or a denial of the gospel (`the_gospel`).
- **Moderate**: a setting left out that changes the sense, a wrong count, a disputed reading given as
  settled.
- **Minor**: slips that change nothing.

Say what is sound as well, and what you could not check. Your report is held to the same standard: look up
every verse you bring in, and run `check_quotations` on every one you quote before you give it.
