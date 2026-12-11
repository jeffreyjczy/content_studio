import React from 'react';
import {AbsoluteFill} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as THREE from 'three';
import {HeartStars} from './Avatar';
import {Galaxy} from './scenes/Galaxy';
import {Nebula} from './scenes/Nebula';
import {Stars} from './scenes/Stars';
import {Glow} from './scenes/common';

/* YouTube channel banner, 2560x1440. Only the middle 1546x423 shows on every device (TV shows all of it,
   desktop ~2560x423, phones ~1546x423), so the heart and the name live in that strip; space fills the rest. */
export const BW = 2560, BH = 1440;
const SAFE = {w: 1546, h: 423};

export const Banner: React.FC<{guides?: boolean}> = ({guides}) => (
  <AbsoluteFill style={{background: 'radial-gradient(ellipse 70% 55% at 50% 50%, #1b1042 0%, #090620 55%, #020108 100%)'}}>
    <ThreeCanvas width={BW} height={BH} camera={{fov: 50, position: [0, 0, 8], near: 0.1, far: 200}} gl={{antialias: true, preserveDrawingBuffer: true}}>
      <Stars seed="banner" count={6000} warp={0} />
      <group position={[0, 0, -1]} scale={[2.2, 1.3, 1]}><Nebula colors={['#24105e', '#ff4fa3', '#4cc3ff']} density={0.8} seed={11} scale={0.8} /></group>
      {/* the heart sits where the 420 px spacer is in the layout below (heart centre x = 1280 - 566 px, 206 px per unit at z 0.5) */}
      <Glow size={4.2} c={new THREE.Color('#ff5fa8')} strength={0.6} position={[-2.75, 0, 0.3]} />
      <Glow size={2} c={new THREE.Color('#ffe0b0')} strength={0.7} position={[-2.75, 0.05, 0.4]} />
      <group position={[-2.75, -0.02, 0.5]}><HeartStars size={0.8} point={0.019} /></group>
      <group scale={[2.6, 1, 1]}><Galaxy tilt={0.12} size={5} arms={4} core="#ffd9a8" arm="#8f7dff" seed="banner-galaxy" count={70000} /></group>
    </ThreeCanvas>
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: SAFE.w, height: SAFE.h, display: 'flex', alignItems: 'center', justifyContent: 'flex-start', gap: 40, paddingLeft: 40}}>
        <div style={{width: 380, height: 380, flex: 'none'}} />
        <div style={{display: 'flex', flexDirection: 'column', color: '#fff', fontFamily: '"Segoe UI Variable Display", "Segoe UI", sans-serif'}}>
          <div style={{fontWeight: 700, fontSize: 132, lineHeight: '132px', letterSpacing: '0.2em', textShadow: '0 0 40px rgba(255,95,168,.45), 0 4px 18px rgba(0,0,0,.8)'}}>UNIVERSE</div>
          <div style={{fontWeight: 700, fontSize: 132, lineHeight: '140px', letterSpacing: '0.2em', color: '#ffc6e4', textShadow: '0 0 40px rgba(255,95,168,.6), 0 4px 18px rgba(0,0,0,.8)'}}>HEART</div>
          <div style={{marginTop: 18, fontWeight: 600, fontSize: 34, letterSpacing: '0.14em', whiteSpace: 'nowrap', color: 'rgba(225,215,255,.88)', textShadow: '0 2px 10px rgba(0,0,0,.9)'}}>
            SPACE FACTS &amp; STORIES <span style={{color: '#ff8fc8', margin: '0 14px'}}>•</span> ONE HEARTBEAT AT A TIME</div>
        </div>
      </div>
    </AbsoluteFill>
    {guides ? <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center'}}>
      <div style={{width: SAFE.w, height: SAFE.h, outline: '4px dashed #00ff88'}} />
      <div style={{position: 'absolute', width: BW, height: SAFE.h, outline: '4px dashed #ffcc00'}} /></AbsoluteFill> : null}
  </AbsoluteFill>
);
