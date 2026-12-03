/**
 * When the dashboard is shown in an iframe (for example a Code block on
 * www.resistancedb.org), tell the page around it how tall the dashboard is, so
 * the page can size the frame to fit and there is no scrollbar inside it.
 *
 * Sends `{ type: 'resistancedb:height', height }` to the parent whenever the
 * height changes. Only a number leaves the frame; the page checks the origin.
 * See docs/embedding.md for the snippet on the page side.
 */
export const HEIGHT_MESSAGE = 'resistancedb:height';

export function reportHeightToParent(): void {
  if (window.parent === window) return; // not embedded
  // The page around it has the site menu: hide the dashboard's own (styles.css).
  document.documentElement.classList.add('embedded');
  let last = 0;
  const send = () => {
    const height = Math.ceil(document.documentElement.getBoundingClientRect().height);
    if (height === last) return;
    last = height;
    window.parent.postMessage({ type: HEIGHT_MESSAGE, height }, '*');
  };
  // Safari before 13.1 has no ResizeObserver: report on load and on resize only.
  if (typeof ResizeObserver === 'function') new ResizeObserver(send).observe(document.documentElement);
  else window.addEventListener('resize', send);
  window.addEventListener('load', send);
  send();
}
