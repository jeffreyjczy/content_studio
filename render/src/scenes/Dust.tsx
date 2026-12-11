import React, {useMemo} from 'react';
import * as THREE from 'three';
import {AbsoluteFill, random} from 'remotion';
import {rng, useTime} from './common';

/* Soft out-of-focus dust drifting toward the camera, close to the lens. It sits inside the camera
   rig, so every camera move shows depth (near dust moves fast, the planet slowly) and no 3D shot
   ever looks like a still. Wrapped in view space: dust that passes the camera comes back far away. */
export const Dust: React.FC<{count?: number; seed?: string; speed?: number; tint?: string; strength?: number}> =
  ({count = 340, seed = 'dust', speed = 0.35, tint = '#c9d4ff', strength = 1}) => {
  const {t} = useTime();
  const geo = useMemo(() => {
    const r = rng(seed + '-dust');
    const pos = new Float32Array(count * 3), sz = new Float32Array(count), ph = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      pos[i * 3] = (r() - 0.5) * 6.6; pos[i * 3 + 1] = (r() - 0.5) * 11.6; pos[i * 3 + 2] = r() * 11.5;
      sz[i] = 0.4 + Math.pow(r(), 3) * 1.6; ph[i] = r() * 6.283;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('sz', new THREE.BufferAttribute(sz, 1));
    g.setAttribute('phase', new THREE.BufferAttribute(ph, 1));
    return g;
  }, [count, seed]);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    uniforms: {uT: {value: 0}, uSp: {value: speed}, uC: {value: new THREE.Color(tint)}, uK: {value: strength}},
    vertexShader: `attribute float sz;attribute float phase;uniform float uT,uSp;varying float vA;varying float vBlur;
      void main(){
        vec3 p=position;p.x+=sin(uT*.3+phase)*.15;p.y+=cos(uT*.23+phase*1.7)*.15+uT*.04;
        vec4 mv=modelViewMatrix*vec4(p.x,p.y,0.,1.);
        float z=mod(p.z+uT*uSp+mv.z+8.,11.5);      // 0 (far) .. 11.5 (at the lens); drifts closer, faster when the camera pushes in
        float d=12.-z;                              // 12 (far) .. 0.5 (at the lens)
        // half the dust streams out past the lens (true depth), half keeps filling the frame (bokeh)
        float k=fract(phase*.159)<.5?1.5:d/8.;
        mv.xy=p.xy*k+(mv.xy-p.xy);mv.z=-d;
        gl_Position=projectionMatrix*mv;
        gl_PointSize=min(sz*(150./d),70.);
        vBlur=smoothstep(4.,1.,d);                  // near = big soft bokeh
        vA=smoothstep(.6,1.6,d)*smoothstep(12.,9.,d)*(.55+.45*sin(uT*1.3+phase*5.));}`,
    fragmentShader: `uniform vec3 uC;uniform float uK;varying float vA;varying float vBlur;
      void main(){float r=length(gl_PointCoord-.5)*2.;float core=mix(smoothstep(1.,0.,r),smoothstep(1.,.6,r)*.5,vBlur);
        float a=core*vA*mix(.8,.38,vBlur)*uK;gl_FragColor=vec4(uC*a,a);}`,
  }), [tint, strength, speed]);
  mat.uniforms.uT.value = t;
  return <points geometry={geo} material={mat} frustumCulled={false} />;
};

/* Shooting stars: a few thin bright streaks crossing the frame at random (deterministic) times.
   rate = streaks per 10 s. Drawn in 2D over the 3D scene. */
export const Meteors: React.FC<{seed?: string; rate?: number}> = ({seed = 'm', rate = 1.6}) => {
  const {t, dur} = useTime();
  const n = Math.max(0, Math.round((dur / 10) * rate + (random(seed + 'n') - 0.5)));
  const list = Array.from({length: n}, (_, i) => {
    const r = (k: string) => random(`${seed}-${i}-${k}`);
    return {at: 0.3 + r('t') * Math.max(0.1, dur - 1.2), x: 8 + r('x') * 84, y: 6 + r('y') * 45, ang: 18 + r('a') * 40 * (r('d') < 0.5 ? 1 : -1) + (r('d') < 0.5 ? 0 : 180),
      len: 260 + r('l') * 320, life: 0.55 + r('f') * 0.45, w: 2 + r('w') * 2};
  });
  return (
    <AbsoluteFill style={{pointerEvents: 'none', overflow: 'hidden'}}>
      {list.map((m, i) => {
        const k = (t - m.at) / m.life;
        if (k < 0 || k > 1) return null;
        const travel = k * 520, o = Math.sin(k * Math.PI);
        return <div key={i} style={{position: 'absolute', left: `${m.x}%`, top: `${m.y}%`, width: m.len, height: m.w, borderRadius: m.w,
          transformOrigin: '100% 50%', transform: `rotate(${m.ang}deg) translateX(${travel}px)`, opacity: o,
          background: 'linear-gradient(90deg, rgba(255,255,255,0) 0%, rgba(190,205,255,.35) 60%, #fff 100%)',
          boxShadow: '0 0 12px rgba(200,215,255,.8)'}} />;
      })}
    </AbsoluteFill>
  );
};
