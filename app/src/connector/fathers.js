// The early church writings: read one by its usual citation, search them, and find who uses a verse.
// The files are written by references/build/export_fathers.py, and a citation is read by the same rules
// as references/build/fathers.py; both are tested against fathers_citations.json.

import { parseRef } from '../utils/scriptureRefs.js';
import { capitalised, readRef, refLabel } from './data.js';
import { rank, stem, STOP_STEMS, tokens as searchTokens, words } from './studies.js';

const MAX_CHARS = 60000;
const MAX_CHAPTERS = 8;
const MAX_RESULTS = 8;
// Common words have the largest files, and a request has 10 ms.
const MAX_SEARCH_WORDS = 12;
const MAX_PLACES = 25;
const EXCERPT = 420;

export const HOW_TO_USE =
  "A father is an early reader of Scripture, not Scripture: quote him to show how a passage was read and when, with his name and date, and rest the point on the Bible. Say so where the authorship is anonymous, disputed or known only from quotations. The chapter headings are the editors'.";

const SMALL = new Set(
  'a an and at by epistle epistles for in letter letters of on saint st the to'.split(' ')
);
const NUMBER_WORDS = { first: '1', second: '2', i: '1', ii: '2' };
const KINDS = {
  vis: 'Vision',
  man: 'Mandate',
  com: 'Mandate',
  sim: 'Similitude',
  par: 'Similitude',
};
// Chapters without a number, and the numbers they are read as
const UNNUMBERED = [
  { start: 'pref', n: 0, name: 'preface' },
  { start: 'append', n: -1, name: 'appendix' },
];
const PLACE_WORDS = new Set('book bk chapter chap ch section sect'.split(' '));
const ROMAN = { i: 1, v: 5, x: 10, l: 50, c: 100 };

function tokens(text) {
  return (
    String(text ?? '')
      .normalize('NFD')
      .replace(/\p{M}/gu, '')
      .toLowerCase()
      // "H.E." and "A.H." are titles; other single letters may be Roman numerals
      .replace(/\b(h|a)\.\s*(e|h)\b/g, '$1$2')
      .match(/[\p{L}\p{N}]+/gu) ?? []
  );
}

function number(token) {
  if (/^\d+$/.test(token)) return Number(token);
  if (!/^[ivxlc]+$/.test(token)) return null;
  const values = [...token].map((c) => ROMAN[c]);
  return values.reduce((n, v, i) => n + (v < (values[i + 1] ?? 0) ? -v : v), 0);
}

const part = (t) => UNNUMBERED.find((u) => t.startsWith(u.start))?.n ?? number(t);
const nameWords = (list) => list.filter((t) => !SMALL.has(t)).map((t) => NUMBER_WORDS[t] ?? t);
const known = (token, held) =>
  held.has(token) || (token.length > 2 && [...held].some((word) => word.startsWith(token)));

function matching(writings, name) {
  const bag = (w) => new Set(nameWords(tokens([w.author, w.title, ...(w.names ?? [])].join(' '))));
  const found = name.length
    ? writings.filter((w) => {
        const held = bag(w);
        return name.every((t) => known(t, held));
      })
    : [];
  if (found.length > 1) {
    const main = found.filter((w) => {
      const author = new Set(nameWords(tokens(w.author)));
      return w.main && name.every((t) => known(t, author));
    });
    const titled = found.filter((w) => nameWords(tokens(w.title)).every((t) => name.includes(t)));
    return [main, titled].find((only) => only.length === 1) ?? found;
  }
  return found;
}

