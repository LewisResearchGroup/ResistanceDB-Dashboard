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

// Relative base so the built site works from any path behind nginx.
export default defineConfig({
  base: './',
  plugins: [react(), reloadOnData()],
});
