// Checks an assistant's quotations before a reader sees them. A model quotes Scripture from memory
// fluently and slightly wrong, or right and under the wrong translation's name, and neither shows.
// Same rules as references/build/quotation_check.py: words are compared and punctuation is not, and
// words may be left out at an ellipsis or added in [brackets].

import { findRefs } from '../utils/scriptureRefs.js';
import { capitalised, refLabel, versesOf } from './data.js';
import { citation, fatherCited, HOW_TO_USE } from './fathers.js';

const MAX_QUOTATIONS = 20;
const MAX_WORDS = 600;
const MAX_WORDS_IN_CALL = 1500;
const MAX_VERSES = 60;
const VERSES_SHOWN = 8;
// Comparing words costs the product of the two lengths; past this only a match is looked for.
const MAX_COMPARED = 600_000;
// Fewer words than this turn up in many verses, so finding them elsewhere proves nothing.
const ENOUGH_TO_PLACE = 4;
const GAP = '\u0000';

export function words(text) {
  return (
    String(text ?? '')
      .replace(/<[^>]+>|[*_`]/g, '')
      .replace(/[’‘]/g, "'")
      .replace(/(\p{L})[-—–](?=\p{L})/gu, '$1 ')
      .match(/\p{L}+(?:'\p{L}+)*/gu) ?? []
  );
}

// The runs of words quoted, broken where the writer left words out or put their own in.
function fragments(quoted) {
  return (
    String(quoted ?? '')
      .replace(/\[(\p{L})\](?=\p{L})/gu, '$1')
      // a word altered to fit the sentence, perceiv[ed]
      .replace(/\p{L}+\[\p{L}+\]/gu, GAP)
      .replace(/\[[^\]]*\]|…|\.(?:\s?\.){2,}/g, GAP)
      .split(GAP)
      .map(words)
      .filter((run) => run.length)
  );
}

const joined = (list) => ` ${list.join(' ').toLowerCase()} `;

function inOrder(runs, source) {
  const text = joined(source);
  let at = 0;
  for (const run of runs) {
    const needle = joined(run);
    const found = text.indexOf(needle, at);
    if (found < 0) return false;
    at = found + needle.length - 1;
  }
  return true;
}

// The longest run of shared words, in order: how many there are, and where the two part.
function compare(runs, source) {
  const a = runs.flat();
  const [x, y] = [a, source].map((list) => list.map((w) => w.toLowerCase()));
  const length = Array.from({ length: x.length + 1 }, () => new Uint16Array(y.length + 1));
  for (let i = x.length - 1; i >= 0; i--)
    for (let j = y.length - 1; j >= 0; j--)
      length[i][j] =
        x[i] === y[j] ? length[i + 1][j + 1] + 1 : Math.max(length[i + 1][j], length[i][j + 1]);

  const breaks = new Set([0, a.length]);
  runs.reduce((n, run) => (breaks.add(n + run.length), n + run.length), 0);
  const differences = [];
  let [i, j, fromI, fromJ] = [0, 0, 0, 0];
  const close = () => {
    // Words of the verse before, after or at an ellipsis were left unquoted, which is allowed.
    if (i > fromI || (j > fromJ && !breaks.has(i)))
      differences.push({
        quoted: a.slice(fromI, i).join(' ') || '(nothing)',
        text_has: source.slice(fromJ, j).slice(0, 12).join(' ') || '(nothing)',
      });
  };
  while (i < x.length && j < y.length) {
    if (x[i] === y[j]) {
      close();
      [i, j] = [i + 1, j + 1];
      [fromI, fromJ] = [i, j];
    } else if (length[i + 1][j] >= length[i][j + 1]) i++;
    else j++;
  }
  i = x.length;
  j = Math.min(j, y.length);
  close();
  return { shared: length[0][0], differences: differences.slice(0, 6) };
}

// Kept for the request: a misquotation is looked for in three chapters of every translation, and
// Cloudflare's free plan allows a request 10 ms of computing.
const kept = new WeakMap();
function verseWords({ data }, code) {
  if (!kept.has(data)) kept.set(data, {});
  return (kept.get(data)[code] ??= words(data[code]));
}

const passageWords = (verses, code) => verses.flatMap((v) => verseWords(v, code));
const passageText = (verses, code) =>
  verses
    .slice(0, VERSES_SHOWN)
    .map((v) => v.data[code])
    .filter(Boolean)
    .join(' ') + (verses.length > VERSES_SHOWN ? ' …' : '');

async function placeNearby(data, ref, runs, codes) {
  if (runs.flat().length < ENOUGH_TO_PLACE) return null;
  for (const chapter of [ref.c1, ref.c1 - 1, ref.c1 + 1]) {
    const { verses } = await versesOf(data, { book: ref.book, c1: chapter, c2: chapter }, 200);
    const printed = codes.filter((code) => inOrder(runs, passageWords(verses, code)));
    for (const span of [1, 2, 3])
      for (const code of printed)
        for (let i = 0; i + span <= verses.length; i++)
          if (inOrder(runs, passageWords(verses.slice(i, i + span), code)))
            return {
              code,
              reference:
                refLabel(ref.book, chapter, verses[i].verse) +
                (span > 1 ? `-${verses[i + span - 1].verse}` : ''),
            };
  }
  return null;
}

function heldCode(translations, named) {
  const wanted = String(named).toLowerCase().replace(/^the /, '').trim();
  return Object.keys(translations).find(
    (code) => code === wanted || translations[code].name.toLowerCase() === wanted
  );
}

// The same check for an early church writing, held here in one English translation of each.
function checkFather({ writing, sections, chapters }, runs, answer) {
  const inSections = (list) => list.flatMap((s) => words(s.text));
  const held = { early_writing: writing.cite, date: writing.date, authorship: writing.authorship };
  const source = inSections(sections);
  if (inOrder(runs, source))
    return answer('match', { ...held, say: `Name the translation: ${writing.edition}.` });
  const size = runs.flat().length;
  const chapter = chapters.flatMap((c) => c.sections.map((s) => ({ ...s, chapter: c.n })));
  const place = size >= ENOUGH_TO_PLACE && chapter.find((s) => inOrder(runs, words(s.text)));
  if (place)
    return answer('another_verse', {
      ...held,
      say: `These words are at ${citation(writing, place.chapter, place.n)}.`,
      correct_reference: citation(writing, place.chapter, place.n),
    });
  const compared = size * source.length <= MAX_COMPARED ? compare(runs, source) : null;
  const close = compared && compared.shared * 2 >= size;
  return answer('wording_differs', {
    ...held,
    say: `${close ? '' : 'Few of these words are there. '}The translation held here is ${writing.edition}. Another translation words it differently, so quote this one, or tell the reader the wording is unchecked.`,
    differences: close ? compared.differences : undefined,
    correct_text: {
      translation: writing.edition,
      text: source.length > 400 ? undefined : sections.map((s) => s.text).join(' '),
      read_it_with:
        source.length > 400
          ? `read_father, citation "${citation(writing, sections[0].chapter, sections[0].n)}"`
          : undefined,
    },
  });
}

async function check(data, translations, { reference, text, translation }) {
  const label = (code) => code.toUpperCase();
  const answer = (result, rest) => ({ reference, translation, result, ...rest });
  // First, because "Ignatius, Ephesians 7.2" has a verse of Paul's inside it
  let father;
  try {
    father = await fatherCited(data, reference);
  } catch (e) {
    return answer('unreadable_reference', { say: e.message });
  }
  const refs = father ? [] : findRefs(capitalised(reference)).map((r) => r.ref);
  if (!father && !refs[0]?.book)
    return answer('unreadable_reference', {
      say: 'This is not a verse of the 66 books, or an early church writing, held here. Give the book, chapter and verse: "John 3:16", or the writing: "Irenaeus, Against Heresies 3.3.4".',
    });
  const runs = fragments(text);
  const size = runs.flat().length;
  if (!size) return answer('no_words', { say: 'There are no words to check.' });
  if (size > MAX_WORDS)
    return answer('too_long', { say: `Check at most ${MAX_WORDS} words at a time.` });
  if (father) return checkFather(father, runs, answer);

  const verses = [];
  for (const ref of refs) verses.push(...(await versesOf(data, ref, MAX_VERSES)).verses);
  if (!verses.length)
    return answer('no_such_verse', { say: 'No translation here has that verse.' });

  const all = Object.keys(translations);
  const has = (code) => verses.some((v) => v.data[code]);
  const matching = all.filter((code) => has(code) && inOrder(runs, passageWords(verses, code)));
  const asked = translation ? heldCode(translations, translation) : undefined;
  const toQuote = (code) => ({
    correct_text: { translation: label(code), text: passageText(verses, code) },
  });
  const nearest = () =>
    all
      .filter((code) => translations[code].quote && has(code))
      .map((code) => ({ code, ...compare(runs, passageWords(verses, code)) }))
      .sort((a, b) => b.shared - a.shared)[0];

  if (translation && !asked) {
    const best = nearest();
    return answer('translation_not_held', {
      say: `The ${translation} is not held here, so these words cannot be confirmed. Quote one of ours instead, or tell the reader the wording is unchecked.`,
      ...(matching.length && { the_words_do_match: matching.map(label) }),
      ...(best && toQuote(best.code)),
    });
  }
  if (asked && !has(asked))
    return answer('no_such_verse', {
      say: `The ${label(asked)} does not print this verse here.`,
      ...(verses.some((v) => v.data.numbering?.[asked]) && {
        printed_there_as: verses.map((v) => v.data.numbering?.[asked]).filter(Boolean),
      }),
      ...(matching.length && { the_words_match: matching.map(label) }),
    });
  if (asked ? matching.includes(asked) : matching.length) {
    const code = asked ?? matching[0];
    // The KJV file here prints "Lord" throughout, so it can never ask for "LORD".
    const divineName =
      /\b(LORD|GOD)\b/.test(passageText(verses, code)) &&
      /\b(Lord|God)\b/.test(text) &&
      !/\b(LORD|GOD)\b/.test(text);
    return answer('match', {
      ...(!asked && { say: `Name the translation: ${matching.map(label).join(' or ')}.` }),
      ...(divineName && {
        capitals: `The ${label(code)} prints LORD or GOD in capitals here, where the Hebrew has God's name. Keep them.`,
      }),
    });
  }
  if (matching.length)
    return answer('another_translation', {
      say: `These are the words of the ${matching.map(label).join(' and ')}. Correct the name, or quote the ${label(asked)}.`,
      ...toQuote(asked),
    });

  const place = await placeNearby(data, refs[0], runs, asked ? [asked] : all);
  if (place)
    return answer('another_verse', {
      say: `These words are at ${place.reference} in the ${label(place.code)}.`,
      correct_reference: place.reference,
    });
  const closest = asked
    ? { code: asked, ...compare(runs, passageWords(verses, asked)) }
    : nearest();
  return answer('wording_differs', {
    say: closest.shared * 2 < size ? 'Few of these words are in that verse.' : undefined,
    differences: closest.shared * 2 < size ? undefined : closest.differences,
    ...toQuote(closest.code),
  });
}

