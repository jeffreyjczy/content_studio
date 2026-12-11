# Shorts Studio: setup

Everything Shorts Studio needs, in order. The app checks these for you under **Settings → Get started**.

## 0. Install
```powershell
cd C:\Work\shorts-studio
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```
This installs the Python packages (`.venv`) and the renderer (`render\node_modules`). It also installs the
fahniazz shorts skills (`cartoon-3d-short`, `captions`) into `~\.claude\skills` and adds the
desktop and Start menu shortcuts.
Needs Python 3.11+, Node.js 20+, git, ffmpeg and Claude Code (all present on this PC already).

The first render downloads Chrome Headless Shell (about 130 MB) once.
The first word-timing run downloads the faster-whisper "small" model once.

## 1. Gemini TTS (the voice-over)
Shorts Studio speaks every script with Google's Gemini text-to-speech.

1. Open **https://aistudio.google.com** and sign in with a Google account.
   Any account works; it doesn't have to own the YouTube channel.
2. Open **Get API key**, or go to https://aistudio.google.com/api-keys.
3. Choose **Create API key**. AI Studio makes a Google Cloud project for it, or lets you pick one.
4. Copy the key. It starts with `AIza…`.
5. In Shorts Studio, go to **Settings → Voice (Gemini TTS) → Gemini API key**, paste the key and press **Save**.
   The key is kept in Windows Credential Manager, never in a file. Each run gets it only as an environment variable.
6. Pick a **Voice** and press **Test** to hear it. Good narrators for space shorts:

   | Voice | Style | Best for |
   |---|---|---|
   | Charon | Informative | Default, facts |
   | Sadaltager | Knowledgeable | |
   | Gacrux | Mature | Documentary feel |
   | Iapetus | Clear | |
   | Enceladus | Breathy | Fiction, intimate stories |
   | Sulafat | Warm | |

7. Optional: set **Speaking style**. This is a short style prompt, for example
   "calm, warm documentary narrator with quiet awe".

**Free or paid.**
- **Free tier** (the default): no charge. Rate limits are low, so making many shorts in a row may hit
  "quota reached". Wait a minute and press Retry. Google may use free-tier prompts to improve its products.
- **Paid tier**: in AI Studio, open **Billing** and link a billing account to the key's project. Prompts are then
  not used for training, and the limits are higher.
- **Cost on the paid tier, gemini-3.8-flash-tts**. Audio costs 25 tokens per second, so a 60 s short is about 1,500 audio tokens.

  | Period | Per 60 s short | Per 1M audio tokens |
  |---|---|---|
  | Until 31 Dec 2026 | about THB 0.5 (USD 0.0135) | USD 9 |
  | From 1 Jan 2027 | about THB 0.9 (USD 0.027) | USD 18 |

  The script text costs almost nothing. THB figures use THB 34 per USD.
  **flash-lite-tts** is about a third cheaper, with slightly lower quality.

**If something goes wrong**
- "Gemini didn't accept the API key": the key was copied incompletely, or was deleted in AI Studio.
- "rate limit or daily quota": the free tier is small. Wait, or turn on billing.
- "doesn't know this model": pick another TTS model under Settings → Voice.
  Google renames preview models from time to time.

## 2. Claude (makes the shorts)
**Settings → Claude**: use your Claude sign-in (your subscription) or an Anthropic API key.
- Each title runs one **shorts-maker** agent. It does the research, script, voice, scenes, render, checks and lessons.
- On a subscription, runs count toward your 5-hour and weekly limits.
- On an API key, each job card shows its cost in THB.
- **Model for ideas** defaults to Sonnet. It's cheap and is only used for title ideas.

## 3. YouTube (upload from the app)
1. **Create the channel.** Go to youtube.com, open the account menu and choose **Create a channel**.
   Use a name, which makes a *brand account*: "Universe Heart".
2. **Google OAuth client.** Shorts Studio needs a "Desktop app" OAuth client from a Google Cloud project that
   has the **YouTube Data API v3** enabled. The simplest way is to reuse Highlight Studio's:
   - Copy `C:\Work\highlight-pipeline\studio\youtube_client.json` to `C:\Work\shorts-studio\studio\youtube_client.json`.
     It is git-ignored in both repos.
   - Or on the **Publish** page, choose **Choose client file** and pick the client JSON downloaded from
     Google Cloud → APIs & Services → Credentials.
   - If the consent screen is in **Testing**, the Google account that owns the Universe Heart channel must be on
     its list of test users. Testing-mode sign-ins also expire after 7 days. The app asks you to connect again.
