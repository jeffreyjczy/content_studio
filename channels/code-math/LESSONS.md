# โค้ดวันละโค้ด: lessons (MAX 60 lines; read before every short)
Things learned while making and publishing shorts. Newer than PLAYBOOK.md: when they disagree, follow these.
Format: - [aspect] rule -> proof (short folder, what was seen / stats)

(Carried over from the first channel, Universe Heart; same app, same voices.)
- [voice] Gemini narrators speak ~2.0 words/s after pause trim: count words with a tool before the voice; 120 words ≈ 60 s, 150 ≈ 75 s. Cap pauses with `ffmpeg -af silenceremove=stop_periods=-1:stop_duration=0.25:stop_threshold=-35dB:stop_silence=0.25:detection=peak:window=0.01`, keep the raw voice in build -> Universe Heart shorts.
- [voice] A tts_gemini.py "hang" can be the free-tier daily quota (429): make one direct REST call to check; on RESOURCE_EXHAUSTED stop and report, don't kill-and-retry -> Universe Heart.
- [captions] Write numbers and symbols the way they are spoken, with spaces ("n squared", "minus one"); never join a phrase with hyphens -> Universe Heart.
- [text] Write shots.json and every text file with the Write tool; PowerShell garbles symbols like ² and ≤ on screen -> Universe Heart.
- [voice] Thai TTS ran ~12 letters/s of script (958 chars = 77.7 s raw, 72.9 s after pause trim); words.py matched only ~70 % on Thai even when aligned fine -> kadane short (aim ~800 letters for 70 s).
- [render] Don't set shot `text` on a Talk shot (overlaps the lines); thumbnail `sub` collides with an Array `label` -> kadane short.
- [facts] Check a brief's hook claim by computing it before scripting; "skips almost half the work" was false (p squared saves ~4-17 % of crossings; the real win is stopping at sqrt n) -> sieve p-squared short.
- [thai voice] 1,113 letters = 95.4 s (~11.7 letters/s); words.py alignment drifted on a long Math tail (79-86 s), so cut Math steps there by estimate -> sieve p-squared short.
- [thai voice] 1,443 letters = 122.8 s (~11.8 letters/s); words.py collapsed a 30 s stretch (all words on one timestamp, matched 54 %): print words.json times, and respread the collapsed words by letter count between the good neighbours -> stock-121 short.
- [thai voice] 1,021 letters = 103.7 s (~9.9 letters/s) for a maths script with many digits; words.py matched 80 % but timings were fine except the last 6 s (collapsed, respread by hand) -> euclid short.
- [thai voice] 1,224 letters (no spaces) = 118.7 s (~10.3 letters/s); words.py matched 74 % yet timings were all good -> valid-parentheses short.
- [render] Talk lines of 16 Thai letters at size 92 wrap, use size 84 (covers are now the chalkboard question: see PLAYBOOK Thumbnail) -> valid-parentheses short.
- [render] Render stills first (one per shot); a full 60 s render takes ~2 min -> Universe Heart.
- [thai voice] 815 letters = 75.8 s (~10.8 letters/s); words.py collapsed 40-75 s (56 % matched): cut the tail with ffmpeg -ss, align it alone (tail script.md + brief.json copy in build\tail), add the offset back; that aligned cleanly -> valid-parentheses v2.
- [captions] Split Thai numbers render wrong ("ยี่สิบ|ห้า|ล้าน" showed "20 5,000,000"): merge them into one word in words.json; and use wipe, not fade/flash, between text shots (both shots' text overlapped) -> valid-parentheses v2.
- [thai voice] 783 letters (no spaces, many digits) = 84.9 s (~9.2 letters/s); for a ~75 s digit-heavy maths script aim ~690 letters -> euclid remake v2.
- [render] The `flash` transition cross-blends two boards for ~1 s (text of both shots on screen); on the chalkboard use `wipe` for the insight too -> euclid remake v2 (50.6 s cut).
- [render] `fade` cross-blends boards too (Talk text over the previous Array at 28.3 s and 77.75 s): use `wipe` for every cut after the first shot -> stock-121 remake v2.
- [thai voice] 874 letters = 81.6 s (~10.7 letters/s); words.py matched 63 % and collapsed 8-24 s: respread inside the speech windows from `ffmpeg silencedetect=noise=-35dB:d=0.15`; join split Thai numbers ("ร้อย|เจ็ด|สิบ" → "170") or the caption shows "ร้อย 70" -> stock-121 remake v2.
