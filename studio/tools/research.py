#!/usr/bin/env python3
"""
research.py — facts Wikipedia se (andaza kabhi nahi). Narration/Top-5 ke liye.

  python3 studio/tools/research.py page "Muhammad Ali"            # summary + key facts
  python3 studio/tools/research.py record "Anthony Joshua"        # boxing record (jahan mile)
  python3 studio/tools/research.py photos "Muhammad Ali" --project <p> --n 8

- Free-license Wikipedia photos -> studio/projects/<p>/photos/ + CREDITS.txt (description mein credit do).
- Sirf wahi fact likho jo yahan mile ya screen par dikhe.
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

UA = "BoxingStudio/1.0 (personal highlight tool)"
API = "https://en.wikipedia.org/w/api.php"
REST = "https://en.wikipedia.org/api/rest_v1"


def get(url, tries=5):
    """Wikipedia 'busy' (429/503) kahe to utna ruk kar dobara jitna wo kehta hai."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or n == tries - 1:
                raise
            ra = e.headers.get("Retry-After", "")
            wait = min(60, max(int(ra) if ra.isdigit() else 0, 2 ** n))
            print(f"⏳ Wikipedia busy hai — {wait}s ruk kar dobara", file=sys.stderr, flush=True)
            time.sleep(wait)


def jget(url):
    return json.loads(get(url))


def summary(title):
    t = urllib.parse.quote(title.replace(" ", "_"))
    try:
        return jget(f"{REST}/page/summary/{t}")
    except Exception as e:
        return {"error": str(e)}


def cmd_page(title):
    s = summary(title)
    if s.get("error"):
        sys.exit("Wikipedia se nahi mila: " + s["error"])
    print("📄", s.get("title"))
    if s.get("description"):
        print("   ", s["description"])
    print()
    print(s.get("extract", "")[:1200])
    print("\n🔗", s.get("content_urls", {}).get("desktop", {}).get("page", ""))


def cmd_record(fighter):
    # pull the article wikitext and grep the infobox record line
    t = urllib.parse.quote(fighter)
    url = f"{API}?action=query&prop=revisions&rvprop=content&rvslots=main&format=json&titles={t}"
    try:
        data = jget(url)
    except Exception as e:
        sys.exit("fail: " + str(e))
    pages = data.get("query", {}).get("pages", {})
    txt = ""
    for p in pages.values():
        try:
            txt = p["revisions"][0]["slots"]["main"]["*"]
        except Exception:
            pass
    print("🥊", fighter, "— record (Wikipedia infobox):")
    found = False
    for key in ["total", "wins", "losses", "draws", "KO", "ko"]:
        for m in re.finditer(r"\|\s*%s\w*\s*=\s*([^\n|]+)" % key, txt, re.I):
            val = m.group(1).strip()
            if val and val[0].isdigit():
                print(f"   {key:8}: {val}")
                found = True
                break
    if not found:
        print("   infobox se record saaf nahi mila — page se khud parho:")
        cmd_page(fighter)


def cmd_photos(fighter, project, n):
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    pdir = os.path.join(root, "studio", "projects", project, "photos")
    os.makedirs(pdir, exist_ok=True)
    t = urllib.parse.quote(fighter)
    # ek hi request mein saari photos ki info (har photo par alag request = "too many requests")
    data = jget(f"{API}?action=query&generator=images&gimlimit=60&redirects=1&prop=imageinfo"
                f"&iiprop=url|extmetadata&iiurlwidth=1920&format=json&titles={t}")
    creds = []
    for p in data.get("query", {}).get("pages", {}).values():
        if len(creds) >= n:
            break
        nm, ii = p.get("title", ""), p.get("imageinfo", [])
        if not ii or not re.search(r"\.(jpg|jpeg|png)$", nm, re.I) or re.search("logo|icon", nm, re.I):
            continue
        meta = ii[0].get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if "fair use" in lic.lower() or "non-free" in lic.lower():
            continue
        fn = re.sub(r"[^\w.-]", "_", nm.replace("File:", ""))
        try:
            img = get(ii[0].get("thumburl") or ii[0]["url"])
        except OSError as e:
            print(f"  ! {fn}: {e}")
            continue
        with open(os.path.join(pdir, fn), "wb") as f:
            f.write(img)
        author = re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip() or "Wikimedia"
        creds.append(f"{fn} — {author} — {lic}")
    open(os.path.join(pdir, "CREDITS.txt"), "w").write("\n".join(creds))
    print(f"✓ {len(creds)} photos -> {pdir}")
    print("  CREDITS.txt mein license — description mein credit do.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["page", "record", "photos"])
    ap.add_argument("query")
    ap.add_argument("--project")
    ap.add_argument("--n", type=int, default=8)
    a = ap.parse_args()
    if a.action == "page":
        cmd_page(a.query)
    elif a.action == "record":
        cmd_record(a.query)
    else:
        if not a.project:
            sys.exit("--project do")
        cmd_photos(a.query, a.project, a.n)


if __name__ == "__main__":
    main()
