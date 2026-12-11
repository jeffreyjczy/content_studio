import React from 'react';
import {Label, MONO, Note, Theme, done, pop, since, tone, useClock} from './common';

/* ---------- Binary tree ----------
   nodes: level order like LeetCode's [3, 9, 20, null, null, 15, 7]. label.
   grow: {from, to} builds the tree node by node (level order) between two times; else it is there from the start.
   steps: {at, mark: {"<value or #index>": "visited" | "found" | ...}} colours nodes (by value, or "#3" = 4th node in
   level order); {at, edge: [a, b], color?} lights the edge between two nodes; {at, note}. */
type TreeStep = {at?: number; mark?: Record<string, string>; edge?: [any, any]; color?: string; note?: string};
export const Tree: React.FC<{nodes: (any | null)[]; label?: string; grow?: {from: number; to: number}; steps?: TreeStep[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  // build: level order with nulls -> nodes with heap positions (for the layout)
  type N = {v: any; i: number; depth: number; pos: number; parent: number | null};
  const ns: N[] = [];
  if (p.nodes.length && p.nodes[0] !== null) {
    ns.push({v: p.nodes[0], i: 0, depth: 0, pos: 0, parent: null});
    let q = [0], k = 1;
    while (q.length && k < p.nodes.length) {
      const next: number[] = [];
      for (const pi of q) for (const side of [0, 1]) {
        if (k >= p.nodes.length) break;
        const v = p.nodes[k++];
        if (v !== null && v !== undefined) { ns.push({v, i: ns.length, depth: ns[pi].depth + 1, pos: ns[pi].pos * 2 + side, parent: pi}); next.push(ns.length - 1); }
      }
      q = next;
    }
  }
  const D = Math.max(0, ...ns.map((n) => n.depth));
  const W = 960, H = Math.min(720, 170 * (D + 1)), r = Math.max(30, Math.min(58, 900 / Math.pow(2, D) / 2.4));
  const X = (n: N) => ((n.pos + 0.5) / Math.pow(2, n.depth)) * W, Y = (n: N) => 60 + (D ? (n.depth / D) * (H - 120) : 0);
  const appear = (i: number) => (p.grow ? p.grow.from + (p.grow.to - p.grow.from) * (i / Math.max(1, ns.length - 1)) : -1);
  const find = (key: string) => key.startsWith('#') ? ns[+key.slice(1)] : ns.find((n) => String(n.v) === key);
  const marks: Record<number, {c: string; at: number}> = {}, edges: Record<string, {c: string; at: number}> = {};
  let note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) {
    const at = s.at ?? 0;
    if (s.mark) for (const [k, c] of Object.entries(s.mark)) { const n = find(k); if (n) marks[n.i] = {c, at}; }
    if (s.edge) { const a = find(String(s.edge[0])), b = find(String(s.edge[1])); if (a && b) edges[[a.i, b.i].sort().join('-')] = {c: s.color ?? 'path', at}; }
    if (s.note) note = {v: s.note, at};
  }
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: W, height: H}}>
        <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
          {ns.filter((n) => n.parent !== null).map((n) => {
            const pa = ns[n.parent!], key = [pa.i, n.i].sort().join('-'), e = edges[key];
            const k = p.grow ? since(T, appear(n.i), 0.35) : 1, ek = e ? since(T, e.at, 0.35) : 0;
            const x1 = X(pa), y1 = Y(pa), x2 = x1 + (X(n) - x1) * k, y2 = y1 + (Y(n) - y1) * k;
            return <g key={n.i}><line x1={x1} y1={y1} x2={x2} y2={y2} stroke={th.line} strokeWidth={6} />
              {e ? <line x1={x1} y1={y1} x2={x1 + (x2 - x1) * ek} y2={y1 + (y2 - y1) * ek} stroke={tone(e.c, th)} strokeWidth={9} strokeLinecap="round" /> : null}</g>;
          })}
        </svg>
        {ns.map((n) => {
          const k = p.grow ? pop(since(T, appear(n.i), 0.35)) : 1, m = marks[n.i], c = m ? tone(m.c, th) : null, mk = m ? since(T, m.at, 0.25) : 0;
          return <div key={n.i} style={{position: 'absolute', left: X(n) - r, top: Y(n) - r, width: r * 2, height: r * 2, borderRadius: r, boxSizing: 'border-box',
            background: c ? `${c}40` : th.panel, border: `4px solid ${c ?? th.line}`, display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontFamily: th.mono, fontWeight: 600, fontSize: r * 0.8, color: th.text, transform: `scale(${k})`, boxShadow: c ? `0 0 ${30 * mk}px ${c}77` : 'none'}}>{String(n.v)}</div>;
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Graph ----------
   nodes: ["A", "B", ...] or [{id, x, y}] with x/y in 0..1 (else a circle layout). edges: [["A", "B"], ["B", "C", 4]]
   (third item = weight label). directed: arrows. label.
   steps: {at, mark: {"A": "visited"}}; {at, edge: ["A", "B"], color?}; {at, note}; {at, queue: ["B", "C"]} shows a
   queue/stack strip under the graph (BFS / DFS frontier). */
type GraphStep = {at?: number; mark?: Record<string, string>; edge?: [any, any]; color?: string; note?: string; queue?: any[]};
export const Graph: React.FC<{nodes: (string | {id: string; x: number; y: number})[]; edges: [any, any, any?][]; directed?: boolean; label?: string;
  steps?: GraphStep[]; queueLabel?: string; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const W = 920, H = 700, r = 52;
  const ns = p.nodes.map((n, i) => {
    if (typeof n === 'object') return {id: String(n.id), x: 60 + n.x * (W - 120), y: 60 + n.y * (H - 120)};
    const a = (i / p.nodes.length) * Math.PI * 2 - Math.PI / 2;
    return {id: String(n), x: W / 2 + Math.cos(a) * (W / 2 - 90), y: H / 2 + Math.sin(a) * (H / 2 - 80)};
  });
  const at = (id: any) => ns.find((n) => n.id === String(id));
  const marks: Record<string, {c: string; at: number}> = {}, lit: Record<string, {c: string; at: number}> = {};
  let note: {v?: string; at?: number} = {}, queue: {v: any[]; at: number} | null = null;
  for (const s of done(p.steps, T)) {
    const t = s.at ?? 0;
    if (s.mark) for (const [k, c] of Object.entries(s.mark)) marks[k] = {c, at: t};
    if (s.edge) lit[`${s.edge[0]}>${s.edge[1]}`] = {c: s.color ?? 'path', at: t};
    if (s.note) note = {v: s.note, at: t};
    if (s.queue) queue = {v: s.queue, at: t};
  }
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: W, height: H}}>
        <svg width={W} height={H} style={{position: 'absolute', inset: 0, overflow: 'visible'}}>
          <defs>{['n', 'l'].map((k) => <marker key={k} id={`gm${k}`} markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill={k === 'n' ? th.dim : th.warn} /></marker>)}</defs>
          {p.edges.map(([a, b, w], i) => {
            const A = at(a), B = at(b); if (!A || !B) return null;
            const e = lit[`${a}>${b}`] ?? (p.directed ? undefined : lit[`${b}>${a}`]), ek = e ? since(T, e.at, 0.4) : 0;
            const d = Math.hypot(B.x - A.x, B.y - A.y), ux = (B.x - A.x) / d, uy = (B.y - A.y) / d;
            const x1 = A.x + ux * r, y1 = A.y + uy * r, x2 = B.x - ux * (r + (p.directed ? 6 : 0)), y2 = B.y - uy * (r + (p.directed ? 6 : 0));
            const flip = e && !lit[`${a}>${b}`];
            const [sx, sy, ex, ey] = flip ? [x2, y2, x1, y1] : [x1, y1, x2, y2];
            return <g key={i}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={th.line} strokeWidth={6} markerEnd={p.directed ? 'url(#gmn)' : undefined} />
              {e ? <line x1={sx} y1={sy} x2={sx + (ex - sx) * ek} y2={sy + (ey - sy) * ek} stroke={tone(e.c, th)} strokeWidth={9} strokeLinecap="round"
                markerEnd={p.directed ? 'url(#gml)' : undefined} /> : null}
              {w !== undefined ? <text x={(A.x + B.x) / 2 - uy * 26} y={(A.y + B.y) / 2 + ux * 26 + 12} fill={th.warn} fontFamily={th.mono} fontSize={32} textAnchor="middle">{String(w)}</text> : null}
            </g>;
          })}
        </svg>
        {ns.map((n) => {
          const m = marks[n.id], c = m ? tone(m.c, th) : null, mk = m ? since(T, m.at, 0.25) : 0;
          return <div key={n.id} style={{position: 'absolute', left: n.x - r, top: n.y - r, width: r * 2, height: r * 2, borderRadius: r, boxSizing: 'border-box',
            background: c ? `${c}40` : th.panel, border: `4px solid ${c ?? th.line}`, display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontFamily: th.mono, fontWeight: 700, fontSize: 40, color: th.text, transform: `scale(${1 + 0.12 * Math.sin(mk * Math.PI)})`,
            boxShadow: c ? `0 0 ${30 * mk}px ${c}77` : 'none'}}>{n.id}</div>;
        })}
      </div>
      {queue ? <div style={{display: 'flex', gap: 12, marginTop: 24, alignItems: 'center', fontFamily: th.mono, fontSize: 36, color: th.text}}>
        <span style={{color: th.dim, marginRight: 8}}>{p.queueLabel ?? 'queue'}</span>
        {queue.v.map((v, i) => <div key={`${v}-${i}`} style={{padding: '10px 22px', borderRadius: 12, background: th.panel, border: `3px solid ${i === 0 ? th.accent : th.line}`}}>{String(v)}</div>)}
        {!queue.v.length ? <span style={{color: th.dim}}>(empty)</span> : null}
      </div> : null}
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};
