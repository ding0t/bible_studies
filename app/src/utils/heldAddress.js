// Keeps a tool's view in the address bar. The theme's navigation.tracking puts the nearest heading in the
// address after a scroll, which would drop the view a reader is about to copy, or to come Back to. Putting it
// back afterwards loses to a quick click on a link, so its writes to this page's hash are refused.
// `hashNow` gives the one hash that may be written. Returns the function that lets go.
export function holdAddress(hashNow) {
  const { history, location } = window;
  const write = history.replaceState;
  history.replaceState = (state, title, url) => {
    const to = url && new URL(url, location.href);
    if (to && to.pathname === location.pathname && to.hash !== hashNow()) return;
    write.call(history, state, title, url);
  };
  return () => {
    history.replaceState = write;
  };
}
