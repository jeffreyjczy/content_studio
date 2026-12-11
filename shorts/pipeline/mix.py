"""Final audio pass: optional music ducked under the voice, then loudness to -14 LUFS (YouTube's
playback level). The video stream is copied untouched.

    python pipeline/mix.py <rendered.mp4> <final.mp4> [--music track.mp3] [--music-db -18] [--music-start 0]

Remotion renders the picture with the voice-over on it (so captions and voice stay in sync);
this adds the music bed the way Highlight Studio does: sidechain ducking (music dips while the
voice speaks), a short fade in/out, loudnorm. Writes <final>.part, renamed when ffmpeg finishes.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ss_paths as paths  # noqa: E402


def duration(p):
    r = subprocess.run([paths.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(p)],
                       capture_output=True, text=True, creationflags=paths.NO_WINDOW)
    return float(json.loads(r.stdout)["format"]["duration"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--music")
    ap.add_argument("--music-db", type=float, default=-18.0, help="music level before ducking (dB)")
    ap.add_argument("--music-start", type=float, default=0.0, help="start this many seconds into the track")
    a = ap.parse_args()
    d = duration(a.src)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    cmd = [paths.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", a.src]
    fade_out = max(0.0, d - 1.5)
    if a.music:
        cmd += ["-stream_loop", "-1", "-ss", str(a.music_start), "-i", a.music]
        graph = (f"[0:a]aresample=48000,asplit=2[v][key];"
                 f"[1:a]aresample=48000,volume={a.music_db}dB,afade=t=in:d=1.2,afade=t=out:st={fade_out:.2f}:d=1.5,atrim=0:{d:.3f}[m];"
                 f"[m][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[mduck];"
                 f"[v][mduck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    else:
        graph = "[0:a]aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    cmd += ["-filter_complex", graph, "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-ar", "48000", "-movflags", "+faststart", "-f", "mp4", str(part)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=paths.NO_WINDOW)
    if r.returncode != 0:
        part.unlink(missing_ok=True)
        sys.exit(f"ffmpeg failed: {r.stderr.strip()[-800:]}")
    os.replace(part, out)
    print(json.dumps({"out": str(out), "duration": round(d, 2), "music": bool(a.music)}))


if __name__ == "__main__":
    main()
