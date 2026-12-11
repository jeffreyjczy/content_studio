"""Merge highlight shorts into one compilation, edited like a montage.

Usage:
  python merge_highlights.py <out.mp4> --folder <highlights folder> --music <file or folder> [options]
  python merge_highlights.py <out.mp4> <clip1.mp4> <clip2.mp4> ... [options]

What it does by itself (each part can be switched off):
  * Smart order   - with scores (clips.json): the 2nd-best clip opens as the hook, the best
                    clip closes as the finale, the rest play in the order they happened.
  * Tight cuts    - finds the action in every clip (kills from clips.json "events", the
                    Valorant kill detector, or loudness peaks) and trims dead time before
                    and after it. After-kill pauses are kept (up to --tail) unless a shorter
                    one puts the cut on a beat; inside a clip too, at its hard cuts.
  * Beat sync     - detects the music's tempo and beats, starts the music on a downbeat
                    (skipping a quiet intro), and moves every cut onto a beat (downbeats
                    preferred). The video ends on a beat.
  * Transitions   - picked per cut: fade to black after a death, a white flash into the
                    finale, and a varied set of quick motion transitions elsewhere, each
                    half a beat long.
  * Kill punch    - a short zoom punch and a light flash on every kill/action moment.
  * Sound         - music ducks under gameplay (shots and voice stay clear), fades in and
                    out; the whole mix is normalised to -14 LUFS. Fade in from and out to black.

Formats (the clips themselves are horizontal, full resolution):
  --format short        vertical 1080x1920 for YouTube Shorts / TikTok (default), max 180 s.
                        Each segment is framed by its clips.json "layout" hint:
                        crop (zoom on the action, default) | center (result screens); the planners'
                        blur hint (whole 16:9 frame on multi-kills) is ignored: it stays on crop
  --format long         horizontal video, --size WxH (default 1920x1080), no length cap
  --hq                  1440p output: Shorts 1440x2560, long 2560x1440 (bitrate scaled up).
                        YouTube gives 1440p+ uploads a better encode; worth an A/B test.

Options:
  --folder DIR          use every short in DIR (clips.json gives scores, order and times)
  --order smart|time|score|given   (default: smart if scores exist, else given)
  --music PATH          music file, or a folder to pick one from at random
  --music-start S       start the music at S seconds (default: auto, first strong downbeat)
  --seed N              fixes random choices (music pick, transitions)
  --style NAME          auto (default): mixes the styles below cut by cut, from the music's
                        energy at each cut (calm part, build, drop) and how fast the kills come,
                        with plain crossfades for about 2 in 5 of the ordinary cuts;
                        punchy: varied motion transitions, zoom punch and flash on every kill;
                        clean: plain crossfades, no effects;
                        hype: hard cuts and whips, strong punch, shake and RGB split on kills;
                        cinematic: slow dissolves, light punch, contrast and vignette;
                        glitch: pixel/slice transitions, RGB split on kills;
                        story: one raid clip -> one calm long video (story_merge.py): the clip's own
                        cuts as crossfades, a dip to black + raid clock at long skips, a quiet music
                        bed that drops out around fights, YouTube chapters. Picked by itself for a
                        single clip of "type": "raid" (Arena Breakout). Always horizontal (--format long)
  --intro NAME          how the video opens (default none: music from 0:00):
                        cold: the first short's opening take (continuous, no hard cut) plays with
                        game sound only; one beat after that take's last kill the song starts from
                        its own beginning and rises in over 2 bars (quiet and muffled to full);
                        riser: the music's build-up plays quiet and muffled under the first short
                        and opens up to full on its first kill (put the drop there with --music-start);
                        tease: 7-10 s from one continuous take (no hard cuts) of the finale (or the
                        best short that has one), a 1 s rewind, then the video with the music
                        (16:9 only; a Short asked for a teaser gets auto);
                        auto: tease for about 1 in 3 16:9 videos (when a take fits), riser when a drop
                        of the track lands on the first kill, otherwise cold (Shorts: cold or riser)
  --outro NAME          how the video ends (default none: music and picture fade out together,
                        picture 1 s, music 2 s):
                        fade: the same, slower: picture and game sound over 2.5 s, music over 4 s
                        (never before the finale's last kill);
                        slowfade: after the finale's last kill only the picture slows down (to 0.4x,
                        motion-interpolated) and fades to black; the game sound plays at normal speed
                        and fades out; the music plays on over black and fades out last;
                        auto: slowfade when the music is still loud where the finale's last kill
                        lands (energy percentile >= 50%), else fade
  --transition NAME     use this one xfade transition for every cut
  --no-trim | --no-sync | --no-punch | --no-flash | --no-duck
  --lead S / --tail S   seconds kept before the first / at most after the last action (3.0 / 4.0)
  --min-tail S          after-kill pauses (clip end and hard cuts inside a clip) are trimmed,
                        down to this many seconds after the kill (plus the transition at a
                        clip's end), only when that lands the cut on a beat (1.5)
  --max-length S        drop the lowest-scored clips until the video fits (e.g. 180 for Shorts)
  --music-volume DB     music level before ducking (default -12)
  --music-level DB      music loudness relative to the measured gameplay loudness, e.g. -6
                        (half as loud); overrides --music-volume. Tracks differ a lot in mastering.
  --game-volume X       gameplay audio gain (default 1.0; 0 = music only)
  --lufs N              loudness target (default -14)
  --dry-run             print the edit plan without rendering

Output: <out.mp4> and <out>.json (the edit plan: clips, in/out points, transitions,
beats, action times). Existing files are never overwritten: " (2)" is added instead.
Inputs are only read.
"""
import argparse
import json
import random
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
from paths import BIN  # noqa: E402  (ffmpeg folder, found per PC)
from paths import FFMPEG, FFPROBE, encoder_args  # noqa: E402
MUSIC_EXT = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus"}
SHORTS_MAX = 180.0
MOTION = ["smoothleft", "smoothup", "zoomin", "circleopen", "smoothright", "diagbr",
          "radial", "hlslice", "smoothdown", "diagtl"]
# Never used (the user's choice): circlecrop (circle closing to black) and every transition that
# slides the picture: slide*, cover*, reveal*.
STYLES = ["auto", "punchy", "clean", "hype", "cinematic", "glitch", "story"]
INTROS = ["none", "auto", "cold", "riser", "tease"]
OUTROS = ["none", "auto", "slowfade", "fade"]
INTRO_LEAD = 6.0          # cold / riser: seconds kept before the opener's first kill (as far as the clip has)
FIRE_PRE = 2.0            # trimming never cuts into a gunfight: kept from this long before its first shot
TEASE_MIN, TEASE_MAX, TEASE_RW = 7.0, 10.0, 1.0   # teaser take length, rewind length
COLD_MAX = 20.0           # cold open: music comes in by this time even when the take's last kill is later
SLOW_STEPS = ((0.4, 0.7), (0.4, 0.5), (2.0, 0.4))  # slow fade: (source seconds, speed), after the kill
SLOW_BLACK = 1.6          # slow fade: music plays on over black this long
FADE_PIC, FADE_MUSIC = 2.5, 4.0   # long fade: picture and game sound / music fade-out lengths
FADE_MIN = 0.5                    # shortest fade-out when the finale ends right on its last kill
# auto opening / ending: each style's chance = how well it fits this video x how recently it was used.
# The pick is seeded by the shorts (opener + finale), so the preview, auto-fill and the merge agree.
HISTORY_N = 4                       # merged videos looked at (newest first)
HISTORY_CUT = (0.2, 0.45, 0.7, 0.85)  # chance kept by a style used 1st, 2nd, 3rd, 4th most recently


