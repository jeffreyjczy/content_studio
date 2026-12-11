import React from 'react';
import {Label, MONO, Note, Theme, done, pop, since, tone, useClock} from './common';
import {ChalkObject, Tag, VALUE_ON_OBJECT} from './Objects';

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const cellStyle = (w: number, h: number, bg: string, border: string, th: Theme): React.CSSProperties => ({
  width: w, height: h, borderRadius: 16, background: bg, border: `3px solid ${border}`, display: 'flex', alignItems: 'center',
  justifyContent: 'center', fontFamily: th.mono, fontWeight: 600, color: th.text, boxSizing: 'border-box'});

/* ---------- Array ----------
   values: the cells. label: name above ("nums"). steps (absolute times), cumulative:
   {at, pointers: {i: 0, j: 4}} moves pointers (null hides one); {at, swap: [a, b]} swaps two cells (animated);
   {at, set: {"3": 7}} changes values; {at, mark: {"2": "found", "0-1": "done"}} colours cells (a range "a-b" works;
   names: active, compare, visited, done, found, bad, dim, pivot, window or any colour; "" clears);
   {at, window: [l, r]} draws a bracket over l..r (null to hide); {at, note: "..."} the line under the array.
   indices: show index numbers under the cells (default true).
   item: draw each value as a real object (Objects.tsx: "durian", "ball", "orange", "coin"…; or one kind per cell
   as a list) with the value on a chalk tag under it (on the object for ball/coin). Marks glow around the object. */
type ArrStep = {at?: number; pointers?: Record<string, number | null>; swap?: [number, number]; set?: Record<string, any>;
  mark?: Record<string, string>; window?: [number, number] | null; note?: string};
const PCOL = ['#4fd1c5', '#ffc861', '#ff6b81', '#c89bff', '#6fb6ff'];

