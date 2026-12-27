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
