import { defineConfig } from 'vitest/config';
import { loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

// Injects the absolute site URL into static OG/Twitter meta tags at dev/build time.
// Falls back to relative URLs when VITE_SITE_URL is unset (local development).
const seoMetaPlugin = (siteUrl: string) => ({
  name: 'yelkadosh-seo-meta',
  transformIndexHtml(html: string) {
    return html.replaceAll('__SITE_URL__', siteUrl.replace(/\/$/, ''));
  },
});

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const siteUrl = env.VITE_SITE_URL || '';

  return {
    plugins: [react(), seoMetaPlugin(siteUrl)],
    server: {
      host: true,
      port: 5173,
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/media': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/static': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/sitemap.xml': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
        '/robots.txt': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
    build: {
      outDir: 'dist',
      sourcemap: false,
      rollupOptions: {
        output: {
          manualChunks: {
            'react-vendor': ['react', 'react-dom', 'react-router-dom'],
            'query-vendor': ['@tanstack/react-query'],
            'charts-vendor': ['recharts'],
          },
        },
      },
    },
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./src/tests/setup.ts'],
      css: true,
    },
  };
});
