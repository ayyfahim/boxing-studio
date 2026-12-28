#!/usr/bin/env python3
"""common.py — shared helpers for all tools."""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "studio", "data")
PROJECTS = os.path.join(ROOT, "studio", "projects")

FORMATS = {"16:9": (1280, 720), "9:16": (720, 1280), "4:3": (960, 720),
           "1:1": (720, 720), "4:5": (720, 900)}
FMT_SUFFIX = {"16:9": "", "9:16": "_9x16", "4:3": "_4x3", "1:1": "_1x1", "4:5": "_4x5"}


# Impact har system par ek jaisa. Mac/Windows mein pehle se hota hai; Linux par
# CHECK-MY-PC.py --fix asli Impact yahan download karta hai (gitignored — license share ki ijazat nahi deta).
FONT_DIR = os.path.join(ROOT, "studio", "assets", "fonts")
FONTS = ["/System/Library/Fonts/Supplemental/Impact.ttf",              # Mac
         "/Library/Fonts/Impact.ttf",
         os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "impact.ttf"),  # Windows
         os.path.join(FONT_DIR, "Impact.ttf"),                          # Linux / cloud
         "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf"]


def font_path():
    """Impact ka path, ya None."""
    return next((f for f in FONTS if os.path.exists(f)), None)


def font(sz):
    from PIL import ImageFont
    p = font_path()
    if not p:
        # chup chaap chhota default font mat lagao — thumbnail kharab ban jaata hai
        sys.exit("❌ Impact font nahi mila. Chalao: python3 CHECK-MY-PC.py --fix")
    # BASIC layout: har system par spacing bilkul ek jaisi
    return ImageFont.truetype(p, sz, layout_engine=ImageFont.Layout.BASIC)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def pdir(project):
    d = os.path.join(PROJECTS, project)
    os.makedirs(d, exist_ok=True)
    return d


def dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    try:
        return float(r.stdout.strip())
    except (ValueError, AttributeError):
        return 0.0


def wh(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path])
    try:
        w, h = r.stdout.strip().split("x")
        return int(w), int(h)
    except ValueError:
        return 1920, 1080


def suffix(fmt):
    return FMT_SUFFIX.get(fmt, "_" + fmt.replace(":", "x"))
