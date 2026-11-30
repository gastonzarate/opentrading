"""Ronda 8F (familia 43): liquidaciones y OI diarios de Coinalyze para los perps USDT-M de Binance. @quant.
La clave se lee de COINALYZE_API_KEY (no se guarda en el repo; local: ~/.config/opentrading/coinalyze.env).
Salida: ~/.cache/opentrading_round4/r8f/{liq,oi}_<COIN>.parquet y DONE_FETCH al terminar.
Este script no mira precios ni retornos: solo baja series y escribe fechas y conteos (condición de datos de PREREG_8F).
"""
import json, os, time, urllib.parse, urllib.request
import pandas as pd

C = os.path.expanduser("~/.cache/opentrading_round4/r8f")
os.makedirs(C, exist_ok=True)
KEY = os.environ["COINALYZE_API_KEY"]
COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "DOGE"]
FROM = int(pd.Timestamp("2019-01-01", tz="UTC").timestamp())
TO = int(pd.Timestamp.now("UTC").timestamp())


def get(path, **params):
    u = f"https://api.coinalyze.net/v1/{path}?" + urllib.parse.urlencode(params)
    for a in range(6):
        try:
            req = urllib.request.Request(u, headers={"api_key": KEY, "User-Agent": "Mozilla/5.0"})
            return json.loads(urllib.request.urlopen(req, timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", "10")) + 1)
                continue
            raise
        except Exception:
            time.sleep(2 + 3 * a)
    raise RuntimeError(u)


summary = {}
for coin in COINS:
    sym = f"{coin}USDT_PERP.A"
    liq = get("liquidation-history", symbols=sym, interval="daily", **{"from": FROM, "to": TO}, convert_to_usd="true")
    h = liq[0]["history"] if liq else []
    dl = pd.DataFrame(h).rename(columns={"l": "liq_long_usd", "s": "liq_short_usd"})
    if len(dl):
        dl["t"] = pd.to_datetime(dl["t"], unit="s")
        dl = dl.set_index("t").sort_index()
    dl.to_parquet(os.path.join(C, f"liq_{coin}.parquet"))
    time.sleep(2)
    oi = get("open-interest-history", symbols=sym, interval="daily", **{"from": FROM, "to": TO}, convert_to_usd="true")
    h = oi[0]["history"] if oi else []
    do = pd.DataFrame(h).rename(columns={"o": "oi_open", "h": "oi_high", "l": "oi_low", "c": "oi_close"})
    if len(do):
        do["t"] = pd.to_datetime(do["t"], unit="s")
        do = do.set_index("t").sort_index()
    do.to_parquet(os.path.join(C, f"oi_{coin}.parquet"))
    time.sleep(2)
    nz = dl[(dl[["liq_long_usd", "liq_short_usd"]].sum(axis=1) > 0)] if len(dl) else dl
    summary[coin] = {
        "liq_rows": len(dl), "liq_nonzero": len(nz),
        "liq_first": str(nz.index[0].date()) if len(nz) else None,
        "liq_last": str(dl.index[-1].date()) if len(dl) else None,
        "oi_rows": len(do), "oi_first": str(do.index[0].date()) if len(do) else None,
    }
    print(coin, summary[coin], flush=True)

json.dump(summary, open(os.path.join(C, "data_check.json"), "w"), indent=1)
open(os.path.join(C, "DONE_FETCH"), "w").write("ok")
