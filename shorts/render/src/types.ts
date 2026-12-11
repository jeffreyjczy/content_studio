export type Word = {w: string; s: number; e: number; br?: boolean; para?: boolean};   // br: a space/phrase break follows (Thai, which has no spaces between words)
export type CameraMove = {move?: 'push' | 'pull' | 'drift' | 'orbit' | 'rise' | 'flyby' | 'dive' | 'reveal' | 'spiral' | 'static'; amount?: number; float?: number};
/* How a shot comes in: zoom (default: a push-in dissolve), fade, flash (white flash), whip (fast
   sideways slide with blur), warp (rushes in from far), cut (no transition). */
export type Transition = 'zoom' | 'fade' | 'flash' | 'whip' | 'warp' | 'cut' | 'wipe';   // wipe: written on left to right (chalkboard)
export type Shot = {
  start: number;            // seconds
  end: number;              // seconds
  scene: string;            // a key of SCENES (scenes/index.tsx)
  props?: Record<string, any>;
  camera?: CameraMove;
  text?: string;            // optional big on-screen text (hook, number, punchline)
  textAt?: 'top' | 'center';
  transition?: Transition;  // how this shot comes in (default zoom)
};
export type ThumbSpec = {scene: string; props?: Record<string, any>; at?: number; text: string; sub?: string; camera?: CameraMove;
  question?: string;   // chalk covers: the problem as a question (line breaks with \n), written big on the board
  example?: string};   // chalk covers: one line of the video's data under the question, e.g. "5 2 6 1 4 8"
export type ShortProps = {
  shots: Shot[];
  words: Word[];
  duration: number;         // seconds (voice length + tail)
  voice: string | null;     // file in the staged public dir
  title: string;
  channel: string;
  kind: string;
  series?: {name: string; episode: number} | null;
  accent: string;
  captions: boolean;
  thumbnail?: ThumbSpec;
  theme?: {accent?: string; style?: string};  // channel colour for diagrams; style 'chalk' = classroom chalkboard
  teacher?: {skin?: string; hair?: string; top?: string; shirt?: string; glasses?: boolean} | null;  // the on-screen teacher (channel.json teacher)
};
export const FPS = 30;
export const W = 1080;
export const H = 1920;
