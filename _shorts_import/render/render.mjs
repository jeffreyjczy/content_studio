// Renders one short from its folder (Shorts Studio pipeline).
//
//   node render/render.mjs <folder> [--draft] [--stills 2,10,25] [--thumb] [--no-video] [--music <file>] [--music-db -18]
//
// Reads <folder>\shots.json, words.json, brief.json (and voice.wav, assets\*). Writes:
//   --stills  build\stills\t<sec>.png   frames to LOOK at before the real render (quick)
//   --draft   build\draft.mp4           half size, fast, no music (to check timing)
//   (default) final\<Title>.mp4         1080x1920, voice + optional music, -14 LUFS (via pipeline/mix.py)
//   --thumb   thumbnail.png             the Thumbnail still (also made with every final render)
// shots.json: {"shots":[{start,end,scene,props,camera,text}], "thumbnail":{scene,props,text,sub}, "music":{"file","db","start"}}
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';
import {spawnSync} from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(HERE);
const args = process.argv.slice(2);
const folder = path.resolve(args.find((a) => !a.startsWith('--') && !/^[\d.,-]+$/.test(a)) || '');
const flag = (n) => args.includes(n);
const opt = (n) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : undefined; };
const die = (m) => { console.error(m); process.exit(1); };
if (!folder || !fs.existsSync(folder)) die('Usage: node render/render.mjs <short folder> [--draft] [--stills 2,10] [--thumb] [--no-video]');

const read = (f, d) => { try { return JSON.parse(fs.readFileSync(path.join(folder, f), 'utf8')); } catch { return d; } };
const plan = read('shots.json', null) || die('shots.json is missing or not valid JSON.');
const brief = read('brief.json', {});
const words = read('words.json', {words: [], duration: 0});
// Coding channels: spoken complexity ("n squared", "n log n") shows as Big-O in the captions ("O(n²)").
if ((brief.channel || {}).template === 'code-math' || (brief.channel || {}).style === 'chalk') {
  const BIG = [  // Thai first (longest first): "O ของ n กำลังสอง" -> O(n²)
    [['o', 'ของ', 'n', 'log', 'n'], 'O(n log n)'], [['o', 'ของ', 'n', 'กำลัง', 'สอง'], 'O(n²)'], [['o', 'ของ', 'n', 'กำลังสอง'], 'O(n²)'],
    [['o', 'ของ', 'log', 'n'], 'O(log n)'], [['o', 'ของ', 'n'], 'O(n)'], [['o', 'ของ', 'หนึ่ง'], 'O(1)'], [['o', 'ของ', '1'], 'O(1)'], [['o', 'ของ', 'one'], 'O(1)'], [['o', 'of', 'one'], 'O(1)'], [['o', 'of', '1'], 'O(1)'],
    [['n', 'กำลัง', 'สอง'], 'n²'], [['n', 'กำลังสอง'], 'n²'],[['n', 'log', 'n'], 'O(n log n)'], [['n', 'squared'], 'O(n²)'], [['n', 'square'], 'O(n²)'], [['n', 'cubed'], 'O(n³)'],
    [['log', 'n'], 'O(log n)'], [['big', 'o'], ''], [['o', 'of', 'n'], 'O(n)'],
    // English said in full, and Thai said the way it sounds ("โอ เอ็น")
    [['o', 'of', 'n', 'squared'], 'O(n²)'], [['o', 'of', 'n', 'square'], 'O(n²)'], [['o', 'of', 'n', 'cubed'], 'O(n³)'],
    [['o', 'of', 'n', 'log', 'n'], 'O(n log n)'], [['o', 'of', 'log', 'n'], 'O(log n)'],
    [['โอ', 'เอ็น', 'กำลัง', 'สอง'], 'O(n²)'], [['โอ', 'เอ็น', 'กำลังสอง'], 'O(n²)'], [['โอ', 'ของ', 'เอ็น', 'กำลัง', 'สอง'], 'O(n²)'],
    [['โอ', 'ของ', 'เอ็น'], 'O(n)'], [['โอ', 'เอ็น'], 'O(n)'], [['โอเอ็น'], 'O(n)'], [['โอ', 'วัน'], 'O(1)'], [['โอ', 'หนึ่ง'], 'O(1)']]
    // longest first, so "O of n squared" never stops at "O of n"
    .sort((a, b) => b[0].length - a[0].length);
  const W = words.words || [], out = [];
  const bare = (w) => String(w || '').toLowerCase().replace(/[^a-z0-9\u0e00-\u0e7f]/g, '');
  for (let i = 0; i < W.length; i++) {
    const hit = BIG.find(([seq]) => seq.every((x, k) => bare(W[i + k]?.w) === x));
    if (hit && hit[1]) {
      const n = hit[0].length, last = W[i + n - 1], tail = (last.w.match(/[.,!?]+$/) || [''])[0];
      out.push({...W[i], w: hit[1] + tail, e: last.e, br: last.br || W[i].br});
      i += n - 1;
    } else out.push(W[i]);
  }
  // Thai number words -> digits ("ห้าสิบ|ล้าน" -> 50,000,000; "ห้า สอง หก" stay separate numbers: 5 2 6).
  // Pieces join into one number only when no space separates them in the script (br) and the next adds a unit.
  const D = {ศูนย์: 0, หนึ่ง: 1, เอ็ด: 1, สอง: 2, ยี่: 2, สาม: 3, สี่: 4, ห้า: 5, หก: 6, เจ็ด: 7, แปด: 8, เก้า: 9};
  const U = {สิบ: 10, ร้อย: 100, พัน: 1000, หมื่น: 10000, แสน: 100000, ล้าน: 1000000};
  const TOK = new RegExp(`(${[...Object.keys(D), ...Object.keys(U)].sort((a, b) => b.length - a.length).join('|')})`, 'g');
  const toks = (w) => { const core = w.replace(/[.,!?]+$/, ''); const t = core.match(TOK) || []; return t.join('') === core && core ? t : null; };
  const value = (t) => {
    let total = 0, sec = 0, cur = null;
    for (const x of t) {
      if (x in D) cur = D[x];
      else if (x === 'ล้าน') { total = (total + sec + (cur ?? 0)) * 1e6; sec = 0; cur = null; }
      else { sec += (cur ?? 1) * U[x]; cur = null; }
    }
    return total + sec + (cur ?? 0);
  };
  const W2 = out, nums = [];
  for (let i = 0; i < W2.length; i++) {
    let t = toks(W2[i].w);
    if (!t || !(t[0] in D || t[0] === 'สิบ')) { nums.push(W2[i]); continue; }   // a lone unit word ("แสน", "พัน") is not a number
    // a one-digit count right after a number stays in words: "105 สองกอง" must not read "105 2 กอง"
    if (t.length === 1 && t[0] in D && i > 0 && /^\d[\d,.]*$/.test(W2[i - 1].w) && !W2[i].br && W2[i + 1] && !toks(W2[i + 1].w)) { nums.push(W2[i]); continue; }
    let j = i;
    while (j + 1 < W2.length && !W2[j].br && !/[.,!?]$/.test(W2[j].w)) {
      const n = toks(W2[j + 1].w);
      if (!n || !(n[0] in U)) break;
      t = [...t, ...n]; j++;
    }
    const v = value(t), tail = (W2[j].w.match(/[.,!?]+$/) || [''])[0];
    nums.push({...W2[i], w: (v >= 10000 ? v.toLocaleString('en-US') : String(v)) + tail, e: W2[j].e, br: W2[j].br, para: W2[j].para});
    i = j;
  }
  words.words = nums;
}
const meta = read('meta.json', {});
const ch = brief.channel || {};
const shots = plan.shots || [];
if (!shots.length) die('shots.json has no shots.');

