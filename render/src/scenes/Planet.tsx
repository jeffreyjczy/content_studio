import React, {useMemo} from 'react';
import * as THREE from 'three';
import {NOISE_GLSL, color, useImageTexture, useTime} from './common';

/* A planet. type: gas (bands), rocky, ice, lava, earth, or a real map: texture = "assets/x.jpg"
   (an equirectangular map). rings: true for Saturn-like rings. light: direction of the sun.
   Alive by default: gas bands flow (each latitude at its own speed), the planet turns visibly.
   clouds: 0-1 adds a separate cloud layer turning faster than the ground (rocky, ice, earth, lava).
   moons: 1-3 small moons circling the planet. */
export type PlanetProps = {type?: 'gas' | 'rocky' | 'ice' | 'lava' | 'earth'; color1?: string; color2?: string; atmosphere?: string;
  rings?: boolean; ringColor?: string; clouds?: number; cloudColor?: string; moons?: number; size?: number; spin?: number; tilt?: number; texture?: string; light?: [number, number, number];
  position?: [number, number, number]; seed?: number};
const TYPES = {gas: 0, rocky: 1, ice: 2, lava: 3, earth: 4};
const DEFAULTS: Record<string, [string, string, string]> = {
  gas: ['#e3c08a', '#9b6a3c', '#f5d7a8'], rocky: ['#9a8572', '#4b3d33', '#c9b9a6'], ice: ['#cfe9ff', '#6f9cc8', '#bfe3ff'],
  lava: ['#2a1410', '#ff5a1f', '#ff8a3d'], earth: ['#1d4f8f', '#3f7a3a', '#8fc7ff'],
};

