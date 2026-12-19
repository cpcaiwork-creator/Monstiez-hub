"""Track lists for albums -> data/tracks.json.

For every release, looks up the album on iTunes to get its songs, then finds
each song on YouTube (official M/V on the BABYMONSTER channel first, else the
song from "BABYMONSTER - Topic" or the BABYMONSTER channel). Songs not found
get no url; the app then opens a YouTube search for that song.
Runs in the daily GitHub job; keeps what it already found.
"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from covers import RELEASES, search, norm, UA as IUA
from links import UA

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "tracks.json"
SKIP = re.compile(r"\b(inst\.?|instrumental|sped up|slowed|remix|ver\.)\b", re.I)


def songs_of(album):
    for country in ("kr", "us", "jp", "tw"):
        q = urllib.parse.urlencode({"id": album["collectionId"], "entity": "song", "country": country})
        req = urllib.request.Request("https://itunes.apple.com/lookup?" + q, headers=IUA)
        with urllib.request.urlopen(req, timeout=30) as r:
            res = [x for x in json.load(r)["results"] if x.get("wrapperType") == "track"]
        time.sleep(1)
        if res:
            res.sort(key=lambda x: (x.get("discNumber", 1), x.get("trackNumber", 0)))
            out, seen = [], set()
            for x in res:
                n = x.get("trackName", "").strip()
                if not n or SKIP.search(n) or norm(n) in seen:
                    continue
                seen.add(norm(n))
                out.append({"n": n})
            return out
    return []


def yt_videos(query):
    q = urllib.parse.urlencode({"search_query": query})
    req = urllib.request.Request("https://www.youtube.com/results?" + q, headers=UA)
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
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
    if m:
        walk(json.loads(m.group(1)))
    out = []
    for v in vids:
        title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
        owner = "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", []))
        out.append((v["videoId"], title, norm(owner)))
    return out


def key(name):
    # "춤 (CHOOM)" -> "choom"; keep Korean-only names as they are
    k = norm(name)
    return k if k else name.strip().lower()


def find(song):
    k = key(song)
    best = None
    for vid, title, owner in yt_videos(f"BABYMONSTER {song}"):
        t = title.upper()
        if k not in norm(title) and k not in title.lower():
            continue
        if owner not in ("babymonster", "babymonstertopic"):
            continue
        bad = any(w in t for w in ("TEASER", "BEHIND", "SHORTS", "REACTION", "SPOILER", "HIGHLIGHT", "INST"))
        if bad:
            continue
        mv = owner == "babymonster" and ("M/V" in t or " MV" in t)
        score = 5 if mv else 3 if owner == "babymonstertopic" else 2 if "PERFORMANCE" not in t else 1
        if not best or score > best[0]:
            best = (score, vid, mv)
    time.sleep(1)
    return best


def main():
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    for rid, title in RELEASES.items():
        try:
            if rid not in data:
                a = search(title)
                if not a:
                    print(f"{title}: album not found")
                    continue
                data[rid] = songs_of(a)
                print(f"{title}: {a['collectionName']} – {len(data[rid])} songs")
            for s in data[rid]:
                if s.get("url"):
                    continue
                b = find(s["n"])
                if b:
                    s["url"] = "https://www.youtube.com/watch?v=" + b[1]
                    if b[2]:
                        s["mv"] = 1
                print(f"  {s['n']}: {s.get('url', 'not found')}{' (MV)' if s.get('mv') else ''}")
        except Exception as e:
            print(f"{title}: error {e}", file=sys.stderr)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
