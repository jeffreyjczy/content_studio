import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, NOISE_GLSL, color, useTime} from './common';

/* A small research spaceship (the house design: white hull, orange trim band, lit windows, two
   engines). Built in code, lit by the scene's key light.
   fly: hold (bobs in place) | past (crosses the frame) | toward (comes at the camera) | away (leaves,
   engines toward us) | custom (from -> to). heading/pitch/roll in radians (0 = nose to the right).
   thrust 0-1 (engine plumes), windows 0-1, damaged: flickering lights and venting, size (1 = ~3.4
   units long), hull/trim colours. */
export type ShipProps = {fly?: 'hold' | 'past' | 'toward' | 'away' | 'custom'; from?: [number, number, number]; to?: [number, number, number];
  heading?: number; pitch?: number; roll?: number; thrust?: number; windows?: number; damaged?: boolean; size?: number;
  hull?: string; trim?: string; position?: [number, number, number]; spin?: number};

const plumeMat = () => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  uniforms: {uT: {value: 0}, uK: {value: 1}},
  vertexShader: `varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader: NOISE_GLSL + `uniform float uT,uK;varying vec2 vUv;void main(){float y=vUv.y;  // 1 at the nozzle, 0 at the tail
    float n=.75+.25*snoise(vec3(vUv.x*6.,y*8.-uT*14.,uT*3.));float core=pow(y,1.6);
    vec3 c=mix(vec3(.35,.55,1.),vec3(1.,.95,.85),pow(y,4.));float a=core*n*uK;gl_FragColor=vec4(c*a*1.6,a);}`,
});

const BASIS = new THREE.Euler().setFromRotationMatrix(new THREE.Matrix4().makeBasis(
  new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0)));

export const Ship: React.FC<ShipProps> = (p) => {
  const {t, p: k} = useTime();
  const s = p.size ?? 1;
  const thrust = p.thrust ?? 0.7;
  const hull = useMemo(() => {
    const pts = [[0, 1.75], [0.16, 1.55], [0.3, 1.2], [0.42, 0.7], [0.5, 0.1], [0.5, -0.6], [0.44, -1.2], [0.36, -1.45], [0.2, -1.5], [0, -1.5]]
      .map(([r, y]) => new THREE.Vector2(r, y));
    return new THREE.LatheGeometry(pts, 48);
  }, []);
  const hullMat = useMemo(() => new THREE.MeshStandardMaterial({color: color(p.hull, '#dfe3ea'), metalness: 0.35, roughness: 0.42}), [p.hull]);
  const trimMat = useMemo(() => new THREE.MeshStandardMaterial({color: color(p.trim, '#ff8a3d'), metalness: 0.2, roughness: 0.5, emissive: color(p.trim, '#ff8a3d'), emissiveIntensity: 0.15}), [p.trim]);
  const darkMat = useMemo(() => new THREE.MeshStandardMaterial({color: '#2a3247', metalness: 0.7, roughness: 0.35}), []);
  const glassMat = useMemo(() => new THREE.MeshStandardMaterial({color: '#0b1430', metalness: 0.9, roughness: 0.08, emissive: '#6a8cff', emissiveIntensity: 0.12}), []);
  const flick = p.damaged ? (Math.sin(t * 37) > 0.2 ? 1 : 0.15) * (0.6 + 0.4 * Math.sin(t * 5.3)) : 1;
  const winMat = useMemo(() => new THREE.MeshBasicMaterial({color: '#ffd59a'}), []);
  winMat.color.set('#ffd59a').multiplyScalar((p.windows ?? 1) * flick);
  const plume = useMemo(plumeMat, []);
  plume.uniforms.uT.value = t; plume.uniforms.uK.value = thrust * (p.damaged ? flick : 1);
  // where the ship is
  const e = 0.2 * k + 0.8 * (k * k * (3 - 2 * k));
  const fly = p.fly ?? 'hold';
  const def: Record<string, [[number, number, number], [number, number, number]]> = {
    past: [[-4.6, -0.5, 0], [4.6, 0.5, 0]], toward: [[1.5, 0.5, -22], [0, -0.3, 2.5]], away: [[0, -0.5, 3], [0.6, 0.4, -26]],
    hold: [[0, 0, 0], [0, 0, 0]], custom: [p.from ?? [0, 0, 0], p.to ?? [0, 0, 0]]};
  const [a, b] = def[fly] ?? def.hold;
  const base = p.position ?? [0, 0, 0];
  const pos: [number, number, number] = [base[0] + a[0] + (b[0] - a[0]) * e, base[1] + a[1] + (b[1] - a[1]) * e + Math.sin(t * 0.9) * 0.06, base[2] + a[2] + (b[2] - a[2]) * e];
  const headDef = fly === 'past' ? 0 : fly === 'toward' ? -Math.PI / 2 + 0.5 : fly === 'away' ? Math.PI / 2 + 0.35 : 0.35;
  const heading = p.heading ?? headDef;
  const roll = (p.roll ?? 0) + Math.sin(t * 0.6) * 0.04 + (p.spin ?? 0) * t;
  const strobe = (t * 1.1) % 1 < 0.08 ? 1 : 0;
  return (
    <group position={pos} rotation={[p.pitch ?? 0.12, heading, 0]} scale={s}>
      <group rotation={[roll, 0, 0]}><group rotation={BASIS}>  {/* hull axes: y = nose (+x), z = top (+y), x = sides (+-z) */}
        <mesh geometry={hull} material={hullMat} />
        {/* orange trim band and nose stripe */}
        <mesh material={trimMat} position={[0, -0.25, 0]}><cylinderGeometry args={[0.515, 0.515, 0.16, 48, 1, true]} /></mesh>
        <mesh material={trimMat} position={[0, 1.18, 0]}><cylinderGeometry args={[0.31, 0.33, 0.06, 48, 1, true]} /></mesh>
        {/* cockpit canopy */}
        <mesh material={glassMat} position={[0, 0.98, 0.27]} rotation={[0.3, 0, 0]} scale={[0.19, 0.34, 0.12]}><sphereGeometry args={[1, 32, 24]} /></mesh>
        {/* a row of lit windows on each side */}
        {[-1, 1].map((side) => [0.45, 0.15, -0.15, -0.55, -0.85].map((y, i) => (
          <mesh key={`${side}${i}`} material={winMat} position={[side * 0.49, y, 0.08]} rotation={[0, side * Math.PI / 2, 0]}><planeGeometry args={[0.1, 0.12]} /></mesh>)))}
        {/* radiator wings */}
        {[-1, 1].map((side) => (
          <group key={side} position={[side * 0.95, -0.55, -0.05]} rotation={[0, 0, side * -0.08]}>
            <mesh material={darkMat}><boxGeometry args={[1.05, 0.7, 0.035]} /></mesh>
            <mesh material={trimMat} position={[side * 0.53, 0, 0]}><boxGeometry args={[0.05, 0.72, 0.05]} /></mesh>
          </group>))}
        {/* engines: pods, nozzles, plumes */}
        {[-1, 1].map((side) => (
          <group key={side} position={[side * 0.42, -1.35, -0.12]}>
            <mesh material={darkMat}><cylinderGeometry args={[0.17, 0.2, 0.55, 24]} /></mesh>
            <mesh position={[0, -0.3, 0]}><cylinderGeometry args={[0.15, 0.15, 0.03, 24]} /><meshBasicMaterial color={new THREE.Color('#9fc3ff').multiplyScalar(0.4 + thrust)} /></mesh>
            <mesh material={plume} position={[0, -0.32 - 0.9 * (0.4 + thrust), 0]} rotation={[0, 0, Math.PI]}>
              <coneGeometry args={[0.14, 1.8 * (0.4 + thrust), 24, 1, true]} /></mesh>
            {thrust > 0.05 ? <group position={[0, -0.4, 0]} rotation={[Math.PI / 2, 0, 0]}><Glow size={1.1 * thrust + 0.3} c={new THREE.Color('#7fa8ff')} strength={0.8 * thrust * (p.damaged ? flick : 1)} /></group> : null}
          </group>))}
        {/* nav lights: red left, green right, white strobe on the tail */}
        <mesh position={[-1.47, -0.55, -0.05]}><sphereGeometry args={[0.035, 12, 8]} /><meshBasicMaterial color="#ff3b3b" /></mesh>
        <mesh position={[1.47, -0.55, -0.05]}><sphereGeometry args={[0.035, 12, 8]} /><meshBasicMaterial color="#3bff7a" /></mesh>
        {strobe ? <group position={[0, -1.5, 0.3]}><Glow size={0.7} c={new THREE.Color('#ffffff')} strength={1} /></group> : null}
        {p.damaged ? <group position={[0.4, 0.2, 0.45]}><Glow size={0.5 + 0.4 * Math.abs(Math.sin(t * 9))} c={new THREE.Color('#ffb070')} strength={0.9 * flick} /></group> : null}
      </group></group>
    </group>
  );
};
