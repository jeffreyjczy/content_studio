import React from 'react';
import {AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Captions} from './Captions';
import {Scene} from './scenes';
import {ChalkBoard} from './scenes/edu/Chalk';
import {theme} from './scenes/edu/common';
import {TEACHER_RIGHT, Teacher, teacherLayoutAt} from './scenes/edu/Teacher';
import {ShortProps, Transition} from './types';

const FADE = 12; // frames two shots overlap during a transition

const ShotText: React.FC<{text: string; at?: 'top' | 'center'}> = ({text, at}) => {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const {fps} = useVideoConfig();
  const o = interpolate(f, [4, 10, durationInFrames - 10, durationInFrames], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const pop = spring({frame: f - 4, fps, config: {damping: 11, stiffness: 160, mass: 0.7}});
  const sc = interpolate(pop, [0, 1], [0.55, 1]) * (1 + 0.025 * Math.sin(f / 9));   // pops in, then breathes
  const track = interpolate(pop, [0, 1], [0.18, 0.02]);
  const y = interpolate(pop, [0, 1], [40, 0]) + Math.sin(f / 14) * 4;
  const glow = 0.45 + 0.25 * Math.sin(f / 7);
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: at === 'center' ? 'center' : 'flex-start', paddingTop: at === 'center' ? 0 : 330}}>
      <div style={{opacity: o, transform: `translateY(${y}px) scale(${sc})`, maxWidth: 880, textAlign: 'center', fontFamily: '"Segoe UI Variable Display", "Segoe UI", sans-serif',
        fontWeight: 800, fontSize: 104, lineHeight: '112px', color: '#fff', textTransform: 'uppercase', letterSpacing: `${track}em`,
        textShadow: `0 0 40px rgba(120,100,255,${glow}), 0 6px 0 rgba(0,0,0,.6)`}}>{text}</div>
    </AbsoluteFill>
  );
};

const Brand: React.FC<{channel: string; kind: string; series?: {name: string; episode: number} | null}> = ({channel, kind, series}) => (
  <AbsoluteFill style={{alignItems: 'center', paddingTop: 80}}>
    <div style={{fontFamily: '"Segoe UI Variable Display", "Segoe UI", "Leelawadee UI", sans-serif', fontWeight: 700,
      fontSize: /^[\x00-\x7f]*$/.test(channel) ? 30 : 38, letterSpacing: /^[\x00-\x7f]*$/.test(channel) ? '0.42em' : '0.06em',  // wide tracking breaks Thai and other scripts
      color: 'rgba(255,255,255,.78)', textShadow: '0 2px 8px rgba(0,0,0,.8)'}}>{channel.toUpperCase()}</div>
    {series ? <div style={{marginTop: 12, padding: '4px 16px', borderRadius: 20, border: '2px solid rgba(165,147,255,.85)', color: '#ddd6ff',
      fontFamily: '"Segoe UI", sans-serif', fontWeight: 700, fontSize: 24, letterSpacing: '0.2em', background: 'rgba(10,5,40,.5)'}}>
      {series.name.toUpperCase()} · PART {series.episode}</div> : null}
  </AbsoluteFill>
);

