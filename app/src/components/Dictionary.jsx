// The Dictionary page: find a Hebrew or Greek word by its English, its own letters, its sound or its Strong's
// number, and see what it means and what that rests on. An entry is its word card's file with export_dictionary.py's
// evidence beside it, so the page and the pop-ups cannot disagree. The address holds the word and the search.
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Around, Article, Explorer, TakenUp } from './WordStudy.jsx';
import { Close, Family, Journey } from './WordPictures.jsx';
import { Original, Section, Verses } from './DictionaryParts.jsx';
import useFile from './useFile.js';
import { choices, chosenBy, foundBy, lettered, IMAGERY, LANGUAGES, parseHash, prepare, search, shardOf, SHOWN, toHash, wordsIn } from '../utils/dictionary.js';
import { byMeaning, LONGEST } from '../utils/meaningSearch.js';
import { sureness } from '../utils/wordPictures.js';
import { holdAddress } from '../utils/heldAddress.js';

const START = [['H2617', 'chesed'], ['H7965', 'shalom'], ['H6767', 'tsiltsal'], ['H6485', 'paqad'], ['G26', 'agapē'], ['G3056', 'logos'], ['G2434', 'hilasmos']];
const HEADS = { sound: 'The sound of it', look: 'The look of it', picture: 'The picture in it', wordplay: 'Wordplay', name: 'The name' };
const CLOSEST = 10;
const popups = () => window.theWayPopups;
const times = (n) => `${n.toLocaleString()} ${n === 1 ? 'time' : 'times'}`;
const parsePlace = (text) => text.split(/[ :]/).map((part, i) => (i ? Number(part) : part));

// Where the word began. What it means is settled by its use, which stands above this.
function Root({ root: [id, word, sound, meaning], go }) {
  return (
    <p>
      <span className="dt-soft">{id[0] === 'H' ? 'Its root is' : 'It comes from'}</span>{' '}
      <button type="button" className="dt-chip" onClick={() => go({ word: id })}><Original id={id}>{word}</Original> {sound.replace(/\./g, '')}</button>{' '}
      “{meaning}”
    </p>
  );
}

// The author's senses for a word that has been written up in full. The pop-ups' scan makes its references open.
function Senses({ list }) {
  const box = useRef(null);
  useEffect(() => { popups()?.scan(box.current); }, []);
  return <ol ref={box} className="dt-senses">{list.map(([name, text]) => <li key={name}><strong>{name}</strong>{text && `: ${text}`}</li>)}</ol>;
}

// Its senses by what they are about, as the United Bible Societies sort them. Each opens the other words of that field.
function About({ senses, go }) {
  return (
    <Section title="What it is about">
      <ul className="dt-about">
        {senses.filter((s) => s.name).map((s) => (
          <li key={s.code}>
            <button type="button" className="dt-chip" onClick={() => go({ word: null, q: '', mark: '', language: 'all', about: s.code })}>{s.name}</button>
            {s.english && <span>{s.english}</span>}
          </li>
        ))}
      </ul>
      <p className="dt-soft">Choose one for the other words about it. Sorted by the United Bible Societies.</p>
    </Section>
  );
}

// Why a word is among the results when its own meaning does not say what was typed.
function Also({ entry, typed }) {
  const english = foundBy(entry, typed);
  return english && <span className="dt-also">also “{english}”</span>;
}

function Told({ line, go }) {
  return wordsIn(line).map((piece) => (piece.id
    ? <button key={piece.id} type="button" className="dt-link" onClick={() => go({ word: piece.id })}><Original id={piece.id}>{piece.word}</Original></button>
    : piece.text));
}

function Evidence({ id, letters, word, meaning, uses, root, found, files, byId, go }) {
  const studied = useFile(files, `dictionary/studies/${shardOf(id)}.json`);
  if (!found) return null;
  const study = studied.data?.[id]?.[letters] ?? {};
  return (
    <>
      {studied.failed && <p role="alert">This word’s verses could not be loaded. Try reloading the page.</p>}
      {study.z && <Section title="What stands out"><ul>{study.z.map((line) => <li key={line}><Told line={line} go={go} /></li>)}</ul></Section>}
      {study.u && <Explorer id={id} study={study} english={found.e ?? []} files={files} />}
      <Around id={id} study={study} go={go} />
      {found.x && <Journey id={id} word={word} list={found.x} quoted={study.n} byId={byId} go={go} />}
      {study.n && <TakenUp id={id} list={study.n} files={files} go={go} />}
      {found.f && <Family key={id + letters} id={id} word={word} meaning={meaning} uses={uses} root={root} source={found.h} list={found.f} byId={byId} go={go} />}
      {found.d && (
        <Section title="What the lexicons say">
          <p>{found.d.map(([who, says], i) => <Fragment key={who}>{i > 0 && ' · '}<span className="dt-soft">{who}</span> “{says}”</Fragment>)}</p>
          <Article key={id} id={id} letters={letters} files={files} />
        </Section>
      )}
    </>
  );
}

