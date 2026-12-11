import React from 'react';
import {Label, Note, Theme, done, pop, since, tone, useClock} from './common';

/* Real-life objects drawn in chalk (our own simple drawings, viewBox 100 x 100), so problems can be told with
   durians, pool balls, plates and boxes instead of bare numbers. Used by Array (item), Stack/Queue (item),
   Items and Tiles. Kinds: orange, apple, mango, durian, ball (pool ball: the value picks its colour and number),
   coin, plate, box, basket, book, bag (money bag), egg, cup. */
export const OBJECT_KINDS = ['orange', 'apple', 'mango', 'durian', 'ball', 'coin', 'plate', 'box', 'basket', 'book', 'bag', 'egg', 'cup'];

// pool ball colours 1-8 (9-15 are the same colours with a white band)
const BALL = ['#f7d354', '#4f86d9', '#e2564d', '#8f6bd1', '#f39a45', '#53b06a', '#a8453c', '#2a2a2a'];
const INK = '#f2f1e6';

export const ChalkObject: React.FC<{kind: string; size: number; value?: any; color?: string; glow?: string}> = ({kind, size, value, color, glow}) => {
  const s = {stroke: INK, strokeWidth: 3, strokeLinejoin: 'round' as const, strokeLinecap: 'round' as const};
  const txt = (v: any, y = 58, fs = 30, fill = '#1d1d1d') =>
    <text x={50} y={y} textAnchor="middle" fontSize={fs} fontWeight={800} fontFamily='"Segoe UI", "Leelawadee UI", sans-serif' fill={fill}>{String(v)}</text>;
  let body: React.ReactNode;
  switch (kind) {
    case 'orange': body = <><circle cx={50} cy={55} r={36} fill={color ?? '#f39a45'} {...s} /><path d="M50,19 q8,-10 18,-8 q-6,10 -18,8" fill="#7fbf6a" {...s} strokeWidth={2} />
      {[[38, 45], [60, 50], [47, 68], [64, 70], [33, 63]].map(([x, y], i) => <circle key={i} cx={x} cy={y} r={1.6} fill="#c96f22" />)}</>; break;
    case 'apple': body = <><path d="M50,30 C30,18 12,34 16,58 C20,82 38,92 50,84 C62,92 80,82 84,58 C88,34 70,18 50,30 Z" fill={color ?? '#e2564d'} {...s} />
      <path d="M50,30 q2,-12 8,-18" fill="none" {...s} /><path d="M56,18 q12,-6 20,2 q-10,8 -20,-2" fill="#7fbf6a" {...s} strokeWidth={2} /></>; break;
    case 'mango': body = <><path d="M30,22 C60,8 92,34 84,66 C78,90 44,94 26,76 C10,58 12,30 30,22 Z" fill={color ?? '#f7c948'} {...s} />
      <path d="M30,22 q-4,-8 4,-12" fill="none" {...s} /><path d="M34,12 q14,-6 22,4 q-12,6 -22,-4" fill="#7fbf6a" {...s} strokeWidth={2} /></>; break;
    case 'durian': body = <>{Array.from({length: 16}, (_, i) => { const a = (i / 16) * Math.PI * 2, x = 50 + Math.cos(a) * 36, y = 56 + Math.sin(a) * 34;
        return <path key={i} d={`M${50 + Math.cos(a - 0.2) * 30},${56 + Math.sin(a - 0.2) * 28} L${x + Math.cos(a) * 9},${y + Math.sin(a) * 9} L${50 + Math.cos(a + 0.2) * 30},${56 + Math.sin(a + 0.2) * 28}`} fill={color ?? '#a3b84c'} {...s} strokeWidth={2} />; })}
      <ellipse cx={50} cy={56} rx={32} ry={30} fill={color ?? '#a3b84c'} {...s} />
      {[[38, 46], [58, 44], [48, 60], [64, 62], [36, 66], [54, 74]].map(([x, y], i) => <path key={i} d={`M${x - 4},${y + 3} L${x},${y - 4} L${x + 4},${y + 3}`} fill="none" stroke="#5f7228" strokeWidth={2} />)}
      <path d="M50,26 l0,-14" {...s} strokeWidth={5} stroke="#7a5a35" /></>; break;
    case 'ball': {
      const n = Number(value), c = color ?? BALL[((Number.isFinite(n) ? n : 1) - 1 + 80) % 8], striped = Number.isFinite(n) && n > 8;
      body = <><circle cx={50} cy={50} r={40} fill={striped ? INK : c} {...s} />
        {striped ? <path d="M14,34 Q50,26 86,34 L86,66 Q50,74 14,66 Z" fill={c} stroke="none" /> : null}
        <circle cx={50} cy={50} r={40} fill="none" {...s} />
        <circle cx={50} cy={50} r={18} fill={INK} stroke="none" />{value !== undefined ? txt(value, 58, String(value).length > 1 ? 20 : 24) : null}
        <ellipse cx={34} cy={30} rx={8} ry={4} fill="#ffffff" opacity={0.45} transform="rotate(-30 34 30)" /></>;
      break;
    }
    case 'coin': body = <><circle cx={50} cy={50} r={40} fill={color ?? '#f2c14e'} {...s} /><circle cx={50} cy={50} r={31} fill="none" stroke="#b8862c" strokeWidth={3} />
      {value !== undefined ? txt(value, 60, String(value).length > 2 ? 22 : 30, '#7a5517') : null}</>; break;
    case 'plate': body = <><ellipse cx={50} cy={56} rx={44} ry={26} fill={color ?? '#e9ecef'} {...s} /><ellipse cx={50} cy={54} rx={28} ry={14} fill="none" stroke="#b9c0c7" strokeWidth={3} /></>; break;
    case 'box': body = <><path d="M14,36 L50,22 L86,36 L86,76 L50,90 L14,76 Z" fill={color ?? '#c9935a'} {...s} /><path d="M14,36 L50,50 L86,36 M50,50 L50,90" fill="none" {...s} />
      <path d="M32,29 L68,43" stroke="#e8c79b" strokeWidth={5} /></>; break;
    case 'basket': body = <><path d="M28,44 Q50,6 72,44" fill="none" {...s} strokeWidth={5} stroke="#c9935a" />
      <path d="M12,44 L88,44 L78,86 L22,86 Z" fill={color ?? '#c9935a'} {...s} />
      {[56, 68, 78].map((y) => <path key={y} d={`M${16 + (y - 44) * 0.2},${y} L${84 - (y - 44) * 0.2},${y}`} stroke="#8a5f34" strokeWidth={2.5} />)}
      {[32, 50, 68].map((x) => <path key={x} d={`M${x},46 L${x + (50 - x) * 0.1},84`} stroke="#8a5f34" strokeWidth={2.5} />)}</>; break;
    case 'book': body = <><path d="M18,20 L76,20 L76,84 L18,84 Z" fill={color ?? '#4f86d9'} {...s} /><path d="M26,20 L26,84" {...s} /><path d="M76,24 L84,28 L84,88 L26,88 L26,84" fill="#f2f1e6" {...s} strokeWidth={2} /></>; break;
    case 'bag': body = <><path d="M38,26 L62,26 L56,36 C84,46 88,90 50,90 C12,90 16,46 44,36 Z" fill={color ?? '#c9a35a'} {...s} /><path d="M40,34 L60,34" {...s} strokeWidth={4} />
      {txt('฿', 74, 30, '#6b4a1a')}</>; break;
    case 'egg': body = <path d="M50,12 C72,12 86,48 86,62 C86,82 70,92 50,92 C30,92 14,82 14,62 C14,48 28,12 50,12 Z" fill={color ?? '#f4ead5'} {...s} />; break;
    case 'cup': body = <><path d="M22,30 L78,30 L70,86 L30,86 Z" fill={color ?? '#e9ecef'} {...s} /><path d="M78,42 q16,4 10,22 q-4,10 -14,8" fill="none" {...s} />
      <ellipse cx={50} cy={30} rx={28} ry={6} fill="#7a5a35" {...s} strokeWidth={2} /></>; break;
    default: body = <rect x={14} y={14} width={72} height={72} rx={12} fill={color ?? '#24392f'} {...s} />;
  }
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" style={{overflow: 'visible', display: 'block',
      filter: glow ? `drop-shadow(0 0 ${size * 0.1}px ${glow})` : undefined}}>{body}</svg>
  );
};

