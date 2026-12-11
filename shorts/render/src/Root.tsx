import React from 'react';
import {Composition, Still} from 'remotion';
import {CB_H, CB_W, CODE_AVATAR, CodeAvatar, CodeBanner} from './CodeBrand';
import {Short} from './Short';
import {Thumbnail} from './Thumbnail';
import {FPS, H, ShortProps, W} from './types';

/* Sample props, so `npm run studio` shows something without a job. render.mjs passes real ones. */
const sample: ShortProps = {
  title: 'Two Sum in one pass', channel: 'Sample channel', kind: 'problem', accent: '#4fd1c5', captions: true, voice: null, duration: 12,
  words: 'Keep a hash map of what you still need and the answer finds itself'.split(' ').map((w, i) => ({w, s: 0.5 + i * 0.42, e: 0.85 + i * 0.42})),
  shots: [
    {start: 0, end: 4, scene: 'Card', props: {title: 'Two Sum', sub: 'one pass'}},
    {start: 4, end: 8, scene: 'Array', props: {values: [2, 7, 11, 15]}},
    {start: 8, end: 12, scene: 'Complexity', props: {time: 'O(n)', space: 'O(n)'}},
  ],
  thumbnail: {scene: 'Card', text: 'Two Sum', sub: 'in one pass'},
};

export const Root: React.FC = () => (
  <>
    <Composition id="Short" component={Short as any} width={W} height={H} fps={FPS} durationInFrames={sample.duration * FPS}
      defaultProps={sample as any}
      calculateMetadata={({props}: any) => ({durationInFrames: Math.max(FPS, Math.round((props.duration || 1) * FPS))})} />
    <Still id="CodeAvatar" component={CodeAvatar as any} width={CODE_AVATAR} height={CODE_AVATAR} defaultProps={{}} />
    <Still id="CodeBanner" component={CodeBanner as any} width={CB_W} height={CB_H} defaultProps={{guides: false}} />
    <Still id="Thumbnail" component={Thumbnail as any} width={W} height={H} defaultProps={sample as any} />
  </>
);