function Entry({ id, senses = [], files, byId, go }) {
  const card = useFile(files, `popups/words/${shardOf(id)}.json`);
  const behind = useFile(files, `dictionary/${shardOf(id)}.json`);
  const [studies, setStudies] = useState([]);
  const heading = useRef(null);
  const word = card.data?.[id.slice(1)];
  useEffect(() => {
    let current = true;
    setStudies([]);
    popups()?.studiesUsing(id).then((found) => current && setStudies(found));
    return () => { current = false; };
  }, [id]);
  useEffect(() => { if (word) heading.current?.focus({ preventScroll: true }); }, [word]);

  if (card.failed) return <p role="alert">This entry could not be loaded. Try reloading the page.</p>;
  if (!card.data) return <p className="dt-soft">Loading…</p>;
  if (!word) return <p>{id} is not in the dictionary.</p>;
  const hebrew = id[0] === 'H';
  const sure = sureness(word);
  const evidence = behind.data?.[id] ?? {};
  const groups = Object.entries(evidence);
  const counts = [
    word.c.ot && `${times(word.c.ot)} in the Old Testament`,
    word.c.nt && `${times(word.c.nt)} in the New Testament`,
    word.c.lxx && `${times(word.c.lxx)} in the Septuagint`,
  ].filter(Boolean);
  return (
    <article className="dt-entry">
      <h2 ref={heading} tabIndex={-1}><Original id={id} big>{word.l}</Original> <span className="dt-sound">{dotted(word.t)}</span></h2>
      <p className="dt-soft">{[word.lang !== 'name' && word.lang, word.p, id].filter(Boolean).join(' · ')}</p>
      {word.m
        ? word.m.map(([letters, form, meaning, , , , sound]) => <p key={letters} className="dt-meaning"><Original id={id}>{form}</Original> {meaning} <span className="dt-soft">{dotted(sound)} · {lettered(id, letters)}</span></p>)
        : <p className="dt-meaning">{word.g}</p>}
      {word.y && <p className="dt-why"><b>Why this meaning.</b> {word.y}</p>}
      {sure && <p className="dt-sure"><b>{sure[0]}.</b> {sure[1]}</p>}
      {word.s && <Section title="Its senses"><Senses key={id} list={word.s} /></Section>}
      {word.q && <Root root={word.q} go={go} />}
      {word.i?.map(([kind, line, certainty, who, places]) => (
        <Section key={line} title={HEADS[kind]}>
          <p>{line} <span className="dt-soft">{who === 'the author' ? 'This site' : who}{certainty === 'certain' ? '' : `, ${certainty}`}.</span></p>
          <div className="dt-chips"><Verses places={places.map(parsePlace)} /></div>
        </Section>
      ))}
      <p>{counts.join(' · ')}</p>
      {senses.some((s) => s.name) && <About senses={senses} go={go} />}
      <Close id={id} byId={byId} files={files} go={go} />
      {behind.failed && <p role="alert">What stands behind this entry could not be loaded.</p>}
      {word.m
        ? (
          <>
            <p className="dt-several">{word.m.length} different words share the number {id}.</p>
            {word.m.map(([letters, form, meaning, uses, , root, sound]) => (
              <section key={letters} className="dt-word">
                <h3><Original id={id}>{form}</Original> {meaning} <span className="dt-soft">{dotted(sound)} · {lettered(id, letters)} · ×{uses.toLocaleString()}</span></h3>
                {root ? <Root root={root} go={go} /> : null}
                <Evidence id={id} letters={letters} word={form} meaning={meaning} uses={uses} root={root} found={evidence[letters]} files={files} byId={byId} go={go} />
              </section>
            ))}
          </>
        )
        : groups.map(([letters, found]) => <Evidence key={letters} id={id} letters={letters} word={word.l} meaning={word.g} uses={byId.get(id)?.uses} root={word.q} found={found} files={files} byId={byId} go={go} />)}
      {word.x?.length > 0 && <Section title={hebrew ? 'The same name in Greek' : 'The same name in Hebrew'}><div className="dt-chips">{word.x.map((x) => <button key={x.id} type="button" className="dt-chip" onClick={() => go({ word: x.id })}>{x.id} <span className="dt-soft">×{x.ot ?? x.nt}</span></button>)}</div></Section>}
      {studies.length > 0 && <Section title="Studies that discuss it"><ul>{studies.map((s) => <li key={s.href}><a href={s.href}>{s.t}</a></li>)}</ul></Section>}
    </article>
  );
}

