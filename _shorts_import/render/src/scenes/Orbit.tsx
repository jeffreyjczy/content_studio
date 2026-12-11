import React, {useMemo} from 'react';
import * as THREE from 'three';
import {useTime} from './common';
import {Planet} from './Planet';
import {Sun} from './Sun';

/* Something orbiting something: a star (or planet) in the middle, a planet on a visible orbit,
   optionally a moon. period: seconds per orbit. */
export const Orbit: React.FC<{center?: 'sun' | 'planet'; centerColor?: string; planet?: any; radius?: number; period?: number; moon?: boolean; tilt?: number}> = (p) => {
  const {t} = useTime();
  const R = p.radius ?? 1.85, per = p.period ?? 10, a = (t / per) * Math.PI * 2;
  const line = useMemo(() => {
    const pts = Array.from({length: 257}, (_, i) => new THREE.Vector3(Math.cos(i / 256 * Math.PI * 2) * R, 0, Math.sin(i / 256 * Math.PI * 2) * R));
    return new THREE.BufferGeometry().setFromPoints(pts);
  }, [R]);
  const pos: [number, number, number] = [Math.cos(a) * R, 0, Math.sin(a) * R];
  return (
    <group rotation={[p.tilt ?? 0.42, 0, 0]}>
      {p.center === 'planet' ? <Planet type="gas" size={1.1} /> : <Sun color={p.centerColor} size={0.55} />}
      <lineLoop geometry={line}><lineBasicMaterial color="#8fa6ff" transparent opacity={0.35} /></lineLoop>
      <group position={pos}>
        <Planet type="rocky" size={0.22} {...(p.planet || {})} light={[-pos[0], 0.2, -pos[2] + 2]} />
        {p.moon ? <group rotation={[0, t * 2.2, 0]}><group position={[0.7, 0, 0]}><Planet type="ice" size={0.09} /></group></group> : null}
      </group>
    </group>
  );
};
