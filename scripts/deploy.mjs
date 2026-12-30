import { execSync } from 'node:child_process';

const run = (cmd) => execSync(cmd, { stdio: 'inherit' });

run('node scripts/build-freecam.mjs');
run('python main.py');
run('npx vite build');
run('npx wrangler pages deploy ./dist/cdid --project-name=cdid-leak --branch=main');

const status = execSync('git status --porcelain', { encoding: 'utf8' }).trim();
if (status) {
  const stamp = new Date().toISOString().slice(0, 16).replace('T', ' ');
  run('git add -A');
  run(`git commit -m "deploy: ${stamp}"`);
}
run('git push origin main');