3. On the **Publish** page, choose **YouTube Shorts → Connect**.
   - In the browser, pick your Google account.
   - Then **pick the Universe Heart channel** (brand account) when Google asks which channel.
   - Allow access.
4. Optional: verify the channel at https://www.youtube.com/verify (needs a phone number) for custom thumbnails.
   YouTube often ignores custom thumbnails on Shorts anyway.

**What an upload does**
- Sets the category to Science & Technology.
- Starts as Private unless you choose otherwise.
- Declares "altered or synthetic content" (YouTube's AI label) only if you tick it in the upload dialog.
  YouTube requires it only for realistic AI content (a real person saying something they didn't, altered real
  footage, realistic scenes that never happened); animated scenes, NASA photos and an AI narrator don't need it.
- Fiction shorts also say "fictional story" in the description.
- A vertical video under 3 minutes is shown as a Short automatically.
- New Google Cloud apps that Google hasn't reviewed can only upload **Private** videos.
  If the app says "YouTube kept it private", publish it in YouTube Studio.

## 4. Facebook and Instagram (upload from the app)
One Meta developer app serves every channel; one Facebook sign-in per channel connects both platforms.

1. Make a **Facebook Page** for the channel, and an **Instagram professional account** (Creator or Business)
   linked to it (Page → Settings → Linked accounts → Instagram).
2. At developers.facebook.com → **Create app**, add the use cases **Manage everything on your Page** and
   **Manage messaging & content on Instagram** (API setup with **Facebook login**). Permissions:
   `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `read_insights`,
   `business_management`, `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`
   (the two `*insights` ones only feed Refresh stats).
3. App settings → Basic: add a privacy policy URL (also as the data deletion instructions URL).
4. Facebook Login → Settings → **Valid OAuth Redirect URIs**: `http://localhost:8723/meta/callback`.
5. In the app: **Publish → Meta app**: paste the App ID and App Secret (the secret goes to Windows
   Credential Manager), then **Connect** on Facebook or Instagram. At Facebook's sign-in, tick the channel's
   Page and its Instagram account. The app keeps the Page's token, which doesn't expire.
   If the browser sign-in fails, paste a user token from Graph API Explorer in the same Meta app dialog.

What the upload does:
- **Facebook**: 90 s or shorter → a Reel; longer → a normal Page video (the Reels API takes at most 90 s).
  Public publishes now; Private/Unlisted saves a draft (publish it in Meta Business Suite); Scheduled works.
- **Instagram**: a Reel. The API only posts publicly and at once, so the app asks for Public when Instagram
  is ticked. Instagram's direct upload refuses files sent through a Page, so the video goes through your own
  **Cloudflare R2** bucket: the app uploads it, gives Instagram a link that works for an hour, and deletes it after.

### Cloudflare R2 (for Instagram)
1. dash.cloudflare.com → **R2 Object Storage** → subscribe to the free plan → **Create bucket**
   (e.g. `shorts-studio-upload`, public access off). Optional: Settings → Object lifecycle rules → delete
   objects after 1 day, to clean up after an interrupted upload.
2. R2 → **Manage API tokens** → Create API token: **Object Read & Write**, only that bucket. Copy the Access
   Key ID, the Secret Access Key and your Account ID.
3. In the app: **Publish → Instagram → Storage (R2)**: paste them and press **Save and test**.

## 5. Later: TikTok
- **TikTok**: a TikTok developer app with the Content Posting API. Posts stay private until TikTok audits the app.

Each one is a module in `studio\publish\` that implements `Publisher` from `base.py`.

## 6. Making shorts
1. **Titles** page: choose **Add title** (your own, Fact or Fiction, with optional notes), or
   **Ask Claude for ideas** (count, mix, theme).
2. Choose **Make** on a title, or select several and choose **Make N**, or **Make all**.
   - Follow progress under **Jobs**: Script → Voice → Timing → Visuals → Render → Thumbnail → Check.
   - A short takes roughly 10–25 minutes, depending on research and review rounds.
3. **Shorts** page: watch it, edit the title, description and tags, then choose **Upload**.
   - Also on this page: the script, the sources, the image credits and the agent's report.
4. **Publish → Refresh stats** reads views and likes. Claude uses them when it suggests ideas and writes lessons.

The rules the agent follows are in `channels\universe-heart\PLAYBOOK.md`.
What it has learned is in `channels\universe-heart\LESSONS.md`.
Both open from **Settings → Playbook and lessons**. Edit the playbook to change the channel's style.
