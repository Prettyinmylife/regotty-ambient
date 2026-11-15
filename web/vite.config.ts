import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// `npm run dev` serves the page with hot reload and sends the API to `python -m ambient arayuz` (port 8765);
// `npm run build` writes web/dist, which that Python server serves on its own (no Node needed to use it).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8765',
      '/ambient-teslim': 'http://127.0.0.1:8765',
    },
  },
});
