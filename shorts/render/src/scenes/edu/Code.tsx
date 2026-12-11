import React from 'react';
import {MONO, Note, Theme, since, useClock} from './common';

/* Code in an editor panel. code: the source (\n between lines); lang: python | js | ts | java | cpp | c | go |
   rust | sql; title: the tab name ("solution.py"). Typing: type: {from, to} (absolute seconds) types it out
   with a cursor; or type: true (types over the first 60% of the shot); omit to show it all at once.
   highlight: [{at, lines: [3, 4], color?, note?}] (1-based lines; the latest one whose `at` has passed is lit,
   the rest dim). Long code scrolls to keep the lit lines in view. fontSize: auto (fits the longest line).
   walk: [{at, line, to?, note?, lines?}] explains the code LINE BY LINE (user rule 2026-12-11): the whole code is
   on the board from the start; at `at` the lines after the previous step up to `to ?? line` light up (the rest
   dim), with `note` under the code (lines: which to light instead). Lines are 1-based (a walk using line 0 is
   read as 0-based). write: true = the old style, writing each line as it is explained. */
export type CodeProps = {code: string; lang?: string; title?: string; type?: boolean | {from: number; to: number};
  highlight?: {at: number; lines: number[]; color?: string; note?: string}[]; fontSize?: number; t0?: number; th: Theme;
  walk?: {at: number; line: number; to?: number; note?: string; lines?: number[]; color?: string}[]; write?: boolean};

const KW: Record<string, string> = {
  python: 'def return if elif else for while in not and or is None True False class import from as with try except finally raise lambda yield pass break continue global nonlocal',
  js: 'function return if else for while const let var new class extends import from export default try catch finally throw typeof instanceof of in null undefined true false break continue switch case this async await',
  java: 'public private protected static final class interface extends implements return if else for while new int long double float boolean char void null true false break continue switch case this import package try catch finally throw throws',
  cpp: 'int long double float bool char void auto const return if else for while new delete class struct public private protected static nullptr true false break continue switch case this using namespace include template typename vector',
  go: 'func return if else for range var const type struct map chan go defer package import nil true false break continue switch case',
  rust: 'fn let mut return if else for while loop in match struct enum impl pub use mod Some None Ok Err true false break continue self Self',
  sql: 'SELECT FROM WHERE JOIN LEFT RIGHT INNER OUTER ON GROUP BY ORDER HAVING LIMIT AS AND OR NOT NULL IN DISTINCT COUNT SUM MAX MIN AVG CASE WHEN THEN ELSE END',
};
const kwSet = (lang?: string) => new Set((KW[lang === 'ts' ? 'js' : lang === 'c' ? 'cpp' : lang ?? 'python'] ?? KW.python).split(' '));

