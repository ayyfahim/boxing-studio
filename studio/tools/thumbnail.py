#!/usr/bin/env python3
"""
thumbnail.py — 1280x720 YouTube thumbnail (asli fight frame se).

  python3 studio/tools/thumbnail.py --list
  python3 studio/tools/thumbnail.py --project <p> --style ko --frame "raw.mp4:681" --text "*20* YEARS|OLD"
  python3 studio/tools/thumbnail.py --project <p> --style faceoff --left "raw.mp4:609" --right "raw.mp4:428"

Text:  '|' = nayi line   ·   *lafz* = rang wala lafz   (2-4 lafz kaafi)
Mood:  --vibe brutal|dark|story|legend|vintage|hype  (font + rang; vibes.py)
Frame: "<relative.mp4>:<second>"  ya  image ka path. Kaali pattiyan khud hat jaati hain.
Crop:  --zoom 1.2 (qareeb)  ·  --focus x,y (0-1, zoom ka markaz)  ·  --side left|right (text ki taraf)
Arrow: --point x,y (0-1, final thumbnail par kahan ishara)
"""
import argparse, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
import vibes

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
W, H = 1280, 720
RED = (225, 28, 28)

STYLES = {  # style -> (vibe, tafseel)
    "ko":      ("brutal", "Knockdown frame + bara lafz, laal glow."),
    "hero":    ("brutal", "Fighter ek taraf bara, lafz doosri taraf."),
    "bigword": ("dark", "Poora frame + ek bohat bara lafz neeche."),
    "faceoff": ("brutal", "Do fighters + VS. --left / --right."),
    "bar":     ("brutal", "Neeche laal patti + title."),
    "arrow":   ("hype", "Laal gola + teer --point par."),
    "sticker": ("hype", "Tirchi rangeen parchi + doosri line."),
    "caption": ("story", "Bara chehra + chhoti box wali line (kahani video)."),
}


def pair(s):
    x, y = s.split(",")
    return float(x), float(y)


def trim_bars(im):
    """Purani 4:3 footage ki kaali pattiyan (side/upar-neeche) hatao."""
    a = np.asarray(im.convert("L")).astype(float)
    cols, rows = np.where(a.mean(0) > 12)[0], np.where(a.mean(1) > 12)[0]
    if len(cols) < im.width * 0.4 or len(rows) < im.height * 0.4:
        return im
    pad = 6
    return im.crop((cols[0] + pad if cols[0] else 0, rows[0] + pad if rows[0] else 0,
                    cols[-1] + 1 - pad if cols[-1] < im.width - 1 else im.width,
                    rows[-1] + 1 - pad if rows[-1] < im.height - 1 else im.height))


def load(spec, pdir):
    if not spec:
        sys.exit('frame do, e.g. "raw.mp4:681"')
    for p in (spec, os.path.join(pdir, spec)):
        if os.path.isfile(p):
            return trim_bars(Image.open(p).convert("RGB"))
    if ":" not in spec:
        sys.exit(f"image/frame nahi mila: {spec}")
    name, sec = spec.rsplit(":", 1)
    vid = os.path.join(pdir, name if name.endswith(".mp4") else "raw.mp4")
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", sec, "-i", vid, "-frames:v", "1",
                        "-vf", "yadif=deint=interlaced", "-f", "image2pipe", "-c:v", "png", "-"],
                       capture_output=True)
    if not r.stdout:
        sys.exit(f"frame nahi nikla: {vid} @ {sec}s")
    import io
    return trim_bars(Image.open(io.BytesIO(r.stdout)).convert("RGB"))


def pop(im, vibe):
    """Chhoti screen par chamke: contrast, rang, sharpness. Chehra waisa hi rehta hai."""
    im = ImageOps.autocontrast(im, cutoff=0.5)
    im = ImageEnhance.Color(im).enhance(0.35 if vibe == "vintage" else 1.15)
    im = ImageEnhance.Contrast(im).enhance(1.05)
    return im.filter(ImageFilter.UnsharpMask(2, 60, 3))


