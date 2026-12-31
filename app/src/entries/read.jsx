// Bundle entry for the Read page, mounted into docs/content/read.md.
import { createRoot } from 'react-dom/client';
import ErrorBoundary from '../components/ErrorBoundary';
import Reader from '../components/Reader';
import { createFiles } from '../utils/files.js';

const container = document.getElementById('read-root');

if (container) {
  createRoot(container).render(
    <ErrorBoundary componentName="Read">
      <Reader files={createFiles(new URL('../../', import.meta.url))} />
    </ErrorBoundary>
  );
}
