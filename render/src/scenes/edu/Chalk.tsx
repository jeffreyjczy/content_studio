import React from 'react';
import {AbsoluteFill, random} from 'remotion';
import {HAND, HandFont, Theme, since, tone, useClock} from './common';

/* The classroom: a chalkboard on a wall, a chalk tray, eraser smudges. It stays put for the whole short
   (UniverseShort draws it once, under every shot), so cuts look like the board being rubbed out and written
   again, while the teacher stands in front. Board area: x 30-1050, y 150-1185. */
export const BOARD = {x: 30, y: 176, w: 1020, h: 1144};   // bottom edge 1320 (user: taller board, smaller teacher)

/* SVG filters: "chalkfx" makes anything drawn look like chalk (rough edges + grain). Mounted once. */
export const ChalkDefs: React.FC = () => (
  <svg width={0} height={0} style={{position: 'absolute'}}>
    <HandFont />
    <defs>
      <filter id="chalkfx" x="-5%" y="-5%" width="110%" height="110%">
        <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves={2} seed={7} result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale={3.2} xChannelSelector="R" yChannelSelector="G" result="d" />
        <feColorMatrix in="n" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  2.6 0 0 0 -0.55" result="g" />
        <feComposite in="d" in2="g" operator="in" result="c" />
        <feGaussianBlur in="c" stdDeviation={0.5} result="b" />
        <feMerge><feMergeNode in="b" /><feMergeNode in="c" /></feMerge>
      </filter>
      <filter id="boardgrain"><feTurbulence type="fractalNoise" baseFrequency="0.012 0.02" numOctaves={3} seed={3} />
        <feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.09 0" /></filter>
    </defs>
  </svg>
);

export const ChalkBoard: React.FC<{th: Theme; seed?: string}> = ({th, seed = 'board'}) => {
  const {t} = useClock();
  const {x, y, w, h} = BOARD;
  return (
    <AbsoluteFill style={{background: 'linear-gradient(180deg, #3d3a35 0%, #34312d 7%, #2a2825 60%, #1c1b19 100%)'}}>
      <ChalkDefs />
      {/* wall texture: faint vertical panels */}
      <AbsoluteFill style={{backgroundImage: 'repeating-linear-gradient(90deg, rgba(255,255,255,.018) 0 2px, transparent 2px 180px)'}} />
      {/* wooden frame */}
      <div style={{position: 'absolute', left: x - 22, top: y - 22, width: w + 44, height: h + 44, borderRadius: 14,
        background: 'linear-gradient(180deg, #8a5a33, #6b4224 50%, #5a371e)', boxShadow: '0 18px 40px rgba(0,0,0,.55), inset 0 2px 0 rgba(255,255,255,.18)'}} />
      {/* the slate */}
      <div style={{position: 'absolute', left: x, top: y, width: w, height: h, overflow: 'hidden', borderRadius: 4,
        background: `radial-gradient(120% 80% at 50% 40%, #27402f 0%, ${th.bg} 60%, #16261e 100%)`, boxShadow: 'inset 0 0 60px rgba(0,0,0,.55)'}}>
        <svg width={w} height={h} style={{position: 'absolute', inset: 0}}><rect width={w} height={h} filter="url(#boardgrain)" /></svg>
        {/* old eraser smudges: wide soft arcs of chalk dust */}
        {Array.from({length: 7}, (_, i) => {
          const r = (k: string) => random(`${seed}-sm-${i}-${k}`);
          return <div key={i} style={{position: 'absolute', left: r('x') * w - 200, top: r('y') * h - 80, width: 360 + r('w') * 420, height: 90 + r('h') * 120,
            borderRadius: '50%', background: 'rgba(235,240,230,.05)', filter: 'blur(22px)', transform: `rotate(${(r('r') - 0.5) * 30}deg)`}} />;
        })}
        {/* a faint shimmer of dust drifting across the board, so it never looks frozen */}
        <div style={{position: 'absolute', left: -400 + ((t * 18) % (w + 800)), top: 0, width: 400, height: h,
          background: 'linear-gradient(90deg, transparent, rgba(255,255,255,.025), transparent)'}} />
      </div>
      {/* chalk tray with chalk and an eraser */}
      <div style={{position: 'absolute', left: x - 30, top: y + h + 14, width: w + 60, height: 30, borderRadius: 6,
        background: 'linear-gradient(180deg, #9a6a3f, #6b4224)', boxShadow: '0 10px 18px rgba(0,0,0,.5)'}} />
      <div style={{position: 'absolute', left: x + w - 260, top: y + h + 1, width: 120, height: 22, borderRadius: 5, background: '#3a4d6b',
        boxShadow: 'inset 0 -8px 0 #e9e6dc'}} />
      {[['#f2f1e6', 140], [th.warn, 210], [th.bad, 250]].map(([c, xx], i) => <div key={i} style={{position: 'absolute', left: x + (xx as number), top: y + h + 6,
        width: 54, height: 12, borderRadius: 6, background: c as string, transform: `rotate(${i * 4 - 3}deg)`}} />)}
    </AbsoluteFill>
  );
};

