import React, { useEffect, useMemo, useState } from 'react';
import {
  CHRONOLOGY,
  GENEALOGY_INDEX,
  amToGregorian,
  gregorianToAm,
  loadEvents,
  loadGenealogyPeople,
  mergePeopleWithVariant,
} from '../../utils/chronology';
import {
  BASE_WIDTH,
  CORE_ONLY_SPAN,
  EPOCH_META,
  LAYER_META,
  LIFE_EVENTS_SPAN,
  VARIANT_META,
  chip,
  formatGregorian,
  labelInk,
  markerDateFor,
  sectionLabel,
  theme,
} from './shared';
import { presentAm } from '../../utils/historyChart';
import { PERIODS, periodById, periodForHour } from '../../utils/periods';
import PeriodPicker, { GoTo } from './PeriodPicker';
import TimeChart from './TimeChart';
import PersonPanel from './PersonPanel';
import DetailPanel from './DetailPanel';
import FutureSequence from './FutureSequence';
import LastDays from './LastDays';
import LastDaysSheet from './LastDaysSheet';
import DatedSequence from './DatedSequence';
import PassionChart from './PassionChart';
import WeekChart from './WeekChart';
import FamilyTree from './FamilyTree';
import HistoryChart from './HistoryChart';

// Three views of one set of data: the printable Chart, the zoomable Timeline (labelled Explore) and
// the Family tree.
// The view lives in the address bar so any view can be shared: #christ&view=chart,
// #kingdom-exile&person=hezekiah, #view=family&person=abraham. The Chart adds its print options
// (sheets, scale, ink, off), which HistoryChart reads and reports back.
const VIEWS = [
  { id: 'chart', label: 'Print chart' },
  { id: 'timeline', label: 'Explore' },
  { id: 'family', label: 'Family tree' },
];

// The Chart is an A4 sheet: on a phone its type would be too small to read, so a phone opens on the
// Timeline. A link that names a period or a person was shared from the Timeline before the Chart
// existed, and still opens there.
function defaultView(fromHash) {
  if (fromHash.period || fromHash.years || fromHash.person || fromHash.event) return 'timeline';
  if (typeof window === 'undefined' || !window.matchMedia) return 'timeline';
  return window.matchMedia('(min-width: 900px)').matches ? 'chart' : 'timeline';
}

