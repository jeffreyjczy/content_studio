/* Shorts Studio UI (built on Highlight Studio's app.js patterns). Talks to Python through
   window.pywebview.api; media comes from the local media server (same origin, token-protected). */
(function () {
'use strict';
const $ = s => document.querySelector(s);
const API = () => window.CS_API();   // Content Studio: this side's methods on the shared js_api (cs.js)
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
/* money in THB first (USD rate from settings; Claude bills in USD) */
const thb = usd => { const r = (S.settings && S.settings.thb_per_usd) || 34, v = usd * r; return `THB ${v < 10 ? v.toFixed(1) : Math.round(v).toLocaleString()}`; };

/* ---------- icons ---------- */
const P = {
 list:'<path d="M7 5h10M7 10h10M7 15h10M3 5h.01M3 10h.01M3 15h.01"/>',
 phone:'<rect x="6" y="2.5" width="8" height="15" rx="2"/><path d="M9.2 15h1.6"/>',
 send:'<path d="M3 10l14-6.5-5 14-2.5-5.5z"/><path d="M9.5 12L17 3.5"/>',
 gear:'<circle cx="10" cy="10" r="2.5"/><path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M4.7 15.3l1.4-1.4M13.9 6.1l1.4-1.4"/>',
 edit:'<path d="M12.8 4.2l3 3L7.5 15.5l-3.8.8.8-3.8z"/><path d="M11 6l3 3"/>',
 trash:'<path d="M3.5 5.5h13M8 5.5V3.8h4v1.7M5 5.5l.8 11h8.4l.8-11M8.5 8.5v5M11.5 8.5v5"/>',
 play:'<path d="M6.5 4.5v11l9-5.5z" fill="currentColor" stroke="none"/>',
 sparkle:'<path d="M10 2.5l1.6 4.6 4.6 1.6-4.6 1.6L10 15l-1.6-4.7-4.6-1.6 4.6-1.6z"/><path d="M15.5 13.5l.6 1.6 1.6.6-1.6.6-.6 1.6-.6-1.6-1.6-.6 1.6-.6z"/>',
 plus:'<path d="M10 4v12M4 10h12"/>',
 folder:'<path d="M2.5 6v9a1.5 1.5 0 001.5 1.5h12a1.5 1.5 0 001.5-1.5V8a1.5 1.5 0 00-1.5-1.5H10L8.3 4.5H4A1.5 1.5 0 002.5 6z"/>',
 check:'<path d="M4.5 10.5l3.5 3.5 7.5-8"/>',
 search:'<circle cx="8.5" cy="8.5" r="5"/><path d="M12.5 12.5l4.5 4.5"/>',
 x:'<path d="M5 5l10 10M15 5L5 15"/>',
 up:'<path d="M10 15V5M5.5 9.5L10 5l4.5 4.5"/>',
 down:'<path d="M10 5v10M5.5 10.5L10 15l4.5-4.5"/>',
 copy:'<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M13 7V4.5A1.5 1.5 0 0011.5 3h-7A1.5 1.5 0 003 4.5v7A1.5 1.5 0 004.5 13H7"/>',
 activity:'<path d="M2.5 10h3l2-5 4 10 2-5h4"/>',
 retry:'<path d="M16 10a6 6 0 11-1.8-4.3"/><path d="M16 3.5v3h-3"/>',
 warn:'<path d="M10 3l7.5 13.5h-15z"/><path d="M10 8v3.5M10 14h.01"/>',
 loader:'<path d="M10 2.5a7.5 7.5 0 107.5 7.5"/>',
 refresh:'<path d="M16.5 10a6.5 6.5 0 01-11.6 4M3.5 10a6.5 6.5 0 0111.6-4"/><path d="M15.5 2.5v3.5H12M4.5 17.5V14H8"/>',
 expand:'<path d="M3 7.5V3h4.5M17 7.5V3h-4.5M3 12.5V17h4.5M17 12.5V17h-4.5"/>',
 link:'<path d="M8.5 11.5a3.5 3.5 0 005 0l2.5-2.5a3.5 3.5 0 00-5-5l-1 1"/><path d="M11.5 8.5a3.5 3.5 0 00-5 0L4 11a3.5 3.5 0 005 5l1-1"/>',
 book:'<path d="M3.5 4.5c2-1 4.5-1 6.5.5 2-1.5 4.5-1.5 6.5-.5v11c-2-1-4.5-1-6.5.5-2-1.5-4.5-1.5-6.5-.5z"/><path d="M10 5v11"/>',
 clock:'<circle cx="10" cy="10" r="7.5"/><path d="M10 5.5V10l3 2"/>',
 code:'<path d="M7 6l-4 4 4 4M13 6l4 4-4 4"/>', chev:'<path d="M6 8l4 4 4-4"/>',
 planet:'<circle cx="10" cy="10" r="4.5"/><ellipse cx="10" cy="10" rx="8.5" ry="2.8" transform="rotate(-20 10 10)"/>',
 mic:'<rect x="7.5" y="2.5" width="5" height="9" rx="2.5"/><path d="M4.5 9.5a5.5 5.5 0 0011 0M10 15v2.5"/>',
 chart:'<path d="M3 16.5h14M5.5 13.5v-4M9.5 13.5v-8M13.5 13.5v-6"/>',
 image:'<rect x="2.5" y="4" width="15" height="12" rx="2"/><circle cx="7" cy="8.5" r="1.5"/><path d="M17.5 13l-4-4-7 7"/>',
};
const ic = (n, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 20 20" aria-hidden="true">${P[n] || ''}</svg>`;
const clockTime = (s, day = false) => { const d = new Date(s * 1000), t = d.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
  return day || d.toDateString() !== new Date().toDateString() ? `${d.toLocaleDateString([], {weekday: 'short'})} ${t}` : t; };

/* ---------- state ---------- */
let K = '';
const D = {titles: [], jobs: [], channel: {}, channels: [], voices: [], pub: null, ai: null, aiAuth: null, gemini: null, setupItems: null, roots: {}};
const S = {page: 'titles', filter: 'all', q: '', sel: new Set(), detail: null, detailData: null, jobsOpen: false, settings: {}, setup: false};
const prevJobState = new Map();
const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (_) { return d; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };

/* ---------- formatting ---------- */
const dur = s => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`; };
const size = b => b >= 1073741824 ? `${(b / 1073741824).toFixed(1)} GB` : `${Math.max(1, Math.round(b / 1048576))} MB`;
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const when = ts => { if (!ts) return ''; const d = typeof ts === 'number' ? new Date(ts * 1000) : new Date(ts); if (isNaN(d)) return ts;
  return `${d.getDate()} ${MON[d.getMonth()]} ${d.getFullYear()}, ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
const plural = (n, a, b) => `${n} ${n === 1 ? a : (b || a + 's')}`;
const mediaUrl = (p, v) => `/media?k=${K}&p=${encodeURIComponent(p)}${v ? `&v=${Math.round(v)}` : ''}`;
const STATUS = {idea: 'Idea', queued: 'Queued', making: 'Making', ready: 'Ready', uploaded: 'Uploaded', failed: 'Failed', missing: 'Video missing'};
const seriesPill = t => t.series_name ? `<button class="kind series btnlike" data-action="series-open" data-sid="${t.series}" title="${esc(t.series_name)}: open the series bible">${ic('book')}${esc(t.series_name.length > 18 ? t.series_name.slice(0, 17) + '…' : t.series_name)} · ${t.episode}/${t.series_of}</button>` : '';
const KINDS = () => (D.channel.kinds && D.channel.kinds.length ? D.channel.kinds : [{id: 'fact', label: 'Fact', hint: 'Fact'}, {id: 'fiction', label: 'Fiction', hint: 'Fiction'}]);
const kindPill = (k, btn = '') => { const ks = KINDS(), i = Math.max(0, ks.findIndex(x => x.id === k)), kk = ks[i] || {label: k};
  return `<span class="kind ${i % 2 ? 'fiction' : 'fact'}" ${btn}>${esc(kk.label || k)}</span>`; };
const chanIcon = () => ic(D.channel.template === 'code-math' ? 'code' : 'planet');
const tById = id => D.titles.find(t => t.id === id);

/* ---------- data ---------- */
async function loadTitles() { [D.titles, D.series] = await Promise.all([API().titles(), API().series_list()]); for (const id of [...S.sel]) if (!tById(id)) S.sel.delete(id); }
async function loadPub() { D.pub = await API().publish_status(); }
async function loadAi() {
  D.ai = await API().ai_status(); D.gemini = await API().gemini_status(); if (S.page === 'settings') render();
  D.aiAuth = await API().ai_auth(D.ai.account); if (S.page === 'settings') render();
}

/* ---------- shell ---------- */
function setHTML(el, html) { if (el && el._html !== html) { el.innerHTML = html; el._html = html; } }
/* Content Studio: every channel has its own jobs; other channels' jobs show under "Other channels" (cs.js) */
const jobChan = (j) => j.channel || (j.meta || {}).channel || '';
const myJobs = () => D.jobs.filter(j => jobChan(j) === (D.channel || {}).id);
function renderTop() {
  const active = myJobs().filter(j => j.state === 'running' || j.state === 'queued').length;
  setHTML($('#jBtn'), `${active ? ic('loader', 'spin') : ic('activity')}<span>Jobs</span><span class="count num ${active ? '' : 'zero'}">${active}</span>`);
  $('#jBtn').setAttribute('aria-pressed', S.jobsOpen);
  setHTML($('#chan'), `<button class="chanbtn" data-action="chan-menu" title="Switch channel">${chanIcon()}<b>${esc(D.channel.name || '')}</b>${ic('chev')}</button>`);
}
function renderNav() {
  const made = D.titles.filter(t => t.status === 'ready' || t.status === 'uploaded').length;
  const items = [['titles', 'list', 'Titles', D.titles.length], ['shorts', 'phone', 'Shorts', made], ['publish', 'send', 'Publish', '']];
  $('#nav').innerHTML = items.map(([k, i, l, b]) => `<button data-action="nav" data-page="${k}" ${S.page === k ? 'aria-current="page"' : ''}>${ic(i)}<span>${l}</span><span class="badge num">${b}</span></button>`).join('')
    + `<span class="grow"></span><button data-action="nav" data-page="settings" ${S.page === 'settings' ? 'aria-current="page"' : ''}>${ic('gear')}<span>Settings</span></button>`;
}
function render() {
  renderTop(); renderNav();
  const m = $('#main'), keep = m.scrollTop;
  m.innerHTML = ({titles: pageTitles, shorts: pageShorts, publish: pagePublish, settings: pageSettings}[S.page] || pageTitles)();
  m.scrollTop = keep;
  renderJobs(); renderDetail();
  if (theaterEl && !theaterEl.isConnected) exitTheater();
}

/* ---------- Titles ---------- */
const FILTERS = [['all', 'All'], ['idea', 'Ideas'], ['making', 'Making'], ['ready', 'Ready'], ['uploaded', 'Uploaded'], ['failed', 'Failed']];
function filtered() {
  const q = S.q.toLowerCase();
  return D.titles.filter(t => (S.filter === 'all' || t.status === S.filter || (S.filter === 'making' && t.status === 'queued'))
    && (!q || t.title.toLowerCase().includes(q) || (t.notes || '').toLowerCase().includes(q)));
}
function statusPill(t) {
  const j = t.job;
  if (t.status === 'making' && j) return `<span class="tpill st-making">${ic('loader', 'spin')}${esc(j.steps[j.step] || 'Making')}</span>`;
  if (t.status === 'queued') return `<span class="tpill st-making">${ic('clock')}Queued</span>`;
  if (t.status === 'ready') return `<span class="tpill st-ready">${ic('check')}Ready</span>`;
  if (t.status === 'uploaded') return `<span class="tpill st-uploaded">${ic('send')}Uploaded</span>`;
  return `<span class="tpill st-${t.status}">${STATUS[t.status] || esc(t.status)}</span>`;
}
function titleRow(t, i, n) {
  const sel = S.sel.has(t.id), busy = t.status === 'making' || t.status === 'queued', f = t.files || {};
  const mini = f.thumbnail ? `<img src="${mediaUrl(f.thumbnail, t.thumb_mtime || t.video_mtime)}" alt="" loading="lazy">` : ic(t.status === 'idea' ? 'sparkle' : 'phone');
  const sub = t.status === 'failed' && t.error ? `<span class="err" title="${esc(t.error)}">${esc(t.error.slice(0, 160))}</span>`
    : busy && t.job ? `<span title="${esc(t.job.activity || '')}">${esc(t.job.activity || 'Waiting for the current short')}</span>`
    : `<span title="${esc(t.notes || t.hook || '')}">${t.inspiration ? `<button class="linklike" data-action="open-insp" data-id="${t.id}" title="Inspired by: ${esc(t.inspiration.title || t.inspiration.url)}">${ic('link')}${esc(t.inspiration.site || 'source')}</button> ` : ''}${esc(t.hook ? `“${t.hook}”` : t.notes || (t.source === 'claude' ? 'Suggested by Claude' : t.source === 'web' ? 'Found on the web' : 'Added by you'))}</span>`;
  const pct = busy && t.job ? Math.round(((t.job.step || 0) + 0.5) / t.job.steps.length * 100) : 0;
  const make = t.status === 'idea' || t.status === 'failed' || t.status === 'missing'
    ? `<button class="btn sm ${t.status === 'idea' ? 'primary' : ''}" data-action="make-one" data-id="${t.id}">${ic(t.status === 'idea' ? 'sparkle' : 'retry')}${t.status === 'idea' ? 'Make' : 'Make again'}</button>`
    : (t.status === 'ready' || t.status === 'uploaded') ? `<button class="btn sm" data-action="open-short" data-id="${t.id}">${ic('play')}Open</button>` : '';
  return `<div class="trow ${sel ? 'selected' : ''}" data-id="${t.id}">
    ${busy ? '<span></span>' : `<button class="boxchk" data-action="check" data-id="${t.id}" role="checkbox" aria-checked="${sel}" aria-label="Select">${ic('check')}</button>`}
    <div class="mini">${mini}</div>
    <div class="tt"><b data-action="${t.status === 'ready' || t.status === 'uploaded' ? 'open-short' : 'edit-title'}" data-id="${t.id}" title="${esc(t.title)}">${esc(t.title)}</b>${sub}
      ${busy ? `<div class="mbar"><i style="width:${pct}%"></i></div>` : ''}</div>
    <div class="tags">${seriesPill(t)}${kindPill(t.kind)}${statusPill(t)}</div>
    <div class="acts">${make}
      <button class="iconbtn" data-action="edit-title" data-id="${t.id}" aria-label="Edit" title="Edit" ${busy ? 'disabled' : ''}>${ic('edit')}</button>
      ${busy ? `<button class="iconbtn" data-action="cancel" data-id="${t.job ? t.job.id : ''}" aria-label="Stop" title="Stop">${ic('x')}</button>` : `<button class="iconbtn" data-action="del-one" data-id="${t.id}" aria-label="Remove" title="Remove from the list">${ic('trash')}</button>`}</div></div>`;
}
function pageTitles() {
  const list = filtered(), ideas = D.titles.filter(t => t.status === 'idea').length;
  const counts = Object.fromEntries(FILTERS.map(([k]) => [k, k === 'all' ? D.titles.length : D.titles.filter(t => t.status === k || (k === 'making' && t.status === 'queued')).length]));
  const head = `<div class="pagehead"><h1>Titles</h1><span class="sub">${esc(D.channel.name)}: ${plural(D.titles.length, 'title')}, ${ideas} waiting to be made</span></div>
   <div class="toolbar"><button class="btn primary" data-action="add-title">${ic('plus')}Add title</button>
    <button class="btn" data-action="ideas-open">${ic('sparkle')}Ask Claude for ideas</button>
    ${ideas ? `<button class="btn" data-action="make-all" title="Queue every title that is still an idea">${ic('play')}Make all ${ideas}</button>` : ''}
    <span class="grow"></span>
    <div class="seg" role="group" aria-label="Show">${FILTERS.map(([k, l]) => `<button data-action="filter" data-v="${k}" aria-pressed="${S.filter === k}">${l}${counts[k] && k !== 'all' ? ` <span class="num note">${counts[k]}</span>` : ''}</button>`).join('')}</div>
    <label class="search">${ic('search')}<input id="q" type="search" placeholder="Search titles" value="${esc(S.q)}" aria-label="Search titles"></label></div>`;
  if (!D.titles.length) return `<div class="page">${head}<div class="hero">${chanIcon()}<b>No titles yet</b>
    <span>Type a title of your own, or let Claude suggest some. Then press Make: Claude writes the script, Gemini voices it, and the short, its thumbnail and its YouTube text are made for you.</span>
    <div class="row"><button class="btn primary" data-action="add-title">${ic('plus')}Add title</button><button class="btn" data-action="ideas-open">${ic('sparkle')}Ask Claude for ideas</button></div></div></div>`;
  const selN = S.sel.size;
  return `<div class="page">${head}
   ${list.length ? `<div class="tlist">${list.map((t, i) => titleRow(t, i, list.length)).join('')}</div>` : `<div class="empty"><b>Nothing here</b>No titles match.</div>`}
   <div class="cmdbar ${selN ? '' : 'hide'}"><span class="info"><strong>${selN}</strong> selected</span>
    <button class="btn primary" data-action="make-sel">${ic('sparkle')}Make ${selN}</button>
    <button class="btn" data-action="del-sel">${ic('trash')}Remove</button><button class="btn ghost" data-action="clear-sel">Clear</button></div></div>`;
}
function titleDialog(t) {
  S.editing = t ? t.id : null;
  openDialog(`<div class="dlg-body"><h2>${t ? 'Edit title' : 'Add a title'}</h2>
    <p>${t ? 'Changes apply the next time the short is made.' : 'Claude uses this as the title and the starting idea. Notes are optional: an angle, a fact to include, a twist for a story.'}</p>
    <div class="form"><label>Title <span class="count-hint num" id="ttCount"></span><input type="text" id="tTitle" maxlength="100" value="${esc(t ? t.title : '')}" placeholder="${D.channel.template === 'code-math' ? 'e.g. Two Sum in one pass' : 'e.g. A day on Venus is longer than its year'}"></label>
     <label>Kind<span class="seg" role="group" id="tKind">${(() => { const ks = KINDS(), cur = t ? t.kind : (ks.some(x => x.id === S.lastKind) ? S.lastKind : ks[0].id);
       return ks.map(k => `<button type="button" data-action="tkind" data-v="${esc(k.id)}" aria-pressed="${cur === k.id}">${esc(k.hint || k.label)}</button>`).join(''); })()}</span></label>
     ${!t && (D.series || []).length ? `<label>Part of a series (optional)<select id="tSeries"><option value="">No, a single short</option>${D.series.map(x => `<option value="${x.id}" data-kind="${x.kind}">${esc(x.name)}: becomes part ${x.episodes + 1}</option>`).join('')}</select></label>` : ''}
     <label>First line (optional)<input type="text" id="tHook" maxlength="300" value="${esc(t ? t.hook || '' : '')}" placeholder="The hook Claude should open with"></label>
     <label>Notes (optional)<textarea id="tNotes" maxlength="2000" placeholder="Angle, facts to include, twist…">${esc(t ? t.notes || '' : '')}</textarea></label></div></div>
    <div class="dlg-foot"><button class="btn primary" data-action="title-save">${t ? 'Save' : 'Add'}</button>${t ? '' : '<button class="btn" data-action="title-save" data-more="1">Add and next</button>'}<button class="btn" data-action="dlg-close">Cancel</button></div>`);
  const upd = () => { $('#ttCount').textContent = `${$('#tTitle').value.length}/100`; };
  $('#tTitle').addEventListener('input', upd); upd(); $('#tTitle').focus();
}
function ideasDialog(mode) {
  const ks = KINDS(), cid = D.channel.id, code = D.channel.template === 'code-math', okMix = (m, both) => (both && m === 'both') || ks.some(k => k.id === m);
  const o = lsGet('ideasOpts:' + cid, {count: 6, mix: 'both', theme: ''}), so = lsGet('seriesOpts:' + cid, {count: 5, mix: ks[ks.length - 1].id, theme: '', name: ''});
  if (!okMix(o.mix, true)) o.mix = 'both'; if (!okMix(so.mix)) so.mix = ks[ks.length - 1].id;
  const both = ks.map(k => k.label).join(' and ');
  const mixOpts = (cur, withBoth, fmt) => (withBoth ? `<option value="both" ${cur === 'both' ? 'selected' : ''}>${esc(withBoth)}</option>` : '') + ks.map(k => `<option value="${esc(k.id)}" ${cur === k.id ? 'selected' : ''}>${esc(fmt(k))}</option>`).join('');
  mode = mode || S.ideasMode || (code ? 'web' : 'ideas'); S.ideasMode = mode;
  const tabs = `<div class="seg" role="group" style="margin-bottom:14px">${[['ideas', 'Single ideas'], ['web', 'From the web'], ['series', 'A series']].map(([v, l]) => `<button type="button" data-action="ideas-mode" data-v="${v}" aria-pressed="${mode === v}">${l}</button>`).join('')}</div>`;
  const wo = lsGet('webOpts:' + cid, {count: 6, mix: 'both', theme: '', sites: ''}); if (!okMix(wo.mix, true)) wo.mix = 'both';
  const body = mode === 'web'
    ? `<p>${code ? 'Claude searches the web first: programming blogs, interview-prep write-ups and maths explainers. It reads the posts, then turns them into original titles. Each title links to the post that sparked it. Problems are always told in our own words with our own examples, never copied, and every solution is tested when the short is made.'
        : 'Claude searches the web first: science-fiction blogs and short-fiction sites for story ideas, and space-science news for new real findings. It reads the posts, then turns them into original titles. Each title links to the post that sparked it. Stories are only inspired by what it reads, never copied, and facts are checked against real sources when the short is made.'}</p>
     <div class="form"><div class="two"><label>How many<input type="text" id="wCount" value="${wo.count}" inputmode="numeric"></label>
      <label>Look for<select id="wMix">${mixOpts(wo.mix, both, k => k.label + ' ideas')}</select></label></div>
      <label>Topic (optional)<input type="text" id="wTheme" maxlength="120" value="${esc(wo.theme)}" placeholder="${code ? 'e.g. sliding window, graphs, probability' : 'e.g. first contact, generation ships, exoplanets'}"></label>
      <label>Sites you like (optional)<input type="text" id="wSites" maxlength="400" value="${esc(wo.sites)}" placeholder="e.g. a blog or magazine address; Claude starts there, then looks further"></label></div>`
    : mode === 'series'
    ? `<p>Claude plans a series: episodes whose story continues from one short to the next, with a name, a story bible (characters, world, look) and one title per episode. Each episode reads the bible and the earlier episodes, ends on a hook into the next, and is made in order.</p>
     <div class="form"><div class="two"><label>Episodes<input type="text" id="sCount" value="${so.count}" inputmode="numeric"></label>
      <label>Kind<select id="sMix">${mixOpts(so.mix, '', k => k.label)}</select></label></div>
      <label>Premise (optional)<textarea id="sTheme" maxlength="300" placeholder="${code ? 'e.g. two pointers from easy to hard; or: a short course on recursion' : 'e.g. a probe that wakes up alone at the edge of the solar system; or: a tour from the Sun to the edge of the universe'}">${esc(so.theme)}</textarea></label>
      <label>Series name (optional)<input type="text" id="sName" maxlength="40" value="${esc(so.name)}" placeholder="Claude names it if empty"></label></div>`
    : `<p>Claude reads the channel playbook, what it learned so far and the titles already here, then adds new ideas to the list. Nothing is made until you press Make.</p>
    <div class="form"><div class="two"><label>How many<input type="text" id="iCount" value="${o.count}" inputmode="numeric"></label>
      <label>Kind<select id="iMix">${mixOpts(o.mix, both, k => k.label + ' only')}</select></label></div>
     <label>Theme (optional)<input type="text" id="iTheme" maxlength="120" value="${esc(o.theme)}" placeholder="${code ? 'e.g. hash maps, dynamic programming, primes' : 'e.g. black holes, life on other planets, the far future'}"></label></div>`;
  openDialog(`<div class="dlg-body"><h2>Ask Claude for ideas</h2>${tabs}${body}</div>
    <div class="dlg-foot"><button class="btn primary" data-action="ideas-go">${ic('sparkle')}${mode === 'series' ? 'Plan the series' : mode === 'web' ? 'Search and suggest' : 'Get ideas'}</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
}

/* ---------- channels ---------- */
function chanDialog() {
  openDialog(`<div class="dlg-body"><h2>Channels</h2><p>Each channel has its own titles, series, playbook, lessons, output folder and YouTube sign-in. The app shows one channel at a time.</p>
    <div class="chanlist">${D.channels.map(c => `<button class="chanrow" data-action="chan-switch" data-id="${esc(c.id)}" ${c.id === D.channel.id ? 'aria-current="true"' : ''}>
      ${ic(c.template === 'code-math' ? 'code' : 'planet')}<span class="grow"><b>${esc(c.name || c.id)}</b><span>${esc((c.kinds || []).map(k => k.label).join(' · '))}</span></span>${c.id === D.channel.id ? '<span class="note">Open now</span>' : ''}</button>`).join('')}</div></div>
    <div class="dlg-foot"><button class="btn" data-action="dlg-close">Close</button></div>`);
}
window.CS_LOCAL_SWITCH = async (id) => {   // the shell's channel picker switched to another shorts channel
  const r = await API().init();
  await applyChannel(r);
  toast(`Now on ${r.channel.name}`, "Titles, shorts and publishing are this channel's now.");
};
async function applyChannel(init) {
  if (theaterEl) exitTheater();
  S.settings = init.settings; D.channel = init.channel; D.channels = init.channels;
  S.sel.clear(); S.detail = null; S.detailData = null; S.filter = 'all'; S.q = ''; D.pub = null;
  await loadTitles(); render(); loadPub().then(render); pollJobs();
}

/* ---------- Shorts ---------- */
function pageShorts() {
  const made = D.titles.filter(t => t.status === 'ready' || t.status === 'uploaded' || t.status === 'missing');
  const head = `<div class="pagehead"><h1>Shorts</h1><span class="sub">${plural(made.length, 'short')} made for ${esc(D.channel.name)}</span></div>
    <div class="toolbar"><button class="btn" data-action="open-folder" data-k="output">${ic('folder')}Open folder</button></div>`;
  if (!made.length) return `<div class="page">${head}<div class="hero">${ic('phone')}<b>No shorts yet</b><span>Make a title on the Titles page. Finished shorts show up here, ready to watch, edit and upload.</span>
    <div class="row"><button class="btn primary" data-action="nav" data-page="titles">Go to Titles</button></div></div></div>`;
  return `<div class="page">${head}<div class="grid portrait">${made.map(t => {
    const f = t.files || {}, yt = (t.platforms || {}).youtube, d = t.check && t.check.duration;
    return `<div class="card ${S.detail === t.id ? 'selected' : ''}" data-action="open-short" data-id="${t.id}" title="${esc(t.title)}">
      <div class="thumb portrait">${f.thumbnail ? `<img src="${mediaUrl(f.thumbnail, t.thumb_mtime || t.video_mtime)}" alt="" loading="lazy">` : `<span class="posterph">${ic('image')}No thumbnail</span>`}
       <span class="pill ${t.status === 'uploaded' ? 'st-uploaded' : t.status === 'missing' ? 'st-missing' : 'st-ready'}">${t.status === 'uploaded' ? 'Uploaded' : t.status === 'missing' ? 'Missing' : 'Ready'}</span>
       ${d ? `<span class="dur num">${dur(d)}</span>` : ''}</div>
      <div class="cname">${esc(t.title)}</div>
      <div class="cmeta">${seriesPill(t)}${kindPill(t.kind)}${yt && yt.stats ? `<span class="num">${(yt.stats.views || 0).toLocaleString()} views</span>` : ''}${t.made_at ? `<span>${esc(when(t.made_at))}</span>` : ''}</div></div>`; }).join('')}</div></div>`;
}
async function openShort(id) {
  S.detail = id; S.jobsOpen = false; S.detailData = null; render();
  S.detailData = await API().short_detail(id); renderDetail(true);
}
function renderDetail(force) {
  const host = $('#detail');
  const t = S.detail && tById(S.detail);
  if (!t) { S.detail = null; host.hidden = true; host.innerHTML = ''; return; }
  host.hidden = false;
  const d = S.detailData && S.detailData.id === t.id ? S.detailData : null, f = t.files || {}, m = t.meta || {};
  const ups = d ? d.uploads || [] : [];
  const html = `<div class="flyout" role="dialog" aria-label="${esc(t.title)}"><div class="flyhead"><h2 title="${esc(t.title)}">${esc(t.title)}</h2><button class="iconbtn" data-action="close-detail" aria-label="Close">${ic('x')}</button></div>
   <div class="flybody">
    ${f.video ? videoBox(f.video, t.title, t.video_mtime, f.thumbnail) : `<div class="warnbox">${ic('warn')}<span>The video file is missing. Make it again from the Titles page.</span></div>`}
    <div class="jobacts">${f.video ? `<button class="btn primary" data-action="upload-open" data-id="${t.id}">${ic('send')}Upload</button>` : ''}
     <button class="btn" data-action="make-again" data-id="${t.id}" title="Make this short again from scratch">${ic('retry')}Make again</button>
     ${f.video ? `<button class="btn ghost" data-action="reveal" data-p="${esc(f.video)}">${ic('folder')}Show in folder</button>` : ''}</div>
    ${ups.length ? `<div class="sectionlabel">Uploaded</div><div class="credits">${ups.map(u => `<span>${esc(when(u.uploaded_at))} · ${esc(u.privacy || '')} · <button class="uplink" data-action="open-url" data-url="${esc(u.url)}">${ic('link')}${esc(u.url)}</button></span>`).join('')}</div>` : ''}
    <div class="sectionlabel">For upload <span><button class="linkbtn" data-action="meta-save" data-id="${t.id}">Save changes</button></span></div>
    <div class="form"><label>Title <span class="count-hint num" id="mCount">${(m.title || t.title).length}/100</span><input type="text" id="mTitle" maxlength="100" value="${esc(m.title || t.title)}"></label>
     <label>Description<textarea id="mDesc" maxlength="5000" style="min-height:150px">${esc(m.description || '')}</textarea></label>
     <label>Tags (comma separated)<input type="text" id="mTags" value="${esc((m.tags || []).join(', '))}"></label></div>
    ${d && d.script ? `<div class="sectionlabel">Script</div><div class="mdtext">${esc(d.script)}</div>` : ''}
    ${d && d.sources ? `<div class="sectionlabel">Sources</div><div class="mdtext">${esc(d.sources)}</div>` : ''}
    ${d && d.credits && d.credits.length ? `<div class="sectionlabel">Image credits</div><div class="credits">${d.credits.map(c => `<span>${esc(c.title || c.file || '')}: ${esc(c.credit || 'NASA')}</span>`).join('')}</div>` : ''}
    ${d && d.report ? `<div class="sectionlabel">What the agent did</div><div class="mdtext">${esc(d.report)}</div>` : ''}
    ${!d ? `<div class="loading">${ic('loader', 'spin')}Loading…</div>` : ''}
   </div></div>`;
  const cur = host.querySelector('.flyout');
  if (theaterEl && host.contains(theaterEl) && !force) return;  // never pull the video out from under full screen
  if (cur && cur.dataset.sig === html && !force) return;
  const vid = cur && cur.querySelector('video'), playing = vid && !vid.paused;
  if (cur && cur.dataset.id === t.id && playing && !force) return;  // never restart a playing video
  host.innerHTML = html;
  const fl = host.querySelector('.flyout'); fl.dataset.sig = html; fl.dataset.id = t.id;
  const mt = $('#mTitle'); if (mt) mt.addEventListener('input', () => { $('#mCount').textContent = `${mt.value.length}/100`; });
}

/* ---------- upload ---------- */
function uploadDialog(t) {
  const m = t.meta || {}, pub = D.pub || [], prev = (t.platforms || {}).youtube;
  const now = new Date(Date.now() + 3600e3); now.setMinutes(0, 0, 0);
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);
  const tags = (m.tags || []).join(', ');
  S.uploadId = t.id;
  openDialog(`<div class="dlg-body"><h2>Upload</h2>
    <p>Filled in from what the agent wrote. Check it, then press Upload. Uploads start Private unless you choose otherwise.</p>
    ${prev && prev.id ? `<div class="warnbox">${ic('warn')}<span>This short was already uploaded on ${esc(when(prev.uploaded_at))}. Uploading again makes a second copy.</span></div>` : ''}
    <div class="form">
     <label>Platforms<span class="platchk">${pub.map(p => `<label class="${p.ready && p.connected ? '' : 'off'}"><input type="checkbox" name="plat" value="${p.id}" ${p.ready && p.connected ? (p.id === 'youtube' ? 'checked' : '') : 'disabled'}>${esc(p.name)}${!p.ready ? ' (soon)' : !p.connected ? ' (not connected)' : p.id === 'instagram' ? ' (public only)' : ''}</label>`).join('')}</span></label>
     <label>Title <span class="count-hint num" id="tCount"></span><input type="text" id="yTitle" maxlength="100" value="${esc(m.title || t.title)}"></label>
     <label>Description <span class="count-hint num" id="dCount"></span><textarea id="yDesc" maxlength="5000" style="min-height:170px">${esc(m.description || '')}</textarea></label>
     <label>Tags (comma separated)<input type="text" id="yTags" value="${esc(tags)}"></label>
     <div class="two"><label>Visibility<select id="yPriv">${['private', 'unlisted', 'public', 'scheduled'].map(v => `<option value="${v}" ${(S.settings.upload_privacy || 'private') === v ? 'selected' : ''}>${v[0].toUpperCase() + v.slice(1)}</option>`).join('')}</select></label>
      <label id="yWhenWrap" hidden>Publish at (your time)<input type="datetime-local" id="yWhen" value="${local}"></label></div>
     <div class="two"><label>Made for kids<select id="yKids"><option value="0" selected>No, it's not made for kids</option><option value="1">Yes, it's made for kids</option></select></label>
      <label>Category<select disabled><option>Science &amp; Technology</option></select></label></div>
     <label class="checkline"><input type="checkbox" id="yNotify" checked> Notify subscribers</label>
     ${(t.files || {}).thumbnail ? `<label class="checkline"><input type="checkbox" id="yThumb" checked> Also set the thumbnail as the cover <small class="note">Facebook and Instagram use it as the Reel cover. YouTube usually ignores custom thumbnails on Shorts, and needs a verified channel</small></label>` : ''}
    </div></div>
    <div class="dlg-foot"><button class="btn primary" data-action="upload-go">${ic('send')}Upload</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
  const upd = () => { $('#tCount').textContent = `${$('#yTitle').value.length}/100`; $('#dCount').textContent = `${$('#yDesc').value.length}/5000`; };
  $('#yTitle').addEventListener('input', upd); $('#yDesc').addEventListener('input', upd); upd();
  $('#yPriv').addEventListener('change', e => { $('#yWhenWrap').hidden = e.target.value !== 'scheduled'; });
  $('#yWhenWrap').hidden = $('#yPriv').value !== 'scheduled';
}
async function startUpload() {
  const priv = $('#yPriv').value; let publishAt = '';
  if (priv === 'scheduled') {
    const d = new Date($('#yWhen').value);
    if (isNaN(d) || d.getTime() < Date.now() + 15 * 60e3) { toast('Pick a time at least 15 minutes from now'); return; }
    publishAt = d.toISOString();
  }
  if (S.settings.upload_privacy !== priv) { S.settings.upload_privacy = priv; API().settings_set({upload_privacy: priv}); }
  const plats = [...document.querySelectorAll('input[name=plat]:checked')].map(x => x.value);
  const r = await API().upload({tid: S.uploadId, platforms: plats, title: $('#yTitle').value, description: $('#yDesc').value, tags: $('#yTags').value,
    privacy: priv === 'scheduled' ? 'private' : priv, publish_at: publishAt, made_for_kids: $('#yKids').value === '1', notify: $('#yNotify').checked,
    thumbnail: !!($('#yThumb') && $('#yThumb').checked)});
  if (!r.ok) { toast("Can't upload yet", r.error); return; }
  closeDialog(); S.jobsOpen = true; toast('Upload started', 'Follow it under Jobs. You can keep using the app.'); await pollJobs(); render();
}

/* ---------- Publish ---------- */
function pagePublish() {
  const pub = D.pub;
  const head = `<div class="pagehead"><h1>Publish</h1><span class="sub">Where ${esc(D.channel.name)}'s shorts go</span></div>`;
  if (!pub) return `<div class="page">${head}<div class="loading">${ic('loader', 'spin')}Checking connections…</div></div>`;
  const cards = pub.map(p => {
    if (!p.ready) return `<div class="pcard soon"><h3>${esc(p.name)}<span class="tpill st-idea">Coming soon</span></h3><p>${esc(p.note)}</p></div>`;
    const yt = p.id === 'youtube', mt = p.id === 'facebook' || p.id === 'instagram';
    const state = p.connected ? `<span class="okline">${ic('check')}Connected to ${esc(p.account.title)}</span>` : p.error ? `<span class="badline">${ic('warn')}${esc(p.error)}</span>` : '<span class="note">Not connected</span>';
    const btns = p.connected ? `<button class="btn sm ghost" data-action="pub-disconnect" data-id="${p.id}">Disconnect</button>`
      : `<button class="btn sm primary" data-action="pub-connect" data-id="${p.id}" ${(yt && !p.client) || (mt && !p.app) ? 'disabled' : ''}>Connect</button>`;
    const why = yt ? 'At Google\'s sign-in, pick the brand account of your channel. Uploads are Science &amp; Technology, declare the AI voice, and start Private unless you choose otherwise. Vertical and under 3 minutes, so YouTube shows them as Shorts.'
      : p.id === 'facebook' ? 'One Facebook sign-in connects both Facebook and Instagram. Shorts of 90 s or less go up as Reels, longer ones as Page videos. Private or Unlisted saves a draft you publish in Meta Business Suite.'
      : p.id === 'instagram' ? 'Uses the Instagram professional account linked to your Facebook Page. Instagram only posts publicly and right away through the API.' : '';
    return `<div class="pcard"><h3>${ic('play')}${esc(p.name)}</h3>${state}
      <p>${why}</p>
      <div class="row">${btns}${yt ? `<button class="btn sm ghost" data-action="yt-client" title="Use the OAuth client file of your own Google Cloud project">${p.own_client ? 'Change client file' : 'Choose client file'}</button>` : ''}${mt ? `<button class="btn sm ghost" data-action="meta-app" title="Your Meta developer app (App ID and App Secret)">Meta app</button>` : ''}${p.id === 'instagram' ? `<button class="btn sm ghost" data-action="r2-setup" title="Your Cloudflare R2 bucket: Instagram fetches each video from a temporary link there">Storage (R2)</button>` : ''}</div></div>`;
  }).join('');
  const up = D.titles.filter(t => Object.keys(t.platforms || {}).length);
  const rows = up.map(t => Object.entries(t.platforms).map(([pid, r]) => `<tr><td class="name" title="${esc(t.title)}">${esc(t.title)}</td><td>${esc(pid)}</td><td>${esc(r.privacy || '')}</td>
     <td class="num">${esc(when(r.uploaded_at))}</td><td class="r num">${r.stats ? (r.stats.views || 0).toLocaleString() : '-'}</td><td class="r num">${r.stats ? (r.stats.likes || 0).toLocaleString() : '-'}</td>
     <td><button class="uplink" data-action="open-url" data-url="${esc(pid === 'facebook' ? r.url : (r.manage_url || r.url))}">${ic('link')}Open</button></td></tr>`).join('')).join('');
  return `<div class="page">${head}<div class="pcards">${cards}</div>
    <div class="ghead"><span style="font:600 16px/22px var(--font-display)">Uploaded</span><span class="grow"></span>${up.length ? `<button class="btn sm" data-action="stats-refresh" title="Reads views and likes from YouTube. Claude uses them to learn what works.">${ic('chart')}Refresh stats</button>` : ''}</div>
    ${up.length ? `<div class="tablewrap wide"><table><thead><tr><th>Short</th><th>Platform</th><th>Visibility</th><th>Uploaded</th><th class="r">Views</th><th class="r">Likes</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
      : `<div class="empty"><b>Nothing uploaded yet</b>Open a short and press Upload.</div>`}</div>`;
}

/* ---------- Meta app ---------- */
async function metaAppDialog() {
  const a = await API().meta_app();
  openDialog(`<div class="dlg-body"><h2>Meta app</h2>
    <p>Your app from developers.facebook.com, used for Facebook and Instagram on every channel. The App Secret is kept in Windows Credential Manager.</p>
    <div class="form">
     <label>App ID<input type="text" id="maId" value="${esc(a.app_id)}" placeholder="App settings → Basic → App ID" inputmode="numeric"></label>
     <label>App Secret<input type="password" id="maSecret" value="" placeholder="${a.secret_set ? 'Saved. Leave empty to keep it' : 'App settings → Basic → App secret → Show'}"></label>
     <label>Login configuration ID <small class="note">only if Meta asks for one (Facebook Login for Business → Configurations)</small><input type="text" id="maCfg" value="${esc(a.config_id)}" inputmode="numeric"></label>
     <label>Redirect URI <small class="note">add it under Facebook Login → Settings → Valid OAuth Redirect URIs</small><input type="text" readonly value="${esc(a.redirect)}" onclick="this.select()"></label>
     <details><summary>The browser sign-in doesn't work? Paste a token instead</summary>
      <p class="note">Graph API Explorer (developers.facebook.com/tools/explorer): pick this app, add the permissions, press Generate Access Token, choose your Page and Instagram account, then copy the token here. It connects the channel that's open now.</p>
      <label>User access token<input type="password" id="maTok" placeholder="EAA…"></label></details>
    </div></div>
    <div class="dlg-foot"><button class="btn primary" data-action="meta-app-save">Save</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
}
async function metaAppSave() {
  const r = await API().meta_app_set({app_id: $('#maId').value, secret: $('#maSecret').value, config_id: $('#maCfg').value});
  if (!r.ok) { toast("Couldn't save", r.error); return; }
  const tok = $('#maTok').value.trim();
  if (tok) {
    const c = await API().meta_connect_token(tok);
    if (!c.ok) { toast("The token didn't work", c.error); return; }
    toast(`Connected to ${c.page}`, c.instagram ? `Instagram: @${c.instagram}` : 'No Instagram account is linked to this Page yet.');
  } else toast('Meta app saved', r.secret_set ? 'Now press Connect on Facebook or Instagram.' : 'Add the App Secret too.');
  closeDialog(); await loadPub(); render();
}

/* ---------- Cloudflare R2 (Instagram) ---------- */
async function r2Dialog() {
  const c = await API().r2_info();
  openDialog(`<div class="dlg-body"><h2>Storage for Instagram (Cloudflare R2)</h2>
    <p>Instagram won't take a video sent straight from this PC through a Facebook Page, but it fetches one from a link. For each Instagram upload the app puts the video in your private R2 bucket, gives Instagram a link that works for one hour, and deletes the file when Instagram has it. The Secret Access Key is kept in Windows Credential Manager.</p>
    <div class="form">
     <label>Account ID<input type="text" id="r2Acc" value="${esc(c.account_id)}" placeholder="R2 overview page → Account ID"></label>
     <label>Bucket<input type="text" id="r2Bucket" value="${esc(c.bucket)}" placeholder="shorts-studio-upload"></label>
     <label>Access Key ID<input type="text" id="r2Key" value="${esc(c.key_id)}"></label>
     <label>Secret Access Key<input type="password" id="r2Secret" placeholder="${c.secret_set ? 'Saved. Leave empty to keep it' : 'Shown once when you create the R2 API token'}"></label>
    </div></div>
    <div class="dlg-foot"><button class="btn primary" data-action="r2-save">Save and test</button><button class="btn" data-action="dlg-close">Cancel</button></div>`);
}
async function r2Save(btn) {
  btn.disabled = true;
  const r = await API().r2_set({account_id: $('#r2Acc').value, bucket: $('#r2Bucket').value, key_id: $('#r2Key').value, secret: $('#r2Secret').value});
  btn.disabled = false;
  if (!r.ok) { toast("R2 isn't working yet", r.error); return; }
  closeDialog(); toast('R2 works', 'Instagram uploads go through it now.'); await loadPub(); render();
}

/* ---------- Settings ---------- */
function pageSettings() {
  const st = S.settings, ch = D.channel;
  const row = (t, s, ctl) => `<div class="srow"><div><b>${t}</b><span>${s}</span></div><div class="ctl">${ctl}</div></div>`;
  const setup = S.setup ? `<div class="setupcard"><h2>Get started</h2><p>Content Studio checked this PC. Fix anything marked below (docs\\SHORTS_SETUP.md has every step), then press Done.</p>
     ${(D.setupItems || []).map(x => `<div class="setuprow">${x.ok ? `<span class="okline">${ic('check')}</span>` : `<span class="${x.optional ? 'note' : 'badline'}">${ic(x.optional ? 'activity' : 'warn')}</span>`}<div><b>${esc(x.title)}</b><span>${esc(x.detail)}</span></div></div>`).join('') || '<div class="note">Checking…</div>'}
     <div class="setupfoot"><button class="btn" data-action="setup-recheck">${ic('refresh')}Check again</button><button class="btn primary" data-action="setup-done">Done</button></div></div>` : '';
  const a = D.ai, g = D.gemini || {};
  let aiRows = '';
  if (!a) aiRows = row('Claude', 'Loading…', '');
  else if (!a.claude_found) aiRows = row('Claude Code', 'Shorts are made by a Claude Code agent. Install Claude Code, then restart Content Studio.', `<span class="badline">${ic('warn')}Not installed</span>`);
  else {
    aiRows = row('Pay for Claude runs with', a.mode === 'key' ? 'Your own Anthropic API key (billed per run).' : 'Your Claude subscription through Claude Code. Runs count toward your plan’s limits.',
      `<div class="seg" role="group">${[['signin', 'Claude sign-in'], ['key', 'API key']].map(([v, l]) => `<button data-action="ai-mode" data-v="${v}" aria-pressed="${a.mode === v}">${l}</button>`).join('')}</div>`);
    if (a.mode === 'key') aiRows += row('Anthropic API key', a.key.set ? `Saved in Windows Credential Manager (${esc(a.key.hint)}).` : 'Not set. Create one at console.anthropic.com → API keys.',
      `<input type="password" class="setin" id="aiKey" placeholder="${a.key.set ? 'Paste a new key to replace' : 'sk-ant-…'}" autocomplete="off"><button class="btn sm primary" data-action="ai-key-save">Save</button>`);
    else { const s = D.aiAuth;
      aiRows += row('Claude sign-in', !s ? 'Checking…' : s.logged_in ? `Signed in${s.email ? ` as ${esc(s.email)}` : ''}${s.plan ? ` (${esc(s.plan)})` : ''}.` : 'Not signed in.',
        `${s && s.logged_in ? `<span class="okline">${ic('check')}Ready</span>` : ''}<button class="btn sm" data-action="ai-login">${s && s.logged_in ? 'Sign in again' : 'Sign in'}</button>`); }
  }
  const voices = D.voices.map(([v, d]) => `<option value="${v}" ${ch.voice === v ? 'selected' : ''}>${v} (${d})</option>`).join('');
  const models = (id, cur) => `<select class="select" id="${id}">${[['default', 'Claude Code default'], ['opus', 'Opus'], ['sonnet', 'Sonnet'], ['haiku', 'Haiku']].map(([v, l]) => `<option value="${v}" ${cur === v ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
  return `<div class="page"><div class="pagehead"><h1>Settings</h1></div><div class="settings">${setup}
   <div class="shead">Channel: ${esc(ch.name)}</div>
   ${row('Channel name', 'Used in descriptions, the folder name and the outro.', `<input type="text" class="setin" id="chName" value="${esc(ch.name || '')}">`)}
   ${row('Tagline', 'One line at the end of every description.', `<input type="text" class="setin" id="chTagline" value="${esc(ch.tagline || '')}">`)}
   ${row('Default hashtags', 'Added to every upload (the agent adds topic hashtags too).', `<input type="text" class="setin" id="chTags" value="${esc((ch.hashtags || []).join(' '))}">`)}
   ${row('Playbook and lessons', 'The channel bible the agent follows, and what it learned so far. It adds to the lessons after every short.',
     `<button class="btn sm" data-action="open-channel-file" data-f="PLAYBOOK.md">${ic('book')}Playbook</button><button class="btn sm" data-action="open-channel-file" data-f="LESSONS.md">${ic('book')}Lessons</button>`)}
   <div class="shead">Voice (Gemini TTS)</div>
   ${row('Gemini API key', g.set ? `Saved in Windows Credential Manager (${esc(g.hint)}).` : 'Not set. Get one free at aistudio.google.com → Get API key (see docs\\SETUP.md).',
     `<input type="password" class="setin" id="gemKey" placeholder="${g.set ? 'Paste a new key to replace' : 'AIza…'}" autocomplete="off"><button class="btn sm primary" data-action="gem-key-save">Save</button><button class="btn sm ghost" data-action="open-url" data-url="https://aistudio.google.com/api-keys">Get a key</button>`)}
   ${row('Voice', 'The narrator of every short. Press Test to hear it.', `<div class="voicerow"><select class="select" id="chVoice">${voices}</select><button class="btn sm" data-action="tts-test" ${g.set ? '' : 'disabled title="Save your Gemini key first"'}>${ic('mic')}Test</button></div>`)}
   ${row('Speaking style', 'How the voice should sound (Gemini style prompt). Keep it short.', `<input type="text" class="setin" id="chStyle" value="${esc(ch.voice_style || '')}">`)}
   ${row('TTS model', 'gemini-3.8-flash-tts is the best quality; flash-lite is cheaper.', `<select class="select" id="chTts">${['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-2.5-pro-preview-tts', 'gemini-2.5-flash-preview-tts'].map(m => `<option ${ch.tts_model === m ? 'selected' : ''}>${m}</option>`).join('')}</select>`)}
   <div class="shead">Claude</div>${aiRows}
   ${row('Model for making shorts', 'The shorts-maker writes the script, builds the scenes and checks the result.', models('setShortModel', st.short_model || 'default'))}
   ${row('Model for ideas', 'Suggesting titles is light work.', models('setIdeasModel', st.ideas_model || 'sonnet'))}
   ${row('Shorts at the same time', 'Each title gets its own agent. Rendering is heavy, so one at a time is safest.', `<select class="select" id="setJobs">${[1, 2, 3].map(n => `<option ${+st.jobs_at_once === n ? 'selected' : ''}>${n}</option>`).join('')}</select>`)}
   <div class="shead">Folders</div>
   ${row('Shorts', esc(st.output_root || D.roots.output) + '. Each channel gets its own folder inside.', `<button class="btn sm" data-action="open-folder" data-k="output">Open</button><button class="btn sm" data-action="pick-folder" data-k="output_root">Change</button>`)}
   ${row('Background music', esc(st.music_root || D.roots.music) + '. Optional: royalty-free tracks the agent may put quietly under the voice.', `<button class="btn sm" data-action="open-folder" data-k="music">Open</button><button class="btn sm" data-action="pick-folder" data-k="music_root">Change</button>`)}
   <div class="shead">Appearance</div>
   ${row('Theme', 'Dark is the space theme.', `<div class="seg" role="group">${['system', 'light', 'dark'].map(t => `<button data-action="theme" data-v="${t}" aria-pressed="${(st.theme || 'dark') === t}">${t[0].toUpperCase() + t.slice(1)}</button>`).join('')}</div>`)}
   <div class="shead">Troubleshooting</div>
   ${row('Setup checklist', 'Checks Claude, Gemini, the skills, the renderer and ffmpeg.', `<button class="btn sm" data-action="setup-open">Run checks</button>`)}
   ${row('Job logs', 'Full output of every run.', `<button class="btn sm" data-action="open-folder" data-k="logs">Open logs</button>`)}
  </div></div>`;
}

/* ---------- jobs flyout ---------- */
function jobCard(j) {
  const steps = j.steps || [], si = Math.min(steps.length - 1, j.step || 0), el = dur(j.elapsed);
  const name = j.kind === 'ideas' ? `Ideas: ${esc(j.title)}` : j.kind === 'upload' ? `Upload to ${esc(j.platform)}: ${esc(j.title)}` : esc(j.title);
  if (j.state === 'queued') return `<div class="job"><div class="top">${ic('clock')}<div class="grow"><b>${name}</b><span>Waiting for the current job.</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div></div>`;
  if (j.state === 'running') {
    if (j.kind === 'upload') return `<div class="job"><div class="top">${ic('loader', 'spin')}<div class="grow"><b>${name}</b><span>${esc(j.activity || 'Uploading')}</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div><div class="ubar"><i style="width:${Math.round((j.progress || 0) * 100)}%"></i></div></div>`;
    return `<div class="job"><div class="top">${ic('loader', 'spin')}<div class="grow"><b>${name}</b><span>${j.model_used ? esc(j.model_used) + ', ' : ''}${el} so far</span></div><button class="btn sm ghost" data-action="cancel" data-id="${j.id}">Cancel</button></div>
      ${j.kind === 'short' ? `<div class="steps">${steps.map((s, i) => `<i class="${i < si ? 'done' : i === si ? 'now' : ''}"></i>`).join('')}</div>` : ''}
      <div class="stepname"><span title="${esc(j.activity)}">${j.kind === 'short' ? `Step ${si + 1} of ${steps.length}: ${esc(steps[si])}. ` : ''}${esc(j.activity || '')}</span></div></div>`;
  }
  const u = j.usage, paid = j.ai && j.ai.mode === 'key' && u && u.cost_usd != null ? `, ${thb(u.cost_usd)}` : '';
  const usage = u ? `${u.tokens ? `${Math.round(u.tokens / 1000)}k tokens` : ''}${u.turns ? `, ${u.turns} turns` : ''}${paid}` : '';
  if (j.state === 'done') {
    const acts = j.kind === 'short' ? `<button class="btn sm" data-action="open-short" data-id="${j.tid}">${ic('play')}Open short</button>`
      : j.kind === 'ideas' ? `<button class="btn sm" data-action="nav" data-page="titles">See titles</button>`
      : `<button class="btn sm" data-action="open-url" data-url="${esc(j.platform === 'facebook' ? j.out : (j.manage || j.out))}">${ic('link')}Open on ${esc(j.platform)}</button>`;
    return `<div class="job"><div class="top"><span class="ok">${ic('check')}</span><div class="grow"><b>${name}</b><span>Done in ${el}${usage ? ', ' + usage : ''}</span></div></div>
      ${j.report ? `<div class="report">${esc(j.report)}</div>` : ''}<div class="jobacts">${acts}</div></div>`;
  }
  return `<div class="job"><div class="top"><span class="bad">${ic('warn')}</span><div class="grow"><b>${name}</b><span>${j.state === 'cancelled' ? 'Cancelled' : 'Failed'} after ${el}${usage ? ', ' + usage : ''}</span></div></div>
    ${j.error && j.state !== 'cancelled' ? `<div class="report bad">${esc(j.error)}</div>` : ''}<div class="jobacts"><button class="btn sm" data-action="retry-job" data-id="${j.id}">${ic('retry')}Retry</button><button class="btn sm ghost" data-action="open-folder" data-k="logs">Open logs</button></div></div>`;
}
function renderJobs() {
  const host = $('#flyout');
  if (!S.jobsOpen) { host.innerHTML = ''; return; }
  const mine = myJobs();
  const act = mine.filter(j => j.state === 'queued' || j.state === 'running'), done = mine.filter(j => !(j.state === 'queued' || j.state === 'running')).slice(0, 40);
  const body = `${act.length ? `<div class="sectionlabel">Running</div>${act.map(jobCard).join('')}` : '<div class="note">Nothing running. Pick titles and press Make.</div>'}
    ${done.length ? `<div class="sectionlabel"><span>Finished</span><button class="linkbtn" data-action="clear-jobs">Clear</button></div>${done.map(jobCard).join('')}` : ''}`;
  const sig = body.replace(/\d+:\d\d( so far| after|,)/g, '');
  const fly = host.querySelector('.flyout.jobs');
  if (!fly) host.innerHTML = `<div class="flyout jobs" role="dialog" aria-label="Jobs"><div class="flyhead"><h2>Jobs</h2><button class="iconbtn" data-action="toggle-jobs" aria-label="Close">${ic('x')}</button></div><div class="flybody">${body}</div></div>`;
  else if (fly.dataset.sig !== sig || act.length) { const fb = fly.querySelector('.flybody'), keep = fb.scrollTop; fb.innerHTML = body; fb.scrollTop = keep; }
  host.querySelector('.flyout.jobs').dataset.sig = sig;
}

/* ---------- dialogs and toasts ---------- */
const dlg = $('#dlg');
function openDialog(html, cls = '') { dlg.className = cls; dlg.innerHTML = html; if (!dlg.open) dlg.showModal(); }
function closeDialog() { dlg.querySelectorAll('video,audio').forEach(v => { try { v.pause(); } catch (_) {} }); if (dlg.open) dlg.close(); dlg.innerHTML = ''; }
let toastT;
function toast(msg, sub, action) {
  clearTimeout(toastT);
  $('#toastHost').innerHTML = `<div class="toast" role="status"><div>${esc(msg)}${sub ? `<small>${esc(sub)}</small>` : ''}</div>${action ? `<button class="btn" data-action="${action[1]}" data-page="${action[2] || ''}" data-id="${action[3] || ''}">${esc(action[0])}</button>` : ''}<button class="btn" data-action="toast-x" aria-label="Dismiss">${ic('x')}</button></div>`;
  toastT = setTimeout(() => { $('#toastHost').innerHTML = ''; }, 7000);
}

/* ---------- polling ---------- */
async function pollJobs() {
  let r; try { r = await API().jobs(); } catch (_) { return; }
  D.jobs = r.jobs;
  let reload = false;
  for (const j of D.jobs) {
    const prev = prevJobState.get(j.id);
    if (prev !== j.state && (prev || j.state === 'running')) reload = true;
    if (prev && prev !== j.state) {
      if (j.state === 'done') {
        if (j.kind === 'short') toast(`Made: ${j.title}`, 'Watch it, then upload it.', ['Open', 'open-short', '', j.tid]);
        else if (j.kind === 'ideas') toast(`Added ${plural((j.added || []).length, 'idea')}`, 'They are on the Titles page.', ['See titles', 'nav', 'titles']);
        else if (j.kind === 'upload') { loadPub(); toast(j.forced_private ? `Uploaded "${j.title}" as Private` : `Uploaded "${j.title}"`, j.forced_private ? 'YouTube kept it private. Publish it in YouTube Studio.' : j.out, ['Show jobs', 'show-jobs']); }
      } else if (j.state === 'failed') toast(`${{short: 'Short', ideas: 'Ideas', upload: 'Upload'}[j.kind]} failed: ${j.title}`, String(j.error || '').slice(0, 160), ['Show jobs', 'show-jobs']);
    }
    prevJobState.set(j.id, j.state);
  }
  const running = D.jobs.some(j => j.state === 'running' && j.kind === 'short');
  if (reload || running) { await loadTitles(); }
  if (reload) { render(); return; }
  softUpdate();
}
function softUpdate() {
  renderTop(); renderJobs();
  if (S.page !== 'titles') return;
  for (const t of D.titles) {
    if (t.status !== 'making') continue;
    const row = document.querySelector(`.trow[data-id="${t.id}"]`); if (!row) continue;
    const bar = row.querySelector('.mbar i'); if (bar && t.job) bar.style.width = Math.round(((t.job.step || 0) + 0.5) / t.job.steps.length * 100) + '%';
    const sub = row.querySelector('.tt>span'); if (sub && t.job) sub.textContent = t.job.activity || '';
    const tags = row.querySelector('.tags'), html = kindPill(t.kind) + statusPill(t); if (tags && tags._h !== html) { tags.innerHTML = html; tags._h = html; }
  }
}

/* ---------- events ---------- */
function setTheme(t) { if (t === 'system') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', t); }
async function makeTitles(ids) {
  if (!ids.length) return;
  const r = await API().make(ids);
  if (!r.ok) { toast("Can't start", r.error, ['Settings', 'nav', 'settings']); return; }
  S.sel.clear();
  toast(r.queued ? `Making ${plural(r.queued, 'short')}` : 'Already queued', r.queued ? 'Each short takes a while: script, voice, scenes, render. Follow it under Jobs.' : '', ['Show jobs', 'show-jobs']);
  await pollJobs(); await loadTitles(); render();
}
async function saveChannel(patch) { D.channel = await API().channel_save(patch); renderTop(); }
document.addEventListener('click', async e => {
  const t = e.target.closest('[data-action]'); if (!t) return;
  const a = t.dataset.action, id = t.dataset.id;
  switch (a) {
    case 'nav': S.page = t.dataset.page; S.detail = null; S.jobsOpen = false; $('#toastHost').innerHTML = ''; closeDialog();
      API().settings_set({last_page: S.page}); if (S.page === 'publish') loadPub().then(render); if (S.page === 'settings') loadAi();
      render(); $('#main').scrollTop = 0; break;
    case 'toggle-jobs': S.jobsOpen = !S.jobsOpen; render(); break;
    case 'show-jobs': S.jobsOpen = true; $('#toastHost').innerHTML = ''; render(); break;
    case 'clear-jobs': await API().clear_jobs(); await pollJobs(); renderJobs(); break;
    case 'toast-x': $('#toastHost').innerHTML = ''; break;
    case 'dlg-close': closeDialog(); break;
    case 'filter': S.filter = t.dataset.v; render(); break;
    case 'check': S.sel.has(id) ? S.sel.delete(id) : S.sel.add(id); render(); break;
    case 'clear-sel': S.sel.clear(); render(); break;
    case 'add-title': titleDialog(null); break;
    case 'edit-title': { const x = tById(id); if (x && x.status !== 'making' && x.status !== 'queued') titleDialog(x); break; }
    case 'tkind': t.parentElement.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b === t)); break;
    case 'title-save': {
      const kind = (dlg.querySelector('#tKind [aria-pressed="true"]') || {}).dataset?.v || KINDS()[0].id;
      const ser = $('#tSeries') ? $('#tSeries').value : '';
      const form = {title: $('#tTitle').value, kind: ser ? $('#tSeries').selectedOptions[0].dataset.kind : kind, hook: $('#tHook').value, notes: $('#tNotes').value, series: ser};
      const r = S.editing ? await API().title_update(S.editing, form) : await API().title_add(form);
      if (!r.ok) { toast(S.editing ? "Couldn't save" : "Couldn't add it", r.error); break; }
      if (r.warn) toast('Already done before', r.warn);
      S.lastKind = kind; await loadTitles();
      if (t.dataset.more) { titleDialog(null); toast('Added', form.title); } else closeDialog();
      render(); break; }
    case 'move': await API().title_move(id, +t.dataset.d); await loadTitles(); render(); break;
    case 'del-one': case 'del-sel': {
      const ids = a === 'del-one' ? [id] : [...S.sel]; const items = ids.map(tById).filter(Boolean);
      const made = items.filter(x => x.files && x.files.video).length;
      S.pendingDel = ids;
      openDialog(`<div class="dlg-body"><h2>Remove ${items.length === 1 ? `"${esc(items[0].title)}"` : plural(items.length, 'title')}?</h2>
        <p>${made ? `They come off the list. Made shorts stay in their folders on disk (${plural(made, 'short')}); delete those yourself if you want.` : 'They come off the list.'}</p></div>
        <div class="dlg-foot"><button class="btn danger-solid" data-action="del-go">Remove</button><button class="btn" data-action="dlg-close" autofocus>Cancel</button></div>`); break; }
    case 'del-go': { const r = await API().title_delete(S.pendingDel || []); closeDialog(); S.sel.clear(); await loadTitles(); render();
      toast(`Removed ${plural(r.removed, 'title')}`, r.busy ? `${r.busy} being made right now stayed.` : ''); break; }
    case 'make-one': await makeTitles([id]); break;
    case 'make-sel': await makeTitles([...S.sel].filter(i => { const x = tById(i); return x && !['making', 'queued'].includes(x.status); })); break;
    case 'make-all': await makeTitles(D.titles.filter(x => x.status === 'idea').map(x => x.id)); break;
    case 'make-again': { const x = tById(id); if (!x) break;
      openDialog(`<div class="dlg-body"><h2>Make "${esc(x.title)}" again?</h2><p>The agent makes it from scratch in the same folder. The current video is replaced when the new one passes its checks.</p></div>
        <div class="dlg-foot"><button class="btn primary" data-action="make-again-go" data-id="${id}">Make again</button><button class="btn" data-action="dlg-close" autofocus>Cancel</button></div>`); break; }
    case 'make-again-go': closeDialog(); S.detail = null; await makeTitles([id]); break;
    case 'ideas-open': ideasDialog(); break;
    case 'open-insp': API().open_inspiration(id); break;
    case 'ideas-mode': ideasDialog(t.dataset.v); break;
    case 'series-open': await API().series_open(t.dataset.sid); break;
    case 'chan-menu': chanDialog(); break;
    case 'chan-switch': {
      if (id === D.channel.id) { closeDialog(); break; }
      const r = await API().channel_switch(id); closeDialog();
      if (!r.ok) { toast("Can't open that channel", r.error); break; }
      await applyChannel(r); toast(`Now on ${r.channel.name}`, 'Titles, shorts and publishing are this channel\'s now.'); break; }
    case 'ideas-go': {
      if (S.ideasMode === 'series') {
        const so = {count: Math.max(2, Math.min(10, parseInt($('#sCount').value, 10) || 5)), mix: $('#sMix').value, theme: $('#sTheme').value.trim(), name: $('#sName').value.trim()};
        lsSet('seriesOpts:' + D.channel.id, so);
        const r = await API().ideas(so.count, so.mix, so.theme, 'series', so.name); closeDialog();
        if (!r.ok) { toast("Can't ask Claude", r.error); break; }
        toast('Claude is planning the series', 'The episodes appear on the list, in order, in a minute or so.', ['Show jobs', 'show-jobs']); await pollJobs(); break;
      }
      if (S.ideasMode === 'web') {
        const wo = {count: Math.max(1, Math.min(12, parseInt($('#wCount').value, 10) || 6)), mix: $('#wMix').value, theme: $('#wTheme').value.trim(), sites: $('#wSites').value.trim()};
        lsSet('webOpts:' + D.channel.id, wo);
        const r = await API().ideas(wo.count, wo.mix, wo.theme, 'web', '', wo.sites); closeDialog();
        if (!r.ok) { toast("Can't ask Claude", r.error); break; }
        toast('Claude is reading the web', 'This takes a few minutes. The job card shows what it is reading; ideas appear on the list when it is done.', ['Show jobs', 'show-jobs']); await pollJobs(); break;
      }
      const o = {count: Math.max(1, Math.min(20, parseInt($('#iCount').value, 10) || 6)), mix: $('#iMix').value, theme: $('#iTheme').value.trim()};
      lsSet('ideasOpts:' + D.channel.id, o);
      const r = await API().ideas(o.count, o.mix, o.theme); closeDialog();
      if (!r.ok) { toast("Can't ask Claude", r.error); break; }
      toast('Claude is thinking of ideas', 'They appear on the list in a minute or so.', ['Show jobs', 'show-jobs']); await pollJobs(); break; }
    case 'open-short': S.page = S.page === 'settings' || S.page === 'publish' ? 'shorts' : S.page; $('#toastHost').innerHTML = ''; await openShort(id); break;
    case 'close-detail': if (theaterEl) exitTheater(); S.detail = null; render(); break;
    case 'fs-enter': enterTheater(t.closest('.vwrap')); break;
    case 'fs-exit': exitTheater(); break;
    case 'meta-save': { const r = await API().meta_save(id, {title: $('#mTitle').value, description: $('#mDesc').value, tags: $('#mTags').value});
      if (!r.ok) { toast("Couldn't save", r.error); break; } await loadTitles(); toast('Saved', 'The upload uses this text.'); break; }
    case 'upload-open': { const x = tById(id); if (!x) break; await loadPub();
      if (!D.pub.some(p => p.ready && p.connected)) { toast('Connect a platform first', 'Connect YouTube, Facebook or Instagram on the Publish page.', ['Publish', 'nav', 'publish']); break; }
      uploadDialog(x); break; }
    case 'upload-go': startUpload(); break;
    case 'meta-app': metaAppDialog(); break;
    case 'r2-setup': r2Dialog(); break;
    case 'r2-save': r2Save(t); break;
    case 'meta-app-save': metaAppSave(); break;
    case 'pub-connect': { t.disabled = true; toast('Finish signing in in your browser', id === 'youtube' ? "Pick your channel's Google account (the brand account), then allow access."
        : `Log in to Facebook, tick the ${D.channel.name} Page and its Instagram account, then allow access.`);
      const r = await API().publish_connect(id); await loadPub(); render();
      toast(r.ok && r.connected ? `Connected to ${r.account.title}` : "Sign-in didn't finish", r.ok ? (r.error || '') : r.error); break; }
    case 'pub-disconnect': await API().publish_disconnect(id); await loadPub(); render(); toast('Disconnected'); break;
    case 'yt-client': { const r = await API().yt_choose_client(); if (r.ok) { await loadPub(); render(); toast('Client file saved', 'Now press Connect.'); } else if (r.error) toast("That file can't be used", r.error); break; }
    case 'stats-refresh': { t.disabled = true; const r = await API().stats_refresh(); t.disabled = false;
      if (!r.ok) { toast("Couldn't read stats", r.error); break; } await loadTitles(); render(); toast(`Stats updated for ${plural(r.count, 'short')}`, r.warning || 'Claude reads them when it suggests ideas and makes shorts.'); break; }
    case 'open-url': e.preventDefault(); API().open_url(t.dataset.url); break;
    case 'open-folder': API().open_folder(t.dataset.k); break;
    case 'open-channel-file': API().open_channel_file(t.dataset.f); break;
    case 'reveal': API().reveal(t.dataset.p); break;
    case 'pick-folder': { const r = await API().pick_folder(t.dataset.k); if (r) { S.settings[t.dataset.k] = r; render(); toast('Folder changed', r); } break; }
    case 'theme': S.settings.theme = t.dataset.v; setTheme(t.dataset.v); API().settings_set({theme: t.dataset.v}); render(); break;
    case 'cancel': await API().cancel_job(id); toast('Stopping', 'A stopped short is marked failed; make it again any time.'); await pollJobs(); render(); break;
    case 'retry-job': { const r = await API().retry_job(id); if (!r.ok) { toast("Can't retry", r.error); break; } toast('Retrying'); await pollJobs(); render(); break; }
    case 'ai-mode': D.ai = await API().ai_set({ai_mode: t.dataset.v}); render(); break;
    case 'ai-login': await API().ai_login(D.ai.account); toast('Sign-in opened', 'Finish it in the browser.'); setTimeout(loadAi, 15000); break;
    case 'ai-key-save': { const v = ($('#aiKey') || {}).value || ''; if (!v.trim()) { toast('Paste a key first'); break; }
      const r = await API().ai_set_key(v); if (!r.ok) { toast('Key not saved', r.error); break; } D.ai = r.status; toast('API key saved'); render(); break; }
    case 'gem-key-save': { const v = ($('#gemKey') || {}).value || ''; if (!v.trim()) { toast('Paste a key first'); break; }
      const r = await API().gemini_set_key(v); if (!r.ok) { toast('Key not saved', r.error); break; } D.gemini = r.key; toast('Gemini key saved', 'Press Test to hear the voice.'); render(); break; }
    case 'tts-test': { t.disabled = true; const old = t.innerHTML; t.innerHTML = `${ic('loader', 'spin')}Speaking…`;
      const r = await API().tts_test($('#chVoice').value); t.disabled = false; t.innerHTML = old;
      if (!r.ok) { toast("The voice test didn't work", r.error); break; }
      const au = $('#audio'); au.src = mediaUrl(r.path); au.volume = 0.8; au.play().catch(() => toast("Couldn't play the test")); break; }
    case 'setup-open': S.setup = true; D.setupItems = null; render(); D.setupItems = await API().setup_check(); render(); break;
    case 'setup-recheck': D.setupItems = null; render(); D.setupItems = await API().setup_check(); render(); break;
    case 'setup-done': S.setup = false; S.settings.setup_done = true; API().settings_set({setup_done: true}); render(); break;
  }
});
document.addEventListener('input', e => { if (e.target.id === 'q') { S.q = e.target.value; const pos = e.target.selectionStart; render(); const q = $('#q'); if (q) { q.focus(); q.setSelectionRange(pos, pos); } } });
document.addEventListener('change', e => {
  const id = e.target.id, v = e.target.value;
  if (id === 'chName' && v.trim()) saveChannel({name: v.trim()});
  if (id === 'chTagline') saveChannel({tagline: v.trim()});
  if (id === 'chTags') saveChannel({hashtags: v.split(/[\s,]+/).filter(Boolean).map(x => x.startsWith('#') ? x : '#' + x)});
  if (id === 'chVoice') saveChannel({voice: v});
  if (id === 'chStyle') saveChannel({voice_style: v.trim()});
  if (id === 'chTts') saveChannel({tts_model: v});
  if (id === 'setShortModel') { S.settings.short_model = v; API().settings_set({short_model: v}); }
  if (id === 'setIdeasModel') { S.settings.ideas_model = v; API().settings_set({ideas_model: v}); }
  if (id === 'setJobs') { S.settings.jobs_at_once = +v; API().settings_set({jobs_at_once: +v}); }
});
/* ---------- video player with an in-app full screen (as in Highlight Studio) ----------
   The browser's own full screen only fills the app's web area and leaves the window's title bar
   showing, with no way out except Esc. This mode makes the window itself full screen and shows an
   "Exit full screen" button at the top, which hides while the mouse is still. */
function videoBox(path, title, mtime, poster) {
  return `<div class="vwrap portrait"><video controls preload="metadata" controlslist="nofullscreen nodownload noremoteplayback" disablepictureinpicture
    ${poster ? `poster="${mediaUrl(poster, mtime)}"` : ''} src="${mediaUrl(path, mtime)}"></video>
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
document.addEventListener('fullscreenchange', () => {  // fallback if the browser's own full screen still gets triggered
  const fe = document.fullscreenElement;
  if (fe && fe.tagName === 'VIDEO') { document.exitFullscreen().catch(() => {}); enterTheater(fe.closest('.vwrap')); }
});
document.addEventListener('mousemove', () => { if (theaterEl) wakeTheater(); }, true);
document.addEventListener('keydown', e => {
  if (theaterEl && e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); exitTheater(); }
}, true);

document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && dlg.open && e.target.id === 'tTitle') { e.preventDefault(); dlg.querySelector('[data-action="title-save"]').click(); }
});

// videos remember the last volume/mute you set (50% the first time), as in Highlight Studio;
// media events don't bubble, so listen in the capture phase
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

/* ---------- boot ---------- */
async function boot() {
  const init = await API().init();
  K = init.token; S.settings = init.settings; D.channel = init.channel; D.channels = init.channels; D.voices = init.voices; D.roots = init.roots;
  setTheme(S.settings.theme || 'dark');
  S.page = ['titles', 'shorts', 'publish', 'settings'].includes(S.settings.last_page) ? S.settings.last_page : 'titles';
  const open = /open=([a-z]+)(?::([a-z]+))?/.exec(location.hash || '');
  if (open) S.page = open[1];
  await loadTitles(); render();
  await pollJobs();
  if (S.page === 'publish') loadPub().then(render); else loadPub();
  loadAi();
  if ((open && open[2] === 'setup') || S.settings.setup_done === false) { S.page = 'settings'; S.setup = true; render(); D.setupItems = await API().setup_check(); render(); }
  let tick = 0;
  setInterval(() => {
    tick++;
    const busy = D.jobs.some(j => j.state === 'running' || j.state === 'queued');
    if (document.hidden ? tick % 10 === 0 : (busy || tick % 4 === 0)) pollJobs();
  }, 1000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) pollJobs(); });
}
if (window.pywebview && window.pywebview.api) boot(); else window.addEventListener('pywebviewready', boot);
})();
