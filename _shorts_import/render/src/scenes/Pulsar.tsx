import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, color, useTime} from './common';

/* A pulsar: a tiny, blinding neutron star with two beams sweeping round like a lighthouse, and a
   faint glowing disk. When a beam points at the camera the whole frame flashes.
   rate: turns per second (0.6 reads well; real ones spin far faster - say so in the script),
   tilt: angle between the beams and the spin axis, color: beam colour, size, position. */
export const Pulsar: React.FC<{rate?: number; tilt?: number; color?: string; size?: number; position?: [number, number, number]}> = (p) => {
  const {t} = useTime();
  const c = color(p.color, '#a9c8ff');
  const s = p.size ?? 1;
  const beamMat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: {uC: {value: c}},
    vertexShader: `varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `uniform vec3 uC;varying vec2 vUv;void main(){float y=vUv.y;float a=pow(y,2.2)*.55*(1.-abs(vUv.x-.5)*.6);gl_FragColor=vec4(mix(uC,vec3(1.),y*y)*a,a);}`,
  }), [c.getHexString()]);
  const diskMat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: {uC: {value: c}},
    vertexShader: `varying vec3 vP;void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `uniform vec3 uC;varying vec3 vP;void main(){float r=length(vP.xy);float a=exp(-r*1.4)*.35*smoothstep(.15,.35,r);gl_FragColor=vec4(uC*a,a);}`,
  }), [c.getHexString()]);
  const ang = t * Math.PI * 2 * (p.rate ?? 0.6);
  const tilt = p.tilt ?? 0.7;
  // how directly a beam faces the camera (beam axis after spin + tilt, vs +z)
  const bz = Math.abs(Math.sin(tilt) * Math.cos(ang - Math.PI / 2));
  const flash = Math.pow(Math.max(0, bz - 0.55) / 0.45, 3);
  return (
    <group position={p.position ?? [0, 0.4, 0]} scale={s}>
      <mesh material={diskMat} rotation={[-1.25, 0, 0.2]}><planeGeometry args={[9, 9]} /></mesh>
      <group rotation={[0.25, 0, 0.15]}>
        <group rotation={[0, ang, 0]}>
          <group rotation={[0, 0, tilt]}>
            {/* cones point their tip (uv.y = 1, brightest) at the star and widen outward */}
            <mesh material={beamMat} position={[0, 4, 0]} rotation={[Math.PI, 0, 0]}><coneGeometry args={[0.55, 8, 32, 1, true]} /></mesh>
            <mesh material={beamMat} position={[0, -4, 0]}><coneGeometry args={[0.55, 8, 32, 1, true]} /></mesh>
          </group>
        </group>
      </group>
      <mesh><sphereGeometry args={[0.16, 32, 24]} /><meshBasicMaterial color={new THREE.Color('#eef4ff')} /></mesh>
      <Glow size={2.2} c={c} strength={0.9} />
      <Glow size={0.8} c={new THREE.Color('#ffffff')} strength={1} position={[0, 0, 0.05]} />
      {flash > 0.01 ? <Glow size={30} c={c} strength={0.5 * flash} position={[0, 0, 0.5]} /> : null}
    </group>
  );
};
