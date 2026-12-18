"""Download official album covers for the 音樂 tab (Apple Music / iTunes search).

Covers already downloaded are kept. Writes data/covers.json: {release id: image path}.
"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "monstiez-hub-fan-site/1.0"}
# release id on the site -> title to look for
RELEASES = {
    "r-deserve": "DESERVE", "r-shit": "SUGAR HONEY ICE TEA", "r-choom": "CHOOM",
    "r-wegoup": "WE GO UP", "r-hotsauce": "HOT SAUCE", "r-drip": "DRIP",
    "r-forever": "FOREVER", "r-sheesh": "BABYMONS7ER", "r-batterup": "BATTER UP",
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def search(title):
    for country in ("kr", "us", "jp", "tw"):
        q = urllib.parse.urlencode({"term": f"BABYMONSTER {title}", "entity": "album",
                                    "country": country, "limit": 50})
        req = urllib.request.Request("https://itunes.apple.com/search?" + q, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)["results"]
        time.sleep(1)
        hits = [a for a in res if "babymonster" in norm(a.get("artistName", ""))]
        # exact title first, then title + " - Single"/"- EP", then contains
        for test in (lambda n: n == norm(title),
                     lambda n: n.startswith(norm(title)) and len(n) <= len(norm(title)) + 8,
                     lambda n: norm(title) in n):
            for a in hits:
                if test(norm(a.get("collectionName", ""))):
                    return a
    return None


def main():
    out = ROOT / "data" / "covers.json"
    covers = json.loads(out.read_text()) if out.exists() else {}
    (ROOT / "img" / "covers").mkdir(parents=True, exist_ok=True)
    for rid, title in RELEASES.items():
        path = f"img/covers/{rid}.jpg"
        if rid in covers and (ROOT / path).exists():
            continue
        try:
            a = search(title)
            if not a:
                print(f"{title}: no cover found")
                continue
            url = a["artworkUrl100"].replace("100x100bb", "600x600bb")
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                (ROOT / path).write_bytes(r.read())
            covers[rid] = path
            print(f"{title}: {a['collectionName']}")
        except Exception as err:
            print(f"{title}: failed: {err}", file=sys.stderr)
    out.write_text(json.dumps(covers, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
