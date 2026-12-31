// One verse through time: each witness to a verse with its date, from the Hebrew to the early church. The
// Targum and the fathers stand in panels of their own look, so a reader never takes them for Scripture.
import { useRef, useState } from 'react';
import useFile from './useFile.js';
import { EnglishText, GreekText, OriginalText, greekParts } from './ReaderWords.jsx';
import { fatherCitation, fatherFile, fathersAt, formatRef, refCode, usedIn, wordsOf } from '../utils/reader.js';

const SCROLL_NAMES = { '1Qisaa': 'The Great Isaiah Scroll (1QIsaᵃ)', '1Q8': 'The second Isaiah scroll of Cave 1 (1QIsaᵇ)' };
const SCROLL_DATES = { '1Qisaa': 'copied about 125 BC' };
const FATHERS_SHOWN = 5;

// In the order they are shown. `about` says what the witness is before the reader meets its words.
const WITNESSES = {
  hebrew: { title: 'The Hebrew', date: 'copied AD 1008', about: 'The Leningrad Codex, the oldest complete Hebrew Bible, and what the English above translates.' },
  scrolls: { title: 'The Dead Sea Scrolls', date: 'before AD 70', about: 'The oldest Hebrew copies we have, a thousand years older and often damaged.' },
  septuagint: { title: 'The Septuagint', date: 'before Christ', about: 'The Old Testament in Greek, translated by Jews before Christ. Brenton’s edition.' },
  newTestament: { title: 'The New Testament', date: 'first century', about: 'Where the apostles and evangelists use this verse.' },
  targum: { title: 'The Targum', date: 'third century', about: 'The synagogue’s Aramaic paraphrase: a translation with its interpretation written in. Read its English; its words have no pop-ups.', kind: 'targum' },
  church: { title: 'The early church', date: 'to about AD 325', about: 'Early readers of Scripture, to be weighed by it (Acts 17:11).', kind: 'church' },
};

function Witness({ id, children }) {
  const { title, date, about, kind = 'scripture' } = WITNESSES[id];
  return (
    <section className={`rd-witness rd-${kind}`} data-witness={id}>
      <header><h3>{title}</h3><span className="rd-date">{date}</span></header>
      <p className="rd-muted">{about}</p>
      {children}
    </section>
  );
}

function Scroll({ name, words }) {
  const whole = words.filter(([, ok]) => ok).length;
  return (
    <div className="rd-scroll">
      <p className="rd-muted"><strong>{SCROLL_NAMES[name] ?? `Dead Sea Scroll ${name}`}</strong>, {SCROLL_DATES[name] ?? 'copied before AD 70'}. {whole} of {words.length} words are whole.</p>
      <p lang="he" dir="rtl" className="rd-heb">
        {words.map(([word, ok, own, number], i) => (
          <span key={i}>
            <span
              className={`rd-w${ok ? '' : ' rd-restored'}${own ? ' rd-own' : ''}`}
              data-form={word}
              data-id={number ? `H${number}` : ''}
            >{ok ? word : `[${word}]`}</span>{' '}
          </span>
        ))}
      </p>
    </div>
  );
}

function NewTestamentUse({ use, from, files, onOpen }) {
  const { ref, footnote } = use;
  const verses = useFile(files, `popups/verses/${ref.book}.json`);
  const original = useFile(files, `popups/original/${ref.book}/${ref.c1}.json`);
  if (verses.failed || original.failed) return <p className="rd-muted">{formatRef(ref)} could not be loaded.</p>;
  if (!verses.data || !original.data) return <p className="rd-muted">Loading {formatRef(ref)}…</p>;
  const list = [];
  for (let v = ref.v1; v <= (ref.v2 ?? ref.v1); v++) list.push(v);
  // The marked words belong to this verse only where it is the one verse quoted there.
  const marksAt = (v) => {
    const found = original.data.q?.[v] ?? [];
    const quoted = found.filter(([r]) => r).map(([r]) => r);
    return quoted.length === 1 && quoted[0] === from ? new Set(found.at(-1)[3]) : null;
  };
  const marked = list.some((v) => marksAt(v));
  return (
    <div className="rd-use" data-book={ref.book} data-chapter={ref.c1}>
      <p>
        <button type="button" className="rd-link" onClick={() => onOpen(ref)}>{formatRef(ref)}</button>{' '}
        {list.map((v) => {
          const text = verses.data.v[ref.c1]?.[v];
          return text ? <span key={v}>{list.length > 1 && <sup>{v}</sup>}<EnglishText verse={v} text={text} words={wordsOf(original.data.v[v])} marked={marksAt(v)} /> </span> : null;
        })}
      </p>
      <p lang="grc" className="rd-grc">
        {list.map((v) => <OriginalText key={v} verse={v} original={original.data.v[v]} marked={marksAt(v)} />)}
      </p>
      {!footnote && <p className="rd-muted">It shares Greek wording with the Septuagint of this verse. The translation’s footnotes do not call it a quotation.</p>}
      {marked && <p className="rd-muted">Highlighted: the words it shares with the Septuagint, in the same order.</p>}
    </div>
  );
}

