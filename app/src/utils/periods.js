// The periods the timeline page can show, grouped into the eras its picker lays out in a row, and
// the "Go to" box that finds a period, a person, an event or a stretch of years.

// Each period is a range on the Anno Mundi axis, given either directly or as Gregorian years
// converted through the primary epoch. The two future periods have no date at all: Scripture gives
// their lengths and withholds their start, so they are drawn on their own undated axis.
// Period ids are in shared links and in the studies' own links: rename a label, never an id.
export const PERIODS = [
  // Runs a little past AM 7000 so the open eighth day shows at the end of the week.
  { id: 'week', era: 'whole', short: 'The whole week', label: 'The whole week', hint: 'creation to the new creation', am: [0, 7400] },
  { id: 'creation-flood', era: 'beginnings', short: 'Creation to the Flood', label: 'Creation to the Flood', hint: 'Adam to Noah', am: [0, 1700] },
  { id: 'flood-abraham', era: 'beginnings', short: 'Flood to Abraham', label: 'Flood to Abraham', hint: 'Shem to Terah', am: [1600, 2150] },
  { id: 'patriarchs', era: 'israel', short: 'Patriarchs to the conquest', label: 'Patriarchs to the conquest', hint: 'Abraham, Egypt and the Exodus', am: [2000, 2600] },
  { id: 'conquest-solomon', era: 'israel', short: 'Conquest to Solomon', label: 'Conquest to Solomon', hint: 'the judges and the first kings', am: [2530, 3060] },
  { id: 'kingdom-exile', era: 'kings', short: 'Kingdom, exile and return', label: 'Kingdom, exile and return', hint: '1000 to 500 BC', greg: [-1000, -500] },
  { id: 'between', era: 'kings', short: 'Between the Testaments', label: 'Between the Testaments', hint: '540 BC to the birth of Jesus', greg: [-540, 5] },
  // Daniel's kingdoms: on the Chart view a plate of its own (Nebuchadnezzar's image across time), on
  // the Timeline the years it covers, from the dream to the first century.
  { id: 'daniel', era: 'kings', short: "Daniel's kingdoms", label: "Daniel's kingdoms", hint: 'Babylon to Rome', greg: [-620, 100] },
  { id: 'christ', era: 'jesus', short: 'His life on earth', label: 'When Jesus was on earth', hint: '8 BC to AD 36', greg: [-8, 36] },
  // AD 33, hour by hour: hours from midnight at the start of Saturday 28 March (Julian).
  { id: 'passion-week', era: 'jesus', short: 'Passion week', label: 'Passion week (AD 33)', hint: 'day by day', dated: [42, 222] },
  { id: 'betrayal', era: 'jesus', short: 'Thursday night', label: 'Thursday night: betrayal and trials', hint: 'hour by hour', dated: [137, 153] },
  { id: 'crucifixion', era: 'jesus', short: 'Friday', label: 'Friday: the crucifixion', hint: 'hour by hour', dated: [150, 163] },
  { id: 'death-resurrection', era: 'jesus', short: 'Three days and nights', label: 'Three days and three nights', hint: 'the cross to the empty tomb', dated: [132, 214] },
  { id: 'resurrection', era: 'jesus', short: 'Sunday', label: 'Sunday: the resurrection', hint: 'hour by hour', dated: [195, 217] },
  { id: 'pentecost', era: 'jesus', short: 'To Pentecost', label: 'Passover to Pentecost', hint: 'fifty days', dated: [132, 1404] },
  { id: 'church', era: 'church', short: 'The church age', label: 'The church age', hint: 'Pentecost to now', greg: [25, 2050] },
  // Stages of equal width with their lengths in words, for the order of it all (LastDays.jsx).
  { id: 'last-days', era: 'last', short: 'Step by step', label: 'The last days, step by step', hint: 'seven stages, no dates', future: true },
  { id: 'week70', era: 'last', short: "Daniel's 70th week", label: "Daniel's 70th week (undated)", hint: 'seven years, start hidden', future: [-0.8, 7.6] },
  { id: 'millennium', era: 'last', short: 'The millennium and after', label: 'The millennium and after (undated)', hint: 'a thousand years, start hidden', future: [-15, 1025] },
];

export const ERAS = [
  { id: 'whole', label: 'Whole story', hint: 'creation to new creation', color: '#94a3b8' },
  { id: 'beginnings', label: 'Beginnings', hint: 'Adam to Terah', color: '#94b06d' },
  { id: 'israel', label: 'Israel', hint: 'Abraham to Solomon', color: '#dba63f' },
  { id: 'kings', label: 'Kings and exile', hint: '1000 BC to Jesus', color: '#d0804a' },
  { id: 'jesus', label: 'Jesus', hint: 'birth to Pentecost', color: '#ec6a95' },
  { id: 'church', label: 'Church age', hint: 'Pentecost to now', color: '#6ea6e4' },
  { id: 'last', label: 'Last days', hint: 'order known, day hidden', color: '#ab8be6' },
];

// The family tree runs from Adam to Jesus, so it has the eras that hold people. Each begins at the
// birth of the person named here.
const ERA_OPENS = [
  ['beginnings', 'adam'],
  ['israel', 'abraham'],
  ['kings', 'rehoboam'],
  ['jesus', 'joseph'],
];
const TREE_HINTS = {
  whole: 'Adam to Jesus',
  kings: 'Rehoboam to Jacob, father of Joseph',
  jesus: 'Joseph, Mary and Jesus',
};
export const TREE_ERAS = ERAS.filter(
  (e) => e.id === 'whole' || ERA_OPENS.some(([id]) => id === e.id)
).map((e) => ({ ...e, hint: TREE_HINTS[e.id] ?? e.hint }));

