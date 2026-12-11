# {CHANNEL}: lessons (MAX 60 lines; read before every short)
Things learned while making and publishing shorts. Newer than PLAYBOOK.md: when they disagree, follow these.
Format: - [aspect] rule -> proof (short folder, what was seen / stats)

(Carried over from the first channel, Universe Heart; same app, same voices.)
- [voice] Gemini narrators speak ~2.0 words/s after pause trim: count words with a tool before the voice; 120 words ≈ 60 s, 150 ≈ 75 s. Cap pauses with `ffmpeg -af silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-35dB:stop_silence=0.25:detection=peak:window=0.01`, keep the raw voice in build -> Universe Heart shorts.
- [voice] A tts_gemini.py "hang" can be the free-tier daily quota (429): make one direct REST call to check; on RESOURCE_EXHAUSTED stop and report, don't kill-and-retry -> Universe Heart.
- [captions] Write numbers and symbols the way they are spoken, with spaces ("n squared", "minus one"); never join a phrase with hyphens -> Universe Heart.
- [text] Write shots.json and every text file with the Write tool; PowerShell garbles symbols like ² and ≤ on screen -> Universe Heart.
- [render] Render stills first (one per shot); a full 60 s render takes ~2 min -> Universe Heart.
