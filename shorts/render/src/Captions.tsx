import React, {useMemo} from 'react';
import {AbsoluteFill, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

/* Caption font (channel.json "caption_font"): bundled OFL fonts in render/fonts, made for Thai and Latin alike.
   Without one: Arial Black (Latin) with the system's Leelawadee UI for Thai. */
const CAPTION_FONTS: Record<string, string> = {Kanit: 'Kanit-Bold.ttf', Prompt: 'Prompt-Bold.ttf', Mitr: 'Mitr-Bold.ttf'};
const loaded: Record<string, Promise<void>> = {};
const useCaptionFont = (name?: string) => {
  const file = name ? CAPTION_FONTS[name] : undefined;
  const [h] = React.useState(() => (file ? delayRender(`caption font ${name}`) : null));
  React.useEffect(() => {
    if (!file || h === null) return;
    (loaded[name!] ??= new FontFace(name!, `url(${staticFile('fonts/' + file)})`, {weight: '700'}).load()
      .then((ff) => { (document as any).fonts.add(ff); })).then(() => continueRender(h), () => continueRender(h));
  }, [file, h, name]);
  return file ? `"${name}", "Leelawadee UI", sans-serif` : '"Arial Black", "Segoe UI Black", Impact, "Leelawadee UI", sans-serif';
};
import {Word} from './types';

/* Word-synced captions, burned in (rules from the fahniazz "captions" skill: white uppercase
   heavy type, black outline and hard shadow, inside the Shorts safe zone). Up to 3 words per
   line, the spoken word lit in the accent colour. Gemini tags like <short pause> never show. */
type Group = {words: Word[]; s: number; e: number};
// a caption never ends on one of these (captions skill rule); it waits for the next word
const GLUE = new Set(['a', 'an', 'the', 'of', 'to', 'in', 'on', 'at', 'for', 'with', 'from', 'by', 'and', 'or', 'but', 'its', 'his', 'her', 'their', 'our', 'your', 'my', 'is', 'was', 'than', 'into', 'as']);
const bare = (w: string) => w.toLowerCase().replace(/[^a-z0-9']/g, '');
// nor on a number or a word that leads into one ("minus 179 | degrees" would read wrong)
const LEADS = new Set(['minus', 'about', 'nearly', 'almost', 'over', 'under', 'just']);
const holds = (w: string) => GLUE.has(bare(w)) || LEADS.has(bare(w)) || /^[-\u2212\u2013]?\d[\d.,]*$/.test(w);

/* A long hyphenated token ("minus-179-degrees.") is shown as its parts, with the time shared out by length,
   so it fits on a line and can be grouped like normal words. */
const splitLong = (words: Word[]): Word[] => words.flatMap((w) => {
  if (w.w.length <= 12 || !/\w-\w/.test(w.w)) return [w];
  const parts = w.w.split(/-(?=\w)/);
  const total = parts.reduce((a, x) => a + x.length, 0), d = w.e - w.s;
  let at = w.s;
  return parts.map((x) => { const s = at; at += d * x.length / total; return {w: x, s, e: at}; });
});
/* long: the teacher layout, a 3-4 line block beside the teacher that changes per sentence or phrase */
/* Teacher layout: one caption = one section of speech. Sections end at a paragraph end or <pause> (para), a
   sentence end, or a pause in the voice; a section longer than the limit is cut into even parts at phrase breaks. */
const groupLong = (words: Word[]): Group[] => {
  const len = (ws: Word[]) => ws.reduce((a, x) => a + x.w.length, 0);
  const sections: Word[][] = [];
  let cur: Word[] = [];
  words.forEach((w, i) => {
    cur.push(w);
    const nx = words[i + 1];
    if (!nx || w.para || /[.!?]$/.test(w.w) || nx.s - w.e > 0.45) { sections.push(cur); cur = []; }
  });
  const out: Group[] = [];
  for (const sec of sections) {
    const thai = sec.some((w) => THAI.test(w.w)), LIMIT = thai ? 46 : 72, total = len(sec);
    const n = Math.max(1, Math.ceil(total / LIMIT)), target = total / n;
    let part: Word[] = [], acc = 0;
    sec.forEach((w, i) => {
      part.push(w); acc += w.w.length;
      const canCut = !thai || w.br || /[,;:]$/.test(w.w);
      const left = sec.length - i - 1;
      if (left > 0 && acc >= target * 0.92 && canCut && !(!thai && holds(w.w))) { out.push({words: part, s: part[0].s, e: w.e}); part = []; acc = 0; }
      else if (left > 0 && acc > LIMIT * 1.15) {   // too long with no break yet: cut at the last space before this point
        let k = part.length - 2;
        while (k >= 0 && thai && !part[k].br) k--;
        const keep = k >= 0 ? part.slice(0, k + 1) : part, rest = k >= 0 ? part.slice(k + 1) : [];
        out.push({words: keep, s: keep[0].s, e: keep[keep.length - 1].e});
        part = rest; acc = rest.reduce((a, x) => a + x.w.length, 0);
      }
    });
    if (part.length) out.push({words: part, s: part[0].s, e: part[part.length - 1].e});
  }
  for (let i = 0; i < out.length; i++) out[i].e = out[i + 1] ? Math.min(out[i + 1].s, out[i].e + 0.25 + Math.max(0, Math.min(0.6, out[i + 1].s - out[i].e - 0.25))) : out[i].e + 0.25;
  return out;
};
export const groupWords = (words: Word[], long = false): Group[] => {
  if (long) return groupLong(words);
  const out: Group[] = [];
  let cur: Word[] = [];
  const flush = () => { if (cur.length) out.push({words: cur, s: cur[0].s, e: cur[cur.length - 1].e}); cur = []; };
  words.forEach((w) => {
    const prev = cur[cur.length - 1];
    const chars = cur.reduce((a, x) => a + x.w.length + 1, 0) + w.w.length;
    const thai = THAI.test(w.w);   // Thai: no spaces; words.py marks phrase breaks with br
    const hard = long
      ? prev && ((/[.!?]$/.test(prev.w) && chars - w.w.length > 22) || w.s - prev.e > 0.5 || (!!prev.br && chars - w.w.length > 30))
      : prev && (/[.!?;:,\u2014\u2013]$/.test(prev.w) || w.s - prev.e > 0.3 || (thai && !!prev.br && chars - w.w.length > 6));   // sentence, comma or a pause in the voice
    const full = long
      ? prev && (thai ? cur.length >= 24 || chars > 60 : cur.length >= 15 || chars > 75)
      : prev && (thai ? cur.length >= 5 || chars > 13 : (cur.length >= 3 || chars > 16) && !(holds(prev.w) && cur.length < 4));
    if (hard || full) flush();
    cur.push(w);
  });
  flush();
  // hold each caption until the next one, but leave 0.25 s after the last word when the voice pauses
  for (let i = 0; i < out.length; i++) out[i].e = out[i + 1] ? Math.min(out[i + 1].s, out[i].e + 0.25 + Math.max(0, Math.min(0.6, out[i + 1].s - out[i].e - 0.25))) : out[i].e + 0.25;
  return out;
};

/* Shorts safe zone (captions skill): action buttons = right 16 % of the width, title/music = bottom 25 %,
   top bar = top 8 %. Captions are centred on the frame (x 16-84 %, so clear of the buttons on both sides
   alike) at ~67 % of the height. A caption whose longest word would not fit is shrunk to fit. */
const THAI = /[\u0E00-\u0E7F]/;
const BOX = 740, SIZE = 84, MIN = 54, CHAR = 0.78;   // CHAR: Arial Black uppercase width per em (with the outline)
const fitSize = (ws: Word[]) => {
  const longest = Math.max(...ws.map((w) => w.w.length));
  return Math.max(MIN, Math.min(SIZE, Math.floor(BOX / (longest * CHAR))));
};
export const Captions: React.FC<{words: Word[]; accent: string; box?: (t: number) => {left: number; width: number}; font?: string}> = ({words, accent, box, font}) => {
  const family = useCaptionFont(font);
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const groups = useMemo(() => groupWords(splitLong(words.filter((w) => !/^<.*>$/.test(w.w))), !!box), [words, !!box]);
  const g = groups.find((x) => t >= x.s - 0.04 && t < x.e);
  if (!g) return null;
  // the box is fixed for the whole caption (the widest space free of the teacher over its time), so lines never re-wrap
  const bx = box ? (() => {
    const ts = [g.s, (g.s + g.e) / 2, g.e - 0.01, Math.min(g.e, g.s + 0.5)].map((x) => box(x));
    const left = Math.max(...ts.map((b) => b.left)), right = Math.min(...ts.map((b) => b.left + b.width));
    return {left, width: right - left};
  })() : {left: (1080 - BOX) / 2, width: BOX};
  const thai = g.words.some((w) => THAI.test(w.w));
  const size = box ? (thai ? 54 : 48) : Math.min(fitSize(g.words), Math.floor(bx.width / (Math.max(...g.words.map((w) => w.w.length)) * (thai ? 0.62 : CHAR))));
  const pop = box ? interpolate(t - g.s, [-0.04, 0.08], [0.96, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : interpolate(t - g.s, [-0.04, 0.06, 0.13], [0.85, 1.06, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{justifyContent: 'flex-start', alignItems: 'center'}}>
      <div style={{position: 'absolute', top: box ? 1400 : 1230, left: bx.left, width: bx.width, display: 'flex', justifyContent: 'center', alignContent: 'flex-start', flexWrap: 'wrap', gap: `0 ${thai ? 0 : Math.round(size * 0.3)}px`, textAlign: 'center',
        transform: `scale(${pop})`, transformOrigin: '50% 50%'}}>
        {(() => {
          const word = (w: Word, i: number, sp: boolean) => {
            const on = t >= w.s - 0.03 && t < (g.words[i + 1] ? g.words[i + 1].s : g.e);
            return <span key={i} style={{fontFamily: family, fontWeight: font ? 700 : 900, fontSize: size, lineHeight: `${Math.round(size * (thai ? 1.5 : 1.24))}px`, whiteSpace: 'nowrap', marginLeft: sp ? Math.round(size * 0.28) : 0,
              textTransform: font || /^O\(|^[a-z][²³]?[.,!?]*$/.test(w.w) ? 'none' : 'uppercase', color: on && !box ? accent : '#ffffff', WebkitTextStroke: `${Math.round(size / 6)}px #000`, paintOrder: 'stroke fill',
              textShadow: `0 ${Math.max(5, Math.round(size / 9))}px 0 rgba(0,0,0,.85)`, letterSpacing: '0.01em'}}>{thai ? w.w.replace(/[“”"]/g, '').replace(/[.,;:!]+$/u, '') : w.w.replace(/[“”"]/g, '')}</span>;   // Thai uses no full stops
          };
          if (!thai) return g.words.map((w, i) => word(w, i, false));
          // Thai: lines wrap only where the script has a space (a phrase), never inside one; English words stand alone
          const phrases: number[][] = [];
          const maxChars = Math.floor(bx.width / (size * 0.55));
          const plen = (ph: number[]) => ph.reduce((a, i) => a + g.words[i].w.length + (THAI.test(g.words[i].w) ? 0 : 1), 0);
          g.words.forEach((w, i) => {
            const pw = g.words[i - 1];
            const num = (x: Word) => /^[\d,.]+[.,!?]*$/.test(x.w);
            // a phrase: Thai words with no space between, a number with the Thai word it counts ("1 ครั้ง"), a list of numbers
            const join = pw && ((THAI.test(w.w) && THAI.test(pw.w) && !pw.br) || (num(pw) && THAI.test(w.w) && !pw.br)
              || (num(w) && THAI.test(pw.w) && !pw.br) || (num(pw) && num(w)));
            const last = phrases[phrases.length - 1];
            if (join && plen(last) + w.w.length <= maxChars) last.push(i);
            else if (join && last.length > 1 && num(g.words[last[last.length - 1]]) && THAI.test(w.w)) phrases.push([last.pop() as number, i]);   // "1 ครั้ง" moves down together
            else phrases.push([i]);
          });
          return phrases.map((ph, k) => {
            const chars = ph.reduce((a, i) => a + g.words[i].w.length, 0);
            if (chars > maxChars) return ph.map((i, n) => word(g.words[i], i, k > 0 && n === 0));   // too long for a line: may wrap inside
            return <span key={`p${k}`} style={{whiteSpace: 'nowrap', display: 'inline-flex', marginLeft: k > 0 ? Math.round(size * 0.28) : 0}}>
              {ph.map((i, n) => word(g.words[i], i, n > 0 && !(THAI.test(g.words[i].w) && THAI.test(g.words[i - 1].w))))}</span>;
          });
        })()}
      </div>
    </AbsoluteFill>
  );
};
