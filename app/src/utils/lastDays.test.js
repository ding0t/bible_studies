/**
 * Tests for the step-by-step last days. Run with: node --test src/utils/lastDays.test.js
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { CHRONOLOGY } from './chronology.js';
import { PRINT, THREADS, heightAt, journeyPaths, journeyStops, printLists, stageStudies, wrapText } from './lastDays.js';

const future = CHRONOLOGY.future_sequence;
const stops = journeyStops(future);
const at = (id) => stops.findIndex((s) => s.event.id === id);

test('every undated event is reachable: in one stage, or on the measured week', () => {
  const ids = future.scenes.flatMap((s) => s.events);
  assert.equal(new Set(ids).size, ids.length, 'no event stands in two stages');
  for (const e of future.events)
    assert.ok(ids.includes(e.id) || (e.detail && e.at != null), `${e.id} has a place`);
  for (const s of stops) assert.ok(s.event.verse && s.event.study_label, `${s.event.id} has its verse and study`);
});

test('the order is the one Scripture gives', () => {
  const order = ['betrothed', 'rapture', 'covenant', 'abomination', 'marriage_of_lamb', 'second_coming',
    'bride_returns', 'satan_bound', 'millennium', 'satan_released', 'great_white_throne', 'new_creation', 'eighth_day'];
  const places = order.map(at);
  assert.ok(places.every((p) => p >= 0));
  assert.deepEqual(places, [...places].sort((a, b) => a - b));
});

test('measured events never run backwards along the steps, stage by stage', () => {
  const byId = new Map(future.events.map((e) => [e.id, e]));
  const firsts = future.scenes.map((s) => Math.min(...s.events.map((id) => byId.get(id).at ?? Infinity)));
  const measured = firsts.filter(Number.isFinite);
  assert.deepEqual(measured, [...measured].sort((a, b) => a - b));
});

test('each line stands where Scripture puts its people', () => {
  const line = Object.fromEntries(THREADS.map((t) => [t.id, t.points]));
  const { points } = journeyPaths(stops);
  assert.ok(points[at('marriage_of_lamb')].y < 100, 'the marriage is announced in heaven (Revelation 19:6-7)');
  assert.ok(points[at('bride_returns')].y > points[at('marriage_of_lamb')].y, 'the Bride comes down with Him (Revelation 19:14)');
  assert.ok(points[at('second_coming')].y > 100, 'the Lord comes to the earth');
  assert.ok(points[at('satan_bound')].y > 228, 'the dragon is in the pit (Revelation 20:3)');
  assert.ok(heightAt(line.dragon, 330) < 100 && heightAt(line.dragon, 430) > 100, 'he falls from heaven in the week (Revelation 12:9)');
  assert.ok(line.dragon.at(-1)[0] < 900, 'he has no line in the new creation');
});

test('every study a stage links to is a published page', () => {
  for (const [i, s] of future.scenes.entries()) {
    const links = [...stageStudies(i, stops).map((l) => l.ref), ...THREADS.map((t) => s.threads[t.id].study_ref)];
    for (const ref of links) {
      const page = new URL(`../../../docs/content/${ref.split('#')[0]}.md`, import.meta.url);
      assert.ok(!/^draft: true/m.test(fs.readFileSync(page, 'utf8')), ref);
    }
  }
});

test('every step that names a picture has one drawn', () => {
  const sprites = fs.readFileSync(new URL('../../../docs/content/assets/chart/sprites.svg', import.meta.url), 'utf8');
  for (const { event } of stops)
    if (event.picture) assert.ok(sprites.includes(`id="v-${event.picture}"`), event.picture);
  const bare = stops.filter(({ event }) => !sprites.includes(`id="v-${event.picture ?? event.id}"`)).map((s) => s.event.id);
  assert.deepEqual(bare, ['days_1290', 'days_1335'], 'Daniel does not say what the extra days hold, so nothing is drawn');
});

test('the printed sheet names every step inside its own band', () => {
  const lists = printLists(stops, future.scenes);
  assert.deepEqual(lists.flat().map((i) => i.number), stops.map((_, i) => i + 1));
  for (const item of lists.flat())
    assert.ok(item.bottom <= PRINT.listEnd, `${item.event.id} ends at ${item.bottom.toFixed(1)} mm`);
  const rowH = (PRINT.threadsEnd - PRINT.threads) / THREADS.length;
  for (const s of future.scenes)
    for (const t of THREADS) {
      const lines = wrapText(s.threads[t.id].text, PRINT.col - 1.5, PRINT.text).length;
      assert.ok(5.2 + (lines - 1) * PRINT.textLead < rowH, `${s.id} ${t.id}: ${lines} lines`);
    }
});
