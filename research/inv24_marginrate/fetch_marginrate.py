"""Familia Investigación #24 · tasa de préstamo de margen cruzado de Binance por token (demanda para ponerse corto en spot).
Fuente: endpoint público de la web de Binance (sin key)
  https://www.binance.com/bapi/margin/v1/public/margin/vip/spec/history-interest-rate?asset=X&vipLevel=0&startTime&endTime&size=100
Ventanas de 29 días desde 2021-01-01; guarda data/rates/{ASSET}.json (lista de {timestamp, dailyInterestRate}).
Universo: perps USDT-M de allperps_daily.pkl con historia antes de 2025-06-01, top 150 por volumen mediano.
Uso: uv run --with pandas python research/inv24_marginrate/fetch_marginrate.py → data/DONE_FETCH al terminar."""
import json, os, pathlib, time, urllib.request, concurrent.futures as cf
import pandas as pd

HERE = pathlib.Path(__file__).parent
OUT = HERE / "data" / "rates"
OUT.mkdir(parents=True, exist_ok=True)
URL = ("https://www.binance.com/bapi/margin/v1/public/margin/vip/spec/history-interest-rate"
       "?asset={a}&vipLevel=0&startTime={s}&endTime={e}&size=100")
DAY = 86_400_000
START = int(pd.Timestamp("2021-01-01", tz="UTC").timestamp() * 1000)
END = int(pd.Timestamp("2026-11-30", tz="UTC").timestamp() * 1000)


def get(a, s, e):
    for k in range(4):
        try:
            with urllib.request.urlopen(URL.format(a=a, s=s, e=e), timeout=20) as r:
                d = json.load(r)
            return d.get("data") or []
        except Exception:
            time.sleep(2 * (k + 1))
    return None


def asset_of(sym):
    b = sym[:-4]
    for p in ("1000000", "10000", "1000"):
        if b.startswith(p) and len(b) > len(p):
            return b[len(p):]
    return b


def fetch(a):
    f = OUT / f"{a}.json"
    if f.exists():
        return a, -1
    probe = [get(a, END - 29 * DAY, END), get(a, START + 800 * DAY, START + 829 * DAY)]
    if not any(probe):
        f.write_text("[]")
        return a, 0
    rows, s = [], START
    while s < END:
        e = min(s + 29 * DAY, END)
        d = get(a, s, e)
        if d:
            rows += d
        s = e
    rows = sorted({int(r["timestamp"]): float(r["dailyInterestRate"]) for r in rows}.items())
    f.write_text(json.dumps(rows))
    return a, len(rows)


def main():
    p = pd.read_pickle(os.path.expanduser("~/.cache/opentrading_round5/allperps_daily.pkl"))
    q = p["qvol"]
    first = q.apply(lambda c: c.first_valid_index())
    ok = [c for c in q.columns if c.endswith("USDT") and first[c] is not None and first[c] < pd.Timestamp("2025-06-01")]
    med = q[ok].loc[:"2026-05-31"].median().sort_values(ascending=False)
    assets = list(dict.fromkeys(asset_of(s) for s in med.index[:150]))
    with cf.ThreadPoolExecutor(6) as ex:
        for a, n in ex.map(fetch, assets):
            print(a, n, flush=True)
    (HERE / "data" / "DONE_FETCH").write_text(json.dumps({"assets": assets}))


if __name__ == "__main__":
    main()