def load_history(folder, n=HISTORY_N):
    """[{intro, outro}] of the newest merged videos in folder (their .json sidecars), newest first.
    Videos made before openings/endings existed are skipped."""
    out = []
    try:
        files = sorted(Path(folder).glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        return out
    for f in files:
        if f.name.endswith((".thumb.json", ".youtube.json")):
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and ("intro" in d or "outro" in d):
            out.append({"intro": d.get("intro"), "outro": d.get("outro"), "file": f.stem})
            if len(out) >= n:
                break
    return out


def weighted_pick(fit, key, history, field, salt):
    """Pick a style from {style: fit weight}, after cutting the chance of recently used styles.
    Seeded by the shorts, so the same clips with the same history always get the same pick.
    Returns (style, {style: chance 0-1})."""
    w = {k: v for k, v in fit.items() if v > 0}
    if not w:
        return None, {}
    for i, h in enumerate(history[:len(HISTORY_CUT)]):
        if h.get(field) in w:
            w[h[field]] *= HISTORY_CUT[i]
    tot = sum(w.values())
    odds = {k: v / tot for k, v in w.items()}
    u = (zlib.crc32((key + "|" + salt).encode("utf-8")) % 100000) / 100000
    acc = 0.0
    for k in sorted(odds):
        acc += odds[k]
        if u < acc:
            return k, odds
    return sorted(odds)[-1], odds


def end_fades(items, a, total):
    """(picture/game fade start, length, music fade start, length) in output time.
    none: the old 1 s picture / 2 s music fades. fade (long fade): 2.5 s / 4 s, never starting
    before the finale's last kill."""
    if getattr(a, "outro_res", "none") != "fade":
        return max(0, total - 1.0), 1.0, max(0, total - 2.0), 2.0
    last = items[-1]
    acts = [t for t in last["actions"] + last["deaths"] if last["in"] <= t <= last["out"]]
    k = getattr(a, "pre", 0.0) + last["start"] + item_time(last, max(acts)) if acts else 0.0
    # a finale that ends right on its last kill/death would leave no room (a negative fade
    # length made ffmpeg fail), so the fades always get at least FADE_MIN
    v0 = max(0.0, min(max(total - FADE_PIC, k + 0.3), total - FADE_MIN))
    m0 = max(0.0, min(max(total - FADE_MUSIC, k), total - FADE_MIN))
    return v0, total - v0, m0, total - m0
# Transition families for the mixed styles: (xfade transitions, length in beats, min s, max s).
# Inside a family the transitions take turns, so the choice is deterministic (the preview,
# auto-fill and the real merge all get the same timing).
FAMILIES = {
    "cut":    (["fadefast"], 0.0, 0.06, 0.06),
    "whip":   (["smoothleft", "smoothup", "smoothright", "smoothdown"], 0.5, 0.22, 0.45),
    "impact": (["zoomin", "circleopen", "radial"], 0.6, 0.3, 0.55),
    "glitch": (["pixelize", "hlslice", "vuslice", "hrwind", "squeezeh", "vdslice", "hlwind"], 0.5, 0.22, 0.45),
    "shape":  (["diagtl", "horzopen", "rectcrop", "diagbr", "vertopen",
                "wipetl"], 0.5, 0.25, 0.45),
    "soft":   (["dissolve", "fade", "fadegrays", "hblur", "distance"], 1.0, 0.45, 0.9),
    "xfade":  (["fade"], 0.75, 0.3, 0.6),                 # a plain crossfade, the calm default between plays
    "black":  (["fadeblack"], 1.0, 0.4, 0.7),
    "white":  (["fadewhite"], 0.75, 0.3, 0.6),
}


# ---------------------------------------------------------------- probing / audio
def probe(path, size=False):
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,width,height",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    st = d.get("streams", [])
    dur, aud = float(d["format"]["duration"]), any(x["codec_type"] == "audio" for x in st)
    if not size:
        return dur, aud
    v = next((x for x in st if x["codec_type"] == "video"), {})
    return dur, aud, int(v.get("width", 1920)), int(v.get("height", 1080))


# Vertical framing for horizontal clips (Shorts). Picked per segment from the clip's
# "layout" hint in clips.json: crop = zoom on the centre for action (default),
# blur = whole frame for wide UI, center = strong zoom on result/stat screens.
# Each fills 1080x1920 with a blurred copy of the frame behind it.
FG = {"crop": "crop=ih*4/5:ih", "blur": "null", "center": "crop=iw*0.48:ih*0.75:iw*0.26:ih*0.2"}


# Kill feed on Shorts: the 4:5 crop cuts the game's feed off. With --killfeed the user's own
# entries are cut out of the frame one per kill (kf_rows.py) and stacked, right-aligned under the
# top HUD: each row appears at its kill and stays until the clip ends.
def killfeed_stack(it, to_item, W, H, scale, png):
    """(top y, rows) for this clip's stack image written to png, or None."""
    import kf_rows
    game = kf_rows.game_of(it.get("game")) or kf_rows.game_of(str(it["file"]))
    if not game:
        return None
    # every kill of the clip is read (so earlier entries are known), only shown ones are kept
    kills = [(float(t), to_item(float(t))) for t in it["actions"]]
    res = kf_rows.stack(it["file"], game, kills, W, H, scale, png)
    if not res:
        return None
    top, rows = res
    rows = [r for r in rows if 0 <= r[2] < it["length"]]
    return (top, rows) if rows else None


def vertical(inp, out, layout, tag, W=1080, H=1920):
    fg = FG.get(layout, FG["crop"])
    bw, bh = W // 4, H // 4
    return (f"[{inp}]split[{tag}a][{tag}b];"
            f"[{tag}a]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
            f"boxblur=10:2,scale={W}:{H},setsar=1[{tag}bg];"
            f"[{tag}b]{fg},scale={W}:-2,setsar=1[{tag}fg];"
            f"[{tag}bg][{tag}fg]overlay=0:(H-h)/2[{out}]")


def seg_positions(meta):
    """[(clip_t0, clip_t1)] per segment (hold included): where each segment really is in the
    clip file. render_clip.py records clip_start / clip_end; clips rendered before that only
    have source times, so their positions are the summed planned lengths (these drift a few
    frames per hard cut, because stream-copied pieces come out slightly long)."""
    out, pos = [], 0.0
    for sg in (meta or {}).get("segments") or []:
        if "clip_start" in sg and "clip_end" in sg:
            t0, t1 = float(sg["clip_start"]), float(sg["clip_end"])
        else:
            t0, t1 = pos, pos + sg["end"] - sg["start"] + float(sg.get("hold", 0))
        out.append((t0, t1))
        pos = t1
    return out


# Layout hints a Short ignores. "blur" (pull back to the whole 16:9 frame) was set by the planners on
# multi-kill moments to show the kill feed; on a phone it's hard to follow, and the feed now comes as
# rows over the crop (--killfeed). User rule 2026-12-11: Shorts stay on the crop through kills.
IGNORED_LAYOUTS = {"blur"}


def layout_spans(it):
    """[(clip_t0, clip_t1, layout)] from the clip's segments."""
    meta = it.get("meta") or {}
    segs = meta.get("segments") or []
    spans, prev = [], 0.0
    for sg, (_, t1) in zip(segs, seg_positions(meta)):
        lay = sg.get("layout") or "crop"
        spans.append((prev, t1, "crop" if lay in IGNORED_LAYOUTS else lay))   # back to back from 0
        prev = t1
    return spans or [(0.0, it["dur"], "crop")]


def decode_mono(path, sr, start=0.0, dur=None):
    cmd = [FFMPEG, "-v", "error"]
    if start:
        cmd += ["-ss", str(start)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


# ---------------------------------------------------------------- beat tracking
def analyse_music(path):
    """Tempo, beat times, downbeat phase and a sensible start point.

    Onset strength = positive spectral flux of a log-magnitude STFT. Tempo comes from
    the onset autocorrelation (70-180 BPM, biased towards ~120), beat phase from the
    grid offset that collects the most onset energy, and each beat is then nudged to
    the strongest onset within +-35 ms.
    """
    sr, hop, nfft = 22050, 512, 2048
    y = decode_mono(path, sr)
    if len(y) < sr * 5:
        return None
    nfr = 1 + (len(y) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(nfr)[:, None]
    win = np.hanning(nfft).astype(np.float32)
    onset = np.empty(nfr, np.float32)
    rms = np.empty(nfr, np.float32)
    prev = None
    for s in range(0, nfr, 2048):            # chunked to keep memory small
        fr = y[idx[s:s + 2048]] * win
        mag = np.log1p(10 * np.abs(np.fft.rfft(fr, axis=1)))
        if prev is not None:
            mag_prev = np.vstack([prev[None, :], mag[:-1]])
        else:
            mag_prev = np.vstack([mag[:1], mag[:-1]])
        onset[s:s + len(fr)] = np.maximum(0, mag - mag_prev).sum(axis=1)
        rms[s:s + len(fr)] = np.sqrt((fr ** 2).mean(axis=1))
        prev = mag[-1]
    fps = sr / hop
    o = onset - np.convolve(onset, np.ones(16) / 16, mode="same")   # remove slow trend
    o = np.maximum(o, 0)
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    lags = np.arange(int(fps * 60 / 180), int(fps * 60 / 70) + 1)
    bpms = 60 * fps / lags
    weight = np.exp(-0.5 * (np.log2(bpms / 120) / 0.6) ** 2)
    best = lags[np.argmax(ac[lags] * weight)]
    # parabolic refinement of the period
    a, b, c = ac[best - 1], ac[best], ac[best + 1]
    period = best + 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) != 0 else best
    # phase
    phases = np.arange(0, period, 0.5)
    scores = [o[np.round(np.arange(p, len(o) - 1, period)).astype(int)].sum() for p in phases]
    phase = phases[int(np.argmax(scores))]
    grid = np.arange(phase, len(o) - 1, period)
    beats = []
    for g in grid:
        lo, hi = max(0, int(g) - 1), min(len(o), int(g) + 2)
        beats.append(lo + int(np.argmax(o[lo:hi])))
    beats = np.array(beats) / fps
    # downbeat: the beat-in-4 position with the most onset energy
    bi = np.round(beats * fps).astype(int).clip(0, len(o) - 1)
    down = int(np.argmax([o[bi[k::4]].sum() for k in range(4)]))
    # start: first downbeat where the track is reasonably loud (skip quiet intros)
    loud = np.percentile(rms, 75)
    start = 0.0
    for k in range(down, len(beats), 4):
        f = int(beats[k] * fps)
        if rms[f:f + int(fps * 2)].mean() >= 0.5 * loud:
            start = float(beats[k])
            break
    return {"bpm": float(60 * fps / period), "period": float(period / fps), "beats": beats.tolist(),
            "downbeat_index": down, "start": start, "length": len(y) / sr}


def music_sections(path, m=None):
    """Bar-level energy map of a track and its drops (the moments energy jumps into a loud,
    bass-heavy section), best first. Used to start a Short on the song's best part.

    Energy per bar = loudness + bass (< 150 Hz) + onset density, each standardised.
    A drop is a bar where the next 4 bars are much louder than the 2 before it and
    belong to the track's loud sections."""
    m = m or analyse_music(path)
    if not m:
        return None
    sr, hop, nfft = 22050, 1024, 2048
    y = decode_mono(path, sr)
    nfr = 1 + (len(y) - nfft) // hop
    win = np.hanning(nfft).astype(np.float32)
    bass_bins = np.fft.rfftfreq(nfft, 1 / sr) < 150
    rms, bass, flux = np.empty(nfr), np.empty(nfr), np.empty(nfr)
    prev = None
    for s in range(0, nfr, 1024):
        idx = np.arange(nfft)[None, :] + hop * np.arange(s, min(nfr, s + 1024))[:, None]
        fr = y[idx] * win
        mag = np.abs(np.fft.rfft(fr, axis=1))
        rms[s:s + len(fr)] = np.sqrt((fr ** 2).mean(axis=1))
        bass[s:s + len(fr)] = np.sqrt((mag[:, bass_bins] ** 2).sum(axis=1))
        lm = np.log1p(10 * mag)
        pm = np.vstack([lm[:1] if prev is None else prev[None, :], lm[:-1]])
        flux[s:s + len(fr)] = np.maximum(0, lm - pm).sum(axis=1)
        prev = lm[-1]
    fps = sr / hop
    beats = np.array(m["beats"])
    bars = beats[m["downbeat_index"]::4]
    if len(bars) < 12:
        return None

    def avg(a, t0, t1):
        i0 = int(t0 * fps)
        return float(a[i0:max(i0 + 1, int(t1 * fps))].mean())
    nb = len(bars) - 1
    db = lambda v: 20 * np.log10(v + 1e-9)
    R = np.array([db(avg(rms, bars[i], bars[i + 1])) for i in range(nb)])
    B = np.array([db(avg(bass, bars[i], bars[i + 1])) for i in range(nb)])
    F = np.array([avg(flux, bars[i], bars[i + 1]) for i in range(nb)])
    z = lambda a: (a - np.median(a)) / (a.std() + 1e-9)
    E = 0.4 * z(R) + 0.4 * z(B) + 0.2 * z(F)
    post = np.array([E[i:i + 4].mean() for i in range(nb)])
    sharp = np.array([post[i] - E[i - 2:i].mean() if i >= 2 else 0.0 for i in range(nb)])
    loud = np.percentile(E, 60)
    drops = []
    for i in range(2, nb - 4):
        if sharp[i] < 0.5 or post[i] < loud:
            continue
        if sharp[i] < sharp[max(0, i - 2):i + 3].max():       # strongest within +-2 bars
            continue
        drops.append({"bar": i, "t": round(float(bars[i]), 3), "strength": round(float(sharp[i] + post[i]), 3)})
    drops.sort(key=lambda d: -d["strength"])
    if not drops:    # flat track: its loudest 8 bars
        i = int(np.argmax([E[i:i + 8].mean() for i in range(nb - 8)]))
        drops = [{"bar": i, "t": round(float(bars[i]), 3), "strength": 0.0}]
    return {"bpm": m["bpm"], "period": m["period"], "length": m["length"], "start": m["start"],
            "bars": [round(float(b), 3) for b in bars], "energy": [round(float(e), 2) for e in E],
            "drops": drops}


def beat_grid(m, music_start, total_needed):
    """Beats (and which are downbeats) in OUTPUT time, music starting at output 0.
    If the music loops, the grid repeats with the loop."""
    beats = np.array(m["beats"])
    loop_len = m["length"] - music_start
    out, downs = [], []
    k0 = int(np.argmin(np.abs(beats - music_start)))
    rep = 0
    while True:
        base = rep * loop_len
        for k in range(k0, len(beats)):
            t = beats[k] - music_start + base
            if t < -0.01:
                continue
            if t > total_needed + 8:
                return np.array(out), np.array(downs, bool)
            out.append(t)
            downs.append((k - m["downbeat_index"]) % 4 == 0)
        rep += 1
        if rep > 50:
            return np.array(out), np.array(downs, bool)


# ---------------------------------------------------------------- clips and actions
def sibling_meta(clip):
    """A clip passed by path still gets its clips.json entry (scores, segments, events, layout)."""
    meta = clip.parent / "clips.json"
    if not meta.exists():
        return None, None
    try:
        data = json.loads(meta.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None, None
    for c in data.get("clips", []):
        if c.get("file") == clip.name and ("segments" in c or "score" in c):
            return c, data
    return None, None


def load_items(a):
    items = []
    for c in a.clips:
        f = Path(c)
        meta, data = sibling_meta(f)
        items.append({"file": f, "meta": meta, "source": (data or {}).get("source"),
                      "game": (data or {}).get("game")})
    if a.folder:
        folder = Path(a.folder)
        meta = folder / "clips.json"
        if meta.exists():
            data = json.loads(meta.read_text(encoding="utf-8-sig"))
            for c in data.get("clips", []):
                f = folder / c["file"]
                if f.exists():
                    items.append({"file": f, "meta": c, "source": data.get("source"),
                                  "game": data.get("game")})
        else:
            items += [{"file": f, "meta": None} for f in sorted(folder.glob("*.mp4"))]
    return items


def clip_time_map(meta):
    """Source time -> clip time, from the clip's segments (joined with hard cuts)."""
    segs = meta.get("segments") or []
    spans = [(s["start"], s["end"], t0) for s, (t0, _) in zip(segs, seg_positions(meta))]
    def f(t):
        for s0, s1, p in spans:
            if s0 - 0.01 <= t <= s1 + 0.01:
                return p + (t - s0)
        return None
    return f


def actions_from_events(it):
    meta = it.get("meta") or {}
    ev = meta.get("events")
    if not ev:
        return None
    f = clip_time_map(meta)
    acts = [f(e["t"]) for e in ev if e.get("type") in ("kill", "action")]
    deaths = [f(e["t"]) for e in ev if e.get("type") == "death"]
    return [t for t in acts if t is not None], [t for t in deaths if t is not None]


def fires_from_events(it):
    """Clip times of the first shot of each gunfight (planner "fire" events)."""
    meta = it.get("meta") or {}
    f = clip_time_map(meta)
    ts = [f(e["t"]) for e in meta.get("events") or [] if e.get("type") == "fire"]
    return [t for t in ts if t is not None]


def actions_from_valorant(it, tmp):
    meta, src = it.get("meta") or {}, it.get("source")
    if not (meta.get("segments") and src and Path(src).exists()
            and "valorant" in (it.get("game") or "").lower()):
        return None
    f = clip_time_map(meta)
    acts, deaths = [], []
    for i, s in enumerate(meta["segments"]):
        out = Path(tmp) / f"kf_{id(it)}_{i}.json"
        r = subprocess.run([sys.executable, str(HERE / "valorant_killfeed.py"), src, str(out),
                            "--start", str(max(0, s["start"] - 1)), "--end", str(s["end"] + 0.6)],
                           capture_output=True, text=True)
        if r.returncode or not out.exists():
            return None
        d = json.loads(out.read_text(encoding="utf-8"))
        # Entries already on screen when the scan starts are older kills (e.g. a
        # full-frame end segment still shows the whole round's feed): skip them.
        # A feed entry shows up to 0.5 s after the kill.
        scan0 = max(0, s["start"] - 1) + 0.3
        for key, dst in (("kills", acts), ("deaths", deaths)):
            for k in d[key]:
                if k["t"] <= scan0 and s["start"] > 1:
                    continue
                t = k["t"] - 0.3
                if s["start"] <= t <= s["end"] and all(abs(t - x[1]) > 0.4 for x in dst if x[0] == i):
                    dst.append((i, t))
    acts = [f(t) for _, t in acts]
    deaths = [f(t) for _, t in deaths]
    acts = sorted({round(t, 2) for t in acts if t is not None})
    deaths = sorted({round(t, 2) for t in deaths if t is not None})
    return acts, deaths


def actions_from_audio(path, dur):
    """Loudness peaks: the clip's loudest moments well above its median (shots, kills)."""
    sr = 8000
    y = decode_mono(path, sr)
    w = sr // 20
    n = len(y) // w
    if n < 10:
        return [], []
    db = 20 * np.log10(np.sqrt((y[:n * w].reshape(n, w) ** 2).mean(axis=1)) + 1e-6)
    thr = max(np.median(db) + 12, db.max() - 8)
    peaks = []
    for i in np.argsort(-db):
        if db[i] < thr or len(peaks) >= 4:
            break
        t = i / 20
        if all(abs(t - p) > 1.5 for p in peaks):
            peaks.append(t)
    return sorted(peaks), []


# ---------------------------------------------------------------- planning
def smart_order(items):
    scored = [it for it in items if it.get("meta") and it["meta"].get("score") is not None]
    if len(scored) < len(items) or len(items) < 3:
        return items
    def when(it):
        segs = it["meta"].get("segments") or [{"start": 0}]
        return min(s["start"] for s in segs)
    by_score = sorted(items, key=lambda it: -it["meta"]["score"])
    finale, opener = by_score[0], by_score[1]
    middle = sorted([it for it in items if it is not finale and it is not opener], key=when)
    return [opener] + middle + [finale]


def item_time(it, t):
    """Clip time -> time within the item as played (trimmed pauses removed)."""
    return t - it["in"] - sum(s1 - s0 for s0, s1 in it.get("skips", []) if s1 <= t + 1e-6)


def inner_cuts(it):
    """Hard cuts inside a clip (between segments that aren't continuous in the source),
    with the last kill before each: [(cut clip time, last kill clip time)]. The time
    between them is the clip's after-kill pause (kill_tail_seconds in the planner)."""
    meta = it.get("meta") or {}
    segs = meta.get("segments") or []
    out = []
    for j, (sg, (_, pos)) in enumerate(zip(segs, seg_positions(meta))):
        if j + 1 < len(segs) and abs(segs[j + 1]["start"] - sg["end"]) > 0.05:
            before = [t for t in it["actions"] + it["deaths"] if t < pos]
            if before:
                out.append((pos, max(before)))
    return out


def takes(it):
    """Continuous takes of a clip (clip time): split at hard cuts and freeze holds.
    A clip without segments counts as one take."""
    meta = it.get("meta") or {}
    segs = meta.get("segments") or []
    if not segs:
        return [(0.0, it["dur"])]
    out, t0 = [], 0.0
    for j, (sg, (_, t1)) in enumerate(zip(segs, seg_positions(meta))):
        hold = float(sg.get("hold", 0))
        last = j + 1 == len(segs)
        if last or hold > 0 or abs(segs[j + 1]["start"] - sg["end"]) > 0.05:
            out.append((t0, min(t1 - hold, it["dur"])))
            t0 = t1
    return out


def teaser_pick(items):
    """The teaser: TEASE_MIN..TEASE_MAX s from one continuous take with a kill in it, ending
    2 s after the take's last kill. The finale's best take first, then the other shorts by score."""
    best = None
    for idx, it in enumerate(items):
        bonus = 0.5 if idx == len(items) - 1 else 0.0        # the finale, all else equal
        score = ((it.get("meta") or {}).get("score") or 0) / 1000
        for t0, t1 in takes(it):
            acts = [t for t in it["actions"] if t0 + 1.0 <= t <= t1]
            if not acts:
                continue
            e = min(t1, max(acts) + 2.0)
            if e - t0 < TEASE_MIN:                           # run on in the take to reach the minimum
                e = min(t1, t0 + TEASE_MIN)
            s = max(t0, e - TEASE_MAX)
            inside = [t for t in acts if s + 1.0 <= t <= e]
            rank = len(inside) + bonus + score
            if e - s >= TEASE_MIN - 0.01 and inside and (best is None or rank > best[0]):
                best = (rank, it, s, e)
    if not best:
        return None
    _, it, s, e = best
    lay = next((l for a0, a1, l in layout_spans(it) if a0 <= s < a1), "crop")
    return {"item": it, "t0": round(s, 3), "t1": round(e, 3), "layout": lay}


def shorts_key(items):
    return items[-1]["file"].name + "|" + items[0]["file"].name


def resolve_intro(items, a, ms, sections, has_music):
    """The opening actually used. auto: a pick by chance from the openings that fit (a teaser needs
    an uncut take; cold and riser need music), where openings used in the last few merged videos
    (a.history) get less chance. A riser fits a Short best: there the song's drop lands on the
    first kill. The odds are kept in a.intro_odds.
    A Short (9:16) never gets the teaser: its 1 s rewind and replayed take cost too much of a short video
    (user rule 2026-12-11). There auto picks only cold or riser, and an asked-for teaser becomes auto."""
    want = getattr(a, "intro", "none") or "none"
    a.intro_odds = {}
    short = getattr(a, "format", "short") == "short"
    if want == "tease" and short:
        want = "auto"
    if want == "auto":
        music = has_music and bool(items[0]["actions"])
        fit = {"cold": 1.0 if music else 0.0,
               "riser": (1.0 if getattr(a, "format", "short") == "short" else 0.6) if music else 0.0,
               "tease": 1.0 if not short and teaser_pick(items) else 0.0}
        pick, a.intro_odds = weighted_pick(fit, shorts_key(items), getattr(a, "history", []), "intro", "intro")
        return pick or "none"
    if want in ("cold", "riser") and not (has_music and items[0]["actions"]):
        return "none"
    if want == "tease" and not teaser_pick(items):
        return "none"
    return want


def slow_plan(it):
    """Slow fade on the finale: from just after its last kill to the end of that take,
    the picture slows in steps (SLOW_STEPS). Returns None when there's nothing to slow."""
    hi = max(it["actions"] + it["deaths"]) if it["actions"] or it["deaths"] else None
    if hi is None:
        return None
    take_end = next((t1 for t0, t1 in takes(it) if t0 <= hi <= t1 + 0.01), it["dur"])
    end_lim = min(it["dur"] - 0.02, take_end)
    r0 = hi + 0.25
    if end_lim - r0 < 0.5:
        return None
    segs, p = [], r0
    for src, sp in SLOW_STEPS:
        q = min(end_lim, p + src)
        if q - p > 0.05:
            segs.append((round(p, 3), round(q, 3), sp))
        p = q
    stretched = sum((b - a0) / sp for a0, b, sp in segs)
    return {"kill": hi, "r0": r0, "end": p, "segs": segs, "extra": stretched - (p - r0), "black": SLOW_BLACK}


SMART = {"auto", "hype", "cinematic", "glitch"}


def music_at(a, t_out, period):
    """Music context at output time t: energy percentile (0-1), energy rise into it, near a drop."""
    mm = getattr(a, "mmap", None)
    if not mm or not mm.get("s"):
        return 0.5, 0.0, False
    sec, ms = mm["s"], mm["start"]
    L = sec["length"]
    mt = ms + t_out - getattr(a, "mus_body", 0.0)     # cold open: the music starts later
    if mt < ms:
        return 0.2, 0.0, False                         # before the music: calm
    if mt >= L and L - ms > 1:
        mt = ms + (t_out % (L - ms))
    bars, E = sec["bars"], sec["energy"]
    i = max(0, min(len(E) - 1, int(np.searchsorted(bars, mt, side="right")) - 1))
    order = sorted(E)
    pct = float(np.searchsorted(order, E[i], side="right")) / len(order)
    before = E[max(0, i - 2):i] or [E[i]]
    rise = float(np.mean(E[i:i + 2]) - np.mean(before))
    drop = any(abs(d["t"] - mt) <= 1.5 * period for d in sec.get("drops", []))
    return pct, rise, drop


def shooting(it):
    """Kills per second over the played part, and the biggest burst (kills within 2 s)."""
    acts = sorted(t for t in it["actions"] if it["in"] <= t <= it.get("out", it["dur"]))
    ln = max(1.0, it.get("length") or (it.get("out", it["dur"]) - it["in"]))
    burst = max((sum(1 for u in acts if 0 <= u - t <= 2.0) for t in acts), default=0)
    return len(acts) / ln, burst


def family_for(style, k, n, died, pct, rise, drop, fast, burst):
    if died:
        return "black"
    if k == n - 1 and n > 2:
        return "soft" if style == "cinematic" else "white"
    if style == "cinematic":
        return "impact" if drop else ("shape" if pct >= 0.75 and k % 3 == 0 else "soft")
    if style == "glitch":
        return "impact" if drop else ("cut" if fast and k % 2 == 0 else "glitch")
    if style == "hype":
        if drop or rise >= 0.8:
            return "impact"
        return "cut" if fast or k % 3 == 0 else ("glitch" if k % 4 == 1 else "whip")
    # auto: follow the song
    if drop or rise >= 0.8:
        return "impact"                       # a cut onto a drop or a big build-up
    if k % 5 in (1, 3):
        return "xfade"                        # plain crossfades for 2 in 5 of the ordinary cuts
    if pct >= 0.66:                           # loud, busy part
        if fast:
            return "cut" if k % 2 == 0 else "whip"
        return "glitch" if k % 3 == 0 else "whip"
    if pct >= 0.33:                           # middle energy
        if burst >= 3 and k % 2:
            return "glitch"
        return "shape" if k % 2 else "whip"
    return "soft"                             # calm part or breakdown


def smart_transitions(items, a, period):
    n, used, last = len(items), {}, None
    fam_prev = []
    for k in range(1, n):
        prev, nxt = items[k - 1], items[k]
        died = bool(prev["deaths"]) and max(prev["deaths"]) >= max(prev["actions"] or [0])
        cut_t = nxt["start"] + nxt.get("fade", 0) / 2
        pct, rise, drop = music_at(a, cut_t, period)
        pace_in, burst_in = shooting(nxt)
        pace_out, burst_out = shooting(prev)
        fast = max(pace_in, pace_out) >= 0.3 or max(burst_in, burst_out) >= 3
        fam = family_for(a.style, k, n, died, pct, rise, drop, fast, max(burst_in, burst_out))
        if fam not in ("black", "white", "soft", "xfade") and fam_prev[-2:] == [fam, fam]:
            fam = "shape" if fam != "shape" else "whip"     # never three of a kind in a row
        names, beats_len, lo, hi = FAMILIES[fam]
        j = used.get(fam, 0)
        tr = names[j % len(names)]
        if tr == last and len(names) > 1:
            j += 1
            tr = names[j % len(names)]
        used[fam] = j + 1
        nxt["transition"], nxt["fade"], nxt["family"] = tr, float(np.clip(beats_len * period, lo, hi)), fam
        nxt["music_energy"] = round(pct, 2)
        last = tr
        fam_prev.append(fam)


def kill_fx(items, a, period):
    """Effects for every kill moment in output time: zoom punch, flash, shake, RGB split.
    punchy keeps its fixed punch and flash; the mixed styles scale them with the music's
    energy there and with how many kills come together."""
    out = []
    n = len(items)
    for idx, it in enumerate(items):
        acts = sorted(t for t in it["actions"] if it["in"] <= t <= it["out"]
                      and not any(s0 < t < s1 for s0, s1 in it.get("skips", [])))
        for j, t in enumerate(acts):
            m = it["start"] + item_time(it, t)
            if a.style == "punchy" or a.style not in SMART:
                out.append({"t": m, "punch": 0.09, "flash": 1, "shake": 0, "rgb": 0})
                continue
            burst = sum(1 for u in acts if abs(u - t) <= 1.5)
            last_of_burst = j == len(acts) - 1 or acts[j + 1] - t > 1.5
            pct = music_at(a, m, period)[0]
            inten = 0.55 * pct + 0.45 * min(1.0, (burst - 1) / 2)
            big = idx == n - 1 and j == len(acts) - 1        # the finale's last kill
            if a.style == "cinematic":
                fx = {"punch": 0.04, "flash": 0, "shake": 0, "rgb": 0}
            elif a.style == "glitch":
                fx = {"punch": 0.07, "flash": int(inten >= 0.7), "shake": 0, "rgb": 1}
            elif a.style == "hype":
                fx = {"punch": 0.10 + 0.03 * inten, "flash": 1, "shake": int(burst >= 2 or big),
                      "rgb": int(inten >= 0.4)}
            else:  # auto
                fx = {"punch": 0.05 + 0.06 * inten, "flash": int(inten >= 0.45),
                      "shake": int(inten >= 0.6 and last_of_burst), "rgb": int(inten >= 0.75 and last_of_burst)}
            if big:
                fx.update(punch=max(fx["punch"], 0.12 if a.style != "cinematic" else 0.06),
                          flash=int(a.style != "cinematic"), shake=int(a.style in ("auto", "hype")))
            out.append({"t": m, **fx})
    return sorted(out, key=lambda x: x["t"])


GRADE = {"cinematic": "eq=contrast=1.06:saturation=1.08,vignette=angle=PI/5",
         "hype": "eq=contrast=1.05:saturation=1.15"}


def plan(items, a, grid):
    """In/out points, start times and transitions, cuts snapped to beats.

    After-kill pauses (at the end of a clip and at hard cuts inside it) are kept in full
    (up to --tail) unless trimming them, down to --min-tail after the kill (plus the
    transition's length at a clip's end), lands the cut on a beat."""
    rnd = random.Random(a.seed)
    beats, downs = grid if grid is not None else (np.array([]), np.array([], bool))
    period = float(np.median(np.diff(beats))) if len(beats) > 2 else 0.5
    base_fade = 0.35 if a.style == "clean" else float(np.clip(period / 2, 0.25, 0.5))
    pool = MOTION[:]
    rnd.shuffle(pool)
    n = len(items)
    for it in items:
        acts = it["actions"]
        lo_act = min(acts) if acts else None
        hi_act = max(acts + it["deaths"]) if acts or it["deaths"] else None
        it["in"] = 0.0
        it["out_nat"] = it["dur"]
        if a.trim and lo_act is not None:
            it["in"] = fire_in(it, a.lead)
            it["out_nat"] = min(it["dur"], hi_act + a.tail)
        it["out_min"] = max(it["in"] + 2.0, (hi_act + 0.6) if hi_act is not None else it["in"] + 2.0)
        it["out_min"] = min(it["out_min"], it["dur"])
        it["slow"] = None
    # The finale plays to its own end (its payoff, e.g. a WON banner, is often last);
    # the video's end may only move a little earlier to land on a beat.
    last = items[-1]
    last["out_nat"] = last["dur"]
    last["out_min"] = max(last["out_min"], last["dur"] - 0.6)

    # opening and ending (see resolve_intro / slow_plan)
    intro = getattr(a, "intro_res", "none")
    op = items[0]
    if intro in ("cold", "riser") and a.trim and op["actions"]:
        op["in"] = fire_in(op, INTRO_LEAD)
    a.tease = teaser_pick(items) if intro == "tease" else None
    a.pre = (a.tease["t1"] - a.tease["t0"] + TEASE_RW) if a.tease else 0.0
    mus_body = 0.0                                     # body time where the music comes in
    if intro == "cold":
        # the music-free part is one continuous take (no hard cut in it): the opener's take with
        # its first kill; the music comes in one beat after that take's last kill
        acts = [t for t in op["actions"] if op["in"] <= t <= op["out_nat"]]
        if acts:
            t0, t1 = next(((a0, a1) for a0, a1 in takes(op) if a0 - 0.01 <= min(acts) <= a1 + 0.01),
                          (0.0, op["dur"]))
            take_last = max(t for t in acts if t <= t1 + 0.01)
            mus_body = min(COLD_MAX, take_last - op["in"]) + period
    a.mus_body, a.mus_in = mus_body, a.pre + mus_body
    if len(beats):
        beats = beats + mus_body                       # the grid starts with the music
    outro = getattr(a, "outro", "none")
    a.outro_res = "fade" if outro == "auto" else outro
    sl = slow_plan(last) if outro in ("slowfade", "auto") and len(items) >= 2 else None
    if outro == "slowfade":
        a.outro_res = "slowfade" if sl else "fade"

    def use_slow():
        last["slow"] = sl
        last["out_nat"] = last["out_min"] = sl["end"]
    if a.outro_res == "slowfade":
        use_slow()

    # transitions
    for k in range(1, n):
        prev = items[k - 1]
        died = bool(prev["deaths"]) and max(prev["deaths"]) >= max(prev["actions"] or [0])
        if a.transition:
            tr, fd = a.transition, base_fade
        elif a.style == "clean" or a.style in SMART:   # SMART: provisional, replaced after timing
            tr, fd = "fade", base_fade
        elif died:
            tr, fd = "fadeblack", float(np.clip(period, 0.4, 0.7))
        elif k == n - 1 and n > 2:
            tr, fd = "fadewhite", float(np.clip(period * 0.75, 0.3, 0.6))
        else:
            tr, fd = pool[(k - 1) % len(pool)], base_fade
        items[k]["transition"], items[k]["fade"] = tr, fd
    items[0]["transition"], items[0]["fade"] = None, 0.0

    # timeline: clip k starts at S_k; the cut (middle of the transition) is at B_k
    sync = a.sync and len(beats)

    def pick_beat(lo, hi, target):
        """The beat in [lo, hi] (output time) closest to target, downbeats preferred."""
        best = None
        for b, d in zip(beats, downs):
            if lo <= b <= hi:
                cost = abs(b - target) - (0.5 if d else 0)
                if best is None or cost < best[0]:
                    best = (cost, float(b))
        return best[1] if best else None


    def timeline():
        S = 0.0
        for k, it in enumerate(items):
            it["start"] = S
            nxt = items[k + 1] if k + 1 < n else None
            f = nxt["fade"] if nxt else 0.0
            # pauses after kills at hard cuts inside the clip: trim only onto a beat
            skips, removed = [], 0.0
            if sync and a.trim:
                for c, kt in inner_cuts(it):
                    if not (it["in"] < c < it["out_nat"]):
                        continue
                    room = (c - kt) - a.min_tail
                    if room < 0.2:
                        continue
                    t_nat = S + (c - it["in"]) - removed          # output time of the cut, untrimmed
                    b = pick_beat(t_nat - room, t_nat, t_nat)
                    if b is not None and t_nat - b > 0.02:
                        skips.append((round(c - (t_nat - b), 3), round(c, 3)))
                        removed += t_nat - b
            # end of the clip: the transition runs over its last f seconds, so the last kill
            # keeps at least min_tail before the transition starts
            out = it["out_nat"]
            snapped = None
            if sync and not it.get("slow"):            # a slow fade ends on its own, not on a beat
                hi_act = max(it["actions"] + it["deaths"]) if it["actions"] or it["deaths"] else None
                e_lo = it["out_min"]
                if hi_act is not None and k < n - 1:
                    e_lo = max(e_lo, min(it["out_nat"], hi_act + a.min_tail + f))
                e_hi = min(it["dur"] - 0.02, it["out_nat"])
                to_out = lambda e: S + (e - it["in"]) - removed - f / 2     # clip end -> cut time
                b = pick_beat(to_out(e_lo), to_out(e_hi), to_out(e_hi))
                if b is not None:
                    snapped, out = b, it["in"] + (b + f / 2 - S) + removed
            it["out"] = out
            it["skips"] = [s for s in skips if s[1] <= out]
            it["removed"] = sum(s1 - s0 for s0, s1 in it["skips"])
            it["cut_on_beat"] = snapped
            it["span"] = it["out"] - it["in"]                  # read from the clip file
            it["length"] = it["span"] - it["removed"]          # played
            if it.get("slow"):
                it["length"] += it["slow"]["extra"] + it["slow"]["black"]
            S = S + it["length"] - f
        return items[-1]["start"] + items[-1]["length"]

    total = timeline()
    if a.style in SMART and not a.transition:
        # second pass: now that the cut times are known, pick each cut's transition from
        # the music there and the shooting pace, then time it again
        smart_transitions(items, a, period)
        total = timeline()
    a.outro_odds = {}
    if outro == "auto" and sl:
        # the music where the finale's last kill lands: the louder and busier it still is, the
        # better a slow fade fits (the picture slows while the song plays on); calming down already
        # suits the long fade. Endings used in the last few merged videos get less chance.
        kill_t = last["start"] + item_time(last, sl["kill"])
        pct = music_at(a, kill_t, period)[0] if getattr(a, "mmap", None) else 0.5
        a.outro_pct = round(pct, 2)
        pick, a.outro_odds = weighted_pick({"slowfade": 0.4 + pct, "fade": 1.4 - pct}, shorts_key(items),
                                           getattr(a, "history", []), "outro", "outro")
        if pick == "slowfade":
            a.outro_res = "slowfade"
            use_slow()
            total = timeline()        # only the finale gets longer; earlier cuts don't move
    return total + a.pre


# ---------------------------------------------------------------- order to the music
def played_kills(it):
    """[(body time, burst size)] of every kill the timed item plays. Burst = kills within 2 s
    from it (so the first kill of a triple counts 3)."""
    acts = sorted(t for t in it["actions"] if it["in"] - 0.01 <= t <= it["out"] + 0.01
                  and not any(s0 <= t < s1 for s0, s1 in it.get("skips", [])))
    return [(it["start"] + item_time(it, t), sum(1 for u in acts if 0 <= u - t <= 2.0)) for t in acts]


def music_fit(items, a, grid, total):
    """How well a timed order (after plan()) sits on the music, each part 0-1:
    beat   - kills landing on a beat (a downbeat counts more); multi-kills weigh more;
    energy - the busier shorts play over the louder parts of the song (rank correlation);
    drops  - a kill (best a multi-kill) right on each drop the video plays through.
    Returns (score 0-100, parts)."""
    beats, downs = grid
    mb, period = getattr(a, "mus_body", 0.0), getattr(a, "period", 0.5)
    bt = np.asarray(beats) + mb
    kills = [(t, b) for it in items for t, b in played_kills(it) if t >= mb - 0.01]
    beat, w_sum, on = 0.0, 0.0, 0
    for t, b in kills:
        if not len(bt):
            break
        j = int(np.argmin(np.abs(bt - t)))
        d = abs(bt[j] - t)
        hit = max(0.0, 1 - d / max(0.06, 0.25 * period))
        on += d <= 0.08
        w = 1 + 0.5 * (min(b, 4) - 1)
        beat += w * min(1.0, hit * (1.25 if downs[j] else 1.0))
        w_sum += w
    beat = beat / w_sum if w_sum else 0.0
    energy = 0.5
    mm = getattr(a, "mmap", None)
    if mm and mm.get("s") and len(items) >= 3:
        busy, loud = [], []
        for it in items:
            ks = played_kills(it)
            busy.append(len(ks) + 1.5 * (max((b for _, b in ks), default=1) - 1))
            n = max(2, int(it["length"]))
            loud.append(np.mean([music_at(a, it["start"] + it["length"] * (i + 0.5) / n, period)[0]
                                 for i in range(n)]))
        rb, rl = np.argsort(np.argsort(busy)), np.argsort(np.argsort(loud))
        if np.std(rb) > 0 and np.std(rl) > 0:
            energy = (float(np.corrcoef(rb, rl)[0, 1]) + 1) / 2
    drops, dl = 0.0, []
    if mm and mm.get("s"):
        ms = mm["start"]
        dl = [d["t"] - ms + mb for d in mm["s"].get("drops", [])
              if mb + period < d["t"] - ms + mb < total - 2 * period]
    if dl:
        drops = float(np.mean([max((max(0.0, 1 - abs(t - tb) / (1.5 * period)) * (0.6 + 0.4 * min(1.0, (b - 1) / 2))
                                    for t, b in kills), default=0.0) for tb in dl]))
    wts = {"beat": 0.45, "energy": 0.3, "drops": 0.25 if dl else 0.0}
    score = 100 * (wts["beat"] * beat + wts["energy"] * energy + wts["drops"] * drops) / sum(wts.values())
    return round(score, 1), {"beat": round(beat, 3), "energy": round(energy, 3),
                             "drops": round(drops, 3) if dl else None, "drops_n": len(dl),
                             "kills": len(kills), "on_beat": int(on)}


def fit_order(items, a, minfo, sections, keep_ends=False, budget=25.0):
    """Reorder the shorts so they sit best on the music (music_fit), timing every candidate
    exactly like the merge does (same opening pick, same music start, same beat grid).
    Up to 6 movable shorts are searched in full; more hill-climb over swaps and moves from the
    given order and a few shuffles. keep_ends: the first and last short stay where they are.
    Call it before main() fixes the opening (minfo["start"] still the track's own start).
    Returns (order, before, after); before/after = (score, parts, length, opening)."""
    import itertools
    import time as _time
    song_start = minfo["start"]
    base_start = a.music_start if a.music_start is not None else song_start
    grids, cache = {}, {}

    def timed(order):
        key = tuple(id(it) for it in order)
        if key in cache:
            return cache[key]
        its = [dict(it) for it in order]
        a.intro_res = resolve_intro(its, a, base_start, sections, True)
        ms = song_start if a.intro_res == "cold" else base_start
        a.mmap = {"s": sections, "start": ms} if sections else None
        a.period = minfo["period"]
        need = int((sum(it["dur"] for it in its) + 10) // 30)
        if (ms, need) not in grids:
            grids[(ms, need)] = beat_grid(minfo, ms, (need + 1) * 30 + 30)
        total = plan(its, a, grids[(ms, need)] if a.sync else None)
        s, parts = music_fit(its, a, grids[(ms, need)], total)
        cache[key] = (s, parts, round(total, 2), a.intro_res)
        return cache[key]

    n = len(items)
    lo, hi = (1, n - 1) if keep_ends and n > 3 else (0, n)
    mid = list(range(lo, hi))
    t_end = _time.time() + budget
    before = timed(items)
    best, best_s = list(items), before[0]
    if len(mid) <= 6:
        for p in itertools.permutations(mid):
            o = items[:lo] + [items[i] for i in p] + items[hi:]
            s = timed(o)[0]
            if s > best_s + 1e-9:
                best, best_s = o, s
    else:
        rnd = random.Random(7)
        starts = [list(items)]
        for _ in range(4):
            m = [items[i] for i in mid]
            rnd.shuffle(m)
            starts.append(items[:lo] + m + items[hi:])
        for cur in starts:
            cur_s = timed(cur)[0]
            improved = True
            while improved and _time.time() < t_end:
                improved = False
                for i in mid:
                    for j in mid:
                        if i == j:
                            continue
                        o = cur[:]
                        if i < j:                      # swap
                            o[i], o[j] = o[j], o[i]
                            s = timed(o)[0]
                            if s > cur_s + 1e-9:
                                cur, cur_s, improved = o, s, True
                                break
                            o = cur[:]
                        o.insert(j, o.pop(i))          # move
                        s = timed(o)[0]
                        if s > cur_s + 1e-9:
                            cur, cur_s, improved = o, s, True
                            break
                    if improved or _time.time() >= t_end:
                        break
            if cur_s > best_s + 1e-9:
                best, best_s = cur, cur_s
            if _time.time() >= t_end:
                break
    after = timed(best)
    print(f"  fit to the music: {before[0]:.1f} -> {after[0]:.1f}  ({len(cache)} orders timed)")
    return best, before, after


# ---------------------------------------------------------------- rendering
def _sweep(t0, t1, f0, f1, steps=24):
    """asendcmd entries moving the music's low-pass (lowpass@mx) from f0 to f1 Hz between t0 and t1."""
    return [f"{max(0.0, t0 + (t1 - t0) * i / steps):.3f} lowpass@mx f {f0 * (f1 / f0) ** (i / steps):.0f}"
            for i in range(steps + 1)]


def music_shape(items, a, mlen):
    """Fades and filter sweeps on the music (music time: 0 = where it comes in)."""
    intro = getattr(a, "intro_res", "none")
    period = getattr(a, "period", 0.5)
    parts = []
    if intro == "cold":
        # the song rises in over 2 bars: muffled and quiet -> open and full
        rise = 8 * period
        cmds = ["0.000 lowpass@mx f 300"] + _sweep(0.0, rise, 300, 16000) + [f"{rise + 0.05:.3f} lowpass@mx f 20000"]
        parts.append(f"asendcmd=c='{';'.join(cmds)}',lowpass@mx=f=300:p=2,"
                     f"volume='min(1,0.08+0.92*pow(t/{rise:.3f},1.6))':eval=frame")
    elif intro == "riser":
        # the build-up plays quiet and muffled under the opener and opens up on its first kill
        op = items[0]
        k = max(0.5, item_time(op, min(op["actions"])))
        s0 = max(0.0, k - 2.0)
        cmds = (["0.000 lowpass@mx f 250"] + _sweep(s0, k - 0.05, 250, 4000, 16)
                + [f"{k:.3f} lowpass@mx f 20000"])
        parts.append(f"asendcmd=c='{';'.join(cmds)}',lowpass@mx=f=250:p=2,"
                     f"volume='if(lt(t,{k:.3f}),0.25+0.6*t/{k:.3f},1)':eval=frame")
    else:
        parts.append("afade=t=in:d=0.5")
    last = items[-1]
    if last.get("slow"):
        # slow fade: the music plays on past the picture and fades out last
        kill_out = getattr(a, "pre", 0.0) + last["start"] + item_time(last, last["slow"]["kill"])
        st = max(0.0, kill_out + 1.0 - getattr(a, "mus_in", 0.0))
        parts.append(f"afade=t=out:st={st:.3f}:d={max(1.0, mlen - st):.3f}")
    else:
        _, _, m0, md = end_fades(items, a, mlen + getattr(a, "mus_in", 0.0))
        parts.append(f"afade=t=out:st={max(0, m0 - getattr(a, 'mus_in', 0.0)):.3f}:d={md:.3f}")
    return ",".join(parts)


def slow_chain(it, i, W, H):
    """Slow fade on the finale ([sv{i}] -> [v{i}]): normal speed up to just after the last kill,
    then slower steps (motion-interpolated back to 60 fps) losing colour, a fade to black and a
    black hold while the music plays on. The interpolation runs at about 720p and is scaled back
    up: at full 1440p it took 140 s for 7 s of slow motion, at 720p about 35 s."""
    sl = it["slow"]
    k = min(1.0, (1280 * 720 / (W * H)) ** 0.5)
    iw, ih = int(W * k) // 2 * 2, int(H * k) // 2 * 2
    down = f"scale={iw}:{ih}," if k < 1 else ""
    up = f",scale={W}:{H}:flags=lanczos" if k < 1 else ""
    r0 = item_time(it, sl["r0"])
    segs = [(item_time(it, s0), item_time(it, s1), sp) for s0, s1, sp in sl["segs"]]
    pic_end = segs[-1][1] + sl["extra"]
    n = len(segs) + 1
    out = [f"[sv{i}]split={n}" + "".join(f"[sw{i}_{j}]" for j in range(n)),
           f"[sw{i}_0]trim=0:{r0:.3f},setpts=PTS-STARTPTS[sn{i}]"]
    for j, (s0, s1, sp) in enumerate(segs, 1):
        out.append(f"[sw{i}_{j}]trim={s0:.3f}:{s1:.3f},setpts=(PTS-STARTPTS)/{sp}[sp{i}_{j}]")
    out.append("".join(f"[sp{i}_{j}]" for j in range(1, n)) + f"concat=n={n - 1}:v=1:a=0,"
               f"{down}minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1{up},"
               f"setsar=1,settb=AVTB[ss{i}]")
    out.append(f"[sn{i}][ss{i}]concat=n=2:v=1:a=0,"
               f"eq=saturation='1-0.35*clip((t-{r0:.3f})/2,0,1)':eval=frame,"
               f"fade=t=out:st={max(r0, pic_end - 1.8):.3f}:d=1.8,"
               f"tpad=stop_mode=add:stop_duration={sl['black']:.3f}:color=black,"
               f"trim=0:{it['length']:.3f},setsar=1,fps=60,format=yuv420p,settb=AVTB[v{i}]")
    return ";".join(out)


def tease_chain(a, idx):
    """Teaser from input idx (already cut to the take): [tzv]/[tza] the take, [tzr]/[tzra] a fast
    rewind of it (glitchy picture, reversed sped-up sound)."""
    tz = a.tease["t1"] - a.tease["t0"]
    it, W, H = a.tease["item"], a.W, a.H
    rw = TEASE_RW
    norm = "setsar=1,fps=60,format=yuv420p,settb=AVTB"
    if a.format == "long" or it["h"] > it["w"]:
        frame = f"[{idx}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,{norm}[tzf]"
    else:
        frame = vertical(f"{idx}:v", "tzl", a.tease["layout"], "tzc", W, H) + f";[tzl]{norm}[tzf]"
    d = max(4, round(W / 120))
    out = [frame,
           f"[tzf]split[tzv0][tzr0]",
           f"[tzv0]trim=0:{tz:.3f},setpts=PTS-STARTPTS[tzv]",
           # few frames before reversing (reverse keeps every frame in memory)
           f"[tzr0]fps={60 * rw / tz:.4f},reverse,setpts=PTS*{rw / tz:.5f},fps=60,"
           f"rgbashift=rh=-{d}:bh={d},noise=alls=40:allf=t,eq=saturation=0.4,"
           f"trim=0:{rw:.3f},setpts=PTS-STARTPTS,{norm}[tzr]"]
    if it["has_audio"]:
        out += [f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asplit[tza0][tzra0]",
                f"[tza0]apad,atrim=0:{tz:.3f},afade=t=out:st={tz - 0.15:.3f}:d=0.15[tza]",
                f"[tzra0]areverse,atempo={min(100.0, tz / rw):.4f},apad,atrim=0:{rw:.3f},asetpts=N/SR/TB,"
                f"highpass=f=600,volume=0.8,afade=t=in:d=0.05[tzra]"]
    else:
        out += [f"anullsrc=r=48000:cl=stereo,atrim=0:{tz:.3f}[tza]",
                f"anullsrc=r=48000:cl=stereo,atrim=0:{rw:.3f}[tzra]"]
    return ";".join(out)


def build_graph(items, a, music_idx, music_info, total, tease_idx=None):
    W, H = a.W, a.H
    f = []
    for i, it in enumerate(items):
        sl = it.get("slow")
        norm = f"setsar=1,fps=60,format=yuv420p,settb=AVTB[{'sv' if sl else 'v'}{i}]"
        # kept parts of the clip (item time, 0 = it["in"]) when after-kill pauses were trimmed
        keep, p = [], 0.0
        for s0, s1 in it.get("skips", []):
            keep.append((p, s0 - it["in"]))
            p = s1 - it["in"]
        keep.append((p, it["span"]))
        if len(keep) > 1:
            nk = len(keep)
            f.append(f"[{i}:v]split={nk}" + "".join(f"[k{i}_{j}]" for j in range(nk)))
            for j, (t0, t1) in enumerate(keep):
                f.append(f"[k{i}_{j}]trim=start={t0:.3f}:end={t1:.3f},setpts=PTS-STARTPTS[kt{i}_{j}]")
            f.append("".join(f"[kt{i}_{j}]" for j in range(nk)) + f"concat=n={nk}:v=1:a=0[in{i}]")
            vin = f"in{i}"
        else:
            vin = f"{i}:v"

        to_item = lambda t: item_time(it, t)
        if a.format == "long" or it["h"] > it["w"]:
            # long video: fit into W x H; already-vertical clips (old shorts): fit as is
            f.append(f"[{vin}]scale={W}:{H}:force_original_aspect_ratio=decrease,"
                     f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,{norm}")
        else:
            kf = it.get("kf")
            spans = [(max(0.0, to_item(t0)), min(it["length"], to_item(t1)), lay)
                     for t0, t1, lay in layout_spans(it)
                     if t1 > it["in"] and t0 < it["in"] + it["span"] and to_item(t1) > max(0.0, to_item(t0))]
            if len({lay for _, _, lay in spans}) <= 1:
                f.append(vertical(vin, f"l{i}", spans[0][2] if spans else "crop", f"c{i}", W, H))
            else:
                # different framing per segment: split by time, frame each, join back
                n = len(spans)
                f.append(f"[{vin}]split={n}" + "".join(f"[s{i}_{j}]" for j in range(n)))
                for j, (t0, t1, lay) in enumerate(spans):
                    f.append(f"[s{i}_{j}]trim=start={t0:.3f}:end={t1:.3f},setpts=PTS-STARTPTS[t{i}_{j}]")
                    f.append(vertical(f"t{i}_{j}", f"p{i}_{j}", lay, f"c{i}_{j}", W, H))
                f.append("".join(f"[p{i}_{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=0[l{i}]")
            if kf:
                import kf_rows
                # rows only over the normal 4:5 crop; hidden while the framing is blur / center
                # (vertical() treats any layout it doesn't know as crop)
                crop_spans = [(t0, t1) for t0, t1, lay in spans if FG.get(lay, FG["crop"]) == FG["crop"]] \
                    if spans else None
                if crop_spans is not None and len(crop_spans) == len(spans):
                    crop_spans = None                      # all crop: always shown
                if crop_spans == []:                       # never in the crop: no rows (input left unused)
                    f.append(f"[l{i}]{norm}")
                else:
                    lines, lab = kf_rows.overlay_chain(f"l{i}", f"{kf['idx']}:v", kf["top"], kf["rows"], f"k{i}",
                                                       shown=crop_spans)
                    f += lines
                    f.append(f"[{lab}]{norm}")
            else:
                f.append(f"[l{i}]{norm}")
        if sl:
            f.append(slow_chain(it, i, W, H))
        if it["has_audio"]:
            ain = f"{i}:a"
            if len(keep) > 1:
                nk = len(keep)
                f.append(f"[{i}:a]asplit={nk}" + "".join(f"[ka{i}_{j}]" for j in range(nk)))
                for j, (t0, t1) in enumerate(keep):
                    # 30 ms fades so the joins don't click
                    f.append(f"[ka{i}_{j}]atrim=start={t0:.3f}:end={t1:.3f},asetpts=PTS-STARTPTS,"
                             f"afade=t=in:d=0.03,afade=t=out:st={max(0.0, t1 - t0 - 0.03):.3f}:d=0.03[kat{i}_{j}]")
                f.append("".join(f"[kat{i}_{j}]" for j in range(nk)) + f"concat=n={nk}:v=0:a=1[ain{i}]")
                ain = f"ain{i}"
            # slow fade: the game sound keeps normal speed and fades out soon after the last kill
            fo = (f"afade=t=out:st={item_time(it, sl['kill']) + 0.6:.3f}:d=2.4," if sl else "")
            f.append(f"[{ain}]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"{fo}apad,atrim=0:{it['length']:.3f}[a{i}]")
        else:
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{it['length']:.3f}[a{i}]")
    v, au, length = "v0", "a0", items[0]["length"]
    for i in range(1, len(items)):
        it = items[i]
        off = length - it["fade"]
        f.append(f"[{v}][v{i}]xfade=transition={it['transition']}:duration={it['fade']:.3f}:offset={off:.3f}[vx{i}]")
        f.append(f"[{au}][a{i}]acrossfade=d={it['fade']:.3f}:c1=tri:c2=tri[ax{i}]")
        v, au = f"vx{i}", f"ax{i}"
        length = off + it["length"]

    pre = getattr(a, "pre", 0.0)
    if getattr(a, "tease", None) and tease_idx is not None:
        f.append(tease_chain(a, tease_idx))
        f.append(f"[tzv][tzr][{v}]concat=n=3:v=1:a=0[vt]")
        f.append(f"[tza][tzra][{au}]concat=n=3:v=0:a=1[at]")
        v, au = "vt", "at"

    # effects on the action moments (output time)
    beats_p = getattr(a, "period", 0.5)
    fx = kill_fx(items, a, beats_p) if a.style != "clean" else []
    for x in fx:
        x["t"] += pre
    moments = [x["t"] for x in fx]
    vchain = f"[{v}]"
    post = []
    if a.style in GRADE:
        post.append(GRADE[a.style])
    pz = [x for x in fx if x["punch"] > 0] if a.punch else []
    if pz:
        # zoompan keeps the frame size fixed (a per-frame scale makes later filters reinit)
        terms = "+".join(f"{x['punch']:.3f}*exp(-9*(it-{x['t']:.3f}))*between(it,{x['t']:.3f},{x['t'] + 0.6:.3f})"
                         for x in pz)
        sh = [x["t"] for x in pz if x["shake"]]
        shx = "".join(f"+iw*0.012*sin(it*73)*exp(-10*(it-{m:.3f}))*between(it,{m:.3f},{m + 0.35:.3f})" for m in sh)
        shy = "".join(f"+ih*0.010*cos(it*61)*exp(-10*(it-{m:.3f}))*between(it,{m:.3f},{m + 0.35:.3f})" for m in sh)
        post.append(f"zoompan=z='1+{terms}':x='iw/2-iw/zoom/2{shx}':y='ih/2-ih/zoom/2{shy}':d=1:s={W}x{H}:fps=60")
    rg = [x["t"] for x in fx if x["rgb"]]
    if rg:
        d = max(4, round(W / 120))
        en = "+".join(f"between(t,{m:.3f},{m + 0.12:.3f})" for m in rg)
        post.append(f"rgbashift=rh=-{d}:bh={d}:enable='{en}'")
    fl = [x["t"] for x in fx if x["flash"]] if a.flash else []
    if fl:
        en1 = "+".join(f"between(t,{m:.3f},{m + 0.05:.3f})" for m in fl)
        en2 = "+".join(f"between(t,{m + 0.05:.3f},{m + 0.13:.3f})" for m in fl)
        post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.35:t=fill:enable='{en1}'")
        post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.15:t=fill:enable='{en2}'")
    v0, vd, _, _ = end_fades(items, a, total)
    post.append(f"fade=t=in:st=0:d=0.4,fade=t=out:st={v0:.3f}:d={vd:.3f},format=yuv420p")
    f.append(vchain + ",".join(post) + "[vout]")

    gfade = f",afade=t=out:st={v0:.3f}:d={vd:.3f}" if getattr(a, "outro_res", "none") == "fade" else ""
    f.append(f"[{au}]volume={a.game_volume}{gfade}[game]")
    if music_idx is None:
        f.append(f"[game]afade=t=in:d=0.3,afade=t=out:st={v0:.3f}:d={vd:.3f},"
                 f"loudnorm=I={a.lufs}:TP=-1.5:LRA=11,aresample=48000[aout]")
    else:
        ms = music_info["start"]
        loop_samples = int((music_info["length"] - ms) * 48000)
        mi = getattr(a, "mus_in", 0.0)
        mlen = total - mi                                  # music time = output time - mi
        f.append(f"[{music_idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                 f"atrim=start={ms:.3f},asetpts=N/SR/TB,aloop=loop=-1:size={loop_samples},"
                 f"atrim=0:{mlen:.3f},asetpts=N/SR/TB,volume={a.music_volume}dB,"
                 f"{music_shape(items, a, mlen)}[mus0]")
        f.append(f"[mus0]adelay={int(round(mi * 1000))}:all=1[mus]" if mi > 0.001 else "[mus0]anull[mus]")
        if a.duck and a.game_volume > 0:
            f.append("[game]asplit[g1][g2]")
            f.append("[mus][g2]sidechaincompress=threshold=0.035:ratio=6:attack=10:release=300:makeup=1[mduck]")
            f.append("[g1][mduck]amix=inputs=2:normalize=0:duration=longest[mix]")
        else:
            f.append("[game][mus]amix=inputs=2:normalize=0:duration=longest[mix]")
        f.append(f"[mix]atrim=0:{total:.3f},loudnorm=I={a.lufs}:TP=-1.5:LRA=11,aresample=48000[aout]")
    return ";".join(f), moments


def loudness(path, start=None, dur=None):
    """Integrated loudness (LUFS) of a file's audio, or of start..start+dur."""
    cmd = [FFMPEG, "-hide_banner", "-nostats"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}"]
    cmd += ["-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True, errors="replace").stderr
    vals = [ln.split("I:")[1].split("LUFS")[0] for ln in err.splitlines() if ln.strip().startswith("I:")]
    try:
        v = float(vals[-1])
    except (IndexError, ValueError):
        return None
    return v if v > -70 else None


def free_name(out):
    out, n = Path(out), 2
    cand = out
    while cand.exists() or cand.with_suffix(".json").exists():
        cand = out.with_name(f"{out.stem} ({n}){out.suffix}")
        n += 1
    return cand


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("clips", nargs="*")
    ap.add_argument("--folder")
    ap.add_argument("--order", choices=["smart", "time", "score", "given"])
    ap.add_argument("--music")
    ap.add_argument("--music-start", type=float)
    ap.add_argument("--fit-music", action="store_true",
                    help="reorder the shorts so their kills land on the beats, the busiest shorts on the loud "
                         "parts and multi-kills on the drops (needs --music)")
    ap.add_argument("--keep-ends", action="store_true", help="with --fit-music: keep the first and last short in place")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--format", choices=["short", "long"], default="short")
    ap.add_argument("--size", help="long format output size (default 1920x1080, 2560x1440 with --hq)")
    ap.add_argument("--hq", action="store_true",
                    help="1440p output (Shorts 1440x2560, long 2560x1440): YouTube gives 1440p+ "
                         "uploads a higher-quality encode")
    ap.add_argument("--style", choices=STYLES, default="auto")
    ap.add_argument("--intro", choices=INTROS, default="none")
    ap.add_argument("--outro", choices=OUTROS, default="none")
    ap.add_argument("--history", help="folder of merged videos whose recent openings/endings get less chance "
                                      "under auto (default: the output folder)")
    ap.add_argument("--killfeed", type=float, nargs="?", const=0.95, default=0.0,
                    help="Shorts: stack the user's kill-feed entries under the top HUD, one per kill, kept "
                         "until the clip ends; the value is their size vs the gameplay (default 0.95; CS2 and Valorant)")
    ap.add_argument("--transition")
    ap.add_argument("--no-clock", dest="clock", action="store_false",
                    help="story style: no raid clock in the corner after a long skip")
    ap.add_argument("--no-trim", dest="trim", action="store_false")
    ap.add_argument("--no-sync", dest="sync", action="store_false")
    ap.add_argument("--no-punch", dest="punch", action="store_false")
    ap.add_argument("--no-flash", dest="flash", action="store_false")
    ap.add_argument("--no-duck", dest="duck", action="store_false")
    ap.add_argument("--lead", type=float, default=3.0)
    ap.add_argument("--tail", type=float, default=4.0,
                    help="max seconds kept after the last kill (clips have kill_tail_seconds = 4)")
    ap.add_argument("--min-tail", type=float, default=1.5,
                    help="after-kill pauses may be trimmed down to this, only to land a cut on a beat")
    ap.add_argument("--max-length", type=float)
    ap.add_argument("--music-volume", type=float, default=-12.0)
    ap.add_argument("--game-volume", type=float, default=1.0)
    ap.add_argument("--music-level", type=float,
                    help="music loudness relative to the gameplay in dB (measured; overrides --music-volume)")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--plan-json", help="with --dry-run: also write the edit plan as JSON to this file")
    return ap


def prepare_item(it, tmp, detector=True):
    """Probe a clip and find its action/death times (clips.json events, the Valorant kill
    detector, or loudness peaks). detector=False skips the slow kill-feed scan."""
    it["dur"], it["has_audio"], it["w"], it["h"] = probe(it["file"], size=True)
    found, how = None, None
    steps = [(lambda: actions_from_events(it), "events")]
    if detector:
        steps.append((lambda: actions_from_valorant(it, tmp), "valorant kill feed"))
    steps.append((lambda: actions_from_audio(it["file"], it["dur"]) if it["has_audio"] else ([], []),
                  "loudness peaks"))
    for fn, name in steps:
        found = fn()
        if found is not None and (found[0] or found[1] or name == "loudness peaks"):
            how = name
            break
    it["actions"], it["deaths"], it["actions_from"] = found[0], found[1], how
    it["fire"] = fires_from_events(it)
    return it


def fire_in(it, lead):
    """Where a trimmed clip starts: lead s before the first action, or earlier when the
    gunfight before it (a "fire" event: the user's first shot) started sooner."""
    lo = min(it["actions"])
    fs = [f for f in it.get("fire", []) if f <= lo]
    return max(0.0, min([lo - lead] + [f - FIRE_PRE for f in fs]))


def main():
    a = build_parser().parse_args()

    if a.format == "short":
        a.W, a.H = (1440, 2560) if a.hq else (1080, 1920)
        if a.max_length is None:
            a.max_length = SHORTS_MAX
    else:
        a.W, a.H = (int(x) for x in (a.size or ("2560x1440" if a.hq else "1920x1080")).lower().split("x"))
    # 12 Mb/s at 1080p, scaled with the pixel count (about 21 Mb/s at 1440p)
    a.mbps = max(12, round(12 * a.W * a.H / (1920 * 1080)))
    items = load_items(a)
    if a.style == "story" or (len(items) == 1 and ((items[0].get("meta") or {}).get("type") == "raid")):
        import story_merge
        for it in items:
            if not it["file"].exists():
                sys.exit(f"missing clip: {it['file']}")
        story_merge.run(a, items, seg_positions, probe, loudness, free_name)
        return
    if len(items) < 2:
        sys.exit("need at least 2 clips")
    tmp = tempfile.mkdtemp(prefix="merge_")
    for it in items:
        if not it["file"].exists():
            sys.exit(f"missing clip: {it['file']}")
        prepare_item(it, tmp)
        print(f"  {it['file'].name}: {len(it['actions'])} actions, {len(it['deaths'])} deaths ({it['actions_from']})")

    order = a.order or ("smart" if all(it.get("meta") and it["meta"].get("score") is not None
                                       for it in items) else "given")
    if order == "smart":
        items = smart_order(items)
    elif order == "score":
        items.sort(key=lambda it: -(it.get("meta") or {}).get("score", 0))
    elif order == "time":
        items.sort(key=lambda it: min(s["start"] for s in (it.get("meta") or {}).get("segments", [{"start": 0}])))

    music = None
    if a.music:
        p = Path(a.music)
        tracks = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.suffix.lower() in MUSIC_EXT)
        if not tracks:
            sys.exit(f"no music in {p}")
        music = random.Random(a.seed).choice(tracks)
    minfo = analyse_music(music) if music else None
    sections = (music_sections(music, minfo) if minfo and (a.style in SMART or a.intro == "auto" or a.outro == "auto"
                                                            or a.fit_music) else None)
    # the opening is fixed before the length loop (it depends on the opener, the finale and
    # where the music starts); a cold open always plays the song from its own beginning
    a.history = load_history(a.history or Path(a.out).parent) if "auto" in (a.intro, a.outro) else []
    given = list(items)
    fit = None
    if a.fit_music and minfo and len(items) >= 3:
        items, fb, fa = fit_order(items, a, minfo, sections, keep_ends=a.keep_ends)
        part = lambda r: {"score": r[0], **r[1], "length": r[2], "intro": r[3]}
        fit = {"before": part(fb), "after": part(fa), "keep_ends": a.keep_ends,
               "order": [next(i for i, g in enumerate(given) if g is it) for it in items]}
    a.intro_res = resolve_intro(items, a, a.music_start if a.music_start is not None else
                                (minfo["start"] if minfo else 0.0), sections, bool(minfo))
    if minfo and a.music_start is not None and a.intro_res != "cold":
        minfo["start"] = a.music_start
    if minfo:
        print(f"  music: {music.name}  {minfo['bpm']:.1f} BPM, starts at {minfo['start']:.2f}s")
    if a.intro != "none" or a.outro != "none":
        print(f"  opening: {a.intro_res}{' (auto)' if a.intro == 'auto' else ''}")
    # the music map: the mixed styles pick transitions from it, the auto ending reads the energy
    # at the last kill (the other styles never look at it)
    a.mmap = {"s": sections, "start": minfo["start"]} if minfo and sections else None
    a.period = minfo["period"] if minfo else 0.5

    while True:
        rough = sum(it["dur"] for it in items) + 10
        grid = beat_grid(minfo, minfo["start"], rough) if (minfo and a.sync) else None
        total = plan(items, a, grid)
        if not a.max_length or total <= a.max_length or len(items) <= 2:
            break
        if a.tail > a.min_tail + 0.01:              # shorter after-kill pauses before dropping clips
            a.tail = max(a.min_tail, a.tail - 1.0)
            print(f"  over {a.max_length:.0f}s ({total:.1f}s): after-kill pauses now at most {a.tail:.1f}s")
            continue
        drop = min((it for it in items[1:-1]) if len(items) > 2 else items,
                   key=lambda it: (it.get("meta") or {}).get("score", 0))
        print(f"  over {a.max_length:.0f}s ({total:.1f}s): dropping {drop['file'].name}")
        items.remove(drop)

    pre = a.pre
    print(f"\nplan ({total:.1f}s):")
    if a.tease:
        print(f"  {0:6.2f}s  [teaser]  {a.tease['item']['file'].name}  {a.tease['t0']:.2f}-{a.tease['t1']:.2f}"
              f" + {TEASE_RW:.1f}s rewind")
    for it in items:
        tr = f"{it['transition']} {it['fade']:.2f}s" if it["transition"] else "fade in"
        beat = f" cut on beat {it['cut_on_beat']:.2f}" if it.get("cut_on_beat") is not None else ""
        slow = (f"  slow fade from {it['slow']['r0']:.2f} (+{it['slow']['extra'] + it['slow']['black']:.1f}s)"
                if it.get("slow") else "")
        print(f"  {it['start'] + pre:6.2f}s  [{tr}]  {it['file'].name}  in {it['in']:.2f} out {it['out']:.2f}{beat}{slow}")
    if minfo and a.mus_in > 0:
        print(f"  music comes in at {a.mus_in:.2f}s")
    if a.outro != "none":
        if a.history:
            print("  recent merges: " + ", ".join(f"{h['intro'] or '-'}/{h['outro'] or '-'}" for h in a.history))
        for nm, odds in (("opening", getattr(a, "intro_odds", {})), ("ending", getattr(a, "outro_odds", {}))):
            if odds:
                print(f"  {nm} chances: " + ", ".join(f"{k} {v:.0%}" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])))
        print(f"  ending: {a.outro_res}{' (auto)' if a.outro == 'auto' else ''}"
              f"{f', music energy at the last kill {a.outro_pct:.0%}' if getattr(a, 'outro_pct', None) is not None else ''}")
    bookends = {"intro": a.intro_res, "intro_asked": a.intro, "outro": a.outro_res, "outro_asked": a.outro,
                "intro_odds": {k: round(v, 2) for k, v in (getattr(a, "intro_odds", None) or {}).items()},
                "outro_odds": {k: round(v, 2) for k, v in (getattr(a, "outro_odds", None) or {}).items()},
                "music_in": round(a.mus_in, 2),
                "teaser": ({"file": str(a.tease["item"]["file"]), "in": a.tease["t0"], "out": a.tease["t1"]}
                           if a.tease else None)}
    if a.dry_run:
        if a.plan_json:
            Path(a.plan_json).write_text(json.dumps({
                "length": round(total, 2), "order": order, "music": str(music) if music else None,
                "bpm": round(minfo["bpm"], 1) if minfo else None,
                "music_start": round(minfo["start"], 3) if minfo else None, **bookends,
                "clips": [{"file": str(it["file"]), "starts_at": round(it["start"] + pre, 2), "in": round(it["in"], 2),
                           "out": round(it["out"], 2), "transition_in": it["transition"],
                           "family": it.get("family"), "actions_from": it["actions_from"],
                           "was": next(i for i, g in enumerate(given) if g is it)} for it in items],
                "fit": fit},
                indent=1, ensure_ascii=False), encoding="utf-8")
        return

    cmd = [FFMPEG, "-v", "error", "-y"]
    for it in items:
        cmd += ["-ss", f"{it['in']:.3f}", "-t", f"{it['span']:.3f}", "-i", str(it["file"])]
    midx = None
    if music:
        midx = len(items)
        cmd += ["-i", str(music)]
    if music and a.music_level is not None:
        # set the music relative to how loud the gameplay actually is, so a loudly
        # mastered track doesn't drown the game (tracks differ by 10 dB or more)
        ml = loudness(music)
        parts = [(loudness(it["file"], it["in"], it["span"]), it["length"]) for it in items if it["has_audio"]]
        parts = [(l, d) for l, d in parts if l is not None]
        if ml is not None and parts and a.game_volume > 0:
            energy = sum(10 ** (l / 10) * d for l, d in parts) / sum(d for _, d in parts)
            gl = 10 * np.log10(energy) + 20 * np.log10(a.game_volume)
            a.music_volume = round(gl + a.music_level - ml, 1)
            print(f"  loudness: game {gl:.1f} LUFS, music {ml:.1f} LUFS -> music gain {a.music_volume:+.1f} dB "
                  f"(music {a.music_level:+.1f} dB vs game)")
        elif ml is not None:
            a.music_volume = round(a.lufs - ml, 1)
    tidx = None
    if a.tease:
        tidx = len(items) + (1 if music else 0)
        cmd += ["-ss", f"{a.tease['t0']:.3f}", "-t", f"{a.tease['t1'] - a.tease['t0']:.3f}",
                "-i", str(a.tease["item"]["file"])]
    if a.killfeed and a.format != "long":
        nin = len(items) + (1 if music else 0) + (1 if a.tease else 0)
        for i, it in enumerate(items):
            it.pop("kf", None)
            if it["h"] > it["w"]:
                continue
            png = Path(tmp) / f"kf{i}.png"
            res = killfeed_stack(it, lambda t, it=it: item_time(it, t), a.W, a.H, a.killfeed, png)
            if res:
                it["kf"] = {"idx": nin, "top": res[0], "rows": res[1]}
                cmd += ["-framerate", "60", "-loop", "1", "-t", f"{it['length'] + 1:.3f}", "-i", str(png)]
                nin += 1
                print(f"  kill feed: {Path(it['file']).name}: {len(res[1])} of {len(it['actions'])} kills")
    fc, moments = build_graph(items, a, midx, minfo, total, tidx)
    out = free_name(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")  # renamed to out only when ffmpeg finished
    fcfile = Path(tmp) / "graph.txt"
    fcfile.write_text(fc, encoding="utf-8")
    # "-/filter_complex <file>" reads the graph from a file (ffmpeg 7+; graphs get long)
    cmd += ["-/filter_complex", str(fcfile), "-map", "[vout]", "-map", "[aout]",
            "-t", f"{total:.3f}", *encoder_args(a.mbps),
            "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", "-f", "mp4", str(part)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        part.unlink(missing_ok=True)
        sys.exit(f"ffmpeg failed:\n{r.stderr[-3000:]}")

    part.replace(out)
    actual, _ = probe(out)
    side = {"out": str(out), "length": round(actual, 2), "style": a.style, "order": order,
            "music": str(music) if music else None,
            "bpm": round(minfo["bpm"], 1) if minfo else None,
            "music_start": round(minfo["start"], 2) if minfo else None, **bookends,
            "action_moments": [round(m, 2) for m in moments],
            "clips": [{"file": str(it["file"]), "starts_at": round(it["start"] + pre, 2),
                       "in": round(it["in"], 2), "out": round(it["out"], 2),
                       "transition_in": it["transition"], "family": it.get("family"), "fade": round(it["fade"], 2),
                       "cut_on_beat": it.get("cut_on_beat") is not None,
                       "trimmed_pauses": [[round(x, 2) for x in sk] for sk in it.get("skips", [])],
                       "actions": [round(t, 2) for t in it["actions"]], "actions_from": it["actions_from"],
                       "score": (it.get("meta") or {}).get("score")} for it in items]}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nmerged {len(items)} clips -> {out}  planned {total:.1f}s, actual {actual:.1f}s")
    if a.format == "short" and actual > SHORTS_MAX:
        print(f"note: {actual:.0f}s is over the {SHORTS_MAX:.0f}s Shorts limit (use --max-length 180)")


if __name__ == "__main__":
    main()
