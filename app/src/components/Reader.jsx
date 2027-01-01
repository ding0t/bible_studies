// The Read page: a chapter in one to three columns, in four layouts, with each English word tied to the
// Hebrew or Greek word it renders. Pointing at a word lights its partner and says what it means in a line;
// clicking opens the site's own word card (entries/popups.js). A verse with more to show opens as "One verse
// through time" (Witnesses.jsx). The address holds the passage and the layout, so any view can be shared.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Witnesses from './Witnesses.jsx';
import useFile from './useFile.js';
import { EnglishText, GreekText, OriginalText, Segments, greekParts } from './ReaderWords.jsx';
import { DEFAULTS, LAYOUTS, TIME, bareWord, chapterCounts, columnsFor, englishSegments, formatRef, isOld, joinedMeaning, layoutBlocks, neighbour, nthUse, parseHash, refCode, toHash, wordsOf } from '../utils/reader.js';
import { holdAddress } from '../utils/heldAddress.js';
import { BOOK_ORDER, bookName, typedRef } from '../utils/scriptureRefs.js';

const SAVED = 'read-page';
const MAX_COLUMNS = 3;
const TIP_MS = 120;
const NONE = [];

function saved() {
  try {
    return JSON.parse(window.localStorage.getItem(SAVED)) ?? {};
  } catch {
    return {};
  }
}

const popups = () => window.theWayPopups;

function useChapter(files, book, chapter, needsTranslations) {
  const [state, setState] = useState({});
  useEffect(() => {
    let current = true;
    const at = `${book} ${chapter}`;
    Promise.all([
      files(`popups/verses/${book}.json`),
      files(`popups/original/${book}/${chapter}.json`),
      needsTranslations ? files(`lang/chapters/${book}/${chapter}.json`) : null,
    ]).then(
      ([verses, original, lang]) => current && setState({ at, verses, original, lang }),
      () => current && setState({ at, failed: true })
    );
    return () => { current = false; };
  }, [files, book, chapter, needsTranslations]);
  return state;
}

function useManifest(files, path, initial = {}) {
  const [data, setData] = useState(initial);
  useEffect(() => { files(path).then(setData, () => {}); }, [files, path]);
  return data;
}

