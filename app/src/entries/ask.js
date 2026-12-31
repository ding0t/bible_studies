/* global history */
// The question box under the home page's banner. Without this script, or its service, the page stands as it is.
import { nearest } from '../utils/questionSearch.js';
import settings from '../utils/questionSearch.json' with { type: 'json' };

const EXAMPLES = [
  'Can I lose my salvation?',
  'Why does God allow suffering?',
  'What happens when I die?',
];
const FIRST = 3;

const box = document.getElementById('ask-root');

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter(Boolean));
  return node;
}

const input = el('input', {
  type: 'search',
  id: 'ask-question',
  className: 'ask-input',
  autocomplete: 'off',
  enterKeyHint: 'search',
  maxLength: settings.longestQuestion,
  placeholder: 'Type it as you would say it',
});
const found = el('div', { className: 'ask-found' });
found.setAttribute('aria-live', 'polite');

let studies;
function loadStudies() {
  studies ??= Promise.all([
    fetch('/assets/ask/studies.json').then((r) => (r.ok ? r.json() : Promise.reject(r.status))),
    fetch('/assets/ask/studies.bin').then((r) =>
      r.ok ? r.arrayBuffer() : Promise.reject(r.status)
    ),
  ]).catch((error) => {
    studies = undefined;
    throw error;
  });
  return studies;
}

function shown({ url, title, about, heading, anchor }) {
  return el(
    'li',
    {},
    el('a', { href: url, className: 'ask-title' }, title),
    el('p', {}, about),
    heading &&
      el(
        'p',
        { className: 'ask-part' },
        'Nearest part: ',
        el('a', { href: `${url}#${anchor}` }, heading)
      )
  );
}

function show(hits) {
  if (!hits.length) {
    found.replaceChildren(
      el(
        'p',
        {},
        'No study here comes near that. Try other words, or ',
        el('a', { href: '#what-these-studies-cover' }, 'browse by subject'),
        '.'
      )
    );
    return;
  }
  const list = el('ol', {}, ...hits.slice(0, FIRST).map(shown));
  const rest = hits.slice(FIRST);
  const more =
    rest.length &&
    el('button', { type: 'button', className: 'ask-example' }, `Show ${rest.length} more`);
  if (more)
    more.addEventListener('click', () => {
      const items = rest.map(shown);
      list.append(...items);
      more.remove();
      items[0].querySelector('a').focus();
    });
  found.replaceChildren(list, more || '');
}

let latest = 0;
async function ask(question) {
  const turn = (latest += 1);
  found.replaceChildren(el('p', {}, 'Looking…'));
  try {
    const [numbers, [index, packed]] = await Promise.all([
      fetch('/ask', { method: 'POST', body: question }).then((r) =>
        r.ok ? r.json() : Promise.reject(r.status)
      ),
      loadStudies(),
    ]);
    if (turn !== latest) return;
    show(nearest(numbers, index, new Uint8Array(packed)));
    // Coming back from a study finds the answers still there. It stays in this tab.
    history.replaceState({ ...history.state, asked: question }, '');
  } catch {
    if (turn !== latest) return;
    found.replaceChildren(
      el(
        'p',
        {},
        'The question box is not answering just now. The search at the top of the page still finds words and titles.'
      )
    );
  }
}

function example(question) {
  const button = el('button', { type: 'button', className: 'ask-example' }, question);
  button.addEventListener('click', () => {
    input.value = question;
    ask(question);
  });
  return button;
}

if (box) {
  const form = el(
    'form',
    { className: 'ask-form' },
    el('label', { htmlFor: input.id }, 'Ask a question'),
    el(
      'div',
      { className: 'ask-row' },
      input,
      el('button', { className: 'md-button md-button--primary' }, 'Find studies')
    )
  );
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (question) ask(question);
  });
  input.addEventListener('focus', () => loadStudies().catch(() => {}), { once: true });
  box.append(
    form,
    el('div', { className: 'ask-examples' }, ...EXAMPLES.map(example)),
    found,
    el(
      'p',
      { className: 'ask-note' },
      'It finds the studies nearest your question by meaning. It writes no answer and keeps no question.'
    )
  );
  if (history.state?.asked) {
    input.value = history.state.asked;
    ask(input.value);
  }
}
