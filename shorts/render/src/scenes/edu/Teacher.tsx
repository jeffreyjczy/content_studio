import React from 'react';
import {random, useCurrentFrame, useVideoConfig} from 'remotion';
import {Shot, Word} from '../../types';

/* The channel's teacher: our own cartoon character (waist up), standing in front of the chalkboard.
   Talks in time with the voice (words.json), blinks, breathes, and moves between poses that the shot plan
   chooses: shot.teacher = {pose, mood, look, show} and optional keys [{at, pose, mood, look}] inside the shot.
   Poses: point (at the board), explain (open hands, moving with the voice), write (chalk on the board),
   think (hand at the chin), wow (both hands up), shrug, count (one hand up), idle.
   Moods: happy (default), proud, surprised, thinking, oops. Look: board | viewer (default by pose). */

export type TeacherLook = {skin?: string; hair?: string; top?: string; shirt?: string; glasses?: boolean};
type Pose = 'point' | 'explain' | 'write' | 'think' | 'wow' | 'shrug' | 'count' | 'idle';
type Mood = 'happy' | 'proud' | 'surprised' | 'thinking' | 'oops';
type Key = {at: number; pose: Pose; mood: Mood; look: 'board' | 'viewer'; show: boolean; layout: 'side' | 'full'};

// hand targets in the character's own space (viewBox 400 x 1000; shoulders at y 318)
const HANDS: Record<Pose, [[number, number], [number, number]]> = {
  idle: [[78, 600], [322, 600]],
  explain: [[112, 500], [300, 445]],
  point: [[92, 590], [492, 30]],
  write: [[96, 590], [452, 120]],
  think: [[196, 300], [312, 590]],
  wow: [[-50, 70], [450, 70]],
  shrug: [[8, 430], [392, 430]],
  count: [[96, 590], [292, 318]],
};
const LOOKS: Record<string, [number, number]> = {board: [5, -4], viewer: [0, 0], up: [2, -6]};

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const ease = (x: number) => { const c = Math.min(1, Math.max(0, x)); return c * c * (3 - 2 * c); };

/* two-bone arm: shoulder S, hand target T -> elbow and hand (elbow bends down) */
const arm = (S: [number, number], T: [number, number], L1 = 140, L2 = 130) => {
  const dx = T[0] - S[0], dy = T[1] - S[1], d = Math.max(20, Math.min(L1 + L2 - 1, Math.hypot(dx, dy)));
  const th = Math.atan2(dy, dx), a = Math.acos(Math.min(1, Math.max(-1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))));
  const e1: [number, number] = [S[0] + L1 * Math.cos(th + a), S[1] + L1 * Math.sin(th + a)];
  const e2: [number, number] = [S[0] + L1 * Math.cos(th - a), S[1] + L1 * Math.sin(th - a)];
  const E = e1[1] > e2[1] ? e1 : e2;
  return {E, H: [S[0] + d * Math.cos(th), S[1] + d * Math.sin(th)] as [number, number]};
};

/* how open the mouth is (0-1) at time t, from the word timings */
const mouthAt = (words: Word[], t: number) => {
  for (const w of words) {
    if (t < w.s - 0.02) break;
    if (t <= w.e) {
      const u = (t - w.s) / Math.max(0.05, w.e - w.s);
      const syl = Math.max(1, Math.round(w.w.replace(/[^\p{L}]/gu, '').length / 3));
      const edge = Math.min(1, u * 6, (1 - u) * 6);
      return (0.3 + 0.7 * Math.abs(Math.sin(u * Math.PI * syl))) * edge;
    }
  }
  return 0;
};

const keysOf = (shots: Shot[]): Key[] => {
  const ks: Key[] = [];
  const s = [...shots].sort((a, b) => a.start - b.start);
  s.forEach((sh, i) => {
    const tc: any = (sh as any).teacher || {};
    const talk = sh.scene === 'Talk';
    const pose: Pose = tc.pose ?? (talk ? 'explain' : i % 3 === 2 ? 'explain' : 'point');
    const base: Key = {at: sh.start, pose, mood: tc.mood ?? 'happy', look: tc.look ?? (pose === 'point' || pose === 'write' ? 'board' : 'viewer'),
      show: tc.show !== false, layout: tc.layout ?? (talk ? 'full' : 'side')};
    ks.push(base);
    for (const k of tc.keys || []) ks.push({...base, ...k, look: k.look ?? (k.pose === 'point' || k.pose === 'write' ? 'board' : k.pose ? 'viewer' : base.look)});
  });
  return ks.sort((a, b) => a.at - b.at);
};

