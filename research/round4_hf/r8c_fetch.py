"""Ronda 8C (familia 36): velas de 1 h de Upbit KRW-BTC/ETH/XRP/DOGE desde 2021-06 y KRW/USD diario de FRED (DEXKOUS). @quant.
Salida: ~/.cache/opentrading_round4/r8c/upbit_<COIN>_1h.parquet, dexkous.csv y DONE_FETCH al terminar.
"""
import json, os, time, urllib.request
import pandas as pd
C = os.path.expanduser("~/.cache/opentrading_round4/r8c")
os.makedirs(C, exist_ok=True)
START = pd.Timestamp("2021-06-01")


def get(u):
    for a in range(8):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
        except Exception:
            time.sleep(1 + 2 * a)
    raise RuntimeError(u)


for coin in os.environ.get("COINS", "BTC,ETH,XRP,DOGE").split(","):
    out = os.path.join(C, f"upbit_{coin}_1h.parquet")
    if os.path.exists(out):
        continue
    rows, to = [], pd.Timestamp.now("UTC").tz_localize(None).floor("h")
    while to > START:
        u = f"https://api.upbit.com/v1/candles/minutes/60?market=KRW-{coin}&to={to:%Y-%m-%dT%H:%M:%S}Z&count=200"
        js = json.loads(get(u))
        if not js:
            break
        for c in js:
            rows.append((pd.Timestamp(c["candle_date_time_utc"]), c["opening_price"], c["high_price"], c["low_price"], c["trade_price"], c["candle_acc_trade_price"]))
        to = pd.Timestamp(js[-1]["candle_date_time_utc"])
        time.sleep(0.15)
    df = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "krw_vol"]).drop_duplicates("t").set_index("t").sort_index()
    df = df[df.index >= START]
    df.to_parquet(out)
    print(coin, len(df), df.index[0], df.index[-1], flush=True)

if os.environ.get("COINS"):
    raise SystemExit(0)
open(os.path.join(C, "dexkous.csv"), "wb").write(get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXKOUS"))
open(os.path.join(C, "DONE_FETCH"), "w").write("ok\n")
