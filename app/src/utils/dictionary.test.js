/**
 * Tests for the Dictionary page's search against the exported index. Run with:
 * node --test src/utils/dictionary.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { byIds, choices, foundBy, markIn, parseHash, parseUses, piecesOf, prepare, search, shardOf, toHash, versesOf, wordId, wordsIn } from './dictionary.js';

const ASSETS = new URL('../../../docs/content/assets/', import.meta.url);
const json = (path) => JSON.parse(readFileSync(new URL(path, ASSETS)));
const ubs = json('dictionary/ubs.json');
const entries = prepare(json('dictionary/index.json'), ubs);
const first = (typed, language) => search(entries, typed, language)[0]?.id;
const near = (typed, id) => search(entries, typed).slice(0, 10).some((e) => e.id === id);

test('a word is found by its number, its letters or its sound', () => {
  assert.equal(first('H2617'), 'H2617a');
  assert.equal(first('g26'), 'G26');
  assert.equal(first('חֶסֶד'), 'H2617a');
  assert.equal(first('αγαπη'), 'G26');
  for (const typed of ['chesed', 'hesed', 'ḥesed']) assert.ok(near(typed, 'H2617a'), typed);
  assert.ok(near('shalom', 'H7965'));
  assert.ok(near('logos', 'G3056'));
});

test('an English word finds the words that mean it, the commonest first', () => {
  assert.deepEqual(search(entries, 'love', 'G').slice(0, 2).map((e) => e.id), ['G25', 'G26']);
  assert.equal(first('peace', 'H'), 'H7965');
  // A meaning only one of a number's words has.
  assert.equal(first('fishing spear'), 'H6767b');
  // The BSB's word for chesed, which no lexicon gives as its meaning.
  assert.equal(first('loving devotion'), 'H2617a');
  assert.ok(near('mercy', 'H2617a'));
  assert.deepEqual(search(entries, 'zzzzqq'), []);
  assert.deepEqual(search(entries, '  '), []);
});

test('an address opens the same word and search again', () => {
  const state = { word: 'H6767b', q: 'cymbals', language: 'H', mark: '', about: 'H001001002001' };
  assert.deepEqual(parseHash(toHash(state)), state);
  assert.equal(parseHash('#word=<b>').word, null);
});

test('every word in the index has its card and its evidence', () => {
  const cards = new Map();
  const load = (path) => cards.get(path) ?? cards.set(path, json(path)).get(path);
  const ids = new Set(entries.map((e) => e.id));
  assert.equal(ids.size, entries.length);
  for (const { id, number, letters } of entries) {
    const card = load(`popups/words/${shardOf(id)}.json`)[number.slice(1)];
    const behind = load(`dictionary/${shardOf(id)}.json`)[number];
    assert.ok(card && behind[letters || Object.keys(behind)[0]], id);
    if (card.m) assert.ok(card.m.every((m) => ids.has(wordId(number, m[0]))), id);
  }
});

test('a word’s uses are read back whole, and stand in verses that exist', () => {
  assert.deepEqual(parseUses({ Gen: '1:1a0 1:21-' }), [{ book: 'Gen', c: 1, v: 1, said: 0, form: 0 }, { book: 'Gen', c: 1, v: 21, said: null, form: null }]);
  const uses = parseUses(json('dictionary/studies/H26.json').H2617.a.u);
  assert.equal(uses.length, 245);
  assert.equal(versesOf(uses).reduce((sum, line) => sum + line.times, 0), 245);
  for (const { book, c, v } of uses) assert.ok(json(`popups/verses/${book}.json`).v[c][v], `${book} ${c}:${v}`);
});

test('the word is marked where the verse says it', () => {
  assert.deepEqual(markIn('For God so loved the world', 'love'), ['For God so ', 'loved', ' the world']);
  assert.deepEqual(markIn('Your loving  devotion endures', 'loving devotion')?.[1], 'loving  devotion');
  assert.equal(markIn('a glove', 'love'), null);
  assert.equal(markIn('He shed it', null), null);
});

test('an article is parted into its references, its Hebrew and its text', () => {
  assert.deepEqual(piecesOf('mercy, חֶסֶד רב in {Ps 23:6};'), [{ text: 'mercy, ' }, { hebrew: 'חֶסֶד רב' }, { text: ' in ' }, { ref: 'Ps 23:6' }, { text: ';' }]);
});

test('a word named in "What stands out" is shown in its own letters', () => {
  const told = json('dictionary/studies/H25.json').H2580['-'].z.find((line) => line.startsWith('Its closest companion'));
  assert.deepEqual(wordsIn(told).slice(0, 2), [{ text: 'Its closest companion is ' }, { id: 'H4672', word: 'מָצָא' }]);
});

test('everyday English finds a word by a sense its meaning leaves out', () => {
  assert.ok(near('patient', 'H750'));
  assert.ok(near('change your mind', 'H5162'));
  const slow = entries.find((e) => e.id === 'H750');
  assert.match(foundBy(slow, 'patient'), /patient/);
  assert.equal(foundBy(slow, slow.meaning), null);
  // "Also" shares its letters with "nose, anger", which is the word that can mean patience.
  assert.ok(!search(entries, 'patience').some((e) => e.id === 'H637'));
});

test('words are chosen by what they are about, and by both the subject and the search', () => {
  const ids = (typed, about, language) => search(entries, typed, language, '', about).map((e) => e.id);
  const animals = ids('', 'animals');
  assert.ok(['H738', 'H7716', 'G721', 'G3023'].every((id) => animals.includes(id)) && !animals.includes('H2617a'));
  assert.ok(ids('lion', 'animals', 'H').includes('H738'));
  const { subjects, open, fields } = choices(entries, ubs, 'H', 'H001001002001');
  assert.equal(subjects.find((s) => s.id === 'animals').count, ids('', 'animals', 'H').length);
  assert.ok(open === 'animals' && fields.every((f) => f.id[0] === 'H' && f.count === ids('', f.id).length));
});

test('words that share a number are each found and opened by themselves', () => {
  const two = prepare([['H8577', 'תַּנִּין', 'tannin', 'serpent; jackal', 26, '', '', '', [['b', 'תַּנִּין', 'tannin', 'serpent', 14, '', ''], ['a', 'תַּן', 'tan', 'jackal', 12, '', '']]]]);
  assert.deepEqual(search(two, 'תן').map((e) => [e.id, e.sound, e.meaning]), [['H8577a', 'tan', 'jackal']]);
  assert.deepEqual(search(two, 'jackal').map((e) => e.id), ['H8577a']);
  assert.deepEqual([search(two, 'H8577').length, search(two, 'h8577a').map((e) => e.id)], [2, ['H8577a']]);
  // A list that knows only the number still has a word to show for it.
  assert.deepEqual([byIds(two).get('H8577').meaning, byIds(two).get('H8577').uses], ['serpent; jackal', 26]);
});