export const Planet: React.FC<PlanetProps> = (p) => {
  const {t} = useTime();
  const type = p.type ?? 'gas';
  const [d1, d2, dA] = DEFAULTS[type];
  const tex = useImageTexture(p.texture);
  const size = p.size ?? 1.6;
  const light = new THREE.Vector3(...(p.light ?? [-1, 0.4, 0.8])).normalize();
  const mat = useMemo(() => new THREE.ShaderMaterial({
    uniforms: {uT: {value: 0}, uType: {value: TYPES[type] ?? 0}, uC1: {value: color(p.color1, d1)}, uC2: {value: color(p.color2, d2)},
      uL: {value: light}, uMap: {value: null}, uHasMap: {value: 0}, uSeed: {value: p.seed ?? 1}},
    vertexShader: `varying vec3 vN;varying vec3 vP;varying vec2 vUv;void main(){vN=normalize(normalMatrix*normal);vP=position;vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `
      uniform float uT,uType,uHasMap,uSeed;uniform vec3 uC1,uC2,uL;uniform sampler2D uMap;varying vec3 vN;varying vec3 vP;varying vec2 vUv;
      void main(){
        vec3 p=normalize(vP)+uSeed*3.1;vec3 c;float emis=0.;
        if(uHasMap>.5){c=texture2D(uMap,vUv).rgb;}
        else if(uType<.5){float lat=normalize(vP).y;float sh=uT*.07*sin(lat*7.+uSeed);vec3 q=vec3(p.x*cos(sh)-p.z*sin(sh),p.y,p.x*sin(sh)+p.z*cos(sh));
          float n=fbm(vec3(lat*3.,q.x*.6,q.z*.6)+vec3(0.,0.,uT*.05));p=q;
          float b=sin(lat*22.+n*3.5);c=mix(uC1,uC2,.5+.5*b);c=mix(c,uC1*1.15,smoothstep(.6,.9,fbm(p*4.)));}
        else if(uType<1.5){float n=fbm(p*2.4);float cr=smoothstep(.55,.6,abs(snoise(p*7.)));c=mix(uC2,uC1,.5+.5*n)*(1.-.25*cr);}
        else if(uType<2.5){float n=fbm(p*3.);float cr=1.-smoothstep(.0,.04,abs(snoise(p*5.)));c=mix(uC1,uC2,.5+.5*n);c=mix(c,uC2*.6,cr*.8);}
        else if(uType<3.5){float n=fbm(p*3.+uT*.03);float cr=1.-smoothstep(.0,.06,abs(n));c=mix(uC1,uC1*1.4,.5+.5*n);emis=cr;c=mix(c,uC2,cr);}
        else{float n=fbm(p*1.8);float land=smoothstep(.02,.08,n);c=mix(uC1,uC2,land);float cl=smoothstep(.15,.5,fbm(p*3.+vec3(uT*.05,0.,0.)));c=mix(c,vec3(1.),cl*.8);
             float ice=smoothstep(.75,.85,abs(normalize(vP).y));c=mix(c,vec3(.95),ice);}
        float d=max(dot(normalize(vN),uL),0.);float lit=smoothstep(-.05,.35,d);
        vec3 col=c*(.035+lit*1.05)+c*emis*1.4;
        gl_FragColor=vec4(col,1.);}`,
  }), [type, p.color1, p.color2, p.seed, light.x, light.y, light.z]);
  if (tex && mat.uniforms.uMap.value !== tex) { mat.uniforms.uMap.value = tex; mat.uniforms.uHasMap.value = 1; }
  mat.uniforms.uT.value = t;
  const atm = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.BackSide,
    uniforms: {uC: {value: color(p.atmosphere, dA)}, uL: {value: light}},
    vertexShader: `varying vec3 vN;void main(){vN=normalize(normalMatrix*normal);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: `uniform vec3 uC,uL;varying vec3 vN;void main(){float d=-dot(vN,vec3(0.,0.,1.));float f=pow(smoothstep(0.,.5,d),1.6);float l=.2+.8*smoothstep(-.5,.5,dot(-vN,uL));gl_FragColor=vec4(uC*f*l*.9,f*l*.9);}`,
  }), [p.atmosphere, dA, light.x, light.y, light.z]);
  const cloudMat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: {uT: {value: 0}, uC: {value: color(p.cloudColor, '#ffffff')}, uL: {value: light}, uK: {value: p.clouds ?? 0}, uSeed: {value: (p.seed ?? 1) + 7.}},
    vertexShader: `varying vec3 vN;varying vec3 vP;void main(){vN=normalize(normalMatrix*normal);vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform float uT,uK,uSeed;uniform vec3 uC,uL;varying vec3 vN;varying vec3 vP;
      void main(){vec3 p=normalize(vP)*2.6+uSeed;float n=fbm(p+vec3(uT*.04,0.,uT*.02));float w=fbm(p*2.3-vec3(0.,uT*.03,0.));
        float a=smoothstep(.05,.55,n+.35*w)*uK;float d=max(dot(normalize(vN),uL),0.);float lit=smoothstep(-.05,.35,d);
        gl_FragColor=vec4(uC*(.04+lit),a*(.25+.75*lit));}`,
  }), [p.cloudColor, p.clouds, p.seed, light.x, light.y, light.z]);
  cloudMat.uniforms.uT.value = t;
  const ringMat = useMemo(() => new THREE.ShaderMaterial({
    transparent: true, side: THREE.DoubleSide, depthWrite: false,
    uniforms: {uC: {value: color(p.ringColor, '#d9c49c')}, uIn: {value: size * 1.35}, uOut: {value: size * 2.4}},
    vertexShader: `varying vec3 vP;void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform vec3 uC;uniform float uIn,uOut;varying vec3 vP;void main(){float r=(length(vP.xy)-uIn)/(uOut-uIn);
      float b=.55+.45*snoise(vec3(r*38.,0.,0.));float gap=smoothstep(.0,.02,abs(r-.62));float a=b*gap*smoothstep(0.,.05,r)*smoothstep(1.,.9,r)*.85;gl_FragColor=vec4(uC*(.6+.6*b),a);}`,
  }), [p.ringColor, size]);
  const spin = (p.spin ?? 0.12) * t;
  const nMoons = Math.min(3, Math.max(0, p.moons ?? 0));
  return (
    <group position={p.position ?? [0, 0, 0]} rotation={[0, 0, p.tilt ?? 0.25]}>
      <mesh material={mat} rotation={[0, spin, 0]}><sphereGeometry args={[size, 128, 96]} /></mesh>
      {p.clouds ? <mesh material={cloudMat} rotation={[0, spin * 1.6, 0]} scale={1.018}><sphereGeometry args={[size, 96, 64]} /></mesh> : null}
      <mesh material={atm} scale={1.13}><sphereGeometry args={[size, 64, 48]} /></mesh>
      {Array.from({length: nMoons}, (_, i) => {
        const R = size * (1.9 + i * 0.75), sp = 0.55 / (1 + i * 0.6), a0 = i * 2.1 + (p.seed ?? 1);
        const ang = a0 + t * sp, inc = 0.18 + i * 0.12;
        return <group key={i} rotation={[inc, 0, 0]}><group position={[Math.cos(ang) * R, 0, Math.sin(ang) * R]}>
          <MoonBall size={size * (0.11 - i * 0.02)} light={light} seed={i + 3} /></group></group>;
      })}
      {p.rings ? <mesh material={ringMat} rotation={[Math.PI / 2 - 0.35, 0, 0]}><ringGeometry args={[size * 1.35, size * 2.4, 256, 1]} /></mesh> : null}
    </group>
  );
};

/* A small grey moon lit from the same side as its planet. */
const MoonBall: React.FC<{size: number; light: THREE.Vector3; seed: number}> = ({size, light, seed}) => {
  const mat = useMemo(() => new THREE.ShaderMaterial({
    uniforms: {uL: {value: light}, uSeed: {value: seed}},
    vertexShader: `varying vec3 vN;varying vec3 vP;void main(){vN=normalize(normalMatrix*normal);vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform vec3 uL;uniform float uSeed;varying vec3 vN;varying vec3 vP;void main(){vec3 p=normalize(vP)*3.+uSeed;
      float n=fbm(p);vec3 c=mix(vec3(.38,.36,.34),vec3(.75,.73,.7),.5+.5*n);float d=max(dot(normalize(vN),uL),0.);gl_FragColor=vec4(c*(.03+smoothstep(-.05,.35,d)),1.);}`,
  }), [light.x, light.y, light.z, seed]);
  return <mesh material={mat}><sphereGeometry args={[size, 48, 32]} /></mesh>;
};