/* ---------- Talk: big handwritten lines on the board (the teacher is beside them) ----------
   lines: [{text, at?, color?, size?, mark?: "underline" | "circle" | "box" | "cross"}] each written left to right
   from `at` (absolute seconds) at about `speed` characters per second (default 16); without `at` they are written
   one after another from the shot start. align: left (default) | center. top: where the first line starts. */
type TLine = {text: string; at?: number; color?: string; size?: number; mark?: 'underline' | 'circle' | 'box' | 'cross'};
export const Talk: React.FC<{lines?: (TLine | string)[]; speed?: number; align?: 'left' | 'center'; top?: number; t0?: number; t1?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th, speed = p.speed ?? 16;
  let cursor = (p.t0 ?? 0) + 0.25;
  const lines = (p.lines || []).map((l) => (typeof l === 'string' ? {text: l} : l)).map((l) => {
    const at = l.at ?? cursor, dur = Math.max(0.35, l.text.length / speed);
    cursor = at + dur + 0.25;
    return {...l, at, dur};
  });
  // every line must be fully written before the shot ends: squeeze the timing when the plan ran over
  const t0 = p.t0 ?? 0, last = Math.max(0, ...lines.map((l) => l.at + l.dur));
  if (p.t1 !== undefined && last > p.t1 - 0.4 && p.t1 - 0.4 > t0) {
    const f = (p.t1 - 0.4 - t0) / Math.max(0.01, last - t0);
    for (const l of lines) { l.at = t0 + (l.at - t0) * f; l.dur = Math.max(0.2, l.dur * f); }
  }
  return (
    <div style={{position: 'absolute', left: BOARD.x + 70, right: 1080 - BOARD.x - BOARD.w + 50, top: p.top ?? 240,
      display: 'flex', flexDirection: 'column', gap: 26, alignItems: p.align === 'center' ? 'center' : 'flex-start'}}>
      {lines.map((l, i) => {
        const k = Math.min(1, Math.max(0, (T - l.at) / l.dur)), mk = since(T, l.at + l.dur, 0.45);
        const c = l.color ? tone(l.color, th) : th.text, size = l.size ?? 88;
        if (k <= 0) return <div key={i} style={{height: size * 1.2}} />;
        return (
          <div key={i} style={{position: 'relative', fontFamily: HAND, fontSize: size, lineHeight: /[\u0e00-\u0e7f]/.test(l.text) ? 1.5 : 1.2, color: c, fontWeight: 700,
            clipPath: `inset(-60% ${(1 - k) * 100}% -45% -5%)`   /* room for Thai vowels and tone marks above and below */}}>
            {l.text}
            {l.mark && mk > 0 ? <svg style={{position: 'absolute', inset: '-18px -24px', overflow: 'visible', width: 'calc(100% + 48px)', height: 'calc(100% + 36px)'}}
              viewBox="0 0 100 100" preserveAspectRatio="none">
              {l.mark === 'underline' ? <path d="M2,92 Q50,86 98,93" stroke={th.warn} strokeWidth={2.2} fill="none" vectorEffect="non-scaling-stroke"
                style={{strokeWidth: 7}} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - mk} strokeLinecap="round" />
              : l.mark === 'circle' ? <ellipse cx={50} cy={50} rx={50} ry={50} stroke={th.warn} fill="none" vectorEffect="non-scaling-stroke"
                style={{strokeWidth: 6}} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - mk} />
              : l.mark === 'box' ? <rect x={0} y={0} width={100} height={100} rx={6} stroke={th.warn} fill="none" vectorEffect="non-scaling-stroke"
                style={{strokeWidth: 6}} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - mk} />
              : <path d="M4,30 L96,70" stroke={th.bad} fill="none" vectorEffect="non-scaling-stroke" style={{strokeWidth: 8}} pathLength={1}
                strokeDasharray={1} strokeDashoffset={1 - mk} strokeLinecap="round" />}
            </svg> : null}
          </div>
        );
      })}
    </div>
  );
};
