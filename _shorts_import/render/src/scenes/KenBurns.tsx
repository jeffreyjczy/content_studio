import React from 'react';
import {AbsoluteFill, Img, interpolate, random, staticFile} from 'remotion';
import {useTime} from './common';

/* A still image (a NASA photo in assets/) brought to life: zoom and pan (from/to: {scale, x, y, rot}
   with x/y in % of the frame and rot in degrees), a soft light sweeping across, and dust motes
   drifting in front of it at different depths. fit: cover (default) or contain (on a blurred copy of
   itself that moves the other way, for depth). motes: 0 turns the motes off; sweep: false turns the
   light off. */
type Key = {scale?: number; x?: number; y?: number; rot?: number};
export const KenBurns: React.FC<{src: string; from?: Key; to?: Key; fit?: 'cover' | 'contain'; motes?: number; sweep?: boolean}> = (p) => {
  const {p: k, t} = useTime();
  const f = {scale: 1.06, x: 0, y: 0, rot: -0.6, ...(p.from || {})}, to = {scale: 1.3, x: 0, y: 0, rot: 0.6, ...(p.to || {})};
  const e = 0.25 * k + 0.75 * (k * k * (3 - 2 * k));
  const lerp = (a: number, b: number) => interpolate(e, [0, 1], [a, b]);
  const s = lerp(f.scale, to.scale), x = lerp(f.x, to.x), y = lerp(f.y, to.y), rot = lerp(f.rot, to.rot);
  const fx = Math.sin(t * 0.7) * 0.25, fy = Math.sin(t * 0.9 + 1.3) * 0.2;   // handheld float, in %
  // the turn and the float must never show the frame's edge: zoom in just enough to cover them
  const th = Math.abs(rot) * Math.PI / 180, cover = p.fit === 'contain' ? 1 : (Math.cos(th) + (1920 / 1080) * Math.sin(th)) * 1.006;
  const src = staticFile(p.src);
  const nMotes = p.motes ?? 34;
  return (
    <AbsoluteFill style={{background: '#000', overflow: 'hidden'}}>
      {p.fit === 'contain' ? <Img src={src} style={{position: 'absolute', inset: -80, width: 'calc(100% + 160px)', height: 'calc(100% + 160px)', objectFit: 'cover',
        filter: 'blur(40px) brightness(.45)', transform: `translate(${-x * 0.6}%, ${-y * 0.6}%) scale(${1 + (s - 1) * 0.4})`}} /> : null}
      <Img src={src} style={{position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: p.fit === 'contain' ? 'contain' : 'cover',
        transform: `translate(${x + fx}%, ${y + fy}%) scale(${s * cover}) rotate(${rot}deg)`}} />
      {p.sweep === false ? null : <AbsoluteFill style={{mixBlendMode: 'screen', opacity: 0.55,
        background: `linear-gradient(115deg, rgba(255,255,255,0) ${-40 + k * 120}%, rgba(255,236,200,.22) ${-25 + k * 120}%, rgba(255,255,255,0) ${-10 + k * 120}%)`}} />}
      {Array.from({length: nMotes}, (_, i) => {
        const r = (q: string) => random(`${p.src}-mote-${i}-${q}`);
        const depth = 0.3 + r('d') * 0.7;                         // 1 = near: bigger, faster, blurrier
        const px = (r('x') * 120 - 10 + t * (1.2 + depth * 3) * (r('s') < 0.5 ? 1 : -1) + Math.sin(t * 0.5 + i) * 2 + 1000) % 120 - 10;
        const py = (r('y') * 120 - 10 - t * (2 + depth * 5) + 1000) % 120 - 10;
        const size = 3 + depth * depth * 22, o = (0.25 + 0.35 * Math.sin(t * 1.1 + i * 2.3)) * (0.4 + 0.6 * depth);
        return <div key={i} style={{position: 'absolute', left: `${px}%`, top: `${py}%`, width: size, height: size, borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(255,245,225,.9) 0%, rgba(255,245,225,0) 70%)', opacity: Math.max(0, o),
          filter: depth > 0.75 ? `blur(${(depth - 0.75) * 12}px)` : undefined}} />;
      })}
    </AbsoluteFill>
  );
};
