/**
 * Tests for the timeline's period picker and its "Go to" box.
 * Run with: node --test src/utils/periods.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { CHRONOLOGY, loadEvents, loadGenealogyPeople, mergePeopleWithVariant } from './chronology.js';
import {
  ERAS,
  PERIODS,
  TREE_ERAS,
  childrenByParent,
  findPlaces,
  neighbours,
  parseYears,
  peopleByEra,
  periodById,
  periodForHour,
  periodsOf,
} from './periods.js';

const all = {
  people: loadGenealogyPeople(),
  events: loadEvents(),
  undated: CHRONOLOGY.future_sequence.events,
};
const first = (text) => findPlaces(text, all)[0];

test('the eras hold every period once, in the order Earlier and Later walk', () => {
  assert.deepEqual(ERAS.flatMap((e) => periodsOf(e.id)).map((p) => p.id), PERIODS.map((p) => p.id));
  assert.equal(neighbours('week').earlier, null);
  assert.equal(neighbours('crucifixion').later.id, 'death-resurrection');
  assert.equal(neighbours('christ').earlier.id, 'daniel');
  assert.equal(neighbours('millennium').later, null);
});

test('every period the studies link to still exists', () => {
  const content = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../docs/content');
  const ids = new Set();
  for (const f of fs.readdirSync(content, { recursive: true })) {
    if (!f.endsWith('.md')) continue;
    for (const [, id] of fs.readFileSync(path.join(content, f), 'utf8').matchAll(/timeline\/#([a-z0-9-]+)(?![a-z0-9=-])/g))
      ids.add(id);
  }
  assert.ok(ids.size > 5);
  for (const id of ids) assert.ok(periodById(id), `timeline/#${id}`);
});

test('years typed the ways people type them', () => {
  assert.deepEqual(parseYears('1000 BC to AD 100'), { from: -1000, to: 100 });
  assert.deepEqual(parseYears('1000-500 BC'), { from: -1000, to: -500 });
  assert.deepEqual(parseYears('1000 to 500 bc'), { from: -1000, to: -500 });
  assert.deepEqual(parseYears('586 BC'), { from: -626, to: -546, year: -586 });
  assert.deepEqual(parseYears('AD 40'), { from: 1, to: 80, year: 40 }, 'there is no year 0');
  assert.deepEqual(parseYears('AD 100 to 1000 BC'), { backwards: true });
  assert.equal(parseYears('David'), null);
  assert.equal(parseYears('1 Kings 6'), null);
});

test('Go to finds a person, an event, a period and an undated event by name', () => {
  assert.deepEqual([first('david').kind, first('david').id], ['person', 'david']);
  assert.equal(first('the exodus').kind, 'event');
  assert.equal(first('Friday').id, 'crucifixion');
  assert.equal(first('rapture').kind, 'undated');
  assert.equal(first('empty tomb').id, 'empty_tomb', 'the words in another order');
  assert.equal(first('1000 BC to AD 100').kind, 'years');
  assert.deepEqual(findPlaces('zzzz', all), []);
  assert.deepEqual(findPlaces('  ', all), []);
});

test('the family tree puts each person in the era they were born into', () => {
  const people = mergePeopleWithVariant(all.people, 'mt');
  const { eraOf, opens } = peopleByEra(people);
  const expected = { terah: 'beginnings', cainan_gen11: 'beginnings', sarah: 'israel', solomon: 'israel', asa: 'kings', matthan: 'kings', mary: 'jesus', jesus: 'jesus' };
  for (const [id, era] of Object.entries(expected)) assert.equal(eraOf.get(id), era, id);
  for (const era of TREE_ERAS.slice(1)) assert.equal(eraOf.get(opens[era.id]), era.id, era.label);
});

test('the family tree runs unbroken from Adam to Jesus', () => {
  const kids = childrenByParent(all.people);
  const reached = new Set();
  const visit = (id) => {
    reached.add(id);
    for (const k of kids.get(id) ?? []) visit(k.id);
  };
  visit('adam');
  for (const p of all.people) if (p.parent_id) assert.ok(reached.has(p.id), p.id);
  assert.ok(reached.has('jesus'));
});

test('every AD 33 event opens a view that draws it', () => {
  for (const e of CHRONOLOGY.passion_sequence.events) {
    const id = periodForHour(e.at, e.detail);
    const [a, b] = periodById(id).dated;
    assert.ok(e.at >= a && e.at <= b, `${e.id} in ${id}`);
    if (e.detail) assert.notEqual(id, 'passion-week', `${e.id} needs an hour-by-hour view`);
  }
});
