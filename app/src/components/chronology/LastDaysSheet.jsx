import React, { useEffect, useRef, useState } from 'react';
import { CHRONOLOGY } from '../../utils/chronology';
import { SHEET } from '../../utils/historyChart';
import { PRINT, THREADS, journeyPaths, journeyStops, printLists, stageStudies, wrapText } from '../../utils/lastDays';
import { downloadSvg } from './HistoryChart';
import { CERTAINTY_META, chip, studyUrl, theme } from './shared';

// The last days on one A4 sheet (#last-days&view=chart): the step-by-step view's seven stages and four
// lines, with every event numbered on the map and named beneath it. Stages are equal in width because
// their lengths run from 75 days to a thousand years; the lengths Scripture counts are written in.
// A title opens its study and a number opens its step; the same studies are listed under the sheet, where
// a phone can reach them.
const SPRITES_URL = '/assets/chart/sprites.svg';
const SERIF = "Georgia, 'Times New Roman', serif";
const INK = '#3b2f1e';
const MUTED = '#6b5a3e';
const PAPER = '#faf6ec';
const RED = '#8b1e1e';
// Dashes tell the lines apart in black and white.
const LINE = {
  church: { color: '#6d28d9', dash: undefined },
  israel: { color: '#1d4f91', dash: '2.4 0.8' },
  nations: { color: '#a8500a', dash: '0.7 0.8' },
  dragon: { color: '#a51d1d', dash: '2.4 0.7 0.6 0.7' },
};
const PICTURE = {
  church_age: 'betrothed', caught_up: 'rapture', seven_years: 'abomination', the_return: 'second_coming',
  thousand_years: 'millennium', last_judgment: 'great_white_throne', the_eighth_day: 'new_jerusalem',
};

const scenes = CHRONOLOGY.future_sequence.scenes;
const stops = journeyStops(CHRONOLOGY.future_sequence);
const points = journeyPaths(stops).points;
const lists = printLists(stops, scenes);
const { left: L, col: COL } = PRINT;
const R = L + COL * scenes.length;
const colX = (i) => L + i * COL;
const mapX = (x) => L + (x / 150) * COL;
const mapY = (y) => PRINT.map + (y / 300) * PRINT.mapH;

function Lengths() {
  const y = PRINT.lengths + 4.6;
  const bar = (x0, x1, label, dashed) => (
    <g key={label + x0}>
      <path d={`M${x0} ${y} H${x1} M${x0} ${y - 1} V${y + 1} M${x1} ${y - 1} V${y + 1}`} stroke={RED} strokeWidth="0.45" strokeDasharray={dashed ? '1.1 0.6' : undefined} fill="none" />
      <text x={(x0 + x1) / 2} y={y - 1.5} fontSize="1.8" fontWeight="bold" textAnchor="middle" fill={RED}>{label}</text>
    </g>
  );
  const seven = colX(2);
  const back = colX(3);
  const thousand = colX(4);
  return (
    <g>
      {bar(seven + 1, seven + COL / 2, '1,260 days')}
      {bar(seven + COL / 2, seven + COL - 1, '1,260 days')}
      {bar(back + 1, back + COL / 2, '+30 days', true)}
      {bar(back + COL / 2, back + COL - 1, '+45 days', true)}
      {bar(thousand + 1, thousand + COL - 1, '1,000 years')}
    </g>
  );
}

// Inside an event's own click target, so it keeps its click to itself.
// `box` is the area that answers to a click or a finger: [x, y, width, height]. SVG text alone only answers
// on its letters.
function StudyLink({ to, label, box, children }) {
  return (
    <a href={studyUrl(to)} className="ls-study" onClick={(e) => e.stopPropagation()}>
      <title>{`Read the study: ${label}`}</title>
      <rect x={box[0]} y={box[1]} width={box[2]} height={box[3]} fill="transparent" />
      {children}
    </a>
  );
}

