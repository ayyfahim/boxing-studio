#!/usr/bin/env python3
"""
story.py — TITLE / STORY video, 6 styles (owner-level).

  python3 studio/tools/story.py <p> new --style countdown
  python3 studio/tools/story.py <p> build --format 16:9,9:16
  python3 studio/tools/story.py <p> build --no-vo
  python3 studio/tools/story.py <p> build --vibe legend         # mood = font + rang + awaaz (vibes.py)
  python3 studio/tools/story.py <p> build --engine edge         # default: Gemini (GEMINI_API_KEY)

Styles:
  countdown     "Top 5/10 X KOs" — #N cards, build-up + KO + slow-mo replay
  night         "The Night X Destroyed Y" — ek fight, round cards (window per round)
  story         VoteSport — montage hook + lower-third naam/record + narration
  life          "X: Full Story" — B&W photo chapters + fights
  greatest-hits BLTV — har fight ek chapter + asli commentary soundbite
  fast          tez compilation, narration NAHI, 1.5s cuts, SFX, short replay

story.json fields: style, vibe, voice (Gemini naam), title_card{title,sub}, format, outro{title},
  items[]: url/file, label, title, sub, window[s,e], ko[s,e], vo, after_vo,
           photos[], soundbites[[s,e]], replay(bool)
"""
import argparse, json, os, shutil, subprocess, sys
from PIL import Image, ImageDraw
import vibes
from common import pdir, dur, run, FORMATS, suffix
from voice import ENGINES, tts
try:
    from persons import center_x, crop_box_for_face
except Exception:
    def center_x(v, t): return 0.5
    def crop_box_for_face(iw, ih, ow, oh, cx):
        s = max(ow/iw, oh/ih); sw, sh = round(iw*s), round(ih*s)
        return sw, sh, int(min(sw-ow, max(0, cx*sw-ow/2))), int(max(0, (sh-oh)/2))

HERE = os.path.dirname(os.path.abspath(__file__))
VIBE = "brutal"  # build par style/--vibe se set hota hai

# style -> behaviour
STYLES = {
    "countdown":     dict(card="label", vo=True, replay=True, hook="montage", clip=2.6, bw=False, sfx=False),
    "night":         dict(card="round", vo=True, replay=True, hook="teaser",  clip=2.8, bw=False, sfx=False),
    "story":         dict(card="lower", vo=True, replay=True, hook="montage", clip=2.4, bw=False, sfx=False),
    "life":          dict(card="chapter", vo=True, replay=True, hook="montage", clip=4.0, bw=True,  sfx=False),
    "greatest-hits": dict(card="chapter", vo=True, replay=True, hook="montage", clip=2.8, bw=False, sfx=False),
    "fast":          dict(card="none",  vo=False, replay="short", hook="montage", clip=1.5, bw=False, sfx=True),
}


# ---------- scaffold ----------
def cmd_new(d, style):
    sj = os.path.join(d, "story.json")
    if os.path.exists(sj):
        print("story.json already hai:", sj); return
    tpl = {"style": style,
           "title_card": {"title": "TOP 5 KNOCKOUTS", "sub": "Fighter Name"},
           "format": "16:9",
           "items": [{"url": "<YouTube URL>", "label": "#5", "title": "A vs B",
                      "sub": "Year", "window": [0, 30], "ko": [20, 30],
                      "vo": "Number five.", "replay": True,
                      "photos": [], "soundbites": []}],
           "outro": {"title": "LIKE & SUBSCRIBE"}}
    json.dump(tpl, open(sj, "w"), indent=2)
    print("✓ bana:", sj, "\n  bharo (url/file, label, title, window, ko, vo), phir build.")


