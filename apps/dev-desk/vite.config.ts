import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

export default defineConfig({
  plugins: [svelte()],
  resolve: {
    alias: {
      '@stk/ui-tokens': path.join(root, 'packages/ui-tokens'),
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5199,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:7199',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:7199',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
});
