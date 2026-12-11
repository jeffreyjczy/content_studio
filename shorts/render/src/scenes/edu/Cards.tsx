import React from 'react';
import {MONO, Theme, pop, since, useClock} from './common';
import {compile} from './MathPlot';

/* ---------- Card: a problem, in our own words ----------
   heading ("Two Sum"), badge: Easy | Medium | Hard (or any short text), lines: the task in plain words, each
   appearing in turn (from: when the first appears; gap: seconds between), example: {input, output, why?}.
   Never paste a problem statement from a website: write it in your own words. */
export const Card: React.FC<{heading?: string; badge?: string; lines?: string[]; example?: {input: string; output: string; why?: string};
  from?: number; gap?: number; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const start = p.from ?? (p.t0 ?? 0) + 0.2, gap = p.gap ?? 0.6;
  const bc = ({easy: th.good, medium: th.warn, hard: th.bad} as Record<string, string>)[(p.badge || '').toLowerCase()] ?? th.accent;
  const hk = pop(since(T, start - 0.2, 0.4));
  const lines = p.lines || [];
  const exAt = start + lines.length * gap;
  const z = th.chalk ? 1.3 : 1;   // the chalkboard card has no panel: draw it bigger so it fills the board
  return (
    <div style={{width: 940, background: th.chalk ? 'transparent' : th.panel, border: th.chalk ? 'none' : `2px solid ${th.line}`, borderRadius: 30, padding: '44px 50px', boxSizing: 'border-box',
      boxShadow: th.chalk ? 'none' : `0 30px 80px rgba(0,0,0,.45), 0 0 60px ${th.accent}18`}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 22, transform: `scale(${hk})`, transformOrigin: 'left center'}}>
        <div style={{fontFamily: th.font, fontWeight: 800, fontSize: 64 * z, color: th.text, lineHeight: 1.1}}>{p.heading}</div>
        {p.badge ? <div style={{fontFamily: th.font, fontWeight: 700, fontSize: 30 * z, color: bc, border: `3px solid ${bc}`, borderRadius: 30, padding: '6px 22px',
          background: `${bc}1f`, whiteSpace: 'nowrap'}}>{p.badge}</div> : null}
      </div>
      <div style={{marginTop: 30, display: 'flex', flexDirection: 'column', gap: 18}}>
        {lines.map((l, i) => { const k = since(T, start + i * gap, 0.4); return <div key={i} style={{fontFamily: th.font, fontSize: 42 * z, lineHeight: 1.3,
          color: th.text, opacity: k, transform: `translateX(${(1 - k) * 40}px)`}}>{l}</div>; })}
      </div>
      {p.example ? (() => { const k = since(T, exAt, 0.4); return (
        <div style={{marginTop: 34, padding: '26px 30px', borderRadius: 20, background: th.bg, border: `2px solid ${th.line}`, opacity: k, transform: `translateY(${(1 - k) * 24}px)`,
          fontFamily: th.mono, fontSize: 34 * z, lineHeight: 1.5, color: th.text}}>
          <div><span style={{color: th.dim}}>Input: </span>{p.example.input}</div>
          <div><span style={{color: th.dim}}>Output: </span><span style={{color: th.good}}>{p.example.output}</span></div>
          {p.example.why ? <div style={{color: th.dim, fontSize: 30 * z, marginTop: 6}}>{p.example.why}</div> : null}
        </div>); })() : null}
    </div>
  );
};

/* ---------- Tests: the payoff ----------
   cases: [{input, expected, ok?: true}] each ticks in turn from `from` (gap seconds apart); then the verdict
   ("All tests passed" / custom `verdict`), and stats: ["O(n) time", "O(n) space"] as chips. */
