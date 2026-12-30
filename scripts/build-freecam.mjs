import { execSync } from 'node:child_process';

const run = (cmd) => execSync(cmd, { stdio: 'inherit' });

console.log('[freecam] Building PC receiver (.exe)...');
run('powershell -NoProfile -ExecutionPolicy Bypass -File apps/pc-receiver/build_exe.ps1');

console.log('[freecam] Building Android controller (.apk)...');
run('powershell -NoProfile -ExecutionPolicy Bypass -File apps/android-controller/build_apk.ps1 -Variant release');

console.log('[freecam] Staging downloads manifest...');
run('node scripts/stage-freecam-downloads.mjs --version 1.0.6');
