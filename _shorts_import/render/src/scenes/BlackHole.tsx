import React, {useMemo} from 'react';
import * as THREE from 'three';
import {Glow, NOISE_GLSL, color, useTime} from './common';

/* A black hole: event horizon, a hot spinning accretion disk with Doppler brightening on one side,
   the lensed far side of the disk arching over the top (the "Interstellar" look) and a photon ring. */
const diskFrag = NOISE_GLSL + `uniform float uT,uIn,uOut,uSpin,uFade;uniform vec3 uHot,uCool;varying vec3 vP;
  void main(){float r=length(vP.xy);float k=(r-uIn)/(uOut-uIn);if(k<0.||k>1.)discard;
    float ang=atan(vP.y,vP.x);float sw=ang+uT*uSpin*(1.4/(.25+k));
    float n=fbm(vec3(cos(sw)*k*4.,sin(sw)*k*4.,k*6.));float streak=.55+.45*sin(sw*3.+k*40.+n*4.);
    vec3 c=mix(uHot,uCool,smoothstep(0.,.8,k));float b=(1.-k)*(1.-k)*1.9+.12;
    float dop=1.+.65*cos(ang);
    float a=smoothstep(0.,.06,k)*smoothstep(1.,.55,k);
    gl_FragColor=vec4(c*b*dop*(.55+.6*n)*streak*uFade,a*uFade);}`;
const vert = `varying vec3 vP;void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;

export const BlackHole: React.FC<{size?: number; spin?: number; tilt?: number; hot?: string; cool?: string; position?: [number, number, number]}> = (p) => {
  const {t} = useTime();
  const s = p.size ?? 0.9;
  const mk = (fade: number) => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    uniforms: {uT: {value: 0}, uIn: {value: s * 1.5}, uOut: {value: s * 4.6}, uSpin: {value: p.spin ?? 0.6}, uFade: {value: fade},
      uHot: {value: color(p.hot, '#fff1c8')}, uCool: {value: color(p.cool, '#ff6a1a')}},
    vertexShader: vert, fragmentShader: diskFrag,
  });
  const disk = useMemo(() => mk(1), [s, p.spin, p.hot, p.cool]);
  const lensed = useMemo(() => mk(0.55), [s, p.spin, p.hot, p.cool]);
  disk.uniforms.uT.value = t; lensed.uniforms.uT.value = t;
  const ring = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: {uR: {value: s * 1.08}, uC: {value: color(p.hot, '#ffe6b0')}},
    vertexShader: vert,
    fragmentShader: `uniform float uR;uniform vec3 uC;varying vec3 vP;void main(){float d=abs(length(vP.xy)-uR);float a=exp(-d*d*4000.)*.9+exp(-d*40.)*.18;gl_FragColor=vec4(uC*a,a);}`,
  }), [s, p.hot]);
  const tilt = p.tilt ?? 1.36;
  return (
    <group position={p.position ?? [0, 0, 0]}>
      <Glow size={s * 12} c={color(p.cool, '#ff6a1a')} strength={0.35} position={[0, 0, -2]} />
      {/* far side of the disk, bent up and over the hole by gravity: a ring facing the camera, behind it */}
      <mesh material={lensed} position={[0, 0, -0.2]} scale={[1, 0.92, 1]}><ringGeometry args={[s * 1.5, s * 4.6, 256, 8]} /></mesh>
      <mesh><sphereGeometry args={[s, 64, 48]} /><meshBasicMaterial color="black" /></mesh>
      <mesh material={ring} position={[0, 0, s * 0.02]}><planeGeometry args={[s * 4, s * 4]} /></mesh>
      <mesh material={disk} rotation={[-tilt, 0, 0.12]}><ringGeometry args={[s * 1.5, s * 4.6, 256, 8]} /></mesh>
    </group>
  );
};
