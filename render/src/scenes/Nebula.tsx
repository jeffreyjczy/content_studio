import React, {useMemo} from 'react';
import * as THREE from 'three';
import {NOISE_GLSL, color, useTime} from './common';

/* Glowing gas clouds (domain-warped noise) in up to three colours, drifting slowly. */
export const Nebula: React.FC<{colors?: string[]; density?: number; speed?: number; seed?: number; scale?: number}> = (p) => {
  const {t} = useTime();
  const c = p.colors ?? ['#3b1c8c', '#d94fa3', '#46c3ff'];
  const mat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: {uT: {value: 0}, uA: {value: color(c[0], '#3b1c8c')}, uB: {value: color(c[1], '#d94fa3')}, uC: {value: color(c[2], '#46c3ff')},
      uD: {value: p.density ?? 1}, uSeed: {value: p.seed ?? 2}, uS: {value: p.scale ?? 1}},
    vertexShader: `varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform float uT,uD,uSeed,uS;uniform vec3 uA,uB,uC;varying vec2 vUv;
      void main(){vec2 uv=(vUv-.5)*vec2(1.,1.78)*.95*uS;vec3 p=vec3(uv,uSeed+uT*.012);
        vec3 q=vec3(fbm(p),fbm(p+vec3(5.2,1.3,2.8)),0.);
        float f=fbm(p+1.5*q+vec3(0.,0.,uT*.01));
        float m=smoothstep(-.15,.65,f)*uD;
        vec3 col=mix(uA,uB,smoothstep(-.25,.55,f));col=mix(col,uC,smoothstep(.25,.85,q.x)*.8);
        col+=uC*pow(max(f,0.),3.)*1.2;
        float dust=smoothstep(.35,.8,fbm(p*1.7+7.));col*=(1.-.5*dust);
        float a=clamp(m*.95,0.,1.);gl_FragColor=vec4(col*a*1.35,a);}`,
  }), [c.join(), p.density, p.seed, p.scale]);
  mat.uniforms.uT.value = t * (p.speed ?? 1);
  return <mesh material={mat} position={[0, 0, -12]}><planeGeometry args={[18, 32]} /></mesh>;
};
