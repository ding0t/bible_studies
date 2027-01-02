/**
 * Tests for the Read page's logic against the exported data. Run with:
 * node --test src/utils/reader.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import {
  chapterCounts, columnsFor, englishSegments, fathersAt, joinedMeaning, layoutBlocks, neighbour, nthUse, parseHash, refCode, toHash, usedIn, wordsOf,
} from './reader.js';
import { parseRef } from './scriptureRefs.js';

const ASSETS = new URL('../../../docs/content/assets/', import.meta.url);
const json = (path) => JSON.parse(readFileSync(new URL(path, ASSETS)));

test('a shared address opens the same page again', () => {
  const state = { ref: { book: 'Isa', c1: 7, v1: 14, c2: 7, v2: 14 }, view: 'time', cols: ['reading', 'lxx'] };
  assert.equal(toHash(state), '#ref=Isa+7:14&view=time&cols=reading,lxx');
  const read = parseHash(toHash(state));
  assert.equal(refCode(read.ref), 'Isa 7:14');
  assert.deepEqual([read.view, read.cols], ['time', ['reading', 'lxx']]);
});

test('a mistyped address still opens a chapter, and Through time needs a verse', () => {
  assert.equal(refCode(parseHash('#ref=Hezekiah 3&view=nonsense').ref), 'Gen 1');
  assert.equal(parseHash('#ref=Hezekiah 3&view=nonsense').view, 'side');
  assert.equal(parseHash('#ref=Isa 7&view=time').view, 'side');
  assert.equal(refCode(parseHash('', { ref: 'John 3' }).ref), 'John 3');
  assert.equal(refCode(parseHash('#ref=Jude 1').ref), 'Jude 1');
  assert.equal(refCode(parseHash('#ref=ps 40').ref), 'Ps 40');
});

test('a passage that runs on into the next chapter opens at its first verse', () => {
  assert.equal(refCode(parseRef('Isaiah 52:13-53:12')), 'Isa 52:13');
  assert.equal(refCode(parseRef('Genesis 11:10-32')), 'Gen 11:10-32');
});

test('the next chapter crosses into the next book and stops at the ends', () => {
  const counts = chapterCounts([['Gen', 1, 31], ['Gen', 50, 26], ['Mal', 4, 6], ['Matt', 28, 20], ['Rev', 22, 21]]);
  const chapters = (book) => counts[book];
  assert.equal(refCode(neighbour('Mal', 4, 1, chapters)), 'Matt 1');
  assert.equal(refCode(neighbour('Matt', 1, -1, chapters)), 'Mal 4');
  assert.equal(neighbour('Gen', 1, -1, chapters), null);
  assert.equal(neighbour('Rev', 22, 1, chapters), null);
});

test('the Septuagint is a column of the Old Testament alone, and the reading translation appears once', () => {
  const translations = { bsb: { quote: true }, web: { quote: true, name: 'World English Bible' }, ult: { quote: false } };
  assert.deepEqual(columnsFor('Isa', 'BSB', translations).map((c) => c.id), ['reading', 'original', 'lxx', 'web']);
  assert.deepEqual(columnsFor('John', 'BSB', translations).map((c) => c.id), ['reading', 'original', 'web']);
});

test('English words find the original word they render, and no word of the verse is lost', () => {
  for (const [book, chapter] of [['Isa', 7], ['Isa', 53], ['Ps', 51], ['John', 1]]) {
    const english = json(`popups/verses/${book}.json`).v[chapter];
    const original = json(`popups/original/${book}/${chapter}.json`).v;
    for (const [verse, text] of Object.entries(english)) {
      const segments = englishSegments(text, wordsOf(original[verse]));
      assert.equal(segments.map((s) => s.text).join(''), text, `${book} ${chapter}:${verse}`);
    }
  }
  const words = wordsOf(json('popups/original/Isa/7.json').v[14]);
  const virgin = englishSegments(json('popups/verses/Isa.json').v[7][14], words).find((s) => s.text === 'the virgin');
  assert.equal(words[virgin.at][1], 'H5959');
});

test("New Testament uses come from both the footnotes and the links", () => {
  const notes = json('popups/verses/Isa.json').n;
  assert.deepEqual(usedIn(notes['53:4']).map((u) => refCode(u.ref)), ['Matt 8:17', '1Pet 2:24']);
  const link = { direction: 'quoted by', method: 'quotation-greek', corroborated: true, english_reference: 'Acts 8:33' };
  const [acts, ...rest] = usedIn(notes['53:8'], [link, { ...link, english_reference: 'Rev 13:2', corroborated: false }]);
  assert.deepEqual([refCode(acts.ref), acts.footnote, acts.shared, rest.length], ['Acts 8:32-33', true, true, 0]);
});

test('fathers are listed oldest first, a place once, chapter-wide notes left out', () => {
  const writings = [{ id: 'b', date: 'about 180' }, { id: 'a', date: 'about 107-117' }];
  const found = fathersAt(
    [[0, '3', '1', 14, null, 'quoted', null], [0, '3', '1', 13, 15, 'compared', 'his words'], [1, '2', null, 14, null, 'quoted', 'x'], [1, '9', null, null, null, 'quoted', 'y']],
    14, writings
  );
  assert.deepEqual(found.map((f) => [f.writing.id, f.words]), [['a', 'x'], ['b', 'his words']]);
});

test('a scroll word is marked as its own only where the Hebrew verse has no such word', () => {
  const own = (chapter, verse, scroll) =>
    json(`witnesses/Isa/${chapter}.json`)[verse].scrolls.find(([name]) => name === scroll)[1].filter((w) => w[2]).map((w) => w[0]);
  assert.deepEqual(own(7, 14, '1Qisaa'), ['יהוה']);
  assert.deepEqual(own(53, 11, '1Qisaa'), ['אור']);
  assert.deepEqual(own(53, 3, '1Qisaa'), []);
});

test('every chapter the index offers has its file', () => {
  for (const [book, chapters] of Object.entries(json('witnesses/index.json'))) {
    assert.deepEqual(readdirSync(new URL(`witnesses/${book}/`, ASSETS)).sort(), chapters.map((c) => `${c}.json`).sort());
  }
});

test('a preposition with its pronoun has a meaning though no lexicon lists it', () => {
  assert.equal(joinedMeaning('לוֹ'), 'to or for him');
  assert.equal(joinedMeaning('לָֽנוּ׃'), 'to or for us');
  assert.equal(joinedMeaning('וּבָהֶ֖ם'), 'in, by or with them');
  assert.equal(joinedMeaning('לכמה'), 'to or for you (plural)');
  assert.equal(joinedMeaning('מֶלֶךְ'), null);
  const none = readdirSync(new URL('popups/original/', ASSETS)).flatMap((book) =>
    readdirSync(new URL(`popups/original/${book}/`, ASSETS)).flatMap((file) =>
      Object.values(json(`popups/original/${book}/${file}`).v).flatMap(wordsOf)
        .filter(([form, id]) => !id && /[א-ת]/.test(form) && !joinedMeaning(form)).map(([form]) => form)));
  assert.ok(none.length < 40, `${none.length} Hebrew words without a meaning: ${[...new Set(none)].join(' ')}`);
});

test('the Read layout loses no letter and breaks where the translation does', () => {
  for (const [book, chapter] of [['Isa', 7], ['Isa', 53], ['Ps', 3], ['Ps', 119], ['John', 1], ['1Chr', 23], ['Matt', 17]]) {
    const { v, f = [] } = json(`popups/verses/${book}.json`);
    const { v: original } = json(`popups/original/${book}/${chapter}.json`);
    const breaks = json(`layout/${book}.json`).c[chapter];
    const verses = Object.entries(v[chapter]).map(([n, text]) => ({
      v: Number(n), segments: f.includes(`${chapter}:${n}`) ? [{ text }] : englishSegments(text, wordsOf(original[n])),
    }));
    const blocks = layoutBlocks(verses, breaks);
    const back = {};
    for (const { pieces = [] } of blocks) for (const { v: n, segments } of pieces) back[n] = (back[n] ?? '') + segments.map((s) => s.text).join('');
    assert.deepEqual(back, Object.fromEntries(Object.entries(v[chapter])), `${book} ${chapter}`);
    assert.equal(blocks.filter((b) => b.heading !== undefined || b.kind === 'b').length, breaks.filter((b) => b.length > 3 || b[2] === 'b').length, `${book} ${chapter} headings and gaps`);
    assert.ok(blocks.every((b) => b.heading !== undefined || b.kind === 'b' || b.pieces.length), `${book} ${chapter} empty block`);
  }
  const isa7 = layoutBlocks([{ v: 10, segments: [{ text: 'Again. ', at: 0 }] }, { v: 11, segments: [{ text: 'Ask' }] }], [[10, 0, 's1', 'The Sign'], [10, 0, 'p']]);
  assert.deepEqual(isa7.map((b) => b.heading ?? b.pieces.map((x) => x.v)), ['The Sign', [10, 11]]);
});

test('two uses of a word in one verse each have their own sense', () => {
  const chapter = json('popups/original/Ezek/37.json');
  const words = wordsOf(chapter.v[9]);
  const sense = (english) => {
    const at = words.findIndex((word) => word[1] === 'H7307' && word[3] === english);
    return chapter.u[9].H7307[nthUse(words, at)];
  };
  assert.deepEqual([sense('winds'), sense('O breath')], [[6], [2]]);
});
