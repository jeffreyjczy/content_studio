import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, color, rng, useTime} from './common';

/* A spiral galaxy of particles. arms: 2-6; tilt: radians toward the camera (0 = face-on). */
export const Galaxy: React.FC<{arms?: number; count?: number; tilt?: number; core?: string; arm?: string; size?: number; spin?: number; seed?: string; position?: [number, number, number]}> = (p) => {
  const {t} = useTime();
  const n = p.count ?? 45000, arms = p.arms ?? 4, R = p.size ?? 4.2;
  const geo = useMemo(() => {
    const r = rng(p.seed ?? 'galaxy');
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
    const cc = color(p.core, '#ffe2b3'), ca = color(p.arm, '#6fa8ff'), dust = new THREE.Color('#ff7fb0');
    for (let i = 0; i < n; i++) {
      const rad = Math.pow(r(), 1.6) * R;
      const a = (i % arms) / arms * Math.PI * 2 + rad * 1.15;
      const spread = (0.08 + rad * 0.12) * Math.pow(r(), 2.2) * (r() < 0.5 ? -1 : 1);
      const ang = a + spread * 2.5 + (r() - 0.5) * 0.25;
      pos[i * 3] = Math.cos(ang) * rad + (r() - 0.5) * 0.15;
      pos[i * 3 + 1] = (r() - 0.5) * 0.18 * Math.exp(-rad * 0.6);
      pos[i * 3 + 2] = Math.sin(ang) * rad + (r() - 0.5) * 0.15;
      const c = cc.clone().lerp(ca, Math.min(1, rad / R * 1.4));
      if (r() < 0.04) c.lerp(dust, 0.7);
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return g;
  }, [n, arms, R, p.core, p.arm, p.seed]);
  const mat = useMemo(() => new THREE.PointsMaterial({size: 0.024, vertexColors: true, transparent: true, opacity: 0.5,
    blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true}), []);
  return (
    <group position={p.position ?? [0, 0, -1]} rotation={[p.tilt ?? 1.0, 0, 0.3]}>
      <group rotation={[0, -t * (p.spin ?? 0.05), 0]}><points geometry={geo} material={mat} /></group>
      <group rotation={[-(p.tilt ?? 1.0), 0, 0]}><Glow size={R * 1.3} c={color(p.core, '#ffe2b3')} strength={0.8} /></group>
    </group>
  );
};
