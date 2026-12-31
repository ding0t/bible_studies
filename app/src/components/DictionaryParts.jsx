// The pieces the Dictionary page's entry and its word study share.
import { formatRef } from '../utils/scriptureRefs.js';

export const refOf = ([book, c, v]) => ({ book, c1: c, v1: v, c2: c, v2: v });

export function Original({ id, children, big }) {
  const hebrew = id[0] === 'H';
  return <span className={`dt-orig${hebrew ? ' dt-heb' : ''}${big ? ' dt-big' : ''}`} lang={hebrew ? 'he' : 'grc'} dir={hebrew ? 'rtl' : 'ltr'}>{children}</span>;
}

export function Verses({ places }) {
  const open = (event, place) => {
    event.stopPropagation();
    window.theWayPopups?.open(event.currentTarget, { kind: 'ref', value: refOf(place) });
  };
  return places.map((p) => <button key={p.join()} type="button" className="dt-chip" onClick={(e) => open(e, p)}>{formatRef(refOf(p))}</button>);
}

export function Words({ list, go }) {
  return (
    <div className="dt-chips">
      {list.map(([id, word, meaning, n]) => (
        <button key={id} type="button" className="dt-chip" onClick={() => go({ word: id })}>
          <Original id={id}>{word}</Original> {meaning}{n ? <span className="dt-soft"> ×{n}</span> : null}
        </button>
      ))}
    </div>
  );
}

export function Section({ title, children }) {
  return <section className="dt-section"><h3>{title}</h3>{children}</section>;
}