export const Tests: React.FC<{cases?: {input: string; expected: string; ok?: boolean}[]; verdict?: string; stats?: string[]; from?: number; gap?: number; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const start = p.from ?? (p.t0 ?? 0) + 0.3, gap = p.gap ?? 0.45;
  const cases = p.cases || [];
  const allOk = cases.every((c) => c.ok !== false);
  const vAt = start + cases.length * gap + 0.2, vk = pop(since(T, vAt, 0.45));
  const big = th.chalk && cases.length <= 5;   // a chalkboard has room: draw the rows big enough to read on a phone
  return (
    <div style={{width: 940, display: 'flex', flexDirection: 'column', gap: big ? 24 : 16}}>
      {cases.map((c, i) => {
        const at = start + i * gap, k = since(T, at, 0.3), ok = c.ok !== false, col = ok ? th.good : th.bad;
        return <div key={i} style={{display: 'flex', alignItems: 'center', gap: 22, background: th.panel, border: `2px solid ${k > 0.5 ? col : th.line}`, borderRadius: 18,
          padding: big ? '24px 28px' : '18px 26px', fontFamily: th.mono, fontSize: big ? 46 : 32, color: th.text, opacity: Math.max(0.35, k)}}>
          <div style={{width: big ? 62 : 50, height: big ? 62 : 50, borderRadius: 31, flex: 'none', background: k > 0.5 ? col : th.line, color: th.bg, display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: big ? 42 : 34, fontWeight: 800, transform: `scale(${pop(k)})`}}>{ok ? '✓' : '✗'}</div>
          <div style={{flex: 1, overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis'}}>{c.input}</div>
          <div style={{color: col}}>{c.expected}</div>
        </div>;
      })}
      <div style={{marginTop: 30, textAlign: 'center', fontFamily: th.font, fontWeight: 800, fontSize: 76, color: allOk ? th.good : th.bad,
        transform: `scale(${vk})`, opacity: Math.min(1, vk * 1.4), textShadow: `0 0 40px ${allOk ? th.good : th.bad}66`}}>{p.verdict ?? (allOk ? 'All tests passed' : 'Some tests fail')}</div>
      {p.stats?.length ? <div style={{display: 'flex', gap: 18, justifyContent: 'center', marginTop: 10}}>
        {p.stats.map((s, i) => { const k = since(T, vAt + 0.3 + i * 0.2, 0.3); return <div key={i} style={{fontFamily: th.mono, fontSize: 36, color: th.text, padding: '12px 26px',
          borderRadius: 30, border: `3px solid ${th.accent}`, background: `${th.accent}1f`, opacity: k, transform: `translateY(${(1 - k) * 20}px)`}}>{s}</div>; })}
      </div> : null}
    </div>
  );
};

/* ---------- Compare: the simple way vs the better way, and what each costs ----------
   left / right: {title, code?, big: "O(n²)", steps: "n^2" (steps as a formula of n), space?: "O(1) space", note?}
   n: the input size for the race (default 10000). unit: what is counted ("steps", "ครั้ง").
   from: left appears; rightAt (default from + 1.6): right appears; raceAt (default rightAt + 1): both counters
   count up for `race` seconds (1.8) with bars to scale; verdict (default "<ratio>x faster") pops in after. */
type Side = {title?: string; code?: string; big: string; steps?: string; space?: string; note?: string};
export const Compare: React.FC<{left: Side; right: Side; n?: number; unit?: string; from?: number; rightAt?: number; raceAt?: number; race?: number;
  verdict?: string; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, n = p.n ?? 10000, unit = p.unit ?? 'steps';
  const a0 = p.from ?? (p.t0 ?? 0) + 0.2, a1 = p.rightAt ?? a0 + 1.6, ra = p.raceAt ?? a1 + 1, rd = p.race ?? 1.8;
  const cnt = (s?: string) => { try { return s ? Math.max(1, Math.round(compile(s)(n))) : 0; } catch { return 0; } };
  const L = cnt(p.left.steps), R = cnt(p.right.steps), M = Math.max(L, R, 1);
  const rk = Math.min(1, Math.max(0, (T - ra) / rd)), ease = 1 - Math.pow(1 - rk, 3);
  const vk = pop(since(T, ra + rd + 0.2, 0.45));
  const ratio = L && R ? (L > R ? L / R : R / L) : 0;
  const fmt = (x: number) => Math.round(x).toLocaleString('en-US');
  // both columns keep the same rows (an empty space line, code padded to the same line count) so the two charts share one baseline
  const anySpace = !!(p.left.space || p.right.space);
  const codeLines = Math.max(...[p.left.code, p.right.code].map((c) => (c ? c.split('\n').length : 0)));
  const col = (s: Side, at: number, total: number, good: boolean) => {
    const k = since(T, at, 0.45), c = good ? th.good : th.bad;
    return (
      <div style={{width: 450, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14, opacity: k, transform: `translateY(${(1 - k) * 30}px)`}}>
        <div style={{fontFamily: th.font, fontWeight: 700, fontSize: 46, color: th.text}}>{s.title}</div>
        {codeLines ? <div style={{width: '100%', visibility: s.code ? 'visible' : 'hidden', boxSizing: 'border-box', padding: '14px 18px', borderRadius: 16, border: `2px solid ${th.line}`,
          fontFamily: MONO, fontSize: 22, lineHeight: 1.45, color: th.text, whiteSpace: 'pre', overflow: 'hidden'}}>{(s.code || '') + '\n'.repeat(codeLines - (s.code ? s.code.split('\n').length : 0))}</div> : null}
        <div style={{fontFamily: th.font, fontWeight: 800, fontSize: 92, color: c, lineHeight: 1.05}}>{s.big}</div>
        {anySpace ? <div style={{fontFamily: th.font, fontSize: 32, color: th.dim, marginTop: -8, lineHeight: 1.4}}>{s.space || '\u00a0'}</div> : null}
        {total ? <>
          <div style={{width: '100%', height: 300, display: 'flex', alignItems: 'flex-end', justifyContent: 'center', borderBottom: `3px solid ${th.line}`}}>
            <div style={{width: 120, height: Math.max(6, 290 * (total / M) * ease), background: `${c}55`, border: `3px solid ${c}`, borderRadius: '10px 10px 0 0'}} />
          </div>
          <div style={{fontFamily: MONO, fontWeight: 700, fontSize: 40, color: c}}>{fmt(total * ease)}</div>
          <div style={{fontFamily: th.font, fontSize: 30, color: th.dim, marginTop: -10}}>{unit}</div>
        </> : null}
        {s.note ? <div style={{fontFamily: th.font, fontSize: 32, color: th.text, textAlign: 'center'}}>{s.note}</div> : null}
      </div>
    );
  };
  const leftGood = L > 0 && R > 0 ? L < R : false;
  return (
    <div style={{width: 960, display: 'flex', flexDirection: 'column', alignItems: 'center'}}>
      <div style={{fontFamily: th.font, fontSize: 38, color: th.dim, marginBottom: 18, opacity: since(T, a0, 0.4)}}>{`n = ${fmt(n)}`}</div>
      <div style={{display: 'flex', gap: 60, alignItems: 'flex-start'}}>{col(p.left, a0, L, leftGood)}{col(p.right, a1, R, !leftGood)}</div>
      {ratio > 1 ? <div style={{marginTop: 26, fontFamily: th.font, fontWeight: 800, fontSize: 70, color: th.warn, transform: `scale(${vk})`, opacity: Math.min(1, vk * 1.4)}}>
        {p.verdict ?? `${fmt(ratio)}x faster`}</div> : null}
    </div>
  );
};