const dotted = (sound) => sound.replace(/\./g, '·');

function Found({ entry, go, children }) {
  return (
    <li>
      <button type="button" onClick={() => go({ word: entry.id })}>
        {(entry.parts.length ? entry.parts : [entry]).map((w, i, all) => (
          <Fragment key={w.id + w.word + w.meaning}>
            <Original id={entry.id}>{w.word}</Original>
            <span className="dt-what"><b>{w.meaning}</b> <span className="dt-soft">{w.sound} · {w.id} · ×{w.uses.toLocaleString()}</span>{i === all.length - 1 && children}</span>
          </Fragment>
        ))}
      </button>
    </li>
  );
}

// Words near the phrase in meaning, whatever English they are given. It is asked for, because the phrase leaves the page.
function Closest({ phrase, near, ask, entries, shown, chosen, go }) {
  const answer = near.phrase === phrase ? near : {};
  const byId = useMemo(() => new Map(entries.map((e) => [e.id, e])), [entries]);
  const listed = answer.hits?.filter(({ id }) => byId.has(id) && chosen(byId.get(id)) && !shown.has(id)).slice(0, CLOSEST);
  return (
    <section className="dt-closest" aria-live="polite">
      {!answer.hits && !answer.waiting && <button type="button" className="dt-back" onClick={ask}>Find the closest in meaning to “{phrase}”</button>}
      {answer.waiting && <p className="dt-soft">Looking…</p>}
      {answer.failed && <p>The search by meaning is not answering just now. Try single English words above.</p>}
      {listed && (
        <>
          <h2>Closest in meaning</h2>
          <p className="dt-soft">{listed.length ? 'Found by computer, the nearest first. Open a word to see whether it fits.' : 'No other word comes near that. Try saying it another way.'}</p>
          <ul className="dt-list">
            {listed.map(({ id, english }) => <Found key={id} entry={byId.get(id)} go={go}>{english && english !== byId.get(id).meaning && <span className="dt-also">“{english}”</span>}</Found>)}
          </ul>
        </>
      )}
    </section>
  );
}

