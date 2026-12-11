import React, {useMemo} from 'react';
import * as THREE from 'three';
import {NOISE_GLSL, color, useTime} from './common';

/* An alien shoreline seen at eye level: a hazy sky, a still liquid sea with reflections, optional
   slow rain, a glow on the horizon (sunrise through haze), and an optional lighthouse with a
   sweeping beam. Drawn as one full-screen shader plane, so use it without stars (props.stars:false
   is set automatically). Camera: push / pull / drift / rise / static (not orbit).
   horizon: y of the horizon in scene units (visible frame ~ -5.6..5.6; -9 = all sky, 8 = all sea). */
export type ShoreProps = {
  sky?: string; skyLow?: string; sea?: string; haze?: number; horizon?: number;
  rain?: number; rainSpeed?: number;
  glow?: number; glowColor?: string; glowX?: number;
  lighthouse?: boolean; lightX?: number; lightScale?: number; lamp?: string; beam?: number; beamSpeed?: number;
  seed?: number;
};

export const Shore: React.FC<ShoreProps> = (p) => {
  const {t} = useTime();
  const mat = useMemo(() => new THREE.ShaderMaterial({
    depthWrite: false,
    uniforms: {
      uT: {value: 0}, uSky: {value: color(p.sky, '#6b3a12')}, uSkyLow: {value: color(p.skyLow, '#d98a3a')},
      uSea: {value: color(p.sea, '#0b0704')}, uHaze: {value: p.haze ?? 0.6}, uHor: {value: p.horizon ?? -1.2},
      uRain: {value: p.rain ?? 0}, uRainSp: {value: p.rainSpeed ?? 0.6},
      uGlow: {value: p.glow ?? 0}, uGlowC: {value: color(p.glowColor, '#ffc070')}, uGlowX: {value: p.glowX ?? 1.0},
      uLH: {value: p.lighthouse === false ? 0 : 1}, uLX: {value: p.lightX ?? -1.0}, uLS: {value: p.lightScale ?? 1},
      uLamp: {value: color(p.lamp, '#fff1c4')}, uBeam: {value: p.beam ?? 1}, uBeamSp: {value: p.beamSpeed ?? 0.9},
      uSeed: {value: p.seed ?? 1},
    },
    vertexShader: `varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader: NOISE_GLSL + `
      uniform float uT,uHaze,uHor,uRain,uRainSp,uGlow,uGlowX,uLH,uLX,uLS,uBeam,uBeamSp,uSeed;
      uniform vec3 uSky,uSkyLow,uSea,uGlowC,uLamp;
      varying vec2 vUv;
      float h1(vec2 q){return fract(sin(dot(q,vec2(127.1,311.7))+uSeed*17.)*43758.5453);}
      // signed distance-ish mask of the lighthouse silhouette (1 inside)
      float tower(vec2 q,float base,float s){
        float H=3.0*s; float y=(q.y-base)/H; if(y<0.||y>1.2) return 0.;
        float w=mix(.24,.14,clamp(y,0.,1.))*s;
        float body=step(abs(q.x),w)*step(y,.86);
        float gallery=step(abs(q.x),.2*s)*step(.86,y)*step(y,.885);
        float lantern=step(abs(q.x),.12*s)*step(.885,y)*step(y,1.0);
        float cap=step(abs(q.x),max(0.,.15*s*(1.-(y-1.)/.12)))*step(1.,y)*step(y,1.12);
        return max(max(body,gallery),max(lantern,cap));
      }
      void main(){
        vec2 q=(vUv-.5)*vec2(16.,20.);
        float t=uT;
        // ---- sky
        float hy=q.y-uHor;
        vec3 sky=mix(uSkyLow,uSky,smoothstep(0.,6.5,hy));
        float bands=fbm(vec3(q.x*.18+t*.015,q.y*.55,uSeed));
        float wisps=fbm(vec3(q.x*.5-t*.03,q.y*1.4,uSeed+3.));
        sky*=.82+.25*bands+.12*wisps*uHaze;
        // sunrise glow through the haze
        vec2 gq=vec2((q.x-uGlowX)*.55,hy);
        float g=exp(-length(gq)*.55)*uGlow;
        sky+=uGlowC*g*1.25+uGlowC*uGlow*.18*exp(-max(hy,0.)*.25);
        // ---- lighthouse geometry
        float s=uLS; float base=uHor+.12*s; vec2 lp=vec2(uLX,base+3.0*s*.94);
        vec2 rel=q-lp;
        float ang=t*uBeamSp; float face=cos(ang); float toward=sin(ang);
        float dir=face>=0.?1.:-1.;
        float along=rel.x*dir;
        float beam=0.;
        if(uLH>.5&&along>0.){
          float spread=.035+along*.085;
          beam=exp(-pow(rel.y/spread,2.))*exp(-along*.09)*pow(abs(face),.6);
          beam*=.65+.5*fbm(vec3(q*.6,t*.2));
        }
        float flare=uLH*(.35+1.6*pow(max(toward,0.),10.));
        float lampGlow=exp(-length(rel)*2.6/s)*flare+exp(-length(rel)*.45/s)*.22*flare;
        vec3 col;
        if(hy>=0.){
          col=sky;
          col+=uLamp*beam*uBeam*.9;
        } else {
          // ---- sea: dark, glassy, slow ripples, reflections stretched vertically
          float d=-hy;
          float rip=snoise(vec3(q.x*1.2,d*6./(1.+d*.6),t*.25))*.5+snoise(vec3(q.x*3.,d*14./(1.+d*.6),t*.4))*.25;
          vec2 rq=vec2(q.x+rip*.12*(.3+d*.15),uHor+d*.9);
          vec3 refl=mix(uSkyLow,uSky,smoothstep(0.,6.5,d*.9))*.32;
          float fres=mix(.75,.25,smoothstep(0.,5.,d));
          col=mix(uSea,refl,fres);
          // glow reflection: a wobbly column under the glow
          float gc=exp(-abs(rq.x-uGlowX)*1.4)*exp(-d*.35)*uGlow*(.7+.3*rip);
          col+=uGlowC*gc*.8;
          // lamp reflection
          float lc=uLH*exp(-abs(rq.x-uLX)*7./s)*exp(-d*.45)*flare*(.6+.6*rip);
          col+=uLamp*lc*.55;
          // horizon shimmer line
          col+=uSkyLow*exp(-d*9.)*.25;
          // rain rings
          if(uRain>0.){
            vec2 cell=floor(vec2(q.x*2.2,d*5.));
            float rr=h1(cell); float ph=fract(t*.5+rr);
            vec2 cp=(vec2(q.x*2.2,d*5.)-cell-.5);
            float ring=exp(-pow((length(cp*vec2(1.,2.5))-ph*.45)*30.,2.))*(1.-ph)*step(.55,rr);
            col+=uSkyLow*ring*.35*uRain;
          }
        }
        // ---- rocky outcrop + tower silhouettes
        if(uLH>.5){
          float rock=uHor+(.42*s)*exp(-pow((q.x-uLX)/(1.1*s),2.))+.05*snoise(vec3(q.x*3.,1.,uSeed))*s;
          float inRock=step(q.y,rock)*step(uHor-.02,q.y)*step(abs(q.x-uLX),2.4*s);
          float tw=tower(q-vec2(uLX,0.),base,s);
          vec3 sil=uSea*1.4+uSkyLow*.06;
          // warm stripe + lantern light
          float y=(q.y-base)/(3.*s);
          float stripe=step(.5,fract(y*4.))*step(y,.86)*tw;
          vec3 towerC=sil+uSkyLow*.05*stripe;
          float lanternIn=step(abs(q.x-uLX),.1*s)*step(.89,y)*step(y,.99);
          towerC=mix(towerC,uLamp*(.9+.6*flare),lanternIn);
          float win=step(abs(q.x-uLX),.035*s)*step(abs(y-.45),.03)+step(abs(q.x-uLX),.035*s)*step(abs(y-.68),.03);
          towerC=mix(towerC,uLamp*.8,win*tw);
          col=mix(col,sil,inRock);
          col=mix(col,towerC,tw);
          col+=uLamp*lampGlow;
        }
        // ---- slow, fat rain (three layers, drifting)
        if(uRain>0.){
          float r=0.;
          for(int k=0;k<3;k++){
            float fk=float(k); float sc=1.6+fk*1.3; float sp=uRainSp*(.55+fk*.3);
            vec2 rp=vec2(q.x*sc+q.y*.06*sc,(q.y+t*sp*3.)*sc*.35);
            vec2 id=floor(rp); vec2 f=fract(rp)-.5;
            float rnd=h1(id+fk*11.);
            vec2 off=vec2(rnd-.5,fract(rnd*7.)-.5)*.5;
            vec2 dq=(f-off)*vec2(1.,1.2);
            float drop=exp(-dot(dq*vec2(20.,6.5),dq*vec2(20.,6.5)))*step(.45,rnd);
            r+=drop*(.6-fk*.15);
          }
          col+=mix(uSkyLow,vec3(1.),.5)*r*1.1*uRain;
        }
        // ---- haze veil + vignette
        float veil=uHaze*.35*exp(-abs(hy)*.35);
        col=mix(col,uSkyLow*.9,veil);
        vec2 vq=(vUv-.5)*vec2(16.,20.)/vec2(3.6,6.2);
        col*=1.-.35*smoothstep(.6,1.4,length(vq));
        gl_FragColor=vec4(col,1.);
      }`,
  }), [p.sky, p.skyLow, p.sea, p.haze, p.horizon, p.rain, p.rainSpeed, p.glow, p.glowColor, p.glowX,
    p.lighthouse, p.lightX, p.lightScale, p.lamp, p.beam, p.beamSpeed, p.seed]);
  mat.uniforms.uT.value = t;
  return <mesh material={mat} position={[0, 0, -4]}><planeGeometry args={[16, 20]} /></mesh>;
};
