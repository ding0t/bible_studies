/* global URLSearchParams */
// Finding a word in the Dictionary page's index (references/build/export_dictionary.py): a line for each word,
// [id, word, transliteration, meaning, uses, further meanings, imagery, how the BSB says it, and, where unlike words share the
// number, each of them as [letters, word, transliteration, meaning, uses, how the BSB says it, imagery]].
import { bareKey, formKey } from './scriptureRefs.js';

export const SHOWN = 60;
export const LANGUAGES = [
  { id: 'all', label: 'Both' },
  { id: 'H', label: 'Hebrew' },
  { id: 'G', label: 'Greek' },
];
export const IMAGERY = { s: 'Sound', l: 'Look', p: 'Picture', w: 'Wordplay', n: 'Names' };

// What is chosen under "About": a subject by its name in the address, or one field of it by its code.
export const slugOf = (subject) => subject.toLowerCase().replace(/,/g, '').replace(/ /g, '-');

export const shardOf = (id) => `${id[0]}${String(Math.floor(parseInt(id.slice(1), 10) / 100)).padStart(2, '0')}`;

// "chesed", "ḥesed" and "hesed" are one search: marks go, and the spellings of one sound meet.
export function soundKey(text) {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
    .replace(/[^a-z]/g, '').replace(/tz/g, 'ts').replace(/kh|ch|h/g, 'h').replace(/ph/g, 'f').replace(/[vw]/g, 'v')
    .replace(/(.)\1/g, '$1');
}

// Strong's gave some unlike words one number. H8577b is the serpent and H8577a the jackal, as the lexicons letter them.
export const lettered = (id, letters) => id + letters.replace(/[^a-z]/g, '').split('').join(', ');

// Each of them has an entry of its own, named by its first letter. One number has uses whose letter is not known: "H6887-".
export const wordId = (id, letters) => id + (letters.replace(/-/g, '')[0] ?? '-');
export const numberOf = (id) => /^[HG]\d+/.exec(id)[0];

