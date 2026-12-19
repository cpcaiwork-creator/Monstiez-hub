"""Finds each release's official music video on YouTube -> data/links.json.

Runs in the daily GitHub job. Keeps links it already found. If a song can't be
found, the app falls back to a YouTube search for that song.
"""
import json, re, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "links.json"
# release id -> title song to look for
SONGS = {
    "r-deserve": "DESERVE", "r-shit": "SUGAR HONEY ICE TEA", "r-choom": "CHOOM",
    "r-wegoup": "WE GO UP", "r-hotsauce": "HOT SAUCE", "r-drip": "DRIP",
    "r-forever": "FOREVER", "r-sheesh": "SHEESH", "r-batterup": "BATTER UP",
}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find(song):
    q = urllib.parse.urlencode({"search_query": f"BABYMONSTER {song} M/V"})
    req = urllib.request.Request("https://www.youtube.com/results?" + q, headers=UA)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    if not m:
        raise RuntimeError("no search data")
    vids = []

    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                vids.append(o["videoRenderer"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(m.group(1)))
    best = None
    for v in vids:
        title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
        owner = "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", []))
        if norm(owner) != "babymonster" or norm(song) not in norm(title):
            continue
        t = title.upper()
        score = (("M/V" in t or " MV" in t or "MUSIC VIDEO" in t) * 4
                 - any(w in t for w in ("TEASER", "PERFORMANCE", "DANCE", "BEHIND", "LIVE", "SHORTS", "LYRIC")) * 3)
        if best is None or score > best[0]:
            best = (score, v["videoId"], title)
    return best


def main():
    links = json.loads(OUT.read_text()) if OUT.exists() else {}
    for rid, song in SONGS.items():
        if rid in links:
            continue
        try:
            b = find(song)
            if b and b[0] > 0:
                links[rid] = {"url": "https://www.youtube.com/watch?v=" + b[1], "title": b[2]}
                print(f"{song}: {b[2]} ({b[1]})")
            else:
                print(f"{song}: no official MV found, app will use a search link")
        except Exception as e:
            print(f"{song}: error {e}")
    OUT.write_text(json.dumps(links, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
