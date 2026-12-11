import React, {useEffect, useMemo, useState} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {continueRender, delayRender, random, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {CameraMove} from '../types';

/* Deterministic randomness: every frame of a render (rendered in parallel tabs) must agree. */
export const rng = (seed: string | number) => {
  let i = 0;
  return () => random(`${seed}-${i++}`);
};

export const useTime = () => {
  const f = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  return {t: f / fps, f, fps, dur: durationInFrames / fps, p: durationInFrames > 1 ? f / (durationInFrames - 1) : 0};
};

/* A camera move as a transform of the whole scene group (the camera itself stays put).
   Moves never stop dead: the easing keeps some speed at both ends, and a slow "handheld" float
   (sway + a little roll) runs under every move, so no shot looks like a still image.
   Moves: push, pull, drift, orbit, rise, flyby (slides past), dive (accelerates in), reveal (pulls
   back while turning), spiral (pushes in while rolling), static (float only). */
export const CameraRig: React.FC<{cam?: CameraMove; children: React.ReactNode}> = ({cam, children}) => {
  const {p, t} = useTime();
  const a = cam?.amount ?? 1;
  const s = p * p * (3 - 2 * p);
  const e = 0.25 * p + 0.75 * s; // smoothstep with a little speed kept at both ends
  const fl = cam?.float ?? 1;
  let pos: [number, number, number] = [Math.sin(t * 0.71) * 0.05 * fl, Math.sin(t * 0.93 + 1.3) * 0.045 * fl, 0];
  let rot: [number, number, number] = [Math.sin(t * 0.61 + 0.4) * 0.006 * fl, Math.sin(t * 0.53) * 0.008 * fl, Math.sin(t * 0.47 + 2) * 0.012 * fl];
  const add = (d: [number, number, number], r: [number, number, number] = [0, 0, 0]) => {
    pos = [pos[0] + d[0], pos[1] + d[1], pos[2] + d[2]];
    rot = [rot[0] + r[0], rot[1] + r[1], rot[2] + r[2]];
  };
  switch (cam?.move ?? 'drift') {
    case 'push': add([0, 0, e * 3.0 * a], [0, 0, (e - 0.5) * 0.05 * a]); break;
    case 'pull': add([0, 0, (1 - e) * 3.0 * a - 0.5], [0, 0, (0.5 - e) * 0.05 * a]); break;
    case 'orbit': add([0, 0, e * 0.9 * a], [0, (e - 0.3) * 1.5 * a, 0]); break;
    case 'rise': add([0, (0.5 - e) * 2.2 * a, e * 0.8 * a], [(e - 0.5) * 0.12 * a, 0, 0]); break;
    case 'flyby': add([(0.5 - e) * 4.2 * a, (e - 0.5) * 0.6 * a, Math.sin(e * Math.PI) * 1.4 * a], [0, (e - 0.5) * 0.45 * a, (0.5 - e) * 0.1 * a]); break;
    case 'dive': add([0, 0, Math.pow(p, 2.2) * 4.6 * a], [0, 0, Math.pow(p, 2) * 0.12 * a]); break;
    case 'reveal': add([0, 0, (1 - e) * 3.6 * a - 0.6], [0, (1 - e) * 0.5 * a, (1 - e) * 0.22 * a]); break;
    case 'spiral': add([0, 0, e * 2.6 * a], [0, 0, e * 0.55 * a]); break;
    case 'static': break;
    default: add([Math.sin(t * 0.35) * 0.3 * a, Math.cos(t * 0.28) * 0.2 * a, e * 1.4 * a], [0, (e - 0.5) * 0.25 * a, 0]);
  }
  return <group position={pos} rotation={rot}>{children}</group>;
};

/* Image as a three.js texture, holding the render until it has loaded. */
export const useImageTexture = (src?: string) => {
  const [tex, setTex] = useState<THREE.Texture | null>(null);
  const [handle] = useState(() => (src ? delayRender(`texture ${src}`) : null));
  const {advance} = useThree();
  useEffect(() => {
    if (!src) return;
    new THREE.TextureLoader().load(staticFile(src), (t) => {
      t.colorSpace = THREE.SRGBColorSpace;
      t.anisotropy = 8;
      setTex(t);
    }, undefined, () => { if (handle !== null) continueRender(handle); });
  }, [src]);
  // the canvas only redraws on a new frame while rendering: draw once with the texture, then release
  useEffect(() => {
    if (!tex || handle === null) return;
    requestAnimationFrame(() => { advance(performance.now()); continueRender(handle); });
  }, [tex]);
  return tex;
};

export const color = (c: any, fallback: string) => new THREE.Color(typeof c === 'string' ? c : fallback);

/* 3D simplex noise + fbm (Ashima Arts / Stefan Gustavson, MIT). */
export const NOISE_GLSL = /* glsl */ `
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}
vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}
vec4 permute(vec4 x){return mod289(((x*34.)+1.)*x);}
vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-.85373472095314*r;}
float snoise(vec3 v){
  const vec2 C=vec2(1./6.,1./3.);const vec4 D=vec4(0.,.5,1.,2.);
  vec3 i=floor(v+dot(v,C.yyy));vec3 x0=v-i+dot(i,C.xxx);
  vec3 g=step(x0.yzx,x0.xyz);vec3 l=1.-g;vec3 i1=min(g.xyz,l.zxy);vec3 i2=max(g.xyz,l.zxy);
  vec3 x1=x0-i1+C.xxx;vec3 x2=x0-i2+C.yyy;vec3 x3=x0-D.yyy;
  i=mod289(i);
  vec4 p=permute(permute(permute(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
  float n_=.142857142857;vec3 ns=n_*D.wyz-D.xzx;
  vec4 j=p-49.*floor(p*ns.z*ns.z);vec4 x_=floor(j*ns.z);vec4 y_=floor(j-7.*x_);
  vec4 x=x_*ns.x+ns.yyyy;vec4 y=y_*ns.x+ns.yyyy;vec4 h=1.-abs(x)-abs(y);
  vec4 b0=vec4(x.xy,y.xy);vec4 b1=vec4(x.zw,y.zw);
  vec4 s0=floor(b0)*2.+1.;vec4 s1=floor(b1)*2.+1.;vec4 sh=-step(h,vec4(0.));
  vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
  vec3 p0=vec3(a0.xy,h.x);vec3 p1=vec3(a0.zw,h.y);vec3 p2=vec3(a1.xy,h.z);vec3 p3=vec3(a1.zw,h.w);
  vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));
  p0*=norm.x;p1*=norm.y;p2*=norm.z;p3*=norm.w;
  vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m=m*m;
  return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));
}
float fbm(vec3 p){float f=0.,a=.5;for(int i=0;i<6;i++){f+=a*snoise(p);p*=2.02;a*=.5;}return f;}
`;

/* A soft additive glow disc (always facing the camera, which looks down -z). */
export const Glow: React.FC<{size: number; c: THREE.Color; strength?: number; position?: [number, number, number]}> = ({size, c, strength = 1, position = [0, 0, 0]}) => {
  const mat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: {uC: {value: c}, uS: {value: strength}},
    vertexShader: `varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `uniform vec3 uC;uniform float uS;varying vec2 vUv;void main(){float d=length(vUv-.5)*2.;float g=pow(max(0.,1.-d),2.6)*uS;gl_FragColor=vec4(uC*g,g);}`,
  }), [c.getHexString(), strength]);
  return <mesh position={position} material={mat}><planeGeometry args={[size, size]} /></mesh>;
};