/* Kinds that carry their value on the object itself; the others get a chalk price/name tag under them. */
export const VALUE_ON_OBJECT = ['ball', 'coin'];

/* A tag under an object: the value in chalk, like a price tag at the market. */
export const Tag: React.FC<{text: any; size: number; th: Theme; color?: string}> = ({text, size, th, color}) => (
  <div style={{marginTop: 6, fontFamily: th.font, fontWeight: 700, fontSize: size, lineHeight: 1.25, color: color ?? th.text, textAlign: 'center', whiteSpace: 'nowrap'}}>{String(text)}</div>
);

/* ---------- Items: counts of real things (the hook "ส้ม 252 ลูก, แอปเปิ้ล 105 ลูก") ----------
   rows: [{item, count, label?, at?, max?, color?}] each row shows up to `max` (default 12) objects popping in
   one by one from `at`, then "× count" when there are more, and its label above. steps: {at, note}. */
type ItemRow = {item: string; count: number; label?: string; at?: number; max?: number; color?: string};
export const Items: React.FC<{rows?: ItemRow[]; label?: string; steps?: {at?: number; note?: string}[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  let note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) if (s.note) note = {v: s.note, at: s.at ?? 0};
  const rows = p.rows || [];
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{display: 'flex', flexDirection: 'column', gap: 34, alignItems: 'center'}}>
        {rows.map((r, i) => {
          const at = r.at ?? (p.t0 ?? 0) + i * 1.2, shown = Math.min(r.count, r.max ?? 12);
          const size = shown > 8 ? 96 : 120, more = r.count > shown;
          return (
            <div key={i} style={{display: 'flex', flexDirection: 'column', alignItems: 'center', opacity: T >= at ? 1 : 0}}>
              {r.label ? <div style={{fontFamily: th.font, fontWeight: 700, fontSize: 64, color: tone(r.color ?? 'warn', th), marginBottom: 8}}>{r.label}</div> : null}
              <div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'center', gap: 6, maxWidth: 940}}>
                {Array.from({length: shown}, (_, k) => {
                  const kk = pop(since(T, at + k * 0.08, 0.25));
                  return <div key={k} style={{transform: `scale(${kk})`}}><ChalkObject kind={r.item} size={size} value={r.item === 'ball' ? k + 1 : undefined} /></div>;
                })}
                {more ? <div style={{fontFamily: th.font, fontWeight: 700, fontSize: 70, color: th.text, marginLeft: 10, opacity: since(T, at + shown * 0.08, 0.3)}}>× {r.count}</div> : null}
              </div>
            </div>
          );
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};