/* where the character stands for each layout (scale, left, top of its 400 x 1000 box) */
const LAYOUT = {side: {s: 0.78, x: -10, y: 1262}, full: {s: 0.98, x: -30, y: 1180}, off: {s: 0.78, x: -420, y: 1262}};
// captions start right of this: clear of the body AND the raised pointing arm, with a gap
export const TEACHER_RIGHT = {side: 395, full: 420};

export const teacherLayoutAt = (shots: Shot[], t: number): 'side' | 'full' | 'off' => {
  const ks = keysOf(shots); let cur = ks[0];
  for (const k of ks) if (k.at <= t) cur = k;
  return !cur ? 'side' : !cur.show ? 'off' : cur.layout;
};

export const Teacher: React.FC<{shots: Shot[]; words: Word[]; look?: TeacherLook; accent?: string; place?: {s: number; x: number; y: number}}> = ({shots, words, look = {}, accent = '#2f8f86', place}) => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = f / fps;
  const ks = keysOf(shots);
  let i = 0;
  for (let j = 0; j < ks.length; j++) if (ks[j].at <= t) i = j;
  const cur = ks[i] ?? {at: 0, pose: 'idle', mood: 'happy', look: 'viewer', show: true, layout: 'side'} as Key, prev = ks[i - 1] ?? cur;
  const k = ease((t - cur.at) / 0.45);
  // placement (slides between layouts, or off to the left when hidden)
  const L0 = LAYOUT[prev.show ? prev.layout : 'off'], L1 = LAYOUT[cur.show ? cur.layout : 'off'];
  const sc = place?.s ?? lerp(L0.s, L1.s, k), px = place?.x ?? lerp(L0.x, L1.x, k), py = place?.y ?? lerp(L0.y, L1.y, k);
  if (!cur.show && k >= 1) return null;
  // speech and life
  const m = mouthAt(words, t);
  const energy = Math.min(1, (mouthAt(words, t - 0.15) + m + mouthAt(words, t + 0.15)) / 2);
  const breathe = Math.sin(t * 1.6) * 3;
  let blink = 1;
  for (let b = 0, bt = 1.3; bt < t + 1 && b < 400; b++) { bt += 2.6 + random(`blink-${b}`) * 2.4; if (t >= bt && t < bt + 0.14) blink = 0.12; }
  // hands
  const H0 = HANDS[prev.pose], H1 = HANDS[cur.pose];
  const hand = (side: 0 | 1): [number, number] => {
    let x = lerp(H0[side][0], H1[side][0], k), y = lerp(H0[side][1], H1[side][1], k);
    if (cur.pose === 'explain') { x += Math.sin(t * 3.1 + side * 2) * 10 * (0.4 + energy); y += Math.sin(t * 2.3 + side) * 14 * (0.3 + energy) - energy * 10; }
    if (cur.pose === 'write' && side === 1) { x += Math.sin(t * 9) * 12; y += Math.cos(t * 7) * 8; }
    if (cur.pose === 'point' && side === 1) y += Math.sin(t * 2) * 6;
    return [x, y + breathe];
  };
  const SL: [number, number] = [88, 318 + breathe], SR: [number, number] = [312, 318 + breathe];
  const aL = arm(SL, hand(0)), aR = arm(SR, hand(1));
  const lk = LOOKS[cur.look] ?? [0, 0], lk0 = LOOKS[prev.look] ?? [0, 0];
  const px2 = lerp(lk0[0], lk[0], k), py2 = lerp(lk0[1], lk[1], k);
  const tilt = Math.sin(t * 1.9) * 1.6 + energy * Math.sin(t * 5.3) * 1.8 + (cur.look === 'board' ? 4 : 0) * k + (prev.look === 'board' ? 4 : 0) * (1 - k)
    + (cur.pose === 'think' ? -5 * k : 0);
  const nod = energy * Math.sin(t * 6.2) * 2.2;
  const mood = cur.mood;
  const skin = look.skin ?? '#e3a87e', skinD = '#c98a62', hair = look.hair ?? '#2f2320', top = look.top ?? accent, shirt = look.shirt ?? '#f4f1ea';
  const ink = '#2a1d17';
  const brow = mood === 'surprised' || cur.pose === 'wow' ? -10 : mood === 'thinking' || cur.pose === 'think' ? -3 : mood === 'oops' ? -6 : 0;
  const browTilt = mood === 'thinking' || cur.pose === 'think' ? 5 : mood === 'oops' ? -5 : 0;
  const smile = mood === 'proud' ? 1.3 : mood === 'surprised' ? 0 : mood === 'oops' ? -0.4 : mood === 'thinking' ? 0.2 : 0.9;
  const open = Math.max(m, mood === 'surprised' || cur.pose === 'wow' ? 0.55 : 0);
  const mouthW = mood === 'surprised' ? 18 : 26;
  const armPath = (S: [number, number], E: [number, number], H: [number, number]) => `M${S[0]},${S[1]} L${E[0]},${E[1]} L${H[0]},${H[1]}`;
  const Arm = ({a, S, chalk}: {a: ReturnType<typeof arm>; S: [number, number]; chalk?: boolean}) => {
    const ang = Math.atan2(a.H[1] - a.E[1], a.H[0] - a.E[0]);
    return (
      <g>
        <path d={armPath(S, a.E, a.H)} stroke={ink} strokeWidth={62} strokeLinecap="round" strokeLinejoin="round" fill="none" />
        <path d={armPath(S, a.E, a.H)} stroke={top} strokeWidth={52} strokeLinecap="round" strokeLinejoin="round" fill="none" />
        <circle cx={a.H[0] - Math.cos(ang) * 6} cy={a.H[1] - Math.sin(ang) * 6} r={27} fill={shirt} stroke={ink} strokeWidth={5} />
        {chalk ? <rect x={a.H[0] + Math.cos(ang) * 16 - 7} y={a.H[1] + Math.sin(ang) * 16 - 22} width={14} height={40} rx={6} fill="#f6f4ec" stroke={ink} strokeWidth={3}
          transform={`rotate(${(ang * 180) / Math.PI + 90} ${a.H[0] + Math.cos(ang) * 16} ${a.H[1] + Math.sin(ang) * 16})`} /> : null}
        <circle cx={a.H[0] + Math.cos(ang) * 10} cy={a.H[1] + Math.sin(ang) * 10} r={25} fill={skin} stroke={ink} strokeWidth={5} />
        {cur.pose === 'point' && chalk ? null : null}
      </g>
    );
  };
  return (
    <div style={{position: 'absolute', left: px, top: py, width: 400 * sc, height: 1000 * sc, pointerEvents: 'none'}}>
      <svg viewBox="-80 -60 560 1060" width={560 * sc} height={1060 * sc} style={{position: 'absolute', left: -80 * sc, top: -60 * sc, overflow: 'visible',
        filter: 'drop-shadow(0 14px 18px rgba(0,0,0,.45))'}}>
        {/* body */}
        <g transform={`translate(0 ${breathe * 0.6})`}>
          <path d="M40,1000 L52,360 C58,318 110,290 200,288 C290,290 342,318 348,360 L360,1000 Z" fill={top} stroke={ink} strokeWidth={6} />
          <path d="M150,292 L200,392 L250,292 Z" fill={shirt} stroke={ink} strokeWidth={5} strokeLinejoin="round" />
          <path d="M150,292 L176,330 L200,300 Z M250,292 L224,330 L200,300 Z" fill={shirt} stroke={ink} strokeWidth={4} strokeLinejoin="round" />
          <path d="M200,392 L200,1000" stroke={ink} strokeWidth={4} opacity={0.5} />
          {[440, 520, 600, 680].map((y) => <circle key={y} cx={214} cy={y} r={7} fill="#f4e7c8" stroke={ink} strokeWidth={3} />)}
          <rect x={258} y={430} width={58} height={44} rx={6} fill="none" stroke={ink} strokeWidth={4} opacity={0.6} />
          <rect x={268} y={414} width={10} height={30} rx={3} fill="#f6c86a" stroke={ink} strokeWidth={2.5} />
        </g>
        {/* head */}
        <g transform={`rotate(${tilt} 200 290) translate(0 ${nod + breathe * 0.4})`}>
          <rect x={176} y={238} width={48} height={60} fill={skinD} stroke={ink} strokeWidth={5} />
          <ellipse cx={200} cy={138} rx={102} ry={104} fill={hair} />
          <circle cx={104} cy={178} r={20} fill={skin} stroke={ink} strokeWidth={5} />
          <circle cx={296} cy={178} r={20} fill={skin} stroke={ink} strokeWidth={5} />
          <ellipse cx={200} cy={170} rx={90} ry={98} fill={skin} stroke={ink} strokeWidth={6} />
          <path d="M106,168 C96,84 150,46 206,48 C262,48 308,86 296,164 C280,118 246,96 202,100 C168,104 140,120 124,140 C116,150 110,158 106,168 Z" fill={hair} stroke={ink} strokeWidth={5} strokeLinejoin="round" />
          <path d="M200,100 C214,80 236,74 252,80" stroke="#4a3832" strokeWidth={5} fill="none" strokeLinecap="round" />
          {/* eyes */}
          {[160, 240].map((ex, n) => (
            <g key={ex}>
              <ellipse cx={ex} cy={176} rx={15} ry={17 * blink} fill="#fff" stroke={ink} strokeWidth={3} />
              {blink > 0.5 ? <circle cx={ex + px2 * 1.4} cy={178 + py2 * 1.2} r={8} fill={ink} /> : null}
              {blink > 0.5 ? <circle cx={ex + px2 * 1.4 + 3} cy={174 + py2 * 1.2} r={2.6} fill="#fff" /> : null}
              <path d={`M${ex - 20},${146 + brow + (n ? browTilt : -browTilt) * 0.5} Q${ex},${136 + brow} ${ex + 20},${146 + brow + (n ? -browTilt : browTilt) * 0.5}`}
                stroke={hair} strokeWidth={8} fill="none" strokeLinecap="round" />
            </g>
          ))}
          {look.glasses !== false ? <g fill="none" stroke={ink} strokeWidth={5}>
            <rect x={128} y={150} width={64} height={52} rx={20} /><rect x={208} y={150} width={64} height={52} rx={20} />
            <path d="M192,172 Q200,164 208,172 M128,168 L106,162 M272,168 L294,162" />
          </g> : null}
          <path d="M200,192 Q192,214 198,220 Q204,222 210,218" stroke={skinD} strokeWidth={5} fill="none" strokeLinecap="round" />
          <circle cx={140} cy={218} r={14} fill="#ff8f8f" opacity={0.28} /><circle cx={260} cy={218} r={14} fill="#ff8f8f" opacity={0.28} />
          {/* mouth */}
          {open > 0.08 ? (
            <g>
              <path d={`M${200 - mouthW},236 Q200,${236 + 6 * smile} ${200 + mouthW},236 Q200,${240 + 30 * open + 6 * smile} ${200 - mouthW},236 Z`} fill="#6b2230" stroke={ink} strokeWidth={4} strokeLinejoin="round" />
              <path d={`M${200 - mouthW * 0.5},${236 + 20 * open} Q200,${232 + 28 * open} ${200 + mouthW * 0.5},${236 + 20 * open}`} fill="#ff8a8a" opacity={open > 0.4 ? 0.9 : 0} />
            </g>
          ) : (
            <path d={`M${200 - mouthW},${236 - 2 * smile} Q200,${236 + 14 * smile} ${200 + mouthW},${236 - 2 * smile}`} stroke={ink} strokeWidth={5} fill="none" strokeLinecap="round" />
          )}
        </g>
        {/* arms in front of the body */}
        <Arm a={aL} S={SL} />
        <Arm a={aR} S={SR} chalk />
      </svg>
    </div>
  );
};
