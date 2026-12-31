// Bundle entry for the Dictionary page, mounted into docs/content/dictionary.md.
import { createRoot } from 'react-dom/client';
import ErrorBoundary from '../components/ErrorBoundary';
import Dictionary from '../components/Dictionary';
import { createFiles } from '../utils/files.js';

const container = document.getElementById('dictionary-root');

if (container) {
  createRoot(container).render(
    <ErrorBoundary componentName="Dictionary">
      <Dictionary files={createFiles(new URL('../../', import.meta.url))} />
    </ErrorBoundary>
  );
}