export default function Dictionary({ files, site }) {
  const [state, setState] = useState(() => parseHash(window.location.hash));
  const latest = useRef(state);
  latest.current = state;
  const { word, q, language, mark, about } = state;
  const index = useFile(files, 'dictionary/index.json');
  const ubs = useFile(files, 'dictionary/ubs.json');
  const entries = useMemo(() => prepare(index.data ?? [], ubs.data), [index.data, ubs.data]);
  const byId = useMemo(() => new Map(entries.map((e) => [e.id, e])), [entries]);
  const found = useMemo(() => search(entries, q, language, mark, about), [entries, q, language, mark, about]);
  const offered = useMemo(() => (ubs.data ? choices(entries, ubs.data, language, about) : null), [entries, ubs.data, language, about]);
  const chosen = offered && (offered.fields.find((f) => f.id === about) ?? offered.subjects.find((s) => s.id === about))?.name;
  const marks = useMemo(() => Object.keys(IMAGERY).filter((m) => entries.some((e) => e.marks.includes(m))), [entries]);
  const top = useRef(null);
  const [whole, setWhole] = useState(null);      // the results that are listed to the end
  const listed = whole === found ? found : found.slice(0, SHOWN);

  // Typing keeps one step in the history; opening a word adds one, so Back returns to the results.
  const go = useCallback((change) => {
    popups()?.hide();
    const next = { ...latest.current, ...change };
    const opened = next.word && next.word !== latest.current.word;
    latest.current = next;
    window.history[opened ? 'pushState' : 'replaceState'](null, '', toHash(next));
    setState(next);
    if (opened) top.current?.scrollIntoView({ block: 'start' });
  }, []);

  useEffect(() => {
    const follow = () => {
      const { hash } = window.location;
      if (!hash || /[#&](word|q|in|mark|about)=/.test(hash)) setState(parseHash(hash));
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

  const asking = q.trim() || mark || about;
  const phrase = q.trim();
  const english = phrase.length > 2 && phrase.length <= LONGEST && /^[a-z][a-z '’,-]+$/i.test(phrase);
  const [near, setNear] = useState({});
  const ask = () => {
    setNear({ phrase, waiting: true });
    const answer = (found) => setNear((now) => (now.phrase === phrase ? { phrase, ...found } : now));
    byMeaning(phrase, site).then((hits) => answer({ hits }), () => answer({ failed: true }));
  };
  // A field belongs to one language; its subject is in both.
  const inLanguage = (id) => ({ language: id, about: id !== 'all' && /^[HG]\d/.test(about) && about[0] !== id ? offered?.open ?? '' : about });
  return (
    <div className="dt" ref={top}>
      <form className="dt-bar" role="search" onSubmit={(e) => { e.preventDefault(); if (found.length) go({ word: found[0].id }); else if (english) ask(); }}>
        <label htmlFor="dt-q">Find a word</label>
        <input id="dt-q" type="search" value={q} autoComplete="off" autoCapitalize="off" spellCheck="false" placeholder="mercy, chesed, חסד, H2617" onChange={(e) => go({ q: e.target.value, word: null })} />
        <span role="group" aria-label="Language">
          {LANGUAGES.map((l) => <button key={l.id} type="button" aria-pressed={language === l.id} onClick={() => go(inLanguage(l.id))}>{l.label}</button>)}
        </span>
        {marks.length > 0 && (
          <span role="group" aria-label="Imagery">
            {marks.map((m) => <button key={m} type="button" aria-pressed={mark === m} onClick={() => go({ mark: mark === m ? '' : m, word: null })}>{IMAGERY[m]}</button>)}
          </span>
        )}
        {offered && (
          <span className="dt-pick">
            <label htmlFor="dt-about">About</label>
            <select id="dt-about" value={offered.open} onChange={(e) => go({ about: e.target.value, word: null })}>
              <option value="">anything</option>
              {offered.subjects.map((s) => <option key={s.id} value={s.id}>{`${s.name} (${s.count.toLocaleString()})`}</option>)}
            </select>
            {offered.open && (
              <select aria-label="Narrow it to" value={offered.fields.some((f) => f.id === about) ? about : offered.open} onChange={(e) => go({ about: e.target.value, word: null })}>
                <option value={offered.open}>all of it</option>
                {[['H', 'Hebrew'], ['G', 'Greek']].map(([initial, name]) => {
                  const fields = offered.fields.filter((f) => f.id[0] === initial);
                  return fields.length > 0 && <optgroup key={initial} label={name}>{fields.map((f) => <option key={f.id} value={f.id}>{`${f.name} (${f.count.toLocaleString()})`}</option>)}</optgroup>;
                })}
              </select>
            )}
          </span>
        )}
      </form>
      {index.failed && <p role="alert">The dictionary could not be loaded. Try reloading the page.</p>}
      {word
        ? (
          <>
            {asking && <button type="button" className="dt-back" onClick={() => go({ word: null })}>← Results for {[q.trim() && `“${q.trim()}”`, IMAGERY[mark], chosen].filter(Boolean).join(', ')}</button>}
            <Entry key={word} id={word} senses={byId.get(word)?.senses} files={files} byId={byId} go={go} />
          </>
        )
        : asking && index.data
          ? (
            <>
              <p className="dt-soft" aria-live="polite">{found.length === 0 ? `No word found. Try another English word, or fewer letters${about || mark ? ', or take off a filter' : ''}.` : `${found.length.toLocaleString()} ${found.length === 1 ? 'word' : 'words'}${found.length > listed.length ? `, the first ${SHOWN} shown` : ''}`}</p>
              <ul className="dt-list">
                {listed.map((e) => <Found key={e.id} entry={e} go={go}><Also entry={e} typed={q} /></Found>)}
              </ul>
              {found.length > listed.length && <button type="button" className="dt-back" onClick={() => setWhole(found)}>Show the other {(found.length - SHOWN).toLocaleString()}</button>}
              {english && <Closest phrase={phrase} near={near} ask={ask} entries={entries} shown={new Set(found.map((e) => e.id))} chosen={(e) => chosenBy(e, language, mark, about)} go={go} />}
            </>
          )
          : !asking && <p className="dt-chips"><span className="dt-soft">Start with</span> {START.map(([id, name]) => <button key={id} type="button" className="dt-chip" onClick={() => go({ word: id })}>{name}</button>)}</p>}
    </div>
  );
}
