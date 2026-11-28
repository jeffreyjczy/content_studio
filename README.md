# highlight_studio

A pipeline that turns gameplay recordings into highlight shorts, merges them into music-synced videos, and uploads them to YouTube, with a Windows desktop app (**Highlight Studio**) on top. To build the installer and share it, see [`docs/PUBLISHING.md`](docs/PUBLISHING.md).

## How it works
1. **Recordings** (NVIDIA App or AMD Adrenalin) land in the recordings folder (`<recordings>\<Game>\`, set in Settings).
2. A **Claude Code agent** (`highlight-maker`) follows [`PROCEDURE.md`](PROCEDURE.md) and the game's playbook in [`games/`](games/) to find the best moments. It uses the helper scripts below and writes lossless clips plus `clips.json` to `<highlights>\<Game>\<recording>\`.
3. **`merge_highlights.py`** edits chosen clips into a montage. The montage has beat-synced cuts, tight trims around kills, transitions, and a sound mix. It comes out as a vertical Short or a long horizontal video.
4. **Highlight Studio** does all of the above from one window.

## Highlight Studio (`studio/`)
A pywebview (Edge WebView2) app with a Python backend and a plain HTML/CSS/JS UI.

| Page | What it does |
|---|---|
| Footage | Recordings grouped by game, with thumbnails, hover scrub, details, Make highlights (one `claude -p --agent highlight-maker` run per recording) and Delete (Recycle Bin) |
| Shorts | Clips grouped by game and recording, a player, the YouTube text, and a drag-to-order merge queue with cut preview and sound mix presets |
| Merged | Merged videos, a YouTube description builder and **Upload to YouTube** (official Data API, private by default) |
| Music | Library with credit lines, NCS search and preview (downloads are done by the user in the browser), a link checker and import |
| Settings | Claude account status, game playbook viewer, YouTube connection, folders and theme |

Claude runs use the account signed in to the Claude Code CLI. No API key is used.

## Scripts
| File | Purpose |
|---|---|
| `ledger.py` | The source of truth for what's processed, and the only path to delete or recycle originals |
| `sheets.py` | Contact sheets of keyframes (overview or around fights) |
| `transcribe.py` | Mic transcript (faster-whisper, CPU) |
| `render_clip.py` | Lossless clip cutting from a plan, with check images |
| `valorant_killfeed.py`, `valorant_plan.py` | Scripted Valorant kill, round and match detection, and clip planning |
| `cs2_killfeed.py`, `cs2_plan.py` | The same for Counter-Strike 2 (the planner reuses `valorant_plan.py` with a CS2 profile) |
| `merge_highlights.py` | Montage editor (Shorts or long) |

## Setup (Windows)
- Python 3.13 and ffmpeg (bundled in the installed app; from source: on PATH or a winget Gyan.FFmpeg install, see `paths.py`).
- [Claude Code](https://claude.com/claude-code), with an Anthropic API key or a Claude sign-in (Settings → AI). The `highlight-maker` agent ships in `agent/` and is passed to Claude Code per run; nothing goes into `~/.claude`.
- From source: `python -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`. The installer (`tools\build.ps1`) bundles all of this.
- Desktop shortcut (from source): `powershell -File studio\install_shortcut.ps1`.
- YouTube upload: users click Sign in with Google (the app's own OAuth client, `studio\youtube_client.json`, see `docs/PUBLISHING.md`). Advanced: your own Google Cloud client file.

## Privacy
No credentials are stored in this repository. The YouTube sign-in token and OAuth client file live only in `%LOCALAPPDATA%\HighlightStudio\youtube\` on the user's PC. [`docs/`](docs/) holds the app's home page and privacy policy for the Google consent screen, served by GitHub Pages at https://jeffreyjczy.github.io/highlight_studio/.