const words = (text) => text.toLowerCase().match(/[a-z'’]+/g) ?? [];

// A meaning is found by its first wording: "peace, well-being" is "peace", and "a loaf" is "loaf".
const LEADING = new Set(['to', 'be', 'a', 'an', 'the']);
const firstOf = (meaning) => words(meaning.split(/[,;]/)[0]).filter((w) => !LEADING.has(w)).join(' ');

const NO_UBS = { subjects: [], fields: [], words: {} };

// `ubs` is the United Bible Societies' English for each sense and what it is about (word_fields.py).
export function prepare(index, ubs = NO_UBS) {
  const slugs = ubs.subjects.map(slugOf);
  const about = (id) => (ubs.words[id] ?? []).map(([field, english, main]) => {
    const [code = '', name = '', subject = -1] = ubs.fields[field] ?? [];
    return { code, name, subject: slugs[subject], english, main: Boolean(main), words: english.split('; ').map(words) };
  });
  const entry = (number, id, label, letters, [word, sound, meaning, uses, more = '', marks = '', said = '']) => ({
    id, number, label, letters, word, sound, meaning, uses, more, marks, senses: about(id),
    keys: [bareKey(formKey(word))], heard: [soundKey(sound)], first: [firstOf(meaning)], all: words(`${meaning} ${more}`), said: words(said),
  });
  return index.flatMap(([number, ...row]) => {
    const parts = row[7] ?? [];
    if (!parts.length) return [entry(number, number, number, '', row)];
    return parts.map(([letters, word, sound, meaning, uses, said, marks]) => entry(number, wordId(number, letters), lettered(number, letters), letters, [word, sound, meaning, uses, '', marks, said]));
  });
}

// Every word by its id, and a number that unlike words share by itself, for the lists that name a word by its number alone.
export function byIds(entries) {
  const found = new Map(entries.map((e) => [e.id, e]));
  for (const e of entries) {
    if (e.id === e.number) continue;
    const whole = found.get(e.number) ?? { id: e.number, number: e.number, word: e.word, sound: e.sound, meaning: '', uses: 0, parts: [] };
    whole.parts.push(e);
    whole.meaning = whole.parts.map((p) => p.meaning).join('; ');
    whole.uses += e.uses;
    found.set(e.number, whole);
  }
  return found;
}

// Lower is better; undefined is no match. A meaning that is the word asked for comes before one that contains it.
function rank(entry, asked) {
  if (asked.id) return entry.number === asked.id && (!asked.letter || !entry.letters || entry.letters.includes(asked.letter)) ? 0 : undefined;
  if (asked.key) {
    if (entry.keys.includes(asked.key)) return 0;
    return entry.keys.some((key) => key.startsWith(asked.key)) ? 2 : undefined;
  }
  if (asked.words.length === 1) {
    const [word] = asked.words;
    if (entry.first.includes(word)) return 0;
    if (asked.heard.length > 2 && entry.heard.includes(asked.heard)) return 0;
    if (entry.first.some((first) => first.startsWith(`${word} `))) return 1;
    if (entry.all.includes(word)) return 2;
    if (entry.said.includes(word)) return 3;
    if (asked.heard.length > 2 && entry.heard.some((heard) => heard.startsWith(asked.heard))) return 5;
    if (word.length > 2 && entry.all.some((w) => w.startsWith(word))) return 6;
    return bySense(entry, asked);
  }
  if (asked.words.every((w) => entry.all.includes(w))) return 1;
  if (asked.words.every((w) => entry.said.includes(w))) return 2;
  return asked.heard.length > 2 && entry.heard.includes(asked.heard) ? 0 : bySense(entry, asked);
}

// "Change your mind" is "to change (one's) mind".
const SMALL = new Set([...LEADING, 'of', 'my', 'your', 'his', 'her', 'their', 'our', 'someone', "one's", 'one’s']);
const saying = (entry, asked) => {
  const telling = asked.filter((w) => !SMALL.has(w));
  return telling.length ? entry.senses.filter((s) => s.words.some((sense) => telling.every((w) => sense.includes(w)))) : [];
};

// A main sense of the word says what was asked, or a rarer one does.
function bySense(entry, asked) {
  const found = saying(entry, asked.words);
  if (!found.length) return undefined;
  return found.some((s) => s.main) ? 4 : 7;
}

// The English that brought up a word whose meaning does not say what was typed: the one wording, or the whole sense.
export function foundBy(entry, typed) {
  const asked = words(typed).filter((w) => !SMALL.has(w));
  if (!asked.length || asked.every((w) => entry.all.includes(w) || entry.said.includes(w))) return null;
  const has = (text) => asked.every((w) => words(text).includes(w));
  const sense = saying(entry, asked)[0]?.english.split('; ').find(has);
  return sense ? sense.split(', ').find(has) ?? sense : null;
}

const isAbout = (sense, about) => sense.subject === about || sense.code === about;

export const chosenBy = (e, language, mark, about) => (language === 'all' || e.id[0] === language)
  && (!mark || e.marks.includes(mark)) && (!about || e.senses.some((s) => isAbout(s, about)));

export function search(entries, typed, language = 'all', mark = '', about = '') {
  const text = typed.trim();
  if (!text && !mark && !about) return [];
  const id = /^[hg]\s?0*(\d{1,4})([a-z]?)$/i.exec(text);
  const asked = {
    id: id && `${text[0].toUpperCase()}${id[1]}`, letter: id?.[2].toLowerCase(),
    key: /[\u0370-\u03ff\u1f00-\u1fff\u0590-\u05ff]/.test(text) ? bareKey(formKey(text)) : '',
    words: words(text), heard: soundKey(text),
  };
  return entries
    .filter((e) => chosenBy(e, language, mark, about))
    // A word mostly about the subject comes before one that touches it in a rarer sense.
    .map((entry) => ({ entry, at: text ? rank(entry, asked) : Number(Boolean(about) && !entry.senses.some((s) => s.main && isAbout(s, about))) }))
    .filter(({ at }) => at !== undefined)
    .sort((a, b) => a.at - b.at || b.entry.uses - a.entry.uses)
    .map(({ entry }) => entry);
}

// The subjects, and the fields of the one chosen, each with how many words it has in the languages shown.
export function choices(entries, ubs, language, about) {
  const shown = entries.filter((e) => language === 'all' || e.id[0] === language);
  const count = (of) => shown.filter((e) => e.senses.some((s) => isAbout(s, of))).length;
  const subjects = ubs.subjects.map((name) => ({ id: slugOf(name), name, count: count(slugOf(name)) })).filter((s) => s.count);
  const open = ubs.subjects.findIndex((name, i) => slugOf(name) === about || ubs.fields.some(([code, , of]) => code === about && of === i));
  const fields = ubs.fields.filter(([, , of]) => of === open).map(([code, name]) => ({ id: code, name, count: count(code) }))
    .filter((f) => f.count).sort((a, b) => a.name.localeCompare(b.name));
  return { subjects, open: open < 0 ? '' : slugOf(ubs.subjects[open]), fields };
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
  const word = /^[HG][1-9]\d{0,3}[a-z-]?$/.exec(asked.get('word') ?? '')?.[0] ?? null;
  const language = LANGUAGES.some((l) => l.id === asked.get('in')) ? asked.get('in') : 'all';
  const mark = asked.get('mark') in IMAGERY ? asked.get('mark') : '';
  const about = /^([HG]\d{3,15}|[a-z][a-z-]+)$/.exec(asked.get('about') ?? '')?.[0] ?? '';
  return { word, q: asked.get('q') ?? '', language, mark, about };
}

export function toHash({ word, q, language, mark, about }) {
  const asked = new URLSearchParams();
  if (word) asked.set('word', word);
  if (q) asked.set('q', q);
  if (language !== 'all') asked.set('in', language);
  if (mark) asked.set('mark', mark);
  if (about) asked.set('about', about);
  return `#${asked}`;
}