# ---------- text card png ----------
def card_png(path, ow, oh, title, sub=None, label=None, pos="center"):
    img = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    hot = vibes.get(VIBE)["accent"] + (255,)
    u = min(ow, oh)  # vertical video mein bhi lafz frame ke andar
    maxw = int(ow * 0.88)

    def put(x, y, text, f, fill, center=False):
        if center:
            x = (ow - d.textlength(text, font=f)) / 2
        d.text((x, y), text, font=f, fill=fill, stroke_width=max(2, f.size // 28), stroke_fill=(0, 0, 0, 255))

    if pos == "lower":
        base_y, x = int(oh * 0.74), int(ow * 0.05)
        tx = x + 32
        d.rectangle([x, base_y, x + 12, base_y + int(u * 0.19)], fill=hot)
        if label:
            put(tx, base_y - int(u * 0.13), label, vibes.fit(d, label, VIBE, u * 0.1, maxw - 40), hot)
        put(tx, base_y, title, vibes.fit(d, title, VIBE, u * 0.1, maxw - 40), (255, 255, 255, 255))
        if sub:
            put(tx, base_y + int(u * 0.13), sub, vibes.fit(d, sub, VIBE, u * 0.05, maxw - 40, "sub"), hot)
    else:
        rows = [(label, u * 0.3, "head", hot)] if label else []
        rows += [(ln, u * 0.17, "head", (255, 255, 255, 255)) for ln in title.split("\n") if ln]
        rows += [(sub, u * 0.075, "sub", hot)] if sub else []
        rows = [(t, vibes.fit(d, t, VIBE, size, maxw, role), c) for t, size, role, c in rows]
        boxes = [d.textbbox((0, 0), t, font=f) for t, f, _ in rows]
        gap = u * 0.045
        y = (oh - sum(b[3] - b[1] for b in boxes) - gap * (len(rows) - 1)) / 2
        for (t, f, c), b in zip(rows, boxes):
            put(0, y - b[1], t, f, c, center=True)
            y += b[3] - b[1] + gap
    img.save(path)


def sil(seconds):
    return ["-f", "lavfi", "-t", f"{seconds}", "-i", "anullsrc=r=48000:cl=stereo"]


def card_over_footage(tmp, name, ow, oh, title, sub, label, seconds, src, at, pos, bw):
    png = os.path.join(tmp, name + ".png")
    card_png(png, ow, oh, title, sub, label, pos)
    out = os.path.join(tmp, name + ".mp4")
    gray = ",hue=s=0" if bw else ""
    vf = (f"[0:v]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},"
          f"boxblur=10:1,eq=brightness=-0.12{gray},setsar=1[bg];[bg][1:v]overlay=0:0,fps=30,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(at), "-t", str(seconds), "-i", src, "-i", png]
        + sil(seconds) + ["-filter_complex", vf, "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", out])
    return out


def card_over_black(tmp, name, ow, oh, title, sub, label, seconds):
    png = os.path.join(tmp, name + ".png")
    card_png(png, ow, oh, title, sub, label, "center")
    out = os.path.join(tmp, name + ".mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-t", str(seconds),
         "-i", f"color=c=black:s={ow}x{oh}:r=30", "-i", png] + sil(seconds) +
        ["-filter_complex", "[0:v][1:v]overlay=0:0,format=yuv420p[v]", "-map", "[v]", "-map", "2:a",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", out])
    return out


def photo_clip(tmp, name, ow, oh, img, seconds, bw):
    """Ken-Burns photo beat (life style), optional B&W."""
    out = os.path.join(tmp, name + ".mp4")
    gray = ",hue=s=0,curves=preset=darker" if bw else ""
    vf = (f"scale={ow*1.15:.0f}:{oh*1.15:.0f}:force_original_aspect_ratio=increase,crop={ow*1.15:.0f}:{oh*1.15:.0f}{gray},"
          f"zoompan=z='min(zoom+0.0008,1.12)':d={int(seconds*30)}:s={ow}x{oh}:fps=30,setsar=1,format=yuv420p")
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", str(seconds), "-i", img] + sil(seconds) +
        ["-vf", vf, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", out])
    return out if os.path.exists(out) else None


def clip_segment(tmp, name, src, s, e, ow, oh, slow=1.0, reframe=True):
    out = os.path.join(tmp, name + ".mp4")
    cx = center_x(src, (s + e) / 2) if reframe else 0.5
    # reframe via cover+crop centered on faces
    vf = f"scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh}"
    if slow != 1.0:
        vf += f",setpts={slow}*PTS"
    vf += ",setsar=1,fps=30,format=yuv420p"
    af = f"atempo={1/slow}" if slow != 1.0 else "aresample=48000"
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(s), "-to", str(e), "-i", src,
         "-vf", vf, "-af", af, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
         "-c:a", "aac", "-b:a", "160k", out])
    return out


def mux_vo(tmp, name, seg, vo, duck=0.35):
    out = os.path.join(tmp, name + ".mp4")
    fc = (f"[0:a]aresample=48000,volume={duck}[a0];[1:a]aresample=48000,volume=1.9,adelay=150|150[a1];"
          "[a0][a1]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", seg, "-i", vo, "-filter_complex", fc,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", out])
    return out if os.path.exists(out) else seg


def warn_long(title, vo, seg):
    need, have = dur(vo) + 0.15, dur(seg)
    if need > have:
        print(f"⚠️  '{title}': narration {need:.1f}s hai par clip {have:.1f}s — aakhir kat jayega. "
              "window bara karo ya line chhoti.")


def hook_montage(tmp, ow, oh, items, style):
    """2-3 KO snippets back to back (fast), real audio, as the cold open."""
    bits = []
    for i, it in enumerate(items[:3]):
        src = it.get("_src"); ko = it.get("ko")
        if not (src and os.path.exists(src) and ko):
            continue
        s = max(ko[0], ko[1] - 2.2)
        bits.append(clip_segment(tmp, f"hk{i}", src, s, ko[1], ow, oh))
    if not bits:
        return None
    # concat bits
    out = os.path.join(tmp, "hook.mp4")
    ins = []
    for b in bits:
        ins += ["-i", b]
    n = len(bits)
    fc = "".join(f"[{j}:v]fps=30,scale={ow}:{oh},setsar=1[v{j}];[{j}:a]aresample=48000[a{j}];" for j in range(n))
    fc += "".join(f"[v{j}][a{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    run(["ffmpeg", "-y", "-v", "error"] + ins + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", out])
    return out if os.path.exists(out) else None


def cmd_build(d, pname, fmts, engine, no_vo, vibe=None):
    global VIBE
    sj = os.path.join(d, "story.json")
    if not os.path.exists(sj):
        sys.exit("story.json nahi — pehle: story.py " + pname + " new")
    S = json.load(open(sj))
    style = STYLES.get(S.get("style", "countdown"), STYLES["countdown"])
    VIBE = vibe or S.get("vibe") or vibes.STYLE_VIBE.get(S.get("style"), "brutal")
    vibes.get(VIBE)
    print(f"🎭 vibe: {VIBE}")
    say = dict(engine=engine, vibe=VIBE, voice=S.get("voice"), cache=os.path.join(d, ".voice"))
    srcdir = os.path.join(d, "src"); os.makedirs(srcdir, exist_ok=True)
    for it in S["items"]:
        if it.get("file"):
            it["_src"] = os.path.join(d, it["file"]); continue
        vid = os.path.join(srcdir, "s_" + str(abs(hash(it.get("url", ""))) % 10**8) + ".mp4")
        if not os.path.exists(vid) and it.get("url"):
            print("⬇️ ", it.get("title", it["url"]))
            run([sys.executable, os.path.join(HERE, "fetch.py"), it["url"], vid])
        it["_src"] = vid

    for fmt in [f.strip() for f in fmts.split(",")]:
        ow, oh = FORMATS[fmt]
        sfx = suffix(fmt)
        tmp = os.path.join(d, ".story" + (sfx or "_16x9"))
        shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        parts = []

        # HOOK (cold open)
        if style["hook"] in ("montage", "teaser"):
            hk = hook_montage(tmp, ow, oh, S["items"], style)
            if hk:
                parts.append(hk)

        # TITLE
        tc = S.get("title_card", {})
        bg = S["items"][0].get("_src") if S["items"] else None
        bg_at = S["items"][0].get("window", [0, 0])[0] if S["items"] else 0
        if bg:
            parts.append(card_over_footage(tmp, "title", ow, oh, tc.get("title", "TOP KNOCKOUTS"),
                                           tc.get("sub"), None, 3.0, bg, bg_at, "center", style["bw"]))
        else:
            parts.append(card_over_black(tmp, "title", ow, oh, tc.get("title", "TOP KNOCKOUTS"), tc.get("sub"), None, 3.0))

        # ITEMS
        for i, it in enumerate(S["items"]):
            src = it.get("_src")
            # life style: photo chapter first
            if style["bw"] and it.get("photos"):
                for pi, ph in enumerate(it["photos"]):
                    php = ph if os.path.isabs(ph) else os.path.join(d, ph)
                    if os.path.exists(php):
                        pc = photo_clip(tmp, f"ph{i}_{pi}", ow, oh, php, 3.2, True)
                        if pc:
                            parts.append(pc)
            if not src or not os.path.exists(src):
                continue
            w = it.get("window"); ko = it.get("ko")
            # CARD
            pos = {"label": "center", "round": "center", "lower": "lower",
                   "chapter": "center", "none": None}.get(style["card"])
            if pos is not None:
                parts.append(card_over_footage(tmp, f"c{i}", ow, oh, it.get("title", ""),
                                               it.get("sub"), it.get("label"), 2.2, src,
                                               (w[0] if w else 0), pos, style["bw"]))
            # BUILD-UP + narration
            if w:
                be = ko[0] if ko else w[1]
                if be - w[0] > 1:
                    seg = clip_segment(tmp, f"b{i}", src, w[0], be, ow, oh)
                    if it.get("vo") and style["vo"] and not no_vo:
                        vo = os.path.join(tmp, f"vo{i}.mp3")
                        if tts(it["vo"], vo, **say):
                            warn_long(it["title"], vo, seg)
                            seg = mux_vo(tmp, f"bv{i}", seg, vo)
                    parts.append(seg)
            # soundbite (greatest-hits) — real commentary snippet
            for si, sb in enumerate(it.get("soundbites", [])):
                parts.append(clip_segment(tmp, f"sb{i}_{si}", src, sb[0], sb[1], ow, oh))
            # KO (real audio)
            if ko:
                parts.append(clip_segment(tmp, f"k{i}", src, ko[0], ko[1], ow, oh))
                rep = it.get("replay", True) and style["replay"]
                if rep:
                    slow = 1.5 if style["replay"] == "short" else 1.8
                    parts.append(clip_segment(tmp, f"r{i}", src, ko[0], min(ko[1], ko[0] + (3 if style["replay"] == "short" else 6)), ow, oh, slow=slow))
            # after_vo (narrator wrap line over next moment) — optional
            if it.get("after_vo") and style["vo"] and not no_vo and w:
                vo = os.path.join(tmp, f"av{i}.mp3")
                if tts(it["after_vo"], vo, **say):
                    seg = clip_segment(tmp, f"a{i}", src, (ko[1] if ko else be), (ko[1] if ko else be) + 4, ow, oh)
                    warn_long(it["title"], vo, seg)
                    parts.append(mux_vo(tmp, f"av{i}c", seg, vo))

        # OUTRO
        if S.get("outro"):
            parts.append(card_over_black(tmp, "outro", ow, oh, S["outro"].get("title", "SUBSCRIBE"), None, None, 2.5))

        parts = [p for p in parts if p and os.path.exists(p)]
        n = len(parts)
        if n == 0:
            print("kuch nahi bana (sources?)"); continue
        ins = []
        for p in parts:
            ins += ["-i", p]
        fc = "".join(f"[{j}:v]fps=30,scale={ow}:{oh},setsar=1[v{j}];[{j}:a]aresample=48000[a{j}];" for j in range(n))
        fc += "".join(f"[v{j}][a{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
        out = os.path.join(d, "out", f"STORY{sfx}.mp4")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        r = run(["ffmpeg", "-y", "-v", "error"] + ins + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
        if r.returncode:
            print("concat fail:", r.stderr[-500:]); continue
        print(f"✓ DONE  {out}  ({dur(out):.0f}s, style={S.get('style')})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("action", choices=["new", "build"])
    ap.add_argument("--style", default="countdown", choices=list(STYLES))
    ap.add_argument("--format", default="16:9")
    ap.add_argument("--engine", default="auto", choices=ENGINES)
    ap.add_argument("--vibe", choices=list(vibes.VIBES))
    ap.add_argument("--no-vo", action="store_true")
    a = ap.parse_args()
    d = pdir(a.project)
    if a.action == "new":
        cmd_new(d, a.style)
    else:
        cmd_build(d, a.project, a.format, a.engine, a.no_vo, a.vibe)


if __name__ == "__main__":
    main()
