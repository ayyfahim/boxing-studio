#!/usr/bin/env python3
"""
voice.py — narration. Default: Gemini TTS (apni GEMINI_API_KEY: environment ya studio/config.env).

  python3 studio/tools/voice.py "Las Vegas, 1986." out.mp3 --vibe dark [--voice Charon]

- Andaaz (style) alag field mein jaata hai, is liye wo kabhi bola nahi jaata.
- Ruk-ne ke liye line mein <short pause> / <long pause> likh sakte ho.
- Same line dobara maango to purani audio use hoti hai (paisa/limit bachti hai).
- Gemini fail ho to video RUK jaati hai — beech mein awaaz nahi badalti.
"""
import argparse, base64, hashlib, json, os, re, shutil, sys, tempfile, time
import urllib.error, urllib.request
from common import run
from audio_pro import load_env
import vibes

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"
VOICE = "Charon"
ENGINES = ["auto", "gemini", "elevenlabs", "edge"]


def gemini_key():
    return load_env().get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY", "")


def pick_engine(engine):
    return ("gemini" if gemini_key() else "edge") if engine == "auto" else engine


def _gemini(text, wav, style, voice):
    key = gemini_key()
    if not key:
        sys.exit("❌ GEMINI_API_KEY nahi — studio/config.env mein likho.")
    body = json.dumps({
        "model": MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text", "text": text,
            "annotations": [{"type": "speech_metadata", "style": style}]}]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]}}).encode()
    err = ""
    for wait in (5, 20, 40, 0):
        req = urllib.request.Request(URL, data=body, headers={
            "x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.load(r)
            audio = [c["data"] for s in d.get("steps", []) if s.get("type") == "model_output"
                     for c in s.get("content", []) if c.get("type") == "audio" and c.get("data")]
            if audio:
                with open(wav, "wb") as fh:
                    fh.write(base64.b64decode(audio[-1]))
                return
            err = "jawab mein audio nahi aayi"
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
            if e.code != 429 and e.code < 500:
                break
        except (urllib.error.URLError, TimeoutError) as e:
            err = str(e)
        if wait:
            print(f"   … Gemini busy/limit, {wait}s baad dobara")
            time.sleep(wait)
    sys.exit("❌ Gemini voice fail: " + err)


def tts(text, out, engine="auto", vibe="brutal", voice=None, cache=None):
    """text -> out (mp3). cache = folder jahan bani hui lines rakhi jaati hain."""
    engine = pick_engine(engine)
    style = vibes.get(vibe)["voice"]
    voice = voice or {"gemini": load_env().get("GEMINI_VOICE") or VOICE,
                      "edge": "en-US-GuyNeural"}.get(engine, "")
    saved = None
    if cache:
        os.makedirs(cache, exist_ok=True)
        h = hashlib.sha1("|".join([engine, MODEL, voice, style, text]).encode()).hexdigest()[:16]
        saved = os.path.join(cache, h + ".mp3")
        if os.path.exists(saved):
            shutil.copy(saved, out)
            return True
    if engine == "gemini":
        with tempfile.TemporaryDirectory() as t:
            wav = os.path.join(t, "v.wav")
            _gemini(text, wav, style, voice)
            # khali silence kinaron se hatao + har line ki awaaz barabar
            trim = "silenceremove=start_periods=1:start_threshold=-45dB"
            r = run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af",
                     f"{trim},areverse,{trim},areverse,loudnorm=I=-20:TP=-3,aresample=48000",
                     "-b:a", "192k", out])
    elif engine == "elevenlabs":
        r = run([sys.executable, os.path.join(HERE, "audio_pro.py"), "say", text, out])
    else:
        r = run([sys.executable, "-m", "edge_tts", "--voice", voice,
                 "--text", re.sub(r"<[^>]+>", " ", text), "--write-media", out])
    if r.returncode or not os.path.exists(out) or not os.path.getsize(out):
        sys.exit(f"❌ voice fail ({engine}): " + (r.stdout + r.stderr)[-300:])
    if saved:
        shutil.copy(out, saved)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("out")
    ap.add_argument("--engine", default="auto", choices=ENGINES)
    ap.add_argument("--vibe", default="brutal", choices=list(vibes.VIBES))
    ap.add_argument("--voice")
    a = ap.parse_args()
    tts(a.text, a.out, a.engine, a.vibe, a.voice)
    print("✓ DONE ", a.out)
