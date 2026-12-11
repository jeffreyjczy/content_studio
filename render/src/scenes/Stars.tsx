import React, {useMemo} from 'react';
import * as THREE from 'three';
import {rng, useTime} from './common';

/* Star points. warp > 0 streams them toward the camera (hyperspace feel). Used on its own
   (scene "Starfield") and as the backdrop of every 3D scene. */
export const Stars: React.FC<{count?: number; seed?: string; warp?: number; twinkle?: number; radius?: number; tint?: string; size?: number}> =
  ({count = 3500, seed = 'stars', warp = 0, twinkle = 1, radius = 60, tint = '#cfd8ff', size = 1}) => {
  const {t} = useTime();
  const geo = useMemo(() => {
    const r = rng(seed);
    const pos = new Float32Array(count * 3), col = new Float32Array(count * 3), ph = new Float32Array(count), sz = new Float32Array(count);
    const base = new THREE.Color(tint), warm = new THREE.Color('#ffd2a1'), cool = new THREE.Color('#9fc3ff');
    for (let i = 0; i < count; i++) {
      // spread in a long box in front of the camera (z from -radius to 5)
      pos[i * 3] = (r() - 0.5) * radius * 1.2;
      pos[i * 3 + 1] = (r() - 0.5) * radius * 2.0;
      pos[i * 3 + 2] = -r() * radius + 5;
      const k = r(), c = base.clone().lerp(k < 0.3 ? warm : cool, r() * 0.6);
      col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
      ph[i] = r() * 6.283; sz[i] = Math.pow(r(), 6) * 5 + 0.6;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.setAttribute('phase', new THREE.BufferAttribute(ph, 1));
    g.setAttribute('sz', new THREE.BufferAttribute(sz, 1));
    return g;
  }, [count, seed, radius, tint]);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, vertexColors: true,
    uniforms: {uT: {value: 0}, uWarp: {value: 0}, uTw: {value: 1}, uR: {value: radius}, uS: {value: size}},
    vertexShader: `attribute float phase;attribute float sz;uniform float uT,uWarp,uTw,uR,uS;varying vec3 vC;varying float vA;
      void main(){vec3 p=position;p.z=mod(p.z+5.+uT*uWarp*12.+uR,uR)-uR+5.;
        vec4 mv=modelViewMatrix*vec4(p,1.);gl_Position=projectionMatrix*mv;
        float tw=1.-uTw*.45*(.5+.5*sin(uT*2.3+phase*7.));
        gl_PointSize=sz*uS*(260./-mv.z)*(1.+uWarp*1.5);vC=color;vA=tw*smoothstep(-uR,-uR+8.,p.z);}`,
    fragmentShader: `varying vec3 vC;varying float vA;void main(){vec2 d=gl_PointCoord-.5;float r=length(d);float a=smoothstep(.5,0.,r);a=a*a;gl_FragColor=vec4(vC*a*vA*1.6,a*vA);}`,
  }), [radius, size]);
  mat.uniforms.uT.value = t; mat.uniforms.uWarp.value = warp; mat.uniforms.uTw.value = twinkle;
  return <points geometry={geo} material={mat} />;
};
