/* Highlight Studio UI. Talks to Python through window.pywebview.api; media and thumbnails
   come from the local media server (same origin, token-protected). */
(function () {
'use strict';
const $ = s => document.querySelector(s);
const API = () => window.CS_API();   // Content Studio: this side's methods on the shared js_api (cs.js)
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* money in THB first (USD rate from settings; Claude bills in USD) */
const thb = usd => { const r = (S.settings && S.settings.thb_per_usd) || 34, v = usd * r; return `THB ${v < 10 ? v.toFixed(1) : Math.round(v).toLocaleString()}`; };

/* ---------- icons ---------- */
const P = {
 video:'<rect x="2.5" y="5" width="11" height="10" rx="2"/><path d="M13.5 9l4-2.5v7l-4-2.5"/>',
 scissors:'<circle cx="5.5" cy="6" r="2.5"/><circle cx="5.5" cy="14" r="2.5"/><path d="M7.6 7.3L17 15M7.6 12.7L17 5"/>',
 stack:'<rect x="3" y="7" width="14" height="10" rx="2"/><path d="M5 4.5h10M7 2h6"/>',
 gear:'<circle cx="10" cy="10" r="2.5"/><path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M4.7 15.3l1.4-1.4M13.9 6.1l1.4-1.4"/>',
 edit:'<path d="M12.8 4.2l3 3L7.5 15.5l-3.8.8.8-3.8z"/><path d="M11 6l3 3"/>',
 trash:'<path d="M3.5 5.5h13M8 5.5V3.8h4v1.7M5 5.5l.8 11h8.4l.8-11M8.5 8.5v5M11.5 8.5v5"/>',
 play:'<path d="M6.5 4.5v11l9-5.5z" fill="currentColor" stroke="none"/>',
 pause:'<path d="M7 4.5v11M13 4.5v11" stroke-width="2.4"/>',
 image:'<rect x="2.5" y="4" width="15" height="12" rx="2"/><circle cx="7" cy="8.5" r="1.5"/><path d="M17.5 13l-4-4-7 7"/>',
 sparkle:'<path d="M10 2.5l1.6 4.6 4.6 1.6-4.6 1.6L10 15l-1.6-4.7-4.6-1.6 4.6-1.6z"/><path d="M15.5 13.5l.6 1.6 1.6.6-1.6.6-.6 1.6-.6-1.6-1.6-.6 1.6-.6z"/>',
 plus:'<path d="M10 4v12M4 10h12"/>',
 folder:'<path d="M2.5 6v9a1.5 1.5 0 001.5 1.5h12a1.5 1.5 0 001.5-1.5V8a1.5 1.5 0 00-1.5-1.5H10L8.3 4.5H4A1.5 1.5 0 002.5 6z"/>',
 check:'<path d="M4.5 10.5l3.5 3.5 7.5-8"/>',
 chevron:'<path d="M7.5 5l5 5-5 5"/>',
 grid:'<rect x="3" y="3" width="6" height="6" rx="1"/><rect x="11" y="3" width="6" height="6" rx="1"/><rect x="3" y="11" width="6" height="6" rx="1"/><rect x="11" y="11" width="6" height="6" rx="1"/>',
 list:'<path d="M7 5h10M7 10h10M7 15h10M3 5h.01M3 10h.01M3 15h.01"/>',
 search:'<circle cx="8.5" cy="8.5" r="5"/><path d="M12.5 12.5l4.5 4.5"/>',
 x:'<path d="M5 5l10 10M15 5L5 15"/>',
 grip:'<path d="M7.5 5h.01M12.5 5h.01M7.5 10h.01M12.5 10h.01M7.5 15h.01M12.5 15h.01"/>',
 music:'<path d="M7.5 15V4.5l9-2v10"/><circle cx="5.5" cy="15" r="2"/><circle cx="14.5" cy="12.5" r="2"/>',
 copy:'<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M13 7V4.5A1.5 1.5 0 0011.5 3h-7A1.5 1.5 0 003 4.5v7A1.5 1.5 0 004.5 13H7"/>',
 activity:'<path d="M2.5 10h3l2-5 4 10 2-5h4"/>',
 queue:'<path d="M3 5h10M3 10h10M3 15h6M15 12v6M12 15h6"/>',
 retry:'<path d="M16 10a6 6 0 11-1.8-4.3"/><path d="M16 3.5v3h-3"/>',
 warn:'<path d="M10 3l7.5 13.5h-15z"/><path d="M10 8v3.5M10 14h.01"/>',
 loader:'<path d="M10 2.5a7.5 7.5 0 107.5 7.5"/>',
 eye:'<path d="M2 10s3-5.5 8-5.5 8 5.5 8 5.5-3 5.5-8 5.5S2 10 2 10z"/><circle cx="10" cy="10" r="2.3"/>',
 refresh:'<path d="M16.5 10a6.5 6.5 0 01-11.6 4M3.5 10a6.5 6.5 0 0111.6-4"/><path d="M15.5 2.5v3.5H12M4.5 17.5V14H8"/>',
 disk:'<rect x="2.5" y="5" width="15" height="10" rx="2"/><path d="M14 10h.01"/>',
 link:'<path d="M8.5 11.5a3.5 3.5 0 005 0l2.5-2.5a3.5 3.5 0 00-5-5l-1 1"/><path d="M11.5 8.5a3.5 3.5 0 00-5 0L4 11a3.5 3.5 0 005 5l1-1"/>',
 expand:'<path d="M3 7.5V3h4.5M17 7.5V3h-4.5M3 12.5V17h4.5M17 12.5V17h-4.5"/>',
 star:'<path d="M10 2.8l2.2 4.6 5 .7-3.6 3.5.9 5-4.5-2.4-4.5 2.4.9-5L2.8 8.1l5-.7z"/>',
 book:'<path d="M3.5 4.5c2-1 4.5-1 6.5.5 2-1.5 4.5-1.5 6.5-.5v11c-2-1-4.5-1-6.5.5-2-1.5-4.5-1.5-6.5-.5z"/><path d="M10 5v11"/>',
 clock:'<circle cx="10" cy="10" r="7.5"/><path d="M10 5.5V10l3 2"/>',
 phone:'<rect x="6" y="2.5" width="8" height="15" rx="2"/><path d="M9.2 15h1.6"/>',
 gauge:'<path d="M3.5 14a7 7 0 1113 0"/><path d="M10 14l3.5-4.5"/>',
};
/* "18:40" (or "Mon 18:40" when it isn't today) for an epoch-seconds time */
const clockTime = (s, day = false) => { const d = new Date(s * 1000), t = d.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
  return day || d.toDateString() !== new Date().toDateString() ? `${d.toLocaleDateString([], {weekday: 'short'})} ${t}` : t; };
const ic = (n, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 20 20" aria-hidden="true">${P[n]}</svg>`;

/* ---------- state ---------- */
let K = '';
const DEMO = /demo/.test(location.hash);  // dev only: --open page:demo fills queue and jobs with long sample labels
const DEMO_JOBS = [
  {id: 'demo1', kind: 'highlight', state: 'running', path: 'demo', title: 'Valorant 2026.08.01 - 16.15.54.03', model: 'sonnet', step: 3,
   steps: ['Claim', 'Probe', 'Analyze', 'Plan clips', 'Render', 'Check', 'Finish'], elapsed: 372,
   activity: 'python valorant_plan.py "E:\\Recordings\\Valorant\\Valorant 2026.08.01 - 16.15.54.03.mp4" "C:\\Work\\highlight-work\\Valorant_2026.08.01-16.15.54.03\\kills.json" --match "1=Breeze/Viper" --match "2=Sunset/Reyna"'},
  {id: 'demo2', kind: 'merge', state: 'running', path: 'demo', title: 'A very long merged video name for the weekend Valorant and Arena Breakout montage', clips: [1, 2, 3, 4],
   music: 'E:\\Music\\Highlights\\tonytonychopper999 - FEEL THE RUSH [NCS Release].mp3', step: 1, steps: ['Read clips', 'Beat-sync', 'Plan cuts', 'Encode', 'Finish'], elapsed: 41,
   activity: 'music: tonytonychopper999 - FEEL THE RUSH [NCS Release].mp3  140.0 BPM, starts at 3.42s'},
  {id: 'demo3', kind: 'highlight', state: 'failed', path: 'demo', title: 'Arena Breakout Infinite 2026.07.05 - 14.50.12.33', model: 'default', step: 2, steps: ['Claim'], elapsed: 95,
   error: 'ffmpeg exited with code 1: E:\\Recordings\\Arena Breakout Infinite\\Arena Breakout Infinite 2026.07.05 - 14.50.12.33.mp4: Invalid data found when processing input'},
];
const D = {footage: [], sets: [], merged: [], tracks: [], jobs: [], watch: {waiting: [], ytal: false}, disk: null, claude: {}, roots: {}, loaded: {}};
const S = {page: 'footage', view: 'grid', q: '', status: 'all', sort: 'newest', minScore: 0, favOnly: false,
  sel: {footage: new Set(), shorts: new Set(), music: new Set()}, queue: [], queueOpen: false, jobsOpen: false,
  detail: null, collapsed: new Set(), merge: {fmt: 'short', hq: true, style: 'auto', intro: 'auto', outro: 'auto', music: 'any', mix: 'music', mvol: 50, ovol: 50, name: ''},
  musicTab: 'library', ncsQ: '', ncsMode: 'search', ncsSort: 'ncs', ncsProfile: null, ncsPls: null, ncsPl: null, ncsItems: null, ncsLoading: false, ncsError: '', genre: 'all', playing: null,
  lookup: null, lookupBusy: false, link: '', settings: {}, musicVol: 0.5, playingInfo: null};
let clipById = new Map(), clipByPath = new Map(), recById = new Map(), setOfClip = new Map();
const prevJobState = new Map();

const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (_) { return d; } };
S.ncsMode = lsGet('ncsMode', 'search'); S.ncsSort = lsGet('ncsSort', 'ncs');   // remembered NCS view and sort
const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };

/* ---------- formatting ---------- */
const dur = s => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`; };
// same units as File Explorer (1 GB = 1024³ bytes), so numbers match what Windows shows
const size = b => b >= 1073741824 ? `${(b / 1073741824).toFixed(1)} GB` : `${Math.max(1, Math.round(b / 1048576))} MB`;
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const when = ts => { if (!ts) return ''; const d = new Date(ts); if (isNaN(d)) return ts;
  return `${d.getDate()} ${MON[d.getMonth()]} ${d.getFullYear()}, ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const base = p => String(p || '').split(/[\\/]/).pop();
const plural = (n, a, b) => `${n} ${n === 1 ? a : (b || a + 's')}`;
const mediaUrl = p => `/media?k=${K}&p=${encodeURIComponent(p)}`;
const thumbUrl = (p, f = 0.1, w = 480) => `/thumb?k=${K}&p=${encodeURIComponent(p)}&f=${f}&w=${w}`;
const frameUrl = (p, i) => `/thumb?k=${K}&p=${encodeURIComponent(p)}&i=${i}&w=360`;
const GAMEC = {};
const gameColor = g => { if (!(g in GAMEC)) { const known = {'Valorant': 0, 'Arena Breakout Infinite': 1, 'Gray Zone Warfare': 2, 'Wardogs': 3, 'Desktop': 5};
  GAMEC[g] = `var(--g${known[g] ?? (Object.keys(GAMEC).length % 6)})`; } return GAMEC[g]; };

const STATUS = {done: 'Done', new: 'New', processing: 'Processing', queued: 'Queued', failed: 'Failed', too_small: 'Too small',
  recording: 'Recording', stale: 'Stuck', changed: 'Changed', original_deleted: 'Deleted'};

/* ---------- data ---------- */
function jobFor(path) {
  const lp = String(path).toLowerCase();
  return D.jobs.find(j => j.kind === 'highlight' && j.path.toLowerCase() === lp && (j.state === 'queued' || j.state === 'running'));
}
function effStatus(r) {
  const j = jobFor(r.path);
  if (j) return j.state === 'running' ? 'processing' : 'queued';
  return r.status;
}
const runnable = r => ['new', 'failed', 'stale'].includes(effStatus(r));
const selectable = r => !['recording', 'processing', 'queued'].includes(effStatus(r));

async function loadFootage() {
  D.footage = await API().footage(); D.loaded.footage = true;
  recById = new Map(D.footage.map(r => [r.id, r]));
  for (const id of [...S.sel.footage]) if (!recById.has(id)) S.sel.footage.delete(id);
}
async function loadShorts() {
  D.sets = await API().shorts(); D.loaded.shorts = true;
  clipById = new Map(); clipByPath = new Map(); setOfClip = new Map();
  for (const s of D.sets) for (const c of s.clips) { c.game = s.game; clipById.set(c.id, c); clipByPath.set(c.path.toLowerCase(), c); setOfClip.set(c.id, s); }
  for (const id of [...S.sel.shorts]) if (!clipById.has(id)) S.sel.shorts.delete(id);
  const before = S.queue.length;
  S.queue = S.queue.filter(p => clipByPath.has(p.toLowerCase()));
  if (S.queue.length !== before) saveQueue();
}
async function loadMerged() { D.merged = await API().merged(); D.loaded.merged = true; }
async function loadMusic() { D.tracks = await API().music_list(); D.loaded.music = true; }
// free space + recording time left. The recording speed is measured on open and after a recording
// (rescan); jobs, deletes and Refresh re-read the free space only. Never polled, never while recording.
async function loadDisk(rescan = true) { D.disk = await API().disk(rescan); renderTop(); }
// recording time left, counted down from the last scan while a recording runs (no disk reads)
function recLeft() {
  const k = D.disk && D.disk.rec; if (!k) return null;
  const since = D.rec && D.rec.recording && D.disk.at ? Math.max(0, Date.now() / 1000 - Math.max(D.disk.at, D.rec.started_at)) : 0;
  return Math.max(0, k.secs - since);
}
const clipOfPath = p => clipByPath.get(String(p).toLowerCase());

/* ---------- video player with an in-app full screen ----------
   The browser's own full screen only fills the app's web area and leaves the window's
   title bar (and its close button) showing, with no way out except Esc. This mode makes
   the window itself full screen and shows an "Exit full screen" X at the top left. */
function videoBox(path, title, autoplay = false) {
  return `<div class="vwrap"><video controls ${autoplay ? 'autoplay' : ''} preload="metadata" controlslist="nofullscreen nodownload noremoteplayback" disablepictureinpicture src="${mediaUrl(path)}"></video>
    <button class="vfs" data-action="fs-enter" title="Full screen (or double-click the video)" aria-label="Full screen">${ic('expand')}</button>
    <div class="vtop"><span class="vtitle">${esc(title)}</span><button class="vclose" data-action="fs-exit" aria-label="Exit full screen"><span>Exit full screen</span>${ic('x')}</button></div></div>`;
}
let theaterEl = null, idleT = null;
function enterTheater(wrap) {
  if (!wrap || theaterEl) return;
  theaterEl = wrap; wrap.classList.add('theater'); API().set_fullscreen(true); wakeTheater();
}
function exitTheater() {
  if (theaterEl) { theaterEl.classList.remove('theater', 'idle'); theaterEl = null; }
  clearTimeout(idleT); API().set_fullscreen(false);
}
function wakeTheater() {
  if (!theaterEl) return;
  theaterEl.classList.remove('idle'); clearTimeout(idleT);
  idleT = setTimeout(() => theaterEl && theaterEl.classList.add('idle'), 2500);
}
document.addEventListener('dblclick', e => {
  const v = e.target.closest('.vwrap video'); if (!v) return;
  e.preventDefault(); e.stopPropagation();
  theaterEl ? exitTheater() : enterTheater(v.closest('.vwrap'));
}, true);
document.addEventListener('fullscreenchange', () => {  // fallback if the browser's full screen still gets triggered
  const fe = document.fullscreenElement;
  if (fe && fe.tagName === 'VIDEO') { document.exitFullscreen().catch(() => {}); enterTheater(fe.closest('.vwrap')); }
});
document.addEventListener('mousemove', () => { if (theaterEl) wakeTheater(); }, true);
// videos remember the last volume/mute you set (50% the first time); media events don't bubble, so listen in the capture phase
let videoVol = lsGet('videoVol', 0.5), videoMuted = lsGet('videoMuted', false);
document.addEventListener('loadstart', e => {
  const v = e.target;
  if (v.tagName === 'VIDEO' && !v.dataset.vol) { v.volume = videoVol; v.muted = videoMuted; v.dataset.vol = '1'; }
}, true);
document.addEventListener('volumechange', e => {
  const v = e.target;
  if (v.tagName !== 'VIDEO' || !v.dataset.vol) return;
  if (v.volume !== videoVol) { videoVol = v.volume; lsSet('videoVol', videoVol); }
  if (v.muted !== videoMuted) { videoMuted = v.muted; lsSet('videoMuted', videoMuted); }
}, true);

/* ---------- shell ---------- */
// only touch the DOM when the markup really changed (renderTop runs every second)
function setHTML(el, html) { if (el && el._html !== html) { el.innerHTML = html; el._html = html; } }
function setAttr(el, k, v) { if (el && el.getAttribute(k) !== String(v)) el.setAttribute(k, v); }
function renderTop() {
  const d = D.disk;
  if (d && d.total) {
    const used = 1 - d.free / d.total;
    const rec = d.rec, lowRec = rec && rec.secs < 3600;
    const cls = 'disk num' + (d.free < 20e9 || lowRec ? ' low' : ''); if ($('#disk').className !== cls) $('#disk').className = cls;
    setHTML($('#disk'), `${ic('disk')}<span>${esc(d.drive)} ${size(d.free)} free of ${size(d.total)}</span>${rec ? `<span class="rectime">≈ ${hm(rec.secs)} of recording</span>` : ''}<span class="bar"><i style="width:${(used * 100).toFixed(0)}%"></i></span>`);
    const tip = rec ? `About ${hm(rec.secs)} of recording fits (between ${hm(rec.secs_low)} and ${hm(rec.secs_high)}, depending on the game), at your current settings: ${rec.h}p ${rec.fps} fps, ${(rec.bps * 3600 / 1073741824).toFixed(1)} GB per hour, measured from your last ${plural(rec.files, 'recording')}. 2 GB is kept free.` : 'Free space on the recordings drive';
    if ($('#disk').title !== tip) $('#disk').title = tip;
  }
  { const u = D.usage, el = $('#usage');
    if (el) {
      let html = '', tip = '';
      if (u && u.use === 'signin' && u.now) {
        const f = u.now.five_hour, w = u.now.seven_day, pc = x => x ? `${Math.round(x.used * 100)} %` : '?';
        html = `${ic('gauge')}<span>5 h ${pc(f)} · week ${pc(w)}</span>`;
        tip = `Claude usage (${u.now.stale ? 'last seen' : 'now'}): 5-hour limit ${pc(f)}${f && f.resets ? `, resets ${clockTime(f.resets)}` : ''}; weekly ${pc(w)}${w && w.resets ? `, resets ${clockTime(w.resets, true)}` : ''}. A highlight run only starts if its estimate fits.`;
        el.className = 'usage num' + ((f && f.used > 0.85) || (w && w.used > 0.85) ? ' low' : '');
      } else if (u && u.use === 'key') {
        html = `${ic('gauge')}<span>${thb(u.spent_usd)}${u.budget_thb ? ` of THB ${u.budget_thb.toLocaleString()}` : ''} this month</span>`;
        tip = 'Spent on your Anthropic API key by Content Studio this month.';
        el.className = 'usage num' + (u.budget_thb && u.spent_usd * (u.thb_per_usd || 34) > u.budget_thb * 0.85 ? ' low' : '');
      }
      setHTML(el, html); el.hidden = !html; if (el.title !== tip) el.title = tip;
    } }
  const active = D.jobs.filter(j => j.state === 'running' || j.state === 'queued').length;
  setHTML($('#jBtn'), `${active ? ic('loader', 'spin') : ic('activity')}<span>Jobs</span><span class="count num ${active ? '' : 'zero'}">${active}</span>`);
  setAttr($('#jBtn'), 'aria-pressed', S.jobsOpen);
  setHTML($('#qBtn'), `${ic('queue')}<span>Merge queue</span><span class="count num ${S.queue.length ? '' : 'zero'}">${S.queue.length}</span>`);
  setAttr($('#qBtn'), 'aria-pressed', S.queueOpen);
  renderRec();
}
/* recording (AMD Adrenalin or NVIDIA App, via its record hotkey). The timer shows minutes only and is
   refreshed every 15 s from started_at: no backend calls, one text node. */
// "10 h 43 m", "43 m"
const hm = s => { s = Math.max(0, Math.floor(s / 60)); const h = Math.floor(s / 60), m = s % 60; return h ? `${h} h ${String(m).padStart(2, '0')} m` : `${m} m`; };
function recElapsed() {
  const m = Math.max(0, Math.floor((Date.now() / 1000 - D.rec.started_at) / 60));
  return m < 1 ? '<1m' : m < 60 ? `${m}m` : `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`;
}
function renderRec() {
  const r = D.rec, box = $('#recBox'); if (!box) return;
  if (!r) return setHTML(box, '');
  const hk = esc(r.hotkey || 'Ctrl+Shift+E');
  if (r.phase === 'starting' || r.phase === 'stopping')
    return setHTML(box, `<button class="tb-btn recbtn" disabled>${ic('loader', 'spin')}<span>${r.phase === 'starting' ? 'Starting…' : 'Stopping…'}</span></button>`);
  if (r.recording) {
    const secsLeft = recLeft(), left = secsLeft != null ? hm(secsLeft) : '';
    const tip = `Recording ${esc(r.game)} since ${new Date(r.started_at * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'})}, ${size(r.size)} so far${left ? `. Space for about ${left} more` : ''}`;
    return setHTML(box, `<span class="recpill" title="${tip}"><span class="rec-dot"></span><b>REC</b><span class="recgame">${esc(r.game)}</span><span class="num" data-recel>${recElapsed()}</span>${left ? `<span class="recleft num ${secsLeft < 3600 ? 'low' : ''}" data-recleft>${left} left</span>` : ''}</span><button class="tb-btn recstop" data-action="rec-toggle" title="Stop recording (${hk})">Stop</button>`);
  }
  setHTML(box, `<button class="tb-btn recbtn" data-action="rec-toggle" title="Start recording with ${esc((D.recInfo && D.recInfo.label) || 'your recorder')} (${hk})"><span class="rec-dot idle"></span><span>Record</span></button>`);
}
function tickRec() {
  if (!(D.rec && D.rec.recording)) return;
  const t = recElapsed(); document.querySelectorAll('[data-recel]').forEach(el => { if (el.textContent !== t) el.textContent = t; });
  const s = recLeft(); if (s == null) return;
  const l = `${hm(s)} left`; document.querySelectorAll('[data-recleft]').forEach(el => { if (el.textContent !== l) el.textContent = l; el.classList.toggle('low', s < 3600); });
}
function renderNav() {
  const nClips = D.sets.reduce((a, s) => a + s.clips.length, 0);
  const items = [['footage', 'video', 'Footage', D.footage.length], ['shorts', 'scissors', 'Shorts', nClips],
    ['merged', 'stack', 'Merged', mergedTop().length], ['music', 'music', 'Music', D.tracks.length]];
  $('#nav').innerHTML = items.map(([k, i, l, b]) => `<button data-action="nav" data-page="${k}" ${S.page === k ? 'aria-current="page"' : ''}>${ic(i)}<span>${l}</span><span class="badge num">${D.loaded[k] ? b : ''}</span></button>`).join('')
    + `<span class="grow"></span><button data-action="nav" data-page="settings" ${S.page === 'settings' ? 'aria-current="page"' : ''}>${ic('gear')}<span>Settings</span></button>`;
}
function render() {
  renderTop(); renderNav();
  const m = $('#main'), keep = m.scrollTop;
  const fn = {footage: pageFootage, shorts: pageShorts, merged: pageMerged, music: pageMusic, settings: pageSettings}[S.page];
  m.innerHTML = fn();
  m.scrollTop = keep;
  renderQueue(); renderFlyout(); renderNow();
  if (theaterEl && !theaterEl.isConnected) exitTheater();
}
const loadingPage = (title) => `<div class="page"><div class="pagehead"><h1>${title}</h1></div><div class="loading">${ic('loader', 'spin')}Reading your folders…</div></div>`;

/* ---------- Footage ---------- */
function filteredRecs() {
  const q = S.q.toLowerCase();
  const list = D.footage.filter(r => {
    const st = effStatus(r);
    const okS = S.status === 'all' || (S.status === 'new' ? runnable(r) : S.status === 'processing' ? (st === 'processing' || st === 'queued') : st === S.status);
    return okS && (!q || r.file.toLowerCase().includes(q));
  });
  const sorters = {newest: (a, b) => b.recorded.localeCompare(a.recorded), oldest: (a, b) => a.recorded.localeCompare(b.recorded),
    size: (a, b) => b.size - a.size, length: (a, b) => b.dur - a.dur};
  // the live recording first, then files the recorder still holds, then the chosen sort
  const rank = r => isLive(r) ? 0 : r.status === 'recording' ? 1 : 2;
  return list.sort((x, y) => rank(x) - rank(y) || sorters[S.sort](x, y));
}
function isLive(r) { return !!(D.rec && D.rec.recording && D.rec.path.toLowerCase() === r.path.toLowerCase()); }

function jobPct(j) { return j && j.state === 'running' ? Math.round(((j.step || 0) + 0.5) / (j.steps || []).length * 100) : 0; }
function pill(r) {
  const st = effStatus(r), j = jobFor(r.path);
  if (isLive(r))  // live, even while still "too small"
    return `<span class="pill st-recording"><span class="rec-dot"></span>Recording <span class="num" data-recel>${recElapsed()}</span></span>`;
  if (st === 'done') return `<span class="pill st-done">${ic('check')}${r.clips != null ? plural(r.clips, 'short') : 'Done'}</span>`;
  if (st === 'processing') return `<span class="pill st-processing">${ic('loader', 'spin')}${j ? esc(j.steps[j.step] || 'Processing') : 'Processing'}</span>`;
  if (st === 'recording')
    return `<span class="pill st-recording" title="The recorder still has this file open. It can be processed once it's released (closing AMD Software releases it).">Finishing</span>`;
  return `<span class="pill st-${st}">${STATUS[st] || esc(st)}</span>`;
}
function thumbBox(path, durS, f, extra = '', portrait = false) {
  return `<div class="thumb ${portrait ? 'portrait' : ''}" data-scrub="${durS || 0}" data-p="${esc(path)}">
    <img loading="lazy" src="${thumbUrl(path, f)}" data-src="${thumbUrl(path, f)}" alt="" draggable="false">
    <span class="scrub"></span><span class="scrubtime num"></span>${extra}</div>`;
}
function recCard(r) {
  const sel = S.sel.footage.has(r.id), dis = !selectable(r), j = jobFor(r.path), st = effStatus(r);
  const extra = `${dis ? '' : `<button class="chk" data-action="check" data-id="${r.id}" data-kind="footage" role="checkbox" aria-checked="${sel}" aria-label="Select">${ic('check')}</button>`}
    ${pill(r)}<span class="dur num">${dur(r.dur)}</span>${st === 'processing' ? `<span class="progress"><i style="width:${jobPct(j)}%"></i></span>` : ''}`;
  return `<div class="card ${sel ? 'selected' : ''} ${dis ? 'disabled' : ''} ${S.detailRec === r.id ? 'open' : ''}" data-action="card" data-id="${r.id}" data-kind="footage" title="${esc(r.file)}">
    ${thumbBox(r.path, r.dur, 0.1, extra)}
    <div class="cname">${esc(when(r.recorded))}</div>
    <div class="cmeta num"><span data-rsize="${r.id}">${size(r.size)}</span>${r.res ? `<span>${esc(r.res)}</span>` : ''}${st === 'failed' && r.reason ? `<span class="bad" title="${esc(r.reason)}">${esc(r.reason.slice(0, 60))}</span>` : ''}</div></div>`;
}
function recRow(r) {
  const sel = S.sel.footage.has(r.id), dis = !selectable(r), st = effStatus(r);
  const label = st === 'done' && r.clips != null ? plural(r.clips, 'short') : (STATUS[st] || st);
  return `<tr class="${sel ? 'selected' : ''}" data-action="card" data-id="${r.id}" data-kind="footage">
    <td>${dis ? '' : `<button class="boxchk" data-action="check" data-id="${r.id}" data-kind="footage" role="checkbox" aria-checked="${sel}" aria-label="Select">${ic('check')}</button>`}</td>
    <td class="name" title="${esc(r.file)}">${esc(r.file)}</td><td class="r num">${dur(r.dur)}</td><td class="r num" data-rsize="${r.id}">${size(r.size)}</td><td>${esc(r.res)}</td>
    <td class="num">${esc(when(r.recorded))}</td><td><span class="tpill st-${st}">${esc(label)}</span></td></tr>`;
}
function pageFootage() {
  if (!D.loaded.footage) return loadingPage('Footage');
  const list = filteredRecs(), liveGame = (list.find(isLive) || list.find(r => r.status === 'recording') || {}).game;
  // the game being recorded comes first
  const games = [...new Set(list.map(r => r.game))].sort((x, y) => (y === liveGame) - (x === liveGame) || x.localeCompare(y));
  const total = D.footage.reduce((a, r) => a + r.size, 0), nNew = D.footage.filter(r => r.status === 'new').length;
  let h = `<div class="page"><div class="pagehead"><h1>Footage</h1><span class="sub num">${plural(D.footage.length, 'recording')}, ${size(total)} in ${esc(D.roots.recordings)}. ${nNew} not processed yet.</span></div>
  <div class="toolbar">
   <label class="search">${ic('search')}<input id="q" type="text" placeholder="Search recordings" value="${esc(S.q)}" aria-label="Search recordings"></label>
   <select class="select" id="statusSel" aria-label="Status">${[['all', 'All statuses'], ['new', 'Not processed'], ['done', 'Done'], ['processing', 'Processing'], ['too_small', 'Too small']].map(([v, l]) => `<option value="${v}" ${S.status === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
   <select class="select" id="sortSel" aria-label="Sort">${[['newest', 'Newest first'], ['oldest', 'Oldest first'], ['size', 'Largest first'], ['length', 'Longest first']].map(([v, l]) => `<option value="${v}" ${S.sort === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
   <button class="btn ghost" data-action="refresh" title="Scan the folders again">${ic('refresh')}Refresh</button>
   <span class="grow"></span>
   <div class="seg" role="group" aria-label="View"><button data-action="view" data-view="grid" aria-pressed="${S.view === 'grid'}">${ic('grid')}Thumbnails</button><button data-action="view" data-view="table" aria-pressed="${S.view === 'table'}">${ic('list')}Details</button></div>
  </div>`;
  if (!D.footage.length) h += `<div class="empty"><b>No recordings yet</b>Recordings saved to ${esc(D.roots.recordings)} show up here.</div>`;
  else if (!list.length) h += `<div class="empty"><b>No recordings match</b>Clear the search or pick another status.</div>`;
  for (const g of games) {
    const rs = list.filter(r => r.game === g), col = S.collapsed.has('f:' + g);
    h += `<section class="group ${col ? 'collapsed' : ''}"><div class="ghead">
      <button class="toggle" data-action="collapse" data-g="f:${esc(g)}" aria-expanded="${!col}">${ic('chevron')}<span class="gdot" style="background:${gameColor(g)}"></span>${esc(g)}</button>
      <span class="gmeta num">${plural(rs.length, 'recording')}, ${size(rs.reduce((a, r) => a + r.size, 0))}</span><span class="grow"></span>
      <button class="linkbtn" data-action="sel-group" data-g="${esc(g)}" data-mode="new">Select not processed</button>
      <button class="linkbtn" data-action="sel-group" data-g="${esc(g)}" data-mode="all">Select all</button></div><div class="gbody">`;
    h += S.view === 'grid' ? `<div class="grid">${rs.map(recCard).join('')}</div>`
      : `<div class="tablewrap wide"><table><thead><tr><th style="width:36px"></th><th>Name</th><th class="r">Length</th><th class="r">Size</th><th>Resolution</th><th>Recorded</th><th>Status</th></tr></thead><tbody>${rs.map(recRow).join('')}</tbody></table></div>`;
    h += `</div></section>`;
  }
  const sel = [...S.sel.footage].map(id => recById.get(id)).filter(Boolean), run = sel.filter(runnable).length;
  h += `</div><div class="cmdbar ${sel.length ? '' : 'hide'}" role="toolbar" aria-label="Selection">
   <span class="info num"><strong>${sel.length} selected</strong>, ${size(sel.reduce((a, r) => a + r.size, 0))}</span>
   <button class="btn primary" data-action="make" ${run ? '' : 'disabled'} title="${sel.length - run ? `${sel.length - run} already processed or too small, skipped` : ''}">${ic('sparkle')}Make highlights${run ? ` (${run})` : ''}</button>
   <button class="btn danger" data-action="del-footage">${ic('trash')}Delete${sel.length > 1 ? ` (${sel.length})` : ''}</button>
   <button class="btn ghost" data-action="clear" data-kind="footage">Clear</button></div>`;
  return h;
}

/* ---------- Shorts ---------- */
function pageShorts() {
  if (!D.loaded.shorts) return loadingPage('Shorts');
  const q = S.q.toLowerCase();
  const match = c => (!S.favOnly || c.fav) && (c.score == null ? S.minScore === 0 : c.score >= S.minScore) && (!q || c.title.toLowerCase().includes(q) || c.file.toLowerCase().includes(q));
  const sets = D.sets.map(s => ({...s, vis: s.clips.filter(match)})).filter(s => s.vis.length);
  const games = [...new Set(sets.map(s => s.game))].sort();
  const nClips = D.sets.reduce((a, s) => a + s.clips.length, 0), nFav = D.sets.reduce((a, s) => a + s.clips.filter(c => c.fav).length, 0);
  let h = `<div class="page"><div class="pagehead"><h1>Shorts</h1><span class="sub num">${plural(nClips, 'short')} from ${plural(D.sets.length, 'recording')}${nFav ? `, ${plural(nFav, 'favorite')}` : ''} in ${esc(D.roots.highlights)}</span></div>
  <div class="toolbar"><label class="search">${ic('search')}<input id="q" type="text" placeholder="Search shorts" value="${esc(S.q)}" aria-label="Search shorts"></label>
   <select class="select" id="minScore" aria-label="Minimum score">${[0, 60, 70, 80].map(v => `<option value="${v}" ${S.minScore == v ? 'selected' : ''}>${v ? `Score ${v}+` : 'Any score'}</option>`).join('')}</select>
   <button class="btn ${S.favOnly ? 'favon' : 'ghost'}" data-action="fav-only" aria-pressed="${S.favOnly}" title="Show only your favorite shorts">${ic('star')}Favorites${nFav ? ` <span class="num">${nFav}</span>` : ''}</button>
   <button class="btn ghost" data-action="af-open" title="Pick favorites of one game that fill a music track">${ic('sparkle')}Auto-fill</button>
   <button class="btn ghost" data-action="refresh">${ic('refresh')}Refresh</button></div>`;
  if (!nClips) h += `<div class="empty"><b>No shorts yet</b>Pick recordings on the Footage page and choose Make highlights.</div>`;
  else if (S.favOnly && !nFav) h += `<div class="empty"><b>No favorites yet</b>Hover a short and click the star to mark it as a favorite.</div>`;
  else if (!sets.length) h += `<div class="empty"><b>No shorts match</b>Clear the search, lower the minimum score${S.favOnly ? ' or turn off Favorites' : ''}.</div>`;
  for (const g of games) {
    const col = S.collapsed.has('s:' + g);
    const gs = sets.filter(s => s.game === g).sort((a, b) => b.label.localeCompare(a.label));
    const allClosed = gs.every(s => S.collapsed.has('r:' + s.id));
    h += `<section class="group ${col ? 'collapsed' : ''}"><div class="ghead"><button class="toggle" data-action="collapse" data-g="s:${esc(g)}" aria-expanded="${!col}">${ic('chevron')}<span class="gdot" style="background:${gameColor(g)}"></span>${esc(g)}</button>
      <span class="gmeta num">${plural(gs.length, 'recording')}, ${plural(gs.reduce((a, s) => a + s.vis.length, 0), 'short')}</span><span class="grow"></span>
      ${gs.length > 1 ? `<button class="linkbtn" data-action="collapse-sets" data-g="${esc(g)}" data-mode="${allClosed ? 'expand' : 'collapse'}">${allClosed ? 'Expand all' : 'Collapse all'}</button>` : ''}</div><div class="gbody">`;
    for (const s of gs) {
      const older = !s.current && D.sets.some(o => o.current && o.path.toLowerCase().startsWith(s.path.toLowerCase() + '\\'));
      const closed = S.collapsed.has('r:' + s.id);
      const scores = s.vis.map(c => c.score).filter(x => x != null), best = scores.length ? Math.max(...scores) : null;
      const nSel = s.vis.filter(c => S.sel.shorts.has(c.id)).length;
      h += `<div class="setgroup ${closed ? 'collapsed' : ''}"><div class="sub-ghead" data-set-id="${s.id}">
        <button class="subtoggle" data-action="collapse" data-g="r:${s.id}" aria-expanded="${!closed}">${ic('chevron')}${ic('folder')}<strong>${esc(s.label)}</strong></button>
        ${older ? '<span class="oldtag">Earlier run</span>' : ''}<span class="num">${plural(s.vis.length, 'short')}${best != null ? `, best ${best}` : ''}${nSel ? `, <span class="inqueue">${nSel} selected</span>` : ''}</span><span class="grow"></span>
        <button class="linkbtn" data-action="reveal" data-p="${esc(s.path)}">Show in folder</button><button class="linkbtn" data-action="sel-set" data-id="${s.id}">Select all</button></div>
        <div class="grid small">${closed ? '' : s.vis.map(clipCard).join('')}</div></div>`;
    }
    h += `</div></section>`;
  }
  const n = S.sel.shorts.size, len = [...S.sel.shorts].reduce((a, id) => a + (clipById.get(id)?.len || 0), 0);
  h += `</div><div class="cmdbar ${n ? '' : 'hide'}" role="toolbar" aria-label="Selection"><span class="info num"><strong>${n} selected</strong>, ${dur(len)}</span>
   <button class="btn primary" data-action="add-queue">${ic('plus')}Add to merge queue</button>
   ${(() => { const allFav = n && [...S.sel.shorts].every(id => clipById.get(id)?.fav); return `<button class="btn" data-action="fav-sel" data-on="${allFav ? 0 : 1}">${ic('star')}${allFav ? 'Unfavorite' : 'Favorite'}</button>`; })()}
   <button class="btn danger" data-action="del-shorts">${ic('trash')}Delete${n > 1 ? ` (${n})` : ''}</button>
   <button class="btn ghost" data-action="clear" data-kind="shorts">Clear</button></div>`;
  return h;
}
// "Used in 1 Short, 2 16:9": 9:16 Shorts and 16:9 videos keep separate usage
function usedLabel(c) {
  const parts = [c.used_short ? `${c.used_short} Short${c.used_short === 1 ? '' : 's'}` : '', c.used_long ? `${c.used_long} 16:9` : ''].filter(Boolean);
  return parts.length ? `Used in ${parts.join(', ')}` : '';
}
function clipCard(c) {
  const sel = S.sel.shorts.has(c.id), q = S.queue.some(p => p.toLowerCase() === c.path.toLowerCase());
  const extra = `<button class="chk" data-action="check" data-id="${c.id}" data-kind="shorts" role="checkbox" aria-checked="${sel}" aria-label="Select">${ic('check')}</button>
    <button class="fav ${c.fav ? 'on' : ''}" data-action="fav" data-id="${c.id}" aria-pressed="${!!c.fav}" aria-label="${c.fav ? 'Remove from favorites' : 'Add to favorites'}" title="${c.fav ? 'Remove from favorites' : 'Add to favorites'}">${ic('star')}</button>
    ${c.score != null ? `<span class="score num ${c.score >= 85 ? 'top' : ''}" title="Score">${c.score}</span>` : ''}<span class="dur num">${dur(c.len)}</span>`;
  return `<div class="card ${sel ? 'selected' : ''} ${c.fav ? 'faved' : ''} ${S.detail === c.id ? 'open' : ''}" data-action="open-clip" data-id="${c.id}" data-kind="shorts" title="${esc(c.file)}">
    ${thumbBox(c.path, c.len, 0.4, extra)}
    <div class="cname">${esc(c.title)}</div>
    <div class="cmeta">${c.n != null ? `<span class="num">#${String(c.n).padStart(2, '0')}${c.sub || ''}</span>` : ''}${q ? '<span class="inqueue">In merge queue</span>' : ''}${c.used ? `<span class="used" title="Shorts (9:16) and 16:9 videos are tracked separately">${ic('stack')}${usedLabel(c)}</span>` : ''}</div></div>`;
}

/* ---------- Merge queue ---------- */
const QCOL = ['var(--accent)', 'var(--g1)', 'var(--g2)', 'var(--g3)', 'var(--g0)'];
const MSTYLES = [['auto', 'Auto mix: follows the music and the kills'], ['hype', 'Hype: hard cuts, shake, RGB split'],
  ['punchy', 'Punchy: zoom and flash on kills'], ['glitch', 'Glitch: pixel and slice transitions'],
  ['cinematic', 'Cinematic: slow dissolves, graded'], ['clean', 'Clean: plain crossfades']];
// openings and endings (merge_highlights.py --intro / --outro)
const MINTROS = [['auto', 'Auto: from the music and the shorts'], ['cold', 'Cold open: one uncut take with game sound, then the music rises in'],
  ['riser', 'Riser: muffled build-up opens on the first kill'], ['tease', 'Teaser: a take from the finale, rewind, then the start'],
  ['none', 'None: music from the first second']];
// A Short (9:16) has no teaser: its rewind costs too much of a short video (merge_highlights.py turns it into auto)
const introOpts = () => S.merge.fmt === 'short' ? MINTROS.filter(([v]) => v !== 'tease') : MINTROS;
const introSel = () => { const v = S.merge.intro || 'auto'; return S.merge.fmt === 'short' && v === 'tease' ? 'auto' : v; };
const introTip = () => S.merge.fmt === 'short'
  ? "How the Short starts. Auto picks a riser when the song's drop lands on the first kill, otherwise a cold open (no teaser on Shorts)"
  : "How the video starts. Auto picks a riser when the song's drop lands on the first kill, a teaser for about 1 in 3 videos, otherwise a cold open";
const MOUTROS = [['auto', 'Auto: slow fade when the song is still loud, else long fade'], ['slowfade', 'Slow fade: picture slows and fades, music ends last'],
  ['fade', 'Long fade: music and picture fade out together, slowly'], ['none', 'Short fade: the old quick fade-out']];
const OUTRO_NAME = {slowfade: 'Slow fade', fade: 'Long fade', none: 'Short fade'};
// auto's chances, e.g. ": Riser 61%, Teaser 27%, Cold open 12%" (styles used in recent merges get less)
function oddsText(o, names) {
  const e = Object.entries(o || {}).sort((x, y) => y[1] - x[1]);
  return e.length > 1 ? ': ' + e.map(([k, v]) => `${names[k] || k} ${Math.round(v * 100)}%`).join(', ') : '';
}
const INTRO_NAME = {cold: 'Cold open', riser: 'Riser', tease: 'Teaser', none: 'No opening'};
function trackLabel(t) { return `${t.artist ? t.artist + ' - ' : ''}${t.title || t.file}`; }
function renderQueue() {
  const el = $('#queue'); el.hidden = !S.queueOpen; if (!S.queueOpen) return;
  if (qDrag) return;   // never rebuild under a drag; the drop redraws it
  const oldList = el.querySelector('#qlist'), qScroll = oldList ? oldList.scrollTop : 0;
  el.style.width = (S.queueW || 340) + 'px';
  const items = S.queue.map(clipOfPath).filter(Boolean), total = items.reduce((a, c) => a + c.len, 0);
  // an Arena Breakout raid clip is a whole video: it merges alone (story style)
  const raid = items.length === 1 && items[0].type === 'raid', canMerge = raid || (items.length >= 2 && !items.some(c => c.type === 'raid'));
  const limit = S.merge.fmt === 'short' ? 180 : null, scale = limit ? Math.max(limit, total) : Math.max(total, 1);
  const scored = items.filter(c => c.score != null),
    avgScore = scored.length ? Math.round(scored.reduce((a, c) => a + c.score, 0) / scored.length) : null;
  let acc = 0;
  const usable = D.tracks.filter(t => t.credit_state !== 'missing');
  if (S.qPlay && !items.some(c => c.path === S.qPlay)) S.qPlay = null;
  // the open short's player survives the redraw (the panel redraws often), so it keeps playing
  const oldVid = el.querySelector('.qvid .vwrap'), keepVid = oldVid && oldVid.dataset.p === S.qPlay ? oldVid : null;
  if (keepVid) keepVid.remove();
  el.innerHTML = `${RESIZER}<div class="qhead"><h2>Merge queue</h2><span class="grow"></span><button class="linkbtn" data-action="sq-dialog" title="Save this queue, or open, update or delete a saved one">Saved</button><button class="linkbtn" data-action="af-open" title="Fill the queue with favorites that fit a music track">Auto-fill</button>${items.length ? '<button class="linkbtn" data-action="q-clear">Clear</button>' : ''}<button class="iconbtn" data-action="toggle-queue" aria-label="Hide merge queue">${ic('x')}</button></div>
  ${savedQBar()}
  ${items.length ? `<ol class="qlist" id="qlist">${items.map((c, i) => { const open = S.qPlay === c.path;
    return `<li class="qitem ${open ? 'open' : ''}" data-qp="${esc(c.path)}" style="--qc:${QCOL[i % QCOL.length]}">
    <span class="grip" title="Drag to reorder">${ic('grip')}</span><button class="mini" data-action="q-play" data-p="${esc(c.path)}" aria-expanded="${open}" aria-label="${open ? 'Close' : 'Play'} ${esc(c.title)}" title="${open ? 'Close the player' : 'Play'}"><img src="${thumbUrl(c.path, 0.4)}" alt="" draggable="false"><span class="pl">${ic(open ? 'x' : 'play')}</span></button>
    <span class="t"><b title="${esc(c.title)}">${esc(c.title)}</b><span class="num">${dur(c.len)}${c.score != null ? `, score ${c.score}` : ''}, ${esc(c.game)}</span></span>
    <button class="iconbtn" data-action="q-remove" data-p="${esc(c.path)}" aria-label="Remove">${ic('x')}</button>
    ${open ? `<div class="qvid" data-for="${esc(c.path)}"></div>` : ''}</li>`; }).join('')}</ol>`
   : `<div class="qempty">Select shorts and choose <b>Add to merge queue</b>. Drag them into the order you want.<div class="qor">or</div><button class="btn" data-action="af-open">${ic('sparkle')}Auto-fill from favorites</button></div><div style="flex:1"></div>`}
  ${items.length ? `<div class="timeline" title="Raw length of each short">${items.map((c, i) => { const op = limit && acc >= limit ? .35 : 1; acc += c.len;
      return `<i style="width:${c.len / scale * 100}%;background:${QCOL[i % QCOL.length]};opacity:${op}" title="${esc(c.title)} ${dur(c.len)}"></i>`; }).join('')}${limit ? `<span class="limit" style="left:${limit / scale * 100}%"></span>` : ''}</div>
   <div class="tl-label num ${limit && total > limit ? 'over' : ''}"><span>${dur(total)} before trimming${avgScore != null ? ` · avg score ${avgScore}` : ''}</span><span>${limit ? (total > limit ? `${dur(total - limit)} over 3:00, trimming may fix it` : '3:00 Short limit') : 'No length limit'}</span></div>` : ''}
  <div class="qopts">
   <div class="field"><label for="outName">Name</label><input type="text" id="outName" value="${esc(S.merge.name)}" placeholder="Merged video name"></div>
   <div class="field"><label>Format</label><div class="seg" role="group"><button data-action="fmt" data-v="short" aria-pressed="${S.merge.fmt === 'short'}">Short 9:16</button><button data-action="fmt" data-v="long" aria-pressed="${S.merge.fmt === 'long'}">Long 16:9</button></div></div>
   <div class="field"><label for="musicSel">Music</label><select class="select" id="musicSel"><option value="any" ${S.merge.music === 'any' ? 'selected' : ''}>Shuffle tracks that have a credit${usable.length ? '' : ' (none yet)'}</option>${D.tracks.map(t => `<option value="${esc(t.path)}" ${t.credit_state === 'missing' ? 'disabled' : ''} ${S.merge.music === t.path ? 'selected' : ''}>${esc(trackLabel(t))}${t.credit_state === 'missing' ? ' (add a credit first)' : ` · ${usedText(t, 'not used yet')}`}</option>`).join('')}</select></div>
   ${msActive() ? `<div class="field"><span></span><span class="msrow num" title="Auto-fill starts the music here so its drop lands on the first kill">${ic('music')}<span>Music from ${dur(S.merge.musicStart)}${S.merge.musicDrop != null ? ` (drop at ${dur(S.merge.musicDrop)})` : ''}</span><button class="iconbtn" data-action="ms-clear" aria-label="Start the music at its normal start" title="Use the track's normal start">${ic('x')}</button></span></div>` : ''}
   <div class="field"><label for="styleSel">Style</label><select class="select" id="styleSel" title="Auto mixes the styles cut by cut, from the music's energy and how fast the kills come">${MSTYLES.map(([v, l]) => `<option value="${v}" ${S.merge.style === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
   <div class="field"><label for="introSel">Opening</label><select class="select" id="introSel" title="${introTip()}">${introOpts().map(([v, l]) => `<option value="${v}" ${introSel() === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
   <div class="field"><label for="outroSel">Ending</label><select class="select" id="outroSel" title="How the video ends">${MOUTROS.map(([v, l]) => `<option value="${v}" ${(S.merge.outro || 'auto') === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
   <div class="field"><label for="mixSel">Sound</label><select class="select" id="mixSel">${[['music', 'Steady: music plays under the game'], ['balanced', 'Game first: music also dips on shots'], ['musiconly', 'Music only: no game sound']].map(([v, l]) => `<option value="${v}" ${S.merge.mix === v ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
   <details class="volacc" id="volAcc" ${S.volOpen ? 'open' : ''}><summary><span class="chev">${ic('chevron')}</span><span>Volume</span><span class="note num" id="volSum">${S.merge.mix === 'musiconly' ? '' : `Music ${S.merge.mvol ?? 50}% · `}Video ${S.merge.ovol ?? 50}%</span></summary><div class="volbody">
   ${S.merge.mix === 'musiconly' ? '' : `<div class="field"><label for="mvol">Music</label><span class="np-vol mvol" title="Compared with the gameplay, measured per video. 100% = as loud as the game, 50% = half as loud."><input type="range" id="mvol" min="10" max="150" step="5" value="${S.merge.mvol ?? 50}" aria-label="Music volume compared with the game"><span class="num" id="mvolTxt">${S.merge.mvol ?? 50}%</span><span class="note">of game</span></span></div>`}
   <div class="field"><label for="ovol">Video</label><span class="np-vol mvol" title="How loud the finished video is. 100% = YouTube's standard level (-14 LUFS), 50% = half as loud (-20 LUFS)."><input type="range" id="ovol" min="25" max="100" step="5" value="${S.merge.ovol ?? 50}" aria-label="Overall video volume"><span class="num" id="ovolTxt">${S.merge.ovol ?? 50}%</span><span class="note">overall</span></span></div>
   </div></details>
   <div class="field"><label>1440p</label><span style="display:flex;align-items:center;gap:8px"><button class="switch" data-action="hq" role="switch" aria-checked="${S.merge.hq}" aria-label="1440p output"></button><span class="note">${S.merge.hq ? 'Higher quality on YouTube' : '1080p'}</span></span></div>
  </div>
  ${raid ? `<p class="note" style="margin:0 16px">${ic('sparkle')} Arena Breakout raid: merged on its own as a long 16:9 story video. Its cuts stay as they are, the music stays quiet and drops out in fights, and YouTube chapters are saved next to it. Format, style, opening and ending are not used.</p>` : ''}
  <div class="qactions">${raid ? '' : `<button class="btn fitbtn" data-action="fit-open" ${items.length >= 3 && canMerge && usable.length ? '' : 'disabled'} title="${items.length < 3 ? 'Add at least 3 shorts' : !usable.length ? 'Add a music track with a credit first' : 'Reorder the shorts so kills land on the beats, the busiest shorts play over the loud parts and a multi-kill hits the drop'}">${ic('music')}Fit to music</button>`}<button class="btn" data-action="preview" ${!canMerge ? 'disabled' : ''}>${ic('eye')}Preview cuts</button><button class="btn primary" data-action="merge" ${!canMerge ? 'disabled' : ''} title="${!canMerge ? (items.some(c => c.type === 'raid') ? 'A raid is merged on its own: keep only that raid in the queue' : 'Add at least 2 shorts') : ''}">${ic('stack')}Merge</button></div>`;
  const newList = el.querySelector('#qlist'); if (newList) newList.scrollTop = qScroll;   // keep the scroll position
  bindDrag();  const slot = el.querySelector('.qvid');
  if (slot) {
    if (keepVid) slot.appendChild(keepVid);
    else { const c = clipOfPath(S.qPlay); slot.innerHTML = videoBox(S.qPlay, c ? c.title : base(S.qPlay), true); slot.firstElementChild.dataset.p = S.qPlay;
      slot.scrollIntoView({block: 'nearest', behavior: 'smooth'}); }
  } else if (keepVid) keepVid.querySelector('video').pause();
}
// the queue and the collapsed groups go to the settings file too, so they survive even when the
// page's localStorage doesn't (a different port is a different origin)
function saveQueue() { if (!DEMO) { lsSet('queue', S.queue); API().settings_set({queue: S.queue}); } }
function saveCollapsed() { const c = [...S.collapsed]; lsSet('collapsed', c); API().settings_set({collapsed: c}); }
/* resize a side panel (merge queue or details) by dragging its left edge; double-click to reset */
const QMIN = 280, QDEF = 340, DDEF = 420, qMax = () => Math.max(QMIN, Math.min(900, window.innerWidth - 460));
const RESIZER = '<div class="qresize" title="Drag to resize. Double-click to reset." role="separator" aria-orientation="vertical" aria-label="Resize panel"></div>';
const panelKey = el => el.id === 'detail' ? ['detailW', DDEF] : ['queueW', QDEF];
document.addEventListener('pointerdown', e => {
  const h = e.target.closest('.qresize'); if (!h || e.button !== 0) return;
  e.preventDefault();
  const q = h.parentElement, [key] = panelKey(q), startX = e.clientX, startW = q.getBoundingClientRect().width;
  h.classList.add('dragging'); document.body.classList.add('resizing');
  const move = ev => { S[key] = Math.round(Math.max(QMIN, Math.min(qMax(), startW + (startX - ev.clientX)))); q.style.width = S[key] + 'px'; };
  const up = () => { window.removeEventListener('pointermove', move); h.classList.remove('dragging'); document.body.classList.remove('resizing'); lsSet(key, S[key]); };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up, {once: true});
});
/* auto-fill: drag the highlighted music window to another part of the song (Shorts). The shorts
   stay; autofill.py snaps the start to the nearest bar line and re-times them. */
let afDragged = false;
document.addEventListener('pointerdown', e => {
  const svg = e.target.closest('.afstrip svg'), w = svg && svg.querySelector('.win.drag');
  if (!w || e.button !== 0 || !S.af || !S.af.res || S.af.busy) return;
  const box = svg.getBoundingClientRect(), L = +w.dataset.l, r = S.af.res;
  const x0 = +w.getAttribute('x'), wd = +w.getAttribute('width'), startX = e.clientX;
  const px = (e.clientX - box.left) / box.width * 1000;
  if (px < x0 || px > x0 + wd) return;      // outside the window: a click there just plays from that point
  e.preventDefault();
  const span = r.music_end - r.music_start, txt = $('#afMusicTxt'), was = txt ? txt.innerHTML : '';
  let dt = 0, moved = false;
  w.classList.add('dragging'); document.body.classList.add('afdragging');
  const move = ev => {
    if (Math.abs(ev.clientX - startX) > 3) moved = true;
    const x = Math.max(0, Math.min(1000 - wd, x0 + (ev.clientX - startX) / box.width * 1000));
    w.setAttribute('x', x.toFixed(1));
    dt = (x - x0) / 1000 * L;
    if (txt && moved) txt.textContent = `Move to ${dur(r.music_start + dt)} to ${dur(Math.min(L, r.music_start + dt + span))}. Let go to re-time the shorts`;
  };
  const up = () => {
    window.removeEventListener('pointermove', move);
    w.classList.remove('dragging'); document.body.classList.remove('afdragging');
    if (!moved) return;                       // a plain click: the click handler plays from there
    afDragged = true; setTimeout(() => { afDragged = false; }, 0);   // the click after a drag isn't a seek
    if (Math.abs(dt) < 0.25) { w.setAttribute('x', x0); if (txt) txt.innerHTML = was; return; }
    S.af.anchor = (r.drop != null ? r.drop : r.music_start) + dt;
    afGenerate({pin: r.clips.map(c => c.path)});   // same shorts, new section
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up, {once: true});
});
document.addEventListener('dblclick', e => {
  const h = e.target.closest('.qresize'); if (!h) return;
  const q = h.parentElement, [key, def] = panelKey(q);
  S[key] = def; lsSet(key, def); q.style.width = def + 'px';
});
window.addEventListener('resize', () => {
  for (const [id, key] of [['queue', 'queueW'], ['detail', 'detailW']]) {
    if (S[key] && S[key] > qMax()) { S[key] = qMax(); const q = document.getElementById(id); if (q) q.style.width = S[key] + 'px'; }
  }
});
function volSum() { const el = $('#volSum'); if (el) el.textContent = `${S.merge.mix === 'musiconly' ? '' : `Music ${S.merge.mvol ?? 50}% · `}Video ${S.merge.ovol ?? 50}%`; }
// the Volume section remembers whether it is open (the queue is rebuilt often); 'toggle' doesn't bubble
document.addEventListener('toggle', e => { if (e.target.id === 'volAcc') { S.volOpen = e.target.open; lsSet('volOpen', S.volOpen); } }, true);
// "Name" -> "Name v2", "Name v2" -> "Name v3", "Name v2 v2 v2" -> "Name v3"; skips versions that already exist
function nextVersion(name) {
  const tail = name.match(/(\s+v\d+)+$/i), base = tail ? name.slice(0, tail.index) : name;
  let n = Math.max(1, ...((tail ? tail[0] : '').match(/\d+/g) || []).map(Number)) + 1;
  const taken = new Set((D.merged || []).map(x => x.name.toLowerCase()));
  while (taken.has(`${base} v${n}`.toLowerCase())) n++;
  return `${base} v${n}`;
}
function saveMergeOpts() { API().settings_set({merge: {fmt: S.merge.fmt, hq: S.merge.hq, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto', music: S.merge.music, mix: S.merge.mix, mvol: S.merge.mvol ?? 50, ovol: S.merge.ovol ?? 50}}); }
/* reorder the merge queue with the pointer (not HTML drag and drop: during a native drag the
   list can't be scrolled with the wheel). The wheel works while dragging, and the list scrolls
   by itself near its top and bottom edges. Dropping below the middle of the last short puts it last. */
let qDrag = null;
function bindDrag() {
  const list = $('#qlist'); if (!list) return;
  list.addEventListener('pointerdown', e => {
    if (e.button !== 0 || qDrag) return;
    const li = e.target.closest('.qitem');
    if (!li || e.target.closest('button, input, select, a, .qvid')) return;
    const x0 = e.clientX, y0 = e.clientY;
    let d = null, raf = 0, lastY = y0;
    const items = () => [...list.querySelectorAll('.qitem')].filter(x => x !== li);
    // the short the dragged one goes before (null = at the end), with its marker
    const place = () => {
      list.querySelectorAll('.over, .over-end').forEach(x => x.classList.remove('over', 'over-end'));
      const its = items(); if (!its.length) return;
      d.before = its.find(x => { const r = x.getBoundingClientRect(); return lastY < r.top + r.height / 2; }) || null;
      if (d.before) d.before.classList.add('over'); else its[its.length - 1].classList.add('over-end');
    };
    const edgeScroll = () => {
      const r = list.getBoundingClientRect(), zone = Math.min(48, r.height / 4);
      const v = lastY < r.top + zone ? -(r.top + zone - lastY) : lastY > r.bottom - zone ? lastY - (r.bottom - zone) : 0;
      if (v) { list.scrollTop += Math.max(-24, Math.min(24, v / 2)); place(); }
      raf = requestAnimationFrame(edgeScroll);
    };
    const move = ev => {
      lastY = ev.clientY;
      if (!d) {
        if (Math.hypot(ev.clientX - x0, ev.clientY - y0) < 5) return;   // a click, not a drag (yet)
        d = qDrag = {path: li.dataset.qp, before: null};
        li.classList.add('dragging'); document.body.classList.add('qdragging');
        raf = requestAnimationFrame(edgeScroll);
      }
      ev.preventDefault(); place();
    };
    const end = (drop) => {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', cancel); window.removeEventListener('keydown', key, true);
      list.removeEventListener('scroll', onScroll);
      if (!d) return;
      cancelAnimationFrame(raf); qDrag = null;
      document.body.classList.remove('qdragging'); li.classList.remove('dragging');
      list.querySelectorAll('.over, .over-end').forEach(x => x.classList.remove('over', 'over-end'));
      // the click that follows a drag must not open the player
      const eat = ev => { ev.stopPropagation(); ev.preventDefault(); };
      window.addEventListener('click', eat, true); setTimeout(() => window.removeEventListener('click', eat, true), 0);
      if (drop) {
        const to = d.before ? d.before.dataset.qp : null;
        const q = S.queue.filter(x => x !== d.path);
        const at = to ? q.indexOf(to) : q.length;
        q.splice(at < 0 ? q.length : at, 0, d.path);
        if (q.join('\n') !== S.queue.join('\n')) { S.queue = q; saveQueue(); render(); return; }
      }
      renderQueue();
    };
    const up = () => end(true), cancel = () => end(false);
    const key = ev => { if (ev.key === 'Escape' && d) { ev.stopPropagation(); end(false); } };
    const onScroll = () => { if (d) place(); };   // wheel scrolling while dragging moves the marker too
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', cancel); window.addEventListener('keydown', key, true);
    list.addEventListener('scroll', onScroll, {passive: true});
  });
}
function mergeOpts(musicOverride) {
  const music = musicOverride || S.merge.music;
  return {clips: S.queue, name: S.merge.name || defaultName(), fmt: S.merge.fmt, hq: S.merge.hq, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto', mix: S.merge.mix || 'music', mvol: S.merge.mvol ?? 50, ovol: S.merge.ovol ?? 50, music,
    music_start: msActive() && music === S.merge.musicStartFor ? S.merge.musicStart : null};
}
function defaultName() {
  const games = [...new Set(S.queue.map(clipOfPath).filter(Boolean).map(c => c.game))];
  const d = new Date();
  return `${games.length === 1 ? games[0] : 'Highlights'} ${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}.${String(d.getMinutes()).padStart(2, '0')}`;
}
// the auto-fill music window (starts at the drop) only applies to the track it was made for
const msActive = () => S.merge.musicStart != null && S.merge.musicStartFor && S.merge.musicStartFor === S.merge.music;
function setMusicStart(v) {
  if (v) { S.merge.musicStart = v.start; S.merge.musicStartFor = v.track; S.merge.musicDrop = v.drop; }
  else { S.merge.musicStart = null; S.merge.musicStartFor = null; S.merge.musicDrop = null; }
  if (!DEMO) lsSet('musicStart', v || null);
}

/* ---------- Auto-fill: favorites of one game that fill a music track ----------
   Step 1 picks the game, track, format and length; step 2 shows the mix autofill.py chose
   (swap or remove a short, another mix, another part of the song), then it goes into the
   merge queue or straight to a merge. */
const AFKILL = {single: 'single', double: 'double', triple: 'triple', 'quad+': 'quad+'};
async function afOpen() {
  S.af = {step: 1, busy: false, error: '', seed: 1, section: 0, excl: [], res: null, map: null, mapFor: null, playing: null};
  openDialog(`<div class="dlg-body"><h2>Auto-fill from favorites</h2><div class="loading">${ic('loader', 'spin')}Counting your favorites…</div></div>`, 'af');
  const info = await API().autofill_info();
  if (!dlg.open) return;
  S.af.info = info;
  const games = info.games.map(g => g.game);
  const most = info.games.slice().sort((x, y) => y.fav - x.fav)[0];   // no remembered game: the one with the most favorites
  S.af.game = games.includes(lsGet('afGame', '')) ? lsGet('afGame', '') : (most ? most.game : '');
  S.af.music = info.tracks.some(t => t.path === S.merge.music) ? S.merge.music : (info.tracks.some(t => t.path === lsGet('afMusic', '')) ? lsGet('afMusic', '') : (info.tracks[0] || {}).path);
  S.af.fmt = S.merge.fmt === 'long' ? 'long' : 'short';
  S.af.length = lsGet('afLen', 60);
  S.af.grouping = lsGet('afGrouping', 'group');
  afRender();
  afLoadMap();
}
async function afLoadMap() {
  const tr = S.af && S.af.music; if (!tr || S.af.mapFor === tr) return;
  S.af.mapFor = tr; S.af.map = null; afStripUpdate();
  const r = await API().autofill_map(tr);
  if (!S.af || S.af.mapFor !== tr) return;
  S.af.map = r.ok ? r : {error: r.error || "Couldn't read the track"}; afStripUpdate();
}
// energy per bar of the track, drops marked; win = [start, end] seconds shown highlighted
function afStrip(m, win, track) {
  const mm = m && m.music_map;
  if (!mm) return `<div class="afstrip empty">${m && m.error ? esc(m.error) : `${ic('loader', 'spin')}Reading the song…`}</div>`;
  const L = mm.length || 1, E = mm.energy, lo = Math.min(...E), hi = Math.max(...E), W = 1000, H = 40;
  const bars = E.map((e, i) => { const x0 = mm.bars[i] / L * W, x1 = (mm.bars[i + 1] || L) / L * W, h = 4 + (e - lo) / ((hi - lo) || 1) * (H - 6);
    return `<rect x="${x0.toFixed(1)}" y="${(H - h).toFixed(1)}" width="${Math.max(1, x1 - x0 - 1.5).toFixed(1)}" height="${h.toFixed(1)}" rx="1"/>`; }).join('');
  const drag = win && S.af && S.af.res && S.af.res.format === 'short' && !S.af.busy;
  const w = win ? `<rect class="win${drag ? ' drag' : ''}" data-l="${L}" x="${(win[0] / L * W).toFixed(1)}" y="0" width="${((win[1] - win[0]) / L * W).toFixed(1)}" height="${H}" rx="3"/>` : '';
  const drops = mm.drops.map(d => `<path class="drop" d="M${(d / L * W).toFixed(1)} 0v${H}"/>`).join('');
  const au = S.af && S.af.au, here = au && track && au.track === track;
  const hx = here ? (au.el.currentTime / L * W).toFixed(1) : -10;
  return `<div class="afstrip"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Song energy${mm.drops.length ? `, drop at ${dur(mm.drops[0])}` : ''}. Click to listen from there."
      ${track ? `data-action="af-seek" data-track="${esc(track)}" data-len="${L}" title="Click to listen from here"` : ''}>${w}<g class="e">${bars}</g>${drops}<rect class="head" id="afHead" x="${hx}" y="0" width="3" height="${H}"/></svg>
    <div class="aflegend num"><span>0:00</span><span>${mm.drops.length ? `Drop${mm.drops.length > 1 ? 's' : ''} ${mm.drops.slice(0, 4).sort((x, y) => x - y).map(dur).join(', ')}` : 'No clear drop'}${m.bpm ? ` · ${m.bpm} BPM` : ''}</span><span>${dur(L)}</span></div></div>`;
}
function afStripUpdate() { const el = $('#afStrip'); if (el && S.af) el.innerHTML = afStrip(S.af.map, null, S.af.music); }
/* Listening in the auto-fill dialog: "Play section" plays the music window the video will use
   (and stops at its end); clicking the strip plays the track from that point. Its own Audio,
   stopped when the dialog closes. */
function afAudioStop() {
  const au = S.af && S.af.au; if (!au) return;
  au.el.pause(); clearInterval(au.timer); S.af.au = null; afAudioUi();
}
function afAudioPlay(track, from, end) {
  const a = S.af; if (!a) return;
  if (!a.au || a.au.track !== track) {
    afAudioStop();
    const el = new Audio(mediaUrl(track)); el.volume = S.musicVol ?? 0.5;
    el.addEventListener('play', afAudioUi); el.addEventListener('pause', afAudioUi);   // the label follows the real state
    a.au = {el, track, end: null, timer: 0};
  }
  const au = a.au;
  $('#audio').pause();                         // the music-page player, so two tracks don't overlap
  au.end = end; au.section = end != null;
  const go = () => { au.el.currentTime = from; au.el.play().catch(() => {}); };
  if (au.el.readyState >= 1) go(); else au.el.addEventListener('loadedmetadata', go, {once: true});
  // a timer, not animation frames: it keeps running (and stops the section on time) when the
  // window is minimised or in the background
  clearInterval(au.timer);
  const tick = () => {
    if (!S.af || S.af.au !== au || !dlg.open) { au.el.pause(); clearInterval(au.timer); if (S.af && S.af.au === au) S.af.au = null; return; }
    if ((au.end != null && au.el.currentTime >= au.end) || au.el.ended) { afAudioStop(); return; }
    const head = document.getElementById('afHead'), svg = head && head.closest('svg');
    if (head && svg && svg.dataset.track === au.track) head.setAttribute('x', (au.el.currentTime / +svg.dataset.len * 1000).toFixed(1));
    const tm = document.getElementById('afPlayTime'); if (tm) tm.textContent = dur(au.el.currentTime);
  };
  au.timer = setInterval(tick, 100);
  afAudioUi();
}
// listening controls for both steps: preview volume and Play / Stop
function afControls() {
  const v = Math.round((S.musicVol ?? 0.5) * 100), step2 = S.af && S.af.step === 2 && S.af.res;
  return `<label class="np-vol afvol" title="Preview volume (only for listening here, not the video)">${ic('music')}<input type="range" id="afVol" min="0" max="100" value="${v}" aria-label="Preview volume"><span class="num" id="afVolTxt">${v}%</span></label>
      <button class="btn sm afplay" id="afPlaySec" data-action="af-play-sec" title="${step2 ? 'Listen to the part of the song this video uses' : 'Listen to the song. Click the chart to play from any point.'}">${ic('play')}${step2 ? 'Play section' : 'Play'}</button>`;
}
function afAudioUi() {  // the Play section button's label
  const b = document.getElementById('afPlaySec'); if (!b) return;
  const on = S.af && S.af.au && !S.af.au.el.paused;
  b.innerHTML = on ? `${ic('pause')}Stop <span class="num" id="afPlayTime"></span>` : `${ic('play')}${S.af && S.af.step === 2 && S.af.res ? 'Play section' : 'Play'}`;
  b.setAttribute('aria-pressed', !!on);
  if (!on) { const h = document.getElementById('afHead'); if (h && !(S.af && S.af.au)) h.setAttribute('x', -10); }
}
function afRender() {
  const a = S.af; if (!a || !dlg.open) return;
  if (a.step === 2 && a.res) return afRender2();
  const info = a.info || {games: [], tracks: []};
  const busy = a.busy ? `<div class="loading">${ic('loader', 'spin')}Picking shorts and timing them to the beat…</div>` : '';
  let body;
  if (!info.games.length) body = `<div class="warnbox">${ic('warn')}<span>No favorites yet. Star the shorts you like on the Shorts page, then come back.</span></div>`;
  else if (!info.tracks.length) body = `<div class="warnbox">${ic('warn')}<span>No music with a credit line yet. Add a track on the Music page first.</span></div>`;
  else body = `<div class="afform">
    <div class="field"><label for="afGame">Game</label><select class="select" id="afGame">${info.games.map(g => `<option value="${esc(g.game)}" ${g.game === a.game ? 'selected' : ''}>${esc(g.game)} · ${g.fav} favorite${g.fav === 1 ? '' : 's'} (${dur(g.fav_len)}), ${a.fmt === 'long' ? g.unused_long : g.unused_short} unused in ${a.fmt === 'long' ? '16:9' : 'Shorts'} (${dur(a.fmt === 'long' ? g.unused_long_len : g.unused_short_len)})</option>`).join('')}</select></div>
    <div class="field"><label for="afMusic">Music</label><select class="select" id="afMusic">${info.tracks.map(t => `<option value="${esc(t.path)}" ${t.path === a.music ? 'selected' : ''}>${esc(trackLabel(t))} · ${dur(t.len)} · ${usedText(t, 'not used yet')}</option>`).join('')}</select></div>
    <div class="field"><span></span><div id="afStrip">${afStrip(a.mapFor === a.music ? a.map : null, null, a.music)}</div></div>
    <div class="field"><span></span><div class="afmusic afctl">${afControls()}</div></div>
    <div class="field"><label>Format</label><div class="seg" role="group"><button data-action="af-fmt" data-v="short" aria-pressed="${a.fmt === 'short'}">Short 9:16</button><button data-action="af-fmt" data-v="long" aria-pressed="${a.fmt === 'long'}">Long 16:9</button></div></div>
    ${a.fmt === 'short' ? `<div class="field"><label for="afLen">Length</label><span class="aflen"><input type="number" id="afLen" min="15" max="180" step="5" value="${a.length}"><span class="note">seconds. Starts at the drop, ends on a phrase.</span></span></div>`
      : `<div class="field"><label>Length</label><span class="note">The whole track</span></div>`}
    <div class="field"><label>Matches</label><div class="seg" role="group"><button data-action="af-group" data-v="group" aria-pressed="${a.grouping !== 'mix'}">Group by match</button><button data-action="af-group" data-v="mix" aria-pressed="${a.grouping === 'mix'}">Mix matches</button></div></div>
    <div class="field"><span></span><span class="note">${a.grouping === 'mix' ? 'The best shorts from any match, alternating big and smaller moments.'
      : a.fmt === 'short' ? 'All shorts from one match. Another mix tries the next match.' : 'As few matches as possible, each match played together in the order it happened.'}</span></div>
  </div>`;
  openDialog(`<div class="dlg-body"><h2>Auto-fill from favorites</h2><p>Picks favorite shorts of one game to fill the music, best scores and unused shorts first. Shorts (9:16) and 16:9 videos keep separate usage, so a short used in a 16:9 video still counts as new for a Short.</p>${body}
    ${a.error ? `<div class="report bad">${esc(a.error)}</div>` : ''}${busy}</div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Cancel</button><button class="btn primary" data-action="af-gen" ${!info.games.length || !info.tracks.length || a.busy ? 'disabled' : ''}>${ic('sparkle')}Generate</button></div>`, 'af');
  afAudioUi();
}
function afRender2() {
  const a = S.af, r = a.res;
  const mix = Object.entries(r.kill_mix || {}).sort((x, y) => ['single', 'double', 'triple', 'quad+'].indexOf(y[0]) - ['single', 'double', 'triple', 'quad+'].indexOf(x[0])).map(([k, n]) => `${n} ${AFKILL[k]}`).join(', ');
  const rows = r.clips.map((c, i) => { const cl = clipOfPath(c.path), title = cl ? cl.title : c.file.replace(/^\d+[a-z]*\s*-\s*|\.mp4$/g, '');
    return `<div class="afrow ${a.playing === i ? 'open' : ''}"><button class="afthumb" data-action="af-play" data-i="${i}" title="Play" aria-label="Play ${esc(title)}"><img src="${thumbUrl(c.path, 0.4, 240)}" alt=""><span class="pl">${ic(a.playing === i ? 'x' : 'play')}</span></button>
      <span class="t"><b title="${esc(title)}">${i + 1}. ${esc(title)}</b><span class="num">${c.role ? `<i class="role">${c.role === 'opener' ? 'Opener' : 'Finale'}</i>` : ''}${c.match_end ? `<i class="role mend" title="From the last round of its match">${c.match_end === 'victory' ? 'Match win' : 'Match end'}</i>` : ''}Score ${c.score} · ${c.length.toFixed(1)}s · ${c.kills} kill${c.kills === 1 ? '' : 's'}${c.reused ? ` · <i class="reused">Used in ${r.format === 'long' ? `${c.used} 16:9` : plural(c.used, 'Short')}</i>` : ''}</span></span>
      <button class="btn sm ghost" data-action="af-swap" data-i="${i}" ${a.busy ? 'disabled' : ''} title="Replace with another favorite that keeps the fit">${ic('retry')}Swap</button>
      <button class="iconbtn" data-action="af-drop" data-i="${i}" ${a.busy || r.clips.length <= 2 ? 'disabled' : ''} aria-label="Remove ${esc(title)}" title="Remove and refit">${ic('x')}</button>
      ${a.playing === i ? `<div class="afvid">${videoBox(c.path, title, true)}</div>` : ''}</div>`; }).join('');
  const t = trackOfPath(r.music) || (a.info.tracks.find(x => x.path === r.music));
  const win = [r.music_start, r.music_end];
  const qn = S.queue.length;
  openDialog(`<div class="dlg-body"><h2>Your mix</h2>
    ${!r.match && r.format === 'long' && (r.matches || []).length ? `<div class="afmatch">${ic('video')}<span>${r.grouping === 'mix' ? `Mixed from ${plural(r.matches.length, 'match', 'matches')}` : `In order, ${plural(r.matches.length, 'match', 'matches')}`}: ${r.matches.map(m => `<b>${esc(m.label)}</b> (${m.shorts})`).join(r.grouping === 'mix' ? ', ' : ' → ')}</span></div>` : ''}
    ${r.match ? `<div class="afmatch">${ic('video')}<span>All from one match: <b>${esc(r.match.label)}</b>${r.match.matches_fitting > 1 ? ` <span class="note">(match ${r.match.index} of ${r.match.matches_fitting} with enough favorites; Another mix tries the next one)</span>` : ''}</span></div>` : ''}
    <div class="afsum num"><b>${dur(r.planned)}</b> of ${dur(r.target)}<span>·</span>${plural(r.clips.length, 'short')}<span>·</span>${r.new} new${r.reused ? `, ${r.reused} reused` : ''}<span>·</span>avg score ${r.avg_score}${mix ? `<span>·</span>${mix}` : ''}</div>
    <div><div class="afmusic num">${ic('music')}<span id="afMusicTxt">${esc(t ? trackLabel(t) : base(r.music))}: plays ${dur(r.music_start)} to ${dur(r.music_end)}${r.custom ? ', your section' : r.drop != null ? `, drop on the opener's first kill` : ''}${afOpening(r)}</span>
      ${afControls()}</div>${afStrip({music_map: r.music_map, bpm: r.bpm}, win, r.music)}${r.format === 'short' && r.music_map ? '<p class="note afdraghint">Drag the highlighted part to use another section of the song. Click anywhere to listen from there.</p>' : ''}</div>
    <div class="aflist">${rows}</div>
    ${(r.notes || []).map(n => `<div class="warnbox">${ic('warn')}<span>${esc(n)}</span></div>`).join('')}
    ${qn ? `<div class="afnote">${ic('queue')}<span>Your merge queue has ${plural(qn, 'short')}. Adding this mix replaces them.</span></div>` : ''}
    ${a.error ? `<div class="report bad">${esc(a.error)}</div>` : ''}
    ${a.busy ? `<div class="loading">${ic('loader', 'spin')}Refitting…</div>` : ''}</div>
   <div class="dlg-foot af2"><button class="btn ghost" data-action="af-back">Back</button><button class="btn ghost" data-action="af-again" ${a.busy ? 'disabled' : ''}>${ic('refresh')}Another mix</button>
    ${r.format === 'short' && r.sections > 1 ? `<button class="btn ghost" data-action="af-section" ${a.busy ? 'disabled' : ''} title="Use another part of the song">${ic('music')}Another section</button>` : ''}
    <span class="grow"></span><button class="btn" data-action="af-add" ${a.busy ? 'disabled' : ''}>${ic('plus')}Add to merge queue</button><button class="btn primary" data-action="af-merge" ${a.busy ? 'disabled' : ''}>${ic('stack')}Merge now</button></div>`, 'af wide');
  afAudioUi();
}
// the opening auto-fill timed in (auto is resolved there exactly as the merge will)
function afOpening(r) {
  const end = r.outro ? `. Ending: ${OUTRO_NAME[r.outro] || r.outro}${r.outro_asked === 'auto' ? ' (auto)' : ''}` : '';
  if (!r.intro || r.intro === 'none') return end;
  const nm = INTRO_NAME[r.intro] || r.intro;
  if (r.intro === 'cold') return `. ${nm}: the music comes in at ${dur(r.music_in)}${end}`;
  if (r.intro === 'tease') return `. ${nm} from ${esc((r.teaser || '').replace(/^\d+[a-z]*\s*-\s*|\.mp4$/g, ''))}, music at ${dur(r.music_in)}${end}`;
  return `. ${nm}${end}`;
}
async function afGenerate(extra = {}) {
  const a = S.af; if (!a || a.busy) return;
  afAudioStop();
  a.busy = true; a.error = ''; a.playing = null; afRender();
  const r = await API().autofill({game: a.game, music: a.music, fmt: a.fmt, length: a.length, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto', seed: a.seed,
    section: a.section, anchor: a.anchor ?? null, exclude: a.excl, grouping: a.grouping, ...extra});
  if (S.af !== a) return;
  a.busy = false;
  if (!r.ok) { a.error = r.error || 'Auto-fill failed'; afRender(); return; }
  a.res = r; a.step = 2; a.section = r.section || 0;
  lsSet('afGame', a.game); lsSet('afMusic', a.music); lsSet('afLen', a.length);
  afRender();
}
// Swap: another favorite takes short i's place. Remove: short i goes, and whatever refills the
// time goes in before the finale. Either way the other shorts keep their order.
function afRefit(i, swap) {
  const a = S.af, clips = a.res.clips, gone = clips[i].path;
  if (!a.excl.includes(gone)) a.excl.push(gone);
  afGenerate({pin: clips.filter((_, k) => k !== i).map(c => c.path), slot: swap ? i : null});
}
async function afApply(mergeNow) {
  const r = S.af && S.af.res; if (!r) return;
  S.queue = r.clips.map(c => c.path); saveQueue();
  S.merge.music = r.music; S.merge.fmt = r.format;
  setMusicStart(r.format === 'short' && r.drop != null ? {start: r.music_start, track: r.music, drop: r.drop} : null);
  saveMergeOpts();
  closeDialog(); S.af = null;
  if (mergeNow) { await doMerge(); return; }
  S.page = 'shorts'; S.queueOpen = true; S.detail = null; render();
  toast(`Added ${plural(r.clips.length, 'short')} to the merge queue`, 'Preview the cuts or merge from the queue.');
}

/* ---------- Merged ---------- */
function trackOfPath(p) { return p ? D.tracks.find(t => t.path.toLowerCase() === String(p).toLowerCase()) : null; }
// average score of the shorts in a merged video: the short's current score (edits count),
// else the score saved in the merge's sidecar (short deleted since)
function mergedAvg(m) {
  const xs = m.clips.map((p, i) => { const c = clipOfPath(p); return c && c.score != null ? c.score : (m.scores || [])[i]; })
    .filter(x => x != null);
  return xs.length ? {avg: Math.round(xs.reduce((a, b) => a + b, 0) / xs.length), n: xs.length} : null;
}
// Vertical shorts made from a merged video (Make shorts) live in <merged>\\Shorts\\<video name>\\ and
// show beside their video; if that video is gone they show as ordinary cards.
function mergedTop() {
  const names = new Set(D.merged.filter(m => !m.parent).map(m => m.name.toLowerCase()));
  return D.merged.filter(m => !m.parent || !names.has(m.parent.toLowerCase()));
}
function vshortsOf(m) { const n = m.name.toLowerCase(); return D.merged.filter(x => x.parent && x.parent.toLowerCase() === n); }
function vshortJobs(m) {
  const dir = `\\shorts\\${m.name.toLowerCase()}\\`;
  return (D.jobs || []).filter(j => j.kind === 'merge' && ['queued', 'running'].includes(j.state) && String(j.path || '').toLowerCase().includes(dir));
}
function vshortLabel(x, m) { return x.name.startsWith(m.name + ' - ') ? x.name.slice(m.name.length + 3) : x.name; }
function vshortNum(x) { const k = /Short (\d+)$/.exec(x.name || x.title || ''); return k ? +k[1] : 0; }
// a placeholder card while a vertical Short is still in the job queue
function pendingCard(j, m) {
  const run = j.state === 'running';
  return `<article class="mcard short vchild pending"><div class="mthumb"><div class="thumb portrait ph">${ic('loader', run ? 'spin' : '')}<span>${run ? 'Rendering' : 'Waiting'}</span></div></div>
    <div class="info"><div class="mhead"><h3 title="${esc(j.title)}">${esc(j.title)}</h3></div>
     <dl class="facts num"><dt>Format</dt><dd>Short, 9:16</dd><dt>Status</dt><dd>${run ? esc(j.activity || 'Rendering') : 'In the job queue'}</dd></dl>
     <div class="mchips"><span class="chip vschip">${ic('phone')}Short from ${esc(m.name)}</span></div></div>
    <div class="mactions"><button class="btn sm ghost" data-action="toggle-jobs">${ic('activity')}Open Jobs</button></div></article>`;
}
function mergedCard(m, parent) {
  const t = trackOfPath(m.music), sc = mergedAvg(m);
  const nv = m.parent ? 0 : vshortsOf(m).length, nj = m.parent ? 0 : vshortJobs(m).length;
  return `<article class="mcard ${m.fmt} ${parent ? 'vchild' : ''}">
    <div class="mthumb"><div class="thumb ${m.fmt === 'short' ? 'portrait' : ''}" data-action="play-merged" data-id="${m.id}"><img loading="lazy" src="${m.thumb && !m.thumb.old && (m.fmt === 'long' || m.thumb.vertical) ? thumbFile(m.thumb.path, m.thumb.v) : thumbUrl(m.path, 0.3, m.fmt === 'short' ? 360 : 640)}" alt="">${sc ? `<span class="score num ${sc.avg >= 85 ? 'top' : ''}" title="Average score of ${plural(sc.n, 'short')}">${sc.avg}</span>` : ''}<span class="dur num">${dur(m.len)}</span></div></div>
    <div class="info"><div class="mhead"><h3 title="${esc(m.name)}">${esc(m.name)}</h3><button class="iconbtn" data-action="reveal" data-p="${esc(m.path)}" title="Show in folder" aria-label="Show in folder">${ic('folder')}</button></div>
     <dl class="facts num"><dt>Format</dt><dd>${m.fmt === 'short' ? 'Short, 9:16' : 'Long, 16:9'}, ${m.w}×${m.h}</dd><dt>Music</dt><dd title="${esc(m.music || '')}">${t ? esc(trackLabel(t)) : m.music ? esc(base(m.music)) : 'None'}</dd><dt>Made</dt><dd>${esc(when(m.ts))}</dd><dt>Size</dt><dd>${size(m.size)}</dd></dl>
     <div class="mchips">${m.clips.length ? `<div class="clipspop"><button class="chip clipsbtn" aria-haspopup="true">${ic('scissors')}Made from ${plural(m.clips.length, 'short')}</button>
       <div class="pop" role="tooltip"><div class="pop-in"><ol>${m.clips.map(p => { const c = clipOfPath(p);
         return `<li title="${esc(p)}"><span>${esc(c ? c.title : base(p).replace(/\.mp4$/i, ''))}</span>${c ? `<small>${esc(c.game)}${c.score != null ? `, score ${c.score}` : ''}</small>` : '<small>Deleted short</small>'}</li>`; }).join('')}</ol></div></div></div>` : ''}${(m.youtube || []).length ? (() => { const y = m.youtube[m.youtube.length - 1];
       return `<button class="tpill st-done btnlike" data-action="open-url" data-url="${esc(y.studio)}" title="Open in YouTube Studio">${ic('check')}On YouTube, ${esc(y.privacy_requested === 'scheduled' ? 'scheduled' : y.privacy)}${m.youtube.length > 1 ? ` (${m.youtube.length} uploads)` : ''}</button>`; })() : ''}${nv || nj ? `<span class="chip vschip">${ic('phone')}${[nv ? plural(nv, 'vertical short') : '', nj ? `${nj} on the way` : ''].filter(Boolean).join(', ')}</span>` : ''}${parent ? `<span class="chip vschip" title="Made with Make shorts from ${esc(parent.name)}">${ic('phone')}Short from ${esc(parent.name)}</span>` : ''}</div>
     </div><div class="mactions"><div class="mrow"><button class="btn sm" data-action="play-merged" data-id="${m.id}">${ic('play')}Play</button>${thumbBtn(m)}<button class="btn sm primary" data-action="upload-yt" data-id="${m.id}">${ic('play')}Upload to YouTube</button></div>
      ${m.fmt === 'long' && !m.parent && m.clips.length >= 2 ? `<button class="btn sm ghost" data-action="ms-open" data-id="${m.id}" title="Cut vertical 9:16 Shorts from this video's best moments">${ic('phone')}Make shorts</button>` : ''}
      ${m.clips.length ? `<button class="btn sm ghost" data-action="remerge" data-id="${m.id}">${ic('retry')}Merge again</button>` : ''}
      <button class="btn sm ghost danger" data-action="del-merged" data-id="${m.id}">${ic('trash')}Delete</button></div></article>`;
}
function pageMerged() {
  if (!D.loaded.merged) return loadingPage('Merged');
  const top = mergedTop();
  let h = `<div class="page"><div class="pagehead"><h1>Merged</h1><span class="sub num">${plural(top.length, 'video')} in ${esc(D.roots.merged)}, ${size(D.merged.reduce((a, m) => a + m.size, 0))}</span></div>
   <div class="toolbar"><button class="btn ghost" data-action="open-folder" data-k="merged">${ic('folder')}Open folder</button><button class="btn ghost" data-action="refresh">${ic('refresh')}Refresh</button></div>`;
  if (!top.length) h += `<div class="empty"><b>Nothing merged yet</b>Build a merge queue on the Shorts page, then choose Merge.</div>`;
  // each video, then right after it the vertical Shorts made from it (Make shorts), in order
  h += `<div class="mgrid">${top.map(m => m.parent ? mergedCard(m) : mergedCard(m)
    + vshortsOf(m).sort((a, b) => vshortNum(a) - vshortNum(b)).map(x => mergedCard(x, m)).join('')
    + vshortJobs(m).sort((a, b) => vshortNum(a) - vshortNum(b)).map(j => pendingCard(j, m)).join('')).join('')}</div></div>`;
  return h;
}

/* ---------- thumbnails ---------- */
const thumbFile = (p, v) => `${mediaUrl(p)}&v=${v || 0}`;
function thumbBtn(m) {
  return `<button class="btn sm" data-action="thumb-open" data-id="${m.id}" title="Pick a frame and style for the YouTube thumbnail">${ic('image')}${m.thumb && !m.thumb.old ? 'Thumbnail' : 'Make thumbnail'}</button>`;
}
/* Thumbnail dialog: 1 pick a frame (both styles are generated for it right away),
   2 pick a style, 3 edit the title, then Save. Only the saved thumbnail goes with the YouTube
   upload. */
async function thumbDialog(m) {
  openDialog(`<div class="dlg-body"><h2>Thumbnail</h2><div class="loading">${ic('loader', 'spin')}Grabbing frames at the kill moments…</div></div>
    <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'thumbdlg');
  S.thOpen = m.path;
  const r = await API().thumb_prepare(m.path);
  if (!dlg.open) return;
  if (!r.ok) { openDialog(`<div class="dlg-body"><h2>Thumbnail</h2><div class="report bad">${esc(r.error)}</div></div><div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'thumbdlg'); return; }
  const src = r.saved || {};
  const ns = new Set(r.candidates.map(c => c.n));
  S.th = {path: m.path, name: m.name, vert: m.fmt === 'short', cands: r.candidates, saved: r.saved, prev: {}, err: '', length: r.length || m.length || 0, at: '', atNote: '',
    pick: ns.has(src.pick) ? src.pick : r.candidates[0].n, layout: THSTYLES.some(x => x[0] === src.layout) ? src.layout : 'clean',
    title: src.title || r.default_title || ''};
  thRender(); thPreview(S.th.pick); loadIdeas('thTitle', m.path, m.fmt);
}
/* Recommended titles (titles.py, from the video's kills, multi-kills, maps, length; no Claude).
   Click one to put it in the title box; "More ideas" shows the next page of about 80 (no repeats
   until the list wraps; titles already used on other videos come last). */
const IDEAS = {};
function ideasBox(inputId) {
  return `<div class="ideas" id="ideas-${inputId}"><span class="ideas-h">${ic('sparkle')}Recommended titles</span><span class="ideas-list">${ic('loader', 'spin')}</span></div>`;
}
async function loadIdeas(inputId, path, fmt, more) {
  const st = IDEAS[inputId] = IDEAS[inputId] && IDEAS[inputId].path === path && more ? IDEAS[inputId] : {path, fmt, seed: 0};
  if (more) st.seed++;
  const r = await API().title_ideas(path, fmt, st.seed);
  const box = document.getElementById('ideas-' + inputId); if (!box || IDEAS[inputId] !== st) return;
  const um = inputId === 'yTitle' && D.merged.find(x => x.path === S.uploadPath);   // upload: show the title as it will be used
  box.querySelector('.ideas-list').innerHTML = (r.ideas || []).map(t => `<button class="idea" data-action="use-idea" data-for="${inputId}" title="Use this title">${esc(um ? ytTitle(t, um) : t)}</button>`).join('')
    + (r.ideas && r.ideas.length ? `<button class="linkbtn" data-action="more-ideas" data-for="${inputId}">More ideas</button>` : `<span class="note">${esc(r.error || 'No ideas for this video')}</span>`);
}
const thDirty = th => !th.saved || th.saved.pick !== th.pick || th.saved.layout !== th.layout || (th.saved.title || '') !== th.title;
function thStatus(th) {
  if (!th.saved) return `<span class="thst new">Not saved yet</span>`;
  return thDirty(th) ? `<span class="thst warn">Unsaved changes</span><span>Saved: frame ${th.saved.pick}, ${esc(thLabel(th.saved.layout))}</span>`
    : `<span class="thst ok">${ic('check')}Saved</span><span>Used for the YouTube upload</span>`;
}
const THSTYLES = [['clean', 'Clean'], ['mirror', 'Mirror (dual-wield)'], ['focus', 'Focus (zoom on target)'], ['neon', 'Neon glow'],
  ['cinematic', 'Cinematic'], ['glitch', 'Glitch'], ['speed', 'Speed lines'], ['trio', 'Trio (3 frames)']];
const thLabel = k => (THSTYLES.find(x => x[0] === k) || [k, k])[1];
function thStyles(th) {
  const pv = th.prev[th.pick];
  return THSTYLES.map(([k, label]) => `<button class="tlay" data-action="thumb-layout" data-v="${k}" aria-pressed="${th.layout === k}" ${pv ? '' : 'disabled'}>
    ${pv ? `<img src="${thumbFile(pv[k], pv.v)}" alt="">` : `<span class="tlay-wait">${th.err ? esc(th.err) : ic('loader', 'spin')}</span>`}<span>${label}</span></button>`).join('');
}
function thBig(th) {  // the chosen frame and style, large
  const pv = th.prev[th.pick];
  return pv ? `<img src="${thumbFile(pv[th.layout], pv.v)}" alt="">` : `<span class="tlay-wait">${th.err ? esc(th.err) : `${ic('loader', 'spin')}Generating frame ${th.pick} in every style…`}</span>`;
}
function thRender() {
  const th = S.th; if (!th || !dlg.open) return;
  openDialog(`<div class="dlg-body ${th.vert ? 'thv' : ''}"><h2>Thumbnail</h2>
    <p>Pick a frame, then a style. Save makes it the thumbnail that goes with the YouTube upload. ${th.vert ? '1080×1920 for a Short: a vertical slice of the full game frame' : '1280×720'}, no text.</p>
    <div class="thstatus" id="thStatus">${thStatus(th)}</div>
    <div class="thstep"><b>1</b>Frame <span class="note">Click a frame: every style below updates to it</span></div>
    <div class="tframes" id="thFrames">${thFrames(th)}</div>
    <div class="that"><label for="thAt">Or the frame at a time in the video</label>
      <button class="btn sm" data-action="thumb-at-nudge" data-d="-0.1" title="0.1 s earlier">−0.1s</button>
      <input type="text" id="thAt" class="num" placeholder="1:23.5" value="${esc(th.at || '')}" spellcheck="false" autocomplete="off">
      <button class="btn sm" data-action="thumb-at-nudge" data-d="0.1" title="0.1 s later">+0.1s</button>
      <button class="btn sm primary" data-action="thumb-at" id="thAtGo">${ic('image')}Use frame</button>
      <span class="note" id="thAtNote">${th.atNote ? esc(th.atNote) : (th.length ? `0:00 to ${fmtAt(th.length)}` : '')}</span></div>
    <div class="thstep"><b>2</b>Style <span class="note" id="thFrameNote">Frame ${th.pick}, ${esc(thLabel(th.layout))}</span></div>
    <div class="thpick"><div class="thleft"><div class="thbig" id="thBig">${thBig(th)}</div>
      <div class="form"><label><span class="thlabel"><span class="thstep inl"><b>3</b>YouTube title</span><span class="count-hint num" id="thCount">${th.title.length}/100</span></span><input type="text" id="thTitle" maxlength="100" value="${esc(th.title)}"><small class="note">The upload form starts with this title.</small></label></div>
      ${ideasBox('thTitle')}</div>
      <div class="tlays" id="thStyles">${thStyles(th)}</div></div>
  </div>
  <div class="dlg-foot thfoot"><span class="grow"></span>
    <button class="btn" data-action="dlg-close">Close</button><button class="btn primary" data-action="thumb-save" id="thSave" ${th.prev[th.pick] && thDirty(th) ? '' : 'disabled'}>${ic('check')}Save thumbnail</button></div>`, 'thumbdlg');
}
function thFrames(th) {  // the frame grid; frames picked by time are labelled with that time
  return th.cands.map(c => `<button class="tframe" data-action="thumb-pick" data-n="${c.n}" aria-pressed="${c.n === th.pick}" title="${c.at != null ? `At ${fmtAt(c.at)} of the video: ` : ''}${esc(c.title)}, ${c.time}s"><img loading="lazy" src="${mediaUrl(c.file)}" alt=""><span class="num">${c.at != null ? fmtAt(c.at) : c.n}</span></button>`).join('');
}
/* Times typed as 83, 83.5, 1:23, 1:23.5 or 1:02:03 -> seconds (NaN when it can't be read). */
function parseAt(s) {
  s = String(s || '').trim().replace(',', '.');
  if (!/^\d+(:\d{1,2})*(\.\d+)?$/.test(s)) return NaN;
  return s.split(':').reduce((a, p) => a * 60 + parseFloat(p), 0);
}
function fmtAt(t) {
  const m = Math.floor(t / 60), s = t - m * 60;
  const ss = (Math.round(s * 10) / 10).toFixed(Math.abs(s - Math.round(s)) < 0.05 ? 0 : 1);
  return `${m}:${s < 10 ? '0' : ''}${ss}`;
}
async function thFrameAt(t) {
  const th = S.th; if (!th) return;
  const note = $('#thAtNote'), go = $('#thAtGo');
  if (!(t >= 0)) { th.atNote = 'Type a time like 1:23 or 1:23.5'; if (note) note.textContent = th.atNote; return; }
  if (th.length && t > th.length) { th.atNote = `The video is ${fmtAt(th.length)} long`; if (note) note.textContent = th.atNote; return; }
  th.at = fmtAt(t); const inp = $('#thAt'); if (inp) inp.value = th.at;
  th.atNote = `Grabbing ${th.at}…`; if (note) note.textContent = th.atNote; if (go) go.disabled = true;
  const r = await API().thumb_frame_at(th.path, t);
  if (S.th !== th) return;
  if (go) go.disabled = false;
  if (!r.ok) { th.atNote = r.error || "Couldn't grab that frame"; if (note) note.textContent = th.atNote; return; }
  if (!th.cands.some(c => c.n === r.cand.n)) th.cands.push(r.cand);
  th.atNote = `${fmtAt(t)}: ${r.cand.title}`; if (note) note.textContent = th.atNote;
  th.pick = r.cand.n; const fr = $('#thFrames'); if (fr) fr.innerHTML = thFrames(th);
  thPreview(th.pick);
}
function thUpdate() {  // refresh the parts that change, without reloading the frame grid
  const th = S.th; if (!th || !dlg.open || !$('#thStyles')) return;
  $('#thStyles').innerHTML = thStyles(th); $('#thStatus').innerHTML = thStatus(th);
  $('#thFrameNote').textContent = `Frame ${th.pick}, ${thLabel(th.layout)}`; $('#thBig').innerHTML = thBig(th);
  document.querySelectorAll('.tframe').forEach(b => b.setAttribute('aria-pressed', +b.dataset.n === th.pick));
  const sv = $('#thSave'); if (sv) sv.disabled = !(th.prev[th.pick] && thDirty(th));
}
async function thPreview(n) {
  const th = S.th; if (!th || th.prev[n]) return thUpdate();
  th.err = ''; thUpdate();
  const r = await API().thumb_preview(th.path, n);
  if (S.th !== th) return;
  if (r.ok) th.prev[n] = {...r, v: Date.now()}; else if (th.pick === n) th.err = r.error || "Couldn't generate";
  thUpdate();
}
async function reopenThumb(path) { await loadMerged(); render(); const m = D.merged.find(x => x.path.toLowerCase() === String(path).toLowerCase()); if (m) thumbDialog(m); }

/* ---------- Music ---------- */
function creditCell(t) {
  if (t.credit_state === 'ready') return `<span class="tpill st-done">${ic('check')}Credit ready</span>`;
  if (t.credit_state === 'none') return `<span class="tpill st-new">No credit needed</span>`;
  return `<button class="tpill st-processing btnlike" data-action="credit" data-id="${t.id}">${ic('warn')}Add credit</button>`;
}
function usedText(t, none = 'Not used') {
  const u = t.used || {}, parts = [];
  if (u.long) parts.push(`${u.long} 16:9`);
  if (u.short) parts.push(`${u.short} Short${u.short === 1 ? '' : 's'}`);
  return parts.length ? 'Used in ' + parts.join(', ') : none;
}
function inLibrary(n) {
  const norm = s => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  return D.tracks.some(t => (t.source_url && t.source_url.toLowerCase().endsWith('/' + String(n.slug).toLowerCase())) || (norm(t.title) === norm(n.title) && norm(t.artist) === norm(n.artist)));
}
function pageMusic() {
  if (!D.loaded.music) return loadingPage('Music');
  const missing = D.tracks.filter(t => t.credit_state === 'missing').length;
  const tabs = [['library', 'Library'], ['ncs', 'Find on NCS'], ['other', 'Other sources']];
  const watching = D.watch.waiting.length || D.watch.ytal;
  let h = `<div class="page"><div class="pagehead"><h1>Music</h1><span class="sub num">${plural(D.tracks.length, 'track')} in ${esc(D.roots.music)}${missing ? `, ${missing} without a credit line` : ''}</span></div>
   <div class="toolbar"><div class="seg" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-action="music-tab" data-v="${k}" aria-pressed="${S.musicTab === k}">${l}</button>`).join('')}</div><span class="grow"></span>
   <span class="watch">${watching ? `<span class="live-dot"></span>Watching Downloads for ${D.watch.waiting.length ? plural(D.watch.waiting.length, 'NCS track') : 'Audio Library downloads'}` : (S.settings.watch_downloads ? 'Get track adds the download here automatically' : 'Adding from Downloads is off (Settings)')}</span></div>`;
  if (S.musicTab === 'library') {
    if (!D.tracks.length) h += `<div class="empty"><b>No music yet</b>Find tracks on NCS, or import files you already have.<br><br><button class="btn primary" data-action="music-tab" data-v="ncs">Find on NCS</button></div>`;
    else h += `<div class="tablewrap wide"><table><thead><tr><th style="width:36px"></th><th style="width:44px"></th><th>Track</th><th>Source</th><th class="r">Length</th><th>Credit</th><th class="r">Used in</th><th></th></tr></thead><tbody>
      ${D.tracks.map(t => { const sel = S.sel.music.has(t.id);
        return `<tr class="${sel ? 'selected' : ''}"><td><button class="boxchk" data-action="track-check" data-id="${t.id}" role="checkbox" aria-checked="${sel}" aria-label="Select">${ic('check')}</button></td>
        <td><button class="playbtn ${S.playing === t.path ? 'on' : ''}" data-action="play-local" data-id="${t.id}" aria-label="Play">${S.playing === t.path ? ic('pause') : ic('play')}</button></td>
        <td class="tt" style="max-width:340px"><b title="${esc(t.file)}">${esc(t.title || t.file)}</b><span>${esc(t.artist || 'Unknown artist')}</span></td><td>${esc(t.source)}</td><td class="r num">${dur(t.len)}</td><td>${creditCell(t)}</td>
        <td class="r num">${usedText(t).replace('Used in ', '')}</td><td class="rowacts"><div class="rowacts-in"><button class="btn sm ghost" data-action="credit" data-id="${t.id}">${ic('edit')}Edit</button><button class="iconbtn danger" data-action="del-track" data-id="${t.id}" aria-label="Delete ${esc(t.title || t.file)}" title="Delete (to the Recycle Bin)">${ic('trash')}</button></div></td></tr>`; }).join('')}</tbody></table></div>
      <p class="note" style="margin-top:10px">Tracks without a credit line can't be picked for a merge, so a video never goes up without its music credit.</p>`;
    h += `</div><div class="cmdbar ${S.sel.music.size ? '' : 'hide'}" role="toolbar"><span class="info"><strong>${S.sel.music.size} selected</strong></span><button class="btn danger" data-action="del-tracks">${ic('trash')}Delete${S.sel.music.size > 1 ? ` (${S.sel.music.size})` : ''}</button><button class="btn ghost" data-action="clear" data-kind="music">Clear</button></div>`;
    return h;
  }
  if (S.musicTab === 'ncs') {
    const items = S.ncsItems || [];
    const genres = ['all', ...new Set(items.map(n => n.genre).filter(Boolean))];
    const list = items.filter(n => S.genre === 'all' || n.genre === S.genre);
    const fy = S.ncsMode === 'foryou', P = S.ncsProfile, pm = S.ncsMode === 'playlists', PL = S.ncsPl;
    h += `<div class="banner">${ic('music')}<p>${pm ? `NCS's own playlists, such as Gaming Music and NCS Top 100. Open one to see and preview its tracks, each with how much it's like your library.` : fy ? `<b>Like my library</b> collects NCS's own "More like this" picks for every NCS track in your library (tracks you merged with count more), leaves out what you already have, and ranks the rest by how close their genre, mood, BPM and energy are to your library.` : 'Search NCS, or paste a track link such as ncs.io/cc_omg, and preview tracks here.'} <b>Get track</b> opens the track's page on ncs.io in your browser. Click Download there, and Studio moves the file into your library with the credit line filled in.</p></div>
     <div class="toolbar"><div class="seg" role="group" aria-label="Find music"><button data-action="ncs-mode" data-v="search" aria-pressed="${!fy && !pm}">Search</button><button data-action="ncs-mode" data-v="foryou" aria-pressed="${fy}">${ic('sparkle')}Like my library</button><button data-action="ncs-mode" data-v="playlists" aria-pressed="${pm}">${ic('queue')}Playlists</button></div>
      ${pm ? (PL ? `<button class="btn ghost" data-action="ncs-pl-back">${ic('chevron', 'flip')}All playlists</button><span class="note ncsprof"><b>${esc(PL.title)}</b> · ${PL.total > (S.ncsItems || []).length && S.ncsItems ? `${(S.ncsItems || []).length} of ${PL.total} tracks (ncs.io shows the first ${(S.ncsItems || []).length})` : plural(PL.total || 0, 'track')}</span><span class="grow"></span>${ncsSortSel()}` : `<span class="note">${S.ncsPls ? plural(S.ncsPls.length, 'playlist') : ''}</span><span class="grow"></span>`)
      : fy ? `<span class="note ncsprof">${P ? `From ${plural(P.tracks, 'track')}: ${esc(P.genres.join(', '))} · ${esc(P.moods.join(', '))}${P.bpm ? ` · ${P.bpm[0]}–${P.bpm[1]} BPM` : ''}` : ''}</span><span class="grow"></span><button class="btn" data-action="ncs-foryou" ${S.ncsLoading ? 'disabled' : ''}>${ic('refresh')}Refresh</button>`
      : `<label class="search">${ic('search')}<input id="ncsQ" type="text" placeholder="Search NCS, or paste an ncs.io link, then press Enter" value="${esc(S.ncsQ)}" aria-label="Search NCS"></label>
      <button class="btn" data-action="ncs-search">Search</button>
      ${ncsSortSel()}`}
      ${pm && !PL ? '' : `<select class="select" id="genreSel" aria-label="Genre">${genres.map(g => `<option value="${esc(g)}" ${S.genre === g ? 'selected' : ''}>${g === 'all' ? 'All genres' : esc(g)}</option>`).join('')}</select>`}</div>`;
    if (S.ncsLoading) h += `<div class="loading">${ic('loader', 'spin')}${pm ? (PL ? `Loading ${esc(PL.title)}…` : 'Loading NCS playlists…') : fy ? 'Finding tracks like your library…' : /ncs\.io\//i.test(S.ncsQ) ? 'Loading the track from ncs.io…' : 'Searching ncs.io…'}</div>`;
    else if (S.ncsError) h += `<div class="empty"><b>Search didn't work</b>${esc(S.ncsError)}</div>`;
    else if (pm && !PL) h += `<div class="ncs-grid">${(S.ncsPls || []).map(pl => `<button class="tcard plcard" data-action="ncs-pl-open" data-slug="${esc(pl.slug)}" title="${esc(pl.title)}"><div class="cover">${pl.cover ? `<img loading="lazy" src="${esc(pl.cover)}" alt="">` : ''}</div><div class="tt"><b>${esc(pl.title)}</b><span>${esc(pl.followers || '')}</span></div></button>`).join('')}</div>`;
    else if (!list.length) h += fy ? `<div class="empty"><b>No suggestions yet</b>Get a few NCS tracks first. Suggestions come from the NCS tracks in your library.</div>` : `<div class="empty"><b>No tracks match</b>Try another name or genre.</div>`;
    else h += `<div class="ncs-grid">${list.map(n => { const have = inLibrary(n), wait = D.watch.waiting.includes(n.slug), playing = S.playing === 'ncs:' + n.slug;
      const facts = [n.genre, n.mood, n.bpm ? `${n.bpm} BPM` : ''].filter(Boolean).map(esc).join(' · ');
      return `<div class="tcard"><div class="cover">${n.cover ? `<img loading="lazy" src="${esc(n.cover)}" alt="">` : ''}
         ${facts || n.len ? `<div class="cover-info">${facts ? `<span>${facts}</span>` : ''}${n.len ? `<span class="num">${esc(n.len)}</span>` : ''}</div>` : ''}
         <button class="playbtn ${playing ? 'on' : ''}" data-action="play-ncs" data-slug="${esc(n.slug)}" aria-label="Preview ${esc(n.title)}">${playing ? ic('pause') : ic('play')}</button></div>
       <div class="tt" title="${esc([n.title, n.artist, facts.replace(/&middot;|·/g, '·'), n.len].filter(Boolean).join('\n'))}"><b>${esc(n.title)}</b><span>${esc(n.artist)}</span></div>
       ${n.match != null ? `<div class="matchrow"><span class="match ${n.match >= 80 ? 'hi' : n.match >= 60 ? 'mid' : ''}" title="${n.match_parts ? `Genre ${Math.round(n.match_parts.genre * 100)}%, mood ${Math.round(n.match_parts.mood * 100)}%, BPM ${Math.round(n.match_parts.bpm * 100)}%, energy ${Math.round(n.match_parts.energy * 100)}%` : ''}">${n.match}% match</span>${n.why ? `<span class="why" title="${esc(n.why)}">${esc(n.why)}</span>` : ''}</div>` : ''}
       ${have ? `<div class="inlib">${ic('check')}In your library</div>`
         : wait ? `<div class="waitrow"><span>${ic('loader', 'spin')}Waiting for the download</span><button class="linkbtn" data-action="ncs-cancel" data-slug="${esc(n.slug)}">Stop waiting</button></div>`
         : `<button class="btn" data-action="get-ncs" data-slug="${esc(n.slug)}">Get track</button>`}</div>`; }).join('')}</div>`;
    return h + `</div>`;
  }
  const L = S.lookup;
  h += `<div class="srcgrid">
   <div class="srccard"><h3>${ic('play')}YouTube Audio Library</h3><p>YouTube's own free music. Tracks downloaded from it don't get Content ID claims. Some ask for a credit line, which the library shows next to the track.</p>
    <div><button class="btn" data-action="open-ytal">Open Audio Library</button></div><p class="note">Opens YouTube Studio in your browser. For the next 30 minutes, music you download is added here. Then fill in its credit, or mark it as not needing one.</p></div>
   <div class="srccard"><h3>${ic('link')}Check a link</h3><p>Paste a video from a music channel, such as a repost channel, to see who the original artist is and where to get the track legally.</p>
    <div class="row"><input type="text" id="linkIn" placeholder="https://youtube.com/watch?v=… or https://ncs.io/…" value="${esc(S.link)}" aria-label="Video link"><button class="btn" data-action="lookup" ${S.lookupBusy ? 'disabled' : ''}>${S.lookupBusy ? ic('loader', 'spin') : ''}Check</button></div>
    ${L ? (L.ok ? `<div class="lookup"><span><b>${esc(L.title)}</b><br><span class="note">Channel: ${esc(L.channel || 'unknown')}</span></span>
      ${L.found ? `<span>The description credits <b>${esc(L.found.artist)} - ${esc(L.found.track)}</b>${L.found.label ? ` [${esc(L.found.label)}]` : ''}.</span>` : '<span>No original artist is named in the description.</span>'}
      ${L.is_ncs ? `<span>This is an NCS track. Get it from NCS so you have the real file and its credit.</span><div><button class="btn sm primary" data-action="goto-ncs" data-q="${esc(L.ncs_url || (L.found ? L.found.track : (L.ncs_slug || '')))}">Find it on NCS</button></div>`
        : `<span>This doesn't look like an NCS track. Only use it if the original artist's own license allows it, and keep their credit text.</span>`}</div>`
      : `<div class="lookup"><span class="badline">${ic('warn')}${esc(L.error)}</span></div>`) : ''}
    <p class="note">Studio doesn't pull audio out of YouTube videos. YouTube's terms don't allow it, and a repost's copy doesn't come with a license you can point to.</p></div>
   <div class="srccard"><h3>${ic('folder')}Import files</h3><p>Already have the file? Add MP3, M4A, WAV or FLAC files. They're copied into the library, then you fill in the credit line.</p>
    <div><button class="btn" data-action="import">Choose files</button></div></div>
  </div>`;
  return h + `</div>`;
}

/* ---------- Settings ---------- */
function pageSettings() {
  const st = S.settings, c = D.claude;
  const row = (t, s, ctl) => `<div class="srow"><div><b>${t}</b><span>${s}</span></div><div class="ctl">${ctl}</div></div>`;
  const setup = S.setup ? `<div class="setupcard"><h2>Get started</h2><p>Content Studio checked this PC. Fix anything marked below, then press Done.</p>
     ${(D.setupItems || []).map(x => `<div class="setuprow">${x.ok ? `<span class="okline">${ic('check')}</span>` : `<span class="${x.optional ? 'note' : 'badline'}">${ic(x.optional ? 'activity' : 'warn')}</span>`}<div><b>${esc(x.title)}</b><span>${esc(x.detail)}</span></div></div>`).join('') || '<div class="note">Checking…</div>'}
     <div class="setupfoot"><button class="btn" data-action="setup-recheck">${ic('refresh')}Check again</button><button class="btn primary" data-action="setup-done">Done</button></div></div>` : '';
  return `<div class="page"><div class="pagehead"><h1>Settings</h1></div><div class="settings">${setup}
   <div class="shead">AI</div>
   ${(() => { const a = D.ai; if (!a) return row('Highlight runs', 'Loading…', '');
     if (!a.claude_found) return row('Claude Code', 'Highlight runs need the Claude Code app. Install it, then restart Content Studio.', `<span class="badline">${ic('warn')}Not installed</span>`);
     const seg = `<div class="seg" role="group" aria-label="Pay for highlight runs with">${[['key', 'API key'], ['signin', 'Claude sign-in']].map(([v, l]) => `<button data-action="ai-mode" data-v="${v}" aria-pressed="${a.mode === v}">${l}</button>`).join('')}</div>`;
     let h = row('Pay for highlight runs with', a.mode === 'key'
       ? 'Your own Anthropic API key. You pay Anthropic per run (usually about THB 8–20 per recording). Clearly allowed for apps like this one.'
       : 'Your own Claude subscription, through Claude Code. Runs count toward your plan’s 5-hour and weekly limits.', seg);
     h += row('API key', a.key.set ? `Saved in Windows Credential Manager (${esc(a.key.hint)}). Create or revoke keys at console.anthropic.com.` : 'Not set. Create one at console.anthropic.com → API keys, then paste it here. It is kept in Windows Credential Manager, never in a file.',
       `<input type="password" class="setin" id="aiKey" placeholder="${a.key.set ? 'Paste a new key to replace' : 'sk-ant-…'}" autocomplete="off" aria-label="Anthropic API key"><button class="btn sm primary" data-action="ai-key-save">Save</button>${a.key.set ? `<button class="btn sm" data-action="ai-key-test">Test</button><button class="btn sm ghost" data-action="ai-key-clear">Remove</button>` : ''}`);
     const accRow = acc => { const s = (D.aiAuth || {})[acc.id];
       const state = !s ? '<span class="note">Checking…</span>' : s.logged_in ? `<span class="okline">${ic('check')}${esc(s.email || 'Signed in')}${s.plan ? ` · ${esc(s.plan)}` : ''}</span>` : `<span class="badline">${ic('warn')}Not signed in</span>`;
       const use = `<button class="btn sm ${a.account === acc.id ? 'primary' : ''}" data-action="ai-account" data-id="${esc(acc.id)}" aria-pressed="${a.account === acc.id}">${a.account === acc.id ? 'In use' : 'Use'}</button>`;
       return row(esc(acc.name), acc.id === 'default' ? 'The account you signed in to in Claude Code.' : 'An extra Claude account, kept separately by Content Studio.',
         `${state}${use}<button class="btn sm" data-action="ai-login" data-id="${esc(acc.id)}">${s && s.logged_in ? 'Sign in again' : 'Sign in'}</button>${acc.id !== 'default' ? `<button class="btn sm ghost" data-action="ai-acc-remove" data-id="${esc(acc.id)}">Remove</button>` : ''}`); };
     if (a.mode === 'signin') {
       h += a.accounts.map(accRow).join('');
       h += row('Add a Claude account', 'For a second subscription, such as a work account. You choose which one runs; the app never switches accounts by itself to get around limits.',
         `<input type="text" class="setin" id="aiAccName" placeholder="Name, e.g. Work" aria-label="Account name"><button class="btn sm" data-action="ai-acc-add">Add and sign in</button>`);
       h += row('Use the API key when the sign-in can’t', 'If your plan’s limit is too close for a recording, or the sign-in has expired, run it with your API key instead.',
         `<button class="switch" data-action="ai-fallback" role="switch" aria-checked="${!!a.fallback}" aria-label="Use the API key as a fallback" ${a.key.set ? '' : 'disabled title="Save an API key first"'}></button>`);
     }
     if (a.mode === 'key' || a.fallback) {
       h += row('Monthly AI budget', 'Highlight runs stop starting once this month’s spend on the API key would pass it (10 % is kept free). 0 = no budget.',
         `<span class="inl">THB <input type="number" min="0" step="100" class="setin num" id="gBudget" style="width:110px" value="${+(st.guard_budget_thb || 0)}" aria-label="Monthly budget in THB"></span>`);
       h += row('Credit left on Anthropic', 'Optional. Type what the Anthropic Console shows under Billing (in USD); the app lowers it after each run. Normal API keys can’t read it themselves.',
         `<span class="inl">USD <input type="number" min="0" step="1" class="setin num" id="gCredit" style="width:110px" value="${st.guard_credit_usd ?? ''}" placeholder="not set" aria-label="Credit left in USD"></span>`);
     }
     if (a.mode === 'signin')
       h += row('Check usage before a run', 'Before starting, the app reads your current 5-hour and weekly use with one tiny reply (uses a sliver of usage). Off: it uses the last reading it saw.',
         `<button class="switch" data-action="g-refresh" role="switch" aria-checked="${st.guard_refresh !== false}" aria-label="Check usage before a run"></button>`);
     return h; })()}
   ${row('Model for scripted games', 'Games whose playbook says Scripted: yes (Valorant, Counter-Strike 2) are mostly scripts, so a lighter model is enough. Other games use your default model.',
     `<select class="select" id="setModel"><option value="sonnet" ${st.valorant_model === 'sonnet' ? 'selected' : ''}>Sonnet</option><option value="default" ${st.valorant_model === 'default' ? 'selected' : ''}>Same as other games</option></select>`)}
   ${row('Highlight runs at the same time', 'Each recording gets its own agent. Running two at once is faster but heavier on the PC.',
     `<select class="select" id="setJobs">${[1, 2].map(n => `<option ${+st.jobs_at_once === n ? 'selected' : ''}>${n}</option>`).join('')}</select>`)}
   ${row('Game playbooks', 'The rules the highlight maker follows for each game, in plain view. To change one, ask Claude in the terminal.',
     `<button class="btn sm" data-action="playbooks">${ic('book')}View playbooks</button>`)}
   <div class="shead">Recording</div>
   ${(() => { const ri = D.recInfo || {}, det = ri.detected || {}, label = ri.label || 'Recorder';
     const gpuNote = det.gpus && det.gpus.length ? ` This PC: ${esc(det.gpus.join(', '))}.` : '';
     const pick = `<div class="seg" role="group" aria-label="Recorder">${[['amd', 'AMD Adrenalin'], ['nvidia', 'NVIDIA App']].map(([v, l]) => `<button data-action="rec-recorder" data-v="${v}" aria-pressed="${ri.recorder === v}">${l}${det.suggested === v ? ' ✓' : ''}</button>`).join('')}</div>`;
     return row('Recorder', `The Record button presses your recorder's own hotkey. ✓ = found on this PC.${gpuNote}`, pick)
     + row(esc(label), ri.running === false ? `${esc(ri.app || label)} isn't running, so the Record button can't start a recording.`
         : `Ready to record.${ri.output ? ` It saves to ${esc(ri.output)}.` : ''}`,
       ri.running === false ? `<span class="badline">${ic('warn')}Not running</span>`
         : ri.output_ok === false ? `<span class="badline">${ic('warn')}Saves outside ${esc(ri.recordings)}</span><button class="btn sm" data-action="rec-use-output" title="Make ${esc(ri.output || '')} the recordings folder">Use its folder</button>`
         : `<span class="okline">${ic('check')}Ready</span>`)
     + row('Record hotkey', `${esc(ri.hotkey_help || '')} Click the box and press the keys.`,
       `<input type="text" class="hkin" id="recKey" readonly value="${esc(st.rec_hotkey || ri.hotkey || '')}" aria-label="Record hotkey">`); })()}
   <div class="shead">YouTube</div>
   ${row('Title format', 'Added to the title when you upload. {title} is the title, {game} the game. Titles that already name the game after a | are left as they are.',
     `<input type="text" class="setin" id="setYtTitle" value="${esc(st.yt_title_fmt || '{title} | {game}')}" aria-label="Title format">`)}
   ${row('Description first line', 'The first line of the description. {game} is the game.',
     `<input type="text" class="setin" id="setYtHead" value="${esc(st.yt_desc_head || '{game} Highlights')}" aria-label="Description first line">`)}
   ${row('Short game names', 'Used for {game}. One per line, like Counter-Strike 2 = CS2.',
     `<textarea class="setin" id="setGameNames" rows="2" aria-label="Short game names">${esc(Object.entries(st.game_names || {}).map(([k, v]) => `${k} = ${v}`).join('\n'))}</textarea>`)}
   ${(() => { const y = D.yt || {};
     if (!y.client) return row('YouTube uploads', "YouTube upload isn't available in this copy of Content Studio.", '');
     const own = y.own_client ? ' Using your own Google Cloud client file.' : '';
     const ownBtn = y.own_client && y.app_client ? `<button class="btn sm ghost" data-action="yt-app-client" title="Forget your own client file and use the app's sign-in">Use the app's sign-in</button>` : '';
     if (!y.signed_in) return row('YouTube uploads', (y.error ? esc(y.error) : 'Sign in with the Google account that owns your channel. The app can then upload merged videos when you press Upload; it starts them as Private.') + own,
       `${ownBtn}<button class="btn sm primary" data-action="yt-signin">Sign in with Google</button>`);
     return row('YouTube uploads', `Signed in as <b>${esc(y.channel.title)}</b>. Uploads default to Private. Google may ask you to sign in again about once a week; the app opens it for you.${own}`, `<span class="okline">${ic('check')}Connected</span>${ownBtn}<button class="btn sm ghost" data-action="yt-signout">Sign out</button>`);
   })()}
   <div class="shead">Folders</div>
   ${(() => { const moved = k => st[k] && D.roots[k.replace('_root', '')] && st[k].toLowerCase() !== D.roots[k.replace('_root', '')].toLowerCase();
     return row('Recordings', esc(st.recordings_root || D.roots.recordings) + (moved('recordings_root') ? ' <span class="note">Restart the app to use it.</span>' : '. Where your recorder saves videos.'), `<button class="btn sm" data-action="open-folder" data-k="recordings">Open</button><button class="btn sm" data-action="pick-folder" data-k="recordings_root">Change</button>`)
       + row('Shorts', esc(st.highlights_root || D.roots.highlights) + (moved('highlights_root') ? ' <span class="note">Restart the app to use it.</span>' : ''), `<button class="btn sm" data-action="open-folder" data-k="highlights">Open</button><button class="btn sm" data-action="pick-folder" data-k="highlights_root">Change</button>`); })()}
   ${row('Merged videos', esc(st.merged_root), `<button class="btn sm" data-action="open-folder" data-k="merged">Open</button><button class="btn sm" data-action="pick-folder" data-k="merged_root">Change</button>`)}
   ${row('Music library', esc(st.music_root), `<button class="btn sm" data-action="open-folder" data-k="music">Open</button><button class="btn sm" data-action="pick-folder" data-k="music_root">Change</button>`)}
   ${row('Add music from Downloads', 'After you choose Get track or Open Audio Library, music that lands in your Downloads folder is moved into the library. Other downloads are left alone.',
     `<button class="switch" data-action="set-watch" role="switch" aria-checked="${!!st.watch_downloads}" aria-label="Add music from Downloads"></button>`)}
   <div class="shead">Appearance</div>
   ${row('Theme', 'System follows your Windows setting.', `<div class="seg" role="group">${['system', 'light', 'dark'].map(t => `<button data-action="theme" data-v="${t}" aria-pressed="${(st.theme || 'system') === t}">${t[0].toUpperCase() + t.slice(1)}</button>`).join('')}</div>`)}
   <div class="shead">Troubleshooting</div>
   ${row('Job logs', 'Full output of every highlight run and merge.', `<button class="btn sm" data-action="open-folder" data-k="logs">Open logs</button>`)}
   ${row('Work folder', esc(st.work_root || D.roots.work) + '. Temporary files while a highlight run works; safe to empty when no job runs.', `<button class="btn sm" data-action="pick-folder" data-k="work_root">Change</button>`)}
  </div></div>`;
}

/* ---------- flyouts ---------- */
function renderFlyout() { renderJobs(); renderDetail(); }
/* Jobs: a popup over the page */
function renderJobs() {
  const host = $('#flyout');
  if (!S.jobsOpen) { host.innerHTML = ''; return; }
  {
    const act = D.jobs.filter(j => j.state === 'queued' || j.state === 'running'), done = D.jobs.filter(j => !(j.state === 'queued' || j.state === 'running'));
    // finished jobs a day at a time: today first, "More logs" adds the previous day that has jobs
    const dayKey = j => { const d = new Date(((j.ended || j.started) || 0) * 1000); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
    const today = dayKey({ended: Date.now() / 1000}), yest = dayKey({ended: Date.now() / 1000 - 86400});
    const dayName = k => k === today ? 'Today' : k === yest ? 'Yesterday' : new Date(k + 'T12:00').toLocaleDateString(undefined, {weekday: 'short', day: 'numeric', month: 'short'});
    const byDay = new Map();
    for (const j of done) { const k = dayKey(j); if (!byDay.has(k)) byDay.set(k, []); byDay.get(k).push(j); }
    const earlier = [...byDay.keys()].filter(k => k !== today).sort().reverse();
    const shownDays = [today, ...earlier.slice(0, S.jobDays || 0)], next = earlier[S.jobDays || 0];
    const daySection = (k, i) => { const list = byDay.get(k) || [];
      return `<div class="sectionlabel"><span>${i === 0 ? 'Finished today' : dayName(k)}${list.length ? ` <span class="note num">${list.length}</span>` : ''}</span>${i === 0 && done.length ? `<button class="linkbtn" data-action="clear-jobs" title="Removes every finished job, from all days">Clear all</button>` : ''}</div>
        ${list.length ? list.map(jobCard).join('') : i === 0 ? '<div class="qempty">Nothing finished today yet.</div>' : ''}`; };
    const body = `${act.length ? `<div class="sectionlabel">Running</div>${act.map(jobCard).join('')}` : `<div class="qempty">Nothing running. Select recordings on Footage and choose Make highlights.</div>`}
     ${done.length ? shownDays.map(daySection).join('') : ''}
     ${next ? `<button class="btn sm ghost morelogs" data-action="more-logs">More logs: ${esc(dayName(next))} (${byDay.get(next).length})</button>` : ''}`;
    // Only rebuild what changed: the elapsed clocks tick in place, so spinners, scroll and
    // the slide-in animation aren't restarted every second.
    const sig = body.replace(/data-el="[^"]*">[^<]*</g, '').replace(/data-upbar="[^"]*" style="[^"]*"/g, '').replace(/data-upact="[^"]*">[^<]*</g, '');
    const fly = host.querySelector('.flyout.jobs');
    if (!fly) {
      host.innerHTML = `<div class="flyout jobs" role="dialog" aria-label="Jobs"><div class="flyhead"><h2>Jobs</h2><button class="iconbtn" data-action="toggle-jobs" aria-label="Close">${ic('x')}</button></div><div class="flybody">${body}</div></div>`;
    } else if (fly.dataset.sig !== sig) {
      const fb = fly.querySelector('.flybody'), keep = fb.scrollTop;
      const reports = [...fb.querySelectorAll('.report')].map(r => r.scrollTop);
      fb.innerHTML = body; fb.scrollTop = keep;
      fb.querySelectorAll('.report').forEach((r, i) => { r.scrollTop = reports[i] || 0; });
    } else {
      for (const j of D.jobs) {
        fly.querySelectorAll(`[data-el="${j.id}"]`).forEach(e => { e.textContent = dur(j.elapsed); });
        if (j.kind === 'upload') {
          fly.querySelectorAll(`[data-upbar="${j.id}"]`).forEach(e => { e.style.width = Math.round((j.progress || 0) * 100) + '%'; });
          fly.querySelectorAll(`[data-upact="${j.id}"]`).forEach(e => { e.textContent = j.activity || 'Uploading'; });
        }
      }
    }
    host.querySelector('.flyout.jobs').dataset.sig = sig;
  }
}
/* Details (a recording or a short): a docked side panel next to the page, like the merge queue */
function renderDetail() {
  const host = $('#detail');
  host.style.width = (S.detailW || DDEF) + 'px';
  if (S.detailRec) {
    const r = recById.get(S.detailRec);
    if (r) { host.hidden = false; return recPanel(host, r); }
    S.detailRec = null;
  }
  const c = S.detail && clipById.get(S.detail);
  if (!c) { S.detail = null; host.hidden = true; host.innerHTML = ''; return; }
  host.hidden = false;
  const s = setOfClip.get(c.id), q = S.queue.some(p => p.toLowerCase() === c.path.toLowerCase());
  const yt = (label, val, k) => val ? `<div class="yt-row"><div><small>${label}</small><p>${esc(val)}</p></div><button class="iconbtn" data-action="copy" data-k="${k}" aria-label="Copy ${label}">${ic('copy')}</button></div>` : '';
  const parts = scoreParts(c);
  const html = `<div class="flyout" role="dialog" aria-label="${esc(c.title)}"><div class="flyhead"><h2 title="${esc(c.title)}">${esc(c.title)}</h2><button class="iconbtn" data-action="close-detail" aria-label="Close">${ic('x')}</button></div>
   <div class="flybody">${videoBox(c.path, c.title)}
   <div class="cmeta num" style="padding:0"><span>${dur(c.len)}</span>${c.n != null ? `<span>#${String(c.n).padStart(2, '0')}${c.sub || ''}</span>` : ''}<span>${esc(c.game)}</span>${c.used ? `<span>${usedLabel(c)}</span>` : ''}</div>
   <div class="scorebox"><div class="scorehead"><span>Score</span><b class="num">${c.score ?? '-'}</b>${c.score_edited ? `<span class="note">set by you${c.score_auto != null ? `, was ${c.score_auto}` : ''}</span><button class="linkbtn" data-action="score-reset" data-id="${c.id}">Reset</button>` : `<span class="note">${c.parts && typeof c.parts === 'object' ? 'Adjust with − and +' : 'No breakdown yet: the parts are estimated from the total'}</span>`}</div>
    <div class="meters">${[['hook', 'Hook', 'Something happens in the first 2 seconds'], ['action', 'Action', 'How intense the play is'], ['payoff', 'Payoff', 'A clear ending: kill, clutch, round win']].map(([k, l, tip]) => `<div class="meter" title="${tip}"><div class="mtop">${l}<span class="num">${parts[k]}/10</span><span class="stepper"><button class="iconbtn" data-action="score-step" data-id="${c.id}" data-k="${k}" data-d="-1" ${parts[k] <= 0 ? 'disabled' : ''} aria-label="Lower ${l}">−</button><button class="iconbtn" data-action="score-step" data-id="${c.id}" data-k="${k}" data-d="1" ${parts[k] >= 10 ? 'disabled' : ''} aria-label="Raise ${l}">+</button></span></div><div class="bar"><i style="width:${parts[k] * 10}%"></i></div></div>`).join('')}</div></div>
   ${c.title || c.desc || c.tags ? `<div class="sectionlabel">For YouTube</div><div class="yt">${yt('Title', c.title, 'title')}${yt('Description', c.desc, 'desc')}${yt('Hashtags', c.tags, 'tags')}${yt('Hook idea', c.hook, 'hook')}</div>` : ''}
   ${c.story ? `<div class="sectionlabel">What happens</div><p style="margin:0;font-size:13px;color:var(--fg2)">${esc(c.story)}</p>` : ''}
   <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn ${q ? '' : 'primary'}" data-action="${q ? 'q-remove' : 'add-one'}" data-p="${esc(c.path)}">${q ? ic('x') + 'Remove from queue' : ic('plus') + 'Add to merge queue'}</button>
    <button class="btn ${c.fav ? 'favon' : 'ghost'}" data-action="fav" data-id="${c.id}" aria-pressed="${!!c.fav}">${ic('star')}${c.fav ? 'Favorite' : 'Add to favorites'}</button>
    ${c.kills >= 2 ? `<button class="btn ghost" data-action="split-open" data-id="${c.id}" title="Make a smaller short of each kill in this one (this short stays)">${ic('scissors')}Split by kill</button>` : ''}
    <button class="btn ghost" data-action="reveal" data-p="${esc(c.path)}">${ic('folder')}Show in folder</button><button class="btn ghost danger" data-action="del-one" data-id="${c.id}">${ic('trash')}Delete</button></div>
   <p class="note" style="margin:0">${esc(s ? s.label : '')}</p></div></div>`;
  // unchanged panel: leave it alone so a playing video keeps playing
  const cur = host.querySelector('.flyout');
  if (cur && cur.dataset.sig === html) return;
  // same short, other details changed (favorite, score, queue): carry the player over so playback isn't reset
  const oldWrap = cur && cur.querySelector('.vwrap'), oldVid = oldWrap && oldWrap.querySelector('video');
  host.innerHTML = RESIZER + html;
  host.querySelector('.flyout').dataset.sig = html;
  const newWrap = host.querySelector('.vwrap'), newVid = newWrap && newWrap.querySelector('video');
  if (oldVid && newVid && oldVid.getAttribute('src') === newVid.getAttribute('src')) newWrap.replaceWith(oldWrap);
}
// hook / action / payoff of a short; older runs only have a total, so start each part from it
function scoreParts(c) {
  const p = c.parts && typeof c.parts === 'object' ? c.parts : null, d = c.score != null ? Math.round(c.score / 10) : 5;
  return {hook: p && p.hook != null ? +p.hook : d, action: p && p.action != null ? +p.action : d, payoff: p && p.payoff != null ? +p.payoff : d};
}
async function saveScore(c, parts) {
  const r = await API().set_score(c.path, parts);
  if (!r.ok) { toast("Couldn't change the score", r.error); return; }
  c.score = r.score; c.parts = r.parts; c.score_edited = r.edited; c.score_auto = r.score_auto;
  render();
}
function recPanel(host, r) {
  const st = effStatus(r), j = jobFor(r.path);
  const set = r.clips_dir ? D.sets.find(s => s.path.toLowerCase() === String(r.clips_dir).toLowerCase()) : null;
  const label = st === 'done' && r.clips != null ? plural(r.clips, 'short') : (STATUS[st] || st);
  const audio = r.audio === 2 ? '2 tracks (game and mic)' : r.audio === 1 ? '1 track' : r.audio ? `${r.audio} tracks` : 'None';
  const row = (k, v) => v ? `<dt>${k}</dt><dd title="${esc(String(v).replace(/<[^>]+>/g, ''))}">${v}</dd>` : '';
  const act = [];
  if (st === 'done' && set) act.push(`<button class="btn primary" data-action="view-set" data-id="${set.id}">${ic('scissors')}View ${plural(set.clips.length, 'short')}</button>`);
  if (st === 'done' || st === 'changed') act.push(`<button class="btn" data-action="rerun" data-p="${esc(r.path)}">${ic('retry')}Rerun highlights</button>`);
  if (runnable(r)) act.push(`<button class="btn primary" data-action="make-one" data-p="${esc(r.path)}">${ic(st === 'new' ? 'sparkle' : 'retry')}${st === 'new' ? 'Make highlights' : 'Run again'}</button>`);
  act.push(`<button class="btn ghost" data-action="reveal" data-p="${esc(r.path)}">${ic('folder')}Show in folder</button>`);
  if (selectable(r)) act.push(`<button class="btn ghost danger" data-action="del-rec-one" data-id="${r.id}">${ic('trash')}Delete</button>`);
  const html = `<div class="flyout" role="dialog" aria-label="${esc(r.file)}"><div class="flyhead"><h2 title="${esc(r.file)}">${esc(when(r.recorded))}</h2><button class="iconbtn" data-action="close-detail" aria-label="Close">${ic('x')}</button></div>
   <div class="flybody">${videoBox(r.path, `${r.game}, ${when(r.recorded)}`)}
    ${st === 'recording' ? `<div class="warnbox">${ic('warn')}<span>This file is still being recorded. Playback stops where the recording is up to now.</span></div>` : ''}
    <div><span class="tpill st-${st}">${st === 'processing' ? ic('loader', 'spin') : st === 'done' ? ic('check') : ''}${esc(label)}</span></div>
    ${st === 'processing' && j ? `<div class="stepname" data-recstep>${recStep(j)}</div>` : ''}
    ${st === 'failed' && r.reason ? `<div class="report bad">${esc(r.reason)}</div>` : ''}
    <dl class="facts num big">
     ${row('File', esc(r.file))}${row('Game', esc(r.game))}${row('Recorded', esc(when(r.recorded)))}${row('Length', dur(r.dur))}${row('Size', size(r.size))}
     ${row('Video', r.w ? `${r.w}×${r.h}${r.fps ? `, ${r.fps} fps` : ''}` : '')}${row('Audio', audio)}
     ${row('Processed', r.completed_at ? esc(when(r.completed_at)) : '')}${row('Failed', st === 'failed' && r.failed_at ? esc(when(r.failed_at)) : '')}
    </dl>
    <div class="jobacts">${act.join('')}</div>
    <p class="note" style="margin:0">Tip: tick the box on a card, or Ctrl+click it, to select several recordings.</p></div></div>`;
  // the live step text updates in place, so a playing video isn't restarted
  const sig = html.replace(/<div class="stepname" data-recstep>[\s\S]*?<\/div>/, '');
  const cur = host.querySelector('.flyout');
  if (cur && cur.dataset.sig === sig) {
    const s = cur.querySelector('[data-recstep]'); if (s && j) s.innerHTML = recStep(j);
    return;
  }
  host.innerHTML = RESIZER + html;
  host.querySelector('.flyout').dataset.sig = sig;
}
const recStep = j => `<span>Step ${(j.step || 0) + 1} of ${j.steps.length}: ${esc(j.steps[j.step] || '')}. ${esc(j.activity || '')}</span>`;
function uploadCard(j) {
  const pct = Math.round((j.progress || 0) * 100), el = dur(j.elapsed);
  const name = `YouTube: ${esc(j.title)}`, vis = j.meta && j.meta.publish_at ? 'scheduled' : esc(j.privacy || 'private');
  if (j.state === 'queued') return `<div class="job"><div class="top">${ic('activity')}<div class="grow"><b>${name}</b><span>${vis}. Waiting for the current upload.</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div></div>`;
  if (j.state === 'running') return `<div class="job"><div class="top">${ic('loader', 'spin')}<div class="grow"><b>${name}</b><span>${vis}, <span class="num" data-el="${j.id}">${el}</span> so far</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div>
    <div class="ubar"><i data-upbar="${j.id}" style="width:${pct}%"></i></div><div class="stepname"><span data-upact="${j.id}">${esc(j.activity || 'Uploading')}</span></div></div>`;
  if (j.state === 'done') return `<div class="job"><div class="top"><span class="${j.forced_private ? 'bad' : 'ok'}">${ic(j.forced_private ? 'warn' : 'check')}</span><div class="grow"><b>${name}</b><span>Uploaded in ${el}</span></div></div>
    <div class="report">${esc(j.report)}</div><div class="jobacts"><button class="btn sm ${j.forced_private ? 'primary' : ''}" data-action="open-url" data-url="${esc(j.studio)}">Open in YouTube Studio</button><button class="btn sm ghost" data-action="open-url" data-url="${esc(j.out)}">Watch</button></div></div>`;
  return `<div class="job"><div class="top"><span class="bad">${ic('warn')}</span><div class="grow"><b>${name}</b><span>${j.state === 'cancelled' ? 'Cancelled' : 'Failed'} after ${el}</span></div></div>
    ${j.error ? `<div class="report ${j.state === 'cancelled' ? '' : 'bad'}">${esc(j.error)}</div>` : ''}<div class="jobacts">${j.meta ? `<button class="btn sm" data-action="retry-job" data-id="${j.id}">${ic('retry')}Retry</button>` : ''}<button class="btn sm ghost" data-action="nav" data-page="merged">Back to Merged</button></div></div>`;
}
function jobCard(j) {
  if (j.kind === 'upload') return uploadCard(j);
  const steps = j.steps || [], si = Math.min(steps.length - 1, j.step || 0);
  const name = j.kind === 'merge' ? `Merge: ${esc(j.title)}` : j.kind === 'thumb' ? `Thumbnail: ${esc(j.title)}` : esc(j.title);
  const sub = j.kind === 'merge' ? `${plural((j.clips || []).length, 'short')}${j.music ? ', ' + esc(base(j.music)) : ''}` : j.kind === 'thumb' ? 'Thumbnail (older app version)' : `Model: ${esc(j.model_used || j.model)}`;
  const el = dur(j.elapsed);
  if (j.state === 'queued' && j.hold) return `<div class="job"><div class="top">${ic('clock')}<div class="grow"><b>${name}</b><span>Held so it doesn't run out of usage partway.${j.hold.until ? ` Starts by itself after ${clockTime(j.hold.until)}.` : ''}</span></div><button class="btn sm" data-action="release" data-id="${j.id}" title="Checks your usage again, then starts if it fits">Try now</button><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div>
    ${j.hold.reason ? `<div class="report">${esc(j.hold.reason)}</div>` : ''}</div>`;
  if (j.state === 'queued') return `<div class="job"><div class="top">${ic('activity')}<div class="grow"><b>${name}</b><span>${sub}. Waiting for the current job.</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div></div>`;
  if (j.state === 'running') return `<div class="job"><div class="top">${ic('loader', 'spin')}<div class="grow"><b>${name}</b><span>${sub}, <span class="num" data-el="${j.id}">${el}</span> so far</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div>
    <div class="steps">${steps.map((s, i) => `<i class="${i < si ? 'done' : i === si ? 'now' : ''}"></i>`).join('')}</div>
    <div class="stepname"><span title="${esc(j.activity)}">Step ${si + 1} of ${steps.length}: ${esc(steps[si])}. ${esc(j.activity || '')}</span></div></div>`;
  const u = j.usage;
  const paid = j.ai && j.ai.mode === 'key' && u && u.cost_usd != null ? `, ${thb(u.cost_usd)} on your API key` : '';
  const via = j.ai && j.ai.mode === 'signin' ? ` (${esc(j.ai.label)})` : '';
  const usage = u ? `${u.tokens ? `${Math.round(u.tokens / 1000)}k tokens` : ''}${u.turns ? `, ${u.turns} turns` : ''}${paid}${via}` : '';
  if (j.state === 'done') {
    const acts = j.kind === 'thumb' ? `<button class="btn sm" data-action="thumb-open-p" data-p="${esc(j.path)}">${ic('image')}Open thumbnail</button>`
      : j.kind === 'merge' ? `<button class="btn sm" data-action="nav" data-page="merged">Open Merged</button>${j.out ? `<button class="btn sm ghost" data-action="reveal" data-p="${esc(j.out)}">Show in folder</button>` : ''}`
      : `<button class="btn sm" data-action="nav" data-page="shorts">View shorts</button>`;
    return `<div class="job"><div class="top"><span class="ok">${ic('check')}</span><div class="grow"><b>${name}</b><span>${j.kind === 'merge' ? 'Saved' : j.kind === 'thumb' ? 'Suggestion ready' : `${j.clips != null ? plural(j.clips, 'short') : 'Done'}`}, took ${el}${usage ? ', ' + usage : ''}</span></div></div>
      ${j.report ? `<div class="report">${esc(j.report)}</div>` : ''}<div class="jobacts">${acts}</div></div>`;
  }
  const retry = j.kind === 'highlight' && j.state === 'failed' ? `<button class="btn sm" data-action="retry" data-p="${esc(j.path)}">${ic('retry')}Retry</button>`
    : j.kind === 'merge' && j.args ? `<button class="btn sm" data-action="retry-job" data-id="${j.id}" title="Runs the same merge again: same shorts, music and settings">${ic('retry')}Retry</button>` : '';
  return `<div class="job"><div class="top"><span class="bad">${ic('warn')}</span><div class="grow"><b>${name}</b><span>${j.state === 'cancelled' ? 'Cancelled' : 'Failed'} after ${el}${usage ? ', ' + usage : ''}</span></div></div>
    ${j.error && j.state !== 'cancelled' ? `<div class="report bad">${esc(j.error)}</div>` : ''}<div class="jobacts">${retry}<button class="btn sm ghost" data-action="open-folder" data-k="logs">Open logs</button></div></div>`;
}

/* Make shorts: vertical 9:16 Shorts from a merged 16:9 video. The API runs auto-fill on that
   video's own shorts once per Short (best scores first, any order), each on another part of the
   song with a drop on its first kill, then queues one ordinary merge per Short. No Claude. */
function msDialog(m) {
  const own = m.music && trackOfPath(m.music) && trackOfPath(m.music).credit_state !== 'missing';
  S.ms = {m, step: 1, length: lsGet('msLen', 60), count: lsGet('msCount', 3), music: own ? 'same' : 'any', busy: false, error: '', res: null, seed: 1, own};
  msRender();
}
function msTracks() { return D.tracks.filter(t => t.credit_state !== 'missing'); }
function msRender() {
  const a = S.ms; if (!a) return;
  if (a.step === 2 && a.res) return msRender2();
  const m = a.m, ot = trackOfPath(m.music);
  const opts = [a.own ? `<option value="same" ${a.music === 'same' ? 'selected' : ''}>This video's track: ${esc(trackLabel(ot))}</option>` : '',
    `<option value="any" ${a.music === 'any' ? 'selected' : ''}>Shuffle: a different track for each Short</option>`,
    ...msTracks().map(t => `<option value="${esc(t.path)}" ${a.music === t.path ? 'selected' : ''}>${esc(trackLabel(t))} · ${dur(t.len)}</option>`)].join('');
  openDialog(`<div class="dlg-body"><h2>Make shorts</h2><p>Picks the best moments of <b>${esc(m.name)}</b> and renders them as vertical 9:16 Shorts. Each Short gets its own part of the song, with a drop on its first kill, and repeats as few shorts as the video allows.</p>
    <div class="afform">
     <div class="field"><label for="msLen">Length</label><span class="aflen"><input type="number" id="msLen" min="15" max="60" step="5" value="${a.length}"><span class="note">seconds, about. Each Short ends on a phrase of the music.</span></span></div>
     <div class="field"><label>How many</label><div class="seg" role="group">${[2, 3, 4, 5].map(n => `<button data-action="ms-count" data-v="${n}" aria-pressed="${a.count === n}">${n}</button>`).join('')}</div></div>
     <div class="field"><label for="msMusic">Music</label><select class="select" id="msMusic">${opts}</select></div>
     <div class="field"><span></span><span class="note wrap">From ${plural(m.clips.length, 'short')} in this video. The crop is the same as your 9:16 merges. Style, opening, ending, sound mix and quality come from the merge queue settings.</span></div>
    </div>
    ${a.error ? `<div class="report bad">${esc(a.error)}</div>` : ''}${a.busy ? `<div class="loading">${ic('loader', 'spin')}Picking moments and timing them to the music…</div>` : ''}</div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Cancel</button><button class="btn primary" data-action="ms-plan" ${a.busy ? 'disabled' : ''}>${ic('sparkle')}Plan shorts</button></div>`, 'af msdlg');
}
function msRender2() {
  const a = S.ms, r = a.res;
  const rows = r.plans.map((p, i) => { const t = trackOfPath(p.music);
    return `<div class="msrow"><div class="msclips">${p.clips.map(c => { const cl = clipOfPath(c.path);
        return `<img src="${thumbUrl(c.path, 0.4, 200)}" alt="" title="${esc(cl ? cl.title : c.file)} · score ${c.score} · ${c.kills} kill${c.kills === 1 ? '' : 's'}">`; }).join('')}</div>
      <span class="t"><b>Short ${i + 1}</b><span class="num">${dur(p.planned)} · ${plural(p.clips.length, 'short')} · avg score ${p.avg_score}</span>
        <span class="num note">${ic('music')}${esc(t ? trackLabel(t) : base(p.music))}: ${dur(p.music_start)} to ${dur(p.music_end)}${p.drop != null ? ', drop on the first kill' : ''}${afOpening(p)}</span>
        ${(p.notes || []).map(n => `<span class="note warn">${esc(n)}</span>`).join('')}</span>
      <button class="btn sm ghost" data-action="ms-redo" data-i="${i}" ${a.busy ? 'disabled' : ''} title="Pick other shorts for this part of the song">${ic('refresh')}Another mix</button>
      <button class="iconbtn" data-action="ms-del" data-i="${i}" ${a.busy || r.plans.length <= 1 ? 'disabled' : ''} title="Leave this one out" aria-label="Leave Short ${i + 1} out">${ic('x')}</button></div>`; }).join('');
  const n = r.plans.length;
  openDialog(`<div class="dlg-body"><h2>Your Shorts</h2><p class="num">${plural(n, 'vertical Short')} from ${plural(r.shorts, 'short')} of <b>${esc(a.m.name)}</b>${r.missing ? ` (${r.missing} no longer exist)` : ''}. Hover a picture to see which short it is.</p>
    <div class="aflist">${rows}</div>
    ${a.error ? `<div class="report bad">${esc(a.error)}</div>` : ''}${a.busy ? `<div class="loading">${ic('loader', 'spin')}${a.busy === 'make' ? 'Adding to the job queue…' : 'Refitting…'}</div>` : ''}</div>
   <div class="dlg-foot af2"><button class="btn ghost" data-action="ms-back">Back</button><span class="grow"></span>
    <button class="btn primary" data-action="ms-make" ${a.busy ? 'disabled' : ''}>${ic('phone')}Make ${plural(n, 'Short')}</button></div>`, 'af wide msdlg');
}
function msBase() {
  const a = S.ms;
  return {id: a.m.id, length: a.length, count: a.count, music: a.music, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto', seed: a.seed};
}
async function msPlan() {
  const a = S.ms; if (!a || a.busy) return;
  const L = $('#msLen'), M = $('#msMusic');
  if (L) a.length = Math.max(15, Math.min(60, +L.value || 60));
  if (M) a.music = M.value;
  lsSet('msLen', a.length); lsSet('msCount', a.count);
  a.busy = true; a.error = ''; msRender();
  const r = await API().mshorts_plan(msBase());
  if (S.ms !== a) return;
  a.busy = false;
  if (!r.ok) { a.error = r.error || 'Planning failed'; msRender(); return; }
  a.res = r; a.step = 2; msRender();
}
async function msRedo(i) {
  const a = S.ms; if (!a || a.busy || !a.res) return;
  a.busy = true; a.error = ''; a.seed++; msRender();
  const r = await API().mshorts_plan({...msBase(), redo: i, plans: a.res.plans});
  if (S.ms !== a) return;
  a.busy = false;
  if (!r.ok) a.error = r.error || 'Planning failed'; else a.res.plans = r.plans;
  msRender();
}
async function msMake() {
  const a = S.ms; if (!a || a.busy || !a.res) return;
  a.busy = 'make'; a.error = ''; msRender();
  const r = await API().mshorts_make({id: a.m.id, plans: a.res.plans.map(p => ({clips: p.clips.map(c => c.path), music: p.music, music_start: p.music_start})),
    hq: S.merge.hq, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto', mix: S.merge.mix || 'music', mvol: S.merge.mvol ?? 50, ovol: S.merge.ovol ?? 50});
  if (S.ms !== a) return;
  a.busy = false;
  if (!r.ok) { a.error = r.error || "Couldn't start"; msRender(); return; }
  closeDialog(); S.ms = null;
  toast(`Making ${plural(r.ids.length, 'Short')}`, 'They render one after another and show up right after the video.');
  await pollJobs(); render();
}

/* ---------- dialogs and toasts ---------- */
const dlg = $('#dlg');
// Re-rendering the same open dialog keeps where its scrolling areas were (e.g. the auto-fill
// list when a short is played), instead of jumping back to the top.
function openDialog(html, cls = '') {
  const same = dlg.open && dlg.className === cls, SCROLLERS = '.aflist,.dlg-body';
  const keep = same ? [dlg.scrollTop, ...[...dlg.querySelectorAll(SCROLLERS)].map(e => e.scrollTop)] : null;
  dlg.className = cls; dlg.innerHTML = html; if (!dlg.open) dlg.showModal();
  if (keep) { dlg.scrollTop = keep[0]; dlg.querySelectorAll(SCROLLERS).forEach((e, i) => { if (keep[i + 1] != null) e.scrollTop = keep[i + 1]; }); }
}
function closeDialog() {
  if (theaterEl && dlg.contains(theaterEl)) exitTheater();
  dlg.querySelectorAll('video,audio').forEach(v => { try { v.pause(); } catch (_) {} }); if (dlg.open) dlg.close(); dlg.innerHTML = '';
}
dlg.addEventListener('cancel', e => { if (theaterEl) { e.preventDefault(); exitTheater(); } });
dlg.addEventListener('close', () => {
  if (S.thOpen && dlg.className === 'thumbdlg') { API().thumb_cleanup(S.thOpen); S.thOpen = null; }  // unsaved frames picked by time go
  dlg.querySelectorAll('video').forEach(v => { try { v.pause(); v.removeAttribute('src'); v.load(); } catch (_) {} }); });
let toastT;
function toast(msg, sub, action) {
  clearTimeout(toastT);
  $('#toastHost').innerHTML = `<div class="toast" role="status"><div>${esc(msg)}${sub ? `<small>${esc(sub)}</small>` : ''}</div>${action ? `<button class="btn" data-action="${action[1]}" data-page="${action[2] || ''}">${esc(action[0])}</button>` : ''}<button class="btn" data-action="toast-x" aria-label="Dismiss">${ic('x')}</button></div>`;
  toastT = setTimeout(() => { $('#toastHost').innerHTML = ''; }, 7000);
}
function deleteDialog(kind, items) {
  let title, body, rows, warn = '';
  if (kind === 'footage') {
    const unp = items.filter(r => r.status !== 'done');
    title = `Delete ${plural(items.length, 'recording')}?`;
    body = `They go to the Recycle Bin. ${size(items.reduce((a, r) => a + r.size, 0))} is freed when you empty it.`;
    rows = items.map(r => `<div><span title="${esc(r.file)}">${esc(r.file)}</span><span class="num">${r.status !== 'done' ? '<span class="tag">No highlights yet</span> ' : ''}${size(r.size)}</span></div>`).join('');
    if (unp.length) warn = `<div class="warnbox">${ic('warn')}<span>${unp.length === 1 ? '1 of these has' : `${unp.length} of these have`} no highlights yet. After the Recycle Bin is emptied, nothing will be left from ${unp.length === 1 ? 'it' : 'them'}.</span></div>`;
  } else if (kind === 'shorts') {
    title = `Delete ${plural(items.length, 'short')}?`; body = 'Each video and its YouTube text file go to the Recycle Bin.';
    rows = items.map(c => `<div><span>${esc(c.title)}</span><span class="num">${dur(c.len)}</span></div>`).join('');
    const q = items.filter(c => S.queue.some(p => p.toLowerCase() === c.path.toLowerCase())).length;
    const f = items.filter(c => c.fav).length;
    const why = [f ? `${f === 1 ? (items.length === 1 ? 'This short is' : '1 is') : `${f} are`} in your favorites.` : '', q ? `${q === 1 ? '1 is' : `${q} are`} in the merge queue and will be removed from it.` : ''].filter(Boolean).join(' ');
    if (why) warn = `<div class="warnbox">${ic('warn')}<span>${why}</span></div>`;
  } else if (kind === 'merged') {
    title = `Delete "${items[0].name}"?`; body = 'The merged video goes to the Recycle Bin. The shorts it was made from stay.';
    rows = items.map(m => `<div><span>${esc(m.name)}.mp4</span><span class="num">${size(m.size)}</span></div>`).join('');
  } else {
    title = items.length === 1 ? `Delete "${items[0].title || items[0].file}"?` : `Delete ${plural(items.length, 'track')}?`;
    body = `The ${items.length === 1 ? 'file goes' : 'files go'} to the Recycle Bin. Videos you already merged keep their music.`;
    rows = items.map(t => `<div><span>${esc(t.file)}</span><span class="num">${dur(t.len)}</span></div>`).join('');
  }
  S.pendingDelete = {kind, paths: items.map(x => x.path)};
  openDialog(`<div class="dlg-body"><h2>${esc(title)}</h2><p>${body}</p><div class="dlg-list">${rows}</div>${warn}</div>
   <div class="dlg-foot"><button class="btn danger-solid" data-action="confirm-del">Move to Recycle Bin</button><button class="btn" data-action="dlg-close" autofocus>Cancel</button></div>`);
}
async function doDelete() {
  const {kind, paths} = S.pendingDelete || {}; if (!kind) return;
  closeDialog();
  const res = await API().trash(kind, paths);
  const ok = res.filter(r => r.ok), bad = res.filter(r => !r.ok);
  const freed = ok.reduce((a, r) => a + (r.size || 0), 0);
  const noun = {footage: 'recording', shorts: 'short', merged: 'merged video', music: 'track'}[kind];
  if (kind === 'shorts') { const gone = new Set(ok.map(r => r.path.toLowerCase())); S.queue = S.queue.filter(p => !gone.has(p.toLowerCase())); saveQueue(); S.sel.shorts.clear(); if (S.detail && !clipById.get(S.detail)) S.detail = null; S.detail = null; }
  if (kind === 'footage') S.sel.footage.clear();
  if (kind === 'music') {
    // only the deleted tracks leave the selection; a track picked for merging goes back to shuffle
    const gone = new Set(ok.map(r => r.path.toLowerCase()));
    D.tracks.filter(t => gone.has(t.path.toLowerCase())).forEach(t => S.sel.music.delete(t.id));
    if (S.merge.music && gone.has(S.merge.music.toLowerCase())) { S.merge.music = 'any'; setMusicStart(null); saveMergeOpts(); }
  }
  toast(ok.length ? `Moved ${plural(ok.length, noun)} to the Recycle Bin` : `Nothing was deleted`,
    bad.length ? `${bad.length} skipped: ${bad.map(b => `${base(b.path)} (${b.reason})`).join(', ').slice(0, 200)}` : (freed ? `${size(freed)} is freed when you empty the Recycle Bin.` : ''));
  await Promise.all([kind === 'footage' ? loadFootage() : null, kind === 'shorts' ? loadShorts() : null, kind === 'merged' ? Promise.all([loadMerged(), loadShorts()]) : null,
    kind === 'music' ? loadMusic() : null, loadDisk(false)].filter(Boolean));
  render();
}
function playerDialog(name, path, portrait) {
  openDialog(`<div class="player ${portrait ? 'portrait' : ''}">
   <div class="pbar top"><b title="${esc(name)}">${esc(name)}</b><button class="btn sm ghost" data-action="reveal" data-p="${esc(path)}">${ic('folder')}Show in folder</button><button class="iconbtn" data-action="dlg-close" aria-label="Close">${ic('x')}</button></div>
   ${videoBox(path, name, true)}</div>`, 'player' + (portrait ? ' portrait' : ''));
}
/* Preview cuts: what the merge keeps from each short, nothing encoded. */
async function previewDialog() {
  openDialog(`<div class="dlg-body"><h2>Preview cuts</h2><div class="loading">${ic('loader', 'spin')}Finding the action in each short and syncing to the music. This can take a minute…</div></div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'previewdlg');
  const r = await API().preview(mergeOpts());
  if (!dlg.open) return;
  if (!r.ok) { openDialog(`<div class="dlg-body"><h2>Preview didn't work</h2><div class="report bad">${esc(r.error)}</div></div><div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'previewdlg'); return; }
  S.previewMusic = r.music;
  const t = trackOfPath(r.music);
  const rows = r.clips.map((c, i) => { const cl = clipOfPath(c.file); return `<tr><td class="num">${i + 1}</td><td class="pvname" title="${esc(cl ? cl.title : base(c.file))}">${esc(cl ? cl.title : base(c.file))}</td><td class="num">${dur(c.in)} to ${dur(c.out)}</td><td class="r num">${(c.out - c.in).toFixed(1)}s</td><td class="num">${dur(c.starts_at)}</td><td>${esc(c.transition_in || 'fade in')}${c.family ? ` <span class="pvfam">${esc(c.family)}</span>` : ''}</td></tr>`; }).join('');
  const dropped = S.queue.length - r.clips.length;
  openDialog(`<div class="dlg-body"><h2>Preview cuts</h2><p>What the merge keeps from each short, cut to the beat. Nothing is encoded yet.</p>
   <div class="tablewrap"><table><thead><tr><th>#</th><th>Short</th><th>Keeps</th><th class="r">Length</th><th>Starts at</th><th>Transition</th></tr></thead><tbody>${rows}</tbody></table></div>
   <p class="num">Final length about <b>${dur(r.length)}</b>${r.music ? `, music: <b>${esc(t ? trackLabel(t) : base(r.music))}</b>${r.bpm ? ` (${r.bpm} BPM)` : ''}` : ''}.</p>
   ${r.intro ? `<p class="num">Opening: <b>${esc(INTRO_NAME[r.intro] || r.intro)}</b>${r.intro_asked === 'auto' ? ` (auto${oddsText(r.intro_odds, INTRO_NAME)})` : ''}${r.teaser ? `, ${dur(r.teaser.out - r.teaser.in)} from ${esc(base(r.teaser.file).replace(/^\d+[a-z]*\s*-\s*|\.mp4$/g, ''))} plus a 1 s rewind` : ''}${r.music_in > 0 ? `, music comes in at ${dur(r.music_in)}` : ''}. Ending: <b>${OUTRO_NAME[r.outro] || r.outro}</b>${r.outro_asked === 'auto' ? ` (auto${oddsText(r.outro_odds, OUTRO_NAME)})` : ''}.</p>` : ''}
   ${dropped > 0 ? `<div class="warnbox">${ic('warn')}<span>${plural(dropped, 'short')} with the lowest score ${dropped === 1 ? 'was' : 'were'} dropped to fit the 3:00 Short limit.</span></div>` : ''}</div>
   <div class="dlg-foot"><button class="btn primary" data-action="merge-preview">Merge like this</button><button class="btn" data-action="dlg-close">Close</button></div>`, 'previewdlg');
}

/* Fit to music (queue panel): merge_highlights --fit-music reorders the queue so kills land on the
   beats, the busiest shorts play over the loud parts and a multi-kill hits the drop. Every order
   is timed like the merge. With Music on shuffle a track is picked for it, and using the order
   also sets Music to that track, so the merge plays the song the order was fitted to.
   rerun: the keep-ends switch was changed, fit again to the same track. */
async function fitDialog(rerun) {
  const keep = !!lsGet('pvKeepEnds', false);
  if (!rerun) S.fitMusic = null;
  S.pvFit = null;
  openDialog(`<div class="dlg-body"><h2>Fit to music</h2><div class="loading">${ic('loader', 'spin')}Trying the orders of your shorts against the music, timing each one like the merge does. This can take up to half a minute…</div></div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'previewdlg');
  const queue = S.queue.slice();
  const o = mergeOpts(S.fitMusic || undefined);
  o.fit = true; o.keep_ends = keep;
  const r = await API().preview(o);
  if (!dlg.open) return;
  if (!r.ok || !r.fit) {
    openDialog(`<div class="dlg-body"><h2>Couldn't fit the order</h2><div class="report bad">${esc(r.ok ? 'Fitting needs a music track and at least 3 shorts.' : r.error)}</div></div><div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'previewdlg');
    return;
  }
  S.fitMusic = r.music;
  const f = r.fit, shuffled = S.merge.music === 'any';
  S.pvFit = {order: f.order.map(i => queue[i]), from: queue, music: r.music};
  const moved = f.order.some((g, i) => g !== i);
  const t = trackOfPath(r.music), tname = esc(t ? trackLabel(t) : base(r.music));
  const pct = v => Math.round((v || 0) * 100) + '%';
  const rows = f.order.map((g, i) => {
    const p = queue[g], cl = clipOfPath(p), c = r.clips.find(x => x.was === g);
    const was = g !== i ? `<span class="pvwas" title="Was number ${g + 1} in your queue">${g < i ? '↓' : '↑'} was ${g + 1}</span>` : '';
    return `<tr><td class="num">${i + 1}${was}</td><td class="pvname" title="${esc(cl ? cl.title : base(p))}">${esc(cl ? cl.title : base(p))}</td><td class="num">${c ? dur(c.starts_at) : '<span class="note">dropped (3:00)</span>'}</td><td class="r num">${c ? (c.out - c.in).toFixed(1) + 's' : ''}</td></tr>`;
  }).join('');
  openDialog(`<div class="dlg-body"><h2>Fit to music</h2>
   <p>Fitted to <b>${tname}</b>${r.bpm ? ` (${r.bpm} BPM)` : ''}.${shuffled ? ' Music is on shuffle, so this track was picked for it; using this order also sets Music to this track.' : ''} Nothing is encoded yet.</p>
   <div class="pvfit">
     <div class="pvscore"><span>Music fit</span><b class="num">${Math.round(f.before.score)} → ${Math.round(f.after.score)}</b></div>
     <ul>
      <li>Kills right on a beat: <b class="num">${f.before.on_beat} → ${f.after.on_beat}</b> of ${f.after.kills}</li>
      <li>Busiest shorts over the loudest music: <b class="num">${pct(f.before.energy)} → ${pct(f.after.energy)}</b></li>
      ${f.after.drops_n ? `<li>${f.after.drops_n === 1 ? 'The drop lands' : 'Drops land'} on a kill: <b class="num">${pct(f.before.drops)} → ${pct(f.after.drops)}</b></li>` : '<li>No drop of the song falls inside this video.</li>'}
     </ul>
     ${moved ? '' : `<p>Your order already fits this track best${f.keep_ends ? ' with your first and last short kept in place' : ''}.</p>`}</div>
   <div class="tablewrap"><table><thead><tr><th>#</th><th>Short</th><th>Starts at</th><th class="r">Keeps</th></tr></thead><tbody>${rows}</tbody></table></div>
   <p class="num">Final length about <b>${dur(r.length)}</b>.</p>
   ${queue.length >= 4 ? `<label class="pvkeep"><input type="checkbox" id="pvKeep" ${keep ? 'checked' : ''}> Keep my first and last short in place</label>` : ''}</div>
   <div class="dlg-foot">${moved
     ? `<button class="btn primary" data-action="fit-merge">Merge in this order</button><button class="btn" data-action="fit-use">Use this order</button><button class="btn" data-action="dlg-close">Cancel</button>`
     : `<button class="btn" data-action="dlg-close">Close</button>`}</div>`, 'previewdlg');
  const cb = $('#pvKeep');
  if (cb) cb.onchange = () => { lsSet('pvKeepEnds', cb.checked); fitDialog(true); };
}
// the fitted order replaces the queue (only if the queue didn't change meanwhile); with Music on
// shuffle, Music becomes the track it was fitted to
function applyFitOrder() {
  const f = S.pvFit;
  if (!f) return false;
  if (f.from.join('\n') !== S.queue.join('\n')) { toast('The queue changed', 'Fit to music again.'); return false; }
  S.queue = f.order.slice(); saveQueue();
  if (S.merge.music === 'any' && f.music) { S.merge.music = f.music; saveMergeOpts(); }
  S.pvFit = null; render();
  return true;
}
async function doMerge(music) {
  closeDialog();
  const r = await API().merge(mergeOpts(music));
  if (!r.ok) { toast("Can't merge yet", r.error); return; }
  toast('Merge started', 'It runs in the background. Watch it under Jobs.');
  S.queue = []; saveQueue(); linkSavedQ(null); S.merge.name = ''; setMusicStart(null); S.jobsOpen = true; S.detail = null;
  await pollJobs(); render();
}
/* Split by kill: split_kills.py plans one piece per kill (kills close together stay together,
   pieces never overlap) and cuts the ticked ones into ONE new short next to the original
   (user request 2026-12-05: separate shorts = split again). */
async function splitDialog(c) {
  S.split = {c, plan: null, busy: false, playing: null};
  openDialog(`<div class="dlg-body"><h2>Split by kill</h2><div class="loading">${ic('loader', 'spin')}Reading the kill times…</div></div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'splitdlg');
  const r = await API().split_plan(c.path);
  if (!dlg.open || !S.split || S.split.c !== c) return;
  if (!r.ok) { openDialog(`<div class="dlg-body"><h2>Can't split this short</h2><div class="report bad">${esc(r.error)}</div></div><div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'splitdlg'); return; }
  S.split.plan = r;
  const ps = r.pieces;
  const rows = ps.map(p => `<label class="splitrow"><input type="checkbox" class="splitpick" data-i="${p.i}">
     <b>${esc(p.label)}</b><span class="grow num">${dur(p.in)} to ${dur(p.out)} · ${p.len.toFixed(1)}s${p.count > 1 ? ` · ${p.count} kills together` : ''}</span>
     ${p.done ? '<span class="done">Already made</span>' : ''}<button class="btn sm ghost" data-action="split-play" data-i="${p.i}">${ic('play')}Play</button></label>`).join('');
  openDialog(`<div class="dlg-body"><h2>Split by kill</h2>
   <p>${esc(c.title)} has ${r.kills} kills. The pieces you tick go together into <b>one</b> new short in the same folder; this short stays as it is. For separate shorts, split again with another pick. Kills less than 2.5 s apart stay together, and pieces next to each other keep the footage between them.</p>
   ${videoBox(c.path, c.title)}
   ${ps.length ? `<div class="splitlist">${rows}</div>` : `<div class="warnbox">${ic('warn')}<span>${esc(r.note || 'Nothing to split.')}</span></div>`}</div>
   <div class="dlg-foot"><button class="btn primary" data-action="split-make" disabled>${ic('scissors')}<span id="splitN">Tick the pieces to keep</span></button><button class="btn" data-action="dlg-close">Close</button></div>`, 'splitdlg');
  dlg.querySelectorAll('.splitpick').forEach(cb => cb.addEventListener('change', () => {
    cb.closest('.splitrow').classList.toggle('on', cb.checked);
    const n = dlg.querySelectorAll('.splitpick:checked').length;
    $('#splitN').textContent = n ? `Make 1 short${n > 1 ? ` of ${n} pieces` : ''}` : 'Tick the pieces to keep';
    dlg.querySelector('[data-action="split-make"]').disabled = !n;
  }));
}
// play one piece inside the original short (stops at the piece's end)
function splitPlay(i) {
  const p = S.split && S.split.plan && S.split.plan.pieces.find(x => x.i === i);
  const v = dlg.querySelector('.splitdlg video, video');
  if (!p || !v) return;
  if (S.split.stop) v.removeEventListener('timeupdate', S.split.stop);
  S.split.stop = () => { if (v.currentTime >= p.out) { v.pause(); v.removeEventListener('timeupdate', S.split.stop); } };
  v.addEventListener('timeupdate', S.split.stop);
  v.currentTime = p.in; v.play().catch(() => {});
}
async function splitMake() {
  const sp = S.split;
  if (!sp || sp.busy) return;
  const picks = [...dlg.querySelectorAll('.splitpick:checked')].map(cb => +cb.dataset.i);
  if (!picks.length) return;
  sp.busy = true;
  const btn = dlg.querySelector('[data-action="split-make"]');
  btn.disabled = true; btn.innerHTML = `${ic('loader', 'spin')}Cutting the short…`;
  const r = await API().split_make(sp.c.path, picks);
  sp.busy = false;
  if (!r.ok) { toast("Couldn't split the short", r.error); if (dlg.open) { btn.disabled = false; btn.innerHTML = `${ic('scissors')}Try again`; } return; }
  closeDialog();
  toast(r.made.length ? 'Made 1 short' : 'Already made', r.made.length ? `Next to ${sp.c.title}, in the same recording.` : (r.note || ''));
  await loadShorts(); render();
}
/* Saved merge queues: the queue with its settings, saved under a name (DATA/queues.json via the
   API) to open again later, update, rename or delete. S.savedQ links the current queue to the
   saved one it was opened from or saved as, so the panel can say when it has unsaved changes. */
function qSnapshot() {
  const m = {fmt: S.merge.fmt, hq: S.merge.hq, style: S.merge.style, intro: S.merge.intro || 'auto', outro: S.merge.outro || 'auto',
    music: S.merge.music, mix: S.merge.mix || 'music', mvol: S.merge.mvol ?? 50, ovol: S.merge.ovol ?? 50, name: S.merge.name || ''};
  if (msActive()) Object.assign(m, {musicStart: S.merge.musicStart, musicStartFor: S.merge.musicStartFor, musicDrop: S.merge.musicDrop});
  return {clips: S.queue.slice(), merge: m};
}
const qSig = snap => JSON.stringify([snap.clips.map(p => p.toLowerCase()), Object.keys(snap.merge).sort().map(k => [k, snap.merge[k] ?? null])]);
const qChanged = () => !!S.savedQ && qSig(qSnapshot()) !== S.savedQ.sig;
function linkSavedQ(q) { S.savedQ = q ? {id: q.id, title: q.title, sig: qSig({clips: q.clips, merge: q.merge || {}})} : null; lsSet('savedQ', S.savedQ); }
function savedQBar() {
  if (!S.savedQ) return '';
  const ch = qChanged();
  return `<div class="qsaved"><span class="ic-wrap">${ic('book')}</span><span class="grow" title="${esc(S.savedQ.title)}">Saved queue <b>${esc(S.savedQ.title)}</b>${ch ? ' <span class="note">· changed</span>' : ''}</span>
   ${ch ? `<button class="linkbtn" data-action="sq-update-cur">Save changes</button>` : ''}<button class="iconbtn" data-action="sq-unlink" title="Stop linking this queue to the saved one (the saved queue stays)" aria-label="Unlink">${ic('x')}</button></div>`;
}
async function queuesDialog(note) {
  const list = DEMO ? [] : await API().queues();
  S.sqList = list;
  const cur = S.queue.length, curLen = S.queue.map(clipOfPath).filter(Boolean).reduce((a, c) => a + c.len, 0);
  const fmtName = f => f === 'long' ? '16:9' : 'Short';
  const rows = list.map(q => {
    const lens = q.clips.map(clipOfPath).filter(Boolean), len = lens.reduce((a, c) => a + c.len, 0), m = q.merge || {};
    const t = m.music && m.music !== 'any' ? trackOfPath(m.music) : null, linked = S.savedQ && S.savedQ.id === q.id;
    const when = (q.updated || '').replace('T', ' ').slice(0, 16);
    const confirmDel = S.sqConfirm === 'del:' + q.id, confirmOpen = S.sqConfirm === 'open:' + q.id, renaming = S.sqRename === q.id;
    return `<div class="sqrow ${linked ? 'linked' : ''}">
     <div class="sqmain">${renaming
       ? `<input type="text" class="sqname" id="sqRename" value="${esc(q.title)}" maxlength="80" aria-label="New name">`
       : `<b title="${esc(q.title)}">${esc(q.title)}</b>${linked ? ' <span class="tag">Open now</span>' : ''}`}
      <span class="note num">${plural(q.clips.length, 'short')} · ${dur(len)} · ${fmtName(m.fmt)}${t ? ` · ${esc(trackLabel(t))}` : m.music === 'any' ? ' · shuffled music' : ''} · saved ${esc(when)}</span>
      ${q.missing ? `<span class="note bad">${plural(q.missing, 'short')} no longer ${q.missing === 1 ? 'exists' : 'exist'} and will be left out</span>` : ''}</div>
     <div class="sqbtns">${confirmDel
       ? `<span class="note">Delete this saved queue?</span><button class="btn sm danger" data-action="sq-del-yes" data-id="${q.id}">Delete</button><button class="btn sm" data-action="sq-cancel">Keep</button>`
       : confirmOpen
       ? `<span class="note">Replace the ${plural(cur, 'short')} in the queue now?</span><button class="btn sm primary" data-action="sq-open-yes" data-id="${q.id}">Replace</button><button class="btn sm" data-action="sq-cancel">Cancel</button>`
       : renaming
       ? `<button class="btn sm primary" data-action="sq-rename-save" data-id="${q.id}">Save name</button><button class="btn sm" data-action="sq-cancel">Cancel</button>`
       : `<button class="btn sm primary" data-action="sq-open" data-id="${q.id}">Open</button>
          <button class="btn sm" data-action="sq-update" data-id="${q.id}" ${cur ? '' : 'disabled'} title="${cur ? `Replace it with the queue now (${plural(cur, 'short')}) and its settings` : 'The merge queue is empty'}">Update</button>
          <button class="iconbtn" data-action="sq-rename" data-id="${q.id}" title="Rename" aria-label="Rename">${ic('edit')}</button>
          <button class="iconbtn danger" data-action="sq-del" data-id="${q.id}" title="Delete" aria-label="Delete">${ic('trash')}</button>`}</div></div>`;
  }).join('');
  openDialog(`<div class="dlg-body"><h2>Saved queues</h2>
   ${note ? `<p class="note">${esc(note)}</p>` : ''}
   <div class="sqsave">${cur
     ? `<label for="sqTitle">Save the queue now (${plural(cur, 'short')}, ${dur(curLen)}) with its settings</label>
        <div class="sqsaverow"><input type="text" id="sqTitle" maxlength="80" placeholder="Name" value="${esc(S.merge.name || defaultName())}"><button class="btn primary" data-action="sq-save">${ic('plus')}Save as new</button></div>`
     : '<p class="note" style="margin:0">The merge queue is empty. Open a saved queue, or add shorts first to save one.</p>'}</div>
   ${list.length ? `<div class="sqlist">${rows}</div>` : '<p class="note">No saved queues yet.</p>'}</div>
   <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'sqdlg');
  const ren = $('#sqRename'); if (ren) { ren.focus(); ren.select(); ren.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); sqAction('sq-rename-save', S.sqRename); } }; }
  const ti = $('#sqTitle'); if (ti) ti.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); sqAction('sq-save'); } };
}
function openSavedQ(q) {
  const m = q.merge || {};
  S.queue = q.clips.filter(p => clipByPath.has(p.toLowerCase()));
  for (const k of ['fmt', 'hq', 'style', 'intro', 'outro', 'mix', 'mvol', 'ovol', 'name']) if (m[k] !== undefined) S.merge[k] = m[k];
  // the music: a track that has since been removed falls back to shuffle
  S.merge.music = m.music && (m.music === 'any' || D.tracks.some(t => t.path === m.music)) ? m.music : 'any';
  setMusicStart(m.musicStart != null && m.musicStartFor === S.merge.music ? {start: m.musicStart, track: m.musicStartFor, drop: m.musicDrop} : null);
  saveQueue(); saveMergeOpts(); S.qPlay = null; S.queueOpen = true;
  linkSavedQ({...q, clips: S.queue.slice(), merge: q.merge});   // a short that's gone doesn't count as a change
  const gone = q.clips.length - S.queue.length;
  closeDialog(); render();
  toast(`Opened "${q.title}"`, gone ? `${plural(gone, 'short')} no longer ${gone === 1 ? 'exists' : 'exist'} and ${gone === 1 ? 'was' : 'were'} left out.` : `${plural(S.queue.length, 'short')} in the merge queue.`);
}
async function sqAction(a, id) {
  const q = (S.sqList || []).find(x => x.id === id);
  switch (a) {
    case 'sq-save': {
      const title = ($('#sqTitle')?.value || '').trim();
      if (!title) { toast('Give the queue a name'); return; }
      const r = await API().queue_save({title, ...qSnapshot()});
      if (!r.ok) { toast("Couldn't save the queue", r.error); return; }
      linkSavedQ(r.queue); S.sqConfirm = S.sqRename = null; render(); queuesDialog(`Saved as "${r.queue.title}".`); return;
    }
    case 'sq-update': case 'sq-update-cur': {
      const qid = a === 'sq-update-cur' ? S.savedQ && S.savedQ.id : id;
      if (!qid) return;
      const r = await API().queue_save({id: qid, ...qSnapshot()});
      if (!r.ok) { toast("Couldn't update the saved queue", r.error); return; }
      linkSavedQ(r.queue); render();
      if (a === 'sq-update' && dlg.open) queuesDialog(`Updated "${r.queue.title}" with the queue now.`); else toast(`Saved changes to "${r.queue.title}"`);
      return;
    }
    case 'sq-open':
      if (!q) return;
      // the queue now would be lost: ask first unless it's empty or already saved as it is
      if (S.queue.length && !(S.savedQ && !qChanged()) && !(S.savedQ && S.savedQ.id === q.id && !qChanged())) { S.sqConfirm = 'open:' + id; queuesDialog(); return; }
      openSavedQ(q); return;
    case 'sq-open-yes': if (q) openSavedQ(q); S.sqConfirm = null; return;
    case 'sq-del': S.sqConfirm = 'del:' + id; S.sqRename = null; queuesDialog(); return;
    case 'sq-del-yes': {
      const r = await API().queue_delete(id);
      if (!r.ok) { toast("Couldn't delete it", r.error); return; }
      if (S.savedQ && S.savedQ.id === id) { linkSavedQ(null); render(); }
      S.sqConfirm = null; queuesDialog(q ? `Deleted "${q.title}". The merge queue itself didn't change.` : ''); return;
    }
    case 'sq-rename': S.sqRename = id; S.sqConfirm = null; queuesDialog(); return;
    case 'sq-rename-save': {
      const r = await API().queue_rename(id, $('#sqRename')?.value || '');
      if (!r.ok) { toast("Couldn't rename it", r.error); return; }
      if (S.savedQ && S.savedQ.id === id) { S.savedQ.title = r.queue.title; lsSet('savedQ', S.savedQ); render(); }
      S.sqRename = null; queuesDialog(); return;
    }
    case 'sq-cancel': S.sqConfirm = S.sqRename = null; queuesDialog(); return;
    case 'sq-unlink': linkSavedQ(null); render(); return;
  }
}
function creditDialog(t) {
  S.creditFile = t.file;
  openDialog(`<div class="dlg-body"><h2>Credit for "${esc(t.title || t.file)}"</h2><p>This text goes into the YouTube description of every merge that uses this track.</p>
   <div class="form"><div class="two"><label>Title<input type="text" id="cTitle" value="${esc(t.title)}"></label><label>Artist<input type="text" id="cArtist" value="${esc(t.artist)}"></label></div>
    <label>Source<select id="cSource">${['NCS', 'YouTube Audio Library', 'Imported file', 'Other'].map(s => `<option ${t.source === s ? 'selected' : ''}>${s}</option>`).join('')}</select></label>
    <label>Credit line<textarea id="cText" placeholder="For NCS, copy the credit block from the track's ncs.io page. For the YouTube Audio Library, copy the attribution text if the track has one.">${esc(t.credit || '')}</textarea></label>
    <label class="checkline"><input type="checkbox" id="cNone" ${t.no_credit ? 'checked' : ''}> This track doesn't need a credit (its source says so)</label></div></div>
   <div class="dlg-foot"><button class="btn primary" data-action="credit-save">Save</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
}
/* YouTube naming (Settings → YouTube): the game's short name (Counter-Strike 2 -> CS2), a title
   ending like " | Valorant", and the description's first line like "Valorant Highlights". */
function ytGame(m) { const g = m && m.game; return g ? ((S.settings.game_names || {})[g] || g) : ''; }
function ytTitle(title, m) {
  const g = ytGame(m), fmt = S.settings.yt_title_fmt || '{title} | {game}';
  title = String(title || '').trim();
  if (!g || !title) return title;
  // already names the game after a separator ("... | Valorant Highlights"): leave it alone
  const low = title.toLowerCase();
  if (new RegExp('[|\\-–:]\\s*' + g.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b').test(low)) return title;
  return fmt.replace('{title}', title).replace('{game}', g).slice(0, 100);
}
function ytHead(m) { const g = ytGame(m); return g ? (S.settings.yt_desc_head || '{game} Highlights').replace('{game}', g) : m.name; }
function buildDesc(m) {
  const cs = m.clips.map(clipOfPath).filter(Boolean), t = trackOfPath(m.music);
  const tagList = [...new Set(cs.flatMap(c => String(c.tags || '').split(/\s+/)).filter(x => x.startsWith('#')))].slice(0, 8);
  let credit = '', warn = '';
  if (t && t.credit_state === 'ready') credit = t.credit;
  else if (m.music && !t) warn = `The music (${base(m.music)}) isn't in your library any more, so its credit isn't known. Add it yourself before posting.`;
  else if (t && t.credit_state === 'missing') warn = `"${trackLabel(t)}" has no credit line. Add one on the Music page first.`;
  return {txt: [ytHead(m), credit, tagList.join(' ')].filter(Boolean).join('\n\n'), warn, tagList};
}
function descDialog(m) {
  const {txt, warn} = buildDesc(m);
  openDialog(`<div class="dlg-body"><h2>YouTube description</h2><p>Built from the shorts' text and the music credit. Edit it before copying if you like.</p>
   ${warn ? `<div class="warnbox">${ic('warn')}<span>${esc(warn)}</span></div>` : ''}
   <div class="form"><textarea id="descTxt" style="min-height:240px">${esc(txt)}</textarea></div></div>
   <div class="dlg-foot"><button class="btn primary" data-action="copy-desc">${ic('copy')}Copy</button><button class="btn" data-action="dlg-close">Close</button></div>`);
}
/* ---------- YouTube upload ---------- */
async function refreshYt() { D.yt = await API().yt_status(); return D.yt; }
async function loadSetup() { S.setup = true; S.page = 'settings'; render(); D.setupItems = await API().setup_check(); render(); }
async function loadUsage() { try { D.usage = await API().usage_now(); } catch { D.usage = null; } renderTop(); }
/* Usage guard: estimate first; start only what fits, or ask what to do with the rest */
const pct = x => x < 0.005 ? '<1 %' : `${Math.max(1, Math.round(x * 100))} %`;
function estText(g, p) {
  const e = g.each[p] || {};
  if (g.use === 'key') return `≈ ${thb(e.usd || 0)} (up to ${thb(e.usd_p90 || 0)})`;
  return e.need ? `≈ ${pct(e.need.five_hour)} of 5-hour, ${pct(e.need.seven_day)} of weekly` : '';
}
async function startHighlights(paths, okMsg) {
  if (!paths.length) return 0;
  toast('Checking your usage…', 'Estimating what these recordings need.');
  const g = await API().highlight_preflight(paths);
  if (!g.ok) { toast("Can't start", g.error); return 0; }
  if (!g.blocked.length) {
    const n = await API().make_highlights(g.fits, {use: g.use});
    const tot = g.fits.reduce((s, p) => s + ((g.each[p] || {}).usd || 0), 0);
    const sub = g.use === 'key' ? `Estimated ${thb(tot)} on your API key.`
      : (() => { const w = g.state.windows.five_hour; const after = g.each[g.fits.at(-1)].after.five_hour; return `Estimated to take your 5-hour limit from ${pct(w ? w.used : 0)} to about ${pct(after)}.`; })();
    toast(n ? (okMsg || `Started ${plural(n, 'highlight job')}`) : 'Nothing new to start', n ? sub : 'It may already be queued.');
    await pollJobs(); return n;
  }
  guardDialog(g); return 0;
}
function guardDialog(g) {
  S.guard = g;
  const rows = Object.keys(g.each).map(p => { const ok = g.fits.includes(p);
    return `<span class="gn" title="${esc(p)}">${esc(base(p))}</span><span class="num">${esc(estText(g, p))}</span><span class="${ok ? 'gok' : 'gno'}">${ok ? 'Fits' : "Doesn't fit"}</span>`; }).join('');
  const alt = g.alt && g.alt.fits.length;
  const when = g.resets ? clockTime(g.resets) : '';
  openDialog(`<div class="dlg-body"><h2>Not enough usage left</h2>
    <p>${esc(g.reason || '')} A run is never started if it could stop halfway.</p>
    <div class="gtable">${rows}</div>
    ${g.use === 'signin' ? `<p class="note">Estimates are on the safe side (90 % of past runs used less).${when ? ` Your limit resets at ${esc(when)}.` : ''}</p>` : ''}</div>
   <div class="dlg-foot gfoot">
    ${g.fits.length ? `<button class="btn primary" data-action="guard-fits">Start ${g.fits.length} that fit${g.fits.length === 1 ? 's' : ''}</button>` : ''}
    ${when ? `<button class="btn ${g.fits.length ? '' : 'primary'}" data-action="guard-hold" title="${g.fits.length ? 'Starts the ones that fit now; the rest start by themselves after the reset' : 'They start by themselves after the reset'}">${g.fits.length ? `Start ${g.fits.length}, queue the rest` : 'Queue'} until ${esc(when)}</button>` : ''}
    ${alt ? `<button class="btn" data-action="guard-key" title="Starts the ones that fit, and the rest on your API key">Rest on API key</button>` : ''}
    <button class="btn" data-action="dlg-close" autofocus>Cancel</button></div>`);
}
/* AI: payment mode, key and sign-in accounts; login states load one by one (claude auth status) */
async function loadAi(checkAuth = true) {
  D.ai = await API().ai_status();
  if (S.page === 'settings') render();
  if (!checkAuth) return;
  D.aiAuth = D.aiAuth || {};
  for (const acc of D.ai.accounts) { D.aiAuth[acc.id] = await API().ai_auth(acc.id); if (S.page === 'settings') render(); }
}
/* after "Sign in": poll that account's login state for up to 3 minutes */
async function waitAiLogin(id) {
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 3000));
    const s = await API().ai_auth(id); D.aiAuth = D.aiAuth || {}; D.aiAuth[id] = s;
    if (S.page === 'settings') render();
    if (s.logged_in) { toast('Signed in', s.email || ''); return; }
  }
}
function uploadDialog(m) {
  const {txt, warn, tagList} = buildDesc(m);
  const short = m.fmt === 'short' && m.len <= 180;
  const prev = (m.youtube || []).slice(-1)[0];
  const tags = tagList.map(t => t.replace(/^#/, '')).join(', ');
  const now = new Date(Date.now() + 3600e3); now.setMinutes(0, 0, 0);
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);
  S.uploadPath = m.path;
  openDialog(`<div class="dlg-body"><h2>Upload to YouTube</h2>
    <p>Everything is filled in from the shorts and the music credit. Check it, then press Upload. ${D.yt && D.yt.channel ? `Channel: <b>${esc(D.yt.channel.title)}</b>.` : ''}</p>
    ${prev ? `<div class="warnbox">${ic('warn')}<span>This video was already uploaded on ${esc(when(prev.uploaded_at))} (<a href="#" data-action="open-url" data-url="${esc(prev.studio)}">open in Studio</a>). Uploading again makes a second copy.</span></div>` : ''}
    ${warn ? `<div class="warnbox">${ic('warn')}<span>${esc(warn)}</span></div>` : ''}
    <div class="form">
     <label>Title <span class="count-hint num" id="tCount"></span><input type="text" id="yTitle" maxlength="100" value="${esc(ytTitle((m.thumb && !m.thumb.old && m.thumb.title) || m.name, m))}"></label>
     ${ideasBox('yTitle')}
     <label>Description <span class="count-hint num" id="dCount"></span><textarea id="yDesc" maxlength="5000" style="min-height:170px">${esc(txt)}</textarea></label>
     <label>Tags (comma separated)<input type="text" id="yTags" value="${esc(tags)}"></label>
     <div class="two"><label>Visibility<select id="yPriv"><option value="private" selected>Private</option><option value="unlisted">Unlisted</option><option value="public">Public</option><option value="scheduled">Scheduled</option></select></label>
      <label id="yWhenWrap" hidden>Publish at (your time)<input type="datetime-local" id="yWhen" value="${local}"></label></div>
     <div class="two"><label>Made for kids<select id="yKids"><option value="0" selected>No, it's not made for kids</option><option value="1">Yes, it's made for kids</option></select></label>
      <label>Category<select disabled><option>Gaming</option></select></label></div>
     <label class="checkline"><input type="checkbox" id="yNotify" checked> Notify subscribers</label>
     ${m.thumb ? `<div class="ythumb ${m.thumb.vertical ? 'vert' : ''}"><img src="${thumbFile(m.thumb.path, m.thumb.v)}" alt=""><label class="checkline"><input type="checkbox" id="yThumb" checked> Use this thumbnail<small class="note">Needs a verified channel (youtube.com/verify).${short && !m.thumb.vertical ? ' This one is 16:9: Make thumbnail again for a vertical one.' : ''}</small></label></div>`
       : `<p class="note" style="margin:0">No thumbnail yet. Use Make thumbnail on the card first if you want one.</p>`}
     ${short ? `<p class="note" style="margin:0">This is vertical and ${dur(m.len)} long, so YouTube shows it as a Short automatically.</p>` : ''}
    </div></div>
    <div class="dlg-foot"><button class="btn primary" data-action="yt-upload">${ic('play')}Upload to YouTube</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
  const upd = () => { $('#tCount').textContent = `${$('#yTitle').value.length}/100`; $('#dCount').textContent = `${$('#yDesc').value.length}/5000`; };
  $('#yTitle').addEventListener('input', upd); $('#yDesc').addEventListener('input', upd); upd();
  loadIdeas('yTitle', m.path, m.fmt);
  $('#yPriv').addEventListener('change', e => { $('#yWhenWrap').hidden = e.target.value !== 'scheduled'; });
}
async function startUpload() {
  const priv = $('#yPriv').value;
  let publishAt = '';
  if (priv === 'scheduled') {
    const d = new Date($('#yWhen').value);
    if (isNaN(d) || d.getTime() < Date.now() + 15 * 60e3) { toast('Pick a time at least 15 minutes from now'); return; }
    publishAt = d.toISOString();
  }
  const r = await API().yt_upload({path: S.uploadPath, title: $('#yTitle').value, description: $('#yDesc').value, tags: $('#yTags').value,
    privacy: priv === 'scheduled' ? 'private' : priv, publish_at: publishAt, made_for_kids: $('#yKids').value === '1', notify: $('#yNotify').checked, thumbnail: !!($('#yThumb') && $('#yThumb').checked)});
  if (!r.ok) { toast("Can't upload yet", r.error); return; }
  closeDialog(); S.jobsOpen = true; S.detail = null; S.detailRec = null;
  toast('Upload started', 'Watch it under Jobs. You can keep using the app.');
  await pollJobs(); render();
}

/* ---------- playbook viewer (read-only; playbooks are changed by asking Claude outside the app) ---------- */
async function openPlaybooks() {
  openDialog(`<div class="dlg-body"><h2>Game playbooks</h2><div class="loading">${ic('loader', 'spin')}Loading…</div></div>`, 'pbview');
  S.pbList = await API().playbooks();
  if (!S.pbSel || !S.pbList.some(p => p.id === S.pbSel)) S.pbSel = S.pbList[0] && S.pbList[0].id;
  renderPlaybook();
}
function renderPlaybook() {
  const list = S.pbList || [], pb = list.find(p => p.id === S.pbSel);
  if (!pb) { openDialog(`<div class="dlg-body"><h2>Game playbooks</h2><p>No playbooks found in the pipeline's games folder.</p></div><div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`, 'pbview'); return; }
  const usedBy = pb.default
    ? (pb.used_by.length ? `Used for ${pb.used_by.map(esc).join(', ')}, which don't have a playbook of their own yet.` : 'Used for any game folder without its own playbook.')
    : `Used for recordings in the ${esc(pb.game)} folder.`;
  openDialog(`<div class="pb">
    <nav class="pb-list" aria-label="Games">${list.map(p => `<button data-action="pb-pick" data-id="${esc(p.id)}" ${p.id === pb.id ? 'aria-current="true"' : ''}>${ic('book')}<span>${esc(p.game)}</span></button>`).join('')}</nav>
    <div class="pb-main" id="pbMain">
      <div class="pb-head"><div><h2>${esc(pb.game)}</h2><p>${usedBy} Last updated ${esc(when(pb.updated))}.</p></div>
        <div class="pb-acts"><button class="btn sm ghost" data-action="pb-reveal">${ic('folder')}Show file</button><button class="iconbtn" data-action="dlg-close" aria-label="Close">${ic('x')}</button></div></div>
      <div class="banner pb-note">${ic('book')}<p>These are the rules the highlight maker follows for this game: what counts as a highlight, how clips are cut and scored, and what to skip. The commands it runs are folded away under <b>Show command</b>. To change anything, ask Claude in the terminal, for example: <i>"Update the ${esc(pb.default ? 'default' : pb.game)} playbook so that…"</i></p></div>
      <div class="pb-toc" id="pbToc"></div>
      <article class="md">${pb.html}</article>
    </div></div>`, 'pbview');
  const md = dlg.querySelector('.md');
  md.querySelectorAll('pre').forEach(pre => {  // commands for the agent: folded by default
    const d = document.createElement('details'); d.className = 'cmd';
    d.innerHTML = '<summary>Show command</summary>'; pre.replaceWith(d); d.appendChild(pre);
  });
  const hs = [...md.querySelectorAll('h2')];
  dlg.querySelector('#pbToc').innerHTML = hs.length > 1 ? hs.map((h, i) => `<button class="chip" data-action="pb-jump" data-i="${i}">${esc(h.textContent)}</button>`).join('') : '';
}

async function copyText(text, el) {
  try { await navigator.clipboard.writeText(text); toast('Copied'); }
  catch (_) {
    const ta = el || Object.assign(document.createElement('textarea'), {value: text});
    if (!el) document.body.appendChild(ta);
    ta.select(); const ok = document.execCommand('copy'); if (!el) ta.remove();
    toast(ok ? 'Copied' : 'Press Ctrl+C to copy the selected text');
  }
}

/* ---------- jobs polling ---------- */
async function pollJobs() {
  let r; try { r = await API().jobs(); } catch (_) { return; }
  D.jobs = DEMO ? [...DEMO_JOBS, ...r.jobs] : r.jobs; D.watch = r.watch;
  const wasRec = D.rec ? D.rec.recording : null, wasPhase = D.rec ? D.rec.phase : '';
  D.rec = r.rec;
  if (wasRec === null && r.rec.recording)  // first check after opening the app
    toast(`Recording in progress: ${r.rec.game}`, `Running for ${recElapsed()}. Stop it with the Stop button or your recorder hotkey.`);
  if (r.rec.phase === 'failed' && wasPhase !== 'failed') toast(wasPhase === 'stopping' ? "Recording didn't stop" : "Recording didn't start", r.rec.error, ['Settings', 'nav', 'settings']);
  let reloadF = wasRec !== null && wasRec !== r.rec.recording, reloadS = false, reloadM = false, jobEnded = false;
  for (const j of D.jobs) {
    const prev = prevJobState.get(j.id);
    if (prev && prev !== j.state) {
      if (['done', 'failed', 'cancelled'].includes(j.state)) { jobEnded = true; if (j.kind === 'highlight') loadUsage(); }
      if (j.state === 'running' && j.kind === 'highlight') reloadF = true;
      if (j.kind === 'thumb' && S.page === 'merged') reloadM = true;
      if (j.state === 'done') {
        if (j.kind === 'highlight') { reloadF = reloadS = true; toast(`${j.title}: ${j.clips != null ? plural(j.clips, 'short') : 'done'}`, 'Highlights are ready.', ['View shorts', 'nav', 'shorts']); }
        else if (j.kind === 'upload') { reloadM = true; toast(j.forced_private ? `Uploaded "${j.title}" as Private` : `Uploaded "${j.title}" to YouTube`, j.forced_private ? 'YouTube kept it private. Publish it in YouTube Studio.' : j.out, ['Show jobs', 'show-jobs']); }
        else { reloadM = reloadS = true; toast(`Merged "${j.title}"`, `Saved to ${D.roots.merged}`, ['Open Merged', 'nav', 'merged']); }
      } else if (j.state === 'failed') { reloadF = true; toast(`${{merge: 'Merge', upload: 'Upload'}[j.kind] || 'Highlight run'} failed: ${j.title}`, String(j.error || '').slice(0, 160), ['Show jobs', 'show-jobs']); }
      else if (j.state === 'cancelled') reloadF = true;
    }
    prevJobState.set(j.id, j.state);
  }
  if (r.music_added && r.music_added.length) {
    await loadMusic();
    const a = r.music_added[0];
    toast(`Added "${a.title}" to your music`, a.credit_state === 'ready' ? 'Credit line filled in from ncs.io.' : 'Add its credit line before using it in a merge.', ['Open library', 'music-lib']);
    if (S.page === 'music' || S.queueOpen) render();
  }
  await Promise.all([reloadF && loadFootage(), reloadS && loadShorts(), reloadM && loadMerged()].filter(Boolean));
  // a stopped recording is the only thing that changes the recording speed: re-measure then.
  // A finished job only re-reads the free space (instant). Nothing at all while recording.
  if (wasRec === true && !r.rec.recording) loadDisk();
  else if (jobEnded && !r.rec.recording) loadDisk(false);
  if (reloadF || reloadS || reloadM) { render(); return; }
  softUpdate();
}
/* update the parts that change every second without rebuilding the page (keeps hover and scroll) */
function softUpdate() {
  renderTop();
  if (S.jobsOpen || S.detailRec) renderFlyout();
  if (S.page === 'footage') {
    for (const r of D.footage) {
      const j = jobFor(r.path); if (!j || j.state !== 'running') continue;
      const card = document.querySelector(`.card[data-id="${r.id}"]`); if (!card) continue;
      const bar = card.querySelector('.progress i'); if (bar) bar.style.width = jobPct(j) + '%'; else return render();
      const p = card.querySelector('.pill'), np = pill(r);
      if (p && p.dataset.html !== np) { p.outerHTML = np; const q = card.querySelector('.pill'); if (q) q.dataset.html = np; }
    }
  }
}

/* ---------- events ---------- */
function setTheme(t) { if (t === 'system') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', t); }
async function playAudio(key, url, info) {
  const a = $('#audio');
  if (S.playing === key) { a.pause(); S.playing = null; render(); return; }
  a.src = url; a.volume = S.musicVol; S.playing = key; S.playingInfo = info || {};
  try { await a.play(); } catch (_) { S.playing = null; toast("Couldn't play that track"); }
  render();
}
/* now-playing bar: play/pause, seek and volume for music previews */
function renderNow() {
  const el = $('#nowplaying'), a = $('#audio'), on = !!S.playing || (!!S.playingInfo && !a.paused);
  el.hidden = !S.playing;
  if (!S.playing) return;
  const i = S.playingInfo || {};
  el.innerHTML = `<button class="playbtn on" data-action="np-toggle" aria-label="${a.paused ? 'Play' : 'Pause'}">${a.paused ? ic('play') : ic('pause')}</button>
    <div class="np-t"><b title="${esc(i.title || '')}">${esc(i.title || 'Preview')}</b><span>${esc(i.artist || '')}</span></div>
    <span class="num np-time" id="npTime">0:00</span><input type="range" id="npSeek" min="0" max="1000" value="0" aria-label="Position">
    <label class="np-vol" title="Volume">${ic('music')}<input type="range" id="npVol" min="0" max="100" value="${Math.round(S.musicVol * 100)}" aria-label="Volume"><span class="num" id="npVolTxt">${Math.round(S.musicVol * 100)}%</span></label>
    <button class="iconbtn" data-action="np-stop" aria-label="Stop">${ic('x')}</button>`;
  updateNow();
}
function updateNow() {
  const a = $('#audio'), s = $('#npSeek'), tm = $('#npTime'); if (!s) return;
  if (a.duration && !s.matches(':active')) s.value = Math.round(a.currentTime / a.duration * 1000);
  tm.textContent = `${dur(a.currentTime)} / ${a.duration ? dur(a.duration) : '-:--'}`;
}
$('#audio').addEventListener('timeupdate', updateNow);
$('#audio').addEventListener('ended', () => { S.playing = null; render(); });
document.addEventListener('input', e => {
  if (e.target.id === 'npVol' || e.target.id === 'afVol') {   // one listening volume for the player bar and the auto-fill preview
    S.musicVol = +e.target.value / 100; $('#audio').volume = S.musicVol; lsSet('musicVol', S.musicVol);
    if (S.af && S.af.au) S.af.au.el.volume = S.musicVol;
    for (const id of ['npVolTxt', 'afVolTxt']) { const el = document.getElementById(id); if (el) el.textContent = e.target.value + '%'; }
  }
  if (e.target.id === 'npSeek') { const a = $('#audio'); if (a.duration) a.currentTime = +e.target.value / 1000 * a.duration; }
});

document.addEventListener('click', async e => {
  const t = e.target.closest('[data-action]'); if (!t) return;
  const a = t.dataset.action, id = t.dataset.id, kind = t.dataset.kind;
  switch (a) {
    case 'nav': S.page = t.dataset.page; S.q = ''; S.detail = null; S.detailRec = null; S.jobsOpen = false; $('#toastHost').innerHTML = ''; closeDialog();
      if (S.page === 'shorts' && !S.queueOpen && S.queue.length) S.queueOpen = true;
      if (S.page === 'music' && S.musicTab === 'ncs' && !S.ncsItems) ncsLoad();
      API().settings_set({last_page: S.page}); render(); $('#main').scrollTop = 0; break;
    case 'toggle-queue': S.queueOpen = !S.queueOpen; render(); break;
    case 'toggle-jobs': S.jobsOpen = !S.jobsOpen; if (S.jobsOpen) S.jobDays = 0; render(); break;
    case 'more-logs': S.jobDays = (S.jobDays || 0) + 1; renderJobs(); break;
    case 'show-jobs': S.jobsOpen = true; S.detail = null; $('#toastHost').innerHTML = ''; render(); break;
    case 'clear-jobs': await API().clear_jobs(); await pollJobs(); render(); break;
    case 'view': S.view = t.dataset.view; lsSet('view', S.view); render(); break;
    case 'refresh': t.disabled = true; await Promise.all([loadFootage(), loadShorts(), loadMerged(), loadMusic(), loadDisk(false)]); render(); toast('Folders scanned again'); break;
    case 'collapse': { const g = t.dataset.g; S.collapsed.has(g) ? S.collapsed.delete(g) : S.collapsed.add(g); saveCollapsed(); render(); break; }
    case 'fav': { e.stopPropagation(); const c = clipById.get(id); if (!c) break; await setFav([c], !c.fav); break; }
    case 'fav-sel': await setFav([...S.sel.shorts].map(i => clipById.get(i)).filter(Boolean), t.dataset.on === '1'); break;
    case 'fav-only': S.favOnly = !S.favOnly; lsSet('favOnly', S.favOnly); render(); $('#main').scrollTop = 0; break;
    case 'check': { e.stopPropagation(); const s = S.sel[kind]; s.has(id) ? s.delete(id) : s.add(id); render(); break; }
    case 'card': { const r = recById.get(id); if (!r) break;
      if (e.ctrlKey || e.shiftKey || e.metaKey) {  // Ctrl+click selects, like Explorer
        if (!selectable(r)) { toast(effStatus(r) === 'recording' ? 'This file is still being recorded' : 'This recording is being processed', 'Wait for it to finish before selecting it.'); break; }
        const s = S.sel.footage; s.has(id) ? s.delete(id) : s.add(id); render(); break;
      }
      S.detailRec = id; S.detail = null; S.jobsOpen = false; render(); break; }
    case 'open-clip':
      if (e.ctrlKey || e.shiftKey || e.metaKey) { const s = S.sel.shorts; s.has(id) ? s.delete(id) : s.add(id); render(); break; }
      S.detail = id; S.detailRec = null; S.jobsOpen = false; render(); break;
    case 'score-step': { const c = clipById.get(id); if (!c) break; const p = scoreParts(c), k = t.dataset.k;
      p[k] = Math.max(0, Math.min(10, p[k] + +t.dataset.d)); await saveScore(c, p); break; }
    case 'score-reset': { const c = clipById.get(id); if (c) await saveScore(c, null); break; }
    case 'close-detail': S.detail = null; S.detailRec = null; render(); break;
    case 'view-set': { const set = D.sets.find(s => s.id === id); if (!set) break;
      S.page = 'shorts'; S.detailRec = null; S.q = ''; S.minScore = 0; S.collapsed.delete('s:' + set.game); S.collapsed.delete('r:' + set.id); saveCollapsed();
      render(); const el = document.querySelector(`[data-set-id="${set.id}"]`); if (el) el.scrollIntoView({block: 'start'}); break; }
    case 'make-one': { await startHighlights([t.dataset.p], 'Started a highlight job'); render(); break; }
    case 'del-rec-one': deleteDialog('footage', [recById.get(id)].filter(Boolean)); break;
    case 'collapse-sets': { const sets = D.sets.filter(s => s.game === t.dataset.g);
      sets.forEach(s => t.dataset.mode === 'collapse' ? S.collapsed.add('r:' + s.id) : S.collapsed.delete('r:' + s.id)); saveCollapsed(); render(); break; }
    case 'open-url': e.preventDefault(); API().open_url(t.dataset.url); break;
    case 'rec-toggle': {
      t.disabled = true;
      const r = await API().rec_toggle();
      if (!r.ok) { t.disabled = false; toast("Can't control recording", r.error, ['Settings', 'nav', 'settings']); break; }
      await pollJobs(); break; }
    case 'yt-signin': { t.disabled = true; toast('Finish signing in in your browser', 'Choose your channel\'s Google account, then Advanced → Go to Content Studio.');
      const r = await API().yt_sign_in(); await refreshYt();
      toast(r.ok && D.yt.signed_in ? `Signed in as ${D.yt.channel.title}` : "Sign-in didn't finish", r.ok ? (D.yt.error || '') : r.error);
      render(); break; }
    case 'yt-app-client': await API().yt_use_app_client(); await refreshYt(); toast("Using the app's YouTube sign-in", 'Sign in again with Google.'); render(); break;
    case 'yt-signout': await API().yt_sign_out(); await refreshYt(); toast('Signed out of YouTube'); render(); break;
    case 'ai-mode': D.ai = await API().ai_set({ai_mode: t.dataset.v}); loadUsage(); render(); break;
    case 'ai-account': D.ai = await API().ai_set({ai_account: t.dataset.id}); render(); break;
    case 'rec-recorder': { D.recInfo = await API().rec_set_recorder(t.dataset.v); const i = await API().init(); S.settings = i.settings; render(); break; }
    case 'rec-use-output': { const out = await API().rec_use_output(); if (out) { const i = await API().init(); S.settings = i.settings; toast('Recordings folder changed', 'Restart Content Studio to use ' + out + '.'); render(); } break; }
    case 'open-update': if (D.update && D.update.url) API().open_url(D.update.url); break;
    case 'setup-recheck': D.setupItems = null; render(); D.setupItems = await API().setup_check(); render(); break;
    case 'setup-done': S.setup = false; S.settings.setup_done = true; API().settings_set({setup_done: true}); render(); break;
    case 'g-refresh': { const on = S.settings.guard_refresh === false; S.settings.guard_refresh = on; await API().guard_set({guard_refresh: on}); render(); break; }
    case 'ai-fallback': D.ai = await API().ai_set({ai_key_fallback: !D.ai.fallback}); render(); break;
    case 'ai-key-save': { const v = ($('#aiKey') || {}).value || ''; if (!v.trim()) { toast('Paste a key first'); break; }
      t.disabled = true; const r = await API().ai_set_key(v); t.disabled = false;
      if (!r.ok) { toast("Key not saved", r.error); break; }
      D.ai = r.status; toast('API key saved', 'Anthropic accepted it.'); render(); break; }
    case 'ai-key-test': { t.disabled = true; const r = await API().ai_test_key(); t.disabled = false; toast(r.ok ? 'The key works' : 'The key failed', r.ok ? '' : r.error); break; }
    case 'ai-key-clear': { const r = await API().ai_set_key(''); if (r.ok) { D.ai = r.status; toast('API key removed'); render(); } break; }
    case 'ai-login': await API().ai_login(t.dataset.id); toast('Sign-in opened', 'Finish it in the browser. If a window asks for a code, paste it there.'); waitAiLogin(t.dataset.id); break;
    case 'ai-acc-add': { const name = (($('#aiAccName') || {}).value || '').trim(); if (!name) { toast('Give the account a name first'); break; }
      const r = await API().ai_add_account(name); D.ai = r.status; render();
      toast('Sign-in opened', 'Sign in with the other account in the browser.'); waitAiLogin(r.id); break; }
    case 'ai-acc-remove': { const r = await API().ai_remove_account(t.dataset.id); if (r.ok) { D.ai = r.status; toast('Account removed'); render(); } else toast("Couldn't remove it", r.error); break; }
    case 'use-idea': { const inp = document.getElementById(t.dataset.for); if (!inp) break;
      const um = t.dataset.for === 'yTitle' && D.merged.find(x => x.path === S.uploadPath);
      inp.value = um ? ytTitle(t.textContent, um) : t.textContent; inp.dispatchEvent(new Event('input', {bubbles: true})); inp.focus(); break; }
    case 'more-ideas': { const st = IDEAS[t.dataset.for]; if (st) loadIdeas(t.dataset.for, st.path, st.fmt, true); break; }
    case 'thumb-open': { const m = D.merged.find(x => x.id === id); if (m) thumbDialog(m); break; }
    case 'thumb-open-p': { const p = t.dataset.p || S.lastThumb; if (!p) break; S.page = 'merged'; S.jobsOpen = false; $('#toastHost').innerHTML = ''; await reopenThumb(p); break; }
    case 'thumb-pick': if (S.th) { S.th.pick = +t.dataset.n; thPreview(S.th.pick); } break;
    case 'thumb-at': if (S.th) thFrameAt(parseAt($('#thAt')?.value)); break;
    case 'thumb-at-nudge': if (S.th) {   // step from the typed time (or the picked time frame)
      const cur = parseAt($('#thAt')?.value), base = cur >= 0 ? cur : (S.th.cands.find(c => c.n === S.th.pick) || {}).at;
      if (base != null && base >= 0) thFrameAt(Math.max(0, Math.round((base + +t.dataset.d) * 10) / 10)); else thFrameAt(NaN);
    } break;
    case 'thumb-layout': if (S.th) { S.th.layout = t.dataset.v; thUpdate(); } break;
    case 'thumb-save': { const th = S.th; if (!th) break; t.disabled = true;
      const r = await API().thumb_save(th.path, th.pick, th.layout, th.title);
      if (!r.ok) { t.disabled = false; toast("Couldn't save the thumbnail", r.error); break; }
      closeDialog(); S.th = null; await loadMerged(); render();
      toast('Thumbnail saved', `Frame ${th.pick}, ${thLabel(th.layout)}. The YouTube upload uses it.`); break; }
    case 'upload-yt': { const m = D.merged.find(x => x.id === id); if (!m) break; t.disabled = true; await refreshYt();
      if (!D.yt.signed_in && D.yt.client) {  // set up before but the sign-in expired (Testing mode: weekly): sign in, then continue
        toast('Signing in to YouTube', 'Finish in your browser. The upload form opens right after.');
        const r = await API().yt_sign_in(); await refreshYt();
        if (!r.ok) toast("Sign-in didn't finish", r.error);
      }
      t.disabled = false;
      if (D.yt.signed_in) uploadDialog(m); else if (!D.yt.client) toast("YouTube upload isn't available in this copy of Content Studio."); break; }
    case 'yt-upload': startUpload(); break;
    case 'fs-enter': enterTheater(t.closest('.vwrap')); break;
    case 'fs-exit': exitTheater(); break;
    case 'playbooks': openPlaybooks(); break;
    case 'pb-pick': S.pbSel = t.dataset.id; renderPlaybook(); break;
    case 'pb-jump': { const hs = dlg.querySelectorAll('.md h2'); const h = hs[+t.dataset.i]; if (h) h.scrollIntoView({block: 'start', behavior: 'smooth'}); break; }
    case 'pb-reveal': { const pb = (S.pbList || []).find(p => p.id === S.pbSel); if (pb) API().reveal_playbook(pb.file); break; }
    case 'sel-group': { const rs = D.footage.filter(r => r.game === t.dataset.g && selectable(r) && (t.dataset.mode === 'all' || runnable(r)));
      const all = rs.length && rs.every(r => S.sel.footage.has(r.id)); rs.forEach(r => all ? S.sel.footage.delete(r.id) : S.sel.footage.add(r.id)); render(); break; }
    case 'sel-set': { const s = D.sets.find(x => x.id === id); if (!s) break; const all = s.clips.every(c => S.sel.shorts.has(c.id)); s.clips.forEach(c => all ? S.sel.shorts.delete(c.id) : S.sel.shorts.add(c.id)); render(); break; }
    case 'clear': S.sel[kind].clear(); render(); break;
    case 'make': { const rs = [...S.sel.footage].map(i => recById.get(i)).filter(r => r && runnable(r));
      const n = await startHighlights(rs.map(r => r.path)); S.sel.footage.clear();
      S.jobsOpen = !!n; render(); break; }
    case 'rerun': {
      const info = await API().rerun_info(t.dataset.p);
      if (!info.ok) { toast("Can't rerun", info.error); break; }
      S.pendingRerun = t.dataset.p;
      const list = info.folders.map(f => `<div><span title="${esc(f)}">${esc(f.replace(D.roots.highlights + '\\', ''))}</span></div>`).join('');
      openDialog(`<div class="dlg-body"><h2>Rerun highlights?</h2>
        <p>The ${plural(info.shorts, 'short')} made from this recording (${size(info.size)}) go to the Recycle Bin, then a new highlight run starts and makes fresh ones.</p>
        ${list ? `<div class="dlg-list">${list}</div>` : ''}
        <div class="warnbox">${ic('warn')}<span>${info.merged.length ? `${plural(info.merged.length, 'merged video')} used these shorts (${esc(info.merged.slice(0, 3).join(', '))}${info.merged.length > 3 ? '…' : ''}). The merged videos stay, but Merge again won't find the old shorts. ` : ''}Edits you made to the old shorts' titles or text are lost. You can restore them from the Recycle Bin.</span></div></div>
       <div class="dlg-foot"><button class="btn danger-solid" data-action="confirm-rerun">Delete old shorts and rerun</button><button class="btn" data-action="dlg-close" autofocus>Cancel</button></div>`);
      break; }
    case 'confirm-rerun': {
      const p = S.pendingRerun; closeDialog(); if (!p) break;
      const r = await API().rerun_highlights(p);
      if (!r.ok) { toast("Can't rerun", r.error); break; }
      toast('Rerunning highlights', `${plural(r.removed, 'old short')} moved to the Recycle Bin. Follow the new run under Jobs.`, ['Show jobs', 'show-jobs']);
      await Promise.all([loadShorts(), loadFootage()]); await pollJobs(); render(); break; }
    case 'retry': { await startHighlights([t.dataset.p], 'Retrying'); render(); break; }
    case 'retry-job': { const r = await API().retry_job(t.dataset.id);
      if (!r.ok) { toast("Can't retry", r.error); break; }
      toast('Retrying', 'Same settings as before. Follow it under Jobs.'); await pollJobs(); render(); break; }
    case 'release': { await API().release_job(t.dataset.id); toast('Checking again', 'It starts if the estimate now fits.'); await pollJobs(); render(); break; }
    case 'guard-fits': case 'guard-hold': case 'guard-key': { const g = S.guard; if (!g) break; closeDialog();
      let n = 0;
      if (g.fits.length) n += await API().make_highlights(g.fits, {use: g.use});
      if (a === 'guard-hold') n += await API().make_highlights(g.blocked, {use: g.use, hold: g.blocked, until: g.resets, reason: g.reason});
      if (a === 'guard-key') n += await API().make_highlights(g.alt.fits, {use: 'key'});
      toast(n ? `Queued ${plural(n, 'highlight job')}` : 'Nothing new to start', a === 'guard-hold' ? `The rest start by themselves after ${clockTime(g.resets)}.` : '');
      S.jobsOpen = !!n; await pollJobs(); render(); break; }
    case 'cancel': await API().cancel_job(id); toast('Stopping the job', 'A stopped highlight run is marked failed. Use Retry to run it again.'); await pollJobs(); render(); break;
    case 'del-footage': deleteDialog('footage', [...S.sel.footage].map(i => recById.get(i)).filter(Boolean)); break;
    case 'del-shorts': deleteDialog('shorts', [...S.sel.shorts].map(i => clipById.get(i)).filter(Boolean)); break;
    case 'del-one': deleteDialog('shorts', [clipById.get(id)].filter(Boolean)); break;
    case 'del-merged': deleteDialog('merged', [D.merged.find(m => m.id === id)].filter(Boolean)); break;
    case 'del-tracks': deleteDialog('music', [...S.sel.music].map(i => D.tracks.find(x => x.id === i)).filter(Boolean)); break;
    case 'confirm-del': await doDelete(); break;
    case 'dlg-close': closeDialog(); break;
    case 'add-queue': { const add = [...S.sel.shorts].map(i => clipById.get(i)).filter(c => c && !S.queue.some(p => p.toLowerCase() === c.path.toLowerCase()));
      S.queue.push(...add.map(c => c.path)); S.sel.shorts.clear(); S.queueOpen = true; saveQueue(); render(); toast(`Added ${add.length} to the merge queue`, 'Drag them in the queue to change the order.'); break; }
    case 'add-one': if (!S.queue.some(p => p.toLowerCase() === t.dataset.p.toLowerCase())) S.queue.push(t.dataset.p); S.queueOpen = true; saveQueue(); render(); break;
    case 'q-remove': S.queue = S.queue.filter(p => p.toLowerCase() !== t.dataset.p.toLowerCase()); saveQueue(); render(); break;
    case 'q-play': S.qPlay = S.qPlay === t.dataset.p ? null : t.dataset.p; renderQueue(); break;
    case 'q-clear': S.queue = []; saveQueue(); linkSavedQ(null); render(); break;
    case 'sq-dialog': S.sqConfirm = S.sqRename = null; queuesDialog(); break;
    case 'sq-save': case 'sq-update': case 'sq-update-cur': case 'sq-open': case 'sq-open-yes': case 'sq-del': case 'sq-del-yes':
    case 'sq-rename': case 'sq-rename-save': case 'sq-cancel': case 'sq-unlink': sqAction(a, id); break;
    case 'fmt': S.merge.fmt = t.dataset.v; saveMergeOpts(); render(); break;
    case 'hq': S.merge.hq = !S.merge.hq; saveMergeOpts(); render(); break;
    case 'af-open': afOpen(); break;
    case 'af-play-sec': { if (!S.af) break;
      const au = S.af.au, r = S.af.step === 2 && S.af.res;
      if (au && !au.el.paused) afAudioStop();
      else if (r) afAudioPlay(r.music, r.music_start, r.music_end);
      else if (S.af.music) afAudioPlay(S.af.music, 0, null);
      break; }
    case 'af-seek': { if (afDragged) { afDragged = false; break; } const b = t.getBoundingClientRect(), L = +t.dataset.len;
      const at = Math.max(0, Math.min(L - 0.5, (e.clientX - b.left) / b.width * L));
      afAudioPlay(t.dataset.track, at, null); break; }
    case 'af-fmt': if (S.af) { S.af.fmt = t.dataset.v; afRender(); } break;
    case 'af-group': if (S.af) { S.af.grouping = t.dataset.v; lsSet('afGrouping', S.af.grouping); afRender(); } break;
    case 'af-gen': if (S.af) { const L = $('#afLen'); if (L) S.af.length = Math.max(15, Math.min(180, +L.value || 60)); S.af.seed = 1; S.af.section = 0; S.af.anchor = null; S.af.excl = []; afGenerate(); } break;
    case 'af-back': if (S.af) { S.af.step = 1; S.af.playing = null; S.af.error = ''; afRender(); } break;
    case 'af-again': if (S.af) { S.af.seed++; afGenerate(); } break;
    case 'af-section': if (S.af && S.af.res) { S.af.section = (S.af.section + 1) % S.af.res.sections; S.af.anchor = null; afGenerate(); } break;
    case 'af-swap': if (S.af && S.af.res) afRefit(+t.dataset.i, true); break;
    case 'af-drop': if (S.af && S.af.res) afRefit(+t.dataset.i, false); break;
    case 'af-play': if (S.af) { const i = +t.dataset.i; S.af.playing = S.af.playing === i ? null : i; afRender();
      const row = dlg.querySelectorAll('.aflist .afrow')[i]; if (row && S.af.playing === i) row.scrollIntoView({block: 'nearest'}); } break;
    case 'af-add': afApply(false); break;
    case 'af-merge': afApply(true); break;
    case 'ms-clear': setMusicStart(null); render(); break;
    case 'preview': previewDialog(); break;
    case 'merge': doMerge(); break;
    case 'merge-preview': doMerge(S.previewMusic); break;
    case 'split-open': { const c = clipById.get(id); if (c) splitDialog(c); break; }
    case 'split-play': splitPlay(+t.dataset.i); break;
    case 'split-make': splitMake(); break;
    case 'fit-open': fitDialog(); break;
    case 'fit-use': { const m = S.pvFit && S.pvFit.music, sh = S.merge.music === 'any';
      if (applyFitOrder()) { closeDialog(); const t = trackOfPath(m); toast('Queue reordered to the music', sh && m ? `Music is now ${t ? trackLabel(t) : base(m)}, the track it was fitted to.` : ''); } break; }
    case 'fit-merge': { const m = S.pvFit && S.pvFit.music; if (applyFitOrder()) doMerge(m); break; }
    case 'ms-open': { const m = D.merged.find(x => x.id === id); if (m) msDialog(m); break; }
    case 'ms-count': if (S.ms) { const L = $('#msLen'), M = $('#msMusic'); if (L) S.ms.length = Math.max(15, Math.min(60, +L.value || 60)); if (M) S.ms.music = M.value; S.ms.count = +t.dataset.v; msRender(); } break;
    case 'ms-plan': if (S.ms) { S.ms.seed = 1; msPlan(); } break;
    case 'ms-back': if (S.ms) { S.ms.step = 1; S.ms.error = ''; msRender(); } break;
    case 'ms-redo': msRedo(+t.dataset.i); break;
    case 'ms-del': if (S.ms && S.ms.res && S.ms.res.plans.length > 1) { S.ms.res.plans.splice(+t.dataset.i, 1); msRender(); } break;
    case 'ms-make': msMake(); break;
    case 'remerge': { const m = D.merged.find(x => x.id === id); const ok = m.clips.filter(p => clipOfPath(p));
      S.queue = ok; S.merge.fmt = m.fmt; S.merge.name = nextVersion(m.name); saveQueue(); S.page = 'shorts'; S.queueOpen = true; render();
      toast(`Loaded ${plural(ok.length, 'short')} from "${m.name}" into the queue`, ok.length < m.clips.length ? `${m.clips.length - ok.length} no longer exist.` : 'Change the order or settings, then merge.'); break; }
    case 'play-merged': { const m = D.merged.find(x => x.id === id); if (m) playerDialog(m.name, m.path, m.fmt === 'short'); break; }
    case 'reveal': API().reveal(t.dataset.p); break;
    case 'open-folder': API().open_folder(t.dataset.k); break;
    case 'pick-folder': { const r = await API().pick_folder(t.dataset.k); if (r) { const init = await API().init(); D.roots = init.roots; S.settings = init.settings; await Promise.all([loadMerged(), loadMusic()]); render(); } break; }
    case 'copy': { const c = clipById.get(S.detail); if (c) copyText({title: c.title, desc: c.desc, tags: c.tags, hook: c.hook}[t.dataset.k] || ''); break; }
    case 'desc': { const m = D.merged.find(x => x.id === id); if (m) descDialog(m); break; }
    case 'copy-desc': copyText($('#descTxt').value, $('#descTxt')); break;
    case 'theme': S.settings.theme = t.dataset.v; setTheme(t.dataset.v); API().settings_set({theme: t.dataset.v}); render(); break;
    case 'set-watch': S.settings.watch_downloads = !S.settings.watch_downloads; API().settings_set({watch_downloads: S.settings.watch_downloads}); render(); break;
    case 'music-tab': S.musicTab = t.dataset.v; if (S.musicTab === 'ncs' && !S.ncsItems) ncsLoad(); render(); break;
    case 'music-lib': S.page = 'music'; S.musicTab = 'library'; $('#toastHost').innerHTML = ''; render(); break;
    case 'track-check': { const s = S.sel.music; s.has(id) ? s.delete(id) : s.add(id); render(); break; }
    case 'play-local': { const tr = D.tracks.find(x => x.id === id); if (tr) playAudio(tr.path, mediaUrl(tr.path), {title: tr.title || tr.file, artist: tr.artist}); break; }
    case 'np-toggle': { const a = $('#audio'); if (a.paused) a.play().catch(() => {}); else a.pause(); setTimeout(renderNow, 50); break; }
    case 'np-stop': $('#audio').pause(); S.playing = null; render(); break;
    case 'play-ncs': { const slug = t.dataset.slug, key = 'ncs:' + slug;
      if (S.playing === key) { playAudio(key); break; }
      t.disabled = true; const info = await API().ncs_track(slug); t.disabled = false;
      const n = (S.ncsItems || []).find(x => x.slug === slug) || {};
      if (info.ok && info.preview) playAudio(key, info.preview, {title: n.title, artist: n.artist}); else toast('No preview for this track', info.error || ''); break; }
    case 'ncs-search': S.ncsQ = ($('#ncsQ') || {}).value || ''; ncsSearch(); break;
    case 'ncs-mode': if (S.ncsMode !== t.dataset.v) { S.ncsMode = t.dataset.v; lsSet('ncsMode', S.ncsMode); S.ncsItems = null; ncsLoad(); } break;
    case 'ncs-foryou': ncsForYou(); break;
    case 'ncs-pl-open': { const pl = (S.ncsPls || []).find(x => x.slug === t.dataset.slug); S.ncsPl = {slug: t.dataset.slug, title: pl ? pl.title : '', total: 0}; S.ncsItems = null; ncsOpenPl(); break; }
    case 'ncs-pl-back': S.ncsPl = null; S.ncsItems = null; S.genre = 'all'; render(); window.scrollTo && window.scrollTo(0, 0); break;
    case 'get-ncs': { const n = (S.ncsItems || []).find(x => x.slug === t.dataset.slug); if (!n) break;
      if (!S.settings.watch_downloads) toast('Adding from Downloads is off', 'Turn it on in Settings, or import the file yourself after downloading.');
      await API().ncs_get(n); toast(`Opened "${n.title}" on ncs.io`, 'Click Download on that page. Studio adds the file when it lands in Downloads.'); await pollJobs(); render(); break; }
    case 'ncs-cancel': await API().ncs_cancel(t.dataset.slug); toast('Stopped waiting for that download', 'If you download it later, import it from Other sources.'); await pollJobs(); render(); break;
    case 'goto-ncs': S.musicTab = 'ncs'; S.ncsMode = 'search'; S.ncsQ = t.dataset.q || ''; ncsSearch(); break;
    case 'lookup': { S.link = ($('#linkIn') || {}).value || ''; if (!S.link.trim()) { toast('Paste a video link first'); break; }
      S.lookupBusy = true; render(); S.lookup = await API().check_link(S.link); S.lookupBusy = false; render(); break; }
    case 'open-ytal': await API().open_ytal(); toast("Opened YouTube Studio's Audio Library", 'Music you download there in the next 30 minutes is added here.'); await pollJobs(); render(); break;
    case 'import': { const added = await API().music_import(); if (!added || !added.length) break; await loadMusic(); S.musicTab = 'library'; render();
      toast(`Imported ${plural(added.length, 'track')}`); const first = added.find(x => x.credit_state === 'missing'); if (first) { const tr = D.tracks.find(x => x.file === first.file); if (tr) creditDialog(tr); } break; }
    case 'credit': { const tr = D.tracks.find(x => x.id === id); if (tr) creditDialog(tr); break; }
    case 'del-track': { const tr = D.tracks.find(x => x.id === id); if (tr) deleteDialog('music', [tr]); break; }
    case 'credit-save': { const none = $('#cNone').checked, text = $('#cText').value.trim();
      await API().music_save(S.creditFile, $('#cTitle').value.trim(), $('#cArtist').value.trim(), $('#cSource').value, text, none);
      closeDialog(); await loadMusic(); render(); toast(!none && !text ? 'Saved without a credit line' : 'Credit saved', !none && !text ? "This track can't be used in merges until it has one." : ''); break; }
    case 'toast-x': $('#toastHost').innerHTML = ''; break;
  }
});
function ncsLoad() { return S.ncsMode === 'foryou' ? ncsForYou() : S.ncsMode === 'playlists' ? (S.ncsPl ? ncsOpenPl() : ncsPlaylists()) : ncsSearch(); }
function ncsSortSel() {
  return `<select class="select" id="ncsSort" aria-label="Sort" title="Most like my library: sorted by how close each track's genre, mood, BPM and energy are to your library"><option value="ncs" ${S.ncsSort !== 'like' ? 'selected' : ''}>NCS order</option><option value="like" ${S.ncsSort === 'like' ? 'selected' : ''}>Most like my library</option></select>`;
}
async function ncsPlaylists() {
  if (S.ncsPls) { render(); return; }
  S.ncsLoading = true; S.ncsError = ''; render();
  const r = await API().ncs_playlists();
  S.ncsLoading = false; if (r.ok) S.ncsPls = r.items; else { S.ncsError = r.error; S.ncsPls = null; }
  render();
}
async function ncsOpenPl() {
  const pl = S.ncsPl; if (!pl) return;
  S.ncsLoading = true; S.ncsError = ''; render();
  const r = await API().ncs_playlist(pl.slug, S.ncsSort === 'like');
  if (S.ncsPl !== pl) return;      // went back meanwhile
  S.ncsLoading = false;
  if (r.ok) { S.ncsItems = r.items; pl.title = r.title || pl.title; pl.total = r.total; S.genre = 'all'; } else { S.ncsError = r.error; S.ncsItems = []; }
  render();
}
async function ncsForYou() {
  S.ncsLoading = true; S.ncsError = ''; render();
  const r = await API().ncs_for_you();
  S.ncsLoading = false;
  if (r.ok) { S.ncsItems = r.items; S.ncsProfile = r.profile; S.genre = 'all'; } else { S.ncsError = r.error; S.ncsItems = []; }
  render();
}
async function ncsSearch() {
  S.ncsLoading = true; S.ncsError = ''; render();
  const r = await API().ncs_search(S.ncsQ, S.ncsSort === 'like');
  S.ncsLoading = false; if (r.ok) { S.ncsItems = r.items; S.genre = 'all'; } else { S.ncsError = r.error; S.ncsItems = S.ncsItems || []; }
  render();
}
async function setFav(clips, on) {
  if (!clips.length) return;
  const was = clips.map(c => c.fav);
  clips.forEach(c => { c.fav = on; }); render();  // show it right away, then save
  try { await API().set_favorite(clips.map(c => c.path), on); }
  catch (err) { clips.forEach((c, i) => { c.fav = was[i]; }); render(); toast('Favorites were not saved', String(err).slice(0, 160)); return; }
  if (clips.length > 1) toast(on ? `Added ${plural(clips.length, 'short')} to favorites` : `Removed ${plural(clips.length, 'short')} from favorites`);
}
document.addEventListener('dblclick', e => {
  const c = e.target.closest('.card'); if (!c || e.target.closest('.chk,.fav')) return;
  if (c.dataset.kind === 'footage') { const r = recById.get(c.dataset.id); if (r) playerDialog(r.file, r.path, false); }
  if (c.dataset.kind === 'shorts') { const x = clipById.get(c.dataset.id); if (x) playerDialog(x.title, x.path, false); }
});
document.addEventListener('input', e => {
  if (e.target.id === 'q') { S.q = e.target.value; const pos = e.target.selectionStart; render(); const q = $('#q'); if (q) { q.focus(); q.setSelectionRange(pos, pos); } }
  if (e.target.id === 'outName') S.merge.name = e.target.value;
  if (e.target.id === 'thTitle' && S.th) { S.th.title = e.target.value; const c = $('#thCount'); if (c) c.textContent = `${S.th.title.length}/100`; thUpdate(); }
  if (e.target.id === 'ovol') { S.merge.ovol = +e.target.value; $('#ovolTxt').textContent = e.target.value + '%'; volSum(); }
  if (e.target.id === 'mvol') { S.merge.mvol = +e.target.value; $('#mvolTxt').textContent = e.target.value + '%'; volSum(); }
  if (e.target.id === 'linkIn') S.link = e.target.value;
  if (e.target.id === 'ncsQ') S.ncsQ = e.target.value;
});
document.addEventListener('keydown', e => {
  if (e.target.id === 'recKey') {
    e.preventDefault();
    const k = e.key.length === 1 ? e.key.toUpperCase() : e.key;
    if (!/^[A-Z0-9]$|^F\d{1,2}$/.test(k)) return;
    const hk = [e.ctrlKey && 'Ctrl', e.shiftKey && 'Shift', e.altKey && 'Alt', e.metaKey && 'Win', k].filter(Boolean).join('+');
    e.target.value = hk; S.settings.rec_hotkey = hk; API().settings_set({rec_hotkey: hk});
    if (D.rec) D.rec.hotkey = hk; renderRec(); toast('Record hotkey saved', hk); return;
  }
  if (theaterEl && e.key === 'Escape') { e.preventDefault(); exitTheater(); return; }
  if (e.target.id === 'ncsQ' && e.key === 'Enter') { ncsSearch(); return; }
  if (e.target.id === 'thAt' && e.key === 'Enter') { e.preventDefault(); thFrameAt(parseAt(e.target.value)); return; }
  if (e.target.id === 'linkIn' && e.key === 'Enter') { document.querySelector('[data-action="lookup"]')?.click(); return; }
  if (e.target.matches('input,select,textarea') || dlg.open) return;
  if (e.key === 'Escape') {  // closes the Jobs popup first, then the details panel
    if (S.jobsOpen) { S.jobsOpen = false; render(); } else if (S.detail || S.detailRec) { S.detail = null; S.detailRec = null; render(); }
  }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'a' && (S.page === 'footage' || S.page === 'shorts')) {
    e.preventDefault();
    if (S.page === 'footage') filteredRecs().filter(selectable).forEach(r => S.sel.footage.add(r.id)); else D.sets.forEach(s => s.clips.forEach(c => S.sel.shorts.add(c.id)));
    render();
  }
  if (e.key === 'Delete') {
    if (S.page === 'footage' && S.sel.footage.size) document.querySelector('[data-action="del-footage"]')?.click();
    if (S.page === 'shorts' && S.sel.shorts.size) document.querySelector('[data-action="del-shorts"]')?.click();
  }
});
document.addEventListener('change', e => {
  const id = e.target.id;
  if (id === 'statusSel') { S.status = e.target.value; render(); }
  if (id === 'sortSel') { S.sort = e.target.value; lsSet('sort', S.sort); render(); }
  if (id === 'minScore') { S.minScore = +e.target.value; render(); }
  if (id === 'styleSel') { S.merge.style = e.target.value; saveMergeOpts(); }
  if (id === 'ncsSort') { S.ncsSort = e.target.value; lsSet('ncsSort', S.ncsSort); if (S.ncsMode === 'playlists' && S.ncsPl) ncsOpenPl(); else ncsSearch(); }
  if (id === 'introSel') { S.merge.intro = e.target.value; saveMergeOpts(); }
  if (id === 'outroSel') { S.merge.outro = e.target.value; saveMergeOpts(); }
  if (id === 'musicSel') { S.merge.music = e.target.value; saveMergeOpts(); if (S.merge.musicStartFor && S.merge.musicStartFor !== S.merge.music) { setMusicStart(null); renderQueue(); } }
  if (id === 'afGame' && S.af) S.af.game = e.target.value;
  if (id === 'afMusic' && S.af) { afAudioStop(); S.af.music = e.target.value; afLoadMap(); }
  if (id === 'afLen' && S.af) { S.af.length = Math.max(15, Math.min(180, +e.target.value || 60)); e.target.value = S.af.length; }
  if (id === 'mixSel') { S.merge.mix = e.target.value; saveMergeOpts(); renderQueue(); }
  if (id === 'mvol' || id === 'ovol') saveMergeOpts();
  if (id === 'genreSel') { S.genre = e.target.value; render(); }
  if (id === 'gBudget') { const v = Math.max(0, Math.round(+e.target.value || 0)); S.settings.guard_budget_thb = v; API().guard_set({guard_budget_thb: v}).then(loadUsage); }
  if (id === 'gCredit') { const v = e.target.value === '' ? null : Math.max(0, +e.target.value); S.settings.guard_credit_usd = v; API().guard_set({guard_credit_usd: v}); }
  if (id === 'setModel') { S.settings.valorant_model = e.target.value; API().settings_set({valorant_model: e.target.value}); }
  if (id === 'setJobs') { S.settings.jobs_at_once = +e.target.value; API().settings_set({jobs_at_once: +e.target.value}); }
  if (id === 'setYtTitle') { const v = e.target.value.trim() || '{title} | {game}'; S.settings.yt_title_fmt = v; e.target.value = v; API().settings_set({yt_title_fmt: v}); }
  if (id === 'setYtHead') { const v = e.target.value.trim() || '{game} Highlights'; S.settings.yt_desc_head = v; e.target.value = v; API().settings_set({yt_desc_head: v}); }
  if (id === 'setGameNames') { const names = {};
    for (const line of e.target.value.split('\n')) { const [k, ...v] = line.split('='); if (k.trim() && v.join('=').trim()) names[k.trim()] = v.join('=').trim(); }
    S.settings.game_names = names; API().settings_set({game_names: names}); }
});
/* hover scrub: 8 frames across the video, generated on first hover and cached */
let scrubEl = null;
document.addEventListener('mousemove', e => {
  const th = e.target.closest('.thumb[data-scrub]');
  if (scrubEl && scrubEl !== th) { const img = scrubEl.querySelector('img'); if (img) img.src = img.dataset.src; scrubEl = null; }
  if (!th) return;
  const p = th.dataset.p, img = th.querySelector('img'); if (!img || !p) return;
  if (scrubEl !== th) { scrubEl = th; for (let i = 0; i < 8; i++) { const im = new Image(); im.src = frameUrl(p, i); } }
  const b = th.getBoundingClientRect(), f = Math.max(0, Math.min(0.999, (e.clientX - b.left) / b.width));
  const idx = Math.floor(f * 8), want = frameUrl(p, idx);
  if (img.getAttribute('src') !== want) img.src = want;
  const sc = th.querySelector('.scrub'); if (sc) sc.style.left = (f * 100) + '%';
  const st = th.querySelector('.scrubtime'); if (st) st.textContent = dur(+th.dataset.scrub * (idx + 0.5) / 8);
});

/* ---------- boot ---------- */
async function boot() {
  const init = await API().init();
  K = init.token; D.disk = init.disk; D.claude = init.claude; D.roots = init.roots; S.settings = init.settings;
  setTheme(S.settings.theme || 'system');
  S.page = ['footage', 'shorts', 'merged', 'music', 'settings'].includes(S.settings.last_page) ? S.settings.last_page : 'footage';
  Object.assign(S.merge, S.settings.merge || {});
  setMusicStart(DEMO ? null : lsGet('musicStart', null));
  S.musicVol = lsGet('musicVol', 0.5); S.volOpen = lsGet('volOpen', false); S.detailW = lsGet('detailW', DDEF);
  S.queue = DEMO ? [] : (S.settings.queue || lsGet('queue', [])); S.queueW = lsGet('queueW', QDEF); S.view = lsGet('view', 'grid'); S.sort = lsGet('sort', 'newest'); S.favOnly = lsGet('favOnly', false);
  S.collapsed = new Set(S.settings.collapsed || lsGet('collapsed', []));
  S.savedQ = DEMO ? null : lsGet('savedQ', null);
  const open = /open=([a-z]+)(?::([a-z]+))?/.exec(location.hash || '');
  if (open) { S.page = open[1]; if (open[2] === 'queue') S.queueOpen = true; else if (open[2] === 'jobs') S.jobsOpen = true; else if (open[2] && S.page === 'music') S.musicTab = open[2]; }
  S.queueOpen = S.queueOpen || (S.page === 'shorts' && S.queue.length > 0);
  render();
  await pollJobs();
  await Promise.all([loadFootage().then(render), loadShorts().then(render), loadMerged(), loadMusic()]);
  render();
  if (S.page === 'music' && S.musicTab === 'ncs') ncsLoad();
  if (open && open[2] === 'playbooks') openPlaybooks();
  if (open && open[2] === 'thumb') { const m = D.merged[0]; if (m) thumbDialog(m); }
  if (open && open[2] === 'autofill') afOpen();
  if ((open && open[2] === 'setup') || (S.settings.setup_done === false && !DEMO)) loadSetup();
  if (open && open[2] === 'guard') { const g = await API().highlight_preflight([]); if (g.ok && g.blocked.length) guardDialog(g); }  // dev: the usage guard dialog
  if (DEMO) {
    const long = D.sets.flatMap(s => s.clips).sort((a, b) => b.title.length - a.title.length).slice(0, 4);
    S.queue = long.map(c => c.path); S.merge.name = 'A very long merged video name for the weekend Valorant and Arena Breakout montage';
    S.queueOpen = true; S.jobsOpen = open[2] !== 'demoq'; render();
  }
  if (open && open[2] === 'detail' && S.page === 'footage') {
    const r = D.footage.find(x => x.status === 'done') || D.footage[0]; if (r) { S.detailRec = r.id; render(); }
  }
  refreshYt().then(() => { if (S.page === 'settings') render(); });
  loadAi(); loadUsage();
  API().update_check().then(u => { if (u && u.latest) toast(`Content Studio ${u.latest} is available`, `You have ${u.current}. Download the new installer and run it; your settings stay.`, ['Open', 'open-update']); D.update = u; });
  API().rec_info().then(ri => { D.recInfo = ri; if (S.page === 'settings') render(); });
  // polling: jobs every second while something runs, every 4 s when idle; nothing but
  // a slow jobs check while the window is minimised or hidden
  let tick = 0;
  setInterval(() => {
    tick++;
    const busy = D.jobs.some(j => j.state === 'running' || j.state === 'queued') || (D.watch && (D.watch.waiting.length || D.watch.ytal)) || (D.rec && (D.rec.phase === 'starting' || D.rec.phase === 'stopping'));
    if (tick % 15 === 0 && !document.hidden) tickRec();
    // while recording (= gaming) and nothing else is going on, check only every 15 s
    if (document.hidden ? tick % 10 === 0 : (busy || tick % (D.rec && D.rec.recording ? 15 : 4) === 0)) pollJobs();
  }, 1000);
  setInterval(async () => {  // pick up new or finished recordings without a manual refresh
    // not while recording: a stopped recording reloads the list through pollJobs anyway
    if (document.hidden || (D.rec && D.rec.recording) || S.page !== 'footage' || dlg.open || document.querySelector('.card:hover')) return;
    const sig = () => JSON.stringify(D.footage.map(r => [r.id, r.status, r.status === 'recording' ? 0 : r.size]));
    const before = sig();
    await loadFootage();
    if (sig() !== before) return render();
    // only a recording in progress grew: update its size text, no re-render
    for (const r of D.footage) if (r.status === 'recording') document.querySelectorAll(`[data-rsize="${r.id}"]`).forEach(el => { el.textContent = size(r.size); });
  }, 20000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) pollJobs(); });
}
if (window.pywebview && window.pywebview.api) boot(); else window.addEventListener('pywebviewready', boot);
})();
