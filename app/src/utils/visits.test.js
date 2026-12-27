import test from 'node:test';
import assert from 'node:assert/strict';
import { describeVisit, recordVisit } from './visits.js';

function browser() {
  const kept = new Map();
  let made = 0;
  return (path, today, more = {}) =>
    describeVisit({
      path,
      today,
      search: '',
      referrer: '',
      random: () => `0000000${++made}`,
      storage: { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) },
      ...more,
    });
}

test('one code for a day, a fresh one the next, and the reader is then returning', () => {
  const visit = browser();
  const first = visit('/', '2026-12-27');
  const second = visit('/timeline/', '2026-12-27');
  const nextDay = visit('/', '2026-12-28');
  assert.equal(first.reader, 'new');
  assert.equal(second.code, first.code);
  assert.notEqual(nextDay.code, first.code);
  assert.equal(nextDay.reader, 'returning');
});

test('?me=1 marks the author until ?me=0', () => {
  const visit = browser();
  assert.equal(visit('/', '2026-12-27', { search: '?me=1' }).reader, 'owner');
  assert.equal(visit('/timeline/', '2026-12-29').reader, 'owner');
  assert.equal(visit('/', '2026-12-29', { search: '?me=0' }).reader, 'returning');
});

test('youth pages, a privacy signal and blocked storage give a view with no code', () => {
  assert.equal(browser()('/youth/adopted/', '2026-12-27').code, '');
  assert.equal(browser()('/', '2026-12-27', { privacy: true }).code, '');
  assert.deepEqual(
    browser()('/', '2026-12-27', { storage: undefined, referrer: 'https://www.facebook.com/x' }),
    {
      path: '/',
      referrer: 'www.facebook.com',
      code: '',
      reader: '',
    }
  );
});

async function post(body, headers = {}) {
  const points = [];
  const request = new Request('https://the-way.lewy.au/visit', {
    method: 'POST',
    headers: {
      origin: 'https://the-way.lewy.au',
      'user-agent': 'iPhone',
      'cf-connecting-ip': '203.0.113.7',
      ...headers,
    },
    body: JSON.stringify(body),
  });
  const response = await recordVisit(request, { writeDataPoint: (point) => points.push(point) });
  return { status: response.status, points };
}

test('a view is recorded with its IP address, and one without a code has none', async () => {
  const { status, points } = await post({
    path: '/timeline/',
    referrer: '',
    code: '0a1b2c3d',
    reader: 'new',
  });
  assert.equal(status, 204);
  assert.deepEqual(points[0].blobs, [
    '/timeline/',
    'the-way.lewy.au',
    '',
    'mobile',
    '',
    'page',
    '0a1b2c3d',
    'new',
    '203.0.113.7',
  ]);
  const youth = await post({ path: '/youth/adopted/', referrer: '', code: '', reader: '' });
  assert.ok(!JSON.stringify(youth.points).includes('203.0.113.7'));
});

test('other sites and malformed bodies record nothing', async () => {
  assert.deepEqual(await post({ path: '/' }, { origin: 'https://example.com' }), {
    status: 403,
    points: [],
  });
  assert.deepEqual(await post({ path: 'javascript:alert(1)' }), { status: 400, points: [] });
  assert.deepEqual(await post(null), { status: 400, points: [] });
});