// ---- validate the plan so mistakes fail fast with a clear message
const KNOWN = ['Starfield', 'Planet', 'Sun', 'BlackHole', 'Nebula', 'Galaxy', 'Orbit', 'KenBurns', 'Ship', 'Model', 'Wormhole', 'Pulsar', 'Artifact',
  'Code', 'Array', 'Grid', 'LinkedList', 'Stack', 'Queue', 'HashMap', 'Tree', 'Graph', 'Math', 'Plot', 'Complexity', 'Card', 'Tests', 'Talk', 'Compare', 'Items', 'Tiles'];
const extra = fs.readdirSync(path.join(HERE, 'src', 'scenes')).map((f) => f.replace(/\.tsx$/, ''));
for (const [i, s] of shots.entries()) {
  if (!KNOWN.includes(s.scene) && !extra.includes(s.scene)) die(`Shot ${i + 1}: unknown scene "${s.scene}". Known: ${KNOWN.join(', ')}.`);
  if (s.scene === 'KenBurns' && !(s.props && s.props.src && fs.existsSync(path.join(folder, s.props.src))))
    die(`Shot ${i + 1}: KenBurns needs props.src pointing to a file in the folder (e.g. "assets/crab.jpg").`);
  if (s.props && s.props.texture && !fs.existsSync(path.join(folder, s.props.texture))) die(`Shot ${i + 1}: texture ${s.props.texture} not found.`);
}
const voiceOk = fs.existsSync(path.join(folder, 'voice.wav'));
const duration = Math.max(words.duration || 0, shots[shots.length - 1].end || 0) + (voiceOk ? 0.9 : 0);