type Tok = {s: string; c: string};
const tokenize = (line: string, lang: string | undefined, th: Theme): Tok[] => {
  const kw = kwSet(lang);
  const C = {kw: '#c89bff', str: '#a5e27a', num: '#ffb86b', com: '#5f6a8a', fn: '#7cb8ff', op: '#7fe3f0', txt: th.text, ty: '#ffd479'};
  const out: Tok[] = [];
  const re = /(#.*$|\/\/.*$|--.*$)|("(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_]\w*)|(\s+)|(.)/g;
  let m: RegExpExecArray | null;
  const comment = lang === 'python' ? /^#/ : lang === 'sql' ? /^--/ : /^\/\//;
  while ((m = re.exec(line))) {
    const [all, com, str, num, id, ws] = m;
    if (com && comment.test(com)) { out.push({s: com, c: C.com}); continue; }
    if (com) { out.push({s: com[0], c: C.op}); re.lastIndex = m.index + 1; continue; }
    if (str) out.push({s: str, c: C.str});
    else if (num) out.push({s: num, c: C.num});
    else if (id) {
      const next = line.slice(m.index + id.length).trimStart()[0];
      out.push({s: id, c: kw.has(id) ? C.kw : next === '(' ? C.fn : /^[A-Z]/.test(id) ? C.ty : C.txt});
    } else if (ws) out.push({s: ws, c: C.txt});
    else out.push({s: all, c: C.op});
  }
  return out;
};

export const Code: React.FC<CodeProps> = (p) => {
  const {T, t, dur} = useClock(p.t0 ?? 0);
  const th = p.th;
  const lines = (p.code || '').replace(/\t/g, '    ').replace(/\s+$/, '').split('\n');
  const longest = Math.max(10, ...lines.map((l) => l.length));
  // keep lines <= ~34 characters; on the chalkboard short code gets big (up to 58 px) so it reads on a phone
  const fs = p.fontSize ?? Math.max(28, Math.min(th.chalk ? 58 : 46, Math.floor(900 / (longest * 0.6 + 3))));
  const lh = Math.round(fs * 1.45);
  // typing: how many characters are visible
  const total = lines.reduce((n, l) => n + l.length + 1, 0);
  let shown = total;
  if (p.type) {
    const [a, b] = p.type === true ? [(p.t0 ?? 0) + 0.2, (p.t0 ?? 0) + dur * 0.6] : [p.type.from, p.type.to];
    shown = Math.floor(total * Math.min(1, Math.max(0, (T - a) / Math.max(0.1, b - a))));
  }
  const walkHl: {at: number; lines: number[]; color?: string; note?: string}[] = [];
  if (p.walk && p.walk.length) {
    const cum = (n: number) => lines.slice(0, n).reduce((a, l) => a + l.length + 1, 0);
    const z = p.walk.some((w) => w.line === 0 || w.to === 0 || (w.lines || []).includes(0)) ? 1 : 0;   // 0-based walk
    const steps = p.walk.map((w) => ({...w, line: w.line + z, to: w.to === undefined ? undefined : w.to + z, lines: w.lines?.map((x) => x + z)}));
    shown = p.write ? 0 : total;
    let last = 0;
    for (const w of steps.sort((a, b) => a.at - b.at)) {
      const end = Math.max(last, Math.min(lines.length, w.to ?? w.line));
      const a0 = cum(last), a1 = cum(end), d = Math.max(0.35, (a1 - a0) / 32);
      walkHl.push({at: w.at, lines: w.lines ?? Array.from({length: Math.max(1, end - last)}, (_, k) => last + 1 + k), color: w.color, note: w.note});
      if (p.write && w.at <= T) shown = a0 + Math.floor((a1 - a0) * Math.min(1, (T - w.at) / d));
      last = end;
    }
  }
  const hl = [...walkHl, ...(p.highlight || [])].sort((a, b) => a.at - b.at).filter((h) => h.at <= T).pop();
  const lit = new Set(hl?.lines ?? []);
  const hk = hl ? since(T, hl.at, 0.3) : 0;
  // scroll: keep the lit lines (or the typing line) within the visible window
  const maxVisible = Math.floor(760 / lh);
  let cursorLine = 0, left = shown;
  for (let i = 0; i < lines.length; i++) { if (left <= lines[i].length) { cursorLine = i; break; } left -= lines[i].length + 1; cursorLine = i; }
  const typing = !!(p.type || (p.walk && p.walk.length && p.write));
  const focus = hl ? Math.max(...hl.lines) - 1 : typing ? cursorLine : 0;
  const scroll = lines.length > maxVisible ? Math.max(0, Math.min(lines.length - maxVisible, focus - Math.floor(maxVisible * 0.6))) : 0;
  let budget = shown;
  const blink = Math.floor(t * 2) % 2 === 0;
  return (
    <>
    <div style={{width: 960, background: th.chalk ? 'transparent' : th.panel, border: `${th.chalk ? 3 : 2}px solid ${th.line}`, borderRadius: 26, overflow: 'hidden',
      boxShadow: th.chalk ? 'none' : `0 30px 80px rgba(0,0,0,.45), 0 0 60px ${th.accent}18`}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 12, padding: '18px 26px', borderBottom: `2px solid ${th.line}`}}>
        {(th.chalk ? [] : ['#ff6b81', '#ffc861', '#5ee08a']).map((c) => <div key={c} style={{width: 18, height: 18, borderRadius: 9, background: c, opacity: 0.85}} />)}
        <div style={{marginLeft: th.chalk ? 0 : 16, fontFamily: th.chalk ? th.font : MONO, fontSize: th.chalk ? 36 : 28, color: th.dim}}>{p.title ?? `solution.${({python: 'py', js: 'js', ts: 'ts', java: 'java', cpp: 'cpp', c: 'c', go: 'go', rust: 'rs', sql: 'sql'} as any)[p.lang ?? 'python'] ?? 'txt'}`}</div>
      </div>
      <div style={{position: 'relative', height: Math.min(lines.length, maxVisible) * lh + 44 + (lines.length < maxVisible ? Math.round(lh * 0.8) : 0), overflow: 'hidden', padding: '22px 0'}}>   {/* room after the last line */}
        <div style={{transform: `translateY(${-scroll * lh}px)`, transition: 'none'}}>
          {lines.map((line, i) => {
            const vis = Math.max(0, Math.min(line.length, budget)); budget -= line.length + 1;
            const on = lit.has(i + 1), dim = hl && !on;
            const toks = tokenize(line.slice(0, vis), p.lang, th);
            const typingHere = typing && shown < total && i === cursorLine;
            return (
              <div key={i} style={{display: 'flex', height: lh, alignItems: 'center', fontFamily: MONO, fontSize: fs, whiteSpace: 'pre', position: 'relative',
                opacity: dim ? 1 - 0.55 * hk : 1}}>
                {on ? <div style={{position: 'absolute', inset: '0 0 0 0', background: `${hl?.color ?? th.accent}22`, borderLeft: `6px solid ${hl?.color ?? th.accent}`, opacity: hk}} /> : null}
                <span style={{width: fs * 2.2, textAlign: 'right', paddingRight: fs * 0.7, color: on ? th.text : th.dim, opacity: 0.6, position: 'relative'}}>{i + 1}</span>
                <span style={{position: 'relative'}}>{toks.map((tk, k) => <span key={k} style={{color: tk.c}}>{tk.s}</span>)}
                  {typingHere && blink ? <span style={{display: 'inline-block', width: fs * 0.55, height: fs * 1.1, background: th.accent, verticalAlign: 'middle', marginLeft: 2}} /> : null}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
    {hl?.note || [...walkHl, ...(p.highlight || [])].some((h) => h.note) ? <Note text={hl?.note} at={hl?.at} T={T} th={th} /> : null}   {/* space kept for notes: the code never jumps */}
    </>
  );
};
