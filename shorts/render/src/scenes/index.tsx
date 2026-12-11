import React from 'react';
import {AbsoluteFill} from 'remotion';
import {CameraMove} from '../types';
import {Board, Cam2D, Stage, theme} from './edu/common';
import {Code} from './edu/Code';
import {ArrayViz, Grid, HashMap, LinkedList, StackQueue} from './edu/Structures';
import {Graph, Tree} from './edu/TreeGraph';
import {Complexity, MathEq, Plot} from './edu/MathPlot';
import {Card, Compare, Tests} from './edu/Cards';
import {Talk} from './edu/Chalk';
import {Items, Tiles} from './edu/Objects';

/* Every scene the shot plan (shots.json) can use: 2D teaching scenes (code, data structures, maths) on a dark board with a 2D camera. Their times are
   absolute seconds on the short's timeline (words.json). props.backdrop: false drops the board. */
const EDU_SCENES: Record<string, React.FC<any>> = {
  Code, Array: ArrayViz, Grid, LinkedList, Stack: (p: any) => <StackQueue kind="stack" {...p} />, Queue: (p: any) => <StackQueue kind="queue" {...p} />,
  HashMap, Tree, Graph, Math: MathEq, Plot, Complexity, Card, Tests, Talk, Compare, Items, Tiles,
};
export const SCENE_NAMES = Object.keys(EDU_SCENES);

export const Scene: React.FC<{scene: string; props?: Record<string, any>; camera?: CameraMove; seed?: string; start?: number; end?: number; accent?: string; styleName?: string}> =
  ({scene, props = {}, camera, seed, start = 0, end, accent, styleName}) => {
  const E = EDU_SCENES[scene];
  if (E) {
    const th = theme(props.accent ?? accent, props.style ?? styleName);
    const fx = th.chalk ? 'url(#chalkfx)' : undefined;   // chalk texture on everything written on the board
    return (
      <AbsoluteFill>
        {props.backdrop === false || th.chalk ? null : <Board th={th} seed={seed} />}
        <Cam2D cam={camera} still={th.chalk}>{scene === 'Talk' ? <AbsoluteFill style={{filter: fx}}><E {...props} t0={start} t1={end} th={th} /></AbsoluteFill>
          : <Stage top={props.top ?? (th.chalk ? 240 : 300)} bottom={th.chalk ? 1225 : 1190}><div style={{filter: fx, display: 'flex', flexDirection: 'column', alignItems: 'center', width: '100%'}}>
            <E {...props} t0={start} th={th} /></div></Stage>}</Cam2D>
      </AbsoluteFill>
    );
  }
  throw new Error(`Unknown scene "${scene}". Known: ${SCENE_NAMES.join(', ')}`);
};