function Sheet({ mono, follow, sprite, svgRef, onOpenStep }) {
  const { w: W, h: H, margin: M } = SHEET;
  const ink = (id) => (mono ? INK : LINE[id].color);
  const dim = (id) => (!follow || follow === id ? 1 : 0.25);
  const rowH = (PRINT.threadsEnd - PRINT.threads) / THREADS.length;
  const zone = (y0, y1, fill) => <rect x={L} y={mapY(y0)} width={R - L - COL} height={mapY(y1) - mapY(y0)} fill={fill} />;

  return (
    <svg
      ref={svgRef}
      className="hc-sheet"
      viewBox={`0 0 ${W} ${H}`}
      style={{ width: '100%', height: 'auto', display: 'block', background: PAPER, boxShadow: '0 1px 6px #0003', fontFamily: SERIF }}
      role="img"
      aria-label="The last days in order: seven stages from the church age to the eighth day"
    >
      <defs>
        <filter id="ls-mono"><feColorMatrix type="saturate" values="0" /></filter>
      </defs>
      <rect x="0" y="0" width={W} height={H} fill={PAPER} />
      <rect x={M - 3} y={M - 3} width={W - 2 * M + 6} height={H - 2 * M + 6} fill="none" stroke={INK} strokeWidth="0.5" />
      <text x={M} y={M + 5} fontSize="5.4" fontWeight="bold" fill={INK}>The Last Days, in Order</text>
      <text x={M} y={M + 9.6} fontSize="2.5" fill={INK}>
        Scripture gives the order and several of the lengths, and keeps the day hidden (Mark 13:32). The stages are drawn equal in width, whatever their length.
      </text>
      <text x={M} y={M + 13} fontSize="1.9" fill={MUTED}>
        Filled number: stated in the text. Open: this site&apos;s pretribulational reading. Dashed: its placing is contested.
      </text>

      {scenes.map((s, i) => (
        <g key={s.id}>
          <rect x={colX(i)} y={23.5} width={COL} height={PRINT.lengths - 24.5} fill={mono ? '#ffffff' : i % 2 ? '#e9dfc6' : '#f3ead3'} stroke={INK} strokeWidth="0.25" />
          <text x={colX(i) + COL / 2} y={27.4} fontSize="2.8" fontWeight="bold" textAnchor="middle" fill={INK}>{s.label}</text>
          <text x={colX(i) + COL / 2} y={31} fontSize="1.9" fontStyle="italic" textAnchor="middle" fill={MUTED}>{s.length}</text>
          <svg x={colX(i) + 1} y={PRINT.pictures} width={COL - 2} height={PRINT.pictureH} viewBox="0 0 240 180" style={mono ? { filter: 'url(#ls-mono)' } : undefined}>
            {sprite && <use href={`#v-${PICTURE[s.id]}`} />}
          </svg>
          <rect x={colX(i) + 1} y={PRINT.pictures} width={COL - 2} height={PRINT.pictureH} fill="none" stroke={INK} strokeWidth="0.3" />
        </g>
      ))}
      <Lengths />

      {zone(0, 100, mono ? '#ffffff' : '#e4ecf6')}
      {zone(100, 228, mono ? '#f4f0e6' : '#eeeed9')}
      {zone(228, 300, mono ? '#dddddd' : '#d3cdc6')}
      <rect x={R - COL} y={PRINT.map} width={COL} height={PRINT.mapH} fill={mono ? '#ffffff' : '#fbe9b0'} />
      <rect x={L} y={PRINT.map} width={R - L} height={PRINT.mapH} fill="none" stroke={INK} strokeWidth="0.3" />
      {scenes.slice(1).map((s, i) => (
        <line key={s.id} x1={colX(i + 1)} x2={colX(i + 1)} y1={PRINT.map} y2={PRINT.threadsEnd} stroke={INK} strokeWidth="0.15" strokeDasharray="0.8 0.8" />
      ))}
      <g fontSize="1.8" fontStyle="italic" fill={MUTED}>
        <text x={L + 1} y={mapY(20)}>Heaven</text>
        <text x={L + 1} y={mapY(222)}>The earth</text>
        <text x={L + 1} y={mapY(292)}>The pit</text>
        <text x={R - COL + 1} y={mapY(20)}>Heaven and earth, new</text>
      </g>
      {THREADS.map((t) => (
        <g key={t.id} opacity={dim(t.id)}>
          <path d={`M${t.points.map(([x, y]) => `${mapX(x)} ${mapY(y)}`).join(' L')}`} fill="none" stroke={ink(t.id)} strokeWidth={follow === t.id ? 1 : 0.7} strokeDasharray={LINE[t.id].dash} strokeLinejoin="round" />
          <text x={L - 1.2} y={mapY(t.points[0][1]) + 0.8} fontSize="2.3" fontWeight="bold" textAnchor="end" fill={ink(t.id)}>{t.label}</text>
        </g>
      ))}

      {lists.flat().map((item) => {
        const p = points[item.number - 1];
        const mark = (cx, cy) => {
          const stated = item.event.certainty === 'stated';
          return (
            <>
              <circle cx={cx} cy={cy} r="1.65" fill={stated ? ink(item.thread) : PAPER} stroke={ink(item.thread)} strokeWidth="0.35" strokeDasharray={CERTAINTY_META[item.event.certainty].dashed ? '0.7 0.45' : undefined} />
              <text x={cx} y={cy + 0.65} fontSize="1.8" fontWeight="bold" textAnchor="middle" fill={stated ? PAPER : ink(item.thread)}>{item.number}</text>
            </>
          );
        };
        const x = colX(stops[item.number - 1].scene) + 1.2;
        return (
          <g key={item.event.id} opacity={dim(item.thread)} style={{ cursor: 'pointer' }} onClick={() => onOpenStep(item.event.id, follow)}>
            <title>{`${item.event.label} (${item.event.refs}) · ${CERTAINTY_META[item.event.certainty].label}`}</title>
            {mark(mapX(p.x), mapY(p.y))}
            {mark(x + 1.4, item.y - 0.6)}
            <StudyLink to={item.event.study_ref} label={item.event.study_label} box={[x + 3.6, item.y - 2, COL - 5.2, item.lines.length * PRINT.lead]}>
              {item.lines.map((line, k) => (
                <text key={line} x={x + 3.8} y={item.y + k * PRINT.lead} fontSize={PRINT.type} fontWeight="bold" fill={INK}>{line}</text>
              ))}
            </StudyLink>
            <text x={x + 3.8} y={item.y + item.lines.length * PRINT.lead} fontSize={PRINT.small} fontStyle="italic" fill={MUTED}>{item.refs}</text>
          </g>
        );
      })}

      {THREADS.map((t, r) => {
        const y = PRINT.threads + r * rowH;
        return (
          <g key={t.id} opacity={dim(t.id)}>
            <line x1={M} x2={R} y1={y} y2={y} stroke={ink(t.id)} strokeWidth="0.4" strokeDasharray={LINE[t.id].dash} />
            <text x={M} y={y + 3.4} fontSize="2.3" fontWeight="bold" fill={ink(t.id)}>{t.label}</text>
            {scenes.map((s, i) => {
              const cell = s.threads[t.id];
              return (
                <g key={s.id}>
                  <StudyLink to={cell.study_ref} label={`${t.label}: ${cell.title}`} box={[colX(i) + 1, y + 0.7, COL - 2, 2.9]}>
                    <text x={colX(i) + 1.2} y={y + 2.9} fontSize="2.2" fontWeight="bold" fill={ink(t.id)}>{cell.title}</text>
                  </StudyLink>
                  {wrapText(cell.text, COL - 1.5, PRINT.text).map((line, k) => (
                    <text key={line} x={colX(i) + 1.2} y={y + 5.2 + k * PRINT.textLead} fontSize={PRINT.text} fill={INK}>{line}</text>
                  ))}
                </g>
              );
            })}
          </g>
        );
      })}
      <text x={W - M} y={H - M + 0.6} fontSize="1.8" textAnchor="end" fill={MUTED}>
        +30 and +45 days: Daniel 12:11-12 · 1,260 days: half the week of Daniel 9:27; Revelation 12:6, 14 · Step through it, with every verse and study: the-way.lewy.au/timeline/#last-days
      </text>
    </svg>
  );
}

