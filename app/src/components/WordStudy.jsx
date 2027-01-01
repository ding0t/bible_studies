// What the text shows about a word (references/build/word_studies.py): every verse it stands in, chosen by book, by
// English or by verb form, and the words it keeps company with. Part of the Dictionary page.
import { useMemo, useState } from 'react';
import { Original, Section, Verses, Words, refOf } from './DictionaryParts.jsx';
import useFile from './useFile.js';
import { markIn, parseUses, piecesOf, shardOf, versesOf } from '../utils/dictionary.js';
import { bookName, formatRef } from '../utils/scriptureRefs.js';

export const PARTS = {
  H: [['Law', 'Gen Exod Lev Num Deut', 'the Law'], ['History', 'Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth', 'the books of history'], ['Poetry', 'Job Ps Prov Eccl Song', 'the books of poetry'],
    ['Prophets', 'Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal', 'the Prophets']],
  G: [['Gospels', 'Matt Mark Luke John', 'the Gospels'], ['Acts', 'Acts'], ['Paul’s letters', 'Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm', 'Paul’s letters'],
    ['Other letters', 'Heb Jas 1Pet 2Pet 1John 2John 3John Jude', 'the other letters'], ['Revelation', 'Rev']],
};
// What a stem usually does. The verb and its verse decide.
const STEMS = {
  Qal: 'the plain action', Niphal: 'done to someone, or to oneself', Piel: 'often stronger, or bringing it about', Pual: 'the Piel, done to someone',
  Hiphil: 'causing it', Hophal: 'being caused to', Hithpael: 'to or for oneself', Peal: 'the plain action', Pael: 'often stronger, or bringing it about',
  Haphel: 'causing it', Aphel: 'causing it', Active: 'doing it', Passive: 'having it done to one', Middle: 'to or for oneself',
};
const STEP = 8;

function Verse({ place, english, times, files }) {
  const [book, c, v] = place;
  const file = useFile(files, `popups/verses/${book}.json`);
  const text = file.data?.v[c]?.[v];
  const marked = text && markIn(text, english);
  return (
    <li className="dt-verse">
      <Verses places={[place]} />{' '}
      {text ? (marked ? <>{marked[0]}<mark>{marked[1]}</mark>{marked[2]}</> : text) : file.failed ? <span className="dt-soft">The verse could not be loaded.</span> : '…'}
      {times > 1 && <span className="dt-soft"> (×{times} here)</span>}
      {marked === null && english && <span className="dt-soft"> (“{english}”)</span>}
    </li>
  );
}

function Books({ id, uses, books, picked, pick }) {
  const [even, setEven] = useState(false);
  const count = {};
  for (const use of uses) count[use.book] = (count[use.book] ?? 0) + 1;
  const height = (book) => (count[book] ? (even ? count[book] / books[book] : count[book]) : 0);
  const top = Math.max(...Object.keys(count).map(height), 1e-9);
  return (
    <div className="dt-books">
      <div className="dt-bars">
        {PARTS[id[0]].map(([part, list]) => {
          const of = list.split(' ');
          const n = of.reduce((sum, book) => sum + (count[book] ?? 0), 0);
          return (
            <div key={part} className="dt-part" style={{ flexGrow: of.length }}>
              <div className="dt-part-bars">
                {of.map((book) => (
                  <button key={book} type="button" disabled={!count[book]} aria-pressed={picked === book} title={`${bookName(book)}: ${count[book] ?? 0}`}
                    aria-label={`${bookName(book)}, ${count[book] ?? 0} ${count[book] === 1 ? 'use' : 'uses'}`} onClick={() => pick(picked === book ? null : book)}>
                    <span style={{ height: `${count[book] ? Math.max(4, (100 * height(book)) / top) : 0}%` }} />
                  </button>
                ))}
              </div>
              {of.length > 1
                ? <button type="button" className="dt-part-name" disabled={!n} aria-pressed={picked === part} onClick={() => pick(picked === part ? null : part)}>{part} <span className="dt-soft">{n}</span></button>
                : <span className="dt-part-name">{part} <span className="dt-soft">{n}</span></span>}
            </div>
          );
        })}
      </div>
      <button type="button" className="dt-link" aria-pressed={even} onClick={() => setEven(!even)}>{even ? 'Show plain counts' : 'Allow for the length of each book'}</button>
    </div>
  );
}