// ---- stage what the composition loads (voice, images) into a small public dir
const stage = path.join(os.tmpdir(), 'shorts-studio-render', crypto.createHash('md5').update(folder).digest('hex').slice(0, 10));
fs.rmSync(stage, {recursive: true, force: true});
fs.mkdirSync(path.join(stage, 'assets'), {recursive: true});
fs.cpSync(path.join(HERE, 'fonts'), path.join(stage, 'fonts'), {recursive: true});   // bundled OFL fonts (Mali: Thai handwriting)
if (voiceOk) fs.copyFileSync(path.join(folder, 'voice.wav'), path.join(stage, 'voice.wav'));
if (fs.existsSync(path.join(folder, 'assets'))) fs.cpSync(path.join(folder, 'assets'), path.join(stage, 'assets'), {recursive: true});

// ---- 3D models: a shot names one by its catalogue id (library/models/catalog.json), e.g. {"scene":"Model",
// "props":{"model":"quaternius/astronaut"}}, also inside "with":[{scene:"Model",props:{model}}]. Only catalogued
// models (CC0 or NASA) can be used; each one used is copied into the stage as models/<id>.glb.
const LIB = path.join(ROOT, 'library', 'models');
const catalog = (() => { try { return JSON.parse(fs.readFileSync(path.join(LIB, 'catalog.json'), 'utf8')).models; } catch { return []; } })();
const byId = Object.fromEntries(catalog.map((m) => [m.id, m]));
let usedDraco = false;
const stageModel = (props, where) => {
  if (!props || !props.model) return;
  const m = byId[props.model];
  if (!m) die(`${where}: unknown model "${props.model}". Pick an id from library/models/catalog.json.`);
  if (!['cc0', 'nasa'].includes(m.license)) die(`${where}: model "${m.id}" is not CC0 or NASA.`);
  const rel = `models/${m.id.replace(/[^a-z0-9-]+/gi, '_')}.glb`;
  fs.mkdirSync(path.join(stage, 'models'), {recursive: true});
  fs.copyFileSync(path.join(LIB, m.file), path.join(stage, rel));
  props.model = rel; props.modelInfo = {id: m.id, animations: m.animations};
  if (m.draco) usedDraco = true;
};
const eachScene = (s, where, fn) => { fn(s.props, where); for (const [j, w] of (s.props?.with || []).entries()) fn(w.props, `${where} with[${j}]`); };
for (const [i, s] of shots.entries()) eachScene(s, `Shot ${i + 1}`, stageModel);
if (plan.thumbnail) eachScene(plan.thumbnail, 'Thumbnail', stageModel);
if (usedDraco) fs.cpSync(path.join(HERE, 'node_modules', 'three', 'examples', 'jsm', 'libs', 'draco', 'gltf'), path.join(stage, 'draco'), {recursive: true});

/* Text written through a wrong code page (PowerShell 5.1 does this) arrives as "Ã‚Â°" instead of "°".
   Undo it: map each character back to its Windows-1252 byte and decode as UTF-8, as often as needed. */
const CP1252 = {0x20ac: 0x80, 0x201a: 0x82, 0x192: 0x83, 0x201e: 0x84, 0x2026: 0x85, 0x2020: 0x86, 0x2021: 0x87, 0x2c6: 0x88, 0x2030: 0x89,
  0x160: 0x8a, 0x2039: 0x8b, 0x152: 0x8c, 0x17d: 0x8e, 0x2018: 0x91, 0x2019: 0x92, 0x201c: 0x93, 0x201d: 0x94, 0x2022: 0x95, 0x2013: 0x96,
  0x2014: 0x97, 0x2dc: 0x98, 0x2122: 0x99, 0x161: 0x9a, 0x203a: 0x9b, 0x153: 0x9c, 0x17e: 0x9e, 0x178: 0x9f};
const fixText = (t) => {
  if (typeof t !== 'string') return t;
  for (let n = 0; n < 4 && /[ÃÂâ][\u0080-˿ -™]/.test(t); n++) {
    const bytes = [];
    for (const ch of t) { const c = ch.codePointAt(0); const b = c < 0x100 ? c : CP1252[c]; if (b === undefined) return t; bytes.push(b); }
    try { const u = new TextDecoder('utf-8', {fatal: true}).decode(Uint8Array.from(bytes)); if (u === t) break; t = u; } catch { break; }
  }
  return t;
};
for (const s of shots) { if (s.text) { const f = fixText(s.text); if (f !== s.text) { console.error(`fixed garbled text: "${s.text}" -> "${f}"`); s.text = f; } } }
if (plan.thumbnail) for (const k of ['text', 'sub', 'question', 'example']) if (plan.thumbnail[k]) plan.thumbnail[k] = fixText(plan.thumbnail[k]);

