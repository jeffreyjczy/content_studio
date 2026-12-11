# Shorts Studio

A desktop app that makes vertical 60-75 s Shorts with Claude and publishes them. It is the sibling of
Highlight Studio and uses the same design and the same app shell (pywebview + plain HTML/JS, Python backend).
The first channel is **Universe Heart**: random facts and short fiction about the universe.

**Channels.** The app can run several YouTube channels (top bar → channel name → switch; new channels are made with `create_channel` in studio/common.py).
Each channel is a folder `channels/<id>/` (channel.json, PLAYBOOK.md, LESSONS.md, stats.json) with its own
titles, series, output folder and YouTube sign-in. A new channel starts from a template in `channels/_templates/`:
`space` (3D space scenes, NASA photos; kinds Fact/Fiction) or `code-math` (coding problems and maths with
animated code, arrays, trees, graphs, DP tables, KaTeX equations and plots in `render/src/scenes/edu/`; kinds
Problem/Concept; every Problem short's solution must pass `code/test_solution.py`, which check.py runs).
A channel's `kinds` in channel.json drive the UI pills, the idea and series prompts and check.py's rules.

**How a short is made**
1. You add titles to the list, or ask Claude for ideas.
2. **Make** starts one `shorts-maker` Claude agent per title (`agent/shorts-maker.md`). It follows
   `channels/<id>/PLAYBOOK.md` and the fahniazz shorts skills:
   - researches and writes the script (facts with sources, or labelled fiction);
   - voices it with **Gemini TTS** (`pipeline/tts_gemini.py`);
   - times the words (`pipeline/words.py`);
   - fetches public-domain NASA images (`pipeline/nasa_fetch.py`);
   - plans shots (`shots.json`) over a library of three.js space scenes;
   - renders with Remotion (`render/render.mjs`), with burned-in word captions;
   - mixes the audio to -14 LUFS (`pipeline/mix.py`);
   - makes the thumbnail and the upload text, checks everything (`pipeline/check.py`), and adds what it
     learned to `LESSONS.md`.
3. You review the short in the app and upload it to YouTube, Facebook and Instagram. TikTok is a
   placeholder, ready to be added in `studio/publish/`.

**Setup and the Gemini guide:** [docs/SETUP.md](docs/SETUP.md). **Start:** `.venv\Scripts\pythonw.exe studio\main.py`, or the desktop shortcut.

| Folder | What |
|---|---|
| `studio/` | The app: `main.py`, `api.py` (bridge), `jobs.py` (queue), `titles.py`, `ai.py`, `publish/`, `ui/` |
| `pipeline/` | Scripts the agent runs |
| `render/` | Remotion + three.js renderer: scenes in `render/src/scenes/`, captions, thumbnail |
| `agent/` | The shorts-maker agent template (paths filled in at run time) |
| `channels/universe-heart/` | `channel.json` (voice, hashtags), `PLAYBOOK.md`, `LESSONS.md`, `stats.json` |

App data (settings, titles, jobs, logs, YouTube tokens) lives in `%LOCALAPPDATA%\ShortsStudio\`.
Made shorts go to `<Shorts folder>\<Channel>\<title-slug>\`. The Shorts folder is `E:\Shorts` here.

Preview the scenes live: `cd render; npm run studio`.
