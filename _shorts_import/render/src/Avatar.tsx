import React, {useMemo} from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as THREE from 'three';
import {Galaxy} from './scenes/Galaxy';
import {Nebula} from './scenes/Nebula';
import {Stars} from './scenes/Stars';
import {Glow, rng} from './scenes/common';

/* Channel profile picture: a heart of stars at the core of a spiral galaxy.
   Square; YouTube shows it as a circle, so everything important sits in the middle 70 %. */
export const AVATAR = 1600;

const heartXY = (t: number): [number, number] => {
  const s = Math.sin(t);
  return [16 * s * s * s / 17, (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) / 17 + 0.12];
};

export const HeartStars: React.FC<{size: number; point?: number}> = ({size, point = 0.03}) => {
  const geo = useMemo(() => {
    const r = rng('heart'), n = 26000;
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
    const rim = new THREE.Color('#ff6fb5'), core = new THREE.Color('#fff1d6'), gold = new THREE.Color('#ffc46b');
    // fill: rejection sampling inside the same curve as the outline (point-in-polygon), so there are no seam lines
    const poly = Array.from({length: 360}, (_, k) => heartXY(k / 360 * Math.PI * 2));
    const inside = (x: number, y: number) => { let c = false; for (let k = 0, m = poly.length - 1; k < poly.length; m = k++) {
      const [xi, yi] = poly[k], [xj, yj] = poly[m]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    for (let i = 0; i < n; i++) {
      let x: number, y: number, f: number;
      if (r() < 0.5) { [x, y] = heartXY(r() * Math.PI * 2); f = 1; const j = 0.06 * Math.pow(r(), 2); const a2 = r() * Math.PI * 2; x += Math.cos(a2) * j; y += Math.sin(a2) * j; }
      else { do { x = (r() - 0.5) * 2.1; y = (r() - 0.5) * 2.1; } while (!inside(x, y)); f = Math.min(0.92, Math.hypot(x, y - 0.1) * 1.1); x *= 0.97; y *= 0.97; }
      pos[i * 3] = x * size;
      pos[i * 3 + 1] = y * size;
      pos[i * 3 + 2] = (r() - 0.5) * 0.15;
      const c = core.clone().lerp(f > 0.9 ? rim : gold, Math.min(1, f * 1.1));
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return g;
  }, [size]);
  const mat = useMemo(() => new THREE.PointsMaterial({size: point, vertexColors: true, transparent: true, opacity: 0.85,
    blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true}), [point]);
  return <points geometry={geo} material={mat} />;
};

export const Avatar: React.FC = () => (
  <AbsoluteFill style={{background: 'radial-gradient(circle at 50% 50%, #1a1040 0%, #07051a 55%, #020108 100%)'}}>
    <ThreeCanvas width={AVATAR} height={AVATAR} camera={{fov: 50, position: [0, 0, 8], near: 0.1, far: 200}} gl={{antialias: true, preserveDrawingBuffer: true}}>
      <Stars seed="avatar" count={2500} warp={0} />
      <group scale={2.2}><Nebula colors={['#2a1468', '#ff4fa3', '#4cc3ff']} density={0.7} seed={7} scale={0.9} /></group>
      <Galaxy tilt={1.25} size={4.8} arms={3} core="#ffd9a8" arm="#8f7dff" seed="avatar-galaxy" />
      <Glow size={7} c={new THREE.Color('#ff5fa8')} strength={0.55} position={[0, 0, 0.2]} />
      <Glow size={3.2} c={new THREE.Color('#ffe0b0')} strength={0.7} position={[0, 0.05, 0.3]} />
      <group position={[0, 0, 0.5]}><HeartStars size={1.75} /></group>
    </ThreeCanvas>
  </AbsoluteFill>
);
