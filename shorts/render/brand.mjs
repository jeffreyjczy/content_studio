// Channel art for a chalkboard channel: profile picture + banner (and a banner with the safe-area guides).
//   node render/brand.mjs <out folder> [--name "โค้ดวันละโค้ด"] [--line1 "..."] [--line2 "..."]
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const out = process.argv[2];
if (!out) { console.error('Usage: node render/brand.mjs <out folder> [--name ...] [--line1 ...] [--line2 ...]'); process.exit(2); }
const opt = (k) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : undefined; };
const props = Object.fromEntries([['name', opt('--name')], ['line1', opt('--line1')], ['line2', opt('--line2')]].filter(([, v]) => v));
fs.mkdirSync(out, {recursive: true});
const pub = fs.mkdtempSync(path.join(os.tmpdir(), 'shorts-brand-'));
fs.cpSync(path.join(HERE, 'fonts'), path.join(pub, 'fonts'), {recursive: true});
const serveUrl = await bundle({entryPoint: path.join(HERE, 'src', 'index.ts'), publicDir: pub, onProgress: () => {}});
const chromiumOptions = {gl: 'angle'};
for (const [id, file, extra] of [['CodeAvatar', 'profile-1600.png', {}], ['CodeBanner', 'banner-2560x1440.png', {}], ['CodeBanner', 'banner-guides.png', {guides: true}]]) {
  const inputProps = {...props, ...extra};
  const comp = await selectComposition({serveUrl, id, inputProps, chromiumOptions});
  await renderStill({composition: comp, serveUrl, output: path.join(out, file), inputProps, chromiumOptions});
  console.log('made', file);
}
fs.rmSync(pub, {recursive: true, force: true});
