import React from 'react';
import {AbsoluteFill, Freeze, continueRender, delayRender} from 'remotion';
import {Scene} from './scenes';
import {ChalkBoard} from './scenes/edu/Chalk';
import {HAND, theme} from './scenes/edu/common';
import {Teacher} from './scenes/edu/Teacher';
import {Shot, ShortProps} from './types';

/* Chalk channels (theme.style "chalk"): the classroom from the video, the teacher pointing at the board, and on the
   board the QUESTION the short answers (thumbnail.question, never the answer), with one line of the video's data
   under it (thumbnail.example) and a label from the title ("LeetCode ข้อ 20"). Without a question: text + sub.
   Everything that matters sits in the middle 3:4 (y 240-1680), what Instagram's grid and Facebook's feed show. */
/* Shrinks its content (never grows it) until it fits maxW: measured after the fonts are ready. */
const Fit: React.FC<{maxW: number; children: React.ReactNode}> = ({maxW, children}) => {
  const ref = React.useRef<HTMLDivElement>(null);
  const [k, setK] = React.useState(1);
  const [handle] = React.useState(() => delayRender('fit thumbnail text'));
  React.useLayoutEffect(() => {
    // fonts (Mali for Thai) arrive late: measure every 100 ms until the width holds still 3 times (max 3 s)
    let last = -1, same = 0, n = 0, timer: any;
    const tick = () => {
      const el = ref.current;
      const w = el ? Math.max(el.scrollWidth, ...Array.from(el.querySelectorAll('div')).map((d) => (d as HTMLElement).scrollWidth)) : 0;
      same = w === last ? same + 1 : 0; last = w; n++;
      if ((same >= 3 && w > 0) || n > 30) { setK(w > maxW ? maxW / w : 1); continueRender(handle); return; }
      timer = setTimeout(tick, 100);
    };
    tick();
    return () => clearTimeout(timer);
  }, [handle, maxW]);
  // zoom (Chromium) shrinks the layout box too, so the lines below move up with it
  return <div ref={ref} style={{display: 'inline-block', zoom: k} as React.CSSProperties}>{children}</div>;
};
const visLen = (s: string) => s.replace(/[ัิ-ฺ็-๎]/g, '').length;   // Thai marks take no width
const ChalkThumb: React.FC<ShortProps> = (p) => {
  const th = theme(p.theme?.accent ?? undefined, 'chalk');
  const spec = p.thumbnail;
  const label = (p.title.match(/^(.{2,30}?ข้อ\s*[\w-]+)\s*[:：]/) || [])[1] || '';
  const question = (spec?.question || '').trim();
  const main = question || spec?.text || p.title.replace(/^.{2,30}?ข้อ\s*[\w-]+\s*[:：]\s*/, '');
  const lines = main.split('\n').map((l) => l.trim()).filter(Boolean);
  const longest = Math.max(...lines.map(visLen), 4);
  const size = question ? Math.max(96, Math.min(185, Math.floor(1450 / Math.max(7, longest))))
    : Math.max(96, Math.min(230, Math.floor(1500 / Math.max(5, longest))));
  const sub = question ? '' : spec?.sub || '';
  const thai = /[฀-๿]/.test(main);
  const pose: Shot[] = [{start: 0, end: 5, scene: 'Talk', teacher: {pose: 'point', mood: 'happy', look: 'viewer', layout: 'side'}} as any];
  const chalk = {filter: 'url(#chalkfx)', fontFamily: HAND, fontWeight: 700, textAlign: 'center' as const};
  // the question mark in yellow chalk, so the line reads as a question at a glance
  const qmark = (l: string) => /[?？]$/.test(l) ? <>{l.slice(0, -1)}<span style={{color: th.warn, marginLeft: 6}}>?</span></> : l;
  return (
    <AbsoluteFill>
      <ChalkBoard th={th} seed="thumb" />
      <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', top: 210, height: 860, bottom: 'auto'}}>
        <div style={{width: 960, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14}}>
          {label ? <div style={{...chalk, fontSize: 80, lineHeight: 1.5, color: th.warn}}>{label}</div> : null}
          <Fit maxW={920}><div style={{position: 'relative', ...chalk, fontSize: size, lineHeight: thai ? 1.42 : 1.1, color: th.text}}>
            {lines.map((l, i) => <div key={i} style={{whiteSpace: 'nowrap'}}>{question ? qmark(l) : l}</div>)}
            {question ? null : <svg style={{position: 'absolute', left: '4%', right: '4%', bottom: -14, width: '92%', height: 30, overflow: 'visible', filter: 'url(#chalkfx)'}}
              viewBox="0 0 100 10" preserveAspectRatio="none">
              <path d="M1,6 Q50,1 99,7" stroke={th.warn} fill="none" vectorEffect="non-scaling-stroke" style={{strokeWidth: 9}} strokeLinecap="round" />
            </svg>}
          </div></Fit>
          {question && spec?.example ? <div style={{...chalk, marginTop: 26, fontSize: Math.min(104, Math.floor(1700 / Math.max(10, visLen(spec.example)))),
            lineHeight: 1.4, color: th.accent, padding: '4px 34px', border: `5px solid ${th.accent}`, borderRadius: 18, whiteSpace: 'pre'}}>{spec.example}</div> : null}
          {sub ? <div style={{...chalk, marginTop: 34, fontSize: Math.min(120, Math.floor(size * 0.6)), lineHeight: 1.5, color: th.accent}}>{sub}</div> : null}
        </div>
      </AbsoluteFill>
      <Teacher shots={pose} words={[]} look={p.teacher ?? undefined} accent={p.teacher?.top ?? '#2f7f78'} place={{s: 1.0, x: -40, y: 1000}} />
      <AbsoluteFill style={{alignItems: 'flex-end', justifyContent: 'flex-end', padding: '0 70px 150px 0'}}>
        <div style={{fontFamily: '"Segoe UI Variable Display", "Segoe UI", "Leelawadee UI", sans-serif', fontWeight: 700, fontSize: 52,
          color: 'rgba(255,255,255,.85)', textShadow: '0 3px 10px rgba(0,0,0,.8)'}}>{p.channel}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const Thumbnail: React.FC<ShortProps> = (p) => {
  if (p.theme?.style === 'chalk') return <ChalkThumb {...p} />;
  const th = p.thumbnail || {scene: p.shots[0]?.scene || 'Starfield', props: p.shots[0]?.props, text: p.title};
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <Freeze frame={Math.round((th.at ?? 2) * 30)}>
        <Scene scene={th.scene} props={th.props} camera={th.camera ?? {move: 'static'}} seed="thumb" accent={p.theme?.accent} />
      </Freeze>
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(0,0,0,.55) 0%, rgba(0,0,0,0) 40%, rgba(0,0,0,0) 62%, rgba(0,0,0,.7) 100%)'}} />
      <AbsoluteFill style={{alignItems: 'center', justifyContent: 'flex-start', paddingTop: 300}}>
        <div style={{maxWidth: 960, textAlign: 'center', fontFamily: '"Arial Black", "Segoe UI Black", Impact, sans-serif', fontWeight: 900, fontSize: 150,
          lineHeight: '150px', color: '#fff', textTransform: 'uppercase', WebkitTextStroke: '16px #000', paintOrder: 'stroke fill',
          textShadow: '0 12px 0 rgba(0,0,0,.85)'}}>{th.text}</div>
        {th.sub ? <div style={{marginTop: 34, maxWidth: 860, textAlign: 'center', fontFamily: '"Segoe UI", sans-serif', fontWeight: 800, fontSize: 60,
          color: p.accent || '#ffd166', textTransform: 'uppercase', textShadow: '0 4px 14px rgba(0,0,0,.9)'}}>{th.sub}</div> : null}
      </AbsoluteFill>
      <AbsoluteFill style={{alignItems: 'center', justifyContent: 'flex-end', paddingBottom: 140}}>
        <div style={{fontFamily: '"Segoe UI Variable Display", "Segoe UI", "Leelawadee UI", sans-serif', fontWeight: 700,
          fontSize: /^[\x00-\x7f]*$/.test(p.channel) ? 40 : 50, letterSpacing: /^[\x00-\x7f]*$/.test(p.channel) ? '0.4em' : '0.06em',
          color: 'rgba(255,255,255,.85)'}}>{p.channel.toUpperCase()}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
