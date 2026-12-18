"""Find a freely licensed photo of each BABYMONSTER member on Wikimedia Commons.

Saves a small copy to img/members/<id>.jpg and the photo credits to
data/members.json. Only Creative Commons / public domain photos are used,
and the credit (author + license + link) is shown on the site.
"""
import json, re, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "monstiez-hub-fan-site/1.0 (personal fan page; GitHub Actions)"}
MEMBERS = {"ruka": "Ruka", "pharita": "Pharita", "asa": "Asa", "ahyeon": "Ahyeon",
           "rami": "Rami", "rora": "Rora", "chiquita": "Chiquita"}
OTHERS = set(MEMBERS.values())
OK_LICENSE = re.compile(r"^(CC BY|CC0|Public domain|PD)", re.I)


def api(**params):
    params.update(format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        data = json.load(r)
    if "query" not in data:
        raise RuntimeError(json.dumps(data)[:300])
    return data


def strip(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def candidates(name):
    seen = []
    for q in (f'intitle:"{name}" Babymonster', f'"{name}" Babymonster', f'"{name}" BABYMONSTER'):
        res = api(action="query", list="search", srsearch=q, srnamespace=6, srlimit=30)
        for hit in res["query"].get("search", []):
            t = hit["title"]
            if t not in seen and re.search(r"\.(jpe?g|png|webp)$", t, re.I):
                seen.append(t)
    return seen


def score(title, name):
    t = title.lower()
    s = 0
    if name.lower() in t:
        s += 10
    s -= 6 * sum(1 for o in OTHERS if o != name and o.lower() in t)  # group shots
    if "babymonster" in t.replace(" ", ""):
        s += 2
    return s


def pick(name):
    titles = sorted(candidates(name), key=lambda t: -score(t, name))
    for title in titles[:12]:
        if score(title, name) < 10:
            break
        info = api(action="query", titles=title, prop="imageinfo",
                   iiprop="url|extmetadata|size", iiurlwidth=480)["query"]["pages"][0]
        ii = (info.get("imageinfo") or [None])[0]
        if not ii:
            continue
        meta = ii.get("extmetadata", {})
        lic = strip(meta.get("LicenseShortName", {}).get("value"))
        if not OK_LICENSE.match(lic):
            continue
        return {"file": title, "thumb": ii["thumburl"], "page": ii["descriptionurl"],
                "author": strip(meta.get("Artist", {}).get("value"))[:80] or "Unknown",
                "license": lic}
    return None


def main():
    out = ROOT / "data" / "members.json"
    old = json.loads(out.read_text()) if out.exists() else {}
    credits = dict(old)
    for mid, name in MEMBERS.items():
        try:
            p = pick(name)
        except Exception as err:
            print(f"{name}: lookup failed: {err}", file=sys.stderr)
            continue
        if not p:
            print(f"{name}: no free photo found")
            continue
        req = urllib.request.Request(p["thumb"], headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            (ROOT / "img" / "members" / f"{mid}.jpg").write_bytes(r.read())
        credits[mid] = {"img": f"img/members/{mid}.jpg", "author": p["author"],
                        "license": p["license"], "source": p["page"], "file": p["file"]}
        print(f"{name}: {p['file']} ({p['license']}, {p['author']})")
    out.write_text(json.dumps(credits, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
