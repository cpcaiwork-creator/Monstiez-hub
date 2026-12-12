"""Daily update for MONSTIEZ HUB.

Fetches the newest videos from the official BABYMONSTER YouTube channel
(public RSS feed, no API key) and the official YG Japan site news
(RSS), and merges them with hand-added or
Claude-added items in data/manual.json. Writes data/updates.json.
"""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "updates.json"
MANUAL = ROOT / "data" / "manual.json"
HANDLE = "https://www.youtube.com/@BABYMONSTER"
UA = {"User-Agent": "Mozilla/5.0 (monstiez-hub daily update)", "Accept-Language": "en"}
KEEP = 60


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def channel_id():
    html = get(HANDLE)
    for pat in (r'"externalId":"(UC[\w-]{22})"', r'"channelId":"(UC[\w-]{22})"',
                r'channel_id=(UC[\w-]{22})', r'/channel/(UC[\w-]{22})'):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    raise RuntimeError("could not find channel id")


def youtube():
    cid = channel_id()
    xml = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
          "media": "http://search.yahoo.com/mrss/"}
    items = []
    for e in ET.fromstring(xml).findall("a:entry", ns):
        vid = e.findtext("yt:videoId", default="", namespaces=ns)
        if not vid:
            continue
        items.append({
            "id": "yt-" + vid,
            "source": "youtube",
            "title": e.findtext("a:title", default="", namespaces=ns).strip(),
            "date": e.findtext("a:published", default="", namespaces=ns),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "image": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        })
    return items


YG_JP_FEEDS = ["https://yg-babymonster-official.jp/news/feed/", "https://yg-babymonster-official.jp/feed/"]


def yg_japan():
    """Official Japanese site (WordPress): read its RSS feed."""
    from email.utils import parsedate_to_datetime
    last = None
    for url in YG_JP_FEEDS:
        try:
            root = ET.fromstring(get(url).encode("utf-8"))
        except Exception as err:
            last = err
            continue
        items = []
        for it in root.iter("item"):
            link = (it.findtext("link") or "").strip()
            title = (it.findtext("title") or "").strip()
            if not link.startswith("https://") or not title:
                continue
            try:
                date = parsedate_to_datetime(it.findtext("pubDate")).isoformat()
            except Exception:
                date = ""
            m = re.search(r"/(\d+)/?$", link)
            items.append({"id": "ygjp-" + (m.group(1) if m else link), "source": "yg",
                          "title": title, "date": date, "url": link, "summary": "YG 日本官網"})
        if items:
            return items
    raise RuntimeError(f"no YG Japan feed: {last}")


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def main():
    old = load(OUT, {"items": []}).get("items", [])
    manual = load(MANUAL, {"items": []}).get("items", [])
    try:
        yt = youtube()
        print(f"youtube: {len(yt)} videos")
    except Exception as err:  # keep yesterday's videos if YouTube fails
        print(f"youtube failed: {err}", file=sys.stderr)
        yt = [i for i in old if i.get("source") == "youtube"]

    try:
        yg = yg_japan()[:15]
        print(f"yg japan: {len(yg)} posts")
    except Exception as err:
        print(f"yg japan failed: {err}", file=sys.stderr)
        yg = [i for i in old if i.get("source") == "yg"]

    merged = {}
    for item in old + yt + yg + manual:
        if item.get("id") and item.get("title"):
            merged[item["id"]] = item
    items = sorted(merged.values(), key=lambda i: i.get("date", ""), reverse=True)[:KEEP]

    new = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "items": items}
    if [i["id"] for i in items] == [i.get("id") for i in old] and items == old:
        print("no changes")
        return
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(items)} items")


if __name__ == "__main__":
    main()
