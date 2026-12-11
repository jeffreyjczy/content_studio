"""Voice-over with Gemini TTS: script text -> 24 kHz mono 16-bit WAV.

    python pipeline/tts_gemini.py <script.txt|script.md> <out.wav> [--voice Charon]
        [--model gemini-3.8-flash-tts] [--style "calm documentary narrator"]

- Reads the spoken text only: in a .md script, the lines under a "## Voice-over" heading if there
  is one, else every line that isn't a heading, comment or [stage direction].
- Inline Gemini tags such as <short pause>, <long pause>, <gasp>, <sigh> are kept (they are not
  spoken). Emphasis can be given with CAPITALS.
- The key comes from GEMINI_API_KEY (Shorts Studio puts it there from Windows Credential Manager).
- Uses the Interactions API (google-genai >= 2.25); falls back to generateContent for older models.
Prints JSON {out, seconds, model, voice, chars} on success; exits 1 with a plain message on failure.
"""
import argparse
import base64
import io
import json
import os
import re
import sys
import time
import wave
from pathlib import Path

RATE = 24000


def spoken_text(path):
    raw = Path(path).read_text(encoding="utf-8")
    if Path(path).suffix.lower() != ".md":
        return raw.strip()
    m = re.search(r"^##\s*Voice-?over\s*$(.*?)(?=^##\s|\Z)", raw, re.S | re.M | re.I)
    return spoken_text_of(m.group(1) if m else raw)


def spoken_text_of(body):
    """The spoken words of a block of script text: headings, comments, tables and [directions] removed."""
    lines = []
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s.startswith(("#", "<!--", ">", "|", "---")) or re.fullmatch(r"\[.*\]", s):
            continue
        s = re.sub(r"\[[^\]]*\]", "", s)          # [stage directions] are not spoken
        s = re.sub(r"^\s*[-*]\s+", "", s)
        s = s.replace("**", "").replace("__", "")
        lines.append(s.strip())
    return " ".join(x for x in lines if x)


def to_wav(pcm, path):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)


def _audio_bytes(obj):
    """Find the audio in an Interactions response (field names differ a little between versions)."""
    for name in ("output_audio", "audio"):
        a = getattr(obj, name, None)
        if a is not None:
            data = getattr(a, "data", None) or (a.get("data") if isinstance(a, dict) else None)
            if data:
                return base64.b64decode(data) if isinstance(data, str) else data, getattr(a, "mime_type", None)
    for out in getattr(obj, "outputs", None) or []:
        data = getattr(out, "data", None)
        if data and "audio" in str(getattr(out, "type", "") or getattr(out, "mime_type", "")):
            return base64.b64decode(data) if isinstance(data, str) else data, getattr(out, "mime_type", None)
    return None, None


def synth_interactions(client, text, model, voice, style):
    content = {"type": "text", "text": text}
    if style:
        content["annotations"] = [{"type": "speech_metadata", "style": style}]
    r = client.interactions.create(
        model=model, input=[{"type": "user_input", "content": [content]}],
        response_format={"type": "audio", "mime_type": "audio/wav", "sample_rate": RATE},
        generation_config={"speech_config": [{"voice": voice}]})
    data, mime = _audio_bytes(r)
    if not data:
        raise RuntimeError("Gemini returned no audio.")
    return data, mime or "audio/wav"


def synth_generate(client, text, model, voice, style):
    from google.genai import types
    prompt = f"Say in this style ({style}):\n{text}" if style else text
    r = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)))))
    part = r.candidates[0].content.parts[0]
    return part.inline_data.data, part.inline_data.mime_type or "audio/L16"


def friendly(e):
    t = f"{type(e).__name__}: {e}"
    if re.search(r"API_KEY_INVALID|API key not valid|PERMISSION_DENIED", t):
        return "Gemini didn't accept the API key. Check it in Settings → Voice."
    if re.search(r"RESOURCE_EXHAUSTED|429|quota", t, re.I):
        return "Gemini's rate limit or daily quota is reached (the free tier is small). Wait a minute, or turn on billing in AI Studio."
    if re.search(r"NOT_FOUND|404", t):
        return f"Gemini doesn't know this model or voice. ({t[:200]})"
    return t[:400]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--voice", default="Charon")
    ap.add_argument("--model", default="gemini-3.8-flash-tts")
    ap.add_argument("--style", default="")
    a = ap.parse_args()
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        print("No Gemini API key: save it in Shorts Studio → Settings → Voice.", file=sys.stderr)
        sys.exit(1)
    text = spoken_text(a.script)
    if not text:
        print("The script has no spoken text.", file=sys.stderr)
        sys.exit(1)
    from google import genai
    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    data = mime = None
    last = None
    for attempt in range(4):
        try:
            try:
                data, mime = synth_interactions(client, text, a.model, a.voice, a.style)
            except (AttributeError, TypeError) as e:   # SDK without the Interactions API
                last = e
                data, mime = synth_generate(client, text, a.model, a.voice, a.style)
            break
        except Exception as e:
            last = e
            if re.search(r"RESOURCE_EXHAUSTED|429|503|UNAVAILABLE|deadline", str(e), re.I) and attempt < 3:
                time.sleep(8 * (attempt + 1))
                continue
            print(friendly(e), file=sys.stderr)
            sys.exit(1)
    if not data:
        print(friendly(last) if last else "No audio.", file=sys.stderr)
        sys.exit(1)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if data[:4] == b"RIFF":
        out.write_bytes(data)
    else:   # headerless 16-bit PCM (audio/l16)
        to_wav(data, out)
    with wave.open(str(out)) as w:
        secs = w.getnframes() / w.getframerate()
    print(json.dumps({"out": str(out), "seconds": round(secs, 2), "model": a.model, "voice": a.voice, "chars": len(text)}))


if __name__ == "__main__":
    main()