export default function LastDaysSheet({ initialFollow, onHashParts, onOpenStep }) {
  const svgRef = useRef(null);
  const [mono, setMono] = useState(false);
  const [follow, setFollow] = useState(() => (THREADS.some((t) => t.id === initialFollow) ? initialFollow : null));
  const [sprite, setSprite] = useState('');
  useEffect(() => {
    fetch(SPRITES_URL)
      .then((r) => (r.ok ? r.text() : ''))
      .then(setSprite)
      .catch(() => setSprite(''));
  }, []);
  useEffect(() => onHashParts(follow ? [`follow=${follow}`] : []), [follow, onHashParts]);
  const name = ['the-last-days', follow].filter(Boolean).join('-');

  return (
    <div className="hc-root">
      <div dangerouslySetInnerHTML={{ __html: sprite }} />
      <div
        className="hc-controls"
        style={{ padding: '1rem 1.25rem', background: theme.cardBg, border: `1px solid ${theme.border}`, borderRadius: '0.75rem', marginBottom: '0.75rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}
      >
        <button style={chip(!mono, '#b45309')} onClick={() => setMono(false)}>Colour</button>
        <button style={chip(mono, '#b45309')} onClick={() => setMono(true)}>Black and white</button>
        <span style={{ fontSize: '0.8rem', color: theme.textMuted }}>Highlight one story:</span>
        {THREADS.map((t) => (
          <button key={t.id} style={chip(follow === t.id, LINE[t.id].color)} aria-pressed={follow === t.id} onClick={() => setFollow(follow === t.id ? null : t.id)}>
            {t.label}
          </button>
        ))}
        <button style={{ ...chip(false, '#64748b'), marginLeft: 'auto' }} onClick={() => downloadSvg(svgRef.current, sprite, `${name}.svg`)}>Download as SVG</button>
        <button style={chip(true, '#be185d')} onClick={() => window.print()}>Print</button>
      </div>
      <div className="hc-sheet-wrap" style={{ marginBottom: '1rem' }}>
        <p className="ld-note hc-controls">
          Choose a title on the chart to read its study, or a number to step through it with its verse.
        </p>
        <Sheet mono={mono} follow={follow} sprite={sprite} svgRef={svgRef} onOpenStep={onOpenStep} />
      </div>
      <section className="ls-studies hc-controls" aria-label="The studies behind this chart">
        <h4>The studies behind this chart</h4>
        <div>
          {scenes.map((s, i) => (
            <div key={s.id}>
              <b>{s.label}</b>
              <ul>
                {stageStudies(i, stops).map((l) => (
                  <li key={l.ref}><a href={studyUrl(l.ref)}>{l.label}</a></li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
