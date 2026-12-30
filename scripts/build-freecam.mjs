import { execSync } from 'node:child_process';

const run = (cmd) => execSync(cmd, { stdio: 'inherit' });

console.log('[freecam] Building CDID Freecam Studio (custom UI installer)...');
run('powershell -NoProfile -ExecutionPolicy Bypass -File apps/pc-receiver/build_exe.ps1');

console.log('[freecam] Staging downloads manifest...');
run('node scripts/stage-freecam-downloads.mjs --version 2.0.1');
