"""Muestra del 10 % de las ❌ nuevas de T2 (sorteo default_rng(20261028) sobre K1-09/K1-10/K3-06/K4-23 → K1-09).

K1-09: max-pain con OI proxy = volumen acumulado por (strike, call/put) del vencimiento mensual, con trades anteriores
a t = expiry − 48 h. Max-pain propio: el strike K* que minimiza el pago total a los tenedores,
Σ_calls oi·max(0, K*−K) + Σ_puts oi·max(0, K−K*). Señal = (K* − spot)/spot, spot = index_price del último trade.
Objetivo: log-retorno del spot Binance BTCUSDT 1h desde t hasta t+48 h. IC de Spearman + permutación iid (1 obs por
vencimiento) y OOS 60/40. Datos con el loader de T2 (caché); cálculo propio.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tests"))
from _t2opt import load_trades  # noqa: E402  (datos)
from harness.data import binance  # noqa: E402  (datos)

rng = np.random.default_rng(20261028)
END = (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def my_max_pain(v):
    ks = np.sort(v["strike"].unique())
    calls = v[v["cp"] == "C"]
    puts = v[v["cp"] == "P"]
    pay = [(calls["oi"] * np.maximum(0, k - calls["strike"])).sum() + (puts["oi"] * np.maximum(0, puts["strike"] - k)).sum()
           for k in ks]
    return float(ks[int(np.argmin(pay))])


def last_fridays():
    out = []
    for y in range(2019, 2027):
        for m in range(1, 13):
            d = pd.Timestamp(year=y, month=m, day=1, tz="UTC") + pd.offsets.MonthEnd(0)
            while d.dayofweek != 4:
                d -= pd.Timedelta("1D")
            out.append(d + pd.Timedelta("8h"))
    return pd.DatetimeIndex(out)


if __name__ == "__main__":
    tr = load_trades("BTC", "2019-03-30", END)
    px = binance.klines("BTCUSDT", "1h", "spot", start="2019-03-01")["close"]
    rows = []
    for e in last_fridays():
        t = e - pd.Timedelta("48h")
        if t < pd.Timestamp("2019-04-29", tz="UTC") or e > px.index[-1]:
            continue
        sub = tr[(tr["expiry"] == e) & (tr.index < t)]
        if len(sub) < 50:
            continue
        v = sub.groupby(["strike", "cp"])["amount"].sum().reset_index().rename(columns={"amount": "oi"})
        spot = float(sub["index_price"].iloc[-1])
        sig = (my_max_pain(v) - spot) / spot
        p0 = px.asof(t)
        p1 = px.asof(t + pd.Timedelta("48h"))
        rows.append((t, sig, np.log(p1 / p0)))
    df = pd.DataFrame(rows, columns=["t", "sig", "fwd"]).set_index("t").dropna()
    ic = stats.spearmanr(df["sig"], df["fwd"]).statistic
    null = np.array([stats.spearmanr(rng.permutation(df["sig"].to_numpy()), df["fwd"]).statistic for _ in range(5000)])
    k = int(len(df) * 0.6)
    print({"id": "K1-09", "n": len(df), "ic": round(ic, 4), "p": round((1 + (np.abs(null) >= abs(ic)).sum()) / 5001, 4),
           "is": round(stats.spearmanr(df["sig"][:k], df["fwd"][:k]).statistic, 4),
           "oos": round(stats.spearmanr(df["sig"][k:], df["fwd"][k:]).statistic, 4)})
