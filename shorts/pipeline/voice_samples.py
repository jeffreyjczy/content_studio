"""Voice samples for a channel: every Gemini voice reads the same line with the channel's voice style, in the
channel's language, plus an index.html to listen and compare.

    python pipeline/voice_samples.py <channel id> [--workers 2] [--only Charon,Puck]

Writes channels/<id>/voice-samples/<Voice>.wav and index.html (the channel's current voice is marked).
Existing wavs are kept (delete one to make it again). The Gemini key comes from Windows Credential Manager.
"""
import argparse
import html
import json
import os
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # <repo>\shorts
REPO = ROOT.parent                                  # <repo>: app\, channels\
sys.path.insert(0, str(REPO))

MALE = ["Charon", "Sadaltager", "Iapetus", "Enceladus", "Algenib", "Rasalgethi", "Schedar", "Orus", "Alnilam", "Fenrir",
        "Puck", "Algieba", "Umbriel", "Achird", "Zubenelgenubi", "Sadachbia"]
LINES = {
    "th": ("ลองนึกภาพว่าคุณมี array อยู่หนึ่งชุด แล้วต้องหาเลขสองตัวที่บวกกันได้เก้า <short pause> วิธีง่ายคือจับคู่ทุกคู่ "
           "แต่ช้ามาก เคล็ดลับคือใช้ Hash Map จำเลขที่เคยเห็นไว้ แค่วน loop รอบเดียว ก็เจอคำตอบแล้ว"),
    "en": ("Imagine you have a list of numbers, and you need two that add up to nine. <short pause> The obvious way checks "
           "every pair, and it's slow. The trick? Remember what you've already seen, and one pass is enough."),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("channel")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    import keyring
    from app.shorts.api import VOICES
    cdir = REPO / "channels" / a.channel
    ch = json.loads((cdir / "channel.json").read_text(encoding="utf-8"))
    lang = ch.get("language") or "en"
    line = ch.get("sample_line") or LINES.get(lang, LINES["en"])
    style = ch.get("voice_style") or ""
    model = ch.get("tts_model") or "gemini-3.8-flash-tts"
    d = cdir / "voice-samples"
    d.mkdir(exist_ok=True)
    (d / "sample.md").write_text("## Voice-over\n" + line + "\n", encoding="utf-8")
    key = keyring.get_password("ShortsStudio", "gemini_api_key") or ""
    if not key:
        sys.exit("No Gemini key saved (Shorts Studio → Settings).")
    env = dict(os.environ, GEMINI_API_KEY=key, PYTHONIOENCODING="utf-8")
    names = [n for n, _ in VOICES if not a.only or n in a.only.split(",")]

    def one(v):
        out = d / f"{v}.wav"
        if out.exists():
            return v, "exists"
        err = ""
        for _ in range(3):
            try:
                r = subprocess.run([sys.executable, str(ROOT / "pipeline" / "tts_gemini.py"), str(d / "sample.md"), str(out),
                                    "--voice", v, "--model", model, "--style", style],
                                   env=env, capture_output=True, text=True, encoding="utf-8", timeout=150)
                if r.returncode == 0 and out.exists():
                    return v, "ok"
                err = (r.stdout + r.stderr).strip()[-200:]
                if "RESOURCE_EXHAUSTED" in err or "429" in err:
                    return v, "QUOTA: " + err
            except subprocess.TimeoutExpired:
                err = "timeout"
        return v, "FAILED: " + err

    with ThreadPoolExecutor(a.workers) as ex:
        for f in as_completed([ex.submit(one, n) for n in names]):
            print(*f.result(), flush=True)
    write_index(d, ch, VOICES, line, style)


def write_index(d, ch, voices, line, style):
    def card(n, desc):
        f = d / f"{n}.wav"
        if not f.exists():
            return f'<div class="v missing"><div><b>{n}</b><span>{html.escape(desc)} · not made</span></div></div>'
        with wave.open(str(f)) as w:
            secs = w.getnframes() / w.getframerate()
        cur = " current" if n == ch.get("voice") else ""
        tag = " · in use now" if cur else ""
        return (f'<div class="v{cur}"><div><b>{n}</b><span>{html.escape(desc)} · {secs:.1f} s{tag}</span></div>'
                f'<audio controls preload="none" src="{n}.wav"></audio></div>')
    male = [(n, x) for n, x in voices if n in MALE]
    female = [(n, x) for n, x in voices if n not in MALE]
    acc = ch.get("accent") or "#4fd1c5"
    name = html.escape(ch.get("name") or "")
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{name}: voice samples</title><style>
body{{font:15px/1.5 'Segoe UI','Leelawadee UI',sans-serif;background:#0f1714;color:#e8efe9;max-width:1100px;margin:32px auto;padding:0 20px}}
h1{{font-weight:600;margin:0}} p{{color:#a7b5ad}} h2{{margin:28px 0 10px;color:{acc};font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:10px}}
.v{{background:#18231e;border:1px solid #2a3a32;border-radius:10px;padding:12px 14px;display:flex;flex-direction:column;gap:8px}}
.v.current{{border-color:{acc}}} .v.missing{{opacity:.5}} .v b{{font-size:16px;margin-right:8px}} .v span{{color:#a7b5ad;font-size:13px}} audio{{width:100%;height:34px}}
blockquote{{border-left:3px solid {acc};margin:12px 0;padding:4px 14px;color:#d3ddd7}}</style></head><body>
<h1>{name}: voice samples</h1><p>Every voice reads the same lines with the same delivery note: <i>{html.escape(style)}</i>.
Pick one and tell Claude its name, or choose it in Shorts Studio → Settings → Voice. The label beside each name is Google's own description.</p>
<blockquote>{html.escape(line.replace('<short pause>', '…'))}</blockquote>
<h2>Male voices ({len(male)})</h2><div class='grid'>{''.join(card(n, x) for n, x in male)}</div>
<h2>Female voices ({len(female)})</h2><div class='grid'>{''.join(card(n, x) for n, x in female)}</div>
</body></html>"""
    (d / "index.html").write_text(page, encoding="utf-8")
    print("index:", d / "index.html")


if __name__ == "__main__":
    main()
