import React, { useEffect, useMemo, useRef, useState } from 'react';
import { GENEALOGY_INDEX } from '../../utils/chronology';
import { ERAS, childrenByParent, peopleByEra } from '../../utils/periods';
import { CLASSIFICATION, formatGregorian, theme } from './shared';

const ERA_COLOR = Object.fromEntries(ERAS.map((e) => [e.id, e.color]));

// The genealogy as a family tree: the old viewer's Tree and Lineages tabs in one place. Choosing a
// person opens the same side panel the timeline uses, so the two layouts share one selection. The bar
// beside each name is the colour of their era in the picker, and choosing an era opens the tree there.
export default function FamilyTree({ people, era, selectedPersonId, onSelectPerson }) {
  const byId = useMemo(() => new Map(people.map((p) => [p.id, p])), [people]);
  const [lineage, setLineage] = useState('jesus_line');
  const [expanded, setExpanded] = useState(
    () => new Set(['adam', 'noah', 'shem', 'abraham', 'isaac', 'jacob', 'judah', 'david'])
  );

  // Ancestry of the selected person, Adam first: the path the tree opens to.
  const path = useMemo(() => {
    const out = [];
    let cur = byId.get(selectedPersonId);
    while (cur) {
      out.unshift(cur);
      cur = byId.get(cur.parent_id);
    }
    return out;
  }, [byId, selectedPersonId]);
  const onPath = new Set(path.map((p) => p.id));

  const childrenOf = useMemo(() => childrenByParent(people), [people]);
  const { eraOf, opens } = useMemo(() => peopleByEra(people), [people]);
  const scroller = useRef(null);
  // Where the tree's own frame should turn to once the branches leading there have been drawn: a
  // person chosen by link or name, or the first person of an era. Opening a branch by hand asks for
  // nothing, so the tree stays where it is.
  const turnTo = useRef(null);
  const arrived = useRef(false);
  useEffect(() => {
    // On arrival a person in the link comes before the era.
    if (arrived.current || !selectedPersonId) turnTo.current = opens[era] ?? 'adam';
    arrived.current = true;
    if (!opens[era]) return;
    setExpanded((s) => {
      const n = new Set(s);
      for (const p of people) {
        if (eraOf.get(p.id) !== era) continue;
        for (let up = byId.get(p.parent_id); up; up = byId.get(up.parent_id)) n.add(up.id);
      }
      return n;
    });
    // Once for each era: the chosen person has an effect of their own.
  }, [era, eraOf, opens, people, byId]);
  useEffect(() => {
    if (!selectedPersonId) return;
    // The tree follows fathers, so a wife or mother is found beside her husband.
    const married = byId.get(selectedPersonId)?.spouse_id;
    turnTo.current = byId.get(selectedPersonId)?.parent_id ? selectedPersonId : (married ?? selectedPersonId);
  }, [selectedPersonId, byId]);
  useEffect(() => {
    const frame = scroller.current;
    const row = turnTo.current && frame?.querySelector(`[data-person="${turnTo.current}"]`);
    if (!row) return;
    const [f, r] = [frame.getBoundingClientRect(), row.getBoundingClientRect()];
    const chosen = turnTo.current !== (opens[era] ?? 'adam');
    // A name clicked in the tree is in sight already.
    if (!chosen || r.top < f.top || r.bottom > f.bottom)
      frame.scrollTop += r.top - f.top - (chosen ? f.height / 3 : 0);
    turnTo.current = null;
  });

  const toggle = (id) =>
    setExpanded((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  const inLineage = (p) => lineage === 'all' || p.lineages?.includes(lineage);

  // A son in a single line stands under his father; the tree steps in only where a family branches, or
  // the sixty generations to Jesus would run off the page.
  const Node = ({ person, branch }) => {
    const kids = childrenOf.get(person.id) ?? [];
    const open = expanded.has(person.id) || onPath.has(person.id);
    const selected = person.id === selectedPersonId;
    const cls = CLASSIFICATION[person.data_classification];
    return (
      <div style={{ marginLeft: branch ? '1.1rem' : 0 }}>
        <div
          data-person={person.id}
          className={`ft-row${eraOf.get(person.id) === era ? ' ft-in' : ''}${selected ? ' ft-on' : ''}`}
          style={{ '--tp': ERA_COLOR[eraOf.get(person.id)], opacity: inLineage(person) ? 1 : 0.45 }}
        >
          <button
            onClick={() => kids.length && toggle(person.id)}
            style={{
              width: '1rem',
              background: 'none',
              border: 'none',
              cursor: kids.length ? 'pointer' : 'default',
              color: theme.textMuted,
              padding: 0,
            }}
            aria-label={open ? 'Collapse' : 'Expand'}
          >
            {kids.length ? (open ? '▾' : '▸') : '·'}
          </button>
          <button
            onClick={() => onSelectPerson(person.id)}
            style={{
              background: 'none',
              border: 'none',
              padding: 0,
              cursor: 'pointer',
              color: selected ? theme.primary : theme.text,
              fontWeight: selected || onPath.has(person.id) ? 700 : 500,
              font: 'inherit',
              textAlign: 'left',
            }}
          >
            {person.name}
          </button>
          <span style={{ fontSize: '0.75rem', color: theme.textMuted }}>
            {person.gregorian_year_born != null
              ? `${formatGregorian(person.gregorian_year_born)}${person.gregorian_year_died != null ? ` – ${formatGregorian(person.gregorian_year_died)}` : ''}`
              : ''}
            {cls?.hatched ? ` · ${person.data_classification.toLowerCase()}` : ''}
          </span>
        </div>
        {open && kids.map((k) => <Node key={k.id} person={k} branch={kids.length > 1} />)}
      </div>
    );
  };

  const root = byId.get('adam');
  return (
    <div
      style={{
        background: theme.bgElevated,
        border: `1px solid ${theme.border}`,
        borderRadius: '0.75rem',
        padding: '1rem 1.25rem',
      }}
    >
      <div className="tp-periods ft-lines" role="group" aria-label="Line to follow">
        <button type="button" aria-pressed={lineage === 'all'} onClick={() => setLineage('all')}>
          Everyone
        </button>
        {Object.entries(GENEALOGY_INDEX.lineages).map(([id, l]) => (
          <button
            type="button"
            key={id}
            aria-pressed={lineage === id}
            onClick={() => setLineage(id)}
            title={l.description}
          >
            {l.name}
          </button>
        ))}
      </div>
      {path.length > 1 && (
        <div style={{ fontSize: '0.8rem', color: theme.textMuted, marginBottom: '0.75rem' }}>
          {path.map((p, i) => (
            <span key={p.id}>
              {i > 0 && ' → '}
              <button
                onClick={() => onSelectPerson(p.id)}
                style={{
                  background: 'none',
                  border: 'none',
                  padding: 0,
                  color: theme.primary,
                  cursor: 'pointer',
                  font: 'inherit',
                }}
              >
                {p.name}
              </button>
            </span>
          ))}
          <span> · {path.length} generations</span>
        </div>
      )}
      <div ref={scroller} style={{ maxHeight: '70vh', overflowY: 'auto', fontSize: '0.88rem' }}>
        {root && <Node person={root} />}
      </div>
    </div>
  );
}
