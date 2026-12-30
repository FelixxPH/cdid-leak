import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DOWNLOADS_DIR = path.join(ROOT_DIR, 'downloads');
const MANIFEST_PATH = path.join(DOWNLOADS_DIR, 'release.json');
const CF_PAGES_MAX_BYTES = 25 * 1024 * 1024;

function parseArgs(argv) {
  const opts = {};
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--pc-url' && argv[i + 1]) {
      opts.pcUrl = argv[++i];
    } else if (arg === '--android-url' && argv[i + 1]) {
      opts.androidUrl = argv[++i];
    } else if (arg === '--version' && argv[i + 1]) {
      opts.version = argv[++i];
    }
  }
  return opts;
}

function sha256File(filePath) {
  const hash = crypto.createHash('sha256');
  hash.update(fs.readFileSync(filePath));
  return hash.digest('hex');
}

function loadManifest() {
  if (fs.existsSync(MANIFEST_PATH)) {
    return JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8'));
  }
  return {
    version: '1.0.0',
    updatedAt: null,
    pc: {
      filename: 'cdid-freecam-setup.exe',
      url: '/downloads/cdid-freecam-setup.exe',
      available: false,
      sizeBytes: 0,
      sha256: '',
    },
    android: {
      filename: 'cdid-freecam-android.apk',
      url: '/downloads/cdid-freecam-android.apk',
      available: false,
      sizeBytes: 0,
      sha256: '',
    },
  };
}

function inspectArtifact(entry, overrideUrl, label, version) {
  const filePath = path.join(DOWNLOADS_DIR, entry.filename);
  const exists = fs.existsSync(filePath) && fs.statSync(filePath).isFile();

  if (exists) {
    const sizeBytes = fs.statSync(filePath).size;
    const sha256 = sha256File(filePath);
    if (sizeBytes > CF_PAGES_MAX_BYTES) {
      console.warn(
        `[warn] ${entry.filename} is ${(sizeBytes / (1024 * 1024)).toFixed(2)} MiB, exceeding the 25 MiB Cloudflare Pages per-file limit.`,
      );
      console.warn(
        `       Upload it to Cloudflare R2 or GitHub Releases and rerun with --${label}-url <https-url>.`,
      );
    }
    const bust = `v=${encodeURIComponent(version)}&h=${sha256.slice(0, 8)}`;
    const baseUrl = overrideUrl || `/downloads/${entry.filename}`;
    const sep = baseUrl.includes('?') ? '&' : '?';
    return {
      ...entry,
      url: overrideUrl ? overrideUrl : `${baseUrl}${sep}${bust}`,
      available: true,
      sizeBytes,
      sha256,
    };
  }

  if (overrideUrl) {
    return {
      ...entry,
      url: overrideUrl,
      available: true,
    };
  }

  return {
    ...entry,
    url: `/downloads/${entry.filename}`,
    available: false,
    sizeBytes: 0,
    sha256: '',
  };
}

function main() {
  fs.mkdirSync(DOWNLOADS_DIR, { recursive: true });
  const opts = parseArgs(process.argv.slice(2));
  const current = loadManifest();
  const version = opts.version || current.version || '2.0.0';

  const next = {
    version,
    updatedAt: new Date().toISOString(),
    webController: true,
    pc: inspectArtifact(current.pc, opts.pcUrl, 'pc', version),
    android: inspectArtifact(current.android, opts.androidUrl, 'android', version),
  };

  const tmpPath = `${MANIFEST_PATH}.tmp`;
  const payload = `${JSON.stringify(next, null, 2)}\n`;
  let written = false;
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    try {
      fs.writeFileSync(tmpPath, payload, 'utf8');
      fs.renameSync(tmpPath, MANIFEST_PATH);
      written = true;
      break;
    } catch (err) {
      if (attempt === 5) throw err;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 180 * attempt);
    }
  }
  if (!written) throw new Error('Failed to update release.json');
  console.log(`[ok] Updated ${path.relative(ROOT_DIR, MANIFEST_PATH)}`);
  console.log(
    `     pc: ${next.pc.available ? `${next.pc.filename} (${next.pc.sizeBytes} bytes)` : 'unavailable'}`,
  );
  console.log(
    `     android: ${next.android.available ? `${next.android.filename} (${next.android.sizeBytes} bytes)` : 'unavailable'}`,
  );
}

main();
