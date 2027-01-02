/* global TextDecoder */
// A word's entry in the site's own dictionary, from the files its Dictionary page is served. references/build/dictionary_lookup.py gives
// the local tools the same entry under the same names.
import { numberOf, parseUses, wordId } from '../utils/dictionary.js';
import { bookName } from '../utils/scriptureRefs.js';
import { nearnessFast } from '../utils/questionSearch.js';
import settings from '../utils/questionSearch.json' with { type: 'json' };
import { refLabel } from './data.js';

const WEIGHED = 'this site, from its verses and the lexicons';
const NOT_YET = 'this site has not weighed it yet';
// As PARTS in references/build/close_words.py has them.
const PARTS = {
  H: ['the Law', 'the books of history', 'the books of poetry', 'the Prophets'],
  G: ['the Gospels', 'Acts', "Paul's letters", 'the other letters', 'Revelation'],
};
const RARE = 3;
const VERSES = 40;

const at = (place) => refLabel(...place);
const word = ([id, form, meaning]) => `${form} (${id}) ${meaning}`;
const times = (n, what = 'time') => `${n} ${what}${n === 1 ? '' : 's'}`;
const mapped = (rows, value) => Object.fromEntries((rows ?? []).map((row) => [word(row), value(row)]));
const filled = (o) =>
  Object.fromEntries(
    Object.entries(o).filter(
      ([, v]) => v != null && v !== '' && v !== 0 && !(typeof v === 'object' && !Object.keys(v).length)
    )
  );

// Which of the words sharing a number a verse has, and in which of its senses: the chapter files of the verse card say
// (export_originals in export_popups.py). "" there means the tagged texts disagree, and two
// letters that both words are in the verse: then the whole number's meaning stands.
export function wordHere(lex, chapter, verse, id) {
  if (!lex) return {};
  const letter = chapter?.h?.[verse]?.[id];
  const own = letter === '' ? null : lex.m?.find(([letters]) => letter === undefined || [...letter].every((x) => letters.includes(x)));
  const senses = [...new Set((chapter?.u?.[verse]?.[id] ?? []).flat())].map((n) => lex.s?.[n - 1]?.[0]);
  return {
    transliteration: own?.[6] ?? lex.t,
    gloss: own?.[2] ?? lex.g,
    sense_here: senses.filter(Boolean).length ? senses.filter(Boolean) : undefined,
  };
}

function versesByEnglish(uses, english) {
  const under = new Map();
  for (const { book, c, v, said } of uses) {
    const name = said === null ? 'put another way, or not translated' : english[said][0];
    if (!under.has(name)) under.set(name, []);
    under.get(name).push(`${book} ${c}:${v}`);
  }
  return Object.fromEntries(
    [...under].sort((a, b) => b[1].length - a[1].length).map(([name, places]) => {
      const verses = [...new Set(places)];
      const more = verses.length - VERSES;
      return [`${name} (${places.length})`, verses.slice(0, VERSES).map((v) => v.replace(/^\S+/, bookName)).join('; ') + (more > 0 ? ` and ${more} more verses` : '')];
    })
  );
}

function byBook(uses) {
  const count = {};
  for (const { book } of uses) count[book] = (count[book] ?? 0) + 1;
  return Object.fromEntries(Object.entries(count).sort((a, b) => b[1] - a[1]).map(([book, n]) => [bookName(book), n]));
}

function one(id, letters, lex, evidence, study, near, named) {
  const own = lex.m?.find((m) => m[0] === letters) ?? [letters, lex.l, lex.g, (lex.c?.ot ?? 0) + (lex.c?.nt ?? 0), [], lex.q, lex.t, lex.y];
  const [, headword, meaning, count, , root, transliteration, why] = own;
  const uses = parseUses(study.u);
  const says = Object.fromEntries(evidence.d ?? []);
  // A number's only word has STEPBible's meaning until the author settles it; Brown-Driver-Briggs fills in where several share it.
  // An accepted meaning has a part for each word it settles.
  const weighed = why || lex.y && (!lex.m || lex.g.split('; ').includes(meaning));
  return filled({
    word_id: letters === '-' ? id : [...letters].map((x) => (x === '-' ? id : id + x)).join(', '),
    headword,
    transliteration,
    meaning,
    meaning_from: weighed ? WEIGHED : `${lex.m && says.BDB === meaning && says.STEPBible !== meaning ? 'Brown-Driver-Briggs' : "STEPBible's lexicon"}; ${NOT_YET}`,
    why_this_meaning: lex.m ? why : null,
    uses: count,
    septuagint_uses: lex.c?.lxx,
    rare: count > 0 && count <= RARE ? `${times(count, 'use')}, so there is little to learn it from` : null,
    root: root ? word([root[0], root[1], root[3]]) : null,
    lexicons_say: says,
    what_stands_out: (study.z ?? []).map((line) => line.replace(/\{([HG]\d+) ([^{}]+)\}/g, '$2 ($1)')),
    books: byBook(uses),
    verses_by_english: versesByEnglish(uses, evidence.e ?? []),
    [id[0] === 'H' ? 'greek_for_it' : 'hebrew_behind_it']: mapped(evidence.x, (row) => times(row[3]) + (row[4] ? `; ${row[4]} in the New Testament` : '')),
    quoted_in_the_new_testament: (study.n ?? []).map(([old, later, ...other]) => `${at(later)} takes up ${at(old)}: ${word(other)}`),
    keeps_company_with: mapped(study.c, (row) => `${times(row[3], 'verse')}, first ${at(row[4])}`),
    answered_in_poetry_by: mapped(study.a, (row) => `${times(row[3], 'verse')}, first ${at(row[4])}`),
    who_does_it: mapped(study.by, (row) => row[3]),
    done_to: mapped(study.to, (row) => row[3]),
    what_is_done_with_it: mapped(study.had, (row) => row[3]),
    what_it_does: mapped(study.does, (row) => row[3]),
    others_with_the_same_english: Object.fromEntries((study.w ?? []).map(([english, words]) => [english, words.map(word)])),
    related_words: (evidence.f ?? []).map(word),
    most_at_home_in: PARTS[id[0]][near.p],
    close_words: (near.c ?? []).filter(([n]) => named[n]).map(([n, shared, first, listed, part]) => filled({
      word: named[n],
      verses_they_share: shared,
      first: first ? at(first) : null,
      from: listed ? 'the UBS dictionary' : 'nearness in meaning, by a language model',
      most_at_home_in: PARTS[id[0]][part],
    })),
    opposites: (near.o ?? []).map((n) => named[n]).filter(Boolean),
  });
}

