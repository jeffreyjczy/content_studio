# content_studio

**Content Studio** is one Windows desktop app for every YouTube channel:

- **Gameplay highlight channels** (e.g. Dispointor): recordings → highlight clips → music-synced Shorts and 16:9 videos → YouTube.
- **AI-made Shorts channels** (e.g. a coding channel): titles → a Claude agent writes, voices, animates and renders each short → YouTube, Facebook and Instagram.

The top bar's channel picker switches channels. Each channel has its own colour, pages and jobs. Jobs keep running when you switch, so you can merge on one channel while another renders. Each Jobs panel lists its own channel's jobs, then **Other channels**.

## Folders
| Folder | What |
|---|---|
| `app/` | The desktop app: `main.py` (window), `shell.py` (channels, shared jobs, one API for both sides), `ui/` (shared shell: channel picker, colours), `make_icon.py`, `install_shortcut.ps1` |
| `app/highlights/` | Highlights side: backend (`api.py`, `jobs.py`, `library.py`, `music.py`, `recorder.py`, `thumbs.py`, `youtube.py`, …) and its UI in `ui/` |
| `app/shorts/` | Shorts side: backend (`api.py`, `jobs.py`, `titles.py`, `series.py`, `problems.py`, `publish/`) and its UI in `ui/` |
| `highlights/` | Highlight pipeline: `PROCEDURE.md`, game playbooks in `games/` and `cards/`, detectors and planners, `merge_highlights.py`, `autofill.py`, `ledger.py`, `paths.py` |
| `shorts/` | Shorts pipeline: `pipeline/` (TTS, word timing, mix, checks), `render/` (Remotion renderer), `ss_paths.py` |
| `channels/` | One folder per channel: `channel.json` (`type`: `highlights` or `shorts`, name, accent colour, voice…). Shorts channels also have a `PLAYBOOK.md` and `LESSONS.md`. New shorts channels start from `channels/_templates/` |
| `agents/` | The Claude Code agents the app runs: `highlight-maker.md` and `shorts-maker.md`. Their paths are filled in per run, so nothing goes into `~/.claude` |
| `docs/` | `PUBLISHING.md` (installer), `SHORTS_SETUP.md` (Gemini, Meta, R2 setup), and the GitHub Pages home and privacy pages |
| `tools/` | Installer build (`build.ps1`, `installer.iss`) |

App data lives in `%LOCALAPPDATA%\ContentStudio\`:
- `app.json`: the current channel, theme and window;
- `highlights\`: settings, jobs, logs, usage, thumbnails, YouTube token;
- `shorts\`: settings, titles, series, jobs, logs, publish tokens;
- `webview\`.

## How the highlights side works
1. **Recordings** (NVIDIA App or AMD Adrenalin) land in `<recordings>\<Game>\`.
2. The **`highlight-maker` agent** follows `highlights/PROCEDURE.md` and the game's playbook. It writes lossless clips plus `clips.json` to `<highlights>\<Game>\<recording>\`.
3. **`merge_highlights.py`** makes beat-synced montages: a vertical Short or a long 16:9 video.

The pages are Footage, Shorts, Merged, Music and Settings.

## How the shorts side works
1. You add titles, or ask Claude for ideas or a whole series.
2. **Make** starts one `shorts-maker` agent per title. The agent follows the channel's `PLAYBOOK.md`:
   - writes the script;
   - voices it with Gemini TTS;
   - times the words;
   - plans and renders the animated teaching scenes (`shorts/render/src/scenes/edu/`) with Remotion;
   - mixes the audio to -14 LUFS;
   - makes the thumbnail and the upload text;
   - runs `shorts/pipeline/check.py`.
3. You review each short and upload it.

The pages are Titles, Shorts, Publish and Settings.

## Setup (Windows, from source)
`powershell -ExecutionPolicy Bypass -File .\setup.ps1` does the following:
- installs the Python packages into `.venv`;
- installs the shorts renderer (`npm install` in `shorts\render`, needs Node.js 20+);
- installs the shorts skills;
- creates the shortcuts.

You also need:
- ffmpeg: on PATH, or a winget Gyan.FFmpeg install;
- [Claude Code](https://claude.com/claude-code).

Start: `.venv\Scripts\pythonw.exe app\main.py`, or use the **Content Studio** shortcut. Flags: `--channel <id>` and `--open page[:tab]`.

## Privacy
No credentials are stored in this repository:
- Sign-in tokens live in `%LOCALAPPDATA%\ContentStudio\`.
- API keys live in Windows Credential Manager.
- The OAuth client files (`app/*/youtube_client.json`) are git-ignored.
