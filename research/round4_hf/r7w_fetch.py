"""7W datos: arma events.json desde los avisos de Upbit (r7w_fetch_upbit.py) y Binance (r7w_fetch_binance.py) y baja klines 1 h
y funding USDT-M de data.binance.vision para cada símbolo (mes de t0 − 1 día, mes de t0 + 2 días y meses del placebo).

    python3 research/round4_hf/r7w_fetch.py      # lee y escribe en ~/.cache/opentrading_round4/r7w
"""
import concurrent.futures as cf
import datetime
import io
import json
import os
import re
import urllib.request
import zipfile

D = os.path.expanduser("~/.cache/opentrading_round4/r7w")
H = {"User-Agent": "Mozilla/5.0"}
STOP = {"KRW", "BTC", "USDT", "USDC", "NEW", "TAG", "SEED", "FDUSD", "TRY", "EUR", "BNB", "ETH", "AND", "THE", "HODLER", "AIRDROPS"}


def upbit():
    ev = []
    for n in json.load(open(os.path.join(D, "upbit_trade_notices.json"))):
        t = n["title"]
        if not ("신규 거래지원" in t or "디지털 자산 추가" in t) or "KRW" not in t:
            continue
        if any(w in t for w in ("종료", "유의", "연기", "변경", "취소")):  # fin de soporte, advertencias, postergaciones, cambios
            if "신규 거래지원" not in t.split("(")[0] and "추가" not in t.split("(")[0]:
                continue
        syms = sorted({s for s in re.findall(r"\(([0-9A-Z]{2,12})\)", t) if s not in STOP})
        ts = datetime.datetime.fromisoformat(n["first_listed_at"]).astimezone(datetime.UTC)
        ev.append(dict(src="upbit", ts=int(ts.timestamp() * 1000), title=t, syms=[s + "USDT" for s in syms]))
    return ev


def binance():
    ev = []
    for a in json.load(open(os.path.join(D, "binance_listing_articles.json"))):
        t = a["title"]
        if not (t.startswith("Binance Will List") or (t.startswith("Binance Will Add") and "Spot" in t)):
            continue
        if any(w in t for w in ("Futures", "Margin", "Earn", "Convert", "bStocks", "TradFi", "Options", "Pre-Market", "Alpha")) and "Spot" not in t:
            continue
        if "Futures" in t:
            continue
        syms = sorted({s for s in re.findall(r"\(([0-9A-Z]{2,12})\)", t) if s not in STOP})
        ev.append(dict(src="binance", ts=a["releaseDate"], title=t, syms=[s + "USDT" for s in syms]))
    return ev


def one(j):
    s, y, mo = j
    for typ, url in [("k", f"https://data.binance.vision/data/futures/um/monthly/klines/{s}/1h/{s}-1h-{y}-{mo:02d}.zip"),
                     ("f", f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{s}/{s}-fundingRate-{y}-{mo:02d}.zip")]:
        fn = os.path.join(D, "k", f"{typ}_{s}_{y}{mo:02d}.csv")
        if os.path.exists(fn):
            continue
        try:
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30).read()))
            open(fn, "wb").write(z.read(z.namelist()[0]))
        except Exception:
            pass


def main():
    ev = [e for e in upbit() + binance() if e["syms"] and e["ts"] >= 1609459200000]
    json.dump(ev, open(os.path.join(D, "events.json"), "w"), indent=0, ensure_ascii=False)
    print("events", {s: sum(e["src"] == s for e in ev) for s in ("upbit", "binance")}, flush=True)
    os.makedirs(os.path.join(D, "k"), exist_ok=True)
    jobs = set()
    for e in ev:
        t0 = datetime.datetime.fromtimestamp(e["ts"] / 1000, datetime.UTC)
        offs = [-1, 0, 2] + [-d for d in range(7, 182, 15)] + [-d - 1 for d in range(7, 182, 15)] + [-d + 2 for d in range(7, 182, 15)]
        for s in e["syms"]:
            for d in offs:
                m = t0 + datetime.timedelta(days=d)
                jobs.add((s, m.year, m.month))
    print("jobs", len(jobs), flush=True)
    with cf.ThreadPoolExecutor(16) as ex:
        list(ex.map(one, sorted(jobs)))
    open(os.path.join(D, "FETCH_DONE"), "w").write("ok")


if __name__ == "__main__":
    main()
