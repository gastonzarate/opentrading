"""T-37 A4/A5: baja avisos de listado (Binance CMS catalogId=48 y Upbit api-manager) y exchangeInfo de fapi.

    python fetch_listings.py   -> ~/.cache/opentrading_round9b_alt/data/{binance_cms48,upbit_notices}.json, fapi_info.json
"""
import json
import os
import time
import urllib.request

DATA = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")
UA = {"User-Agent": "Mozilla/5.0"}


def get(url):
    for i in range(8):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except Exception:  # noqa: BLE001
            time.sleep(5 * (i + 1))  # el CMS de Binance corta por rate limit cerca de la página 85
    raise RuntimeError(url)


def binance():
    out, p = [], 1
    while True:
        d = get(f"https://www.binance.com/bapi/apex/v1/public/apex/cms/article/list/query?type=1&catalogId=48&pageNo={p}&pageSize=20")
        cats = d["data"]["catalogs"]
        arts = cats[0]["articles"] if cats else []
        if not arts:
            break
        out += arts
        p += 1
        time.sleep(1.0)
    return out


def upbit():
    out, p = [], 1
    while True:
        d = get(f"https://api-manager.upbit.com/api/v1/announcements?os=web&page={p}&per_page=20&category=trade")
        n = d["data"]["notices"]
        if not n:
            break
        out += n
        if p >= d["data"]["total_pages"]:
            break
        p += 1
        time.sleep(0.3)
    return out


if __name__ == "__main__":
    import sys
    os.makedirs(DATA, exist_ok=True)
    if "upbit" in sys.argv[1:]:
        u = upbit(); json.dump(u, open(os.path.join(DATA, "upbit_notices.json"), "w")); print("upbit", len(u))
        json.dump(get("https://fapi.binance.com/fapi/v1/exchangeInfo"), open(os.path.join(DATA, "fapi_info.json"), "w"))
    if "binance" in sys.argv[1:]:
        b = binance(); json.dump(b, open(os.path.join(DATA, "binance_cms48.json"), "w")); print("binance", len(b))