export async function checkQuotations(data, { quotations }) {
  if (!Array.isArray(quotations) || !quotations.length)
    throw new Error('Give quotations: a list of {reference, text, translation}.');
  if (quotations.length > MAX_QUOTATIONS)
    throw new Error(`Check at most ${MAX_QUOTATIONS} quotations in one call.`);
  if (quotations.reduce((n, q) => n + words(q?.text).length, 0) > MAX_WORDS_IN_CALL)
    throw new Error(
      `Check at most ${MAX_WORDS_IN_CALL} words in one call. Send the rest in another.`
    );
  const translations = await data.translations();
  const results = [];
  for (const quotation of quotations) results.push(await check(data, translations, quotation));
  const wrong = results.filter((r) => r.result !== 'match').length;
  const fathers = results.some((r) => r.early_writing);
  return {
    all_match: wrong === 0,
    results,
    translations_held: Object.entries(translations).map(
      ([code, t]) => `${code.toUpperCase()}: ${t.name}`
    ),
    about_the_fathers: fathers ? HOW_TO_USE : undefined,
    next: wrong
      ? 'Correct every quotation that is not a match before you answer: copy correct_text, or fix the verse or the translation named. Then check it again, and give the reader your whole answer.'
      : 'Every quotation has the words of its place. This says nothing about whether they support the point: read a verse in its passage with read_passage, and a father with read_father. If you have, give the reader your whole answer now, in this message.',
  };
}