export function Explorer({ id, study, english, files }) {
  const uses = useMemo(() => parseUses(study.u), [study.u]);
  const sizes = useFile(files, 'dictionary/books.json');
  const [book, setBook] = useState(null);
  const [said, setSaid] = useState(null);
  const [form, setForm] = useState(null);
  const [shown, setShown] = useState(STEP);
  const choose = (set) => (value) => { set(value); setShown(STEP); };
  const partOf = PARTS[id[0]].find(([name]) => name === book && name !== 'Acts');
  const part = partOf?.[1].split(' ');
  const inBook = (use) => !book || (part ? part.includes(use.book) : use.book === book);
  const fits = (use, but) => (but === 'book' || inBook(use)) && (but === 'said' || said === null || use.said === said) && (but === 'form' || form === null || use.form === form);
  const tally = (key) => {
    const n = {};
    for (const use of uses) if (fits(use, key) && use[key] !== null) n[use[key]] = (n[use[key]] ?? 0) + 1;
    return n;
  };
  const [bySaid, byForm] = [tally('said'), tally('form')];
  const chosen = book || said !== null || form !== null;
  const wordOf = (use) => english[use.said]?.[0];
  const lines = versesOf(uses.filter((use) => fits(use)));
  const first = chosen || !study.k ? null : study.k.map((k) => lines.find((l) => l.book === k[0] && l.c === k[1] && l.v === k[2])).filter(Boolean);
  const list = first ?? lines.slice(0, shown);
  const formsOf = (at) => {
    const n = {};
    for (const use of uses) if (use.form === at && use.said !== null) n[use.said] = (n[use.said] ?? 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([i]) => english[i][0]).join(', ');
  };
  const about = [said !== null && `“${english[said][0]}”`, form !== null && study.s[form], book && (partOf?.[2] ?? bookName(book))].filter(Boolean).join(', ');
  return (
    <Section title="Where it stands">
      {uses.length > 3 && sizes.data && <Books id={id} uses={uses.filter((use) => fits(use, 'book'))} books={sizes.data[id[0]]} picked={book} pick={choose(setBook)} />}
      {english.length > 0 && (
        <div className="dt-chips" role="group" aria-label="How the BSB translates it">
          <span className="dt-soft">In English</span>
          {english.map(([word], i) => (bySaid[i] || said === i) && (
            <button key={word} type="button" className="dt-chip" aria-pressed={said === i} onClick={() => choose(setSaid)(said === i ? null : i)}>{word} <span className="dt-soft">×{bySaid[i] ?? 0}</span></button>
          ))}
        </div>
      )}
      {study.s && (
        <div className="dt-forms" role="group" aria-label="By the form of the verb">
          {study.s.map((name, i) => (
            <button key={name} type="button" aria-pressed={form === i} disabled={!byForm[i] && form !== i} onClick={() => choose(setForm)(form === i ? null : i)}>
              <b>{name}</b> <span className="dt-soft">×{byForm[i] ?? 0}</span>
              <span>{formsOf(i)}{STEMS[name] && <span className="dt-soft"> · {STEMS[name]}</span>}</span>
            </button>
          ))}
        </div>
      )}
      <p className="dt-soft" aria-live="polite">
        {chosen ? `${lines.length.toLocaleString()} ${lines.length === 1 ? 'verse' : 'verses'}: ${about}. ` : first ? 'A leading verse for each of its main translations. Choose a book, a translation or a form for the rest. ' : ''}
        {chosen && <button type="button" className="dt-link" onClick={() => { setBook(null); setSaid(null); setForm(null); setShown(STEP); }}>Clear</button>}
      </p>
      <ul className="dt-verses">{list.map((line) => <Verse key={line.key} place={[line.book, line.c, line.v]} times={line.times} english={wordOf(line)} files={files} />)}</ul>
      {!first && lines.length > shown && <button type="button" className="dt-back" onClick={() => setShown(shown + 3 * STEP)}>Show more ({(lines.length - shown).toLocaleString()} left)</button>}
    </Section>
  );
}

