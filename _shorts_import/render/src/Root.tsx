import React from 'react';
import {Composition, Still} from 'remotion';
import {Avatar, AVATAR} from './Avatar';
import {Banner, BH, BW} from './Banner';
import {CB_H, CB_W, CODE_AVATAR, CodeAvatar, CodeBanner} from './CodeBrand';
import {Thumbnail} from './Thumbnail';
import {FPS, H, ShortProps, W} from './types';
import {UniverseShort} from './UniverseShort';

/* Sample props, so `npm run studio` shows something without a job. render.mjs passes real ones. */
const sample: ShortProps = {
  title: 'What a black hole sounds like', channel: 'Universe Heart', kind: 'fact', accent: '#ffd166', captions: true, voice: null, duration: 16,
  words: 'Somewhere out there a star is collapsing right now and nothing can stop it'.split(' ').map((w, i) => ({w, s: 0.5 + i * 0.42, e: 0.85 + i * 0.42})),
  shots: [
    {start: 0, end: 4, scene: 'Starfield', props: {warp: 0.4}, camera: {move: 'push'}, text: 'Listen.'},
    {start: 4, end: 8, scene: 'BlackHole', camera: {move: 'push', amount: 0.6}},
    {start: 8, end: 12, scene: 'Nebula', props: {colors: ['#2a1a7a', '#ff4fa3', '#45d0ff']}},
    {start: 12, end: 16, scene: 'Planet', props: {type: 'gas', rings: true}, camera: {move: 'orbit'}},
  ],
  thumbnail: {scene: 'BlackHole', text: 'It never stops', sub: 'and it never will'},
};

export const Root: React.FC = () => (
  <>
    <Composition id="UniverseShort" component={UniverseShort as any} width={W} height={H} fps={FPS} durationInFrames={sample.duration * FPS}
      defaultProps={sample as any}
      calculateMetadata={({props}: any) => ({durationInFrames: Math.max(FPS, Math.round((props.duration || 1) * FPS))})} />
    <Still id="Banner" component={Banner as any} width={BW} height={BH} defaultProps={{guides: false}} />
    <Still id="Avatar" component={Avatar} width={AVATAR} height={AVATAR} />
    <Still id="CodeAvatar" component={CodeAvatar as any} width={CODE_AVATAR} height={CODE_AVATAR} defaultProps={{}} />
    <Still id="CodeBanner" component={CodeBanner as any} width={CB_W} height={CB_H} defaultProps={{guides: false}} />
    <Still id="Thumbnail" component={Thumbnail as any} width={W} height={H} defaultProps={sample as any} />
  </>
);
