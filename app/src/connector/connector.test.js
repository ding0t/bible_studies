/* global Request, ReadableStream, TextEncoder */
// The connector against a built site: run after `mkdocs build`, with CONNECTOR_SITE naming the
// site directory (the deploy workflow's "Test connector" step). It reads the same files the Worker
// reads through its ASSETS binding, so a missing export or a renamed field fails here, not live.

import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { test } from 'node:test';

import { closest } from '../utils/meaningSearch.js';
import { createData } from './data.js';
import { resolve } from './fathers.js';
import { handleHttp, handleMessage, MAX_BATCH, MAX_BYTES, TOOLS } from './server.js';

const SITE = process.env.CONNECTOR_SITE ?? join(import.meta.dirname, '../../../site');
const bytes = async (path) => new Uint8Array(await readFile(join(SITE, path))).buffer;
// The model is not here to ask, so a phrase gets the numbers of the widow's own sense.
const numbersOf = async () => {
  const { senses, size } = JSON.parse(await readFile(join(SITE, 'assets/ask/words.json'), 'utf8'));
  const at = (senses.findIndex(([id]) => id === 'H490') * size) / 2;
  const own = new Uint8Array(await bytes('assets/ask/words.bin')).subarray(at, at + size / 2);
  return [...[...own].flatMap((byte) => [(byte >> 4) - 8, (byte & 15) - 8]), ...Array(512).fill(9)];
};
const data = createData((path) => readFile(join(SITE, path), 'utf8').catch(() => null), {
  fetchBytes: bytes,
  numbersOf,
});

async function rpc(method, params = {}) {
  const response = await handleMessage(data, { jsonrpc: '2.0', id: 1, method, params });
  assert.ok(response.result, JSON.stringify(response.error));
  return response.result;
}

async function call(name, args = {}) {
  const response = await handleMessage(data, {
    jsonrpc: '2.0',
    id: 1,
    method: 'tools/call',
    params: { name, arguments: args },
  });
  assert.ok(response.result, JSON.stringify(response.error));
  const text = response.result.content[0].text;
  assert.ok(!response.result.isError, text);
  return JSON.parse(text);
}

test('initialize leads with the gospel', async () => {
  const { result } = await handleMessage(data, {
    jsonrpc: '2.0',
    id: 1,
    method: 'initialize',
    params: { protocolVersion: '2025-06-18' },
  });
  assert.equal(result.protocolVersion, '2025-06-18');
  assert.match(result.instructions, /^The gospel:/);
  assert.equal(TOOLS[0].name, 'the_gospel');
});

test('the gospel quotes every verse it cites', async () => {
  const gospel = await call('the_gospel');
  assert.match(gospel.the_gospel, /Romans 3:23/);
  assert.ok(gospel.the_verses_it_rests_on.length >= 4);
  for (const v of gospel.the_verses_it_rests_on) assert.ok(v.text && v.translation, v.reference);
});

test("a question in a reader's words finds the study that answers it", async () => {
  const { results } = await call('search_studies', { query: 'How can I be sure I am saved?' });
  assert.equal(results[0].title, 'Assurance of Salvation');
});

