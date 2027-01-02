// The Read page's logic: its address, its columns, which English words render which original word, and
// what each witness says of a verse. The components draw it; reader.test.js checks it on the site's data.
import { BOOK_ORDER, findRefs, formatRef, parseRef, typedRef } from './scriptureRefs.js';

export const LAYOUTS = [
  { id: 'read', label: 'Read' },
  { id: 'side', label: 'Side by side' },
  { id: 'verse', label: 'Verse by verse' },
  { id: 'word', label: 'Word by word' },
];
export const TIME = 'time';
export const DEFAULTS = { ref: 'Gen 1', view: 'side', cols: ['reading', 'original'] };

export const isOld = (book) => BOOK_ORDER.indexOf(book) < BOOK_ORDER.indexOf('Matt');

// The columns a chapter can be read in. The reading translation is whatever the pop-up data carries and the
// others whatever translations.json calls fit to quote, so changing either is an export and no edit here.
export function columnsFor(book, readingCode, translations = {}) {
  const old = isOld(book);
  return [
    { id: 'reading', label: readingCode },
    { id: 'original', label: old ? 'Hebrew' : 'Greek' },
    ...(old ? [{ id: 'lxx', label: 'Septuagint' }] : []),
    ...Object.entries(translations)
      .filter(([id, t]) => t.quote && id !== readingCode.toLowerCase())
      .map(([id, t]) => ({ id, label: id.toUpperCase(), name: t.name })),
  ];
}

// Our own code for a whole chapter is read first: "Jude 1" typed is verse 1.
function readRef(text) {
  const [, book, chapter] = /^(\w+) (\d+)$/.exec(text ?? '') ?? [];
  return BOOK_ORDER.includes(book) ? { book, c1: Number(chapter), c2: Number(chapter) } : typedRef(text);
}

