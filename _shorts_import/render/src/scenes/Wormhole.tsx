import React, {useMemo} from 'react';
import * as THREE from 'three';
import {NOISE_GLSL, color, useTime} from './common';

/* A wormhole: a sphere-shaped window onto another sky. Stars around it are bent into arcs by its
   gravity (lensing), a thin bright ring marks the edge, and the far sky inside swirls slowly.
   Drawn as one full-screen plane (stars included; props.stars:false is set automatically).
   size: radius (1.6); open: 0-1 how open it is, or opening:true to open during the shot;
   inside / inside2: colours of the far sky; ring: edge colour; swirl: speed; x, y: centre;
   pull: 0-1 the frame is drawn toward the mouth (being swallowed). */
export type WormholeProps = {size?: number; open?: number; opening?: boolean; inside?: string; inside2?: string; ring?: string;
  swirl?: number; x?: number; y?: number; pull?: number; seed?: number};

export const Wormhole: React.FC<WormholeProps> = (p) => {
  const {t, p: k} = useTime();
  const mat = useMemo(() => new THREE.ShaderMaterial({
    depthWrite: false,
    uniforms: {uT: {value: 0}, uR: {value: 1.6}, uIn: {value: color(p.inside, '#ffb35c')}, uIn2: {value: color(p.inside2, '#3fd0ff')},
      uRing: {value: color(p.ring, '#fff1d0')}, uSw: {value: p.swirl ?? 1}, uC: {value: new THREE.Vector2(p.x ?? 0, p.y ?? 0.6)},
      uPull: {value: 0}, uSeed: {value: p.seed ?? 3}},
    vertexShader: `varying vec2 vP;void main(){vP=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `uniform float uT,uR,uSw,uPull,uSeed;uniform vec3 uIn,uIn2,uRing;uniform vec2 uC;varying vec2 vP;
      float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
      vec3 stars(vec2 q,float dens,vec3 tint){vec3 c=vec3(0.);for(int l=0;l<3;l++){float sc=6.+float(l)*7.;vec2 g=q*sc;vec2 id=floor(g);vec2 f=fract(g)-.5;
        float h=hash(id+float(l)*17.+uSeed);if(h>1.-dens){vec2 o=vec2(hash(id+3.),hash(id+7.))-.5;float d=length(f-o*.7);
        float b=pow(max(0.,1.-d*7.),3.)*(.5+.5*hash(id+11.));c+=mix(vec3(1.),tint,hash(id+5.))*b;}}return c;}
      void main(){vec2 v=vP-uC;float d=length(v);vec2 dir=v/max(d,1e-4);float R=uR;
        // pulled toward the mouth
        v*=1.-uPull*.35*smoothstep(4.,0.,d);d=length(v);
        vec3 col;
        if(d>R){ // outside: our sky, lensed (light from behind is bent around the mouth)
          float bend=R*R/d;vec2 q=v-dir*bend*.9;
          float n=fbm(vec3(q*.25,uSeed))*.5+.5;
          col=vec3(.012,.012,.04)+vec3(.05,.03,.12)*pow(n,2.)*1.2+stars(q*.18,.07,vec3(.7,.8,1.));
          col+=uRing*.25*exp(-(d-R)*2.2)+uIn*.08*exp(-(d-R)*.8);
        }else{ // inside: the far sky, fish-eyed and swirling
          float r=d/R;float a=atan(v.y,v.x)+uT*.12*uSw*(1.-r)*2.+ (1.-r)*(1.-r)*3.;
          vec2 q=vec2(cos(a),sin(a))*pow(r,.6)*3.;
          float n=fbm(vec3(q*.7,uT*.03+uSeed));
          col=mix(uIn2*.15,uIn*.55,smoothstep(-.3,.7,n))+stars(q*.35+5.,.12,uIn)*1.3;
          col*=.6+.6*smoothstep(1.,.3,r);
        }
        // the edge: a thin bright ring with streaks running around it
        float e=abs(d-R);float ang=atan(v.y,v.x);
        float streak=.6+.4*sin(ang*14.+uT*2.*uSw+fbm(vec3(ang*2.,uT*.3,0.))*4.);
        col+=uRing*(exp(-e*e*900.)*1.6+exp(-e*9.)*.35)*streak;
        gl_FragColor=vec4(col,1.);}`,
  }), [p.inside, p.inside2, p.ring, p.seed, p.x, p.y]);
  const open = p.opening ? Math.min(1, k * 1.3) : (p.open ?? 1);
  mat.uniforms.uT.value = t; mat.uniforms.uSw.value = p.swirl ?? 1; mat.uniforms.uPull.value = p.pull ?? 0;
  mat.uniforms.uR.value = Math.max(0.0001, (p.size ?? 1.6) * (1 - Math.pow(1 - open, 3)));
  return <mesh material={mat} position={[0, 0, -4]}><planeGeometry args={[16, 20]} /></mesh>;
};