export const ArrayViz: React.FC<{values: any[]; label?: string; steps?: ArrStep[]; indices?: boolean; item?: string | string[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, n = p.values.length;
  const kindOf = (id: number) => (Array.isArray(p.item) ? p.item[id] : p.item) || '';
  const objects = !!p.item;
  const w = Math.min(objects ? 170 : 150, Math.floor(960 / n) - 12), gap = 12;
  const tagFs = Math.min(58, Math.max(30, w * 0.4));
  const h = objects ? w + Math.round(tagFs * 1.35) : Math.min(150, Math.max(90, w));
  const fs = Math.min(64, Math.max(28, w * 0.42));
  const steps = done(p.steps, T);
  // cumulative state
  const pos = p.values.map((_, i) => ({from: i, to: i, at: -1}));   // per cell id: slot animation
  const slotOf = p.values.map((_, i) => i);                          // cell id -> slot
  const val: {v: any; at: number}[] = p.values.map((v) => ({v, at: -1}));
  const marks: Record<number, {c: string; at: number}> = {};
  const ptr: Record<string, {from: number | null; to: number | null; at: number}> = {};
  let win: {v: [number, number] | null; at: number} = {v: null, at: -1}, note: {v?: string; at?: number} = {};
  const range = (k: string) => { const m = /^(\d+)-(\d+)$/.exec(k); if (!m) return [+k]; const out = []; for (let i = +m[1]; i <= +m[2]; i++) out.push(i); return out; };
  for (const s of steps) {
    const at = s.at ?? 0;
    if (s.swap) {
      const [a, b] = s.swap; const ida = slotOf.indexOf(a), idb = slotOf.indexOf(b);
      if (ida >= 0 && idb >= 0) { pos[ida] = {from: a, to: b, at}; pos[idb] = {from: b, to: a, at}; slotOf[ida] = b; slotOf[idb] = a; }
    }
    if (s.set) for (const [k, v] of Object.entries(s.set)) for (const i of range(k)) { const id = slotOf.indexOf(i); if (id >= 0) val[id] = {v, at}; }
    if (s.mark) for (const [k, c] of Object.entries(s.mark)) for (const i of range(k)) marks[i] = {c, at};
    if (s.pointers) for (const [name, i] of Object.entries(s.pointers)) ptr[name] = {from: ptr[name]?.to ?? i, to: i, at};
    if (s.window !== undefined) win = {v: s.window, at};
    if (s.note) note = {v: s.note, at};
  }
  const x = (slot: number) => slot * (w + gap);
  const totalW = n * (w + gap) - gap;
  const names = Object.keys(ptr);
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: totalW, height: h + 210}}>
        {win.v ? (() => { const k = since(T, win.at); return <div style={{position: 'absolute', left: x(win.v[0]) - 8, width: x(win.v[1]) - x(win.v[0]) + w + 16, top: -16,
          height: h + 32, border: `4px solid ${th.violet}`, borderRadius: 22, opacity: k, background: `${th.violet}14`}} />; })() : null}
        {p.values.map((_, id) => {
          const pa = pos[id], k = since(T, pa.at, 0.5);
          const slot = lerp(pa.from, pa.to, k), lift = pa.at >= 0 && k < 1 ? Math.sin(k * Math.PI) * (pa.to > pa.from ? -70 : 70) : 0;
          const m = marks[slotOf[id]], mk = m ? since(T, m.at, 0.25) : 0;
          const c = m && m.c ? tone(m.c, th) : null;
          const vk = val[id].at >= 0 ? pop(since(T, val[id].at, 0.3)) : 1;
          if (objects) {
            const kind = kindOf(id), on = VALUE_ON_OBJECT.includes(kind);
            return <div key={id} style={{position: 'absolute', left: x(slot), top: lift, width: w, height: h, display: 'flex', flexDirection: 'column', alignItems: 'center',
              transform: `scale(${c ? 1 + 0.06 * mk : 1})`}}>
              <div style={{transform: `scale(${vk})`}}><ChalkObject kind={kind} size={w} value={on ? val[id].v : undefined} glow={c ? c : undefined} /></div>
              {on ? null : <Tag text={val[id].v} size={tagFs} th={th} color={c ? c : undefined} />}
            </div>;
          }
          return <div key={id} style={{position: 'absolute', left: x(slot), top: lift,
            ...cellStyle(w, h, c ? `${c}${Math.round(0x30 * mk).toString(16).padStart(2, '0')}` : th.panel, c ? c : th.line, th), fontSize: fs,
            boxShadow: c ? `0 0 ${30 * mk}px ${c}55` : 'none'}}><span style={{transform: `scale(${vk})`}}>{String(val[id].v)}</span></div>;
        })}
        {p.indices !== false ? p.values.map((_, i) => <div key={i} style={{position: 'absolute', left: x(i), width: w, top: h + 10, textAlign: 'center',
          fontFamily: th.mono, fontSize: 26, color: th.dim}}>{i}</div>) : null}
        {names.map((name, k) => {
          const pt = ptr[name]; if (pt.to === null || pt.to === undefined) return null;
          const kk = since(T, pt.at, 0.4), from = pt.from ?? pt.to, slot = lerp(from, pt.to, kk);
          const same = names.slice(0, k).filter((o) => ptr[o].to === pt.to).length;   // stack labels that share a cell
          const col = PCOL[k % PCOL.length];
          return <div key={name} style={{position: 'absolute', left: x(slot), width: w, top: h + 50 + same * 58, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
            <div style={{width: 0, height: 0, borderLeft: '16px solid transparent', borderRight: '16px solid transparent', borderBottom: `22px solid ${col}`}} />
            <div style={{fontFamily: th.mono, fontSize: 34, fontWeight: 700, color: col, marginTop: 2}}>{name}</div></div>;
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Grid (DP table, matrix, board) ----------
   rows, cols, or values: 2D array (null = empty). rowLabels / colLabels. label above.
   reveal: {from, to} fills the given values cell by cell in row order between two times (or order: "col").
   steps: {at, cells: [[r, c, value?]], color?} sets / colours cells; {at, arrows: [[[r1,c1],[r2,c2]], ...]} draws
   "comes from" arrows (null clears); {at, note}. */
type GridStep = {at?: number; cells?: [number, number, any?][]; color?: string; arrows?: [[number, number], [number, number]][] | null; note?: string};
export const Grid: React.FC<{rows?: number; cols?: number; values?: any[][]; rowLabels?: any[]; colLabels?: any[]; label?: string;
  reveal?: {from: number; to: number; order?: 'row' | 'col'}; steps?: GridStep[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const R = p.values?.length ?? p.rows ?? 3, C = p.values?.[0]?.length ?? p.cols ?? 3;
  const lab = p.rowLabels ? 1 : 0;
  const s = Math.min(130, Math.floor(940 / (C + lab)) - 8, Math.floor(720 / (R + (p.colLabels ? 1 : 0))) - 8), gap = 8;
  const fs = Math.max(22, s * 0.4);
  const cells: {v: any; at: number; c?: string; cat?: number}[][] = Array.from({length: R}, (_, r) => Array.from({length: C}, (_, c) => ({v: null, at: -1})));
  if (p.values && !p.reveal) p.values.forEach((row, r) => row.forEach((v, c) => { cells[r][c].v = v; }));
  if (p.values && p.reveal) {
    const order: [number, number][] = [];
    if (p.reveal.order === 'col') for (let c = 0; c < C; c++) for (let r = 0; r < R; r++) order.push([r, c]);
    else for (let r = 0; r < R; r++) for (let c = 0; c < C; c++) order.push([r, c]);
    const filled = order.filter(([r, c]) => p.values![r][c] !== null && p.values![r][c] !== undefined);
    filled.forEach(([r, c], i) => { const at = p.reveal!.from + (p.reveal!.to - p.reveal!.from) * (i / Math.max(1, filled.length - 1));
      if (at <= T) cells[r][c] = {v: p.values![r][c], at}; });
  }
  let arrows: {v: GridStep['arrows']; at: number} = {v: null, at: -1}, note: {v?: string; at?: number} = {};
  for (const st of done(p.steps, T)) {
    const at = st.at ?? 0;
    for (const [r, c, v] of st.cells || []) if (cells[r]?.[c]) { if (v !== undefined) { cells[r][c].v = v; cells[r][c].at = at; } if (st.color !== undefined) { cells[r][c].c = st.color; cells[r][c].cat = at; } }
    if (st.arrows !== undefined) arrows = {v: st.arrows, at};
    if (st.note) note = {v: st.note, at};
  }
  const X = (c: number) => (c + lab) * (s + gap), Y = (r: number) => (r + (p.colLabels ? 1 : 0)) * (s + gap);
  const W = (C + lab) * (s + gap) - gap, H = (R + (p.colLabels ? 1 : 0)) * (s + gap) - gap;
  const ak = since(T, arrows.at, 0.4);
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: W, height: H}}>
        {p.colLabels?.map((l, c) => <div key={c} style={{position: 'absolute', left: X(c), top: 0, width: s, height: s, display: 'flex', alignItems: 'flex-end',
          justifyContent: 'center', paddingBottom: 8, boxSizing: 'border-box', fontFamily: th.mono, fontSize: fs * 0.8, color: th.dim}}>{String(l)}</div>)}
        {p.rowLabels?.map((l, r) => <div key={r} style={{position: 'absolute', left: 0, top: Y(r), width: s, height: s, display: 'flex', alignItems: 'center',
          justifyContent: 'flex-end', paddingRight: 14, boxSizing: 'border-box', fontFamily: th.mono, fontSize: fs * 0.8, color: th.dim}}>{String(l)}</div>)}
        {cells.map((row, r) => row.map((cell, c) => {
          const col = cell.c ? tone(cell.c, th) : null, ck = cell.cat !== undefined ? since(T, cell.cat, 0.25) : 0;
          const vk = cell.at >= 0 ? pop(since(T, cell.at, 0.3)) : 1;
          return <div key={`${r}-${c}`} style={{position: 'absolute', left: X(c), top: Y(r), ...cellStyle(s, s, col ? `${col}33` : th.panel, col ? col : th.line, th),
            fontSize: fs, borderRadius: 12, boxShadow: col ? `0 0 ${24 * ck}px ${col}55` : 'none'}}>
            {cell.v !== null && cell.v !== undefined ? <span style={{transform: `scale(${vk})`, opacity: Math.min(1, vk * 1.5)}}>{String(cell.v)}</span> : null}</div>;
        }))}
        {arrows.v ? <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible', opacity: ak}}>
          <defs><marker id="ga" markerWidth="10" markerHeight="10" refX="7" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill={th.warn} /></marker></defs>
          {arrows.v.map(([[r1, c1], [r2, c2]], i) => { const x1 = X(c1) + s / 2, y1 = Y(r1) + s / 2, x2 = X(c2) + s / 2, y2 = Y(r2) + s / 2;
            const k = 1 - (s * 0.42) / Math.max(1, Math.hypot(x2 - x1, y2 - y1));
            return <line key={i} x1={x1} y1={y1} x2={x1 + (x2 - x1) * k * ak} y2={y1 + (y2 - y1) * k * ak} stroke={th.warn} strokeWidth={6} markerEnd="url(#ga)" />; })}
        </svg> : null}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Linked list ----------
   values. steps: {at, pointers: {prev: null, curr: 0, next: 1}} (labels under nodes; null hides);
   {at, link: {"1": 0}} re-points node 1's arrow to node 0 ("1": null = points to nothing, drawn as a ground);
   {at, mark: {"2": "done"}}; {at, note}. Arrows start as i -> i+1, the last -> null. */
type ListStep = {at?: number; pointers?: Record<string, number | null>; link?: Record<string, number | null>; mark?: Record<string, string>; note?: string};
export const LinkedList: React.FC<{values: any[]; label?: string; steps?: ListStep[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, n = p.values.length;
  const gapW = 70, w = Math.min(130, Math.floor((960 - (n - 1) * gapW - 60) / n)), h = w;
  const links: {to: number | null; at: number}[] = p.values.map((_, i) => ({to: i + 1 < n ? i + 1 : null, at: -1}));
  const marks: Record<number, {c: string; at: number}> = {};
  const ptr: Record<string, {from: number | null; to: number | null; at: number}> = {};
  let note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) {
    const at = s.at ?? 0;
    if (s.link) for (const [k, v] of Object.entries(s.link)) links[+k] = {to: v, at};
    if (s.mark) for (const [k, c] of Object.entries(s.mark)) marks[+k] = {c, at};
    if (s.pointers) for (const [name, i] of Object.entries(s.pointers)) ptr[name] = {from: ptr[name]?.to ?? i, to: i, at};
    if (s.note) note = {v: s.note, at};
  }
  const X = (i: number) => i * (w + gapW);
  const W = X(n - 1) + w + 60;
  const names = Object.keys(ptr);
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: W, height: h + 300}}>
        <svg width={W} height={h + 300} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
          <defs><marker id="la" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill={th.text} /></marker></defs>
          {links.map((l, i) => {
            const k = since(T, l.at, 0.45), cy = h / 2;
            if (l.to === null) return <g key={i} opacity={l.at < 0 ? 1 : k}><line x1={X(i) + w} y1={cy} x2={X(i) + w + 34} y2={cy} stroke={th.dim} strokeWidth={5} />
              <line x1={X(i) + w + 34} y1={cy - 18} x2={X(i) + w + 34} y2={cy + 18} stroke={th.dim} strokeWidth={5} /></g>;
            const fwd = l.to > i, x1 = fwd ? X(i) + w : X(i), x2 = fwd ? X(l.to) : X(l.to) + w;
            const bend = Math.abs(l.to - i) > 1 || !fwd ? (fwd ? -1 : 1) * (40 + 30 * Math.abs(l.to - i)) : 0;
            const y1 = cy + (fwd ? 0 : 20), path = `M${x1},${y1} Q${(x1 + x2) / 2},${y1 + bend} ${x2},${y1}`;
            return <path key={i} d={path} fill="none" stroke={fwd ? th.text : th.accent} strokeWidth={5} markerEnd="url(#la)" opacity={l.at < 0 ? 0.85 : 0.3 + 0.7 * k}
              strokeDasharray="1000" strokeDashoffset={l.at < 0 ? 0 : 1000 * (1 - k)} />;
          })}
        </svg>
        {p.values.map((v, i) => {
          const m = marks[i], c = m ? tone(m.c, th) : null, mk = m ? since(T, m.at, 0.25) : 0;
          return <div key={i} style={{position: 'absolute', left: X(i), top: 0, ...cellStyle(w, h, c ? `${c}33` : th.panel, c ?? th.line, th), borderRadius: h / 2,
            fontSize: Math.max(26, w * 0.4), boxShadow: c ? `0 0 ${26 * mk}px ${c}66` : 'none'}}>{String(v)}</div>;
        })}
        {names.map((name, k) => {
          const pt = ptr[name]; if (pt.to === null || pt.to === undefined) return null;
          const kk = since(T, pt.at, 0.4), xx = lerp(X(pt.from ?? pt.to), X(pt.to), kk);
          const same = names.slice(0, k).filter((o) => ptr[o].to === pt.to).length, col = PCOL[k % PCOL.length];
          return <div key={name} style={{position: 'absolute', left: xx, width: w, top: h + 70 + same * 58, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
            <div style={{width: 0, height: 0, borderLeft: '16px solid transparent', borderRight: '16px solid transparent', borderBottom: `22px solid ${col}`}} />
            <div style={{fontFamily: th.mono, fontSize: 32, fontWeight: 700, color: col}}>{name}</div></div>;
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Stack / queue ----------
   kind: stack (vertical, top up) | queue (horizontal, front left). items: starting contents.
   steps: {at, push: v} | {at, pop: true} | {at, mark: "top"|"front", color} | {at, note}. */
type SQStep = {at?: number; push?: any; pop?: boolean; note?: string};
/* item: draw the pieces as real objects: a pile of plates/books/boxes/coins for a stack (the top one glows), a line
   of objects for a queue, each with its value written on it. */
export const StackQueue: React.FC<{kind?: 'stack' | 'queue'; items?: any[]; label?: string; steps?: SQStep[]; item?: string; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, stack = (p.kind ?? 'stack') === 'stack';
  type It = {v: any; in: number; out?: number; id: number};
  let id = 0;
  const live: It[] = (p.items || []).map((v) => ({v, in: -1, id: id++}));
  const gone: It[] = [];
  let note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) {
    const at = s.at ?? 0;
    if (s.push !== undefined) live.push({v: s.push, in: at, id: id++});
    if (s.pop && live.length) { const it = stack ? live.pop()! : live.shift()!; it.out = at; gone.push(it); }
    if (s.note) note = {v: s.note, at};
  }
  const s = 120, gap = 14;
  const all = [...live, ...gone.filter((g) => T - (g.out ?? 0) < 0.5)];
  if (p.item) {
    const P = stack ? 420 : 160, step = stack ? 108 : P + 16;   // piece size; distance between pieces
    const height = stack ? 820 : 300, width = stack ? 760 : 960;   // a stack leaves room on the right for the value tags
    return (
      <>
        <Label text={p.label} th={th} />
        <div style={{position: 'relative', width, height}}>
          {stack ? <div style={{position: 'absolute', left: 10, right: 10, bottom: 0, height: 10, borderRadius: 5, background: th.line}} /> : null}
          {all.map((it) => {
            const idx = live.indexOf(it), kIn = it.in >= 0 ? since(T, it.in, 0.4) : 1, kOut = it.out !== undefined ? since(T, it.out, 0.4) : 0;
            const slot = idx >= 0 ? idx : stack ? live.length : -1;
            const hot = stack ? idx === live.length - 1 : idx === 0;
            const pos: React.CSSProperties = stack
              ? {left: (width - P) / 2 - 90, bottom: 4 + slot * step - P * 0.24 + (1 - kIn) * 300 + kOut * 300}
              : {left: 20 + slot * step + (1 - kIn) * 300 - kOut * 300, top: 40};
            return <div key={it.id} style={{position: 'absolute', ...pos, width: P, height: P, opacity: (1 - kOut) * Math.min(1, kIn * 1.5)}}>
              <ChalkObject kind={p.item!} size={P} glow={hot ? th.accent : undefined} />
              {!stack || hot ? <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', paddingTop: stack ? P * 0.1 : 0,
                fontFamily: th.mono, fontWeight: 800, fontSize: stack ? 76 : 50, color: hot ? '#1f6f68' : '#2a2a2a'}}>{String(it.v)}</div> : null}
              {/* in a pile the piece above hides each value, so every piece also gets a chalk tag beside it */}
              {stack ? <div style={{position: 'absolute', left: P + 18, top: P * 0.5 + P * 0.05, transform: 'translateY(-50%)', display: 'flex', alignItems: 'center', gap: 10,
                fontFamily: th.mono, fontWeight: 800, fontSize: 64, color: hot ? th.accent : th.text, whiteSpace: 'nowrap'}}>
                <span style={{color: th.dim, fontSize: 44}}>←</span>{String(it.v)}</div> : null}
            </div>;
          })}
        </div>
        <Note text={note.v} at={note.at} T={T} th={th} />
      </>
    );
  }
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: stack ? 300 : 960, height: stack ? 760 : 260}}>
        {stack ? <div style={{position: 'absolute', left: 60, bottom: 0, width: 180, height: 740, borderLeft: `5px solid ${th.line}`, borderRight: `5px solid ${th.line}`,
          borderBottom: `5px solid ${th.line}`, borderRadius: '0 0 18px 18px'}} /> : null}
        {all.map((it) => {
          const idx = live.indexOf(it), kIn = it.in >= 0 ? since(T, it.in, 0.4) : 1, kOut = it.out !== undefined ? since(T, it.out, 0.4) : 0;
          const slot = idx >= 0 ? idx : stack ? live.length : -1;
          const style: React.CSSProperties = stack
            ? {left: 90, bottom: 14 + slot * (s * 0.55 + gap) + (1 - kIn) * 260 + kOut * 260, width: 120, height: s * 0.55}
            : {left: 20 + slot * (s + gap) + (1 - kIn) * 300 - kOut * 300, top: 60, width: s, height: s};
          const top = idx === live.length - 1 && stack, front = idx === 0 && !stack;
          return <div key={it.id} style={{position: 'absolute', ...style, ...cellStyle(style.width as number, style.height as number,
            top || front ? `${th.accent}33` : th.panel, top || front ? th.accent : th.line, th), fontSize: 40, opacity: (1 - kOut) * Math.min(1, kIn * 1.5)}}>{String(it.v)}</div>;
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Hash map ----------
   label. steps: {at, set: [key, value]} adds or updates a row; {at, get: key, hit?: bool} flashes a lookup
   (green found / red missing); {at, note}. */
type MapStep = {at?: number; set?: [any, any]; get?: any; hit?: boolean; note?: string};
export const HashMap: React.FC<{label?: string; entries?: [any, any][]; steps?: MapStep[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const rows: {k: any; v: any; at: number; vat: number}[] = (p.entries || []).map(([k, v]) => ({k, v, at: -1, vat: -1}));
  let look: {k: any; at: number; hit: boolean} | null = null, note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) {
    const at = s.at ?? 0;
    if (s.set) { const r = rows.find((x) => String(x.k) === String(s.set![0])); if (r) { r.v = s.set[1]; r.vat = at; } else rows.push({k: s.set[0], v: s.set[1], at, vat: at}); }
    if (s.get !== undefined) look = {k: s.get, at, hit: s.hit ?? rows.some((x) => String(x.k) === String(s.get))};
    if (s.note) note = {v: s.note, at};
  }
  const rh = Math.min(96, Math.floor(700 / Math.max(4, rows.length + 1)));
  const lk = look ? since(T, look.at, 0.3) : 0, lfade = look ? Math.max(0, 1 - (T - look.at - 1.2) / 0.5) : 0;
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{width: 720, borderRadius: 22, overflow: 'hidden', border: `2px solid ${th.line}`, background: th.panel}}>
        <div style={{display: 'flex', fontFamily: th.mono, fontSize: 32, color: th.dim, borderBottom: `2px solid ${th.line}`}}>
          <div style={{flex: 1, padding: '16px 28px'}}>key</div><div style={{flex: 1, padding: '16px 28px', borderLeft: `2px solid ${th.line}`}}>value</div></div>
        {rows.map((r, i) => {
          const k = r.at >= 0 ? since(T, r.at, 0.35) : 1, vk = r.vat >= 0 ? pop(since(T, r.vat, 0.3)) : 1;
          const hit = look && String(look.k) === String(r.k) ? lk * lfade : 0;
          return <div key={i} style={{display: 'flex', height: rh, alignItems: 'center', fontFamily: th.mono, fontSize: Math.min(44, rh * 0.48), color: th.text,
            borderTop: i ? `2px solid ${th.line}` : 'none', opacity: k, transform: `translateX(${(1 - k) * 60}px)`,
            background: hit ? `${th.good}${Math.round(hit * 0x40).toString(16).padStart(2, '0')}` : 'transparent'}}>
            <div style={{flex: 1, padding: '0 28px'}}>{String(r.k)}</div>
            <div style={{flex: 1, padding: '0 28px', borderLeft: `2px solid ${th.line}`, height: '100%', display: 'flex', alignItems: 'center'}}>
              <span style={{transform: `scale(${vk})`}}>{String(r.v)}</span></div></div>;
        })}
      </div>
      {look && !look.hit && lfade > 0 ? <div style={{marginTop: 20, fontFamily: th.mono, fontSize: 36, color: th.bad, opacity: lk * lfade}}>{`${String(look.k)} not found`}</div> : null}
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};
