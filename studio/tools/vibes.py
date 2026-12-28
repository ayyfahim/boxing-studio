#!/usr/bin/env python3
"""
vibes.py — video ka mood -> font + rang + awaaz ka andaaz. (story, thumbnail, compile, voice use karte hain)

  python3 studio/tools/vibes.py          # list
Fonts studio/assets/fonts/ mein hain (free license) — har PC par same look.
"""
import os
from PIL import ImageFont

FONTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")
ANTON, BARLOW = "Anton_400Regular.ttf", "BarlowCondensed_800ExtraBold.ttf"
CINZEL, TYPEWRITER = "Cinzel_900Black.ttf", "SpecialElite_400Regular.ttf"
DIRT, TEKO = "RubikDirt_400Regular.ttf", "Teko_700Bold.ttf"

# head = bara lafz, sub = chhoti line, accent = rang, voice = narrator ka andaaz
VIBES = {
    "brutal":  dict(head=ANTON, sub=BARLOW, accent=(255, 214, 10), use="knockouts, Top 5/10",
                    voice="deep, hard-hitting boxing narrator, intense and confident, steady pace"),
    "dark":    dict(head=DIRT, sub=BARLOW, accent=(235, 38, 38), use="'The Night X Destroyed Y'",
                    voice="deep, menacing documentary narrator, tense, steady natural pace"),
    "story":   dict(head=BARLOW, sub=BARLOW, accent=(57, 230, 60), use="ek fighter ki kahani",
                    voice="deep, gripping documentary storyteller, serious, natural pace"),
    "legend":  dict(head=CINZEL, sub=BARLOW, accent=(226, 178, 74), use="greatest hits, legends",
                    voice="deep, epic, respectful documentary narrator, measured pace"),
    "vintage": dict(head=TYPEWRITER, sub=TYPEWRITER, accent=(222, 196, 140), use="purani zindagi, dukh bhari kahani",
                    voice="low, reflective, somber documentary narrator, unhurried"),
    "hype":    dict(head=TEKO, sub=TEKO, accent=(0, 200, 255), use="Shorts, tez compilation",
                    voice="energetic, punchy sports narrator, quick pace"),
}
STYLE_VIBE = {"countdown": "brutal", "night": "dark", "story": "story",
              "life": "vintage", "greatest-hits": "legend", "fast": "hype"}


def get(name):
    if name not in VIBES:
        raise SystemExit(f"vibe '{name}' nahi hai. Chuno: {', '.join(VIBES)}")
    return VIBES[name]


def font(vibe, size, role="head"):
    return ImageFont.truetype(os.path.join(FONTDIR, get(vibe)[role]), max(8, int(size)))


def fit(draw, text, vibe, size, max_w, role="head"):
    """Bara se bara font jo max_w mein poora aa jaye (lafz kabhi na kate)."""
    f = font(vibe, size, role)
    w = draw.textlength(text, font=f)
    return font(vibe, size * max_w / w, role) if w > max_w else f


if __name__ == "__main__":
    for k, v in VIBES.items():
        print(f"  {k:8} {v['head'].split('_')[0]:16} {v['use']}")
