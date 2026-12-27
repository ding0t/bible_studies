// The geometry of the step-by-step last days (components/chronology/LastDays.jsx). Seven stages of
// equal width; heaven is y 0-100, earth 100-228, the pit 228-300. No JSX here, so it can be tested.
const COL = 150;

// Where each line runs. The church is caught up between stages 1 and 2 and comes back with the Lord in
// stage 4. The dragon falls from heaven at the middle of the week (Revelation 12:9), goes into the pit
// at the return, comes out in stage 6 and ends in the lake of fire.
export const THREADS = [
  {
    id: 'church',
    label: 'The Bride',
    points: [[0, 128], [140, 128], [205, 56], [470, 56], [560, 128], [900, 128], [960, 112], [1050, 104]],
  },
  {
    id: 'israel',
    label: 'Israel',
    points: [[0, 162], [320, 162], [420, 174], [480, 162], [900, 162], [960, 136], [1050, 128]],
  },
  {
    id: 'nations',
    label: 'The nations',
    points: [[0, 196], [900, 196], [960, 160], [1050, 152]],
  },
  {
    id: 'dragon',
    label: 'The dragon',
    points: [[0, 84], [365, 84], [395, 214], [560, 214], [606, 264], [750, 264], [775, 216], [815, 216], [840, 288]],
  },
];

const TRACK_THREAD = { church: 'church', israel: 'israel', earth: 'nations' };

/** Every step of the journey in order: the event, the index of its stage and the line it sits on. */
export function journeyStops({ scenes, events }) {
  const byId = new Map(events.map((e) => [e.id, e]));
  return scenes.flatMap((s, scene) =>
    s.events.map((id, k) => {
      const event = byId.get(id);
      return {
        event,
        scene,
        thread: event.thread ?? TRACK_THREAD[event.track],
        x: (scene + (k + 0.5) / s.events.length) * COL,
      };
    })
  );
}

/** A line's height at x, straight between its points and level past its ends. */
export function heightAt(points, x) {
  const i = points.findIndex(([px]) => px >= x);
  if (i === -1) return points.at(-1)[1];
  if (i === 0) return points[0][1];
  const [x0, y0] = points[i - 1];
  const [x1, y1] = points[i];
  return y0 + ((x - x0) / (x1 - x0)) * (y1 - y0);
}

export function journeyPaths(stops) {
  const line = Object.fromEntries(THREADS.map((t) => [t.id, t.points]));
  return { points: stops.map((s) => ({ x: s.x, y: heightAt(line[s.thread], s.x) })) };
}

export const pathData = (points) => `M${points.map((p) => p.join(' ')).join(' L')}`;

/** Break a label into lines that fit a width in mm at a type size, on spaces only. */
export function wrapText(text, widthMm, size) {
  const max = Math.floor(widthMm / (size * 0.5));
  const lines = [''];
  for (const word of text.split(' ')) {
    const line = lines.at(-1);
    if (line && line.length + 1 + word.length > max) lines.push(word);
    else lines[lines.length - 1] = line ? `${line} ${word}` : word;
  }
  return lines;
}

/** The printed sheet's places, in mm on A4 landscape: bands down the page, one column a stage. */
export const PRINT = {
  left: 30, col: 37, lengths: 33.5, pictures: 40.5, pictureH: 26.25, map: 69, mapH: 31.8,
  list: 102.3, listEnd: 151.5, threads: 152.5, threadsEnd: 199, type: 2.1, small: 1.8, lead: 2.4,
  text: 2.05, textLead: 2.35,
};
/** The studies behind one stage, one for each event and each once. A step lists the others that treat it. */
export function stageStudies(scene, stops) {
  const byRef = new Map();
  for (const { event, scene: at } of stops) {
    if (at === scene && !byRef.has(event.study_ref))
      byRef.set(event.study_ref, { ref: event.study_ref, label: event.study_label });
  }
  return [...byRef.values()];
}

// Bold runs wider than the half-em a letter that wrapText allows.
const BOLD = 1.14;

/** As many whole references as fit on one line. */
function fitRefs(refs, widthMm, size) {
  const max = Math.floor(widthMm / (size * 0.5));
  return refs.split('; ').reduce((line, ref) => {
    const next = `${line}; ${ref}`;
    return next.length <= max ? next : line;
  });
}

/** Every stage's numbered events, wrapped and placed down its column. */
export function printLists(stops, scenes) {
  return scenes.map((_, scene) => {
    let y = PRINT.list + PRINT.lead;
    return stops.flatMap((s, i) => {
      if (s.scene !== scene) return [];
      const lines = wrapText(s.event.label, PRINT.col - 5.5, PRINT.type * BOLD);
      const refs = fitRefs(s.event.refs, PRINT.col - 5.5, PRINT.small);
      const item = { number: i + 1, event: s.event, thread: s.thread, lines, refs, y };
      y += (lines.length + 1) * PRINT.lead + 0.5;
      return [{ ...item, bottom: y - PRINT.lead }];
    });
  });
}
