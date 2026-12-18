"""Find a freely licensed photo of each BABYMONSTER member on Wikimedia Commons.

Saves a small copy to img/members/<id>.jpg and the photo credits to
data/members.json. Only Creative Commons / public domain photos are used,
and the credit (author + license + link) is shown on the site.
"""
import json, re, sys, time, urllib.error, urllib.parse, urllib.request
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
    for attempt in range(5):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                data = json.load(r)
        except urllib.error.HTTPError as err:
            if err.code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            raise
        if "too-busy" in json.dumps(data.get("error", {})):
            time.sleep(10 * (attempt + 1))
            continue
        break
    if "query" not in data:
        raise RuntimeError(json.dumps(data)[:300])
    return data


def strip(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def cat_members(cat, kind):
    out, cont = [], {}
    while True:
        res = api(action="query", list="categorymembers", cmtitle=cat, cmtype=kind,
                  cmlimit=500, **cont)
        out += [m["title"] for m in res["query"]["categorymembers"]]
        if "continue" not in res:
            return out
        cont = {"cmcontinue": res["continue"]["cmcontinue"]}


_ALL = None


def all_files():
    """Every image in Category:Babymonster and its subcategories (2 levels)."""
    global _ALL
    if _ALL is None:
        files, cats, seen = {}, ["Category:Babymonster"], set()
        for depth in range(3):
            nxt = []
            for c in cats:
                if c in seen:
                    continue
                seen.add(c)
                for f in cat_members(c, "file"):
                    files.setdefault(f, set()).add(c)
                if depth < 2:
                    nxt += cat_members(c, "subcat")
            cats = nxt
        _ALL = files
        print(f"found {len(files)} files in {len(seen)} categories")
    return _ALL


def candidates(name):
    out = []
    for f, cats in all_files().items():
        if not re.search(r"\.(jpe?g|png|webp)$", f, re.I):
            continue
        in_cat = any(name.lower() in c.lower() for c in cats)
        if in_cat or name.lower() in f.lower():
            out.append((f, in_cat))
    return out


def score(item, name):
    title, in_cat = item
    t = title.lower()
    s = 0
    if name.lower() in t or in_cat:
        s += 10
    s -= 6 * sum(1 for o in OTHERS if o != name and o.lower() in t)  # group shots
    if "babymonster" in t.replace(" ", ""):
        s += 2
    return s


def pick(name):
    items = sorted(candidates(name), key=lambda t: -score(t, name))
    for item in items[:12]:
        if score(item, name) < 10:
            break
        title = item[0]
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
        if credits.get(mid, {}).get("manual"):
            print(f"{name}: keeping the photo chosen by the site owner")
            continue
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
