import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const reviewMode = process.env.MAPSCOUT_MODO_REVISAO || 'desativado';
if (!['desativado', 'consulta', 'qualificacao'].includes(reviewMode)) {
  throw new Error('MAPSCOUT_MODO_REVISAO invalido para o dev server.');
}

export default defineConfig({
  base: '/app/',
  plugins: [react(), tailwindcss(), {
    name: 'mapscout-review-dev-bootstrap', apply: 'serve',
    transformIndexHtml: () => [{ tag: 'meta', attrs: { name: 'mapscout-modo-revisao', content: reviewMode }, injectTo: 'head' }],
  }],
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false } } },
  test: { environment: 'jsdom', restoreMocks: true, include: ['src/**/*.test.{ts,tsx}'] },
});
