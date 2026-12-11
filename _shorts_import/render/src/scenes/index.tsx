import React from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {CameraMove, H, W} from '../types';
import {BlackHole} from './BlackHole';
import {CameraRig} from './common';
import {Dust, Meteors} from './Dust';
import {Galaxy} from './Galaxy';
import {KenBurns} from './KenBurns';
import {Nebula} from './Nebula';
import {Orbit} from './Orbit';
import {Planet} from './Planet';
import {Shore} from './Shore';
import {Stars} from './Stars';
import {Sun} from './Sun';
import {Ship} from './Ship';
import {Model} from './Model';
import {Wormhole} from './Wormhole';
import {Pulsar} from './Pulsar';
import {Artifact} from './Artifact';
import {Board, Cam2D, Stage, theme} from './edu/common';
import {Code} from './edu/Code';
import {ArrayViz, Grid, HashMap, LinkedList, StackQueue} from './edu/Structures';
import {Graph, Tree} from './edu/TreeGraph';
import {Complexity, MathEq, Plot} from './edu/MathPlot';
import {Card, Compare, Tests} from './edu/Cards';
import {Talk} from './edu/Chalk';
import {Items, Tiles} from './edu/Objects';

/* Every scene the shot plan (shots.json) can use. 3D scenes get a star backdrop and a camera
   move; props are passed through. Every 3D scene also gets drifting dust near the lens (props.dust:
   false to turn off, or {count, strength, tint}) and the odd shooting star (props.meteors: streaks
   per 10 s, 0 = none; Shore has neither by default).
   props.with: [{scene, props}] adds more 3D things to the same shot (a Ship flying into a Wormhole, an
   astronaut Model in front of a Planet). A key light (props.light: [x,y,z], props.lightColor) lights
   the models; the shader scenes ignore it. To add a scene: make a component, add it here and to
   channels/<id>/PLAYBOOK.md (Scene vocabulary). */
const THREE_SCENES: Record<string, React.FC<any>> = {
  Starfield: () => null,
  Planet, Sun, BlackHole, Nebula, Galaxy, Orbit, Shore, Ship, Model, Wormhole, Pulsar, Artifact,
};
const BACKDROPS = ['Shore', 'Wormhole'];  // full-screen planes: no star layer, no shooting stars
/* 2D teaching scenes (code, data structures, maths) on a dark board with a 2D camera. Their times are
   absolute seconds on the short's timeline (words.json). props.backdrop: false drops the board. */
const EDU_SCENES: Record<string, React.FC<any>> = {
  Code, Array: ArrayViz, Grid, LinkedList, Stack: (p: any) => <StackQueue kind="stack" {...p} />, Queue: (p: any) => <StackQueue kind="queue" {...p} />,
  HashMap, Tree, Graph, Math: MathEq, Plot, Complexity, Card, Tests, Talk, Compare, Items, Tiles,
};
export const SCENE_NAMES = [...Object.keys(THREE_SCENES), 'KenBurns', ...Object.keys(EDU_SCENES)];

export const Scene: React.FC<{scene: string; props?: Record<string, any>; camera?: CameraMove; seed?: string; start?: number; end?: number; accent?: string; styleName?: string}> =
  ({scene, props = {}, camera, seed, start = 0, end, accent, styleName}) => {
  if (scene === 'KenBurns') return <KenBurns {...(props as any)} />;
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
  const C = THREE_SCENES[scene];
  if (!C) throw new Error(`Unknown scene "${scene}". Known: ${SCENE_NAMES.join(', ')}`);
  const backdrop = BACKDROPS.includes(scene);
  const stars = props.stars ?? (backdrop ? false : {});
  const dust = props.dust ?? (scene === 'Shore' ? false : {});
  const meteors: number = typeof props.meteors === 'number' ? props.meteors
    : backdrop ? 0 : ['Starfield', 'Galaxy', 'Nebula'].includes(scene) ? 1.6 : 0.7;
  const key = Array.isArray(props.light) ? props.light.map((v: number) => v * 5) : [-4, 2.5, 5];  // same direction as Planet's sun
  const extra: {scene: string; props?: Record<string, any>}[] = Array.isArray(props.with) ? props.with : [];
  return (
    <AbsoluteFill style={{background: props.background ?? 'radial-gradient(ellipse at 50% 40%, #0c0a22 0%, #03020a 70%)'}}>
      <ThreeCanvas width={W} height={H} camera={{fov: 50, position: [0, 0, 8], near: 0.1, far: 200}} gl={{antialias: true, preserveDrawingBuffer: true}}>
        <CameraRig cam={camera}>
          {stars === false ? null : <Stars seed={seed ?? scene} warp={scene === 'Starfield' ? (props.warp ?? 0.15) : 0} count={stars.count ?? (scene === 'Starfield' ? 5000 : 3000)} tint={stars.tint} />}
          <ambientLight intensity={0.22} color="#8fa0ff" />
          <directionalLight position={key} intensity={2.6} color={props.lightColor ?? '#fff4e6'} />
          <directionalLight position={[3, -1, -4]} intensity={0.9} color="#6f8cff" />
          <C {...props} />
          {extra.map((w, i) => {
            const X = THREE_SCENES[w.scene];
            if (!X || w.scene === 'Starfield') throw new Error(`with[${i}]: unknown or unusable scene "${w.scene}"`);
            return <X key={i} {...(w.props || {})} />;
          })}
          {dust === false ? null : <Dust seed={seed ?? scene} count={dust.count} strength={dust.strength} tint={dust.tint} speed={dust.speed} />}
        </CameraRig>
      </ThreeCanvas>
      {meteors > 0 ? <Meteors seed={(seed ?? scene) + '-m'} rate={meteors} /> : null}
    </AbsoluteFill>
  );
};