// 'Irenaeus, Adv. Haer. III.3.4' -> { writing, kind: undefined, numbers: [3, 3, 4], end: undefined }
export function resolve(writings, citation) {
  const text = String(citation ?? '').replace(/[\u2010-\u2015]/g, '-');
  const range = text.match(/^(.*\d\s*-)\s*(\d+)\s*$/s);
  const left = tokens(range ? range[1] : text);
  const place = [];
  const isPlace = (t) =>
    part(t) !== null ||
    PLACE_WORDS.has(t) ||
    (KINDS[t.slice(0, 3)] && place.length && left.length > 1);
  while (left.length && isPlace(left.at(-1))) place.unshift(left.pop());
  // "Apology 1, 66": what looked like the place may begin with part of the name
  let found;
  let rest;
  for (const take of [0, 1]) {
    found = matching(writings, nameWords([...left, ...place.slice(0, take)]));
    rest = place.slice(take);
    if (found.length === 1) break;
  }
  if (found.length !== 1) {
    found = matching(writings, nameWords(left));
    const names = (found.length ? found : writings).map((w) => w.cite).join('; ');
    throw new Error(
      found.length
        ? `"${citation}" could be ${names}. Give the title too.`
        : `No writing here is called "${citation}". Held: ${names}.`
    );
  }
  const numbers = rest.map(part).filter((n) => n !== null);
  const kind = rest.map((t) => KINDS[t.slice(0, 3)]).find(Boolean);
  return { writing: found[0], kind, numbers, end: range ? Number(range[2]) : undefined };
}

const about = ({ author, title, date, authorship, link, edition }) => ({
  author,
  title,
  date,
  authorship,
  link_to_the_apostles: link,
  edition,
});

export const citation = (writing, chapter, section) =>
  `${writing.cite} ${[chapter, section].filter(Boolean).join('.')}`;

const numberName = (n) => UNNUMBERED.find((u) => u.n === n)?.name ?? String(n);

// The chapters and sections a citation names; `contents` when it names no single chapter.
async function sectionsOf(data, { writing, kind, numbers, end }) {
  const names = writing.chapters.map(([n]) => n);
  const depth =
    names.some((n) => n.includes('.')) && !names.includes(numberName(numbers[0])) ? 2 : 1;
  const label = (parts) => [kind, parts.map(numberName).join('.')].filter(Boolean).join(' ');
  if (!kind && numbers.length && names.some((n) => / .*\./.test(n)))
    throw new Error(
      `Cite ${writing.title} by Vision, Mandate or Similitude: "Hermas, Mandate 4.1".`
    );
  let wanted;
  let [section, remark] = [];
  if (numbers.length >= depth) {
    section = numbers[depth];
    const last = section === undefined && end ? end : numbers[depth - 1];
    wanted = [];
    for (let n = numbers[depth - 1]; n <= last && wanted.length <= MAX_CHAPTERS; n++)
      wanted.push(label([...numbers.slice(0, depth - 1), n]));
    if (!names.includes(wanted[0]))
      throw new Error(
        `${writing.cite} has no ${wanted[0]}. It runs from ${names[0]} to ${names.at(-1)}.`
      );
    wanted = wanted.filter((n) => names.includes(n));
  } else if (names.length === 1) wanted = names;
  else {
    const start = numbers.length || kind ? `${label(numbers)}${numbers.length ? '.' : ''}` : '';
    const part = writing.chapters.filter(([n]) => n.startsWith(start));
    return { contents: part.length ? part : writing.chapters };
  }
  if (wanted.length > MAX_CHAPTERS) {
    wanted.length = MAX_CHAPTERS;
    remark = `At most ${MAX_CHAPTERS} chapters are given at a time.`;
  }
  const chapters = await Promise.all(
    wanted.map(async (n) => ({ n, ...(await data.fatherChapter(writing.id, n)) }))
  );
  let sections = chapters.flatMap((c) => c.sections.map((s) => ({ ...s, chapter: c.n })));
  if (section !== undefined) {
    const numbered = sections.filter((s) => /^\d+$/.test(s.n));
    if (!numbered.length)
      remark = 'This edition does not number the sections of this chapter, so all of it is given.';
    else {
      const asked = numbered.filter((s) => s.n >= section && s.n <= (end ?? section));
      const before = numbered.filter((s) => s.n < section).at(-1);
      if (!asked.length && (!before || section > Number(numbered.at(-1).n) + 9))
        throw new Error(
          `${citation(writing, wanted[0])} has sections ${numbered[0].n} to ${numbered.at(-1).n}.`
        );
      if (!asked.length)
        remark = `This edition prints no number ${section} here. Those words are in or just after section ${before.n}, which is given.`;
      sections = asked.length ? asked : [before];
    }
  }
  return { chapters, sections, remark };
}

