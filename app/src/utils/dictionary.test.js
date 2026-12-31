/**
 * Tests for the Dictionary page's search against the exported index. Run with:
 * node --test src/utils/dictionary.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { markIn, parseHash, parseUses, piecesOf, prepare, search, shardOf, toHash, versesOf, wordsIn } from './dictionary.js';

const ASSETS = new URL('../../../docs/content/assets/', import.meta.url);
const json = (path) => JSON.parse(readFileSync(new URL(path, ASSETS)));
const entries = prepare(json('dictionary/index.json'));
const first = (typed, language) => search(entries, typed, language)[0]?.id;
const near = (typed, id) => search(entries, typed).slice(0, 10).some((e) => e.id === id);

test('a word is found by its number, its letters or its sound', () => {
  assert.equal(first('H2617'), 'H2617');
  assert.equal(first('g26'), 'G26');
  assert.equal(first('חֶסֶד'), 'H2617');
  assert.equal(first('αγαπη'), 'G26');
  for (const typed of ['chesed', 'hesed', 'ḥesed']) assert.ok(near(typed, 'H2617'), typed);
  assert.ok(near('shalom', 'H7965'));
  assert.ok(near('logos', 'G3056'));
});

test('an English word finds the words that mean it, the commonest first', () => {
  assert.deepEqual(search(entries, 'love', 'G').slice(0, 2).map((e) => e.id), ['G25', 'G26']);
  assert.equal(first('peace', 'H'), 'H7965');
  // A meaning only one of a number's words has.
  assert.ok(near('fishing spear', 'H6767'));
  // The BSB's word for chesed, which no lexicon gives as its meaning.
  assert.equal(first('loving devotion'), 'H2617');
  assert.ok(near('mercy', 'H2617'));
  assert.deepEqual(search(entries, 'zzzzqq'), []);
  assert.deepEqual(search(entries, '  '), []);
});

test('an address opens the same word and search again', () => {
  const state = { word: 'H6767', q: 'cymbals', language: 'H', mark: '' };
  assert.deepEqual(parseHash(toHash(state)), state);
  assert.equal(parseHash('#word=<b>').word, null);
});

test('every word in the index has its card and its evidence', () => {
  const cards = new Map();
  const load = (path) => cards.get(path) ?? cards.set(path, json(path)).get(path);
  for (const { id } of entries) {
    const card = load(`popups/words/${shardOf(id)}.json`)[id.slice(1)];
    const behind = load(`dictionary/${shardOf(id)}.json`)[id];
    assert.ok(card && behind, id);
    if (card.m) assert.deepEqual(card.m.map(([letters]) => letters).sort(), Object.keys(behind).sort(), id);
  }
});

test('a word’s uses are read back whole, and stand in verses that exist', () => {
  assert.deepEqual(parseUses({ Gen: '1:1a0 1:21-' }), [{ book: 'Gen', c: 1, v: 1, said: 0, form: 0 }, { book: 'Gen', c: 1, v: 21, said: null, form: null }]);
  const uses = parseUses(json('dictionary/studies/H26.json').H2617['a-'].u);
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