function Father({ place, files }) {
  const [open, setOpen] = useState(false);
  const [greek, setGreek] = useState(false);
  const text = useFile(files, open ? `lang/fathers/text/${fatherFile(place)}` : null);
  const { writing, words, how } = place;
  const all = text.data?.sections ?? [];
  const only = all.filter((s) => s.n === place.section);
  const sections = only.length ? only : all;
  return (
    <li>
      <p className="rd-father-head"><strong>{writing.author === 'Unknown' ? 'An unknown writer' : writing.author}</strong>, {writing.date} · <cite>{fatherCitation(place)}</cite> · {how} here</p>
      {writing.authorship && <p className="rd-muted">{writing.authorship}</p>}
      {!open && words && <p>{words}</p>}
      {open && text.failed && <p className="rd-muted">This could not be loaded.</p>}
      {open && !text.data && !text.failed && <p className="rd-muted">Loading…</p>}
      {open && text.data && (
        <div className="rd-father-text">
          {sections.map((s, i) => (
            <p key={i} lang={greek && s.greek ? 'grc' : undefined}>
              {s.n && <sup>{s.n} </sup>}{greek && s.greek ? <GreekText parts={[[null, s.greek]]} /> : s.text}
            </p>
          ))}
          <p className="rd-muted">{writing.edition}</p>
        </div>
      )}
      <button type="button" className="rd-link" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Read the passage'}</button>
      {open && sections.some((s) => s.greek) && (
        <button type="button" className="rd-link" onClick={() => setGreek(!greek)}>{greek ? 'Show the English' : 'Show the Greek'}</button>
      )}
    </li>
  );
}

function Fathers({ book, chapter, verse, files }) {
  const [all, setAll] = useState(false);
  const writings = useFile(files, 'lang/fathers/writings.json');
  const cited = useFile(files, `lang/fathers/verses/${book}.json`);
  if (writings.failed || cited.failed) return <p className="rd-muted">The early church writings could not be loaded.</p>;
  if (!writings.data || !cited.data) return <p className="rd-muted">Loading…</p>;
  const found = fathersAt(cited.data[chapter], verse, writings.data);
  if (!found.length) return <p>The editors’ notes name this verse nowhere in the {writings.data.length} writings held here. A writer may still use it without a note.</p>;
  return (
    <>
      <ol className="rd-fathers">
        {found.slice(0, all ? undefined : FATHERS_SHOWN).map((place) => (
          <Father key={[place.writing.id, place.chapter, place.section].join()} place={place} files={files} />
        ))}
      </ol>
      {!all && found.length > FATHERS_SHOWN && <button type="button" className="rd-link" onClick={() => setAll(true)}>Show all {found.length} places</button>}
      <p className="rd-muted">These are the places the editors’ footnotes name, so the list is a start: a writer may use the verse where no note says so.</p>
    </>
  );
}

export default function Witnesses({ book, chapter, verse, text, original, notes, readingCode, files, onOpen }) {
  const extra = useFile(files, `witnesses/${book}/${chapter}.json`);
  const links = useFile(files, `lang/chapters/${book}/${chapter}.json`);
  const here = extra.data?.[verse];
  const root = useRef(null);
  const shown = Object.keys(WITNESSES).filter((id) => id !== 'targum' || here?.targum);
  const scrolls = here?.scrolls ?? [];
  const from = refCode({ book, c1: chapter, v1: verse });
  const words = wordsOf(original.v[verse]);
  const uses = usedIn(notes, links.data?.verses[verse]?.links);
  const lxx = greekParts(original.g?.[verse]);
  return (
    <div className="rd-time" ref={root}>
      <p className="rd-lead"><EnglishText verse={verse} text={text} words={words} /> <span className="rd-muted">({readingCode})</span></p>
      <p className="rd-muted">Below is this one verse as each witness gives it. Read down, or choose one. Point at a Hebrew or Greek word for its meaning.</p>
      <ol className="rd-key">
        {shown.map((id) => (
          <li key={id} className={`rd-key-${WITNESSES[id].kind ?? 'scripture'}`}>
            <button type="button" onClick={() => root.current.querySelector(`[data-witness="${id}"]`).scrollIntoView({ block: 'start', behavior: 'smooth' })}>
              <strong>{WITNESSES[id].title}</strong><span>{WITNESSES[id].date}</span>
            </button>
          </li>
        ))}
      </ol>

      <Witness id="hebrew">
        <p lang="he" dir="rtl" className="rd-heb"><OriginalText verse={verse} original={original.v[verse]} /></p>
        {notes.length > 0 && <p className="rd-muted">{readingCode} footnotes:</p>}
        {notes.length > 0 && <ul className="rd-notes">{notes.map((n) => <li key={n}>{n}</li>)}</ul>}
      </Witness>

      <Witness id="scrolls">
        {extra.failed && <p className="rd-muted">The scrolls could not be loaded.</p>}
        {extra.data && !scrolls.length && <p>No scroll keeps a whole word of this verse.</p>}
        {scrolls.map(([name, list]) => <Scroll key={name} name={name} words={list} />)}
        {scrolls.length > 0 && (
          <p className="rd-muted">
            [Brackets]: a word with letters that are damaged or restored by the editors.
            {scrolls.some(([, list]) => list.some(([, , own]) => own)) && <> <span className="rd-own">Marked</span>: a word the Hebrew above does not have in this verse.</>}
          </p>
        )}
      </Witness>

      <Witness id="septuagint">
        {lxx.length ? <p lang="grc" className="rd-grc"><GreekText parts={lxx} /></p> : <p>The Septuagint has no verse matched to this one.</p>}
      </Witness>

      <Witness id="newTestament">
        {uses.map((use) => <NewTestamentUse key={refCode(use.ref)} use={use} from={from} files={files} onOpen={onOpen} />)}
        {!uses.length && (links.data || links.failed) && <p>No quotation of this verse is recorded.</p>}
      </Witness>

      {here?.targum && (
        <Witness id="targum">
          {here.targum_english && <p>{here.targum_english}</p>}
          <p lang="arc" dir="rtl" className="rd-heb">{here.targum}</p>
        </Witness>
      )}

      <Witness id="church">
        <Fathers key={from} book={book} chapter={chapter} verse={verse} files={files} />
      </Witness>
    </div>
  );
}