export const UniverseShort: React.FC<ShortProps> = (p) => {
  const {fps, durationInFrames} = useVideoConfig();
  const shots = [...p.shots].sort((a, b) => a.start - b.start);
  const chalk = p.theme?.style === 'chalk';
  // the chalkboard never zooms or slides: zoom/whip become the chalk wipe there
  const tr = (s: {transition?: string}) => (chalk ? (!s.transition || s.transition === 'zoom' || s.transition === 'whip' ? 'wipe' : s.transition)
    : (s.transition ?? 'zoom')) as any;
  const capBox = p.teacher ? (t: number) => { const l = teacherLayoutAt(shots, t); const left = l === 'off' ? 170 : TEACHER_RIGHT[l]; return {left, width: 1050 - left}; } : undefined;
  return (
    <AbsoluteFill style={{background: '#000'}}>
      {chalk ? <ChalkBoard th={theme(p.theme?.accent, 'chalk')} /> : null}
      {shots.map((s, i) => {
        const from = i === 0 ? 0 : Math.round(s.start * fps);
        const until = i === shots.length - 1 ? durationInFrames : Math.round(shots[i + 1].start * fps) + FADE;
        return (
          <Sequence key={i} from={from} durationInFrames={Math.max(1, until - from)} name={`${i + 1}. ${s.scene}`}>
            <Fade first={i === 0} still={chalk} kind={tr(s)} next={i < shots.length - 1 ? tr(shots[i + 1]) : null}>
              <Scene scene={s.scene} props={s.props} camera={s.camera} seed={`shot${i}`} start={s.start}
                end={i < shots.length - 1 ? shots[i + 1].start : durationInFrames / fps} accent={p.theme?.accent} styleName={p.theme?.style} />
              {s.text ? <ShotText text={s.text} at={s.textAt} /> : null}
            </Fade>
          </Sequence>
        );
      })}
      {/* darken top and bottom a little so the brand and captions read on any scene */}
      {chalk ? null : <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(0,0,0,.45) 0%, rgba(0,0,0,0) 18%, rgba(0,0,0,0) 52%, rgba(0,0,0,.35) 75%, rgba(0,0,0,.55) 100%)'}} />}
      {p.teacher ? <Teacher shots={shots} words={p.words} look={p.teacher} accent={p.teacher.top ?? '#2f7f78'} /> : null}
      <Brand channel={p.channel} kind={p.kind} series={p.series} />
      {p.captions !== false ? <Captions words={p.words} accent={p.accent || '#ffd166'} box={capBox} font={(p as any).captionFont || undefined} /> : null}
      {p.voice ? <Audio src={staticFile(p.voice)} /> : null}
    </AbsoluteFill>
  );
};

/* How a shot comes in (kind) and goes out (next: the following shot's transition). */
const Fade: React.FC<{first: boolean; kind: Transition; next: Transition | null; still?: boolean; children: React.ReactNode}> = ({first, kind, next, still, children}) => {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const cl = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};
  const k = first ? 1 : interpolate(f, [0, FADE], [0, 1], cl);  // 0 -> 1 while coming in
  const ein = 1 - Math.pow(1 - k, 3);                               // ease out
  const out = next ? interpolate(f, [durationInFrames - FADE, durationInFrames], [0, 1], cl) : 0;  // 0 -> 1 while the next shot comes in
  let o = 1, sc = 1, tx = 0, blur = 0, bright = 1, flash = 0, clip = 0;
  if (!first) {
    switch (kind) {
      case 'cut': break;
      case 'wipe': {
        if (still) { const k2 = interpolate(f, [FADE / 2, FADE], [0, 1], cl); clip = 1 - (1 - Math.pow(1 - k2, 3)); o = k2 > 0 ? 1 : 0; }
        else clip = 1 - ein;
        break;
      }
      case 'fade': o = k; break;
      case 'flash': o = interpolate(f, [0, 3], [0, 1], cl); flash = interpolate(f, [0, 2, FADE], [0.9, 0.75, 0], cl); sc = 1.06 - 0.06 * ein; break;
      case 'whip': o = interpolate(f, [0, 5], [0, 1], cl); tx = (1 - ein) * 70; blur = (1 - ein) * 28; break;
      case 'warp': o = k; sc = 1.6 - 0.6 * ein; blur = (1 - ein) * 16; bright = 1 + (1 - ein) * 0.9; break;   // never below 1: the frame stays covered
      default: o = k; sc = 1.14 - 0.14 * ein; blur = (1 - ein) * 8;   // zoom
    }
  }
  if (out > 0) {   // the outgoing shot moves with the incoming one
    if (next === 'zoom' || next === 'flash') sc *= 1 + out * 0.1;
    if (next === 'warp') { sc *= 1 + out * 0.5; bright *= 1 + out * 0.6; }
    if (next === 'wipe') o *= still ? Math.max(0, 1 - out * 2) : 1 - out;   // chalk: gone before the next board is written
    if (next === 'whip') { const oe = 1 - Math.pow(1 - out, 3); tx -= oe * 70; blur += oe * 28; }
  }
  if (still) { sc = 1; tx = 0; }   // chalkboard: transitions never zoom or slide
  const filter = [blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : '', bright !== 1 ? `brightness(${bright.toFixed(2)})` : ''].join(' ').trim();
  return (
    <AbsoluteFill style={{opacity: o, transform: `translateX(${tx}%) scale(${sc})`, filter: filter || undefined,
      clipPath: clip > 0.001 ? `inset(0 ${(clip * 100).toFixed(2)}% 0 0)` : undefined}}>
      {children}
      {flash > 0 ? <AbsoluteFill style={{background: '#fff', opacity: flash}} /> : null}
    </AbsoluteFill>
  );
};
