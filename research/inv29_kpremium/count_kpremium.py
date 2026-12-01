"""Familia Investigación 29: conteo de episodios (sin retornos) de la prima coreana propia por alt.

Prima propia_i(d) = (KRW_i / USDT_i) / (KRW_BTC / USDT_BTC) - 1, cierres diarios UTC
(Upbit candles/days, Binance perp USDT-M de sym/*.pkl). No usa tipo de cambio.
Episodio: prima_i - mediana_30d(prima_i) >= k pp (k en {3, 5}), separado >= 7 d por token,
con perp vivo y volumen Upbit del día >= 1.000 M KRW. Solo cuenta IS 2020-01-01 -> 2026-05-31.
Este script NO mira retornos posteriores al episodio.
"""
import json, os, sys, time, urllib.request
import pandas as pd

SYM = os.path.expanduser("~/.cache/opentrading_round5/sym")
OUT = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(OUT, exist_ok=True)


def get(url):
    for _ in range(5):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            time.sleep(1.5)
    return []


def upbit_days(market):
    path = os.path.join(OUT, f"{market}.json")
    if os.path.exists(path):
        return json.load(open(path))
    rows, to = [], "2026-06-01T00:00:00Z"
    while True:
        b = get(f"https://api.upbit.com/v1/candles/days?market={market}&count=200&to={to}")
        time.sleep(0.12)
        if not b:
            break
        rows += [(r["candle_date_time_utc"][:10], r["trade_price"], r["candle_acc_trade_price"]) for r in b]
        last = b[-1]["candle_date_time_utc"]
        if last < "2019-12-01" or len(b) < 200:
            break
        to = last + "Z"
    json.dump(rows, open(path, "w"))
    return rows


def series(market):
    r = upbit_days(market)
    if not r:
        return None
    df = pd.DataFrame(r, columns=["d", "px", "vol"]).drop_duplicates("d").set_index("d").sort_index()
    df.index = pd.to_datetime(df.index)
    return df


markets = [m["market"] for m in get("https://api.upbit.com/v1/market/all") if m["market"].startswith("KRW-")]
perps = {f[:-4] for f in os.listdir(SYM)}
btc_u = series("KRW-BTC")
btc_b = pd.read_pickle(f"{SYM}/BTCUSDT.pkl")[0]
btc_b.index = pd.to_datetime(btc_b.index)
ref = btc_u["px"] / btc_b
res, per_year, tokens = {3: [], 5: []}, {}, 0
for m in markets:
    t = m[4:]
    if t == "BTC" or f"{t}USDT" not in perps:
        continue
    u = series(m)
    if u is None or len(u) < 120:
        continue
    b = pd.read_pickle(f"{SYM}/{t}USDT.pkl")[0]
    b.index = pd.to_datetime(b.index)
    df = pd.DataFrame({"pu": u["px"], "vu": u["vol"], "pb": b, "ref": ref}).dropna()
    df = df[(df.index >= "2020-01-01") & (df.index <= "2026-05-31")]
    if len(df) < 120:
        continue
    tokens += 1
    prem = df["pu"] / df["pb"] / df["ref"] - 1
    dev = prem - prem.rolling(30, min_periods=20).median().shift(1)
    for k in res:
        last = None
        for d, v in dev.items():
            if v >= k / 100 and df.at[d, "vu"] >= 1e9 and (last is None or (d - last).days >= 7):
                res[k].append((t, str(d.date()), round(float(v) * 100, 2)))
                last = d
summary = {
    "tokens_con_perp_y_upbit": tokens,
    **{f"k{k}_episodios": len(v) for k, v in res.items()},
    **{f"k{k}_por_anio": pd.Series([e[1][:4] for e in v]).value_counts().sort_index().to_dict() for k, v in res.items()},
    **{f"k{k}_dias_distintos": len({e[1] for e in v}) for k, v in res.items()},
}
json.dump({"summary": summary, "episodios": res}, open(os.path.join(OUT, "count_summary.json"), "w"), indent=1)
print(json.dumps(summary, indent=1))
open(os.path.join(OUT, "COUNT_DONE"), "w").write("ok")
