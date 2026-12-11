import { defineConfig } from 'astro/config';

const backend = process.env.NEXO_BACKEND || 'http://127.0.0.1:8770';

export default defineConfig({
  output: 'static',
  build: { format: 'file' },
  devToolbar: { enabled: false },
  vite: {
    server: { proxy: { '/api': backend, '/mcp': backend, '/llms.txt': backend } },
  },
});
