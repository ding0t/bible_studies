import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { CHRONOLOGY } from '../../utils/chronology';
import { THREADS, journeyPaths, journeyStops, pathData } from '../../utils/lastDays';
import { CERTAINTY_META, chip, studyLinks, studyUrl } from './shared';

// The last days, step by step (docs/content/timeline.md, #last-days). The measured axis of
// FutureSequence squeezes the return, the throne and the new creation into the same few pixels beside
// a thousand years, so this view gives each stage the same room and says its length in words. Four
// lines run through it: the church, Israel, the nations and the dragon.

const SPRITES_URL = '/assets/chart/sprites.svg';
const PLAY_MS = 9000;
const COL = 150;
const H = 300;
const ZONES = [
  { label: 'Heaven', y: 0, h: 100 },
  { label: 'Earth', y: 100, h: 128 },
  { label: 'The pit', y: 228, h: 72 },
];

const scenes = CHRONOLOGY.future_sequence.scenes;
const stops = journeyStops(CHRONOLOGY.future_sequence);
const paths = journeyPaths(stops);
const W = COL * scenes.length;

export default function LastDays({ initialEvent, initialFollow, onHashParts, onOpenPeriod, onOpenSheet }) {
  const [step, setStep] = useState(() =>
    Math.max(0, stops.findIndex((s) => s.event.id === initialEvent))
  );
  const [follow, setFollow] = useState(() =>
    THREADS.some((t) => t.id === initialFollow) ? initialFollow : null
  );
  const [playing, setPlaying] = useState(false);
  const [copied, setCopied] = useState(false);
  const [sprite, setSprite] = useState('');
  const scroller = useRef(null);

  const stop = stops[step];
  const scene = scenes[stop.scene];
  const event = stop.event;

  useEffect(() => {
    fetch(SPRITES_URL)
      .then((r) => (r.ok ? r.text() : ''))
      .then(setSprite)
      .catch(() => setSprite(''));
  }, []);
  const pictures = useMemo(
    () => new Set([...sprite.matchAll(/<symbol id="v-([^"]+)"/g)].map((m) => m[1])),
    [sprite]
  );
  const picture = [event.picture, event.id].find((id) => id && pictures.has(id));

  useEffect(() => {
    const parts = [];
    if (step > 0) parts.push(`event=${event.id}`);
    if (follow) parts.push(`follow=${follow}`);
    onHashParts(parts);
  }, [step, follow, event.id, onHashParts]);

  useEffect(() => {
    if (!playing) return undefined;
    if (step === stops.length - 1) {
      setPlaying(false);
      return undefined;
    }
    const t = setTimeout(() => setStep(step + 1), PLAY_MS);
    return () => clearTimeout(t);
  }, [playing, step]);

  // On a phone the map is wider than the screen: keep the current stage in the middle of it.
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const x = (paths.points[step].x / W) * el.scrollWidth - el.clientWidth / 2;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    el.scrollTo({ left: x, behavior: still ? 'auto' : 'smooth' });
  }, [step]);

  const go = useCallback((n) => {
    setPlaying(false);
    setStep(Math.min(stops.length - 1, Math.max(0, n)));
  }, []);
  const goScene = (i) => go(stops.findIndex((s) => s.scene === i));
  const onKeyDown = (e) => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (e.key === 'ArrowRight') go(step + 1);
    else if (e.key === 'ArrowLeft') go(step - 1);
    else return;
    e.preventDefault();
  };
  const play = () => {
    if (!playing && step === stops.length - 1) setStep(0);
    setPlaying(!playing);
  };

  // The site's own scroll tracking rewrites the address bar, so a link to share is built here.
  const copyLink = () => {
    const hash = ['last-days', `event=${event.id}`, follow && `follow=${follow}`].filter(Boolean);
    const url = `${window.location.origin}${window.location.pathname}#${hash.join('&')}`;
    window.navigator.clipboard?.writeText(url).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const here = paths.points[step];
  const certainty = CERTAINTY_META[event.certainty].label;
  const followed = THREADS.find((t) => t.id === follow);

  return (
    <div className="ld" onKeyDown={onKeyDown}>
      <div dangerouslySetInnerHTML={{ __html: sprite }} />
      <p className="ld-note">
        <strong>The order, without dates.</strong> Scripture gives the order and several of the
        lengths, and keeps the day hidden (Mark 13:32). Each stage has the same width here whatever
        its length. The sequence follows this site&apos;s pretribulational reading.
      </p>

      {/* aria-disabled, so the button keeps the focus at either end and the arrow keys go on working. */}
      <div className="ld-bar">
        <button type="button" style={chip(false, '#0f766e')} aria-disabled={step === 0} onClick={() => go(step - 1)}>
          ← Back
        </button>
        <button type="button" style={chip(true, '#0f766e')} aria-disabled={step === stops.length - 1} onClick={() => go(step + 1)}>
          Next →
        </button>
        <button type="button" style={chip(playing, '#be185d')} aria-pressed={playing} onClick={play}>
          {playing ? 'Pause' : 'Play'}
        </button>
        <button type="button" style={chip(false, '#64748b')} onClick={copyLink}>
          {copied ? 'Link copied' : 'Copy link'}
        </button>
        <button type="button" style={chip(false, '#64748b')} onClick={() => onOpenSheet(event.id, follow)}>
          Print sheet
        </button>
        <span className="ld-count">
          {step + 1} of {stops.length}
        </span>
        <span className="ld-follow" role="group" aria-label="Follow one story">
          <span>Follow:</span>
          {THREADS.map((t) => (
            <button
              type="button"
              key={t.id}
              className="ld-thread"
              style={{ '--ld': `var(--ld-${t.id})` }}
              aria-pressed={follow === t.id}
              onClick={() => setFollow(follow === t.id ? null : t.id)}
            >
              {t.label}
            </button>
          ))}
        </span>
      </div>

      <div className="ld-scroller" ref={scroller}>
        <div className="ld-map">
          <div className="ld-heads">
            {scenes.map((s, i) => (
              <button
                type="button"
                key={s.id}
                aria-current={i === stop.scene ? 'step' : undefined}
                onClick={() => goScene(i)}
              >
                <b>{s.label}</b>
                <small>{s.length}</small>
              </button>
            ))}
          </div>
          <svg viewBox={`0 0 ${W} ${H}`} className="ld-svg" role="group" aria-label="Map of the last days: heaven above, earth below, and the pit beneath">
            <defs>
              <linearGradient id="ld-new" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stopColor="#f5c542" stopOpacity="0.05" />
                <stop offset="1" stopColor="#f5c542" stopOpacity="0.4" />
              </linearGradient>
            </defs>
            {ZONES.map((z) => (
              <rect key={z.label} x="0" y={z.y} width={W - COL} height={z.h} className={`ld-zone-${z.y}`} />
            ))}
            <rect x={W - COL} y="0" width={COL} height={H} fill="url(#ld-new)" />
            <text x={W - COL + 8} y="17" className="ld-zone-label">
              Heaven and earth, new
            </text>
            <rect x={stop.scene * COL} y="0" width={COL} height={H} className="ld-now" />
            {/* On the current stage, so a scrolled map still says which band is which. */}
            {stop.scene < scenes.length - 1 &&
              ZONES.map((z) => (
                <text key={z.label} x={stop.scene * COL + 8} y={z.y + 17} className="ld-zone-label">
                  {z.label}
                </text>
              ))}
            {scenes.slice(1).map((s, i) => (
              <path key={s.id} d={`M${(i + 1) * COL} 0 V${H}`} className="ld-rule" />
            ))}
            {THREADS.map((t) => (
              <path
                key={t.id}
                d={pathData(t.points)}
                className="ld-line"
                style={{ '--ld': `var(--ld-${t.id})`, opacity: !follow || follow === t.id ? 1 : 0.18 }}
              />
            ))}
            {stops.map((s, i) => {
              const p = paths.points[i];
              const dashed = CERTAINTY_META[s.event.certainty].dashed;
              return (
                <g
                  key={s.event.id}
                  role="button"
                  tabIndex={-1}
                  aria-label={s.event.label}
                  className="ld-dot"
                  style={{ '--ld': `var(--ld-${s.thread})`, opacity: !follow || follow === s.thread ? 1 : 0.35 }}
                  onClick={() => go(i)}
                >
                  <title>{`${s.event.label} (${s.event.refs})`}</title>
                  <circle cx={p.x} cy={p.y} r="13" fill="transparent" />
                  <circle cx={p.x} cy={p.y} r="6" className="ld-dot-mark" strokeDasharray={dashed ? '2.5 2' : undefined} />
                </g>
              );
            })}
            <g className="ld-here" style={{ transform: `translate(${here.x}px, ${here.y}px)`, '--ld': `var(--ld-${stop.thread})` }}>
              <circle r="13" className="ld-pulse" />
              <circle r="8" />
            </g>
          </svg>
          {followed && (
            <div className="ld-story" style={{ '--ld': `var(--ld-${follow})` }}>
              {scenes.map((s, i) => (
                <button
                  type="button"
                  key={s.id}
                  aria-current={i === stop.scene ? 'step' : undefined}
                  onClick={() => goScene(i)}
                >
                  <b>{s.threads[follow].title}</b>
                  <small>{s.threads[follow].refs}</small>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <section className="ld-stage" aria-live={playing ? 'off' : 'polite'}>
        {picture && (
          <svg key={picture} viewBox="0 0 240 180" className="ld-picture" role="img" aria-label={event.label}>
            <use href={`#v-${picture}`} />
          </svg>
        )}
        <div className="ld-text">
          <div className="ld-where">
            {scene.label} · {scene.length}
          </div>
          <h3>{event.label}</h3>
          <blockquote>
            {event.verse.text}
            <cite>{event.verse.ref} (ESV)</cite>
          </blockquote>
          <p>{event.note}</p>
          <p className="ld-refs">
            {event.refs} · {certainty}
          </p>
          <ul className="ld-links">
            {studyLinks(event).map((l) => (
              <li key={l.url}>
                <a href={l.url}>{l.label}</a>
              </li>
            ))}
          </ul>
          {scene.more && (
            <button type="button" style={chip(false, '#b45309')} onClick={() => onOpenPeriod(scene.more)}>
              Open the seven years on a measured axis
            </button>
          )}
        </div>
      </section>

      <section className="ld-meanwhile">
        <h4>{`${scene.label}: where everyone is`}</h4>
        <p>{scene.summary}</p>
        <div>
          {THREADS.map((t) => {
            const cell = scene.threads[t.id];
            return (
              <a
                key={t.id}
                href={studyUrl(cell.study_ref)}
                style={{ '--ld': `var(--ld-${t.id})`, opacity: !follow || follow === t.id ? 1 : 0.55 }}
              >
                <small>{t.label}</small>
                <b>{cell.title}</b>
                <span>{cell.text}</span>
                <small>{cell.refs}</small>
              </a>
            );
          })}
        </div>
      </section>
    </div>
  );
}
