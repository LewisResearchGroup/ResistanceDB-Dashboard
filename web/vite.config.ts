import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

/**
 * The page fetches public/data/*.json once on load, so code changes hot-reload
 * but new data would not show. Reload the page whenever the pipeline rewrites
 * the summary during `make dev`.
 */
function reloadOnData(): Plugin {
  return {
    name: 'reload-on-data',
    configureServer(server) {
      const onChange = (file: string) => {
        if (/[\\/]public[\\/]data[\\/][^\\/]+\.json$/.test(file)) server.ws.send({ type: 'full-reload' });
      };
      server.watcher.on('change', onChange);
      server.watcher.on('add', onChange);
    },
  };
}

/**
 * Oldest browsers the built site supports: iOS and macOS Safari 12 (2018), so
 * older iPhones still in use open it, and the matching Chrome, Edge and Firefox.
 * The build rewrites newer JavaScript and CSS (such as `padding-inline` or
 * `inset`) into forms these understand, so styles.css can be written plainly.
 * The one gap it cannot fill, flex `gap`, has a fallback at the end of styles.css.
 */
const SAFARI = 12;
const version = (major: number) => major << 16; // Lightning CSS's version format

// Relative base so the built site works from any path behind nginx.
export default defineConfig({
  base: './',
  plugins: [react(), reloadOnData()],
  build: {
    target: ['es2019', `safari${SAFARI}`, `ios${SAFARI}`, 'chrome87', 'edge88', 'firefox78'],
    cssMinify: 'lightningcss',
  },
  css: {
    transformer: 'lightningcss',
    lightningcss: {
      targets: { safari: version(SAFARI), ios_saf: version(SAFARI), chrome: version(87), edge: version(88), firefox: version(78) },
    },
  },
});