def cover(im, w, h, focus=(0.5, 0.5), zoom=1.0):
    s = max(w / im.width, h / im.height) * max(1.0, zoom)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = min(max(0, int(focus[0] * im.width - w / 2)), im.width - w)
    y = min(max(0, int(focus[1] * im.height - h / 2)), im.height - h)
    return im.crop((x, y, x + w, y + h))


def place(im, focus, zoom, at):
    """1280x720 bharo. Purani 4:3 footage ko kaato mat (sar/chehra bachta hai): poori
    oonchai rakho, `at` (left/center/right) par, khali jagah usi frame ka dhundla hissa."""
    if zoom > 1 or im.width / im.height > 1.6:
        return cover(im, W, H, focus, zoom)
    bg = ImageEnhance.Brightness(cover(im, W, H).filter(ImageFilter.GaussianBlur(38))).enhance(0.45)
    pic = im.resize((round(im.width * H / im.height), H), Image.LANCZOS)
    w = pic.width; x = {"left": 0, "center": (W - w) // 2, "right": W - w}[at]
    t = np.arange(w); f = np.ones(w)
    if at != "left":
        f = np.minimum(f, t / 130)
    if at != "right":
        f = np.minimum(f, (w - 1 - t) / 130)
    bg.paste(pic, (x, 0), Image.fromarray((np.tile(f, (H, 1)) * 255).astype("uint8")))
    return bg


def shade(im, side, strength=0.85, reach=0.6):
    """Text wali taraf andhera, taake lafz saaf parhe jayein."""
    n = W if side in ("left", "right") else H
    g = np.clip(1 - np.linspace(0, 1, n) / reach, 0, 1) ** 1.2 * strength
    if side in ("right", "bottom"):
        g = g[::-1]
    m = np.tile(g, (H, 1)) if n == W else np.tile(g[:, None], (1, W))
    return Image.composite(Image.new("RGB", (W, H), (5, 5, 8)), im, Image.fromarray((m * 255).astype("uint8")))


def parse(line):
    """'*KO* KING' -> [('KO', True), (' KING', False)]"""
    return [(t, i % 2 == 1) for i, t in enumerate(line.upper().split("*")) if t]


def block(im, lines, vibe, box, size, align="left", valign="center", fill=(255, 255, 255)):
    """Lines ko box (x0,y0,x1,y1) mein fit karo — lafz kabhi bahar nahi jaate."""
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    rows, total = [], 0
    for ln in lines:
        plain = "".join(t for t, _ in parse(ln))
        f = vibes.fit(d, plain, vibe, size, x1 - x0)
        bb = d.textbbox((0, 0), plain, font=f)
        rows.append([parse(ln), f, bb, plain])
        total += (bb[3] - bb[1]) * 1.16
    k = min(1.0, (y1 - y0) / total) if total else 1
    if k < 1:
        for r in rows:
            r[1] = r[1].font_variant(size=int(r[1].size * k))
            r[2] = d.textbbox((0, 0), r[3], font=r[1])
        total *= k
    y = {"top": y0, "center": (y0 + y1 - total) / 2, "bottom": y1 - total}[valign]
    accent = vibes.get(vibe)["accent"]
    shadow, todo = Image.new("L", im.size, 0), []
    sd = ImageDraw.Draw(shadow)
    for toks, f, bb, plain in rows:
        w = d.textlength(plain, font=f)
        x = {"left": x0, "center": (x0 + x1 - w) / 2, "right": x1 - w}[align]
        for t, hot in toks:
            todo.append((x, y - bb[1], t, f, accent if hot else fill))
            x += d.textlength(t, font=f)
        y += (bb[3] - bb[1]) * 1.16
    for x, yy, t, f, c in todo:
        sd.text((x + 5, yy + 8), t, font=f, fill=230, stroke_width=8)
    im.paste((0, 0, 0), (0, 0), shadow.filter(ImageFilter.GaussianBlur(9)))
    for x, yy, t, f, c in todo:
        d.text((x, yy), t, font=f, fill=c, stroke_width=max(3, f.size // 26), stroke_fill=(0, 0, 0))


def glow(im, color, a=0.5):
    """Kinaron par rang, beech saaf."""
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
    m = Image.fromarray((np.clip((r - 0.75) / 0.65, 0, 1) * a * 255).astype("uint8"))
    return Image.composite(Image.new("RGB", (W, H), color), im, m)


def half(im, focus, zoom):
    return cover(im, W // 2 + 60, H, focus, zoom)


def make(a, pdir):
    vibe, lines = a.vibe or STYLES[a.style][0], [t for t in a.text.split("|") if t]
    accent = vibes.get(vibe)["accent"]
    focus, st = pair(a.focus), a.style

    if st == "faceoff":
        L, R = (pop(load(s, pdir), vibe) for s in (a.left, a.right))
        L = half(L, pair(a.left_focus), a.left_zoom)
        R = half(R, pair(a.right_focus), a.right_zoom)
        im = Image.new("RGB", (W, H)); im.paste(R, (W // 2 - 60, 0))
        m = Image.new("L", L.size, 0)
        ImageDraw.Draw(m).polygon([(0, 0), (W // 2 + 60, 0), (W // 2 - 60, H), (0, H)], fill=255)
        im.paste(L, (0, 0), m)
        im = glow(shade(im, "bottom", 0.8, 0.45), (10, 10, 14), 0.7)
        ImageDraw.Draw(im).line([(W // 2 + 60, -5), (W // 2 - 60, H + 5)], fill=accent, width=10)
        block(im, ["*VS*"], vibe, (W // 2 - 110, H // 2 - 95, W // 2 + 110, H // 2 + 95), 170, "center")
        for ln, box, al in zip(lines, [(40, H - 170, W // 2 - 90, H - 30), (W // 2 + 60, H - 170, W - 40, H - 30)],
                               ["left", "right"]):
            block(im, [ln], vibe, box, 130, al, "bottom")
        return im

    src = pop(load(a.frame, pdir), vibe)
    side = a.side or "left"  # text ki taraf; tasveer doosri taraf
    at = {"left": "right", "right": "left"}[side] if st in ("ko", "hero") else "center"
    im = place(src, focus, a.zoom, at)
    if st == "hero":
        im = shade(im, side, 0.95, 0.6)
        box = (45, 40, int(W * .46), H - 40) if side == "left" else (int(W * .54), 40, W - 45, H - 90)
        block(im, lines, vibe, box, 250, side)
    elif st == "ko":
        im = glow(shade(im, side, 0.75, 0.62), RED, 0.55)
        box = (45, 40, int(W * .48), H - 40) if side == "left" else (int(W * .52), 40, W - 45, H - 90)
        block(im, lines, vibe, box, 240, side)
    elif st == "bigword":
        im = shade(im, "bottom", 0.9, 0.6)
        block(im, lines, vibe, (40, int(H * .42), W - 40, H - 30), 330, "center", "bottom")
    elif st == "bar":
        ImageDraw.Draw(im).rectangle([0, H - 170, W, H], fill=RED)
        ImageDraw.Draw(im).rectangle([0, H - 178, W, H - 170], fill=(255, 255, 255))
        block(im, lines[:1], vibe, (40, H - 158, W - 210, H - 16), 150)  # daayan kona = YouTube ka time
    elif st == "arrow":
        px, py = pair(a.point); px, py = px * W, py * H
        ln = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(ln)
        sx = -1 if px > W / 2 else 1
        ang = np.array([sx, -0.75]) / np.hypot(1, .75)
        tip, tail = np.array([px, py]) + ang * 125, np.array([px, py]) + ang * 330
        perp = np.array([-ang[1], ang[0]]); neck = tip + ang * 75
        for col, g in ((255, 255, 255, 255), 9), (RED + (255,), 0):
            d.ellipse([px - 105 - g / 2, py - 105 - g / 2, px + 105 + g / 2, py + 105 + g / 2], outline=col, width=12 + int(g))
            pts = [tip - ang * g * 1.6, neck + perp * (52 + g) + ang * g, neck + perp * (20 + g) + ang * g, tail + perp * (20 + g) + ang * g,
                   tail - perp * (20 + g) + ang * g, neck - perp * (20 + g) + ang * g, neck - perp * (52 + g) + ang * g]
            d.polygon([tuple(p) for p in pts], fill=col)
        up = py > H * 0.55  # ishara neeche ho to lafz upar
        im = shade(im, "top" if up else "bottom", 0.8, 0.4); im.paste(ln, (0, 0), ln)
        box = (45, 30, W - 45, 210) if up else (45, H - 210, W - 210, H - 30)
        block(im, lines, vibe, box, 180, "left", "top" if up else "bottom")
    elif st == "sticker":
        im = shade(im, "bottom", 0.8, 0.4)
        d = ImageDraw.Draw(im); t = (lines or ["KO"])[0].replace("*", "").upper()
        f = vibes.fit(d, t, vibe, 170, W * .5); bb = d.textbbox((0, 0), t, font=f)
        s = Image.new("RGBA", (bb[2] - bb[0] + 70, bb[3] - bb[1] + 50), accent + (255,))
        ImageDraw.Draw(s).text((35 - bb[0], 25 - bb[1]), t, font=f, fill=(12, 12, 12, 255))
        s = s.rotate(6, expand=True, resample=Image.BICUBIC)
        im.paste(s, (35 if a.side != "right" else W - s.width - 35, 35), s)
        block(im, lines[1:], vibe, (45, H - 200, W - 210, H - 30), 170, "left", "bottom")
    elif st == "caption":
        im = shade(im, "bottom", 0.55, 0.4)
        d = ImageDraw.Draw(im); toks = parse(lines[0] if lines else ""); plain = "".join(t for t, _ in toks)
        f = vibes.fit(d, plain, vibe, 88, W - 160); w = d.textlength(plain, font=f)
        bb = d.textbbox((0, 0), plain, font=f); h = bb[3] - bb[1]
        x, y = (W - w) / 2, H - 70 - h
        ov = Image.new("RGBA", (W, H)); ImageDraw.Draw(ov).rectangle(
            [x - 28, y - 22, x + w + 28, y + h + 22], fill=(8, 8, 10, 215), outline=(255, 255, 255, 230), width=3)
        im.paste(ov, (0, 0), ov); d = ImageDraw.Draw(im)
        for t, hot in toks:
            d.text((x, y - bb[1]), t, font=f, fill=accent if hot else (255, 255, 255)); x += d.textlength(t, font=f)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--project")
    ap.add_argument("--style", default="ko", choices=list(STYLES))
    ap.add_argument("--vibe", choices=list(vibes.VIBES))
    ap.add_argument("--frame"); ap.add_argument("--text", default="")
    ap.add_argument("--focus", default="0.5,0.5"); ap.add_argument("--zoom", type=float, default=1.0)
    ap.add_argument("--side", choices=["left", "right"])
    ap.add_argument("--point", default="0.62,0.42")
    for s in ("left", "right"):
        ap.add_argument(f"--{s}"); ap.add_argument(f"--{s}-focus", default="0.5,0.4")
        ap.add_argument(f"--{s}-zoom", type=float, default=1.0)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list:
        print("Thumbnail styles (vibe = default mood):")
        for k, (v, t) in STYLES.items():
            print(f"  {k:8} [{v:7}] {t}")
        return
    if not a.project:
        sys.exit("--project do")
    pdir = os.path.join(ROOT, "studio", "projects", a.project)
    out = a.out or os.path.join(pdir, f"thumb_{a.style}.jpg")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    make(a, pdir).save(out, quality=93)
    print(f"✓ DONE  {out}")


if __name__ == "__main__":
    main()
