import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, NOISE_GLSL, color, rng, useTime} from './common';

/* Alien machines in one family look: dark gold metal with glowing circuit lines that pulse.
   shape: ring (a small spinning gold ring, the series motif) | probe (a long tumbling bipyramid) |
   relay (a huge ring with spokes and a light at its heart) | swarm (hundreds of hexagonal mirrors
   orbiting a centre: put a Sun in `with`) | beacon (a spire with turning rings and a beam of light).
   active 0-1 (how brightly the lines glow), glow colour, size, position, spin. */
export type ArtifactProps = {shape?: 'ring' | 'probe' | 'relay' | 'swarm' | 'beacon'; active?: number; glow?: string; size?: number;
  position?: [number, number, number]; spin?: number; count?: number; seed?: string; tilt?: number};

const keeperMat = (glow: THREE.Color) => new THREE.ShaderMaterial({
  uniforms: {uT: {value: 0}, uG: {value: glow}, uK: {value: 1}, uL: {value: new THREE.Vector3(-0.6, 0.5, 0.8).normalize()}},
  vertexShader: `varying vec3 vN;varying vec3 vP;varying vec3 vV;void main(){vN=normalize(normalMatrix*normal);vP=position;
    vec4 mv=modelViewMatrix*vec4(position,1.);vV=normalize(-mv.xyz);gl_Position=projectionMatrix*mv;}`,
  fragmentShader: NOISE_GLSL + `uniform float uT,uK;uniform vec3 uG,uL;varying vec3 vN;varying vec3 vP;varying vec3 vV;
    void main(){vec3 n=normalize(vN);float d=max(dot(n,uL),0.);vec3 h=normalize(uL+vV);float sp=pow(max(dot(n,h),0.),40.);
      float fr=pow(1.-max(dot(n,vV),0.),3.);
      vec3 base=vec3(.42,.30,.12);vec3 col=base*(.08+d*.9)+vec3(1.,.85,.55)*sp*.9+vec3(.9,.7,.35)*fr*.35;
      // circuit lines: thin grid lines on a warped lattice, with a pulse running along them
      vec3 q=vP*6.+fbm(vP*1.5)*.6;vec3 g=abs(fract(q)-.5);float line=1.-smoothstep(.0,.06,min(min(g.x,g.y),g.z));
      float gate=step(.15,snoise(floor(q)*.37));float pulse=.5+.5*sin(dot(vP,vec3(5.,3.,4.))-uT*3.);
      col+=uG*line*gate*(.35+.9*pulse)*uK;
      gl_FragColor=vec4(col,1.);}`,
});

export const Artifact: React.FC<ArtifactProps> = (p) => {
  const {t} = useTime();
  const g = color(p.glow, '#ffc861');
  const mat = useMemo(() => keeperMat(g), [g.getHexString()]);
  mat.uniforms.uT.value = t; mat.uniforms.uK.value = p.active ?? 0.8;
  const s = p.size ?? (p.shape === 'relay' ? 0.55 : 1), sp = p.spin ?? 1, shape = p.shape ?? 'ring';
  const swarm = useMemo(() => {
    if (shape !== 'swarm') return [];
    const r = rng(p.seed ?? 'swarm');
    return Array.from({length: p.count ?? 260}, () => ({rad: 1.6 + r() * 1.6, inc: (r() - 0.5) * 2.6, a0: r() * 6.283, sp: 0.06 + r() * 0.12, rot: r() * 6.283}));
  }, [shape, p.count, p.seed]);
  const glowK = (p.active ?? 0.8) * (0.85 + 0.15 * Math.sin(t * 2.5));
  let body: React.ReactNode = null;
  if (shape === 'ring') body = (
    <group rotation={[t * 0.7 * sp, t * 1.1 * sp, 0.3]}>
      <mesh material={mat}><torusGeometry args={[0.6, 0.09, 32, 128]} /></mesh>
      <Glow size={2.2} c={g} strength={0.35 * glowK} />
    </group>);
  if (shape === 'probe') body = (
    <group rotation={[0.4 + t * 0.15 * sp, t * 0.25 * sp, 0.2]}>
      <mesh material={mat} scale={[0.45, 1.5, 0.45]}><octahedronGeometry args={[1, 0]} /></mesh>
      <group position={[0, 1.55, 0]}><Glow size={0.9} c={g} strength={glowK} /></group>
      <Glow size={3} c={g} strength={0.18 * glowK} />
    </group>);
  if (shape === 'relay') body = (
    <group rotation={[p.tilt ?? 0.5, 0, 0]}>
      <group rotation={[0, 0, t * 0.08 * sp]}>
        <mesh material={mat}><torusGeometry args={[3, 0.22, 32, 192]} /></mesh>
        <mesh material={mat}><torusGeometry args={[2.55, 0.06, 16, 192]} /></mesh>
        {Array.from({length: 6}, (_, i) => <mesh key={i} material={mat} rotation={[0, 0, (i / 6) * Math.PI * 2]} position={[0, 0, 0]}>
          <boxGeometry args={[0.08, 5.2, 0.08]} /></mesh>)}
      </group>
      <Glow size={3.5 + Math.sin(t * 2) * 0.4} c={g} strength={0.8 * glowK} />
    </group>);
  if (shape === 'swarm') body = (
    <group rotation={[p.tilt ?? 0.35, 0, 0]}>
      {swarm.map((m, i) => {
        const a = m.a0 + t * m.sp * sp;
        const x = Math.cos(a) * m.rad, z = Math.sin(a) * m.rad, y = Math.sin(a + m.inc) * m.rad * Math.sin(m.inc) * 0.6;
        return <mesh key={i} material={mat} position={[x, y, z]} rotation={[m.rot, a * 2, m.rot * 0.5]}><cylinderGeometry args={[0.09, 0.09, 0.012, 6]} /></mesh>;
      })}
    </group>);
  if (shape === 'beacon') body = (
    <group>
      <mesh material={mat} position={[0, -0.6, 0]}><coneGeometry args={[0.35, 3.6, 6]} /></mesh>
      {[0.2, 0.9, 1.5].map((y, i) => <group key={i} position={[0, y - 1, 0]} rotation={[Math.PI / 2 + 0.2 * Math.sin(t + i), 0, t * (0.5 + i * 0.3) * sp * (i % 2 ? -1 : 1)]}>
        <mesh material={mat}><torusGeometry args={[0.9 - i * 0.22, 0.05, 16, 96]} /></mesh></group>)}
      <mesh position={[0, 6, 0]}><cylinderGeometry args={[0.04, 0.25, 12, 24, 1, true]} /><meshBasicMaterial color={g.clone().multiplyScalar(0.6 * glowK)} transparent opacity={0.5} blending={THREE.AdditiveBlending} depthWrite={false} /></mesh>
      <group position={[0, 1.1, 0]}><Glow size={2.4} c={g} strength={glowK} /></group>
    </group>);
  return <group position={p.position ?? [0, 0, 0]} scale={s}>{body}</group>;
};
