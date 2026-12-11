import React, {useEffect, useState} from 'react';
import katex from 'katex';
import 'katex/dist/katex.min.css';
import {continueRender, delayRender} from 'remotion';
import {FONT, Label, MONO, Note, Theme, done, since, tone, useClock} from './common';

/* Wait for KaTeX's fonts before Remotion takes the picture. */
const useFontsReady = () => {
  const [h] = useState(() => delayRender('katex fonts'));
  useEffect(() => { (document as any).fonts.ready.then(() => continueRender(h)); }, []);
};
const tex = (s: string, display = true) => {
  try { return katex.renderToString(s, {displayMode: display, throwOnError: false, output: 'html'}); } catch { return s; }
};

/* ---------- Math ----------
   lines: [{tex: "a^2 + b^2 = c^2", at?, color?, size?}] stacked, each appearing at its time (or all at once);
   steps: [{at, tex}] instead shows ONE expression that changes step by step (derivations: the old one slides up
   and fades). highlight: [{at, line: 1, color?}] boxes a line. label above. note under (steps can carry a note). */
type MLine = {tex: string; at?: number; color?: string; size?: number};
export const MathEq: React.FC<{lines?: MLine[]; steps?: {at?: number; tex: string; note?: string}[]; highlight?: {at: number; line: number; color?: string}[];
  label?: string; size?: number; t0?: number; th: Theme}> = (p) => {
  useFontsReady();
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, size = p.size ?? 64;
  if (p.steps && p.steps.length) {
    const st = done(p.steps, T);
    const cur = st[st.length - 1] ?? p.steps[0], prev = st.length > 1 ? st[st.length - 2] : null;
    const k = since(T, cur.at, 0.45);
    return (
      <>
        <Label text={p.label} th={th} />
        <div style={{position: 'relative', width: 960, height: 420, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
          {prev ? <div style={{position: 'absolute', top: 40 - k * 60, opacity: (1 - k) * 0.6, fontSize: size * 0.8, color: th.dim}}
            dangerouslySetInnerHTML={{__html: tex(prev.tex)}} /> : null}
          <div style={{position: 'absolute', top: 170 + (1 - k) * 60, opacity: st.length ? k : 1, fontSize: size, color: th.text, transform: `scale(${0.92 + 0.08 * k})`}}
            dangerouslySetInnerHTML={{__html: tex(cur.tex)}} />
        </div>
        <Note text={cur.note} at={cur.at} T={T} th={th} />
      </>
    );
  }
  const hl = [...(p.highlight || [])].sort((a, b) => a.at - b.at).filter((h) => h.at <= T).pop();
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{display: 'flex', flexDirection: 'column', gap: 26, alignItems: 'center', width: 960}}>
        {(p.lines || []).map((l, i) => {
          const k = since(T, l.at, 0.4), on = hl && hl.line === i + 1, c = on ? tone(hl!.color, th) : null;
          return <div key={i} style={{opacity: l.at === undefined ? 1 : k, transform: `translateY(${(1 - k) * 30}px)`, fontSize: l.size ?? size,
            color: l.color ? tone(l.color, th) : th.text, padding: '6px 26px', borderRadius: 18, border: `4px solid ${c ?? 'transparent'}`,
            background: c ? `${c}1f` : 'transparent'}} dangerouslySetInnerHTML={{__html: tex(l.tex)}} />;
        })}
      </div>
    </>
  );
};

