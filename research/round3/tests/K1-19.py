import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
from harness import battery, verdict
from harness.data import binance

ID, TITLE = "K1-19", "Divergencia de funding entre quote-assets (USDT-M vs USDC-M)"
variants, srcs = [], []
for coin, prim in [("BTC", True), ("ETH", False)]:
    fu, fc = binance.funding_rate(coin + "USDT"), binance.funding_rate(coin + "USDC")
    df = pd.concat({"usdt": fu, "usdc": fc}, axis=1, sort=True).dropna()
    df = df[df.index.minute == 0]
    d = df["usdt"] - df["usdc"]
    z = (d - d.rolling(90).mean()) / d.rolling(90).std()
    lvl = df.mean(axis=1)
    px = binance.klines(coin + "USDT", "1h", "um")["close"]
    common = dict(close=px, horizons=["8h", "1D", "2D"], expected_sign=-1, funding=fu, n_perm=2000, vol_window=24 * 30, controls={"lvl": lvl}, max_age="30min")
    rule = lambda s: np.where(s > 1.5, -1, np.where(s < -1.5, 1, 0))
    variants.append({"name": f"{coin}-usdt-menos-usdc-z30", "description": f"{coin}: z30d de funding USDT-M menos USDC-M; control nivel medio", "primary": prim,
                     "result": battery.continuous(z.dropna(), primary="1D", rule=rule, hold="1D", **common)})
    if prim:
        variants.append({"name": "BTC-signo-opuesto", "description": "mismo z, signo de mecanismo opuesto (rotacion a USDC = risk-on)",
                         "result": battery.continuous(z.dropna(), primary="1D", **{**common, "expected_sign": 1})})
    srcs.append({"name": f"Binance {coin}USDT vs {coin}USDC fundingRate", "url": f"https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/{coin}USDC/",
                 "range": f"{df.index[0]:%Y-%m-%d}..{df.index[-1]:%Y-%m-%d}"})
doc = verdict.write_result(ID, TITLE, variants=variants, tester="T1", data_sources=srcs[:1],
    notes="Solo Binance (BTCUSDC/ETHUSDC desde 2024-01); Bybit rechaza BTCUSDC en linear con ese simbolo (params error) y OKX no tiene historia profunda. Primaria declarada: BTC, z30d de la diferencia, 1D, contrarian (USDT mas caro => short), regla |z|>1.5. 3 variantes; la 2a es el signo opuesto, reportada por transparencia.")
print(doc["verdict"], doc["verdict_reasons"])
