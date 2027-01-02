// The sums behind the Dictionary page's pictures (components/WordPictures.jsx), and what it says of how sure a meaning is.
export const ROW = 40;      // a row's height in the drawing's own units

// A ribbon from one point on the left to the middle of each row on the right, as thick as its share: SVG paths in a box
// 100 wide and ROW a row high.
export function ribbons(values) {
  const height = values.length * ROW;
  const sum = values.reduce((a, b) => a + b, 0) || 1;
  const scale = Math.min((0.7 * height) / sum, (0.8 * ROW) / Math.max(...values, 1e-9));
  const thick = values.map((value) => Math.max(1.5, value * scale));
  let from = (height - thick.reduce((a, b) => a + b, 0)) / 2;
  return thick.map((t, i) => {
    const to = (i + 0.5) * ROW - t / 2;
    const [a, b, c, d] = [from, to, to + t, from + t].map((n) => Math.round(n * 10) / 10);
    from += t;
    return `M0 ${a}C50 ${a} 50 ${b} 100 ${b}V${c}C50 ${c} 50 ${d} 0 ${d}Z`;
  });
}

// [a word for it, what it rests on]. A count is given where there are few places to learn a word from.
export function sureness(card) {
  if (card.p === 'name' || card.lang === 'name') return null;
  const uses = (card.c.ot ?? 0) + (card.c.nt ?? 0);
  const few = uses === 1 ? 'It stands once, so its meaning rests on that verse and on words like it.'
    : uses === 2 || uses === 3 ? `It stands only ${uses === 2 ? 'twice' : 'three times'}, so there is little to learn it from.` : '';
  const ours = card.weighed ?? Boolean(card.y);
  const weighed = ours ? 'Checked for this site against its verses and the lexicons.' : 'The meaning is STEPBible’s, and this site has not weighed it yet.';
  return [card.d ? 'Partly open' : few ? 'Rare' : ours ? 'Weighed' : 'From the lexicon', [card.d, few, weighed].filter(Boolean).join(' ')];
}