/* A tiny, safe expression parser for plots: numbers, x, n, + - * / ^, ( ), sin cos tan exp log ln log2 sqrt abs floor, pi, e. */
export const compile = (src: string): ((x: number) => number) => {
  const s = src.replace(/\s+/g, '').replace(/\*\*/g, '^');
  let i = 0;
  const peek = () => s[i], eat = (c: string) => (s[i] === c ? (i++, true) : false);
  const FN: Record<string, (v: number) => number> = {sin: Math.sin, cos: Math.cos, tan: Math.tan, exp: Math.exp, ln: Math.log, log: Math.log, log2: Math.log2,
    log10: Math.log10, sqrt: Math.sqrt, abs: Math.abs, floor: Math.floor};
  type F = (x: number) => number;
  const expr = (): F => { let a = term(); for (;;) { if (eat('+')) { const l = a, r = term(); a = (x) => l(x) + r(x); } else if (eat('-')) { const l = a, r = term(); a = (x) => l(x) - r(x); } else return a; } };
  const term = (): F => { let a = power(); for (;;) { if (eat('*')) { const l = a, r = power(); a = (x) => l(x) * r(x); } else if (eat('/')) { const l = a, r = power(); a = (x) => l(x) / r(x); }
    else if (peek() && /[a-z(0-9.]/i.test(peek())) { const l = a, r = power(); a = (x) => l(x) * r(x); } else return a; } };   // implicit multiply: 2x, n log n
  const power = (): F => { const b = unary(); if (eat('^')) { const e = power(); return (x) => Math.pow(b(x), e(x)); } return b; };
  const unary = (): F => { if (eat('-')) { const u = unary(); return (x) => -u(x); } return atom(); };
  const atom = (): F => {
    if (eat('(')) { const e = expr(); eat(')'); return e; }
    const num = /^\d*\.?\d+/.exec(s.slice(i)); if (num) { i += num[0].length; const v = parseFloat(num[0]); return () => v; }
    const id = /^[a-z]+\d*/i.exec(s.slice(i));
    if (id) {
      i += id[0].length; const w = id[0];
      if (w === 'x' || w === 'n') return (x) => x;
      if (w === 'pi') return () => Math.PI;
      if (w === 'e') return () => Math.E;
      const f = FN[w]; if (f) { const arg = eat('(') ? (() => { const e = expr(); eat(')'); return e; })() : power(); return (x) => f(arg(x)); }
    }
    throw new Error(`plot: can't read "${src}" at ${i}`);
  };
  const f = expr();
  return f;
};

/* ---------- Plot ----------
   fns: [{expr: "x^2", label?, color?, at?, draw?: seconds to draw it}] curves drawn left to right from `at`.
   x: [min, max], y: [min, max] ranges. points: [{x, y, label?, at?, color?}]. grid (default true). xLabel / yLabel.
   label above, note under (steps: [{at, note}]). */
type Fn = {expr: string; label?: string; color?: string; at?: number; draw?: number; width?: number};
export const Plot: React.FC<{fns?: Fn[]; x?: [number, number]; y?: [number, number]; points?: {x: number; y: number; label?: string; at?: number; color?: string}[];
  grid?: boolean; xLabel?: string; yLabel?: string; label?: string; steps?: {at?: number; note?: string}[]; highlight?: {at: number; fn: number}[];
  t0?: number; th: Theme}> = (p) => {
  useFontsReady();
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, W = 900, H = 720, pad = 70;
  const [x0, x1] = p.x ?? [-5, 5], [y0, y1] = p.y ?? [-5, 5];
  const X = (x: number) => pad + ((x - x0) / (x1 - x0)) * (W - 2 * pad), Y = (y: number) => H - pad - ((y - y0) / (y1 - y0)) * (H - 2 * pad);
  const cols = [th.accent, th.warn, th.violet, th.bad, th.info, th.good];
  const note = done(p.steps, T).filter((s) => s.note).pop();
  const hl = [...(p.highlight || [])].sort((a, b) => a.at - b.at).filter((h) => h.at <= T).pop();
  const step = (x1 - x0) / 10 > 0 ? Math.pow(10, Math.floor(Math.log10((x1 - x0) / 2))) : 1, ystep = Math.pow(10, Math.floor(Math.log10((y1 - y0) / 2)));
  const ticks = (a: number, b: number, d: number) => { const out = []; for (let v = Math.ceil(a / d) * d; v <= b + 1e-9; v += d) out.push(+v.toFixed(6)); return out; };
  return (
    <>
      <Label text={p.label} th={th} />
      <svg width={W} height={H} style={{overflow: 'visible', background: `${th.panel}cc`, borderRadius: 26, border: `2px solid ${th.line}`}}>
        <defs><clipPath id="pc"><rect x={pad} y={pad - 10} width={W - 2 * pad} height={H - 2 * pad + 20} /></clipPath></defs>
        {p.grid !== false ? <g stroke={th.line} strokeWidth={1.5} opacity={0.7}>
          {ticks(x0, x1, step).map((v) => <line key={`x${v}`} x1={X(v)} x2={X(v)} y1={pad} y2={H - pad} />)}
          {ticks(y0, y1, ystep).map((v) => <line key={`y${v}`} y1={Y(v)} y2={Y(v)} x1={pad} x2={W - pad} />)}</g> : null}
        {y0 <= 0 && y1 >= 0 ? <line x1={pad} x2={W - pad} y1={Y(0)} y2={Y(0)} stroke={th.dim} strokeWidth={3} /> : null}
        {x0 <= 0 && x1 >= 0 ? <line y1={pad} y2={H - pad} x1={X(0)} x2={X(0)} stroke={th.dim} strokeWidth={3} /> : null}
        {p.xLabel ? <text x={W - pad} y={H - pad + 50} fill={th.dim} fontFamily={th.mono} fontSize={30} textAnchor="end">{p.xLabel}</text> : null}
        {p.yLabel ? <text x={pad - 10} y={pad - 24} fill={th.dim} fontFamily={th.mono} fontSize={30}>{p.yLabel}</text> : null}
        <g clipPath="url(#pc)">
          {(p.fns || []).map((fn, i) => {
            let f: (x: number) => number; try { f = compile(fn.expr); } catch { return null; }
            const k = fn.at === undefined ? 1 : Math.min(1, Math.max(0, (T - fn.at) / (fn.draw ?? 1.2)));
            if (k <= 0) return null;
            const xe = x0 + (x1 - x0) * k, N = 360, pts: string[] = [];
            for (let j = 0; j <= N; j++) { const x = x0 + (xe - x0) * (j / N), y = f(x); if (isFinite(y)) pts.push(`${X(x).toFixed(1)},${Math.max(-2000, Math.min(3000, Y(y))).toFixed(1)}`); else pts.push(''); }
            let d = '', pen = false;
            for (const pt of pts) { if (!pt) { pen = false; continue; } d += (pen ? 'L' : 'M') + pt + ' '; pen = true; }
            const c = fn.color ? tone(fn.color, th) : cols[i % cols.length], on = hl && hl.fn === i + 1, dim = hl && !on;
            // the label sits at the end of the VISIBLE line: where it leaves the top/bottom of the chart, else at its tip
            let lxv = xe;
            for (let j = 1; j <= N; j++) { const x = x0 + (xe - x0) * (j / N), y = f(x); if (!isFinite(y) || y > y1 || y < y0) { lxv = x0 + (xe - x0) * ((j - 1) / N); break; } }
            const ly = Math.max(y0, Math.min(y1, f(lxv))), lx = X(lxv);
            return <g key={i} opacity={dim ? 0.3 : 1}>
              <path d={d} fill="none" stroke={c} strokeWidth={(fn.width ?? 7) * (on ? 1.5 : 1)} strokeLinecap="round" strokeLinejoin="round"
                style={{filter: on ? `drop-shadow(0 0 10px ${c})` : undefined}} />
              {fn.label && isFinite(ly) ? <text x={Math.min(lx + 12, W - pad - 10)} y={Math.max(pad + 30, Math.min(H - pad - 10, Y(ly) - 14))} fill={c} fontFamily={th.mono}
                fontSize={32} fontWeight={700} textAnchor={lx > W - 260 ? 'end' : 'start'}>{fn.label}</text> : null}
            </g>;
          })}
          {(p.points || []).map((pt, i) => { const k = since(T, pt.at, 0.3), c = tone(pt.color ?? 'warn', th); return k <= 0 ? null : <g key={i} opacity={k}>
            <circle cx={X(pt.x)} cy={Y(pt.y)} r={12 * (0.6 + 0.4 * k)} fill={c} />
            {pt.label ? <text x={X(pt.x) + 18} y={Y(pt.y) - 16} fill={c} fontFamily={th.font} fontSize={32} fontWeight={700}>{pt.label}</text> : null}</g>; })}
        </g>
      </svg>
      <Note text={note?.note} at={note?.at} T={T} th={th} />
    </>
  );
};

/* ---------- Complexity ----------
   The classic Big-O curves on one chart. show: which ones (default all), in the order they draw: "1", "log n",
   "n", "n log n", "n^2", "2^n", "n!". highlight: [{at, fn: "n log n"}] makes one glow and the others dim.
   from: when the first curve starts drawing (each takes ~0.8 s after the previous). */
const BIGO: Record<string, string> = {'1': '1', 'log n': 'log2(n)', 'n': 'n', 'n log n': 'n*log2(n)', 'n^2': 'n^2', '2^n': '2^n', 'n!': ''};
export const Complexity: React.FC<{show?: string[]; highlight?: {at: number; fn: string}[]; from?: number; label?: string; steps?: {at?: number; note?: string}[]; t0?: number; th: Theme}> = (p) => {
  const show = (p.show ?? ['1', 'log n', 'n', 'n log n', 'n^2', '2^n']).filter((k) => BIGO[k]);
  const start = p.from ?? (p.t0 ?? 0) + 0.3;
  const fns = show.map((k, i) => ({expr: BIGO[k], label: `O(${k.replace(/\^2/g, "²").replace(/\^3/g, "³").replace(/\^n/g, "ⁿ").replace(/\*/g, " ")})`, at: start + i * 0.8, draw: 0.9}));
  const hl = (p.highlight || []).map((h) => ({at: h.at, fn: show.indexOf(h.fn) + 1})).filter((h) => h.fn > 0);
  return <Plot fns={fns} x={[0.5, 16]} y={[0, 40]} grid={false} xLabel="n (input size)" yLabel="steps" label={p.label ?? 'time complexity'} highlight={hl}
    steps={p.steps} t0={p.t0} th={p.th} />;
};
