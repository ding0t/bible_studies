/* global URLSearchParams, location, navigator, crypto, Response */
// Page views that tell one reader from another. The browser makes up a random code each day, which
// groups that day's views into readers (two phones on one wifi stay two), and the Worker adds the IP
// address, which joins a household's visits across days. `/?me=1` marks the author's own browser
// (`/?me=0` unmarks it).

const KEY = 'the-way-visits';
const HOST = 'the-way.lewy.au';
const READERS = ['owner', 'new', 'returning'];

// Youth pages are for ages 8-16, and a reader who sends Global Privacy Control has asked not to be
// followed: both are counted as a view with no code and no IP address.
export function describeVisit({ path, search, referrer, storage, privacy, today, random }) {
  const visit = { path, referrer: hostOf(referrer), code: '', reader: '' };
  try {
    const seen = JSON.parse(storage.getItem(KEY)) ?? {};
    const me = new URLSearchParams(search).get('me');
    if (me === '1' || me === '0') {
      seen.owner = me === '1';
      storage.setItem(KEY, JSON.stringify(seen));
    }
    if (seen.owner) visit.reader = 'owner';
    if (privacy || path.startsWith('/youth/')) return visit;

    if (seen.day !== today) Object.assign(seen, { day: today, code: random() });
    seen.first ??= today;
    storage.setItem(KEY, JSON.stringify(seen));
    visit.code = seen.code;
    visit.reader ||= seen.first === today ? 'new' : 'returning';
  } catch {
    // Storage is missing or blocked: the view still counts, unattributed.
  }
  return visit;
}

function hostOf(address) {
  try {
    return new URL(address).hostname;
  } catch {
    return '';
  }
}

export function sendVisit() {
  if (location.hostname !== HOST || navigator.webdriver) return;
  let storage;
  try {
    storage = window.localStorage;
  } catch {
    // Safari throws on the property itself when all storage is blocked.
  }
  const visit = describeVisit({
    path: location.pathname,
    search: location.search,
    referrer: document.referrer,
    storage,
    privacy: navigator.globalPrivacyControl === true,
    today: new Date().toISOString().slice(0, 10),
    random: () => crypto.randomUUID().slice(0, 8),
  });
  navigator.sendBeacon('/visit', JSON.stringify(visit));
}

// The Worker's side. The first six blobs match glitch-toolbox's VISITS dataset, so one query shape
// serves both sites; the code, the kind of reader and the IP address follow.
export async function recordVisit(request, dataset) {
  const url = new URL(request.url);
  if (request.method !== 'POST')
    return new Response(null, { status: 405, headers: { Allow: 'POST' } });
  if (request.headers.get('origin') !== url.origin) return new Response(null, { status: 403 });

  const visit = await request.json().catch(() => null);
  if (typeof visit?.path !== 'string' || !/^\/[\w\-./%]{0,199}$/.test(visit.path)) {
    return new Response(null, { status: 400 });
  }
  const code = /^[0-9a-f]{8}$/.test(visit.code) ? visit.code : '';
  const ip = code && (request.headers.get('cf-connecting-ip') ?? '');
  const reader = READERS.includes(visit.reader) ? visit.reader : '';
  const referrer = /^[\w\-.]{1,100}$/.test(visit.referrer) ? visit.referrer : '';
  const device = /Mobi|Android|iPhone|iPad/i.test(request.headers.get('user-agent') ?? '')
    ? 'mobile'
    : 'desktop';

  dataset?.writeDataPoint({
    indexes: [visit.path.slice(0, 96)],
    blobs: [
      visit.path,
      url.hostname,
      request.cf?.country ?? '',
      device,
      referrer,
      'page',
      code,
      reader,
      ip,
    ],
    doubles: [1],
  });
  return new Response(null, { status: 204 });
}
