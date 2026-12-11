# Publishing Highlight Studio

How to build the installer and share it with friends. The app runs on any Windows 10/11 PC with
an AMD or NVIDIA graphics card. Each user pays for their own AI use, with their own Anthropic API
key or their own Claude sign-in.

## 1. One-time setup (owner)

### YouTube sign-in for everyone
Users click **Sign in with Google** and upload to their own channel. For that the app ships one
OAuth client from your Google Cloud project:

1. In Google Cloud Console, open the project you already use for uploads (or create one).
2. **APIs & Services → Library**: enable **YouTube Data API v3**.
3. **OAuth consent screen**: set the user type to External and the publishing status to **Testing**.
   Use the privacy and terms pages in `docs/`.
4. **Test users**: add the Google account of every friend who will upload (100 at most).
5. **Credentials → Create credentials → OAuth client ID → Desktop app**. Download the JSON and
   save it as `app\highlights\youtube_client.json`. Never commit it; it is in `.gitignore`.

Limits while the project is in Testing:

| Limit | What happens |
|---|---|
| Sign-in lasts 7 days | The app asks for a new sign-in about once a week. |
| Uploads are Private | Friends publish their videos themselves in YouTube Studio. |
| 10,000 quota units a day for everyone together | About 6 uploads a day in total. After that the app says the daily limit is reached. |

To lift these limits later, submit the app for Google's OAuth verification and the YouTube API
compliance audit. You need both for public uploads and more quota.

Friends never set up Google Cloud: the in-app setup guide was removed, and they only see
**Sign in with Google**.

### AI
- **API key mode (default):** each friend creates a key at console.anthropic.com and pastes it into
  **Settings → AI**. The key is stored in Windows Credential Manager. A run usually costs
  THB 8–20 (USD ~0.25–0.60), and Settings can cap the monthly spend in THB.
- **Claude sign-in mode:** the run uses the friend's own Claude subscription through Claude Code.
  Before any public or paid release, ask Anthropic whether a third-party app may use subscription
  sign-in. The API key mode is the one that is clearly allowed.
- **Usage guard:** every run is estimated before it starts, and a run that might stop partway is
  held back. See `app/highlights/usage_guard.py`.

## 2. Build

```powershell
powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Version 0.1.0
```

This makes `build\ContentStudio-0.1.0-setup.exe` (about 230 MB). It needs:
- the `.venv`
- Inno Setup 6 (`winget install JRSoftware.InnoSetup --scope user`)
- a working ffmpeg (the build copies the one this PC uses)

The installer:
- installs per user, with no admin rights, to `%LOCALAPPDATA%\Programs\Highlight Studio`
- ships its own Python with every dependency, plus ffmpeg (GPL; licence and source note in `app\bin`)
- offers to install Claude Code if it is missing
- opens the **Get started** checklist on first start

Settings and data live in `%LOCALAPPDATA%\ContentStudio` and survive updates.

**Updates:** set `"update_repo": "owner/name"` (a GitHub repo with releases tagged `v0.1.1`, ...)
in the defaults in `app/highlights/common.py` before building. The app then shows a notice on launch
when a newer release is out. It never downloads anything by itself.

**SmartScreen:** the installer is unsigned, so Windows shows a "Windows protected your PC"
warning (More info → Run anyway). Buy a code-signing certificate before a public release.

## 3. Test before sending it out

- [ ] **Second Windows account on your PC** (no E: folders, no `~/.claude` agent): install, then
      go through Get started, run one recording with an API key, check its cost on the job card,
      and run one recording with a Claude sign-in.
- [ ] **A friend's NVIDIA PC:**
  - Get started shows NVIDIA App.
  - Record starts and stops with Alt+F9.
  - The save folder from the registry is right (`HKCU\Software\NVIDIA Corporation\Global\ShadowPlay\NVSPCAPS\DefaultPathW`).
  - Shorts encode with `h264_nvenc`.
  - One Valorant run works (NVIDIA game folders may be named `VALORANT`).
- [ ] **YouTube:** sign in with a test-user account that isn't yours and upload one Private video.
- [ ] **Usage guard:** with a tiny monthly budget (for example THB 10), Make highlights must refuse
      before any run starts.

## Known gaps

- **NVIDIA:** the recorder's live-file check and save-folder lookup haven't been run on a real
  NVIDIA PC yet.
- **Game language:** the Valorant detector matches the English "Me" name tag. Other client
  languages may need their own template.
- **Supported games:** only Valorant, Counter-Strike 2 and Wardogs are scripted. Other games use
  the general procedure, which needs the full model and costs more.