function Met({ list, go }) {
  return (
    <ul className="dt-met">
      {list.map(([id, word, meaning, n, place]) => (
        <li key={id + meaning}>
          <button type="button" className="dt-chip" onClick={() => go({ word: id })}><Original id={id}>{word}</Original> {meaning}</button>{' '}
          <span className="dt-soft">×{n}</span> <Verses places={[place]} />
        </li>
      ))}
    </ul>
  );
}

export function Around({ id, study, go }) {
  const tongue = id[0] === 'H' ? 'Hebrew' : 'Greek';
  return (
    <>
      {study.by && <Section title="Who does it"><Words list={study.by} go={go} /><p className="dt-soft">From the {study.of === 1 ? 'one place' : `${study.of} places`} where the doer is named, each “he” or “they” traced to its noun.</p></Section>}
      {study.to && <Section title="What it is done to"><Words list={study.to} go={go} /></Section>}
      {study.had && <Section title="What is done with it"><Words list={study.had} go={go} /></Section>}
      {study.does && <Section title="What it does"><Words list={study.does} go={go} /></Section>}
      {study.c && <Section title="The company it keeps"><p className="dt-soft">Words that share its verses at least three times as often as chance would bring them together, with the number of verses and the first of them.</p><Met list={study.c} go={go} /></Section>}
      {study.a && <Section title="Its partners in poetry"><p className="dt-soft">Hebrew poets say a thing and then say it again. These words stand in the other half of the line.</p><Met list={study.a} go={go} /></Section>}
      {study.w?.map(([english, others]) => <Section key={english} title={`Other ${tongue} words translated “${english}”`}><Words list={others} go={go} /></Section>)}
    </>
  );
}

export function TakenUp({ id, list, files, go }) {
  const [all, setAll] = useState(false);
  return (
    <Section title={id[0] === 'H' ? 'Taken up in the New Testament' : 'From the Old Testament'}>
      {(all ? list : list.slice(0, 2)).map(([there, here, other, word, meaning]) => (
        <div key={here.join() + other + meaning} className="dt-pair">
          <ul className="dt-verses"><Verse place={there} files={files} /><Verse place={here} files={files} /></ul>
          <p>{id[0] === 'H' ? 'Here its Greek is' : 'Here it answers to the Hebrew'} <button type="button" className="dt-chip" onClick={() => go({ word: other })}><Original id={other}>{word}</Original> {meaning}</button></p>
        </div>
      ))}
      {list.length > 2 && !all && <button type="button" className="dt-back" onClick={() => setAll(true)}>Show {list.length - 2} more</button>}
    </Section>
  );
}

function Text({ id, letters, files }) {
  const file = useFile(files, `dictionary/articles/${shardOf(id)}.json`);
  if (file.failed) return <p role="alert">The article could not be loaded.</p>;
  if (!file.data) return <p className="dt-soft">Loading…</p>;
  const found = file.data[id]?.[letters];
  if (!found) return <p className="dt-soft">There is no longer article for this word.</p>;
  const open = (event, ref) => {
    const [book, c, v] = ref.split(/[ :]/);
    event.stopPropagation();
    window.theWayPopups?.open(event.currentTarget, { kind: 'ref', value: refOf([book, Number(c), Number(v)]) });
  };
  return (
    <div className="dt-article">
      <p className="dt-soft">
        {found[0] === 'BDB'
          ? 'Brown, Driver and Briggs, 1906. “‖” marks a parallel, and “J”, “E”, “P” and “R” follow a theory of the day about who wrote the books of Moses.'
          : 'Abbott-Smith, 1922. “LXX” is the Septuagint.'}
      </p>
      {found[1].split('\n').map((line, i) => (
        <p key={i}>
          {piecesOf(line).map((piece, at) => {
            if (piece.hebrew) return <bdi key={at} lang="he">{piece.hebrew}</bdi>;
            if (!piece.ref) return piece.text;
            const [book, c, v] = piece.ref.split(/[ :]/);
            return <button key={at} type="button" className="dt-link" onClick={(e) => open(e, piece.ref)}>{formatRef(refOf([book, Number(c), Number(v)]))}</button>;
          })}
        </p>
      ))}
    </div>
  );
}

export function Article({ id, letters, files }) {
  const [open, setOpen] = useState(false);
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Read the full {id[0] === 'H' ? 'Brown–Driver–Briggs' : 'Abbott-Smith'} article</summary>
      {open && <Text id={id} letters={letters} files={files} />}
    </details>
  );
}
