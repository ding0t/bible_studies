import test from 'node:test';
import assert from 'node:assert/strict';
import { ribbons, ROW, sureness } from './wordPictures.js';

const ends = (path) => path.match(/-?[\d.]+/g).map(Number);

test('a ribbon ends in the middle of its row, as thick as its share', () => {
  const [big, small] = ribbons([30, 10]).map(ends);
  const thick = (p) => p[8] - p[5];
  assert.equal((big[5] + big[8]) / 2, ROW / 2);
  assert.equal((small[5] + small[8]) / 2, 1.5 * ROW);
  assert.ok(Math.abs(thick(big) / thick(small) - 3) < 0.05);
});

test('ribbons leave the word side by side, and one seldom used can still be seen', () => {
  const paths = ribbons([500, 1, 1]).map(ends);
  assert.ok(paths[1][1] >= paths[0][1] + 20);
  assert.ok(paths[1][8] - paths[1][5] >= 1.4);
});

test('how sure it is: doubt comes before rarity, and both before what was weighed', () => {
  const card = { p: 'noun', lang: 'Hebrew', c: { ot: 3 }, y: 'why' };
  assert.equal(sureness({ ...card, d: 'Its size is unknown.' })[0], 'Partly open');
  assert.match(sureness({ ...card, d: 'Its size is unknown.' })[1], /^Its size is unknown\. It stands only three times/);
  assert.equal(sureness(card)[0], 'Rare');
  assert.equal(sureness({ ...card, c: { ot: 40 } })[0], 'Weighed');
  assert.equal(sureness({ p: 'noun', lang: 'Greek', c: { nt: 9, lxx: 2 } })[0], 'From the lexicon');
  assert.equal(sureness({ p: 'name', c: { ot: 1 } }), null);
});
