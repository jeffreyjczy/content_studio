import React, {useEffect, useMemo, useState} from 'react';
import * as THREE from 'three';
import {useThree} from '@react-three/fiber';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {DRACOLoader} from 'three/examples/jsm/loaders/DRACOLoader.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import {continueRender, delayRender, staticFile} from 'remotion';
import {Glow, useTime} from './common';

/* A 3D model from the library (library/models/catalog.json): an astronaut, a spacecraft, a rover...
   model: catalogue id (render.mjs swaps it for the staged file). size: the model's longest side in
   scene units (2.5). anim: part of an animation name to play (e.g. "Idle", "Wave"), looping; animSpeed.
   fly: hold | past | toward | away | custom (from -> to), like Ship. rotation [x,y,z] (radians), spin
   (turns around y, rad/s), tumble (slow drift on all axes: floating in zero g), bob (0-1).
   glows: [{at:[x,y,z], color, size}] lights stuck to the model (engines, helmet lamp), in model units
   after scaling. tint: multiplies every colour (e.g. "#ffd9a0" for warm light). */
export type ModelProps = {model: string; size?: number; anim?: string; animSpeed?: number; fly?: 'hold' | 'past' | 'toward' | 'away' | 'custom';
  from?: [number, number, number]; to?: [number, number, number]; position?: [number, number, number]; rotation?: [number, number, number];
  spin?: number; tumble?: number; bob?: number; glows?: {at: [number, number, number]; color?: string; size?: number}[]; tint?: string;
  envLight?: number};

const cache = new Map<string, Promise<any>>();
const load = (url: string) => {
  if (!cache.has(url)) {
    const draco = new DRACOLoader(); draco.setDecoderPath(staticFile('draco/'));
    const loader = new GLTFLoader(); loader.setDRACOLoader(draco);
    cache.set(url, loader.loadAsync(url));
  }
  return cache.get(url)!;
};

/* Image-based light so metal and painted parts look right (once per canvas). */
const useEnvironment = (k: number) => {
  const {gl, scene} = useThree();
  useEffect(() => {
    if (scene.environment) return;
    const pm = new THREE.PMREMGenerator(gl);
    scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
    (scene as any).environmentIntensity = k;
  }, [gl, scene]);
};

export const Model: React.FC<ModelProps> = (p) => {
  const {t, p: k} = useTime();
  const [gltf, setGltf] = useState<any>(null);
  const [handle] = useState(() => delayRender(`model ${p.model}`, {timeoutInMilliseconds: 90000}));
  useEnvironment(p.envLight ?? 0.55);
  useEffect(() => {
    load(staticFile(p.model)).then((g) => setGltf(g))
      .catch((e) => { console.error('model failed', p.model, e); continueRender(handle); });
  }, [p.model]);
  // while rendering, the canvas only redraws when the frame changes: draw once with the model in place,
  // then let Remotion take the picture
  const {advance} = useThree();
  // a fresh copy per shot (skinned models need SkeletonUtils), centred and scaled to `size`
  const inst = useMemo(() => {
    if (!gltf) return null;
    const root = SkeletonUtils.clone(gltf.scene) as THREE.Object3D;
    root.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(root), c = box.getCenter(new THREE.Vector3()), sz = box.getSize(new THREE.Vector3());
    const scale = (p.size ?? 2.5) / Math.max(sz.x, sz.y, sz.z, 1e-6);
    const tint = p.tint ? new THREE.Color(p.tint) : null;
    root.traverse((o: any) => {
      if (o.isMesh) {
        o.frustumCulled = false;
        if (tint && o.material) { o.material = o.material.clone(); if (o.material.color) o.material.color.multiply(tint); }
      }
    });
    const mixer = new THREE.AnimationMixer(root);
    const clips: THREE.AnimationClip[] = gltf.animations || [];
    const want = p.anim ? clips.find((a) => a.name.toLowerCase().includes(p.anim!.toLowerCase())) : null;
    // animated rigs (astronauts, mechs) play their chosen clip; Blender exports of spacecraft play nothing unless asked
    const clip = want ?? null;
    if (clip) mixer.clipAction(clip).play();
    return {root, mixer, clip, scale, offset: c.multiplyScalar(-1)};
  }, [gltf, p.size, p.anim, p.tint]);
  useEffect(() => {
    if (!inst) return;
    requestAnimationFrame(() => { advance(performance.now()); continueRender(handle); });
  }, [inst]);
  if (!inst) return null;
  if (inst.clip) inst.mixer.setTime(((t * (p.animSpeed ?? 1)) % inst.clip.duration + inst.clip.duration) % inst.clip.duration);
  // where it is
  const e = 0.2 * k + 0.8 * (k * k * (3 - 2 * k));
  const fly = p.fly ?? 'hold';
  const def: Record<string, [[number, number, number], [number, number, number]]> = {
    past: [[-6, -0.4, 0], [6, 0.4, 0]], toward: [[1, 0.4, -20], [0, -0.2, 2]], away: [[0, -0.3, 2.5], [0.5, 0.3, -24]],
    hold: [[0, 0, 0], [0, 0, 0]], custom: [p.from ?? [0, 0, 0], p.to ?? [0, 0, 0]]};
  const [a, b] = def[fly] ?? def.hold;
  const base = p.position ?? [0, 0, 0];
  const bob = (p.bob ?? 0.5) * 0.12;
  const pos: [number, number, number] = [base[0] + a[0] + (b[0] - a[0]) * e, base[1] + a[1] + (b[1] - a[1]) * e + Math.sin(t * 0.8) * bob, base[2] + a[2] + (b[2] - a[2]) * e];
  const r0 = p.rotation ?? [0, 0, 0], tu = p.tumble ?? 0;
  const rot: [number, number, number] = [r0[0] + Math.sin(t * 0.37) * 0.25 * tu + t * 0.05 * tu, r0[1] + (p.spin ?? 0) * t + Math.sin(t * 0.29) * 0.3 * tu, r0[2] + Math.sin(t * 0.43 + 1) * 0.2 * tu + t * 0.03 * tu];
  return (
    <group position={pos} rotation={rot}>
      <group scale={inst.scale}><primitive object={inst.root} position={inst.offset} /></group>
      {(p.glows || []).map((g, i) => <group key={i} position={g.at}><Glow size={g.size ?? 0.8} c={new THREE.Color(g.color ?? '#ffd59a')} strength={0.9 * (0.85 + 0.15 * Math.sin(t * 6 + i))} /></group>)}
    </group>
  );
};
