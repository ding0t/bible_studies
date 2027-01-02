// The Dictionary page's pictures of a word: its journey between the Hebrew, the Septuagint and the New Testament, and the
// family of its root; and the words closest to it, compared. The numbers are export_dictionary.py's and close_words.py's.
import { useState } from 'react';
import { Original, Section, Verses, Words } from './DictionaryParts.jsx';
import { PARTS } from './WordStudy.jsx';
import useFile from './useFile.js';
import { shardOf } from '../utils/dictionary.js';
import { ribbons, ROW } from '../utils/wordPictures.js';

const MOST = 6;
const Word = ({ id, word, go, here }) => (
  <button type="button" className="dt-chip" aria-current={here || undefined} disabled={here} onClick={() => go({ word: id })}><Original id={id}>{word}</Original></button>
);

// One word, and a ribbon to each of the others. `back` draws it the other way: the many on the left, where they came first.
function Flow({ from, rows, values, back, label }) {
  const height = rows.length * ROW;
  return (
    <div className={`dt-flow${back ? ' dt-back-to' : ''}`} style={{ '--rows': rows.length }} role="group" aria-label={label}>
      <div className="dt-flow-from">{from}</div>
      <svg viewBox={`0 0 100 ${height}`} preserveAspectRatio="none" aria-hidden="true">{ribbons(values).map((d, i) => <path key={rows[i].key} d={d} className={rows[i].here ? 'dt-here' : undefined} />)}</svg>
      <ul>{rows.map((row) => <li key={row.key}>{row.body}</li>)}</ul>
    </div>
  );
}

export function Journey({ id, word, list, quoted = [], byId, go }) {
  const hebrew = id[0] === 'H';
  const [shown, rest] = [list.slice(0, MOST), list.slice(MOST)];
  const rows = shown.map(([other, letters, meaning, n, later]) => {
    const taken = hebrew && quoted.find(([, , greek]) => greek === other);
    return {
      key: other,
      body: (
        <>
          <span className="dt-flow-what"><Word id={other} word={letters} go={go} /> {meaning} <span className="dt-soft">×{n.toLocaleString()}</span></span>{' '}
          {hebrew && <span className="dt-soft dt-flow-on">{later ? `→ New Testament ×${later.toLocaleString()}` : 'not in the New Testament'}{taken && <>, as at <Verses places={[taken[1]]} /></>}</span>}
        </>
      ),
    };
  });
  const from = <><Word id={id} word={word} here /><span className="dt-soft">{hebrew ? 'in the Hebrew Bible' : 'in the Septuagint'}{!hebrew && byId.get(id) ? ', then the New Testament' : ''}</span></>;
  const title = hebrew ? 'Its journey into Greek' : 'The Hebrew behind it';
  if (rows.length < 2) return <Section title={title}>{rows[0].body}</Section>;
  return (
    <Section title={title}>
      <p className="dt-soft">{hebrew
        ? 'The Greek words the Septuagint chose for it, which the apostles then had to hand. A thicker band is a commoner choice.'
        : 'The Hebrew words the Septuagint used it for, before the New Testament was written. A thicker band is a commoner use.'}</p>
      <Flow from={from} rows={rows} values={shown.map((row) => row[3])} back={!hebrew} label={hebrew ? 'From the Hebrew to the Greek' : 'From the Hebrew words to this one'} />
      {rest.length > 0 && <><p className="dt-soft">And less often:</p><Words list={rest} go={go} /></>}
    </Section>
  );
}

// A word with no known root, and no word that grew from it, is only listed with its relations.
export function Family({ id, word, meaning, uses: own, root, source, list, byId, go }) {
  const [all, setAll] = useState(false);
  const hebrew = id[0] === 'H';
  const top = root ? { id: root[0], word: root[1], meaning: root[3] } : { id, word, meaning };
  const members = [...(root ? [[id, word, meaning]] : []), ...list.filter(([other]) => other !== top.id)];
  const shown = all ? members : members.slice(0, MOST + 1);
  const uses = (other) => (other === id ? own : byId.get(other)?.uses) ?? 0;
  const rows = shown.map(([other, letters, says]) => ({
    key: other + letters,
    here: other === id,
    body: <span className="dt-flow-what"><Word id={other} word={letters} go={go} here={other === id} /> {other === id ? <b>{says}</b> : says} <span className="dt-soft">×{uses(other).toLocaleString()}</span></span>,
  }));
  if ((!root && !source) || rows.length < 2) return <Section title={hebrew ? 'From the same root' : 'Related words'}><Words list={list} go={go} /></Section>;
  return (
    <Section title={hebrew ? 'The family of its root' : 'The family it belongs to'}>
      <Flow from={<><Word id={top.id} word={top.word} go={go} here={top.id === id} /><span>{top.meaning}</span></>} rows={rows} values={shown.map(([other]) => Math.sqrt(uses(other)))} label="From the root to the words that grew from it" />
      {members.length > shown.length && <button type="button" className="dt-back" onClick={() => setAll(true)}>Show {members.length - shown.length} more</button>}
      <p className="dt-soft">{hebrew ? 'As Brown–Driver–Briggs groups them.' : 'As Strong’s derives them.'} Words of one family can drift far apart, so each is known by its own verses.</p>
    </Section>
  );
}

// The word itself stands first, so the eye can run down each column.
export function Close({ id, byId, files, go }) {
  const own = byId.get(id);
  const file = useFile(files, `close/${shardOf(id)}.json`);
  const found = file.data?.[id];
  if (!found || !own) return null;
  const home = (part) => (part < 0 ? <span className="dt-soft">–</span> : PARTS[id[0]][part][0]);
  const line = (other, met, here) => {
    const word = here ? own : byId.get(other[0]);
    return word && (
      <tr key={other[0]} className={here ? 'dt-here' : undefined}>
        <th scope="row"><Word id={word.id} word={word.word} go={go} here={here} /> <span>{word.meaning}</span></th>
        <td>×{word.uses.toLocaleString()}</td>
        <td>{home(other[4])}</td>
        <td>{met}</td>
      </tr>
    );
  };
  return (
    <>
      {found.c && (
        <Section title="Close words compared">
          <div className="dt-scroll">
            <table className="dt-close">
              <thead><tr><th scope="col">Word</th><th scope="col">Used</th><th scope="col">Most at home in</th><th scope="col">They meet</th></tr></thead>
              <tbody>
                {line([id, 0, 0, 0, found.p], '', true)}
                {found.c.map((other) => line(other, other[1] ? <>{other[1]} {other[1] === 1 ? 'verse' : 'verses'}, <Verses places={[other[2]]} />{other[1] > 1 && ' first'}</> : <span className="dt-soft">never</span>))}
              </tbody>
            </table>
          </div>
          <p className="dt-soft">{found.c.some((other) => other[3]) ? 'Chosen from the United Bible Societies’ synonyms, and by a computer’s reading of what each means.' : 'Chosen by a computer from words the United Bible Societies put under the same subject.'} Where two meet in a verse is the best place to see them differ.</p>
        </Section>
      )}
      {found.o && <Section title="Its opposites"><Words list={found.o.map((other) => byId.get(other)).filter(Boolean).map((word) => [word.id, word.word, word.meaning])} go={go} /></Section>}
    </>
  );
}