export default function Reader({ files }) {
  const [state, setState] = useState(() => parseHash(window.location.hash, saved()));
  const latest = useRef(state);
  latest.current = state;
  const { ref, view, cols } = state;
  const { book, c1: chapter } = ref;
  const [typed, setTyped] = useState('');
  const [unread, setUnread] = useState(false);
  const root = useRef(null);
  const tip = useRef(null);

  const translations = useManifest(files, 'lang/translations.json');
  const witnesses = useManifest(files, 'witnesses/index.json');
  const books = useManifest(files, 'lang/books.json', NONE);
  const chapters = useMemo(() => chapterCounts(books), [books]);
  const data = useChapter(files, book, chapter, cols.some((c) => translations[c]));
  const ready = data.at === `${book} ${chapter}` && !data.failed;
  const code = data.verses?.t.code ?? 'BSB';
  const columns = columnsFor(book, code, translations);
  const chosen = columns.filter((c) => cols.includes(c.id)).slice(0, MAX_COLUMNS);
  const shown = chosen.length ? chosen : columns.slice(0, 1);
  const layout = useFile(files, view === 'read' ? `layout/${book}.json` : null);
  const hasTime = witnesses[book]?.includes(chapter);
  const chaptersIn = useCallback((b) => chapters[b] ?? 1, [chapters]);

  const go = useCallback((change, replace = false) => {
    popups()?.hide();
    const next = { ...latest.current, ...change };
    const before = saved();
    if (next.view === TIME && next.ref.v1 === undefined) next.view = before.view ?? DEFAULTS.view;
    latest.current = next;
    window.history[replace ? 'replaceState' : 'pushState'](null, '', toHash(next));
    try {
      // Through time belongs to one verse, so the layout kept for next time is the one before it.
      const keep = { ref: refCode(next.ref), cols: next.cols, view: next.view === TIME ? before.view : next.view };
      window.localStorage.setItem(SAVED, JSON.stringify(keep));
    } catch {
      // A private window: the page still works and forgets the layout.
    }
    setState(next);
  }, []);

  useEffect(() => {
    // A link to a heading on this page moves the page and leaves the passage alone.
    const follow = () => {
      const { hash } = window.location;
      if (!hash || hash.includes('ref=')) setState(parseHash(hash, saved()));
    };
    const release = holdAddress(() => toHash(latest.current));
    window.addEventListener('hashchange', follow);
    window.addEventListener('popstate', follow);
    return () => {
      release();
      window.removeEventListener('hashchange', follow);
      window.removeEventListener('popstate', follow);
    };
  }, []);

  useEffect(() => {
    document.title = `${formatRef(ref)} · Read`;
    if (ready && ref.v1 !== undefined && view !== TIME) {
      root.current?.querySelector(`[data-verse="${ref.v1}"]`)?.scrollIntoView({ block: 'center' });
    }
  }, [ready, ref, view]);

  // -------------------------------------------------------------------------------------------
  // Pointing at words. Classes are set on the page directly: a render of the chapter for every word the
  // pointer crosses would lag behind it.

  const wordAt = useCallback(async (node) => {
    if (node.dataset.id !== undefined) return { id: node.dataset.id || null, form: node.dataset.form };
    if (node.dataset.form) {
      const id = await popups()?.wordOf(node.dataset.form);
      return id ? { id, form: node.dataset.form } : null;
    }
    const use = node.closest('[data-book]');
    const here = { book: use?.dataset.book ?? book, c: Number(use?.dataset.chapter ?? chapter), v: Number(node.dataset.v) };
    const original = use ? await files(`popups/original/${use.dataset.book}/${use.dataset.chapter}.json`) : data.original;
    const words = wordsOf(original?.v[node.dataset.v]);
    const word = words[node.dataset.w];
    if (!word) return null;
    const [form, id, morph, english, translit] = word;
    return { form: bareWord(form), id: id || null, morph: morph || undefined, english, translit, here: { ...here, n: nthUse(words, node.dataset.w) } };
  }, [data.original, files, book, chapter]);

  const clear = useCallback(() => {
    for (const lit of root.current?.querySelectorAll('.rd-lit') ?? []) lit.classList.remove('rd-lit');
    if (tip.current) tip.current.hidden = true;
  }, []);

  const pointed = useRef(null);
  const point = useCallback((node) => {
    if (pointed.current === node) return;
    pointed.current = node;
    clear();
    if (!node) return;
    node.classList.add('rd-lit');
    if (node.dataset.w) {
      const scope = node.closest('[data-book]') ?? root.current;
      for (const twin of scope.querySelectorAll(`[data-v="${node.dataset.v}"][data-w="${node.dataset.w}"]`)) {
        if (scope !== root.current || !twin.closest('[data-book]')) twin.classList.add('rd-lit');
      }
    }
    window.setTimeout(async () => {
      if (pointed.current !== node) return;
      const word = await wordAt(node);
      const entry = word?.id ? await popups()?.lexiconEntry(word.id).catch(() => null) : null;
      const box = tip.current;
      if (pointed.current !== node || !box || !word) return;
      const meaning = (entry && await popups()?.meaningAt(word.id, word.here)) ?? entry?.g ?? joinedMeaning(word.form) ?? (word.english || 'not matched to a dictionary word');
      const original = document.createElement('b');
      original.textContent = word.form;
      original.lang = /[֐-׿]/.test(word.form) ? 'he' : 'grc';
      box.replaceChildren(original, ` ${[word.translit || entry?.t, meaning].filter(Boolean).join(' · ')}`);
      box.hidden = false;
      const at = node.getClientRects()[0];
      const within = root.current.getBoundingClientRect();
      box.style.left = `${Math.max(0, Math.min(at.left - within.left, within.width - box.offsetWidth))}px`;
      box.style.top = `${at.top - within.top - box.offsetHeight - 6}px`;
    }, TIP_MS);
  }, [clear, wordAt]);

  const hovers = useMemo(() => window.matchMedia('(hover: hover)').matches, []);
  const wordOfEvent = (event) => (event.target instanceof Element ? event.target.closest('.rd-w') : null);
  const openWord = async (event) => {
    const node = wordOfEvent(event);
    if (!node) return;
    // The card closes on any click that reaches the page, this one included.
    event.stopPropagation();
    const word = await wordAt(node);
    if (!word?.id) {
      popups()?.hide();
      return;
    }
    point(null);
    popups()?.open(node, { kind: 'word', value: word.id, form: word.form, morph: word.morph, here: word.here });
  };
  const openVerse = (event, v) => {
    event.stopPropagation();
    popups()?.open(event.currentTarget, { kind: 'ref', value: { book, c1: chapter, v1: v, c2: chapter, v2: v } });
  };

  // -------------------------------------------------------------------------------------------

  const verses = ready ? Object.keys(data.verses.v[chapter] ?? {}).map(Number).sort((a, b) => a - b) : [];
  const notesOf = (v) => data.verses.n?.[`${chapter}:${v}`] ?? [];
  const cited = (v) => ref.v1 !== undefined && v >= ref.v1 && v <= (ref.v2 ?? ref.v1);
  const toVerse = (v) => ({ book, c1: chapter, v1: v, c2: chapter, v2: v });

  const number = (v) => (
    <>
      <button type="button" className="rd-num" title="Cross-references and studies" aria-label={`Verse ${v}: cross-references and studies`} onClick={(e) => openVerse(e, v)}>{v}</button>
      {hasTime && <button type="button" className="rd-clock" title="This verse through time" aria-label={`Verse ${v} through time`} onClick={() => go({ ref: toVerse(v), view: TIME })}>◷</button>}
    </>
  );

  const reading = (v) => {
    const text = data.verses.v[chapter][v];
    const borrowed = data.verses.f?.includes(`${chapter}:${v}`);
    return (
      <>
        <EnglishText verse={v} text={text} words={borrowed ? [] : wordsOf(data.original.v[v])} />
        {borrowed && <span className="rd-muted"> ({data.verses.t.fallback.code}: {data.verses.t.fallback.note})</span>}
      </>
    );
  };

  // The layout is the reading translation's own. Without it, or with another translation's, the chapter still reads.
  const running = () => {
    const segments = (v) => (data.verses.f?.includes(`${chapter}:${v}`)
      ? [{ text: `${data.verses.v[chapter][v]} (${data.verses.t.fallback.code}: ${data.verses.t.fallback.note})` }]
      : englishSegments(data.verses.v[chapter][v], wordsOf(data.original.v[v])));
    const breaks = layout.data?.code === code ? layout.data.c[chapter] : [];
    return layoutBlocks(verses.map((v) => ({ v, segments: segments(v) })), breaks).map(({ kind, heading, pieces }, i) => {
      if (heading !== undefined) return kind === 'qa' || kind === 's2' ? <h4 key={i}>{heading}</h4> : <h3 key={i}>{heading}</h3>;
      return (
        <p key={i} className={`rd-set rd-${kind}`}>
          {pieces?.map(({ v, first, segments: part }) => (
            <span key={v} data-verse={first ? v : undefined} className={cited(v) ? 'rd-cited' : undefined}>{first && number(v)}<Segments verse={v} segments={part} /> </span>
          ))}
        </p>
      );
    });
  };

  const cell = (column, v) => {
    const missing = <span className="rd-muted" lang="en" dir="ltr">Not in this text.</span>;
    if (column.id === 'reading') return { body: reading(v) };
    if (column.id === 'original') {
      const original = data.original.v[v];
      return { lang: isOld(book) ? 'he' : 'grc', body: original ? <OriginalText verse={v} original={original} /> : missing };
    }
    if (column.id === 'lxx') {
      const parts = greekParts(data.original.g?.[v]);
      return { lang: 'grc', body: parts.length ? <GreekText parts={parts} /> : missing };
    }
    return { body: data.lang ? data.lang.verses[v]?.[column.id] ?? missing : <span className="rd-muted">Loading…</span> };
  };

  const drawn = (column, v) => {
    const { lang, body } = cell(column, v);
    const face = lang === 'he' ? 'rd-heb' : lang === 'grc' ? 'rd-grc' : '';
    return (
      <div key={column.id} className={`rd-cell ${face}`} lang={lang} dir={lang === 'he' ? 'rtl' : undefined}>
        <span className="rd-label" lang="en" dir="ltr">{column.label}</span>
        {body}
      </div>
    );
  };

  const goTo = (event) => {
    event.preventDefault();
    const found = typedRef(typed);
    // Without the chapter list, let the chapter's own file say whether it is there.
    const exists = found && found.c1 >= 1 && (!books.length || found.c1 <= chaptersIn(found.book));
    setUnread(!exists);
    if (!exists) return;
    setTyped('');
    go({ ref: found });
  };

  const step = (by, label) => {
    const next = view === TIME ? verses[verses.indexOf(ref.v1) + by] : neighbour(book, chapter, by, chaptersIn);
    const target = view === TIME ? next && toVerse(next) : next;
    return (
      <button type="button" className="rd-step" disabled={!target} onClick={() => go({ ref: target })}>
        {by < 0 ? '← ' : ''}{target ? formatRef(target) : label}{by > 0 ? ' →' : ''}
      </button>
    );
  };

  const toggle = (id) => {
    const now = shown.map((c) => c.id);
    const next = now.includes(id) ? now.filter((c) => c !== id) : [...now, id].slice(-MAX_COLUMNS);
    if (next.length) go({ cols: next }, true);
  };

  const both = view !== 'read' && view !== 'word' && view !== TIME && shown.some((c) => c.id === 'lxx') && shown.some((c) => c.id !== 'lxx' && c.id !== 'original');

  return (
    <div
      ref={root}
      className="rd"
      onClick={openWord}
      onKeyDown={(e) => { if (e.key === 'Enter' && wordOfEvent(e)) openWord(e); }}
      onMouseOver={hovers ? (e) => point(wordOfEvent(e)) : undefined}
      onMouseLeave={hovers ? () => point(null) : undefined}
    >
      <div ref={tip} className="rd-tip" hidden />
      <div className="rd-bar">
        <label>Book{' '}
          <select value={book} onChange={(e) => go({ ref: { book: e.target.value, c1: 1, c2: 1 } })}>
            <optgroup label="Old Testament">{BOOK_ORDER.filter(isOld).map((b) => <option key={b} value={b}>{bookName(b)}</option>)}</optgroup>
            <optgroup label="New Testament">{BOOK_ORDER.filter((b) => !isOld(b)).map((b) => <option key={b} value={b}>{bookName(b)}</option>)}</optgroup>
          </select>
        </label>
        <label>Chapter{' '}
          <select value={chapter} onChange={(e) => go({ ref: { book, c1: Number(e.target.value), c2: Number(e.target.value) } })}>
            {Array.from({ length: Math.max(chaptersIn(book), chapter) }, (_, i) => <option key={i + 1}>{i + 1}</option>)}
          </select>
        </label>
        <form onSubmit={goTo}>
          <input value={typed} onChange={(e) => { setTyped(e.target.value); setUnread(false); }} placeholder="Go to: Isaiah 53:5" aria-label="Go to a passage" aria-invalid={unread} />
          <button type="submit">Go</button>
        </form>
        {unread && <span role="alert" className="rd-muted">Write it like “Isaiah 53:5”.</span>}
      </div>

      <div className="rd-bar" role="group" aria-label="Layout">
        {LAYOUTS.map((l) => <button key={l.id} type="button" aria-pressed={view === l.id} onClick={() => go({ view: l.id })}>{l.label}</button>)}
        {view === TIME && <button type="button" aria-pressed="true">Through time</button>}
      </div>

      {(view === 'side' || view === 'verse') && (
        <div className="rd-bar" role="group" aria-label={`Texts, up to ${MAX_COLUMNS}`}>
          {columns.map((c) => <button key={c.id} type="button" className="rd-text" title={c.name} aria-pressed={shown.includes(c)} onClick={() => toggle(c.id)}>{c.label}</button>)}
        </div>
      )}

      <div className="rd-heading"><h2>{formatRef(view === TIME ? ref : { book, c1: chapter, c2: chapter })}</h2>{step(-1, 'Start')}{step(1, 'End')}</div>

      {both && <p className="rd-note">The {code} translates the Hebrew and the Septuagint is an older translation of it into Greek, so the two can differ where neither is mistaken.</p>}
      {data.failed && data.at === `${book} ${chapter}` && <p role="alert">{formatRef({ book, c1: chapter, c2: chapter })} could not be loaded. Try reloading the page.</p>}
      {!ready && !data.failed && <p aria-live="polite">Loading…</p>}

      {ready && view === TIME && !hasTime && <p>Through time is on trial with Isaiah 7 and Isaiah 53. <button type="button" className="rd-link" onClick={() => go({ view: 'side' })}>Read this chapter side by side</button></p>}
      {ready && view === TIME && hasTime && data.verses.v[chapter][ref.v1] && (
        <Witnesses book={book} chapter={chapter} verse={ref.v1} text={data.verses.v[chapter][ref.v1]} original={data.original} notes={notesOf(ref.v1)} readingCode={code} files={files} onOpen={(r) => go({ ref: r, view: 'side' })} />
      )}

      {ready && view === 'read' && (
        layout.data || layout.failed ? <div className="rd-running">
            {running()}
            {layout.data?.code === code && <p className="rd-muted">The headings and paragraphs are the {code} translators’ own.</p>}
          </div> : <p aria-live="polite">Loading…</p>
      )}

      {ready && view === 'side' && (
        <div className="rd-side" style={{ '--rd-cols': shown.length }}>
          <div className="rd-row rd-heads" aria-hidden="true"><span />{shown.map((c) => <span key={c.id}>{c.label}</span>)}</div>
          {verses.map((v) => (
            <div key={v} data-verse={v} className={`rd-row${cited(v) ? ' rd-cited' : ''}`}>
              <div className="rd-nums">{number(v)}</div>
              {shown.map((c) => drawn(c, v))}
            </div>
          ))}
        </div>
      )}

      {ready && view === 'verse' && verses.map((v) => (
        <div key={v} data-verse={v} className={`rd-verse${cited(v) ? ' rd-cited' : ''}`}>
          <div className="rd-nums">{number(v)}</div>
          <div>{shown.map((c) => drawn(c, v))}</div>
        </div>
      ))}

      {ready && view === 'word' && verses.map((v) => (
        <div key={v} data-verse={v} className={`rd-verse${cited(v) ? ' rd-cited' : ''}`}>
          <div className="rd-nums">{number(v)}</div>
          <div>
            <p className="rd-cell">{reading(v)}</p>
            <div className={`rd-stacks ${isOld(book) ? 'rd-heb' : 'rd-grc'}`} lang={isOld(book) ? 'he' : 'grc'} dir={isOld(book) ? 'rtl' : undefined}>
              <OriginalText verse={v} original={data.original.v[v]} stacked />
            </div>
          </div>
        </div>
      ))}

      {ready && view !== TIME && verses.some((v) => notesOf(v).length) && (
        <details className="rd-foot">
          <summary>{code} footnotes</summary>
          <ul className="rd-notes">{verses.flatMap((v) => notesOf(v).map((n) => <li key={`${v}${n}`}><strong>{v}</strong> {n}</li>))}</ul>
        </details>
      )}
      <p className="rd-source">
        {data.verses?.t.name} ({data.verses?.t.licence}). Hebrew and Greek: the text it translates, from the Berean Interlinear (public domain). Septuagint: Brenton (public domain). Parsing: MACULA (CC BY 4.0). Word meanings: STEPBible.org (CC BY). Which sense a verse has: this site’s reading, with the UBS Dictionary of Biblical Hebrew (© United Bible Societies, CC BY-SA 4.0).
        {view === TIME && ' Dead Sea Scrolls: M. G. Abegg Jr., J. E. Bowley and E. M. Cook (CC BY-NC 4.0). Targum: Mikraot Gedolot, via Sefaria; English by C. W. H. Pauli, 1871 (public domain). Early church: the Apostolic Fathers by Kirsopp Lake, digital text by the Perseus Digital Library and the Open Greek and Latin Project (CC BY-SA 4.0); Aristides from Wikisource (CC BY-SA 4.0); the others are public domain.'}
      </p>
    </div>
  );
}