/* ---------- Tiles: the biggest square tiles for an a × b floor (Euclid's algorithm you can see) ----------
   a, b: the floor (any order). Squares are laid round by round: every square of one round has the remainder's
   short side; the leftover strip is the next round. at: when the first square goes down; every: seconds per
   square (default 0.6); unit: added to the side labels ("ซม."). The last round's square is the answer (yellow).
   steps: {at, note}. label above. */
export const Tiles: React.FC<{a: number; b: number; at?: number; every?: number; unit?: string; label?: string;
  steps?: {at?: number; note?: string}[]; t0?: number; th: Theme}> = (p) => {
  const {T} = useClock(p.t0 ?? 0);
  const th = p.th;
  const A = Math.max(p.a, p.b), B = Math.min(p.a, p.b);
  const k = Math.min(940 / A, 720 / B);
  const sq: {x: number; y: number; s: number; round: number}[] = [];
  let x = 0, y = 0, w = A, h = B, round = 0;
  while (w > 0 && h > 0 && sq.length < 60) {
    if (w >= h) { const n = Math.floor(w / h); for (let i = 0; i < n; i++) sq.push({x: x + i * h, y, s: h, round}); x += n * h; w -= n * h; }
    else { const n = Math.floor(h / w); for (let i = 0; i < n; i++) sq.push({x, y: y + i * w, s: w, round}); y += n * w; h -= n * w; }
    round++;
  }
  const last = round - 1, start = p.at ?? (p.t0 ?? 0) + 0.5, every = p.every ?? 0.6;
  const cols = [th.accent, th.info, th.violet, th.good, th.bad];
  let note: {v?: string; at?: number} = {};
  for (const s of done(p.steps, T)) if (s.note) note = {v: s.note, at: s.at ?? 0};
  const u = p.unit ? ` ${p.unit}` : '';
  return (
    <>
      <Label text={p.label} th={th} />
      <div style={{position: 'relative', width: A * k, height: B * k + 60}}>
        <div style={{position: 'absolute', left: 0, top: 0, width: A * k, height: B * k, border: `5px solid ${th.text}`, borderRadius: 6, boxSizing: 'border-box'}} />
        <div style={{position: 'absolute', left: 0, width: A * k, top: B * k + 6, textAlign: 'center', fontFamily: th.font, fontWeight: 700, fontSize: 44, color: th.dim}}>{A}{u} × {B}{u}</div>
        {sq.map((q, i) => {
          const kk = since(T, start + i * every, 0.35);
          if (kk <= 0) return null;
          const c = q.round === last ? th.warn : cols[q.round % cols.length];
          const side = q.s * k, fs = Math.max(20, Math.min(64, side * 0.28));
          return <div key={i} style={{position: 'absolute', left: q.x * k, top: q.y * k, width: side, height: side, boxSizing: 'border-box',
            border: `4px solid ${c}`, background: `${c}${q.round === last ? '44' : '26'}`, transform: `scale(${0.6 + 0.4 * pop(kk)})`, opacity: Math.min(1, kk * 2),
            display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: th.font, fontWeight: 700, fontSize: fs, color: c}}>{side > 46 ? q.s : ''}</div>;
        })}
      </div>
      <Note text={note.v} at={note.at} T={T} th={th} />
    </>
  );
};
