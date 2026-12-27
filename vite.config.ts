import fs from 'node:fs';
import path from 'node:path';
import type { Plugin } from 'vite';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const DIST_DIR = path.resolve(__dirname, 'dist/cdid');

const MIME_TYPES: Record<string, string> = {
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.json': 'application/json; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

function serveCompiledAssets(): Plugin {
  return {
    name: 'serve-compiled-assets',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const rawUrl = (req.url ?? '').split('?')[0];
        const isStatic =
          rawUrl.startsWith('/assets/') ||
          rawUrl.startsWith('/data/') ||
          rawUrl === '/logo-text.png' ||
          rawUrl === '/robots.txt' ||
          rawUrl === '/sitemap.xml';
        if (!isStatic) return next();

        const filePath = path.join(DIST_DIR, rawUrl.replace(/^\/+/, ''));
        if (!filePath.startsWith(DIST_DIR) || !fs.existsSync(filePath)) return next();

        const ext = path.extname(filePath).toLowerCase();
        res.setHeader('Content-Type', MIME_TYPES[ext] ?? 'application/octet-stream');
        fs.createReadStream(filePath).pipe(res);
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), serveCompiledAssets()],
  build: {
    outDir: 'dist/cdid',
    // Keep Vite bundles separate from dist/cdid/assets/ Roblox WebP thumbnails.
    assetsDir: 'app',
    emptyOutDir: false,
    rollupOptions: {
      output: {
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
          motion: ['framer-motion'],
        },
      },
    },
  },
});