test('a word only in the body of a study finds it, and the section', async () => {
  const { results } = await call('search_studies', { query: 'Tartarus' });
  assert.equal(results[0].title, 'At Home with the Lord');
  assert.match(results[0].best_sections[0].section, /Tartarus/);
  assert.match(results[0].best_sections[0].url, /#/);
});

test('a word the site never uses is reported, not stretched to fit', async () => {
  const result = await call('search_studies', { query: 'what does the bible say about tattoos' });
  assert.deepEqual(result.words_not_on_the_site, ['tattoos']);
});

test('beneath the English of John 21:15 is agapao', async () => {
  const { verses } = await call('beneath_the_english', { reference: 'john 21:15' });
  const love = verses[0].words.find((w) => /love/.test(w.english));
  assert.equal(love.strongs, 'G25');
});

test('John 21:15-17 shows two Greek words behind "love"', async () => {
  const result = await call('hidden_distinctions', { reference: 'John 21:15-17' });
  const love = result.one_english_word_for_several_original_words.find((d) => d.english === 'love');
  const ids = love.original_words.map((w) => w.strongs).sort();
  assert.deepEqual(ids, ['G25', 'G5368']);
});

test('a word study counts and lists occurrences', async () => {
  const { words } = await call('word_study', { strongs: 'G2894' });
  assert.equal(words[0].headword.normalize('NFC'), 'κόφινος'.normalize('NFC'));
  assert.ok(words[0].uses >= 6);
  assert.match(Object.values(words[0].verses_by_english).join(), /Matthew 14:20/);
});

test('words that share a number are told apart, each with its own verses', async () => {
  const { words, why_this_meaning: why } = await call('word_study', { strongs: 'H8577' });
  const [monster, jackal] = words;
  assert.match(jackal.meaning, /^jackal/);
  assert.match(Object.values(jackal.verses_by_english).join(), /Micah 1:8/);
  assert.match(Object.values(monster.verses_by_english).join(), /Genesis 1:21/);
  assert.match(monster.meaning_from, /^this site/);
  assert.ok(why ?? monster.why_this_meaning);
  const alone = await call('word_study', { strongs: 'H8577a' });
  assert.deepEqual(alone.words.map((w) => w.word_id), ['H8577a']);
});

test('a verse names the word it has, where unlike words share the number', async () => {
  const chesed = async (reference) =>
    (await call('beneath_the_english', { reference })).verses[0].words.find((w) => w.strongs === 'H2617');
  assert.equal((await chesed('Proverbs 14:34')).gloss, 'disgrace');
  assert.match((await chesed('Psalm 136:1')).gloss, /^loving devotion/);
  assert.doesNotMatch((await chesed('Psalm 136:1')).gloss, /disgrace/);
});

test('words are found by meaning, in the language asked for, just as the Dictionary page finds them', async () => {
  const { words } = await call('words_by_meaning', { meaning: 'someone who has lost their husband' });
  assert.equal(words[0].strongs, 'H490');
  assert.equal(words[0].meaning, 'widow');
  const page = closest(
    await numbersOf(),
    JSON.parse(await readFile(join(SITE, 'assets/ask/words.json'), 'utf8')),
    new Uint8Array(await bytes('assets/ask/words.bin'))
  );
  assert.deepEqual(words.map((w) => w.strongs), page.slice(0, 10).map((w) => w.id));
  const greek = await call('words_by_meaning', { meaning: 'a widow', language: 'Greek' });
  assert.ok(greek.words.length && greek.words.every((w) => w.strongs[0] === 'G'));
});

test('a meaning nobody has weighed is credited to its lexicon', async () => {
  const { words } = await call('word_study', { strongs: 'H1' });
  assert.match(words[0].meaning_from, /^STEPBible/);
});

test('Hebrews 10:5 traces to Psalm 40', async () => {
  const { verses } = await call('quotation_trace', { reference: 'Hebrews 10:5' });
  assert.ok(verses[0].links.some((l) => /Psalms? 40:6/.test(l.english_reference ?? '')));
});

test('English Joel 2:28 is Hebrew Joel 3:1', async () => {
  const { verses } = await call('read_passage', { reference: 'Joel 2:28' });
  assert.equal(verses[0].numbered_elsewhere_as.masoretic, 'Joel 3:1');
});

test('a person carries both calendars and contemporaries', async () => {
  const shem = await call('person', { name: 'Shem' });
  assert.ok(shem.alive_at_the_same_time.some((p) => p.name === 'Abraham'));
});

test('years convert both ways on the site epoch', async () => {
  assert.equal((await call('convert_year', { year: 'AD 1' })).am, 3959);
  assert.equal((await call('convert_year', { year: 'AM 2513' })).year, '1446 BC');
});

test('a traditional grammar name finds the article under its tag name', async () => {
  const waw = await call('hebrew_grammar', { topic: 'waw consecutive' });
  assert.equal(waw.article.title, 'Verb Sequential Imperfect');
  assert.equal(
    (await call('hebrew_grammar', { topic: 'weqatal' })).article.title,
    'Verb Sequential Perfect'
  );
});

test('a study skill is served as a prompt, written for these tools', async () => {
  const { result } = await handleMessage(data, {
    jsonrpc: '2.0',
    id: 1,
    method: 'prompts/get',
    params: { name: 'develop_bible_study', arguments: { passage_or_topic: 'Ezekiel 9' } },
  });
  const text = result.messages[0].content.text;
  assert.match(text, /^Work on: Ezekiel 9/);
  assert.match(text, /# Study a passage/);
  assert.doesNotMatch(text, /undefined|^name:/m);
});

test('every skill the connector lists can be read', async () => {
  for (const { uri } of (await rpc('resources/list')).resources) {
    const { contents } = await rpc('resources/read', { uri });
    assert.ok(contents[0].text?.length > 200, uri);
  }
});

const check = async (...quotations) =>
  (
    await call('check_quotations', {
      quotations: quotations.map(([reference, text, translation]) => ({
        reference,
        text,
        translation,
      })),
    })
  ).results;

test('a quotation in the words of its verse matches, in part, with an ellipsis or an added word', async () => {
  const results = await check(
    ['John 3:16', 'For God so loved the world that He gave His one and only Son', 'BSB'],
    ['John 3:16', '“God so loved the world … shall not perish but have eternal life.”', 'BSB'],
    [
      'Romans 5:8',
      'God proves His love for us in this: While we were still sinners, Christ died [in our place]',
      'Berean Standard Bible',
    ],
    ['Romans 16:25', 'Now to Him who is able to strengthen you by my gospel', 'BSB']
  );
  for (const r of results.slice(0, 2)) assert.equal(r.result, 'match', JSON.stringify(r));
  assert.equal(results[2].result, 'match', JSON.stringify(results[2]));
  assert.equal(results[3].result, 'match', JSON.stringify(results[3]));
});

test('one changed word is found, and the right text given', async () => {
  const [r] = await check([
    'John 3:16',
    'For God so loved the world that He sent His one and only Son',
    'BSB',
  ]);
  assert.equal(r.result, 'wording_differs');
  assert.deepEqual(r.differences, [{ quoted: 'sent', text_has: 'gave' }]);
  assert.match(
    r.correct_text.text,
    /^For God so loved the world that He gave His one and only Son/
  );
});

test('words left out without an ellipsis are found', async () => {
  const [r] = await check(['Genesis 1:1', 'In the beginning God created the earth', 'BSB']);
  assert.equal(r.result, 'wording_differs');
  assert.match(r.differences[0].text_has, /heavens/);
});

test('right words under the wrong name or the wrong verse are told apart', async () => {
  const kjv = 'whosoever believeth in him should not perish, but have everlasting life';
  const [name, verse] = await check(['John 3:16', kjv, 'BSB'], ['John 3:17', kjv, 'KJV']);
  assert.equal(name.result, 'another_translation');
  assert.match(name.say, /KJV/);
  assert.equal(verse.result, 'another_verse');
  assert.equal(verse.correct_reference, 'John 3:16');
});

test('a translation not held is never called checked', async () => {
  const [r] = await check(['John 6:34', 'Sir, give us this bread always.', 'ESV']);
  assert.equal(r.result, 'translation_not_held');
  assert.ok(r.correct_text.text);
});

test('one bad reference does not lose the rest of the batch', async () => {
  const results = await check(
    ['Hezekiah 4:1', 'God helps those who help themselves'],
    ['Psalm 23:1', 'The Lord is my shepherd', 'BSB'],
    ['John 3:16, 18', 'Whoever believes in Him is not condemned', 'BSB']
  );
  assert.deepEqual(
    results.map((r) => r.result),
    ['unreadable_reference', 'match', 'match']
  );
  assert.match(results[1].capitals, /LORD/);
});

test('the doxology of Romans is read at 16:25, and its missing Greek is said', async () => {
  const passage = await call('read_passage', {
    reference: 'Romans 16:25',
    translations: ['kjv', 'bsb'],
  });
  assert.match(passage.verses[0].kjv, /stablish/);
  assert.equal(passage.verses[0].numbered_elsewhere_as.web, 'Romans 14:24');
  assert.match(passage.not_in_the_greek_text, /Romans 16:25/);
});

test("the United Bible Societies' domain codes are not served", async () => {
  const { verses } = await call('original_words', { reference: 'John 3:16' });
  assert.ok(verses[0].words[0].class, 'the fields after the one removed still line up');
  assert.doesNotMatch(JSON.stringify(verses), /domain/);
});

test('a father is found by his citation, however it is written', async () => {
  const citations = JSON.parse(
    await readFile(join(import.meta.dirname, 'fathers_citations.json'), 'utf8')
  );
  const writings = await data.fathers();
  for (const [citation, id, kind, numbers] of citations) {
    if (!id) assert.throws(() => resolve(writings, citation), Error, citation);
    else {
      const read = resolve(writings, citation);
      assert.deepEqual([read.writing.id, read.kind ?? '', read.numbers], [id, kind, numbers]);
    }
  }
});

test('a father is read with his date, his Greek and any doubt about who wrote it', async () => {
  const ignatius = await call('read_father', { citation: 'Ignatius, Smyrnaeans 7.1' });
  assert.match(ignatius.date, /107/);
  assert.match(ignatius.sections[0].text, /the Eucharist is the flesh of our Saviour/);
  assert.match(ignatius.sections[0].greek, /σάρκα/);
  assert.match(ignatius.how_to_use, /not Scripture/);
  assert.match(
    (await call('read_father', { citation: '2 Clement 1' })).authorship,
    /did not write/
  );
  const contents = await call('read_father', { citation: 'Irenaeus' });
  assert.ok(contents.contents.length > 150);
});

test('the fathers are found by a verse and by their words', async () => {
  const { places } = await call('fathers_on_passage', { reference: 'Matthew 28:19' });
  assert.ok(places.some((p) => p.citation === 'Didache 7'));
  const none = await call('fathers_on_passage', { reference: 'Philemon 3' });
  assert.equal(none.found, 0);
  assert.match(none.next, /does not show/);
  const { results } = await call('search_fathers', { query: 'eucharist flesh of our Saviour' });
  assert.equal(results[0].citation, 'Ignatius, To the Smyrnaeans 7.1');
  const only = await call('search_fathers', { query: 'Antichrist', writer: 'Irenaeus' });
  assert.ok(only.results.every((r) => r.citation.startsWith('Irenaeus')));
});

test("a father's words are checked as his, and a verse as Scripture", async () => {
  const flesh = 'the Eucharist is the flesh of our Saviour Jesus Christ';
  const [right, changed, place, paul] = await check(
    ['Ignatius, Smyrnaeans 7.1', flesh],
    ['Ignatius, Smyrnaeans 7.1', flesh.replace('is the flesh', 'means the flesh')],
    ['Ignatius, Smyrnaeans 7.2', flesh],
    ['Ephesians 2:8', 'For it is by grace you have been saved through faith', 'BSB']
  );
  assert.equal(right.result, 'match');
  assert.match(right.say, /Lake/);
  assert.deepEqual(changed.differences, [{ quoted: 'means', text_has: 'is' }]);
  assert.equal(place.correct_reference, 'Ignatius, To the Smyrnaeans 7.1');
  assert.equal(paul.result, 'match');
  assert.equal(paul.early_writing, undefined);
});

test('a bad reference is a tool error, not a protocol error', async () => {
  const response = await handleMessage(data, {
    jsonrpc: '2.0',
    id: 1,
    method: 'tools/call',
    params: { name: 'read_passage', arguments: { reference: 'Hezekiah 4:1' } },
  });
  assert.equal(response.result.isError, true);
});

const post = (body) =>
  handleHttp(new Request('https://the-way.lewy.au/mcp', { method: 'POST', body }), data);
const ping = { jsonrpc: '2.0', id: 1, method: 'ping' };

test('a request over the size limit is refused, whatever its header says', async () => {
  const padded = (size) => JSON.stringify(ping).padEnd(size);
  assert.equal((await post(padded(MAX_BYTES))).status, 200);
  assert.equal((await post(padded(MAX_BYTES + 1))).status, 413);

  const chunk = new TextEncoder().encode(' '.repeat(1024));
  let left = 1000;
  const body = new ReadableStream({
    pull: (controller) => (left-- ? controller.enqueue(chunk) : controller.close()),
  });
  const streamed = new Request('https://the-way.lewy.au/mcp', {
    method: 'POST',
    body,
    duplex: 'half',
  });
  assert.equal((await handleHttp(streamed, data)).status, 413);
  assert.equal(left, -1, 'the body was not read to its end');
});

test('a batch is answered up to its limit and refused past it', async () => {
  const batch = (n) => JSON.stringify(Array.from({ length: n }, (_, id) => ({ ...ping, id })));
  const answered = await post(batch(MAX_BATCH));
  assert.equal((await answered.json()).length, MAX_BATCH);
  const refused = await post(batch(MAX_BATCH + 1));
  assert.equal(refused.status, 400);
  assert.match((await refused.json()).error.message, /at most 10 messages/);
});

test('too many words for one check, or one search, says how many are allowed', async () => {
  const long = Array(550).fill('word').join(' ');
  const check = await rpc('tools/call', {
    name: 'check_quotations',
    arguments: { quotations: Array(3).fill({ reference: 'John 3:16', text: long }) },
  });
  assert.ok(check.isError);
  assert.match(check.content[0].text, /at most 1500 words/);
  const query = Array.from({ length: 40 }, (_, i) => `w${i}x`).join(' ');
  const search = await rpc('tools/call', { name: 'search_studies', arguments: { query } });
  assert.ok(search.isError);
  assert.match(search.content[0].text, /at most 30 words/);
});