export async function entryOf(data, id, letter = '') {
  const [lex, groups, studies, close] = await Promise.all([data.lexicon(id), data.evidence(id), data.wordStudies(id), data.closeWords(id)]);
  if (!lex || !groups) return null;
  const letters = Object.keys(groups);
  if (letter && !letters.some((own) => own.includes(letter)))
    throw new Error(`No word ${id}${letter}. ${id} has ${letters.map((own) => (own === '-' ? id : `${id}${own}`)).join(', ')}.`);
  const words = await Promise.all(letters.filter((own) => !letter || own.includes(letter)).map(async (own) => {
    const near = close?.[lex.m ? wordId(id, own) : id] ?? {};
    const named = Object.fromEntries(await Promise.all([...(near.c ?? []).map(([n]) => n), ...(near.o ?? [])].map(async (n) => {
      const number = numberOf(n);
      const other = await data.lexicon(number);
      const [, form, meaning] = other?.m?.find(([of]) => of.includes(n.slice(number.length))) ?? [null, other?.l, other?.g];
      return [n, other && word([n.replace('-', ''), form, meaning])];
    })));
    return one(id, own, lex, groups[own], studies?.[own] ?? {}, near, named);
  }));
  return filled({
    strongs: id,
    language: lex.lang,
    part_of_speech: lex.p,
    sharing: words.length > 1 ? `${words.length} unlike words share this number. Say which one a verse has.` : null,
    how_they_are_related: lex.j,
    why_this_meaning: lex.y,
    still_open: lex.d,
    senses: Object.fromEntries(lex.s ?? []),
    words,
    only_the_original_shows: (lex.i ?? []).map(([kind, note, certainty, who]) => ({ kind, note, certainty, who_says: who })),
  });
}

const SIZE = 256;       // of the model's 768 numbers, as meaning_search.py keeps them
const NOTHING_NEAR = 0.63;
const SHOWN = 10;

export async function wordsByMeaning(data, { meaning, language }) {
  const phrase = String(meaning ?? '').trim();
  if (!phrase || phrase.length > settings.longestQuestion)
    throw new Error(`Say the meaning in 1 to ${settings.longestQuestion} letters, e.g. "someone who has lost their husband".`);
  const initial = { hebrew: 'H', greek: 'G', '': '' }[String(language ?? '').trim().toLowerCase()];
  if (initial === undefined) throw new Error('language is "Hebrew" or "Greek".');
  const [numbers, packed, table, lines] = await Promise.all([
    data.numbersOf(phrase).catch((e) => {
      // The day's free allowance is spent, or the model is down or retired.
      console.error('words_by_meaning:', e.code ?? e.name);
      throw new Error("The search by meaning is not answering just now. Look the word up by its Strong's number with word_study, or by a verse with beneath_the_english.");
    }),
    data.bytes('assets/ask/words.bin'),
    data.bytes('assets/ask/words-rows.bin'),
    data.bytes('assets/ask/words-lines.txt'),
  ]);
  const near = nearnessFast(numbers.slice(0, SIZE), new Uint8Array(packed), new Float32Array(table));
  const ends = new Uint32Array(table);
  const kept = [];
  for (let row = 0; row < near.length; row += 1) if (near[row] >= NOTHING_NEAR) kept.push(row);
  kept.sort((a, b) => near[b] - near[a]);
  const words = new Map();
  const text = new TextDecoder();
  for (const row of kept) {
    if (words.size === SHOWN) break;
    const line = text.decode(new Uint8Array(lines, row ? ends[3 * row - 1] : 0, ends[3 * row + 2] - (row ? ends[3 * row - 1] : 0)));
    const [strongs, headword, transliteration, says, uses, english] = JSON.parse(line.split('\n').pop());
    if (strongs.startsWith(initial) && !words.has(strongs))
      words.set(strongs, filled({ strongs, headword, transliteration, meaning: says, uses, nearest_sense: english === says ? '' : english }));
  }
  return {
    words: [...words.values()],
    note: words.size
      ? 'Found by a language model, the nearest first. Each is a lead: open it with word_study before relying on it.'
      : 'No word comes near that. Try saying it another way.',
  };
}
