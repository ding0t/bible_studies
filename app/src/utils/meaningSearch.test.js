/**
 * The Dictionary's search by meaning, on the files it reads. Run with: node --test src/utils/meaningSearch.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { prepare } from './dictionary.js';
import { closest } from './meaningSearch.js';

const ASSETS = new URL('../../../docs/content/assets/', import.meta.url);
const read = (path) => readFileSync(new URL(path, ASSETS));
const index = JSON.parse(read('ask/words.json'));
const packed = new Uint8Array(read('ask/words.bin'));

test('every sense has its numbers, and its word is in the dictionary', () => {
  assert.equal(packed.length, (index.senses.length * index.size) / 2);
  const words = new Set(prepare(JSON.parse(read('dictionary/index.json'))).map(({ id }) => id));
  assert.deepEqual(index.senses.filter(([id]) => !words.has(id)), []);
});

test('a phrase with a sense\'s own numbers finds that word first, once', () => {
  const at = index.senses.findIndex(([id]) => id === 'H490');     // a widow
  const own = [...packed.subarray((at * index.size) / 2, ((at + 1) * index.size) / 2)].flatMap((byte) => [(byte >> 4) - 8, (byte & 15) - 8]);
  const found = closest([...own, ...Array(512).fill(9)], index, packed);     // the model gives 768 numbers, and the rest are left
  assert.equal(found[0].id, 'H490');
  assert.equal(new Set(found.map((f) => f.id)).size, found.length);
});

test('a phrase that is near nothing finds nothing', () => {
  const few = { size: 2, nothingNear: 0.63, senses: [['H1', 'father', 0]] };
  assert.deepEqual(closest([-1, 0], few, new Uint8Array([(15 << 4) | 8])), []);
});
