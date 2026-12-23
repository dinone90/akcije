"""Skida najnoviju dnevnu arhivu cjenika i sprema akcije za Osijek u data.json."""
import csv, io, json, sys, zipfile, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
CHAINS = ["konzum","lidl","kaufland","spar","plodine","eurospin","studenac","ktc","ntl","boso","dm","bipa"]

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0

def download():
    for back in range(5):  # ako današnja arhiva još ne postoji, uzmi zadnju
        day = str(dt.date.today() - dt.timedelta(days=back))
        req = urllib.request.Request(f"https://api.cijene.dev/v0/archive/{day}.zip",
                                     headers={"User-Agent": "akcije-osijek"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return day, io.BytesIO(r.read())
        except OSError as e:
            print(day, e)
    sys.exit("Arhiva nije dostupna")

def build(day, src):
    items, chains = [], {}
    with zipfile.ZipFile(src) as z:
        names = set(z.namelist())
        def rows(path):
            return csv.DictReader(io.TextIOWrapper(z.open(path), "utf-8"))
        for c in CHAINS:
            if f"{c}/prices.csv" not in names: continue
            stores = {s["store_id"] for s in rows(f"{c}/stores.csv")
                      if s["city"].strip().casefold() == "osijek"}
            if not stores or c in("petrol","ina","tifon","shell","tisak","inovine","petcentar","zoocity","boskovic"): continue
            products = {p["product_id"]: p for p in rows(f"{c}/products.csv")}
            best = {}
            for r in rows(f"{c}/prices.csv"):
                sale = num(r.get("special_price"))
                if r["store_id"] not in stores or sale <= 0 or r.get("available") == "0": continue
                pid = r["product_id"]
                old = best.get(pid)
                seen = (old[2] if old else set()) | {r["store_id"]}
                if not old or sale < old[0]: old = (sale, r, seen)
                best[pid] = (old[0], old[1], seen)
            for pid, (sale, r, seen) in best.items():
                p = products.get(pid)
                if not p: continue
                ref = num(r.get("best_price_30")) or num(r.get("price"))
                items.append({"c": c, "n": p["name"], "b": p["brand"], "q": p["quantity"],
                              "s": sale, "o": ref if ref > sale else None,
                              "d": round((1 - sale / ref) * 100) if ref > sale else 0,
                              "st": len(seen)})
            chains[c] = len(best)
    return {"date": day, "chains": chains, "items": items, "updated":dt.datetime.now(ZoneInfo("Europe/Zagreb")).strftime("%d.%m.%Y. u %H:%M")}

if __name__ == "__main__":
    data = build(*download())
    if not data["items"]: sys.exit("Nema akcija: zadržavam staru objavu")
    json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(data["date"], data["chains"])
