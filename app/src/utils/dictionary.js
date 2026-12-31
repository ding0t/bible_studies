/* global URLSearchParams */
// Finding a word in the Dictionary page's index (references/build/export_dictionary.py): a line for each word,
// [id, word, transliteration, meaning, uses, further meanings, imagery, how the BSB says it].
import { bareKey, formKey } from './scriptureRefs.js';

export const SHOWN = 60;
export const LANGUAGES = [
  { id: 'all', label: 'Both' },
  { id: 'H', label: 'Hebrew' },
  { id: 'G', label: 'Greek' },
];
export const IMAGERY = { s: 'Sound', l: 'Look', p: 'Picture', w: 'Wordplay', n: 'Names' };

export const shardOf = (id) => `${id[0]}${String(Math.floor(Number(id.slice(1)) / 100)).padStart(2, '0')}`;

// "chesed", "ḥesed" and "hesed" are one search: marks go, and the spellings of one sound meet.
export function soundKey(text) {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z]/g, '').replace(/tz/g, 'ts').replace(/kh|ch|h/g, 'h').replace(/ph/g, 'f').replace(/[vw]/g, 'v')
    .replace(/(.)\1/g, '$1');
}

const words = (text) => text.toLowerCase().match(/[a-z'’]+/g) ?? [];

export function prepare(index) {
  return index.map(([id, word, sound, meaning, uses, more = '', marks = '', said = '']) => ({
    id, word, sound, meaning, uses, more, marks,
    key: bareKey(formKey(word)), heard: soundKey(sound),
    first: words(meaning).filter((w) => w !== 'to' && w !== 'be'), all: words(`${meaning} ${more}`), said: words(said),
  }));
}

// Lower is better; undefined is no match. A meaning that is the word asked for comes before one that contains it.
function rank(entry, asked) {
  if (asked.id) return entry.id === asked.id ? 0 : undefined;
  if (asked.key) {
    if (entry.key === asked.key) return 0;
    return entry.key.startsWith(asked.key) ? 2 : undefined;
  }
  if (asked.words.length === 1) {
    const [word] = asked.words;
    if (entry.first.length === 1 && entry.first[0] === word) return 0;
    if (asked.heard.length > 2 && entry.heard === asked.heard) return 0;
    if (entry.first[0] === word) return 1;
    if (entry.all.includes(word)) return 2;
    if (entry.said.includes(word)) return 3;
    if (asked.heard.length > 2 && entry.heard.startsWith(asked.heard)) return 4;
    return word.length > 2 && entry.all.some((w) => w.startsWith(word)) ? 5 : undefined;
  }
  if (asked.words.every((w) => entry.all.includes(w))) return 1;
  if (asked.words.every((w) => entry.said.includes(w))) return 2;
  return asked.heard.length > 2 && entry.heard === asked.heard ? 0 : undefined;
}

export function search(entries, typed, language = 'all', mark = '') {
  const text = typed.trim();
  if (!text && !mark) return [];
  const id = /^[hg]\s?0*(\d{1,4})[a-z]?$/i.exec(text);
  const asked = {
    id: id && `${text[0].toUpperCase()}${id[1]}`,
    key: /[\u0370-\u03ff\u1f00-\u1fff\u0590-\u05ff]/.test(text) ? bareKey(formKey(text)) : '',
    words: words(text), heard: soundKey(text),
  };
  return entries
    .filter((e) => (language === 'all' || e.id[0] === language) && (!mark || e.marks.includes(mark)))
    .map((entry) => ({ entry, at: text ? rank(entry, asked) : 0 }))
    .filter(({ at }) => at !== undefined)
    .sort((a, b) => a.at - b.at || b.entry.uses - a.entry.uses)
    .map(({ entry }) => entry);
}

// A word's uses, as word_studies' files write them: {Gen: "1:1b0 1:21b"} is chapter, verse, which English (a letter, or
// "-" for none) and which verb form.
export function parseUses(byBook) {
  return Object.entries(byBook ?? {}).flatMap(([book, line]) => line.split(' ').map((use) => {
    const [, c, v, said, form] = /^(\d+):(\d+)([a-z-])(\d?)$/.exec(use);
    return { book, c: Number(c), v: Number(v), said: said === '-' ? null : said.charCodeAt(0) - 97, form: form ? Number(form) : null };
  }));
}

// One line for each verse, though a word may stand in it twice.
export function versesOf(uses) {
  const lines = new Map();
  for (const use of uses) {
    const key = `${use.book} ${use.c}:${use.v}`;
    if (lines.has(key)) lines.get(key).times += 1;
    else lines.set(key, { ...use, key, times: 1 });
  }
  return [...lines.values()];
}

// Where a verse says the word: "loves" for "love", "covenant" for "covenants". The commonest English is a base form, so
// each word is matched by its beginning. Null where the verse puts it another way.
export function markIn(text, english) {
  if (!english) return null;
  const stem = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(w.length > 3 ? /(?:e|y)$/ : /$^/, '');
  const found = new RegExp(`(?<![\\p{L}])${english.split(' ').map((w) => `${stem(w)}[\\p{L}’']*`).join('\\s+')}`, 'iu').exec(text);
  return found && [text.slice(0, found.index), found[0], text.slice(found.index + found[0].length)];
}

// A lexicon's article in pieces: its references, its Hebrew and the text between them.
export function piecesOf(article) {
  return article.split(/(\{[^{}]+\}|[\u0590-\u05ff]+(?:\s+[\u0590-\u05ff]+)*)/).filter(Boolean).map((text) => {
    if (text[0] === '{') return { ref: text.slice(1, -1) };
    return /[\u0590-\u05ff]/.test(text[0]) ? { hebrew: text } : { text };
  });
}

// "What stands out" names another word as {H4672 מָצָא}.
export function wordsIn(line) {
  return line.split(/(\{[HG]\d+ [^{}]+\})/).filter(Boolean).map((text) => {
    const [, id, word] = /^\{([HG]\d+) (.+)\}$/.exec(text) ?? [];
    return id ? { id, word } : { text };
  });
}

export function parseHash(hash) {
  const asked = new URLSearchParams(hash.replace(/^#/, ''));
  const word = /^[HG][1-9]\d{0,3}$/.exec(asked.get('word') ?? '')?.[0] ?? null;
  const language = LANGUAGES.some((l) => l.id === asked.get('in')) ? asked.get('in') : 'all';
  const mark = asked.get('mark') in IMAGERY ? asked.get('mark') : '';
  return { word, q: asked.get('q') ?? '', language, mark };
}

export function toHash({ word, q, language, mark }) {
  const asked = new URLSearchParams();
  if (word) asked.set('word', word);
  if (q) asked.set('q', q);
  if (language !== 'all') asked.set('in', language);
  if (mark) asked.set('mark', mark);
  return `#${asked}`;
}
