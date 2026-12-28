#!/usr/bin/env python3
"""
audio_pro.py — narration ki awaaz. Default: Gemini TTS. (story.py + commentary.py isi ko use karte hain)

Key: environment variable ya studio/config.env mein  GEMINI_API_KEY=...   (kabhi commit/chat nahi)

  python3 studio/tools/audio_pro.py check
  python3 studio/tools/audio_pro.py say "One line of narration." out.mp3
  python3 studio/tools/audio_pro.py say "One line." out.mp3 --engine edge     # ya elevenlabs

Engine fail ho to doosri awaaz par KHUD nahi jaata — warna ek video mein do awaazein aa jaati hain.
"""
import argparse, base64, json, os, subprocess, sys, time, urllib.error, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CFG = os.path.join(ROOT, "studio", "config.env")

ENGINES = ["gemini", "elevenlabs", "edge"]
DEFAULTS = {
    "GEMINI_TTS_MODEL": "gemini-3.8-flash-tts",
    "GEMINI_TTS_VOICE": "Charon",
    "GEMINI_TTS_STYLE": "deep, dramatic boxing documentary narrator, calm and confident",
    "ELEVENLABS_VOICE_ID": "nPczCjzI2devNBz1zQrb",  # deep documentary style
    "EDGE_VOICE": "en-US-GuyNeural",
}


def setting(name):
    """config.env -> environment variable -> default. Khaali value ko 'nahi diya' samjho."""
    if os.path.exists(CFG):
        for ln in open(CFG, encoding="utf-8"):
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                if k.strip() == name and v.strip():
                    return v.strip()
    return os.environ.get(name) or DEFAULTS.get(name, "")


def _post(url, body, headers, tries=3):
    """POST with retry (429 / 5xx / network)."""
    for n in range(tries):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if (e.code != 429 and e.code < 500) or n == tries - 1:
                raise RuntimeError(f"HTTP {e.code}: {msg}")
        except (urllib.error.URLError, TimeoutError) as e:
            if n == tries - 1:
                raise RuntimeError(str(e))
        time.sleep(4 * (n + 1))


def _gemini(text, out):
    key = setting("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY nahi mili (studio/config.env). Key: aistudio.google.com")
    d = json.loads(_post(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        {"model": setting("GEMINI_TTS_MODEL"),
         "input": [{"type": "user_input", "content": [{
             "type": "text", "text": text,
             "annotations": [{"type": "speech_metadata", "style": setting("GEMINI_TTS_STYLE")}]}]}],
         "response_format": {"type": "audio"},
         "generation_config": {"speech_config": [{"voice": setting("GEMINI_TTS_VOICE")}]}},
        {"x-goog-api-key": key}))
    audio = [c["data"] for s in d.get("steps", []) if s.get("type") == "model_output"
             for c in s.get("content", []) if c.get("type") == "audio"]
    if not audio:
        raise RuntimeError("Gemini ne awaaz wapas nahi bheji")
    # Gemini WAV deta hai; ffmpeg se us format mein badlo jo `out` ka naam kehta hai
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "pipe:0", out],
                       input=base64.b64decode(audio[-1]), capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])


def _elevenlabs(text, out):
    key = setting("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("ELEVENLABS_API_KEY nahi mili (studio/config.env)")
    data = _post(f"https://api.elevenlabs.io/v1/text-to-speech/{setting('ELEVENLABS_VOICE_ID')}",
                 {"text": text, "model_id": "eleven_multilingual_v2",
                  "voice_settings": {"stability": 0.4, "similarity_boost": 0.8}},
                 {"xi-api-key": key, "Accept": "audio/mpeg"})
    with open(out, "wb") as f:
        f.write(data)


def _edge(text, out):
    r = subprocess.run([sys.executable, "-m", "edge_tts", "--voice", setting("EDGE_VOICE"),
                        "--text", text, "--write-media", out], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or "").strip()[-300:])


def tts(text, out, engine="gemini"):
    """text -> audio file. True/False; fail ho to wajah chhaapta hai."""
    if os.path.exists(out):
        os.remove(out)  # purani awaaz galti se use na ho
    try:
        {"gemini": _gemini, "elevenlabs": _elevenlabs, "edge": _edge}[engine](text, out)
    except (RuntimeError, OSError, ValueError) as e:
        print(f"❌ {engine} voice fail: {e}")
        return False
    return os.path.exists(out) and os.path.getsize(out) > 0


def check():
    for name, key in [("Gemini (default)", "GEMINI_API_KEY"), ("ElevenLabs (optional)", "ELEVENLABS_API_KEY")]:
        print(f"{'✅' if setting(key) else 'ℹ️ '} {name}: {key} {'mili' if setting(key) else 'nahi'}")
    print(f"   Gemini voice: {setting('GEMINI_TTS_VOICE')} · model: {setting('GEMINI_TTS_MODEL')}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("check")
    s = sp.add_parser("say")
    s.add_argument("text"); s.add_argument("out")
    s.add_argument("--engine", default="gemini", choices=ENGINES)
    a = ap.parse_args()
    if a.cmd == "check":
        check()
    else:
        sys.exit(0 if tts(a.text, a.out, a.engine) else 1)


if __name__ == "__main__":
    main()
