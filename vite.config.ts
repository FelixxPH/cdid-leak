import fs from 'node:fs';
import path from 'node:path';
import type { Plugin } from 'vite';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const DIST_DIR = path.resolve(__dirname, 'dist/cdid');
const APP_DIR = path.join(DIST_DIR, 'app');

const MIME_TYPES: Record<string, string> = {
  '.webp': 'image/webp',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.json': 'application/json; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.exe': 'application/vnd.microsoft.portable-executable',
  '.apk': 'application/vnd.android.package-archive',
};

function cleanAppDir(): Plugin {
  return {
    name: 'clean-app-dir',
    buildStart() {
      if (!fs.existsSync(APP_DIR)) return;
      for (const entry of fs.readdirSync(APP_DIR)) {
        fs.rmSync(path.join(APP_DIR, entry), { recursive: true, force: true });
      }
    },
  };
}

function serveCompiledAssets(): Plugin {
  return {
    name: 'serve-compiled-assets',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const rawUrl = (req.url ?? '').split('?')[0];
        const isStatic =
          rawUrl.startsWith('/assets/') ||
          rawUrl.startsWith('/data/') ||
          rawUrl.startsWith('/downloads/') ||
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
  plugins: [react(), cleanAppDir(), serveCompiledAssets()],
  esbuild: {
    drop: ['console', 'debugger'],
    legalComments: 'none',
  },
  build: {
    outDir: 'dist/cdid',
    assetsDir: 'app',
    emptyOutDir: false,
    sourcemap: false,
    rollupOptions: {
      output: {
        entryFileNames: 'app/[hash].js',
        chunkFileNames: 'app/[hash].js',
        manualChunks: {
          react: ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
});
