"""Turn cs2_killfeed.py output into a render plan (plan.json for render_clip.py).

Same cut rules and scores as valorant_plan.py (see games/Counter-Strike 2.md), with CS2
titles and hashtags:
  - one clip per life with kills; kills more than 10 s apart become separate segments
  - start 6 s before the first kill, 3 s before later segments
  - end kill_tail_seconds after the last kill; if the user dies within 5 s, end just before
    the death (never shown); if ROUND WON comes within 5 s, end 2 s after it
  - 3+ kills: the last 2.5 s get "layout": "blur" (ignored by the merger since 2026-12-11: Shorts stay on the crop)
  - a kill up to 15 s after the user's death (grenade, molotov) is skipped: the view is
    spectating by then
Assists and team kills from the detector are never clipped.

Usage:
  python cs2_plan.py <recording> <kills.json> <plan.json> [--match "1=Dust II" ...] [--out-dir DIR]

Without --match, titles say "in Match N" instead of the map. The script prints, per match,
a sheet window for reading the map and one for the end screens (K-D-A cross-check).
"""
import sys

from valorant_plan import main

if __name__ == "__main__":
    sys.exit(main("cs2", __doc__))
