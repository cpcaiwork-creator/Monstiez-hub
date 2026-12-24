"""Daily update for MONSTIEZ HUB.

Fetches the newest videos from the official BABYMONSTER YouTube channel
(public RSS feed, no API key) and the official YG Japan site news
(RSS), and merges them with hand-added or
Claude-added items in data/manual.json. Writes data/updates.json.
"""
import json, re, sys, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "updates.json"
MANUAL = ROOT / "data" / "manual.json"
HANDLE = "https://www.youtube.com/@BABYMONSTER"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}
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
    """RSS feed first (exact dates). YouTube's feed sometimes answers 404/503
    for hours, so retry, then fall back to reading the channel's Videos page."""
    cid = channel_id()
    err = None
    for attempt in range(3):
        try:
            return youtube_rss(cid)
        except Exception as e:
            err = e
            time.sleep(10 * (attempt + 1))
    print(f"youtube RSS failed ({err}), using channel page instead", file=sys.stderr)
    return youtube_page()


def ago_to_date(text):
    m = re.search(r"(\d+)\s+(second|minute|hour|day|week|month|year)", text or "")
    now = datetime.now(timezone.utc)
    if not m:
        return now.isoformat(timespec="seconds")
    n, unit = int(m.group(1)), m.group(2)
    secs = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800,
            "month": 2592000, "year": 31536000}[unit]
    return datetime.fromtimestamp(now.timestamp() - n * secs, timezone.utc).isoformat(timespec="seconds")


def page_videos(url):
    """Videos listed in a YouTube page's ytInitialData (old and new layouts)."""
    html = get(url)
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    if not m:
        return []
    out = []

    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o or "gridVideoRenderer" in o:
                v = o.get("videoRenderer") or o.get("gridVideoRenderer")
                title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", [])) or v.get("title", {}).get("simpleText", "")
                owner = "".join(r.get("text", "") for r in (v.get("ownerText") or v.get("shortBylineText") or {}).get("runs", []))
                out.append((v.get("videoId"), title, v.get("publishedTimeText", {}).get("simpleText", ""), owner))
            elif "lockupViewModel" in o:
                v = o["lockupViewModel"]
                if v.get("contentType", "").endswith("VIDEO") or "contentId" in v:
                    meta = v.get("metadata", {}).get("lockupMetadataViewModel", {})
                    t = re.search(r"\d+\s+\w+\s+ago", json.dumps(meta))
                    out.append((v.get("contentId"), meta.get("title", {}).get("content", ""), t.group(0) if t else "", ""))
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(json.loads(m.group(1)))
    return out


def youtube_page():
    found = page_videos(HANDLE + "/videos")
    if not found:  # fall back to newest uploads in search, BABYMONSTER channel only
        found = [v for v in page_videos("https://www.youtube.com/results?search_query=BABYMONSTER&sp=CAI%253D")
                 if re.sub(r"[^a-z]", "", v[3].lower()) == "babymonster"]
    items, seen = [], set()
    for vid, title, ago, _ in found:
        if not vid or len(vid) != 11 or vid in seen or not title:
            continue
        seen.add(vid)
        items.append({
            "id": "yt-" + vid, "source": "youtube", "title": title.strip(),
            "date": ago_to_date(ago),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "image": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        })
    if not items:
        raise RuntimeError("no videos found on channel page")
    return items[:15]


def youtube_rss(cid):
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
    prev = load(OUT, {"items": []})
    old = prev.get("items", [])
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = prev.get("status", {})
    manual = load(MANUAL, {"items": []}).get("items", [])
    try:
        yt = youtube()
        known = {i["id"]: i.get("date") for i in old if i.get("source") == "youtube"}
        for i in yt:  # keep exact dates we already had
            if known.get(i["id"]):
                i["date"] = known[i["id"]]
        print(f"youtube: {len(yt)} videos")
        status["youtube"] = {"ok": True, "at": now, "count": len(yt)}
    except Exception as err:  # keep yesterday's videos if YouTube fails
        print(f"youtube failed: {err}", file=sys.stderr)
        status["youtube"] = {"ok": False, "at": now, "error": str(err)[:200],
                             "last_ok": status.get("youtube", {}).get("at") if status.get("youtube", {}).get("ok") else status.get("youtube", {}).get("last_ok")}
        yt = [i for i in old if i.get("source") == "youtube"]

    try:
        yg = yg_japan()[:15]
        print(f"yg japan: {len(yg)} posts")
        status["yg"] = {"ok": True, "at": now, "count": len(yg)}
    except Exception as err:
        print(f"yg japan failed: {err}", file=sys.stderr)
        status["yg"] = {"ok": False, "at": now, "error": str(err)[:200],
                        "last_ok": status.get("yg", {}).get("at") if status.get("yg", {}).get("ok") else status.get("yg", {}).get("last_ok")}
        yg = [i for i in old if i.get("source") == "yg"]

    merged = {}
    for item in old + yt + yg + manual:
        if item.get("id") and item.get("title"):
            merged[item["id"]] = item
    items = sorted(merged.values(), key=lambda i: i.get("date", ""), reverse=True)[:KEEP]

    mstat = load(MANUAL, {}).get("checked")
    if mstat:
        status["check"] = mstat
    new = {"updated": now, "status": status, "items": items}
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(items)} items")
    failed = [k for k in ("youtube", "yg") if not status.get(k, {}).get("ok")]
    (ROOT / "data" / ".failed").write_text(" ".join(failed))


if __name__ == "__main__":
    main()
