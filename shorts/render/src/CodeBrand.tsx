import React from 'react';
import {AbsoluteFill, random} from 'remotion';
import {ChalkDefs} from './scenes/edu/Chalk';
import {HAND, theme} from './scenes/edu/common';
import {Teacher} from './scenes/edu/Teacher';
import {Shot} from './types';

/* Profile picture and banner for a chalkboard teaching channel (style "chalk", e.g. โค้ดวันละโค้ด):
   the channel's teacher in front of a chalkboard covered in chalk doodles. */
const th = theme('#4fd1c5', 'chalk');
const pose = (p: string, mood = 'happy'): Shot[] => [{start: 0, end: 10, scene: 'Brand', teacher: {pose: p, mood, look: 'viewer', layout: 'side'}} as any];
const LOOK = {skin: '#e3a87e', hair: '#2f2320', top: '#2f7f78', shirt: '#f4f1ea', glasses: true};

const Slate: React.FC<{w: number; h: number; seed: string}> = ({w, h, seed}) => (
  <AbsoluteFill style={{background: `radial-gradient(90% 80% at 50% 45%, #2a4535 0%, ${th.bg} 62%, #14231b 100%)`}}>
    <ChalkDefs />
    <svg width={w} height={h} style={{position: 'absolute', inset: 0}}><rect width={w} height={h} filter="url(#boardgrain)" /></svg>
    {Array.from({length: 9}, (_, i) => {
      const r = (k: string) => random(`${seed}-${i}-${k}`);
      return <div key={i} style={{position: 'absolute', left: r('x') * w - w * 0.1, top: r('y') * h - h * 0.05, width: w * (0.25 + r('w') * 0.3), height: h * (0.08 + r('h') * 0.1),
        borderRadius: '50%', background: 'rgba(235,240,230,.05)', filter: 'blur(26px)', transform: `rotate(${(r('r') - 0.5) * 30}deg)`}} />;
    })}
  </AbsoluteFill>
);

/* chalk doodles: [text, x, y, size, rotation, colour] */
const Doodles: React.FC<{items: [string, number, number, number, number, string?][]}> = ({items}) => (
  <AbsoluteFill style={{filter: 'url(#chalkfx)'}}>
    {items.map(([t, x, y, s, rot, c], i) => <div key={i} style={{position: 'absolute', left: x, top: y, fontFamily: HAND, fontWeight: 700, fontSize: s,
      color: c ?? th.text, opacity: c ? 0.9 : 0.5, transform: `rotate(${rot}deg)`, whiteSpace: 'nowrap'}}>{t}</div>)}
  </AbsoluteFill>
);

export const CODE_AVATAR = 1600;
export const CodeAvatar: React.FC<{name?: string}> = () => (
  <AbsoluteFill>
    <Slate w={CODE_AVATAR} h={CODE_AVATAR} seed="cav" />
    <Doodles items={[['</>', 250, 190, 190, -12, th.warn], ['{ }', 1130, 200, 170, 10, th.accent], ['O(n)', 1150, 480, 110, 8], ['Σ', 230, 470, 150, -8],
      ['[2, 7, 11]', 560, 90, 90, -3]]} />
    <Teacher shots={pose('count', 'proud')} words={[]} look={LOOK} place={{s: 3.0, x: 200, y: 330}} />
  </AbsoluteFill>
);

export const CB_W = 2560, CB_H = 1440;
export const CodeBanner: React.FC<{name?: string; line1?: string; line2?: string; guides?: boolean}> = ({name = 'โค้ดวันละโค้ด',
  line1 = 'LeetCode  •  Algorithms  •  Math', line2 = 'วันละโจทย์ เข้าใจในหนึ่งนาที', guides}) => (
  <AbsoluteFill>
    <Slate w={CB_W} h={CB_H} seed="cbn" />
    <Doodles items={[
      ['for i in range(n):', 130, 330, 64, -4], ['if need in seen:', 180, 1020, 60, 3], ['return [i, j]', 1900, 1060, 62, -3],
      ['O(log n)', 2150, 330, 84, 8, th.accent], ['dp[i][j]', 120, 640, 80, -6, th.warn], ['n(n+1)/2', 2230, 660, 76, 5],
      ['Σ', 420, 180, 120, -10], ['√2', 2040, 160, 100, 8], ['{ }', 1700, 1180, 110, -8, th.accent], ['[ ]', 700, 1170, 110, 6],
      ['2  7  11  15', 980, 1080, 70, -2], ['π', 2380, 980, 110, 12, th.warn], ['x²', 300, 1200, 90, 0]]} />
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{position: 'relative', width: 1546, height: 423}}>
        <Teacher shots={pose('point', 'happy')} words={[]} look={LOOK} place={{s: 1.05, x: 70, y: 22}} />
        <div style={{position: 'absolute', left: 560, top: 30, right: 0, display: 'flex', flexDirection: 'column', filter: 'url(#chalkfx)'}}>
          <div style={{fontFamily: HAND, fontWeight: 700, fontSize: 138, lineHeight: '180px', color: th.text, whiteSpace: 'nowrap'}}>{name}</div>
          <svg width={780} height={26} style={{marginTop: -10}}><path d="M6,14 Q390,2 772,16" stroke={th.warn} strokeWidth={9} fill="none" strokeLinecap="round" /></svg>
          <div style={{marginTop: 14, fontFamily: HAND, fontWeight: 700, fontSize: 56, color: th.accent, whiteSpace: 'nowrap'}}>{line1}</div>
          <div style={{marginTop: 4, fontFamily: HAND, fontWeight: 700, fontSize: 54, color: th.warn, whiteSpace: 'nowrap'}}>{line2}</div>
        </div>
      </div>
    </AbsoluteFill>
    {guides ? <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: 1546, height: 423, outline: '4px dashed #00ff88'}} />
      <div style={{position: 'absolute', width: CB_W, height: 423, outline: '4px dashed #ffcc00'}} /></AbsoluteFill> : null}
  </AbsoluteFill>
);
