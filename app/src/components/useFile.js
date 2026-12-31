import { useEffect, useState } from 'react';

// One of the site's data files as {data} once it is here or {failed}; {} while it is on its way.
export default function useFile(files, path) {
  const [state, setState] = useState({});
  useEffect(() => {
    let current = true;
    if (path) files(path).then((data) => current && setState({ path, data }), () => current && setState({ path, failed: true }));
    return () => { current = false; };
  }, [files, path]);
  return state.path === path ? state : {};
}
