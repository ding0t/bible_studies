import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { ERAS, TREE_ERAS, findPlaces, neighbours, periodById, periodsOf } from '../../utils/periods';
import { formatGregorian } from './shared';

// The timeline's own small timeline: the eras in a row, the chosen era's periods under it, and a step
// Earlier or Later. Styles are in docs/content/assets/stylesheets/timeline-picker.css.

const KIND_LABEL = { period: 'Period', person: 'Person', event: 'Event', undated: 'Last days', years: 'Years' };

function describe(place) {
  const { kind, item } = place;
  if (kind === 'years')
    return item.year != null
      ? `The years around ${formatGregorian(item.year)}`
      : `${formatGregorian(item.from)} to ${formatGregorian(item.to)}`;
  return place.label;
}

function when({ kind, item }) {
  if (kind === 'person' && item.gregorian_year_born != null)
    return `born ${formatGregorian(Math.round(item.gregorian_year_born))}`;
  if (kind === 'event' && item.gregorian != null) return formatGregorian(Math.round(item.gregorian));
  if (kind === 'period') return item.hint;
  return '';
}

export function GoTo({ people, events, undated, onGo }) {
  const [text, setText] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const places = useMemo(
    () => findPlaces(text, { people, events, undated }),
    [text, people, events, undated]
  );
  const backwards = places[0]?.kind === 'backwards';
  const options = backwards ? [] : places;
  const showing = open && text.trim().length > 1;

  const choose = (place) => {
    if (!place) return;
    onGo(place);
    setText('');
    setOpen(false);
  };
  const onKeyDown = (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!options.length) return;
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      choose(options[active]);
    } else if (e.key === 'Escape') {
      setOpen(false);
    }
  };

  return (
    <div className="tp-goto">
      <input
        type="text"
        role="combobox"
        aria-label="Go to a person, event or year"
        aria-expanded={showing}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showing && options.length ? `${listId}-${active}` : undefined}
        autoComplete="off"
        placeholder="Go to a person, event or year"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {/* Always in the page, so a screen reader hears the message when it changes. */}
      <div className="tp-hint" role="status" hidden={!showing || options.length > 0}>
        {showing && !options.length
          ? backwards
            ? 'Put the earlier year first, like 1000 BC to AD 100.'
            : 'Nothing by that name. Try David, Exodus, 586 BC, or 1000 BC to AD 100.'
          : ''}
      </div>
      <ul id={listId} role="listbox" aria-label="Places to go" hidden={!showing || !options.length}>
        {options.map((o, i) => (
          <li
            key={`${o.kind}-${o.id}`}
            id={`${listId}-${i}`}
            role="option"
            aria-selected={i === active}
            // The input keeps the focus, so a click lands before the blur closes the list.
            onMouseDown={(e) => e.preventDefault()}
            onMouseMove={() => setActive(i)}
            onClick={() => choose(o)}
          >
            <span className="tp-kind">{KIND_LABEL[o.kind]}</span>
            <span className="tp-name">{describe(o)}</span>
            <span className="tp-when">{when(o)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// Keep the chosen era and period in sight where the rows scroll sideways, moving the row alone.
function useCentred(ref, key) {
  useEffect(() => {
    const row = ref.current;
    const on = row?.querySelector('[aria-pressed="true"]');
    if (!on) return;
    row.scrollLeft = on.offsetLeft - row.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
  }, [ref, key]);
}

/**
 * `range` is the title of a stretch of years chosen in the Go to box, which stands outside the
 * periods until one is chosen again. `tree` is the family tree's picker: eras alone, of those that
 * have people in them.
 */
export default function PeriodPicker({ periodId, range, onChoose, tree = false }) {
  const eras = tree ? TREE_ERAS : ERAS;
  const era = eras.find((e) => e.id === periodById(periodId).era) ?? eras[0];
  const asPeriod = (e) => e && { ...periodsOf(e.id)[0], label: e.label, short: e.label, hint: e.hint };
  const period = tree ? asPeriod(era) : periodById(periodId);
  const periods = tree ? [] : periodsOf(era.id);
  const { earlier, later } = tree
    ? { earlier: asPeriod(eras[eras.indexOf(era) - 1]), later: asPeriod(eras[eras.indexOf(era) + 1]) }
    : neighbours(periodId);
  const eraRow = useRef(null);
  const periodRow = useRef(null);
  const now = useRef(null);
  // Safari leaves a clicked button without the focus, and the arrow keys need it somewhere in here.
  const choose = (id) => {
    onChoose(id);
    if (!now.current?.closest('.tp').contains(document.activeElement))
      now.current?.focus({ preventScroll: true });
  };
  useCentred(eraRow, range ?? era.id);
  useCentred(periodRow, range ?? periodId);

  const onKeyDown = (e) => {
    if (range || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    const next = { ArrowLeft: earlier, ArrowRight: later }[e.key];
    if (!next) return;
    e.preventDefault();
    onChoose(next.id);
    // The button that had the focus may leave with its era.
    now.current?.focus({ preventScroll: true });
  };

  return (
    <div className="tp" style={{ '--tp': era.color }} onKeyDown={onKeyDown}>
      <div className="tp-eras" ref={eraRow} role="group" aria-label="Era">
        {eras.map((e) => (
          <button
            type="button"
            key={e.id}
            style={{ '--tp': e.color }}
            aria-pressed={!range && e.id === era.id}
            onClick={() => choose(periodsOf(e.id)[0].id)}
          >
            <b>{e.label}</b>
            <small>{e.hint}</small>
          </button>
        ))}
      </div>
      {!range && periods.length > 1 && (
        <div className="tp-periods" ref={periodRow} role="group" aria-label={`Periods in ${era.label}`}>
          {periods.map((p) => (
            <button
              type="button"
              key={p.id}
              aria-pressed={p.id === periodId}
              onClick={() => choose(p.id)}
            >
              {p.short}
            </button>
          ))}
        </div>
      )}
      <div className="tp-now">
        {range ? (
          <button type="button" onClick={() => choose(periodId)} aria-label={`Back to ${period.label}`}>
            ← <span>{period.short}</span>
          </button>
        ) : (
          <button
            type="button"
            className={earlier ? undefined : 'tp-none'}
            disabled={!earlier}
            onClick={() => choose(earlier.id)}
            aria-label={earlier ? `Earlier: ${earlier.label}` : undefined}
          >
            ← <span>{earlier?.short}</span>
          </button>
        )}
        <div ref={now} tabIndex={-1} aria-live="polite">
          <b>{range ?? period.label}</b>
          <small>{range ? 'the years you chose' : period.hint}</small>
        </div>
        <button
          type="button"
          className={range || !later ? 'tp-none' : undefined}
          disabled={Boolean(range) || !later}
          onClick={() => choose(later.id)}
          aria-label={later ? `Later: ${later.label}` : undefined}
        >
          <span>{later?.short}</span> →
        </button>
      </div>
    </div>
  );
}