// #ref=Isa 7:14&view=side&cols=reading,original. Anything missing or unknown falls back, so an old or
// mistyped link still opens a page.
export function parseHash(hash, saved = {}) {
  const given = new globalThis.URLSearchParams(hash.replace(/^#/, ''));
  const ref = readRef(given.get('ref')) ?? readRef(saved.ref) ?? readRef(DEFAULTS.ref);
  const known = [...LAYOUTS.map((l) => l.id), TIME];
  const view = [given.get('view'), saved.view, DEFAULTS.view].find((v) => known.includes(v));
  const cols = (given.get('cols') ?? '').split(',').filter(Boolean);
  return { ref, view: view === TIME && ref.v1 === undefined ? DEFAULTS.view : view, cols: cols.length ? cols : saved.cols ?? DEFAULTS.cols };
}

// Read shows a chapter at a time, so a passage that runs on into the next is opened at its first verse.
export function refCode({ book, c1, v1, c2 = c1, v2 }) {
  return `${book} ${c1}${v1 === undefined ? '' : `:${v1}${v2 !== undefined && v2 !== v1 && c2 === c1 ? `-${v2}` : ''}`}`;
}

export function toHash({ ref, view, cols }) {
  const query = new globalThis.URLSearchParams({ ref: refCode(ref), view, cols: cols.join(',') });
  return `#${query.toString().replace(/%3A/g, ':').replace(/%2C/g, ',')}`;
}

// books.json lists every chapter as [book, chapter, verses].
export const chapterCounts = (list) => list.reduce((most, [book, chapter]) => ({ ...most, [book]: Math.max(most[book] ?? 0, chapter) }), {});

// The chapter before or after, across books; null at either end of the Bible.
export function neighbour(book, chapter, step, chaptersIn) {
  const next = chapter + step;
  if (next >= 1 && next <= chaptersIn(book)) return { book, c1: next, c2: next };
  const other = BOOK_ORDER[BOOK_ORDER.indexOf(book) + step];
  if (!other) return null;
  const c = step > 0 ? 1 : chaptersIn(other);
  return { book: other, c1: c, c2: c };
}

// An original verse is a list of words, or {p: [[its own number, words], ...]} where the original numbers
// the verse differently. Words are [form, id, parsing, English, transliteration, start, end].
export const partsOf = (verse) => (!verse ? [] : Array.isArray(verse) ? [[null, verse]] : verse.p);
export const wordsOf = (verse) => partsOf(verse).flatMap(([, words]) => words);
// Which use of its word the one at `at` is, counted from 0: a verse can have the same word in two senses (Ezekiel 37:9).
export const nthUse = (words, at) => words.slice(0, at).filter((word) => word[1] === words[at][1]).length;

// The reading translation cut where its words render an original word: [{text, at}], `at` that word's place
// in wordsOf(). The spans were measured against the same text; one that no longer fits is left plain.
export function englishSegments(text, words) {
  const placed = words
    .map((word, at) => ({ word, at }))
    .filter(({ word }) => word.length > 6 && word[1])
    .sort((a, b) => a.word[5] - b.word[5]);
  const out = [];
  let from = 0;
  for (const { word, at } of placed) {
    const [, , , english, , start, end] = word;
    const phrase = english.replace(/[[\]]/g, '').replace(/\s+/g, ' ').trim();
    if (start < from || text.slice(start, end).toLowerCase() !== phrase.toLowerCase()) continue;
    if (start > from) out.push({ text: text.slice(from, start) });
    out.push({ text: text.slice(start, end), at });
    from = end;
  }
  if (from < text.length) out.push({ text: text.slice(from) });
  return out;
}

// A chapter as its translation sets it on the page: blocks of {kind, heading} or {kind, pieces}, a piece being
// the part of a verse that falls in that block. `verses` is [{v, segments}] and `breaks` the chapter's list
// from assets/layout/ (export_layout.py), [verse, offset, kind, heading]. A phrase that runs over a line's end is cut
// there and both halves keep their word.
export function layoutBlocks(verses, breaks = []) {
  const blocks = [];
  let block = null;
  const start = (kind) => blocks.push((block = { kind, pieces: [] }));
  for (const { v, segments } of verses) {
    const waiting = breaks.filter(([verse]) => verse === v);
    let at = 0;
    let piece = null;
    const turn = () => {
      while (waiting.length && waiting[0][1] <= at) {
        const [, , kind, heading] = waiting.shift();
        piece = null;
        if (heading !== undefined || kind === 'b') {
          blocks.push({ kind, heading });
          block = null;
        } else start(kind);
      }
    };
    let first = true;
    for (const segment of segments) {
      let { text } = segment;
      while (text) {
        turn();
        if (!block) start('p');
        if (!piece) {
          block.pieces.push((piece = { v, first, segments: [] }));
          first = false;
        }
        const room = waiting.length ? waiting[0][1] - at : text.length;
        piece.segments.push({ ...segment, text: text.slice(0, room) });
        at += Math.min(room, text.length);
        text = text.slice(room);
      }
    }
  }
  return blocks;
}

// A word without the punctuation and joining mark that a dictionary form lacks.
export const bareWord = (form) => form.replace(/[.,;·:—־׃]+$/, '');

const PREPOSITIONS = { ל: 'to or for', ב: 'in, by or with', מ: 'from', כ: 'like' };
const PRONOUNS = {
  י: 'me', ני: 'me', ך: 'you', כה: 'you', ו: 'him', ה: 'her', נו: 'us', נא: 'us', כם: 'you (plural)', כמה: 'you (plural)', כן: 'you (plural)',
  הם: 'them', המה: 'them', ם: 'them', מו: 'them', הון: 'them', הן: 'them', הנה: 'them', ן: 'them',
};

// What a Hebrew preposition joined to a pronoun means. לוֹ, "to him", is a word on the page and no lexicon's
// headword, so it has no Strong's number to look up. Null for any other form.
export function joinedMeaning(form) {
  // A scroll's or a codex's paragraph mark can stand after the verse's last word.
  const letters = form.replace(/׃.*$/, '').replace(/[^א-ת]/g, '');
  const [, preposition, pronoun] = /^ו?([לבמכ])(.+)$/.exec(letters) ?? [];
  return PRONOUNS[pronoun] ? `${PREPOSITIONS[preposition]} ${PRONOUNS[pronoun]}` : null;
}

// Where the New Testament uses this verse, from two witnesses that each miss some: the reading translation's
// own "Cited in" footnotes, and the site's links that rest on shared Greek and that a reference list confirms.
export function usedIn(notes = [], links = []) {
  const found = new Map();
  for (const note of notes) {
    const cited = /cited in (.*)$/i.exec(note);
    for (const { ref } of cited ? findRefs(cited[1]) : []) {
      if (ref?.book && ref.v1 !== undefined) found.set(refCode(ref), { ref, footnote: true });
    }
  }
  for (const link of links) {
    if (link.direction !== 'quoted by' || link.method !== 'quotation-greek' || !link.corroborated) continue;
    const ref = parseRef(link.english_reference);
    if (!ref || isOld(ref.book)) continue;
    // Acts 8:33 inside a footnote's Acts 8:32-33 is one use.
    const within = [...found.values()].find(
      ({ ref: r }) => r.book === ref.book && r.c1 === ref.c1 && ref.v1 >= r.v1 && ref.v1 <= (r.v2 ?? r.v1)
    );
    if (within) within.shared = true;
    else found.set(refCode(ref), { ref, shared: true });
  }
  return [...found.values()].sort(
    (a, b) => BOOK_ORDER.indexOf(a.ref.book) - BOOK_ORDER.indexOf(b.ref.book) || a.ref.c1 - b.ref.c1 || a.ref.v1 - b.ref.v1
  );
}

const yearOf = (writing) => Number(/\d+/.exec(writing.date)?.[0] ?? 9999);

// The early church writings whose editors name this verse, oldest first. A place the notes name twice is
// given once, with its words if either note has them.
export function fathersAt(entries = [], verse, writings) {
  const places = new Map();
  for (const [w, chapter, section, from, to, how, words] of entries) {
    if (!from || verse < from || verse > (to ?? from)) continue;
    const key = [w, chapter, section].join();
    const had = places.get(key);
    places.set(key, { writing: writings[w], chapter, section, how: had?.how ?? how, words: had?.words ?? words });
  }
  return [...places.values()].sort((a, b) => yearOf(a.writing) - yearOf(b.writing));
}

export const fatherFile = ({ writing, chapter }) => `${writing.id}/${chapter.toLowerCase().replace(' ', '-')}.json`;
// The author's name stands in front of it, so the title is enough.
export const fatherCitation = ({ writing, chapter, section }) => `${writing.title} ${[chapter, section].filter(Boolean).join('.')}`;

export { formatRef };