export async function readFather(data, { citation: asked }) {
  const place = resolve(await data.fathers(), asked);
  const { writing } = place;
  const { contents, chapters, sections, remark } = await sectionsOf(data, place);
  if (contents)
    return {
      ...about(writing),
      contents: contents.map(([chapter, heading]) => ({ chapter, heading: heading || undefined })),
      next: `Read a chapter with read_father: "${citation(writing, contents[0][0])}".`,
    };
  let room = MAX_CHARS;
  const shown = sections.filter(
    (s, i) => (room -= s.text.length + (s.greek?.length ?? 0)) > 0 || !i
  );
  const verse = ([label, how]) => (how === 'quoted' ? label : `${label} (${how})`);
  const whole = chapters.flatMap((c) => c.verses ?? []).map(verse);
  return {
    ...about(writing),
    heading:
      chapters
        .map((c) => c.heading)
        .filter(Boolean)
        .join(' | ') || undefined,
    sections: shown.map((s) => ({
      citation: citation(writing, s.chapter, s.n),
      text: s.text,
      greek: s.greek,
      bible_verses_the_editors_name: s.verses?.map(verse),
    })),
    bible_verses_the_editors_name_in_this_chapter: whole.length ? whole : undefined,
    remark,
    more:
      shown.length < sections.length
        ? `${sections.length - shown.length} more sections: ask for fewer at a time.`
        : undefined,
    how_to_use: HOW_TO_USE,
  };
}

// The stretch of a text with the most of the words looked for, as long as an excerpt may be.
function excerpt(text, wanted) {
  // Stemming changes only a word's end, so this passes over most of the text without stemming it.
  const near = new RegExp(`\\b(?:${wanted.map((w) => w.slice(0, -1)).join('|')})\\w*`, 'gi');
  const hits = [...text.matchAll(near)]
    .map((m) => ({ at: m.index, word: stem(m[0].toLowerCase()) }))
    .filter((h) => wanted.includes(h.word));
  let best = { at: 0, count: 0 };
  for (const [i, { at }] of hits.entries()) {
    const seen = new Set();
    for (let j = i; j < hits.length && hits[j].at < at + EXCERPT - 80; j++) seen.add(hits[j].word);
    if (seen.size > best.count) best = { at, count: seen.size };
  }
  let start = Math.max(0, best.at - 80);
  if (start) start = text.indexOf(' ', start) + 1;
  let end = start + EXCERPT;
  end = end < text.length ? text.lastIndexOf(' ', end) : text.length;
  const words_ = text.slice(start, end).replace(/\s+/g, ' ');
  return { count: best.count, text: `${start ? '…' : ''}${words_}${end < text.length ? '…' : ''}` };
}

export async function searchFathers(data, { query, writer, limit = 5 }) {
  const writings = await data.fathers();
  const wanted = [...new Set(searchTokens(query).filter((t) => !STOP_STEMS.has(t)))];
  if (!wanted.length) throw new Error('Give the words to look for.');
  if (wanted.length > MAX_SEARCH_WORDS)
    throw new Error(`Search for at most ${MAX_SEARCH_WORDS} words.`);
  let only;
  if (writer) {
    const name = nameWords(tokens(writer));
    const author = (w) => new Set(nameWords(tokens(w.author)));
    only = new Set([
      ...matching(writings, name),
      ...writings.filter((w) => name.every((t) => known(t, author(w)))),
    ]);
    if (!only.size)
      throw new Error(
        `No writer here is called "${writer}". Held: ${[...new Set(writings.map((w) => w.author))].join('; ')}.`
      );
  }
  const index = await data.fatherSections();
  const { bySection, missing } = await rank(index, data.fatherTerms, wanted);
  const ranked = [...bySection]
    .filter(([i]) => !only || only.has(writings[index[i][0]]))
    .sort((a, b) => b[1] - a[1])
    .slice(0, Math.min(limit, MAX_RESULTS));
  const results = await Promise.all(
    ranked.map(async ([i]) => {
      const [w, chapter, heading] = index[i];
      const writing = writings[w];
      const { sections } = await data.fatherChapter(writing.id, chapter);
      const found = sections.map((s) => ({ n: s.n, ...excerpt(s.text, wanted) }));
      const best = found.reduce((a, b) => (b.count > a.count ? b : a));
      return {
        citation: citation(writing, chapter, best.n),
        date: writing.date,
        authorship: writing.authorship,
        heading: heading || undefined,
        excerpt: best.text,
      };
    })
  );
  const unused = words(query).filter((w) => missing.includes(stem(w)));
  return {
    query,
    results,
    words_not_in_these_writings: unused.length ? unused : undefined,
    next: 'Read the whole place with read_father before you quote it. This matches words, not meanings, and the best match may not treat the question: say so rather than stretch it.',
    how_to_use: HOW_TO_USE,
  };
}

