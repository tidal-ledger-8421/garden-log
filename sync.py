"""Daily sync job."""
import json, os, time, urllib.request, datetime, xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"}

def get(url):
    last = None
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(2)
    raise last

def de_num(v):
    return float(v) if isinstance(v, (int, float)) else float(str(v).strip().replace(".", "").replace(",", "."))

def naver(code, kr):
    url = f"https://m.stock.naver.com/api/stock/{code}/basic" if kr else f"https://api.stock.naver.com/stock/{code}/basic"
    d = json.loads(get(url))
    cur = "KRW" if kr else (d.get("currencyType") or {}).get("code")
    return float(str(d["closePrice"]).replace(",", "")), cur, d["localTradedAt"][:10]

def tradegate(isin):
    d = json.loads(get("https://www.tradegate.de/refresh.php?isin=" + isin))
    now = datetime.datetime.now(ZoneInfo("Europe/Berlin"))
    if d.get("executions") and d.get("last") not in (None, "", "-"):
        return de_num(d["last"]), "EUR", now.strftime("%Y-%m-%d")
    prev = now - datetime.timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= datetime.timedelta(days=1)
    return de_num(d["close"]), "EUR", prev.strftime("%Y-%m-%d")

def fx():
    root = ET.fromstring(get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"))
    ns = {"e": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
    day = root.find(".//e:Cube[@time]", ns)
    r = {c.get("currency"): float(c.get("rate")) for c in day.findall("e:Cube", ns)}
    return {"date": day.get("time"), "rates": {k: r[k] for k in ("USD", "KRW", "JPY", "GBP", "HKD", "CHF") if k in r}}

def main():
    src = json.loads(os.environ["CFG"])
    out = {"updated": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "fx": None, "p": {}, "err": []}
    try:
        out["fx"] = fx()
    except Exception:
        out["err"].append("fx")
    for k, s in src.items():
        try:
            px, cur, date = tradegate(s["code"]) if s["src"] == "tradegate" else naver(s["code"], s["src"] == "naver_kr")
            if cur != s["cur"]:
                raise ValueError
            out["p"][k] = [px, date]
        except Exception:
            out["err"].append(k)
        time.sleep(0.3)
    json.dump(out, open("log.json", "w"), indent=1)
    print(f'ok {len(out["p"])}/{len(src)}, errors {len(out["err"])}')

if __name__ == "__main__":
    main()
