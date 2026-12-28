#!/usr/bin/env python3
"""
CHECK-MY-PC.py — kya is PC par sab tools hain?
  python3 CHECK-MY-PC.py          # sirf check
  python3 CHECK-MY-PC.py --fix    # jo missing hai lagao
"""
import hashlib, importlib, os, platform, shutil, subprocess, sys, tempfile, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "studio", "tools"))
sys.dont_write_bytecode = True

FIX = "--fix" in sys.argv
LINUX = platform.system() == "Linux"

# Microsoft ka asli Impact (Mac/Windows mein pehle se hota hai)
IMPACT_URL = "https://downloads.sourceforge.net/corefonts/impact32.exe"
IMPACT_SHA = "6061ef3b7401d9642f5dfdb5f2b376aa14663f6275e60a51207ad4facf2fccfb"


def ok(x): print(f"  \033[92m✅ {x}\033[0m")
def bad(x): print(f"  \033[91m❌ {x}\033[0m")
def info(x): print(f"  ℹ️  {x}")


def pip(*pkgs):
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade",
                    "--disable-pip-version-check", "--root-user-action=ignore", *pkgs])
    importlib.invalidate_caches()


def apt(pkg):
    if not (LINUX and shutil.which("apt-get")):
        return
    sudo = [] if os.geteuid() == 0 else ["sudo"]
    env = {**os.environ, "DEBIAN_FRONTEND": "noninteractive"}
    if subprocess.run(sudo + ["apt-get", "install", "-y", "-q", pkg], env=env, capture_output=True).returncode:
        subprocess.run(sudo + ["apt-get", "update", "-q"], env=env, capture_output=True)
        subprocess.run(sudo + ["apt-get", "install", "-y", "-q", pkg], env=env, capture_output=True)


def runs(code):
    """Naye process mein check — install ke foran baad bhi sahi jawab."""
    return subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


def has_font():
    from common import font_path
    return font_path() is not None


def fix_font():
    from common import FONT_DIR
    if not LINUX:
        print("     -> Impact Mac/Windows ke saath aata hai; system font wapas install karo.")
        return
    if not shutil.which("cabextract"):
        apt("cabextract")
    if not shutil.which("cabextract"):
        print("     -> pehle 'cabextract' install karo, phir --fix dobara.")
        return
    try:
        with urllib.request.urlopen(IMPACT_URL, timeout=60) as r:
            data = r.read()
    except OSError as e:
        print("     -> font download fail:", e)
        return
    if hashlib.sha256(data).hexdigest() != IMPACT_SHA:
        print("     -> font file asli wali nahi (checksum alag) — install nahi kiya.")
        return
    with tempfile.TemporaryDirectory() as t:
        exe = os.path.join(t, "impact32.exe")
        with open(exe, "wb") as f:
            f.write(data)
        subprocess.run(["cabextract", "-q", "-d", t, exe], capture_output=True)
        os.makedirs(FONT_DIR, exist_ok=True)
        shutil.copy(os.path.join(t, "Impact.TTF"), os.path.join(FONT_DIR, "Impact.ttf"))


def fix_ffmpeg():
    apt("ffmpeg")
    if not shutil.which("ffmpeg"):
        print("     -> Mac: brew install ffmpeg   ·   Windows: winget install ffmpeg")


# (naam, check, fix)
CHECKS = [
    ("ffmpeg", lambda: shutil.which("ffmpeg") and shutil.which("ffprobe"), fix_ffmpeg),
    # deno: YouTube ke liye yt-dlp ko JavaScript chalane wala chahiye
    ("yt-dlp", lambda: shutil.which("yt-dlp"), lambda: pip("yt-dlp[default,deno]")),
    ("deno (yt-dlp ke liye)", lambda: shutil.which("deno"), lambda: pip("yt-dlp[default,deno]")),
    ("numpy", lambda: runs("import numpy"), lambda: pip("numpy")),
    ("openpyxl", lambda: runs("import openpyxl"), lambda: pip("openpyxl")),
    ("pillow", lambda: runs("import PIL"), lambda: pip("pillow")),
    # opencv 5 mein CascadeClassifier nahi hai -> chehra check chup chaap band ho jaata hai
    ("opencv (chehra check)", lambda: runs("import cv2; cv2.CascadeClassifier; cv2.data.haarcascades"),
     lambda: pip("opencv-python-headless>=4.10,<5")),
    ("edge-tts (free backup voice)", lambda: runs("import edge_tts"), lambda: pip("edge-tts")),
    ("Impact font", has_font, fix_font),
]


def main():
    missing = []
    for name, check, fix in CHECKS:
        if check():
            ok(name)
            continue
        if FIX:
            print(f"  … {name} laga raha hoon")
            fix()
            if check():
                ok(f"{name} — lag gaya")
                continue
        bad(f"{name} missing")
        missing.append(name)

    from audio_pro import setting
    if setting("GEMINI_API_KEY"):
        ok("Gemini voice key")
    else:
        info("GEMINI_API_KEY nahi — narration ke liye studio/config.env mein likho (video baghair awaaz ban jaati hai)")

    print()
    if not missing:
        print("\033[92m✓ Sab tayar — studio chala sakte ho.\033[0m")
        return
    print("Missing:", ", ".join(missing))
    if not FIX:
        print("Lagane ke liye: python3 CHECK-MY-PC.py --fix")
    sys.exit(1)


if __name__ == "__main__":
    main()
