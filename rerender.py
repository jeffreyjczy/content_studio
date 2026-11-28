"""Re-cut existing highlight clips from their recordings, keeping everything else.

For each clips folder whose recording is still on disk:
  - every clip listed in clips.json that is still in the folder is cut again from the
    recording with the same segments, under the SAME file name, so favorites, usage history,
    scores, titles and the .txt sidecar stay attached. The old file goes to the Recycle Bin.
  - entries whose clip file is gone (removed by you) are dropped from clips.json.
  - clips.json gets clip_start / clip_end on every segment (real cut positions, used by
    merge_highlights.py for exact pause trims) and is backed up first as clips.json.bak-<time>.
Numbered .mp4 files in the folder that clips.json doesn't list are left alone (reported).

Usage:
  python rerender.py --dry-run                 show what would happen, for every folder in the ledger
  python rerender.py                           do it
  python rerender.py "E:\\Highlights\\...\\<recording>"   one folder only
"""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from render_clip import probe_video, probe_out, render, verify   # noqa: E402
from ledger import recycle                                         # noqa: E402

from ledger import LEDGER_PATH as LEDGER  # noqa: E402


def folders_from_ledger():
    rec = json.loads(LEDGER.read_text(encoding="utf-8")).get("recordings", {})
    return [Path(e["clips_dir"]) for e in rec.values() if e.get("clips_dir")]


def refresh(folder, dry):
    manifest = folder / "clips.json"
    if not manifest.exists():
        print(f"skip  {folder.name}: no clips.json")
        return 0
    data = json.loads(manifest.read_text(encoding="utf-8"))
    src = Path(data.get("source", ""))
    if not src.exists():
        print(f"skip  {folder.name}: recording gone ({src.name})")
        return 0
    clips = data.get("clips", [])
    keep = [c for c in clips if (folder / c["file"]).exists()]
    dropped = [c["file"] for c in clips if not (folder / c["file"]).exists()]
    listed = {c["file"] for c in clips}
    unlisted = sorted(f.name for f in folder.glob("*.mp4") if f.name not in listed)
    print(f"\n== {folder.name}: re-cut {len(keep)}, drop {len(dropped)} removed entr"
          f"{'y' if len(dropped) == 1 else 'ies'}" + (f", {len(unlisted)} unlisted file(s) left alone" if unlisted else ""))
    for f in dropped:
        print(f"   drop  {f}")
    for f in unlisted:
        print(f"   unlisted (untouched)  {f}")
    if dry:
        return 0

    info = probe_video(str(src))
    mic = data.get("mic_track")
    shutil.copy2(manifest, manifest.with_name(f"clips.json.bak-{time.strftime('%Y%m%d-%H%M%S')}"))
    failed = 0
    for c in keep:
        dst = folder / c["file"]
        tmp = folder / f"_rerender_{dst.name}"
        try:
            actual, mode = render(str(src), tmp, c["segments"], mic, info)
            probs = verify(tmp, actual, info, mode)
        except Exception as e:
            probs = [str(e)]
        if probs:
            failed += 1
            print(f"   FAILED {dst.name}: {'; '.join(probs)}  (original kept)")
            tmp.unlink(missing_ok=True)
            continue
        if not recycle(dst):
            failed += 1
            print(f"   FAILED {dst.name}: couldn't move the old file to the Recycle Bin (original kept)")
            tmp.unlink(missing_ok=True)
            continue
        tmp.rename(dst)
        p = probe_out(dst)
        c["segments"], c["encoding"] = actual, mode
        c["length"] = round(p["duration"], 2) if p else c.get("length")
        print(f"   ok  {dst.name}  {c['length']}s  {mode}")
    data["clips"] = keep
    manifest.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    folders = [Path(f) for f in a.folders] or folders_from_ledger()
    failed = sum(refresh(f, a.dry_run) for f in folders)
    if failed:
        sys.exit(f"\n{failed} clip(s) FAILED (their originals were kept)")


if __name__ == "__main__":
    main()
