/* Content Studio shell, shared by both pages (highlights on one port, shorts on the other).
   - CS_API(): the page's API, a Proxy over the one js_api object (h_* or s_* methods; cs_* stay as they are)
   - the channel picker in the top bar (switching to the other side's channel loads that side's page)
   - the accent and background tint of the current channel (dark and light)
   - "Other channels" in the Jobs panel: every other channel's jobs, live, with Open channel and Cancel
   The page says which side it is with <html data-side="highlights|shorts">. */
(() => {
  const SIDE = document.documentElement.dataset.side || 'highlights';
  const PFX = SIDE === 'shorts' ? 's_' : 'h_';
  let proxy = null;
  window.CS_API = () => {
    const a = window.pywebview && window.pywebview.api;
    if (!a) return a;
    if (!proxy || proxy.__raw !== a) {
      proxy = new Proxy(a, {get: (t, n) => n === '__raw' ? t : (typeof n === 'string' && !n.startsWith('cs_') && (PFX + n) in t) ? t[PFX + n] : t[n]});
    }
    return proxy;
  };
  const RAW = () => window.pywebview && window.pywebview.api;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

  /* ---------- colours ---------- */
  const rgb = (h) => { h = String(h || '').replace('#', ''); if (h.length === 3) h = [...h].map((c) => c + c).join(''); const v = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); return v.some(isNaN) ? [165, 147, 255] : v; };
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const hex = (c) => '#' + c.map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, '0')).join('');
  const rgba = (c, a) => `rgba(${c.join(',')},${a})`;
  const W = [255, 255, 255], K = [0, 0, 0];
  const VARS = ['--accent', '--accent-hover', '--accent-fg', '--accent-soft', '--bg', '--surface', '--card', '--card-hover', '--stroke',
    '--stroke-strong', '--fg', '--fg2', '--fg3', '--muted-soft', '--hover', '--cs-glow'];
  const isLight = () => { const t = document.documentElement.getAttribute('data-theme'); return t === 'light' || (!t && !matchMedia('(prefers-color-scheme: dark)').matches); };
  function paint(ch) {
    if (!ch) return;
    const st = document.documentElement.style, light = isLight();
    const A = rgb(ch.accent), v = {};
    if (!light) {
      const m = (base, t) => hex(mix(rgb(base), A, t));
      Object.assign(v, {'--accent': hex(A), '--accent-hover': hex(mix(A, W, .15)), '--accent-fg': hex(mix(A, K, .82)), '--accent-soft': m('#12121c', .24),
        '--bg': m('#09090f', .05), '--surface': m('#0e0e17', .06), '--card': m('#15151f', .08), '--card-hover': m('#1b1b27', .10),
        '--stroke': m('#24242e', .14), '--stroke-strong': m('#33333f', .18), '--fg': m('#ffffff', .04), '--fg2': m('#c6c6cf', .10),
        '--fg3': m('#8c8c98', .14), '--muted-soft': m('#1e1e29', .10), '--hover': rgba(A, .08), '--cs-glow': rgba(A, .11)});
    } else {
      const L = ch.accent_light ? rgb(ch.accent_light) : mix(A, K, .35);
      const m = (base, t) => hex(mix(rgb(base), L, t));
      Object.assign(v, {'--accent': hex(L), '--accent-hover': hex(mix(L, W, .12)), '--accent-fg': '#ffffff', '--accent-soft': m('#ffffff', .12),
        '--bg': m('#f3f3f3', .035), '--surface': m('#fafafa', .02), '--card': '#ffffff', '--card-hover': m('#f6f6f6', .035),
        '--stroke': m('#e3e3e3', .06), '--stroke-strong': m('#cfcfcf', .08), '--muted-soft': m('#ececec', .05),
        '--hover': rgba(L, .06), '--cs-glow': rgba(L, .07)});
    }
    for (const k of VARS) { if (v[k]) st.setProperty(k, v[k]); else st.removeProperty(k); }
    document.documentElement.style.setProperty('--cs-ch', ch.accent);
  }

  /* ---------- state ---------- */
  let CS = null, menuOpen = false, jobs = [];
  const current = () => CS && CS.channels.find((c) => c.id === (SIDE === 'shorts' ? CS.shorts_channel : (CS.channels.find((x) => x.type === 'highlights') || {}).id));
  async function refresh() {
    try { CS = await RAW().cs_state(); } catch (_) { return; }
    paint(current()); renderPicker();
  }
  window.CS_REFRESH = refresh;

  /* ---------- channel picker ---------- */
  const ICON = {
    highlights: '<svg viewBox="0 0 20 20" class="ic"><path d="M6.5 4.5v11l9-5.5z" fill="currentColor" stroke="none"/></svg>',
    shorts: '<svg viewBox="0 0 20 20" class="ic"><path d="M7 6l-4 4 4 4M13 6l4 4-4 4"/></svg>',
  };
  const chev = '<svg viewBox="0 0 20 20" class="ic cs-chev"><path d="M6 8l4 4 4-4"/></svg>';
  function renderPicker() {
    const host = document.getElementById('csChan');
    if (!host || !CS) return;
    const cur = current() || {};
    const others = Object.entries(CS.running || {}).filter(([id]) => id !== cur.id).reduce((n, [, k]) => n + k, 0);
    const btn = `<button class="cs-chanbtn" data-cs="menu" title="Switch channel" aria-expanded="${menuOpen}">
      <span class="cs-dot" style="--c:${esc(cur.accent)}"></span><b>${esc(cur.name || 'Channel')}</b>${chev}
      ${others ? `<span class="cs-run" title="${others} job${others > 1 ? 's' : ''} running on other channels">${others}</span>` : ''}</button>`;
    const menu = !menuOpen ? '' : `<div class="cs-menu" role="menu">${CS.channels.map((c) => {
      const n = (CS.running || {})[c.id] || 0;
      return `<button class="cs-row" role="menuitem" data-cs="switch" data-id="${esc(c.id)}" ${c.id === cur.id ? 'aria-current="true"' : ''} style="--c:${esc(c.accent)}">
        <span class="cs-tile">${ICON[c.type] || ICON.shorts}</span>
        <span class="cs-grow"><b>${esc(c.name)}</b><span>${c.type === 'highlights' ? 'Gameplay highlights' : 'AI-made Shorts'}${n ? ` · ${n} job${n > 1 ? 's' : ''} running` : ''}</span></span>
        ${c.id === cur.id ? '<span class="cs-now">Open</span>' : ''}</button>`;
    }).join('')}</div>`;
    const html = btn + menu;
    if (host._h !== html) { host.innerHTML = html; host._h = html; }
  }
  async function switchTo(id) {
    menuOpen = false; renderPicker();
    const c = CS && CS.channels.find((x) => x.id === id);
    if (!c || (current() && current().id === id)) return;
    const r = await RAW().cs_switch(id);
    if (!r || !r.ok) { alert((r && r.error) || "Can't open that channel."); return; }
    if (c.type === SIDE && SIDE === 'shorts' && window.CS_LOCAL_SWITCH) {   // same page: the shorts page reloads its data
      await window.CS_LOCAL_SWITCH(id);
      await refresh(); pollJobs();
    } else {
      location.href = `http://127.0.0.1:${r.port}/`;
    }
  }

  /* ---------- other channels' jobs, inside the page's Jobs panel ---------- */
  const mmss = (s) => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60; return h ? `${h}:${String(m).padStart(2, '0')}:${String(x).padStart(2, '0')}` : `${m}:${String(x).padStart(2, '0')}`; };
  function otherJobsHTML() {
    const cur = current() || {};
    const mine = (j) => j.channel === cur.id;
    const act = jobs.filter((j) => !mine(j) && (j.state === 'running' || j.state === 'queued'));
    const done = jobs.filter((j) => !mine(j) && !(j.state === 'running' || j.state === 'queued') && Date.now() / 1000 - (j.ended || j.started || 0) < 86400).slice(0, 6);
    if (!act.length && !done.length) return '';
    const PLAT = {youtube: 'YouTube', facebook: 'Facebook', instagram: 'Instagram', tiktok: 'TikTok'};
    const KIND = {highlight: 'Highlights', merge: 'Merge', short: 'Make', ideas: 'Ideas', thumb: 'Thumbnail'};
    const label = (j) => j.kind === 'upload' ? `Upload to ${PLAT[j.platform] || 'YouTube'}` : (KIND[j.kind] || '');
    const card = (j) => {
      const st = j.state === 'running' ? `Running${j.steps && j.step != null ? ` · ${Math.min(j.step + 1, j.steps.length)} of ${j.steps.length}: ${esc(j.steps[Math.min(j.step, j.steps.length - 1)])}` : ''} · ${mmss(j.elapsed)}`
        : j.state === 'queued' ? 'Waiting' : j.state === 'done' ? `Done in ${mmss(j.elapsed)}` : j.state === 'cancelled' ? 'Cancelled' : 'Failed';
      return `<div class="job cs-job" style="--c:${esc(j.accent)}"><div class="top"><span class="cs-dot"></span><div class="grow">
        <b>${label(j) ? esc(label(j)) + ': ' : ''}${esc(j.title)}</b><span><span class="cs-tag">${esc(j.channel_name)}</span> ${st}</span>
        ${j.state === 'running' && j.activity ? `<span class="cs-act">${esc(j.activity)}</span>` : ''}</div></div>
        <div class="jobacts"><button class="btn sm ghost" data-cs="switch" data-id="${esc(j.channel)}">Open channel</button>
        ${j.state === 'running' || j.state === 'queued' ? `<button class="btn sm ghost" data-cs="cancel" data-side="${esc(j.side)}" data-jid="${esc(j.id)}">Cancel</button>` : ''}</div></div>`;
    };
    return `<div class="sectionlabel cs-label"><span>Other channels</span></div>${act.map(card).join('')}${done.map(card).join('')}`;
  }
  function placeOthers() {
    const body = document.querySelector('#flyout .flyout.jobs .flybody');
    if (!body) return;
    let box = body.querySelector(':scope > .cs-others');
    const html = otherJobsHTML();
    // above this channel's finished jobs, so other channels' running jobs are seen without scrolling
    const fin = [...body.querySelectorAll(':scope > .sectionlabel')].find((l) => /^\s*Finished/.test(l.textContent));
    if (box && fin && box.nextElementSibling !== fin) { box.remove(); box = null; }
    if (!box) { box = document.createElement('div'); box.className = 'cs-others'; if (fin) body.insertBefore(box, fin); else body.appendChild(box); }
    if (box._h !== html) { box.innerHTML = html; box._h = html; }
  }
  let pollT = null;
  async function pollJobs() {
    clearTimeout(pollT);
    try { jobs = (await RAW().cs_all_jobs()).jobs || []; } catch (_) {}
    const n = {};
    for (const j of jobs) if (j.state === 'running' || j.state === 'queued') n[j.channel] = (n[j.channel] || 0) + 1;
    if (CS) { CS.running = n; renderPicker(); }
    placeOthers();
    const open = !!document.querySelector('#flyout .flyout.jobs');
    if (!document.hidden) pollT = setTimeout(pollJobs, open ? 2000 : 10000);
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) pollJobs(); });

  /* ---------- events ---------- */
  document.addEventListener('click', async (e) => {
    const t = e.target.closest('[data-cs]');
    if (!t) { if (menuOpen && !e.target.closest('#csChan')) { menuOpen = false; renderPicker(); } return; }
    e.preventDefault(); e.stopPropagation();
    const a = t.dataset.cs;
    if (a === 'menu') { menuOpen = !menuOpen; renderPicker(); if (menuOpen) refresh(); }
    else if (a === 'switch') switchTo(t.dataset.id);
    else if (a === 'cancel') { t.disabled = true; await RAW().cs_cancel(t.dataset.side, t.dataset.jid); pollJobs(); }
  }, true);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && menuOpen) { menuOpen = false; renderPicker(); } });
  new MutationObserver(() => { placeOthers(); if (CS) paint(current()); }).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => CS && paint(current()));

  function boot() {
    new MutationObserver(() => placeOthers()).observe(document.getElementById('flyout'), {childList: true, subtree: true});
    refresh().then(pollJobs).then(() => {
      // startup flags, for checking a view: --open <page>:channels (the channel menu), --open <page>:jobs (Jobs panel;
      // the highlights page opens it itself)
      const tab = (/open=[a-z]+:([a-z]+)/.exec(location.hash || '') || [])[1];
      if (tab === 'channels') { menuOpen = true; renderPicker(); }
      if (tab === 'jobs' && SIDE === 'shorts') setTimeout(() => { const b = document.getElementById('jBtn'); if (b && b.getAttribute('aria-pressed') !== 'true') b.click(); }, 1500);
    });
  }
  if (window.pywebview && window.pywebview.api) boot(); else window.addEventListener('pywebviewready', boot);
})();
