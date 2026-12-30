import { execSync } from 'node:child_process';

const run = (cmd) => execSync(cmd, { stdio: 'inherit' });

console.log('[freecam] Building CDID Freecam Studio (Windows installer)...');
run('powershell -NoProfile -ExecutionPolicy Bypass -File apps/pc-receiver/build_exe.ps1');

console.log('[freecam] Packaging macOS (.zip) and Linux (.tar.gz)...');
run('python scripts/package-unix-freecam.py');

console.log('[freecam] Staging downloads manifest...');
run('node scripts/stage-freecam-downloads.mjs --version 2.2.1');
