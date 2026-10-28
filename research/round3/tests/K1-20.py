import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-20", "Persistencia del signo de funding (rachas) como contrarian"


def streak(fr: pd.Series) -> pd.Series:
    """Racha con signo: + n si lleva n fundings consecutivos > 0, - n si < 0. Causal (solo pasado)."""
    sgn = np.sign(fr.values)
    out = np.zeros(len(sgn))
    for i in range(len(sgn)):
        out[i] = sgn[i] if i == 0 or sgn[i] != np.sign(out[i - 1]) else out[i - 1] + sgn[i]
    return pd.Series(out, index=fr.index)


variants, srcs = [], []
for sym, prim in [("BTCUSDT", True), ("ETHUSDT", False)]:
    px = binance.klines(sym, "1d", "um")["close"]
    fr = binance.funding_rate(sym)
    st = streak(fr)
    lvl = fr.rolling(21).mean()  # nivel de funding como control (partial vs nivel)
    common = dict(close=px, horizons=["1D", "3D", "7D"], expected_sign=-1, funding=fr, n_perm=2000)
    rule = lambda s: np.where(s >= 30, -1, np.where(s <= -30, 1, 0))  # >= 10 dias de racha
    variants.append({"name": f"{sym}-racha-signada", "description": "racha signada (n fundings consecutivos), control: nivel funding 21",
                     "primary": prim, "result": battery.continuous(st, primary="3D", rule=rule, hold="3D", controls={"lvl": lvl}, **common)})
    srcs.append({"name": f"Binance {sym} klines 1d + fundingRate", "url": "https://data.binance.vision/data/futures/um/monthly/fundingRate/",
                 "range": f"{px.index[0]:%Y-%m-%d}..{px.index[-1]:%Y-%m-%d}"})
    if prim:
        variants.append({"name": f"{sym}-magnitud-racha", "description": "|racha| sin signo (agotamiento sin direccion)",
                         "result": battery.continuous(st.abs(), primary="3D", **common)})
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=srcs[:1],
    notes="Primaria declarada a priori: BTCUSDT, racha signada, horizonte 3D, regla |racha|>=30 fundings (10d), contrarian. 3 variantes totales (ETH y |racha| como robustez).")
print(doc["verdict"], doc["verdict_reasons"])
