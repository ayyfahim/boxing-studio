#!/usr/bin/env python3
"""
fetch.py — ek YouTube full fight download karo (yt-dlp).

  python3 studio/tools/fetch.py "<URL>" studio/projects/<p>/raw.mp4
  python3 studio/tools/fetch.py "<URL>" studio/projects/<p>/raw.mp4 --h 720
  python3 studio/tools/fetch.py "<URL>" --check          # sirf verify (download nahi)
  python3 studio/tools/fetch.py "<URL>" out.mp4 --cookies-from-browser chrome

- YouTube kabhi "Sign in to confirm you're not a bot" maangta hai -> browser cookies chahiye.
  Default: khud chrome/safari/firefox try karta hai. Apna browser --cookies-from-browser se do.
- Sirf tumhari apni / free full-fight uploads. Doosre channel ki edited video source nahi.
"""
import argparse, os, re, subprocess, sys, time

BROWSERS = ["chrome", "safari", "brave", "edge", "firefox"]


# YouTube ki aarzi (temporary) rok — thori der baad khud khul jaati hai
BUSY = re.compile(r"HTTP Error 429|Too Many Requests|HTTP Error 403|not a bot|Requested format is not available|"
                  r"Failed to extract any player response", re.I)
WAITS = [15, 30, 60, 90, 120]  # har dafa zyada intezaar (kul ~5 min)


def attempt(cmd_for, cands, waits=WAITS):
    """Har cookie option try karo; rok aarzi ho to ruk kar dobara. -> (ck, stdout) ya (None, error)."""
    err = ""
    for n in range(len(waits) + 1):
        busy = []
        for ck in cands:
            # stdout pakdo, magar error bhi rakho taake wajah pata chale
            r = subprocess.run(cmd_for(ck), capture_output=True, text=True)
            if r.returncode == 0:
                return ck, r.stdout.strip()
            lines = [ln for ln in r.stderr.splitlines() if ln.startswith("ERROR")]
            if BUSY.search(r.stderr):
                busy.append(ck)
                err = (lines or [r.stderr.strip()])[-1][:200]
            elif not ck:
                return None, (lines or [r.stderr.strip()])[-1][:200]  # pakki ghalti (private / deleted / ghalat link)
        if not busy or n == len(waits):
            break
        print(f"⏳ YouTube abhi busy hai — {waits[n]}s ruk kar dobara ({n + 1}/{len(waits)})", flush=True)
        time.sleep(waits[n])
        cands = busy
    return None, err


def cookie_args(pref=None):
    """Return a list of candidate cookie-arg lists to try, in order."""
    cands = [[]]  # first try with no cookies
    order = ([pref] if pref else []) + BROWSERS
    for b in order:
        cands.append(["--cookies-from-browser", b])
    return cands


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out", nargs="?", help="output mp4 path")
    ap.add_argument("--h", type=int, default=720, help="max height (480/720/1080)")
    ap.add_argument("--check", action="store_true", help="sirf URL verify karo")
    ap.add_argument("--cookies-from-browser", dest="browser", help="chrome/safari/firefox…")
    a = ap.parse_args()

    if not a.url.startswith("http"):
        # ytsearch fallback (naam diya ho to)
        a.url = f"ytsearch1:{a.url}"

    cands = cookie_args(a.browser)

    if a.check:
        ck, info = attempt(lambda ck: ["yt-dlp", "--simulate"] + ck +
                           ["--print", "%(title)s | %(duration>%H:%M:%S)s | %(channel)s", a.url], cands)
        if ck is None:
            sys.exit(f"❌ reachable nahi: {info}")
        print("✅", info + (f"  (via {ck[1]} cookies)" if ck else ""))
        return

    if not a.out:
        sys.exit("output path do, e.g. studio/projects/myfight/raw.mp4")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)

    fmt = f"bv*[height<={a.h}][ext=mp4]+ba[ext=m4a]/b[height<={a.h}]/best"
    print(f"⬇️  downloading -> {a.out} (max {a.h}p)…")
    ck, info = attempt(lambda ck: ["yt-dlp", "-f", fmt, "--merge-output-format", "mp4",
                                   "-o", a.out, "--no-playlist"] + ck + [a.url], cands)
    if ck is None or not os.path.exists(a.out):
        sys.exit(f"❌ download fail: {info}\n   URL check karo, thori der baad dobara, ya --cookies-from-browser chrome")
    mb = os.path.getsize(a.out) / 1e6
    print(f"✓ DONE  {a.out}  ({mb:.0f} MB)" + (f" (via {ck[1]} cookies)" if ck else ""))


if __name__ == "__main__":
    main()
