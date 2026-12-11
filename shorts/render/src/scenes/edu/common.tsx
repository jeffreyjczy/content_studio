import React from 'react';
import {AbsoluteFill, continueRender, delayRender, random, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {CameraMove} from '../../types';

/* Shared pieces of the teaching scenes (code, data structures, maths).
   Times in a scene's props (`at`, `from`, `to`) are ABSOLUTE seconds on the short's timeline, the same
   clock as words.json, so a step can land exactly on the word that names it. */

export const FONT = '"Segoe UI Variable Display", "Segoe UI", sans-serif';
export const MONO = '"Cascadia Code", "Cascadia Mono", Consolas, monospace';

export const HAND = '"Ink Free", "Mali", "Segoe Print", "Leelawadee UI", cursive';   // chalk handwriting: Ink Free (Windows) for Latin, Mali (bundled, OFL) for Thai

/* Mali, the bundled Thai handwriting font (render/fonts, SIL OFL): loaded once; frames wait for it. */
let maliP: Promise<void> | null = null;
const loadMali = () => (maliP ??= Promise.all([['Mali-SemiBold.ttf', '400 600'], ['Mali-Bold.ttf', '700 900']].map(([f, w]) =>
  new FontFace('Mali', `url(${staticFile('fonts/' + f)})`, {weight: w}).load().then((ff) => { (document as any).fonts.add(ff); }))).then(() => undefined));
export const HandFont: React.FC = () => {
  const [h] = React.useState(() => delayRender('Mali font'));
  React.useEffect(() => { loadMali().then(() => continueRender(h), () => continueRender(h)); }, [h]);
  return null;
};

export type Theme = {accent: string; bg: string; panel: string; line: string; text: string; dim: string;
  good: string; bad: string; warn: string; info: string; violet: string;
  font: string; mono: string; chalk: boolean};
/* style "chalk": a classroom chalkboard (pastel chalk colours, handwriting); colours stay 6-digit hex because
   scenes add alpha suffixes ("#rrggbb33"). */
const pastel = (hex: string, k = 0.45) => {
  const n = parseInt(hex.replace('#', ''), 16), m = (v: number) => Math.round(v + (255 - v) * k);
  return '#' + [m((n >> 16) & 255), m((n >> 8) & 255), m(n & 255)].map((v) => v.toString(16).padStart(2, '0')).join('');
};
export const theme = (accent?: string, style?: string): Theme => style === 'chalk' ? ({
  accent: pastel(accent || '#4fd1c5'), bg: '#1e3229', panel: '#24392f', line: '#7d9488', text: '#f2f1e6', dim: '#a9b8ad',
  good: '#b4eb9c', bad: '#ff9fae', warn: '#f7e08a', info: '#a6d6f5', violet: '#d7bdf7',
  font: HAND, mono: HAND, chalk: true,
}) : ({
  accent: accent || '#4fd1c5', bg: '#0b0f1c', panel: '#131a2e', line: '#26304d', text: '#e8ecf8', dim: '#7d88a8',
  good: '#5ee08a', bad: '#ff6b81', warn: '#ffc861', info: '#6fb6ff', violet: '#c89bff',
  font: FONT, mono: MONO, chalk: false,
});

/* Named colours a step can use ("active", "done", ...) or any CSS colour. */
export const tone = (c: string | undefined, th: Theme): string => ({
  active: th.accent, current: th.accent, visit: th.info, visited: th.info, seen: th.info, done: th.good, found: th.good, ok: th.good,
  match: th.good, bad: th.bad, wrong: th.bad, skip: th.dim, dim: th.dim, warn: th.warn, compare: th.warn, pivot: th.violet,
  window: th.violet, path: th.warn, good: th.good, info: th.info, violet: th.violet, accent: th.accent, text: th.text,
} as Record<string, string>)[c ?? ''] ?? (c && /^(#|rgb|hsl)/.test(c) ? c : th.accent);   // an unknown name would turn the text black

export const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
export const easeOut = (x: number) => 1 - Math.pow(1 - clamp01(x), 3);
/* 0 -> 1 over `d` seconds after `at` (eased). */
export const since = (T: number, at: number | undefined, d = 0.35) => (at === undefined ? 1 : easeOut((T - at) / d));
/* A small overshoot pop for things that appear. */
export const pop = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : easeOut(k) + Math.sin(k * Math.PI) * 0.14);

export const useClock = (t0 = 0) => {
  const f = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const t = f / fps;
  return {t, T: t0 + t, f, fps, dur: durationInFrames / fps, p: durationInFrames > 1 ? f / (durationInFrames - 1) : 0};
};

/* Steps sorted by time; the ones that have happened by T. */
export const done = <S extends {at?: number}>(steps: S[] | undefined, T: number) =>
  [...(steps || [])].sort((a, b) => (a.at ?? 0) - (b.at ?? 0)).filter((s) => (s.at ?? 0) <= T);

/* Dark board with a drifting dot grid, two soft colour glows and faint symbols floating behind
   everything, so even a still diagram never looks frozen. */
export const Board: React.FC<{th: Theme; seed?: string; symbols?: string[]}> = ({th, seed = 'b', symbols}) => {
  const {t} = useClock();
  const syms = symbols ?? ['{ }', 'O(n)', 'Σ', '[ ]', '∞', 'f(x)', '→', 'log n', '0 1', '≤', 'π', '√'];
  return (
    <AbsoluteFill style={{background: th.bg, overflow: 'hidden'}}>
      <AbsoluteFill style={{background: `radial-gradient(60% 40% at ${30 + Math.sin(t * 0.2) * 8}% ${22 + Math.cos(t * 0.17) * 5}%, ${th.accent}26 0%, transparent 70%),
        radial-gradient(55% 38% at ${72 + Math.cos(t * 0.15) * 8}% ${80 + Math.sin(t * 0.19) * 5}%, ${th.violet}22 0%, transparent 70%)`}} />
      <AbsoluteFill style={{backgroundImage: `radial-gradient(${th.line} 2px, transparent 2.2px)`, backgroundSize: '44px 44px',
        backgroundPosition: `${(t * 6) % 44}px ${(t * 10) % 44}px`, opacity: 0.55}} />
      {Array.from({length: 14}, (_, i) => {
        const r = (k: string) => random(`${seed}-sym-${i}-${k}`);
        const y = ((r('y') * 110 - t * (1.2 + r('s') * 1.6)) % 110 + 110) % 110 - 5;
        return <div key={i} style={{position: 'absolute', left: `${r('x') * 92}%`, top: `${y}%`, fontFamily: th.mono, fontSize: 34 + r('z') * 40,
          color: th.dim, opacity: 0.07 + r('o') * 0.07, transform: `rotate(${(r('r') - 0.5) * 24}deg)`}}>{syms[i % syms.length]}</div>;
      })}
    </AbsoluteFill>
  );
};

/* A 2D camera: the same moves as the 3D one, as a transform of the whole diagram. */
/* still: no zoom, drift or float (the chalkboard: writing on a board never moves) */
export const Cam2D: React.FC<{cam?: CameraMove; children: React.ReactNode; still?: boolean}> = ({cam, children, still}) => {
  const {p, t} = useClock();
  if (still) return <AbsoluteFill>{children}</AbsoluteFill>;
  const a = cam?.amount ?? 1;
  const s = p * p * (3 - 2 * p), e = 0.25 * p + 0.75 * s;
  const fl = cam?.float ?? 1;
  let sc = 1, x = Math.sin(t * 0.7) * 4 * fl, y = Math.sin(t * 0.9 + 1.3) * 4 * fl, rot = Math.sin(t * 0.5) * 0.25 * fl;
  switch (cam?.move ?? 'push') {
    case 'push': sc = 1 + e * 0.07 * a; break;
    case 'pull': sc = 1.07 * a + 1 - a - e * 0.07 * a; break;
    case 'dive': sc = 1 + Math.pow(p, 2.2) * 0.14 * a; break;
    case 'reveal': sc = 1.12 - e * 0.12 * a; rot += (1 - e) * 1.2 * a; break;
    case 'rise': y += (0.5 - e) * 50 * a; break;
    case 'flyby': x += (0.5 - e) * 60 * a; break;
    case 'orbit': case 'spiral': rot += (e - 0.5) * 2 * a; sc = 1 + e * 0.05 * a; break;
    case 'static': break;
    default: x += Math.sin(t * 0.3) * 14 * a; y += Math.cos(t * 0.25) * 10 * a; sc = 1 + e * 0.03 * a;
  }
  return <AbsoluteFill style={{transform: `translate(${x}px, ${y}px) scale(${sc}) rotate(${rot}deg)`}}>{children}</AbsoluteFill>;
};

/* Title line above a diagram (e.g. "nums", "dp[i][j]"). */
export const Label: React.FC<{text?: string; th: Theme; top?: number}> = ({text, th, top = 0}) =>
  text ? <div style={{fontFamily: th.mono, fontSize: th.chalk ? 54 : 40, color: th.dim, marginTop: top, marginBottom: 22, letterSpacing: '0.02em'}}>{text}</div> : null;

/* A note bubble under a diagram: the latest step's `note` ("sum = 9 > 7, move right"). Pops in on change. */
export const Note: React.FC<{text?: string; at?: number; T: number; th: Theme}> = ({text, at, T, th}) => {
  if (!text) return <div style={{height: 142}} />;   // same height as a note, so nothing jumps when one appears
  const k = since(T, at, 0.3);
  return (
    <div style={{marginTop: 46, minHeight: 96, display: 'flex', justifyContent: 'center'}}>
      <div style={{fontFamily: th.mono, fontSize: th.chalk ? 52 : 40, color: th.text, background: th.panel, border: `2px solid ${th.line}`, borderRadius: 18,
        padding: '18px 30px', maxWidth: 940, textAlign: 'center', opacity: k, transform: `translateY(${(1 - k) * 18}px) scale(${0.94 + 0.06 * k})`}}>{text}</div>
    </div>
  );
};

/* Lay a diagram out in the middle band of the frame (clear of the brand at the top and the captions low). */
/* Content taller or wider than the band is scaled down to fit (measured after layout, before the frame is taken). */
export const Stage: React.FC<{children: React.ReactNode; top?: number; bottom?: number}> = ({children, top = 300, bottom = 1190}) => {
  // Fit is applied straight to the DOM in the same frame (no React state), so every frame is measured and drawn
  // the same way: no one-frame-late resize, no flicker between render threads.
  const ref = React.useRef<HTMLDivElement>(null);
  React.useLayoutEffect(() => {
    const el = ref.current; if (!el) return;
    // layout sizes only (offset*), so children's own animations (slide-ins, pops) never count as overflow
    const h = el.offsetHeight;
    const w = Math.max(0, ...Array.from(el.children).map((c) => (c as HTMLElement).offsetWidth));
    const k = Math.min(1, (bottom - top) / Math.max(1, h), 960 / Math.max(1, w));
    el.style.transform = k < 0.97 ? `scale(${k.toFixed(3)})` : '';   // small overflows are left alone (no jitter)
  });
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', paddingTop: top, paddingBottom: 1920 - bottom, paddingLeft: 60, paddingRight: 60}}>
      <div ref={ref} style={{display: 'flex', flexDirection: 'column', alignItems: 'center', width: 960, flex: 'none'}}>{children}</div>
    </AbsoluteFill>
  );
};
