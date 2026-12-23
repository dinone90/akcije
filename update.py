"""Akcije za Osijek: usporedba po barkodu, povijest cijena i novo danas."""
import csv, io, json, os, sys, zipfile, datetime as dt, urllib.request
from zoneinfo import ZoneInfo

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "akcije-osijek"})
    with urllib.request.urlopen(req, timeout=300) as r: return r.read()

def download():
    for back in range(5):
        day = str(dt.date.today() - dt.timedelta(days=back))
        try: return day, io.BytesIO(get(f"https://api.cijene.dev/v0/archive/{day}.zip"))
        except OSError as e: print(day, e)
    sys.exit("Arhiva nije dostupna")

def previous():
    try: return json.loads(get(os.environ["SITE"].rstrip("/") + "/data.json"))
    except (KeyError, OSError, ValueError) as e:
        print("Nema prethodnih podataka:", e); return {}

def build(day, src, prev):
    items, chains, prices = [], {}, {}
    old = {(i["c"], i["n"], i["q"]): i.get("h", []) for i in prev.get("items", [])}
    since = prev.get("since", day)
    with zipfile.ZipFile(src) as z:
        names = set(z.namelist())
        def rows(p): return csv.DictReader(io.TextIOWrapper(z.open(p), "utf-8"))
        for c in sorted({n.split("/")[0] for n in names if n.endswith("/prices.csv")}):
            stores = {s["store_id"] for s in rows(f"{c}/stores.csv")
                      if c == "dm" or s["city"].strip().casefold() == "osijek"}
            if not stores: continue
            products = {p["product_id"]: p for p in rows(f"{c}/products.csv")}
            best = {}
            for r in rows(f"{c}/prices.csv"):
                if r["store_id"] not in stores or r.get("available") == "0": continue
                pid, sale = r["product_id"], num(r.get("special_price"))
                now = sale or num(r.get("price"))
                code = products.get(pid, {}).get("barcode", "")
                if now > 0 and code.isdigit() and len(code) >= 8:
                    m = prices.setdefault(code, {})
                    m[c] = min(now, m.get(c, now))
                if sale > 0:
                    b = best.setdefault(pid, [sale, r, set()])
                    if sale < b[0]: b[0], b[1] = sale, r
                    b[2].add(r["store_id"])
            for pid, (sale, r, seen) in best.items():
                p = products.get(pid)
                if not p: continue
                ref = num(r.get("best_price_30")) or num(r.get("price"))
                prior = old.get((c, p["name"], p["quantity"]))
                h = [x for x in prior or [] if x[0] != day][-13:] + [[day, sale]]
                items.append({"c": c, "n": p["name"], "b": p["brand"], "q": p["quantity"],
                    "k": p.get("barcode", ""), "s": sale, "o": ref if ref > sale else None,
                    "d": round((1 - sale / ref) * 100) if ref > sale else 0,
                    "st": len(seen), "h": h, "new": h[0][0] == day and since < day})
            if best: chains[c] = len(best)
    cmp = {i["k"]: prices[i["k"]] for i in items if len(prices.get(i["k"], {})) > 1}
    now = dt.datetime.now(ZoneInfo("Europe/Zagreb")).strftime("%d.%m.%Y. u %H:%M")
    return {"date": day, "since": since, "updated": now, "chains": chains, "items": items, "cmp": cmp}

if __name__ == "__main__":
    data = build(*download(), previous())
    if not data["items"]: sys.exit("Nema akcija: zadržavam staru objavu")
    json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(data["date"], data["chains"])
