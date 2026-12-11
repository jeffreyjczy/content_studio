"""Word timings for captions: voice.wav + the script -> words.json.

    python pipeline/words.py <voice.wav> <script.md> <words.json> [--model small] [--lang en|th]

--lang defaults to the channel's language in brief.json next to the script (else English).
Thai has no spaces between words: the script and what was heard are matched character by character, and the
script is cut into real Thai words (ICU dictionary, through Node's Intl.Segmenter), each timed from its letters; "br": true marks a piece followed by a space in the script (a phrase break, where captions may break); "para": true marks the end of a paragraph or a <pause> tag (captions always break).

faster-whisper hears the words and when they are said; the words shown are the SCRIPT's own
(right spelling, names, numbers), matched to what was heard. Script words that weren't heard
get times spread between their neighbours. Output:
  {"duration": 58.3, "words": [{"w": "Somewhere", "s": 0.12, "e": 0.55}, ...]}
"""
import argparse
import difflib
import json
import re
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tts_gemini import spoken_text  # noqa: E402

TAG = re.compile(r"<[^>]+>")


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def script_words(path):
    text = TAG.sub(" ", spoken_text(path))
    return [w for w in text.split() if norm(w)]


def pcm16k(wav):
    """16 kHz mono float32 via ffmpeg (faster-whisper's own decoder breaks on some PyAV versions)."""
    import subprocess

    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import ss_paths as paths
    r = subprocess.run([paths.FFMPEG, "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                       capture_output=True, creationflags=paths.NO_WINDOW)
    if r.returncode != 0:
        sys.exit(f"ffmpeg couldn't read {wav}: {r.stderr.decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0


def heard(wav, model, lang="en"):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(pcm16k(wav), language=lang, word_timestamps=True, vad_filter=False, beam_size=5)
    out = []
    for s in segs:
        for w in s.words or []:
            out.append({"w": w.word.strip(), "s": float(w.start), "e": float(w.end)})
    return out


def align(script, hw):
    a = [norm(w) for w in script]
    b = [norm(w["w"]) for w in hw]
    times = [None] * len(script)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                times[i1 + k] = (hw[j1 + k]["s"], hw[j1 + k]["e"])
        elif tag == "replace" and j2 > j1:   # different word counts: spread the heard span
            s, e = hw[j1]["s"], hw[j2 - 1]["e"]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    # fill gaps by spreading between known neighbours
    i = 0
    while i < len(times):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(times) and times[j] is None:
            j += 1
        s = times[i - 1][1] if i > 0 else 0.0
        e = times[j][0] if j < len(times) else (s + 0.35 * (j - i))
        n = j - i
        for k in range(n):
            times[i + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
        i = j
    return [{"w": w, "s": round(t[0], 3), "e": round(max(t[1], t[0] + 0.05), 3)} for w, t in zip(script, times)]


# ---------------------------------------------------------------- Thai
THAI = re.compile(r"[\u0e00-\u0e7f]")


def tnorm(ch):
    ch = ch.lower()
    return ch if (THAI.match(ch) or ch.isalnum()) else ""


def spoken_paras(path):
    """The spoken text like spoken_text(), but each script paragraph (line) on its own line, so captions can break there."""
    import tts_gemini
    raw = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix.lower() != ".md":
        return raw.strip()
    m = re.search(r"^##\s*Voice-?over\s*$(.*?)(?=^##\s|\Z)", raw, re.S | re.M | re.I)
    body = m.group(1) if m else raw
    paras = [tts_gemini.spoken_text_of(p) for p in re.split(r"\n\s*\n", body)]
    return "\n".join(p for p in paras if p)


def align_thai(text, hw):
    """text: the spoken script; hw: heard tokens. Returns (words, script_chars, matched_chars)."""
    text = TAG.sub("\n", text)                                     # a <pause> tag breaks captions like a paragraph
    text = re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]+", " ", text)).strip()   # keep paragraph breaks
    idx = [i for i, ch in enumerate(text) if tnorm(ch)]            # script chars that count
    a = "".join(tnorm(text[i]) for i in idx)
    b, owner = "", []
    for k, w in enumerate(hw):
        for ch in w["w"]:
            if tnorm(ch):
                b += tnorm(ch)
                owner.append(k)
    tok = [None] * len(a)
    matched = 0
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for q in range(blk.size):
            tok[blk.a + q] = owner[blk.b + q]
        matched += blk.size
    # times per script char: from its heard token; unmatched chars are spread between neighbours
    tt = [None] * len(a)
    for i, k in enumerate(tok):
        if k is not None:
            n_in = sum(1 for x in tok if x == k) or 1
            pos = sum(1 for x in tok[:i] if x == k)
            s0, e0 = hw[k]["s"], hw[k]["e"]
            tt[i] = (s0 + (e0 - s0) * pos / n_in, s0 + (e0 - s0) * (pos + 1) / n_in)
    i = 0
    while i < len(tt):
        if tt[i] is not None:
            i += 1
            continue
        j = i
        while j < len(tt) and tt[j] is None:
            j += 1
        s0 = tt[i - 1][1] if i > 0 else (hw[0]["s"] if hw else 0.0)
        e0 = tt[j][0] if j < len(tt) else s0 + 0.12 * (j - i)
        for q in range(j - i):
            tt[i + q] = (s0 + (e0 - s0) * q / (j - i), s0 + (e0 - s0) * (q + 1) / (j - i))
        i = j
    # caption pieces = real Thai words (ICU dictionary via Node's Intl.Segmenter); each gets the time of its letters
    pos = {o: n for n, o in enumerate(idx)}
    words = []
    for o0, o1 in thai_words(text):
        ns = [pos[o] for o in range(o0, o1) if o in pos]
        w = text[o0:o1]
        gap = re.match(r"(?:\s|<[^>]*>)*", text[o1:]).group(0)
        if not ns:                         # punctuation only: stick it to the previous word (and take over its break marks)
            if words:
                words[-1]["w"] += w
                words[-1].pop("br", None); words[-1].pop("para", None)
                if o1 >= len(text) or gap:
                    words[-1]["br"] = True
                if o1 >= len(text) or "\n" in gap or "<" in gap:
                    words[-1]["para"] = True
            continue
        s0, e0 = tt[ns[0]][0], tt[ns[-1]][1]
        br = o1 >= len(text) or text[o1:o1 + 1].isspace() or text[o1:o1 + 1] == "<"
        para = o1 >= len(text) or "\n" in gap or "<" in gap       # end of a paragraph or a <pause> tag: captions always break here
        words.append({"w": w, "s": round(s0, 3), "e": round(max(e0, s0 + 0.05), 3), **({"br": True} if br else {}), **({"para": True} if para else {})})
    return words, len(a), matched


def thai_words(text):
    """[(start, end)] of each word (not spaces) in text, using ICU's Thai dictionary through Node."""
    import subprocess
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import ss_paths as paths
    js = ("let d='';process.stdin.setEncoding('utf8');process.stdin.on('data',c=>d+=c).on('end',()=>{const s=new Intl.Segmenter('th',"
          "{granularity:'word'});process.stdout.write(JSON.stringify([...s.segment(d)].filter(x=>x.segment.trim()).map(x=>[x.index,x.index+x.segment.length])))})")
    r = subprocess.run([paths.node(), "-e", js], input=text.encode("utf-8"), capture_output=True, creationflags=paths.NO_WINDOW)
    if r.returncode != 0:
        sys.exit("Thai word splitting (node) failed: " + r.stderr.decode("utf-8", "replace")[-300:])
    # Node counts UTF-16 units; Thai and ASCII are one unit each, but convert properly in case of emoji
    u16 = []
    for i, ch in enumerate(text):
        u16 += [i] * (2 if ord(ch) > 0xFFFF else 1)
    u16.append(len(text))
    return [(u16[a], u16[b]) for a, b in json.loads(r.stdout.decode("utf-8"))]


def lang_of(script):
    b = Path(script).resolve().parent / "brief.json"
    try:
        return (json.loads(b.read_text(encoding="utf-8")).get("channel") or {}).get("language") or "en"
    except (OSError, ValueError):
        return "en"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang", default=None)
    a = ap.parse_args()
    with wave.open(a.wav) as w:
        duration = w.getnframes() / w.getframerate()
    lang = a.lang or lang_of(a.script)
    if lang == "th":
        hw = heard(a.wav, a.model, "th")
        words, n, matched = align_thai(spoken_paras(a.script), hw)
        Path(a.out).write_text(json.dumps({"duration": round(duration, 3), "words": words}, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"out": a.out, "duration": round(duration, 2), "lang": "th", "script_words": n, "heard_words": len(hw),
                          "matched": matched, "pieces": len(words), "note": "Thai: counts are letters, not words"}))
        if n and matched < 0.7 * n:
            print("WARNING: under 70% of the script's letters were heard in the voice-over. Listen to voice.wav.", file=sys.stderr)
        return
    sw = script_words(a.script)
    hw = heard(a.wav, a.model)
    words = align(sw, hw) if sw else hw
    matched = sum(1 for x in difflib.SequenceMatcher(None, [norm(w) for w in sw], [norm(w["w"]) for w in hw]).get_matching_blocks() for _ in range(x.size))
    Path(a.out).write_text(json.dumps({"duration": round(duration, 3), "words": words}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": a.out, "duration": round(duration, 2), "script_words": len(sw), "heard_words": len(hw),
                      "matched": matched}))
    if sw and matched < 0.7 * len(sw):
        print("WARNING: under 70% of the script was heard in the voice-over. Listen to voice.wav: "
              "the TTS may have skipped or changed lines.", file=sys.stderr)


if __name__ == "__main__":
    main()