/** Each era's people for the tree: { eraOf: Map(person id -> era id), opens: era id -> first person }. */
export function peopleByEra(people) {
  const born = (id) => people.find((p) => p.id === id)?.zadok_year_born;
  const starts = ERA_OPENS.map(([era, id]) => [era, born(id)]);
  const eraOf = new Map(
    people.map((p) => {
      // Cainan of Luke 3:36 has no year in the Masoretic line; he stands between Arphaxad and Shelah.
      const at = starts.findLast(([, am]) => p.zadok_year_born >= am);
      return [p.id, at ? at[0] : 'beginnings'];
    })
  );
  return { eraOf, opens: Object.fromEntries(ERA_OPENS) };
}

/**
 * Father id -> children, read from each person's own `parent_id`. A record's `children` list also
 * names people who have no record, and one wrong id there (Methuselah's son, "lamech") used to end
 * the tree before Noah.
 */
export function childrenByParent(people) {
  const out = new Map();
  for (const p of people) {
    if (!p.parent_id) continue;
    if (!out.has(p.parent_id)) out.set(p.parent_id, []);
    out.get(p.parent_id).push(p);
  }
  return out;
}

export const periodById = (id) => PERIODS.find((p) => p.id === id);
export const periodsOf = (eraId) => PERIODS.filter((p) => p.era === eraId);

export function neighbours(id) {
  const i = PERIODS.findIndex((p) => p.id === id);
  return { earlier: PERIODS[i - 1] ?? null, later: i < 0 ? null : (PERIODS[i + 1] ?? null) };
}

// The AD 33 view that shows an event: the closest one for a detail, which only the hour-by-hour views
// draw, and the week or the fifty days for the rest.
const HOURLY = ['betrayal', 'crucifixion', 'resurrection'];
export function periodForHour(hour, detail) {
  const holds = (id) => {
    const [a, b] = periodById(id).dated;
    return hour >= a && hour <= b;
  };
  return (detail ? HOURLY : ['passion-week']).find(holds) ?? (detail ? 'passion-week' : 'pentecost');
}

// "1000 BC", "AD 33", "33", "-1000" -> signed Gregorian year (no year zero), or null.
export function parseGregorian(text) {
  const t = String(text).trim().toUpperCase();
  const m = t.match(/^(AD\s*)?(-?\d+)\s*(BC|BCE|AD|CE)?$/);
  if (!m) return null;
  let n = parseInt(m[2], 10);
  if (m[3] === 'BC' || m[3] === 'BCE') n = -Math.abs(n);
  return n === 0 ? null : n;
}

// Years around a single year typed on its own.
const AROUND = 40;

// "1000 BC to AD 100", "1000-500 BC", "586 BC" -> { from, to }, or null. { backwards } when the later
// year comes first. In "1000 to 500 BC" the first year takes the second one's BC.
export function parseYears(text) {
  const single = parseGregorian(text);
  if (single != null) {
    const step = (y) => (y === 0 ? 1 : y);
    return { from: step(single - AROUND), to: step(single + AROUND), year: single };
  }
  const m = String(text).trim().match(/^(.*\d.*?)\s*(?:\bto\b|–|—|-)\s*(.*\d.*)$/i);
  if (!m) return null;
  const to = parseGregorian(m[2]);
  let from = parseGregorian(m[1]);
  if (from == null || to == null) return null;
  if (/^\d+$/.test(m[1].trim()) && to < 0) from = -from;
  return from < to ? { from, to } : { backwards: true };
}

const fold = (s) =>
  String(s ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[\u2018\u2019\u02bc]/g, "'")
    .toLowerCase();

// 0 the whole name, 1 its start, 2 the start of a word in it, 3 anywhere, 4 every word but in another
// order ("empty tomb" for "The tomb found empty"), -1 no match.
function rank(name, q) {
  const n = fold(name);
  const i = n.indexOf(q);
  if (i < 0) {
    const words = q.split(/\s+/);
    return words.length > 1 && words.every((w) => n.includes(w)) ? 4 : -1;
  }
  if (n === q) return 0;
  if (i === 0) return 1;
  return /[^a-z0-9]/.test(n[i - 1]) ? 2 : 3;
}

const LIMIT = 8;

/**
 * What the "Go to" box offers for some typed text: [{ kind, id, label, item }], best first.
 * Years come first; then periods, people and events by how well their names match.
 */
export function findPlaces(text, { people = [], events = [], undated = [] } = {}) {
  const q = fold(text).trim();
  if (!q) return [];
  const years = parseYears(text);
  if (years) return [{ kind: years.backwards ? 'backwards' : 'years', id: 'years', item: years }];
  if (q.length < 2 && !/[^a-z0-9]/.test(q)) return [];
  const found = [];
  const add = (kind, order, id, label, item, names) => {
    const ranks = names.map((n) => rank(n, q)).filter((r) => r >= 0);
    if (ranks.length) found.push({ kind, id, label, item, score: Math.min(...ranks), order });
  };
  for (const p of PERIODS) add('period', 0, p.id, p.label, p, [p.label, p.short]);
  for (const p of people)
    add('person', 1, p.id, p.name, p, [p.name, p.name_transliteration, p.name_hebrew].filter(Boolean));
  for (const e of events) if (e.am != null) add('event', 2, e.id, e.label, e, [e.label]);
  for (const e of undated) add('undated', 3, e.id, e.label, e, [e.label]);
  found.sort((a, b) => a.score - b.score || a.order - b.order);
  return found.slice(0, LIMIT).map(({ kind, id, label, item }) => ({ kind, id, label, item }));
}
