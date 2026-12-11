import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, NOISE_GLSL, color, useTime} from './common';

/* A star: boiling surface, limb darkening, corona glow. color: '#ffb347' (sun), '#9fc3ff' (blue
   giant), '#ff5533' (red dwarf). pulse > 0 makes it throb (a dying star). */
export const Sun: React.FC<{color?: string; size?: number; pulse?: number; position?: [number, number, number]}> = (p) => {
  const {t} = useTime();
  const c = color(p.color, '#ffb347');
  const size = (p.size ?? 1.5) * (1 + (p.pulse ?? 0) * 0.06 * Math.sin(t * 2.2));
  const mat = useMemo(() => new THREE.ShaderMaterial({
    uniforms: {uT: {value: 0}, uC: {value: c}},
    vertexShader: `varying vec3 vN;varying vec3 vP;void main(){vN=normalize(normalMatrix*normal);vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform float uT;uniform vec3 uC;varying vec3 vN;varying vec3 vP;void main(){vec3 p=normalize(vP);
      float n=fbm(p*4.+vec3(0.,uT*.08,uT*.05));float g=fbm(p*14.-uT*.1);float mu=max(dot(vN,vec3(0.,0.,1.)),0.);
      vec3 c=uC*(1.1+.5*n)+vec3(1.,.95,.8)*.35*smoothstep(.2,.7,g);c*=.45+.75*pow(mu,.5);gl_FragColor=vec4(c,1.);}`,
  }), [c.getHexString()]);
  mat.uniforms.uT.value = t;
  return (
    <group position={p.position ?? [0, 0, 0]}>
      <Glow size={size * 7} c={c} strength={0.9} position={[0, 0, -0.01]} />
      <mesh material={mat}><sphereGeometry args={[size, 96, 64]} /></mesh>
      <Glow size={size * 3.2} c={new THREE.Color('#fff3d6')} strength={0.35} position={[0, 0, size * 0.2]} />
    </group>
  );
};