function readHash() {
  if (typeof window === 'undefined') return {};
  const out = {};
  for (const part of window.location.hash.replace(/^#/, '').split('&').filter(Boolean)) {
    const [k, v] = part.split('=');
    if (v === undefined) out.period = decodeURIComponent(k);
    else out[k] = decodeURIComponent(v);
  }
  if (out.period && !PERIODS.some((p) => p.id === out.period)) delete out.period;
  const am = out.am?.match(/^(\d+)-(\d+)$/)?.slice(1).map(Number);
  if (am && am[0] < am[1]) out.years = am;
  return out;
}

function hashFor({ period, years, person, view, fallbackView, chartOptions, journey }) {
  const parts = [];
  if (years) parts.push(`am=${years.map((y) => Math.max(0, Math.round(y))).join('-')}`);
  else if (period && period !== 'week') parts.push(period);
  if (view && view !== fallbackView) parts.push(`view=${view}`);
  if (person) parts.push(`person=${person}`);
  if (view === 'chart' && chartOptions) parts.push(...chartOptions);
  if (view !== 'family' && period === 'last-days') parts.push(...journey);
  return parts.length ? `#${parts.join('&')}` : '';
}

// The undated events have two homes: the step-by-step view holds the ones its stages name, and the
// week's own axis holds the scenes inside the seven years.
const JOURNEY_IDS = new Set(CHRONOLOGY.future_sequence.scenes.flatMap((s) => s.events));

const DATED_EVENTS = loadEvents();
// Years shown either side of an event opened by name or by link.
const EVENT_MARGIN = 40;

// The end of a range as a reader should see it. The eighth day counts no years, and a year past
// today is not dated (Mark 13:32), so neither gets a calendar year.
function rangeEndLabel(amEnd, epochId) {
  if (amEnd > CHRONOLOGY.eighth_day.am_start) return 'the new creation';
  if (amEnd > presentAm()) return 'the years not yet dated';
  return formatGregorian(amToGregorian(Math.round(amEnd), epochId));
}

function Explorer({
  events = [],
  initialPeriod = null,
  initialView = null,
  initialPerson = null,
}) {
  const fromHash = useMemo(() => readHash(), []);
  const [activeVariants, setActiveVariants] = useState(['mt']);
  const [activeEpochs, setActiveEpochs] = useState(['genealogy']);
  const [layers, setLayers] = useState({
    genealogy: true,
    genesis: true,
    anchor: true,
    archaeology: true,
    artifact: true,
    milestone: true,
    life: true,
    event: true,
  });
  const [periodId, setPeriodId] = useState(() => initialPeriod ?? fromHash.period ?? 'week');
  const fallbackView = useMemo(() => defaultView(fromHash), [fromHash]);
  const [view, setView] = useState(() =>
    VIEWS.some((v) => v.id === (initialView ?? fromHash.view))
      ? (initialView ?? fromHash.view)
      : fallbackView
  );
  const [chartOptions, setChartOptions] = useState([]);
  const [journey, setJourney] = useState([]);
  const [place, setPlace] = useState(() => ({ event: fromHash.event, follow: fromHash.follow, visit: 0 }));
  const [personId, setPersonId] = useState(() => initialPerson ?? fromHash.person ?? null);
  const [custom, setCustom] = useState(() => (fromHash.period ? null : (fromHash.years ?? null)));
  const [zoom, setZoom] = useState(1);
  const [selected, setSelected] = useState(null);
  const [showEveryone, setShowEveryone] = useState(false);

  const hash = hashFor({
    period: periodId,
    years: custom,
    person: personId,
    view,
    fallbackView,
    chartOptions,
    journey,
  });
  useEffect(() => {
    const { history, location } = window;
    history.replaceState(null, '', hash || location.pathname);
    if (!hash) return undefined;
    // The theme's navigation.tracking puts the nearest heading in the address after a scroll, which would
    // drop the view a reader is about to copy, or to come Back to. Putting it back afterwards loses to a
    // quick click on a link, so its writes to this page's hash are refused while a view is open.
    const write = history.replaceState;
    history.replaceState = (state, title, url) => {
      const to = url && new URL(url, location.href);
      if (to && to.pathname === location.pathname && to.hash !== hash) return;
      write.call(history, state, title, url);
    };
    return () => {
      history.replaceState = write;
    };
  }, [hash]);

  const genealogyPeople = useMemo(() => loadGenealogyPeople(), []);
  const primaryEpoch = activeEpochs[0] ?? 'genealogy';
  const period = periodById(periodId) ?? PERIODS[0];
  const isFuture = !custom && Boolean(period.future);
  const isDated = !custom && Boolean(period.dated);

  const [amStart, amEnd] = useMemo(() => {
    if (custom) return custom;
    if (period.am) return period.am;
    if (period.greg) return period.greg.map((g) => gregorianToAm(g, primaryEpoch));
    return [0, 7000];
  }, [custom, period, primaryEpoch]);
  const span = amEnd - amStart;
  const width = BASE_WIDTH * zoom;

  const toggleInList = (list, setList, id) =>
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  const toggleLayer = (id) => setLayers((l) => ({ ...l, [id]: !l[id] }));
  const choosePeriod = (id) => {
    setCustom(null);
    setPeriodId(id);
    setSelected(null);
  };
  const showRange = (a, b) => {
    setCustom([a, b]);
    setSelected(null);
    setView((v) => (v === 'family' ? 'timeline' : v));
  };
  const rangeTitle = custom
    ? `${formatGregorian(amToGregorian(Math.round(amStart), primaryEpoch))} to ${rangeEndLabel(amEnd, primaryEpoch)}`
    : null;

  const lanes = useMemo(
    () =>
      activeVariants.map((variantId) => ({
        variantId,
        // == null: a person absent from a tradition (Cainan outside the LXX) has undefined years.
        people: mergePeopleWithVariant(genealogyPeople, variantId).filter(
          (p) => p.gregorian_year_born != null
        ),
      })),
    [activeVariants, genealogyPeople]
  );
  const allPeople = lanes[0]?.people ?? mergePeopleWithVariant(genealogyPeople, 'mt');
  const person = personId
    ? (allPeople.find((p) => p.id === personId) ?? genealogyPeople.find((p) => p.id === personId))
    : null;

  // Every dated marker in one shape, from the one event list.
  const markers = useMemo(() => {
    const out = [];
    for (const e of loadEvents()) {
      if (e.am == null) continue;
      const layer = {
        genesis: 'genesis',
        anchor: 'anchor',
        archaeology: 'archaeology',
        artifact: 'artifact',
        milestone: 'milestone',
        life: 'life',
      }[e.source];
      if (!layer) continue; // the AD 33 sequence has its own hour-level views
      const am =
        e.source === 'anchor' || e.source === 'archaeology' || e.source === 'artifact'
          ? gregorianToAm(e.gregorian_year, primaryEpoch)
          : e.am;
      out.push({
        ...e,
        layer,
        am,
        amTo: e.am_end ?? am,
        scripture: e.refs,
        note: e.note ?? e.description,
      });
    }
    for (const e of events || []) {
      if (typeof e.zadok_year === 'number')
        out.push({
          ...e,
          id: e.slug,
          label: e.title,
          layer: 'event',
          am: e.zadok_year,
          amTo: e.zadok_year,
        });
    }
    return out;
  }, [primaryEpoch, events]);

  const visibleMarkers = useMemo(
    () =>
      markers
        .filter((m) => layers[m.layer])
        .filter((m) => m.layer !== 'anchor' || m.core || span <= CORE_ONLY_SPAN)
        .filter((m) => m.layer !== 'life' || span <= LIFE_EVENTS_SPAN)
        .filter((m) => m.amTo >= amStart && m.am <= amEnd)
        .sort((a, b) => a.am - b.am),
    [markers, layers, amStart, amEnd, span]
  );

  const markerDate = (m) => markerDateFor(m, primaryEpoch, amToGregorian);
  const selectPerson = (id) => {
    setPersonId(id);
    setSelected(null);
  };
  const focusLife = (p) => {
    const pad = Math.max(10, Math.round((p.zadok_year_died - p.zadok_year_born) * 0.15));
    showRange(p.zadok_year_born - pad, p.zadok_year_died + pad);
  };
  const selectEvent = (e) => {
    if (e.source === 'passion') {
      setPeriodId(periodForHour(e.hour ?? e.at, e.detail));
      setCustom(null);
      setView('timeline');
      setSelected({ kind: 'dated', ...e });
      return;
    }
    const am = e.am ?? 0;
    setSelected({
      kind: 'marker',
      ...e,
      layer: e.source === 'passion' ? 'milestone' : e.source === 'genesis' ? 'genesis' : e.source,
      am,
      amTo: am,
      scripture: e.refs,
      note: e.note ?? e.description,
    });
  };

  const openUndated = (e) => {
    const id = JOURNEY_IDS.has(e.id) ? 'last-days' : 'week70';
    setCustom(null);
    setPeriodId(id);
    setPlace((p) => ({ event: e.id, visit: p.visit + 1 }));
    setView('timeline');
    setSelected({ kind: 'future', ...e });
  };
  const goTo = ({ kind, id, item }) => {
    if (kind === 'period') {
      choosePeriod(id);
      setView((v) => (v === 'family' ? 'timeline' : v));
    } else if (kind === 'years')
      showRange(gregorianToAm(item.from, primaryEpoch), gregorianToAm(item.to, primaryEpoch));
    else if (kind === 'undated') openUndated(item);
    else if (kind === 'event') {
      if (item.source !== 'passion') showRange(item.am - EVENT_MARGIN, item.am + EVENT_MARGIN);
      selectEvent(item);
    } else {
      // The tree finds the person where they stand; the other views turn to their years.
      if (view !== 'family' && item.zadok_year_born != null && item.zadok_year_died != null)
        focusLife(item);
      selectPerson(id);
    }
  };

  // #event=<id> opens one event's panel, so a study can link a row of its table to the timeline.
  // Without a period in the link, the view centres on the event.
  useEffect(() => {
    const undated = CHRONOLOGY.future_sequence.events.find((x) => x.id === fromHash.event);
    if (undated) {
      if (!fromHash.period) setPeriodId(JOURNEY_IDS.has(undated.id) ? 'last-days' : 'week70');
      setSelected({ kind: 'future', ...undated });
      return;
    }
    const e = fromHash.event && loadEvents().find((x) => x.id === fromHash.event);
    if (!e || e.am == null) return;
    if (!fromHash.period && !fromHash.years) showRange(e.am - EVENT_MARGIN, e.am + EVENT_MARGIN);
    selectEvent(e);
    // Once, on arrival: the hash is read a single time, like the period and person.
  }, []);

  const card = {
    padding: '1rem 1.25rem',
    background: theme.cardBg,
    border: `1px solid ${theme.border}`,
    borderRadius: '0.75rem',
    marginBottom: '0.75rem',
  };

  return (
    <div
      style={{
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        color: theme.text,
      }}
    >
      <div className="hc-controls" style={card}>
        <div className="tp-bar">
          <div className="tp-views" role="group" aria-label="View">
            {VIEWS.map((v) => (
              <button
                type="button"
                key={v.id}
                aria-pressed={view === v.id}
                onClick={() => setView(v.id)}
              >
                {v.label}
              </button>
            ))}
          </div>
          <GoTo
            people={allPeople}
            events={DATED_EVENTS}
            undated={CHRONOLOGY.future_sequence.events}
            onGo={goTo}
          />
        </div>
        <PeriodPicker
          key={view === 'family' ? 'tree' : 'time'}
          tree={view === 'family'}
          periodId={period.id}
          range={view === 'family' ? null : rangeTitle}
          onChoose={choosePeriod}
        />
      </div>

      <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <div style={{ flex: '1 1 600px', minWidth: 0 }}>
          {view === 'chart' ? (
            isDated ? (
              <PassionChart period={period} />
            ) : isFuture && periodId === 'week70' ? (
              <WeekChart period={period} />
            ) : isFuture ? (
              <LastDaysSheet
                initialFollow={place.follow}
                onHashParts={setJourney}
                onOpenStep={(event, follow) => {
                  setPlace({ event, follow, visit: place.visit + 1 });
                  setPeriodId('last-days');
                  setView('timeline');
                }}
              />
            ) : (
              <>
                <HistoryChart
                  amStart={amStart}
                  amEnd={amEnd}
                  title={rangeTitle ?? period.label}
                  slug={custom ? 'range' : periodId}
                  daniel={!custom && periodId === 'daniel'}
                  onSelectEvent={selectEvent}
                  onSelectPerson={selectPerson}
                  onOptionsChange={setChartOptions}
                />
                <div className="hc-controls">
                  <DetailPanel
                    selected={selected?.kind === 'marker' ? selected : null}
                    theme={theme}
                    activeEpochs={activeEpochs}
                    markerDate={markerDate}
                  />
                </div>
              </>
            )
          ) : view === 'family' ? (
            <FamilyTree
              people={allPeople}
              era={period.era}
              selectedPersonId={personId}
              onSelectPerson={selectPerson}
            />
          ) : isDated ? (
            <DatedSequence
              period={period}
              theme={theme}
              width={width}
              selected={selected}
              setSelected={setSelected}
            />
          ) : isFuture && periodId === 'last-days' ? (
            <LastDays
              key={place.visit}
              initialEvent={place.event}
              initialFollow={place.follow}
              onHashParts={setJourney}
              onOpenPeriod={choosePeriod}
              onOpenSheet={(event, follow) => {
                setPlace({ event, follow, visit: place.visit + 1 });
                setView('chart');
              }}
            />
          ) : isFuture ? (
            <FutureSequence
              period={period}
              theme={theme}
              width={width}
              selected={selected}
              setSelected={setSelected}
            />
          ) : (
            <>
              <div className="tp-show" style={card}>
                <details>
                  <summary>
                    What to show <span>lifespans, markers, other chronologies</span>
                  </summary>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.25rem' }}>
                <div>
                  <div style={sectionLabel}>PEOPLE</div>
                  <div
                    style={{
                      display: 'flex',
                      gap: '0.5rem',
                      flexWrap: 'wrap',
                      alignItems: 'center',
                    }}
                  >
                    <button
                      style={chip(layers.genealogy, '#2563eb')}
                      onClick={() => toggleLayer('genealogy')}
                    >
                      Lifespans
                    </button>
                    {layers.genealogy && span > 2000 && (
                      <button
                        style={chip(showEveryone, '#2563eb')}
                        onClick={() => setShowEveryone((v) => !v)}
                      >
                        {showEveryone ? 'Everyone' : 'Key people only'}
                      </button>
                    )}
                  </div>
                </div>
                <div>
                  <div style={sectionLabel}>MARKERS</div>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {Object.entries(LAYER_META).map(([id, meta]) => (
                      <button
                        key={id}
                        style={chip(layers[id], meta.color)}
                        onClick={() => toggleLayer(id)}
                      >
                        {meta.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <div style={sectionLabel}>COMPARE</div>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {Object.entries(VARIANT_META).map(([id, meta]) => (
                      <button
                        key={id}
                        style={chip(activeVariants.includes(id), meta.color)}
                        onClick={() => toggleInList(activeVariants, setActiveVariants, id)}
                        title={GENEALOGY_INDEX.timeline_variants[id]?.description}
                      >
                        {meta.label}
                      </button>
                    ))}
                    {CHRONOLOGY.epochs.map((epoch) => (
                      <button
                        key={epoch.id}
                        style={chip(activeEpochs.includes(epoch.id), EPOCH_META[epoch.id].color)}
                        onClick={() => toggleInList(activeEpochs, setActiveEpochs, epoch.id)}
                        title={epoch.note}
                      >
                        {epoch.name} ({formatGregorian(epoch.am0_gregorian)})
                      </button>
                    ))}
                  </div>
                </div>
                  </div>
                </details>
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.5rem',
                  }}
                >
                  <button
                    style={chip(false, theme.textMuted)}
                    onClick={() => setZoom((z) => Math.max(0.5, z - 0.25))}
                  >
                    − Zoom
                  </button>
                  <span
                    style={{
                      fontSize: '0.8rem',
                      color: theme.textMuted,
                      minWidth: '3rem',
                      textAlign: 'center',
                    }}
                  >
                    {Math.round(zoom * 100)}%
                  </span>
                  <button
                    style={chip(false, theme.textMuted)}
                    onClick={() => setZoom((z) => Math.min(4, z + 0.25))}
                  >
                    + Zoom
                  </button>
                </div>
              </div>

              <div style={{ fontSize: '0.8rem', fontWeight: 700, margin: '0 0 0.4rem 0.2rem' }}>
                {formatGregorian(amToGregorian(Math.round(amStart), primaryEpoch))} –{' '}
                {rangeEndLabel(amEnd, primaryEpoch)} · AM {Math.round(amStart)}–
                {Math.round(Math.min(amEnd, CHRONOLOGY.eighth_day.am_start))}
              </div>
              <TimeChart
                amStart={amStart}
                amEnd={amEnd}
                width={width}
                primaryEpoch={primaryEpoch}
                activeEpochs={activeEpochs}
                layers={layers}
                markers={visibleMarkers}
                lanes={lanes}
                showEveryone={showEveryone}
                selectedPersonId={personId}
                onSelectPerson={selectPerson}
                onSelectMarker={(m) => setSelected({ kind: 'marker', ...m })}
              />
              <DetailPanel
                selected={selected?.kind === 'marker' ? selected : null}
                theme={theme}
                activeEpochs={activeEpochs}
                markerDate={markerDate}
              />

              <div style={{ marginTop: '1.25rem' }}>
                <div style={sectionLabel}>IN THIS VIEW ({visibleMarkers.length})</div>
                <div
                  style={{
                    maxHeight: '22rem',
                    overflowY: 'auto',
                    border: `1px solid ${theme.border}`,
                    borderRadius: '0.5rem',
                  }}
                >
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.8rem' }}>
                    <tbody>
                      {visibleMarkers.map((m) => (
                        <tr
                          key={`row-${m.layer}-${m.id}`}
                          onClick={() => setSelected({ kind: 'marker', ...m })}
                          style={{ cursor: 'pointer', borderBottom: `1px solid ${theme.border}` }}
                        >
                          <td
                            style={{
                              padding: '0.3rem 0.5rem',
                              whiteSpace: 'nowrap',
                              fontWeight: 600,
                            }}
                          >
                            {markerDate(m)}
                          </td>
                          <td
                            style={{
                              padding: '0.3rem 0.5rem',
                              whiteSpace: 'nowrap',
                              color: theme.textMuted,
                            }}
                          >
                            AM {Math.round(m.am)}
                          </td>
                          <td style={{ padding: '0.3rem 0.5rem' }}>
                            <span style={{ color: labelInk(LAYER_META[m.layer].color, 70), fontWeight: 700 }}>
                              ●
                            </span>{' '}
                            {m.label}
                            {m.tier && <span style={{ color: theme.textMuted }}> · {m.tier}</span>}
                          </td>
                          <td style={{ padding: '0.3rem 0.5rem', color: theme.textMuted }}>
                            {m.scripture ?? ''}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>

        {person && (
          <div className="hc-controls" style={{ display: 'contents' }}>
          <PersonPanel
            person={person}
            people={allPeople}
            onSelectPerson={selectPerson}
            onSelectEvent={selectEvent}
            onFocusLife={focusLife}
            onClose={() => setPersonId(null)}
          />
          </div>
        )}
      </div>

      {!isFuture && (
        <p className="hc-controls" style={{ fontSize: '0.8rem', color: theme.textMuted, marginTop: '1rem' }}>
          Anno Mundi (years since creation) on this site's chronology: the Masoretic numbers, creation
          3959 BC — the "a day is a thousand years" frame (2 Peter 3:8). Choose an era to zoom, or
          use Go to for a person, an event or a range of years; filled anchor markers are Fixed, hollow ones
          Anchored or Bracketed, and whiskers show the error bar. Turn on the Septuagint, the
          Samaritan Pentateuch or the dsscalendar.org epoch to compare.
        </p>
      )}
    </div>
  );
}

// A link inside the page to another view (#last-days&event=rapture) changes only the hash, so start
// again from the new one. The explorer's own writes use replaceState, which fires no hashchange.
export default function ChronologyExplorer(props) {
  const [visit, setVisit] = useState(0);
  useEffect(() => {
    const onHashChange = () => {
      const { period, years, event, view } = readHash();
      if (!period && !years && !event && !view) return;
      setVisit((v) => v + 1);
      document.getElementById('timeline-root')?.scrollIntoView();
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);
  return <Explorer key={visit} {...props} />;
}
