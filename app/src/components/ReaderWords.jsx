// The words of a verse as the Read page draws them. Each carries where it came from in data attributes and
// Reader.jsx listens once for the whole page: a chapter has up to two thousand words, too many for a
// handler each.
import { bareWord, englishSegments, partsOf } from '../utils/reader.js';

export function EnglishText({ verse, text, words, marked }) {
  return <Segments verse={verse} segments={englishSegments(text, words)} marked={marked} />;
}

export function Segments({ verse, segments, marked }) {
  return segments.map(({ text: part, at }, i) =>
    at === undefined ? part : (
      <span key={i} className={marked?.has(at) ? 'rd-w rd-shared' : 'rd-w'} data-v={verse} data-w={at}>{part}</span>
    )
  );
}

const alt = (label, i) => (label ? <span key={`n${i}`} className="rd-alt" dir="ltr" lang="en">[{label}] </span> : null);

export function OriginalText({ verse, original, marked, stacked = false }) {
  let at = 0;
  return partsOf(original).map(([label, words], p) => [
    alt(label, p),
    ...words.map((word) => {
      const index = at++;
      const [form, id, , english, translit] = word;
      const bare = bareWord(form);
      const joined = /־$/.test(form);
      const shown = (
        <span
          className={`rd-w${marked?.has(index) ? ' rd-shared' : ''}`}
          data-v={verse}
          data-w={index}
          tabIndex={stacked && id ? 0 : undefined}
          role={stacked && id ? 'button' : undefined}
        >{bare}</span>
      );
      const stop = form.slice(bare.length);
      if (!stacked) return <span key={index}>{shown}{stop}{joined ? '' : ' '}</span>;
      return (
        <span key={index} className="rd-stack">
          <span>{shown}{stop}</span>
          <span className="rd-tr" lang="en" dir="ltr">{translit || ''}</span>
          <span className="rd-en" lang="en" dir="ltr">{english || '·'}</span>
        </span>
      );
    }),
  ]);
}

// Greek with no word-by-word tagging: the Septuagint and a father's Greek. A word is looked up by its form.
export function GreekText({ parts }) {
  return parts.map(([label, text], p) => [
    alt(label, p),
    ...text.split(' ').map((word, i) => {
      const [, before, bare, after] = /^([^\p{L}\p{M}]*)(.*?)([^\p{L}\p{M}’ʼ]*)$/u.exec(word);
      return <span key={`${p}-${i}`}>{before}<span className="rd-w" data-form={bare}>{bare}</span>{after} </span>;
    }),
  ]);
}

export const greekParts = (verse) => (!verse ? [] : typeof verse === 'string' ? [[null, verse]] : verse.p);