const ORDER = ['quoted', 'compared', 'discussed'];

export async function fathersOnPassage(data, { reference }) {
  const ref = readRef(reference);
  if (!ref?.book) throw new Error(`Could not read "${reference}" as a Bible reference.`);
  const writings = await data.fathers();
  const book = (await data.fathersOnBook(ref.book)) ?? {};
  const places = new Map();
  for (let c = ref.c1; c <= ref.c2; c++) {
    const from = c === ref.c1 ? (ref.v1 ?? 0) : 0;
    const to = c === ref.c2 ? (ref.v2 ?? Infinity) : Infinity;
    for (const [w, chapter, section, verse, end, how, before] of book[c] ?? []) {
      if (verse && (verse > to || (end ?? verse) < from)) continue;
      const key = [w, chapter, section, c, verse].join();
      if (places.has(key) && ORDER.indexOf(places.get(key).how) <= ORDER.indexOf(how)) continue;
      places.set(key, {
        citation: citation(writings[w], chapter, section),
        date: writings[w].date,
        authorship: writings[w].authorship,
        verse: refLabel(ref.book, c, verse ?? undefined) + (end ? `-${end}` : ''),
        how,
        his_words_before_the_note: before ?? undefined,
      });
    }
  }
  const found = [...places.values()].sort((a, b) => ORDER.indexOf(a.how) - ORDER.indexOf(b.how));
  return {
    reference: refLabel(ref.book, ref.c1, ref.v1),
    found: found.length,
    places: found.slice(0, MAX_PLACES),
    more:
      found.length > MAX_PLACES
        ? `${found.length - MAX_PLACES} more: ask for fewer verses.`
        : undefined,
    what_this_is:
      'Places where a modern editor\'s footnote names the verse. "quoted" means the note only names it, "compared" that it says to compare it, "discussed" that the editor mentions it in a longer remark, which may not be about the father\'s own words.',
    next: found.length
      ? 'Read a place with read_father before you say how he understood the verse.'
      : "No editor's note names this verse. That does not show that no father used it: try search_fathers with its words.",
    how_to_use: HOW_TO_USE,
  };
}

// Whether this names a father. "Ephesians 7:2" is Paul's; "Ignatius, Ephesians 7.2" has a word that is no Bible book's.
export async function fatherCited(data, reference) {
  const isBook = (t) => ['', '1 '].some((n) => parseRef(`${n}${capitalised(t)} 1:1`)?.book);
  const left = tokens(reference).filter(
    (t) => number(t) === null && !SMALL.has(t) && !NUMBER_WORDS[t] && !isBook(t)
  );
  if (!left.length) return null;
  const writings = (await data.fathers()) ?? [];
  const everyone = new Set(
    writings.flatMap((w) => nameWords(tokens([w.author, w.title, ...(w.names ?? [])].join(' '))))
  );
  if (!left.some((t) => known(t, everyone))) return null;
  const place = resolve(writings, reference);
  const { sections, chapters, contents } = await sectionsOf(data, place);
  if (contents) throw new Error(`Give the chapter: "${citation(place.writing, contents[0][0])}".`);
  return { writing: place.writing, sections, chapters };
}
