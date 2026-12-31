/* global Request */
/**
 * The home page's question box: what the Worker takes and gives, and what the page makes of it. Run with:
 * node --test src/utils/questionSearch.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { nearest, readQuestion } from './questionSearch.js';
import settings from './questionSearch.json' with { type: 'json' };

const SITE = 'https://the-way.lewy.au';
const CONTENT = new URL('../../../docs/content/', import.meta.url);
const model = {
  run: async (name, { input }) => ({ name, input, data: [{ embedding: [0.6, -0.8] }] }),
};
const asked = (body, { origin = SITE, method = 'POST' } = {}) =>
  new Request(`${SITE}/ask`, {
    method,
    headers: { origin },
    body: method === 'GET' ? undefined : body,
  });

test('a question comes back as numbers that no cache keeps', async () => {
  const reply = await readQuestion(asked('Can I lose my salvation?'), model);
  assert.deepEqual(await reply.json(), [6000, -8000]);
  assert.equal(reply.headers.get('cache-control'), 'no-store');
});

test('only this site’s own page may ask, and only a question', async () => {
  const status = async (...given) => (await readQuestion(asked(...given), model)).status;
  assert.equal(await status('hello', { origin: 'https://elsewhere.example' }), 403);
  assert.equal(await status('', { method: 'GET' }), 405);
  assert.equal(await status('   '), 400);
  assert.equal(await status('a'.repeat(settings.longestQuestion + 1)), 400);
});

test('when the allowance is spent the reader is told, and the question is not logged', async (t) => {
  const log = t.mock.method(console, 'error', () => {});
  const spent = {
    run: async (_, { input }) => Promise.reject(new Error(`no neurons for ${input[0]}`)),
  };
  assert.equal((await readQuestion(asked('something private'), spent)).status, 503);
  assert.ok(!JSON.stringify(log.mock.calls.map((c) => c.arguments)).includes('private'));
});

test('each study is found once, by its nearest part, and a far one is left out', () => {
  const byte = (a, b) => ((a + 8) << 4) | (b + 8);
  const index = {
    studies: [
      ['/a/', 'A', ''],
      ['/b/', 'B', ''],
      ['/c/', 'C', ''],
    ],
    sections: [
      [0, '', ''],
      [0, 'Near', 'near'],
      [1, '', ''],
      [1, 'Nearer', 'nearer'],
      [2, 'Away', 'away'],
    ],
  };
  const hits = nearest(
    [1, 0],
    index,
    Uint8Array.of(byte(4, 6), byte(6, 3), byte(6, 5), byte(7, 0), byte(-7, 0))
  );
  assert.deepEqual(
    hits.map((h) => [h.url, h.anchor]),
    [
      ['/b/', 'nearer'],
      ['/a/', 'near'],
    ]
  );
});

test('every study it can point to is published, and its numbers are all there', () => {
  const index = JSON.parse(readFileSync(new URL('assets/ask/studies.json', CONTENT)));
  const remedy = 'run question_search.py --export in references/build';
  for (const [url] of index.studies) {
    const page = new URL(`.${url.slice(0, -1)}.md`, CONTENT);
    assert.ok(existsSync(page), `${url} is gone: ${remedy}`);
    assert.ok(
      !/^draft: true/m.test(readFileSync(page, 'utf8').split('---\n')[1]),
      `${url} is a draft: ${remedy}`
    );
  }
  const { length } = readFileSync(new URL('assets/ask/studies.bin', CONTENT));
  assert.equal(length / index.sections.length, 384);
});