const props = {
  shots, words: words.words || [], duration, voice: voiceOk ? 'voice.wav' : null,
  title: meta.title || brief.title || path.basename(folder), channel: ch.name || 'Universe Heart', kind: brief.kind || 'fact',
  accent: plan.captionColor || ch.caption_accent || '#ffd166', captions: plan.captions !== false, thumbnail: plan.thumbnail,
  series: brief.series ? {name: brief.series.name, episode: brief.series.episode} : null,
  theme: {accent: ch.accent || null, style: ch.style || null},
  teacher: ch.teacher || null,
  captionFont: ch.caption_font || null,
};

const build = path.join(folder, 'build');
fs.mkdirSync(build, {recursive: true});
const t0 = Date.now();
const log = (m) => console.log(`[${((Date.now() - t0) / 1000).toFixed(0)}s] ${m}`);
log('bundling');
const serveUrl = await bundle({entryPoint: path.join(HERE, 'src', 'index.ts'), publicDir: stage, onProgress: () => {}});
const chromiumOptions = {gl: 'angle'};
const out = {folder, duration: +duration.toFixed(2)};

const stills = opt('--stills');
if (stills) {
  const comp = await selectComposition({serveUrl, id: 'UniverseShort', inputProps: props, chromiumOptions});
  fs.mkdirSync(path.join(build, 'stills'), {recursive: true});
  out.stills = [];
  for (const s of stills.split(',').map(Number).filter((x) => !isNaN(x))) {
    const file = path.join(build, 'stills', `t${String(s).replace('.', '_')}.png`);
    await renderStill({composition: comp, serveUrl, output: file, frame: Math.min(comp.durationInFrames - 1, Math.round(s * comp.fps)),
      inputProps: props, chromiumOptions, scale: 0.5});
    out.stills.push(file);
  }
  log(`stills: ${out.stills.length}`);
}

const wantVideo = !flag('--no-video') && !stills;
if (wantVideo) {
  const draft = flag('--draft');
  const comp = await selectComposition({serveUrl, id: 'UniverseShort', inputProps: props, chromiumOptions});
  const raw = path.join(build, draft ? 'draft.mp4' : 'render.mp4');
  let last = -1;
  await renderMedia({composition: comp, serveUrl, codec: 'h264', crf: draft ? 26 : 17, outputLocation: raw, inputProps: props, chromiumOptions,
    scale: draft ? 0.5 : 1, imageFormat: 'jpeg', jpegQuality: draft ? 75 : 92, audioBitrate: '192k',
    timeoutInMilliseconds: 120000,
    onProgress: ({progress}) => { const p = Math.floor(progress * 10); if (p !== last) { last = p; log(`rendering ${p * 10}%`); } }});
  out[draft ? 'draft' : 'render'] = raw;
  if (!draft) {
    const safe = (meta.title || brief.title || 'short').replace(/[<>:"/\\|?*\u0000-\u001f]+/g, '').replace(/\s+/g, ' ').trim().slice(0, 90) || 'short';
    fs.mkdirSync(path.join(folder, 'final'), {recursive: true});
    const fin = path.join(folder, 'final', `${safe}.mp4`);
    const music = opt('--music') || (plan.music && plan.music.file) || null;
    const py = fs.existsSync(path.join(ROOT, '.venv', 'Scripts', 'python.exe')) ? path.join(ROOT, '.venv', 'Scripts', 'python.exe') : 'python';
    const mixArgs = [path.join(ROOT, 'pipeline', 'mix.py'), raw, fin];
    if (music) mixArgs.push('--music', music, '--music-db', String(opt('--music-db') ?? (plan.music && plan.music.db) ?? -18),
      '--music-start', String((plan.music && plan.music.start) || 0));
    log('mixing audio');
    const r = spawnSync(py, mixArgs, {encoding: 'utf8'});
    if (r.status !== 0) die(`mix.py failed: ${(r.stderr || r.stdout || '').trim().slice(-600)}`);
    for (const f of fs.readdirSync(path.join(folder, 'final'))) if (f.endsWith('.mp4') && path.join(folder, 'final', f) !== fin) fs.rmSync(path.join(folder, 'final', f));
    out.final = fin;
  }
}
if (flag('--thumb') || (wantVideo && !flag('--draft'))) {
  const comp = await selectComposition({serveUrl, id: 'Thumbnail', inputProps: props, chromiumOptions});
  const file = path.join(folder, 'thumbnail.png');
  await renderStill({composition: comp, serveUrl, output: file, inputProps: props, chromiumOptions});
  out.thumbnail = file;
}
fs.rmSync(stage, {recursive: true, force: true});
log('done');
console.log(JSON.stringify(out));
